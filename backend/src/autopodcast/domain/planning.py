"""Planificateur de timeline pour le profil 01 « Alternance voix / chants ».

Algorithme déterministe : aucune IA, aucune aléatoire. À partir des durées
réelles des médias (génériques, interventions vocales segmentées, chants,
fond dédié) et des réglages de l'épisode, il calcule les positions finales
en respectant les règles temporelles absolues du profil :

- A : le chant N commence strictement après le début de la voix N ;
- B : la voix N se termine avant la fin du chant N ;
- C : chaque chant joue au moins 30 secondes continues sans aucune voix ;
- D : le chant N se termine avant la fin de la voix N+1 ;
- E : aucun chevauchement ni crossfade entre deux chants ;
- F : l'ordre des voix est conservé, la voix N+1 commence au moins 30 s
  après la fin de la voix N ;
- G : le chant est atténué sous la voix et remonte quand la voix se termine.

Un validateur indépendant (``check_timeline_constraints``) revérifie la
géométrie produite : le moteur signale les conflits au lieu de violer une
règle. Les choix d'implémentation (délai d'entrée des chants, marges
effectives) sont documentés dans
docs/conception/profils/01-alternance-voix-chants.md.

Les silences-marqueurs de 20 secondes de la source n'apparaissent jamais
ici : le planificateur reçoit uniquement les interventions déjà extraites.
"""

from dataclasses import dataclass

from autopodcast.domain.montage import MontageSettings
from autopodcast.domain.timeline import (
    CheckState,
    SegmentKind,
    TimelinePlan,
    TimelineSegment,
    ValidationCheck,
)

# Règles métier confirmées (non configurables).
MIN_SONG_SOLO_MS = 30_000      # Règle C : 30 s continues de chant sans voix.
MIN_VOICE_GAP_MS = 30_000      # Règle F : voix N+1 au moins 30 s après la fin de la voix N.
BED_MAX_MARGIN_MS = 5_000      # Profil 01 section 3 : marge maximale du fond dédié.

# Marges d'implémentation (conventions documentées, non spécifiées).
SONG_GAP_MS = 1_000            # Règle E : espace net entre la fin d'un chant et le suivant.


@dataclass(frozen=True, slots=True)
class PlanningInputs:
    """Durées réelles des médias disponibles, en millisecondes."""

    voice_durations_ms: tuple[int, ...]
    song_durations_ms: tuple[int, ...]
    jingle_in_ms: int | None
    jingle_out_ms: int | None
    bed_ms: int | None


def _ms(seconds: float) -> int:
    return int(round(seconds * 1000.0))


def plan_alternance_timeline(inputs: PlanningInputs, settings: MontageSettings) -> TimelinePlan:
    """Calcule la timeline complète du profil 01 et son rapport de validation."""
    checks: list[ValidationCheck] = []
    n_voices = len(inputs.voice_durations_ms)
    n_songs = len(inputs.song_durations_ms)

    if inputs.jingle_in_ms is None:
        checks.append(ValidationCheck(
            "jingle_in_present", "Générique d'ouverture présent", CheckState.BLOCKED,
            "Importez le générique d'ouverture : il est protégé par le profil.",
        ))
    if inputs.jingle_out_ms is None:
        checks.append(ValidationCheck(
            "jingle_out_present", "Générique de fin présent", CheckState.BLOCKED,
            "Importez le générique de fin : il est protégé par le profil.",
        ))
    if n_voices == 0:
        checks.append(ValidationCheck(
            "voice_source_present", "Voix off segmentée disponible", CheckState.BLOCKED,
            "Segmentez la source de voix off : aucune intervention n'est disponible.",
        ))
    if inputs.bed_ms is None:
        checks.append(ValidationCheck(
            "bed_present", "Fond dédié disponible", CheckState.BLOCKED,
            "Le profil 01 impose le fond dédié pour la première et la dernière intervention.",
        ))
    for index, duration in enumerate(inputs.song_durations_ms, start=1):
        if duration < MIN_SONG_SOLO_MS:
            checks.append(ValidationCheck(
                "song_min_duration", f"Durée du chant {index}", CheckState.BLOCKED,
                "Un chant plus court que 30 secondes ne peut jamais respecter la règle des "
                "30 secondes continues sans voix.",
            ))
    if n_songs > max(n_voices - 1, 0):
        checks.append(ValidationCheck(
            "song_count", "Nombre de chants", CheckState.BLOCKED,
            f"{n_songs} chant(s) pour {n_voices} intervention(s) : chaque chant doit être associé "
            "à une voix suivante (chant N lié aux voix N et N+1).",
        ))
    elif n_voices >= 2 and n_songs < n_voices - 1:
        checks.append(ValidationCheck(
            "song_count", "Nombre de chants", CheckState.WARNING,
            f"{n_songs} chant(s) pour {n_voices - 1} espace(s) musical(aux) attendus : "
            "les voix sans chant seront accompagnées du fond dédié uniquement.",
        ))

    if any(check.state is CheckState.BLOCKED for check in checks):
        # Conflit structurel : aucun placement ne peut être garanti.
        return TimelinePlan(profile_id="alternance-voix-chants", segments=(),
                            checks=tuple(checks), total_duration_ms=0)

    segments = _place_segments(inputs, settings)
    checks.extend(check_timeline_constraints(segments))
    checks.append(_check_song_source_integrity(segments, inputs))
    checks.append(_duration_check(segments, settings, inputs))

    total = max((segment.end_ms for segment in segments), default=0)
    return TimelinePlan(
        profile_id="alternance-voix-chants",
        segments=tuple(segments),
        checks=tuple(checks),
        total_duration_ms=total,
    )


def _place_segments(inputs: PlanningInputs, settings: MontageSettings) -> list[TimelineSegment]:
    """Placement déterministe, voix par voix, dans l'ordre éditorial."""
    segments: list[TimelineSegment] = []
    voice_durations = inputs.voice_durations_ms
    song_durations = inputs.song_durations_ms
    n_voices = len(voice_durations)
    entry_delay_ms = _ms(settings.song_entry_delay_s)
    bed_lead_ms = min(_ms(settings.bed_lead_in_s), BED_MAX_MARGIN_MS)
    bed_tail_ms = min(_ms(settings.bed_tail_out_s), BED_MAX_MARGIN_MS)
    bed_gain_db = settings.bed_attenuation_db
    duck_gain_db = settings.song_duck_attenuation_db

    # 1. Générique d'ouverture (protégé, placé tel quel).
    jingle_in_end = inputs.jingle_in_ms or 0
    if inputs.jingle_in_ms:
        segments.append(TimelineSegment(
            kind=SegmentKind.JINGLE_IN, start_ms=0, end_ms=jingle_in_end,
            label="Générique d'ouverture", media_id=None, protected=True,
            source_end_ms=inputs.jingle_in_ms,
        ))

    # 2. Interventions et chants, dans l'ordre éditorial.
    voices: list[tuple[int, int]] = []       # (start, end) sur la timeline
    songs: list[tuple[int, int]] = []        # (start, end) sur la timeline
    prev_song_end: int | None = None
    pending_next_start: int | None = None

    for index, voice_duration in enumerate(voice_durations):
        voice_number = index + 1
        if voice_number == 1:
            # Le fond dédié introduit la première voix (marge ≤ 5 s).
            voice_start = jingle_in_end + bed_lead_ms
        elif pending_next_start is not None:
            # Position imposée par la règle D (fin après le chant précédent).
            voice_start = pending_next_start
        else:
            # Règle F : au moins 30 s après la fin de la voix précédente.
            voice_start = voices[-1][1] + MIN_VOICE_GAP_MS

        voice_end = voice_start + voice_duration
        voices.append((voice_start, voice_end))
        pending_next_start = None

        has_following_voice = voice_number < n_voices
        song_available = voice_number <= len(song_durations) and has_following_voice

        if song_available:
            song_duration = song_durations[voice_number - 1]
            # Politique « musique prioritaire » : le chant commence après
            # la fin de la voix N, puis est joué intégralement et seul.
            # Le délai configuré reste un délai minimal depuis le début de la voix.
            # Aucun chant ne chevauche le précédent.
            song_start = max(
                voice_start + entry_delay_ms,
                voice_end + 1,
                (prev_song_end + SONG_GAP_MS) if prev_song_end is not None else 0,
            )
            song_end = song_start + song_duration
            songs.append((song_start, song_end))
            prev_song_end = song_end

            # La voix N+1 entre après la fin du chant, tout en respectant
            # l'espacement minimal de 30 s entre deux interventions vocales.
            pending_next_start = max(
                voice_end + MIN_VOICE_GAP_MS,
                song_end,
            )

    # 3. Fond dédié : première et dernière voix obligatoires, relais ensuite.
    bed_segments = _plan_bed_segments(voices, songs, inputs, settings)
    segments.extend(bed_segments)

    # 4. Segments de voix (positions source = piste nettoyée compactée).
    cleaned_cursor = 0
    for number, (start, end) in enumerate(voices, start=1):
        duration = end - start
        segments.append(TimelineSegment(
            kind=SegmentKind.VOICE, start_ms=start, end_ms=end,
            label=f"Voix {number}", source_start_ms=cleaned_cursor,
            source_end_ms=cleaned_cursor + duration,
        ))
        cleaned_cursor += duration

    # 5. Segments de chants avec leurs intervalles de ducking (règle G).
    for number, (start, end) in enumerate(songs, start=1):
        duck_intervals = _duck_intervals(start, end, voices, number)
        segments.append(TimelineSegment(
            kind=SegmentKind.SONG, start_ms=start, end_ms=end,
            label=f"Chant {number}", media_id=None,
            source_end_ms=end - start,
            duck_gain_db=duck_gain_db,
            duck_intervals_ms=tuple(duck_intervals),
        ))

    # 6. Générique de fin, après la marge du fond dédié de la dernière voix.
    if inputs.jingle_out_ms:
        jingle_out_start = voices[-1][1] + bed_tail_ms
        segments.append(TimelineSegment(
            kind=SegmentKind.JINGLE_OUT, start_ms=jingle_out_start,
            end_ms=jingle_out_start + inputs.jingle_out_ms,
            label="Générique de fin", protected=True,
            source_end_ms=inputs.jingle_out_ms,
        ))

    segments.sort(key=lambda segment: (segment.start_ms, _kind_rank(segment.kind)))
    return segments


def _duck_intervals(
    song_start: int, song_end: int,
    voices: list[tuple[int, int]], song_number: int,
) -> list[tuple[int, int]]:
    """Intervalles où le chant joue sous une voix (atténué, règle G).

    Par construction, le chant N ne peut croiser que les voix N et N+1 ;
    la vérification générale reste du ressort du validateur.
    """
    intervals: list[tuple[int, int]] = []
    for candidate_number in (song_number, song_number + 1):
        if candidate_number > len(voices):
            break
        voice_start, voice_end = voices[candidate_number - 1]
        overlap_start = max(song_start, voice_start)
        overlap_end = min(song_end, voice_end)
        if overlap_start < overlap_end:
            intervals.append((overlap_start, overlap_end))
    return intervals


def _plan_bed_segments(
    voices: list[tuple[int, int]],
    songs: list[tuple[int, int]],
    inputs: PlanningInputs,
    settings: MontageSettings,
) -> list[TimelineSegment]:
    """Segments du fond dédié, en relais avec les chants.

    - première et dernière voix : usage explicite imposé par le profil ;
    - voix intermédiaires : le fond comble les espaces laissés sans chant.
    """
    bed_gain_db = settings.bed_attenuation_db
    bed_lead_ms = min(_ms(settings.bed_lead_in_s), BED_MAX_MARGIN_MS)
    bed_tail_ms = min(_ms(settings.bed_tail_out_s), BED_MAX_MARGIN_MS)
    segments: list[TimelineSegment] = []
    last_bed_end = 0

    for voice_number, (voice_start, voice_end) in enumerate(voices, start=1):
        has_previous_song = voice_number >= 2 and voice_number - 2 < len(songs)
        previous_song_end = songs[voice_number - 2][1] if has_previous_song else None
        next_song_start = songs[voice_number - 1][0] if voice_number <= len(songs) else None
        is_first_or_last = voice_number in (1, len(voices))

        if voice_number == 1:
            bed_start = voice_start - bed_lead_ms
        elif previous_song_end is not None:
            # Le fond ne démarre qu'après le chant précédent : pas de
            # superposition involontaire entre chant et fond dédié.
            bed_start = max(previous_song_end, voice_start - bed_lead_ms, last_bed_end)
        else:
            available = voice_start - last_bed_end
            bed_start = voice_start - min(bed_lead_ms, max(available, 0))

        if next_song_start is not None and next_song_start > bed_start:
            # Relais : le fond s'arrête quand le chant entre.
            bed_end = min(next_song_start, voice_end)
        elif is_first_or_last:
            bed_end = voice_end + bed_tail_ms
        else:
            bed_end = voice_end

        bed_start = max(bed_start, 0)
        if bed_end > bed_start:
            segments.append(TimelineSegment(
                kind=SegmentKind.BED, start_ms=bed_start, end_ms=bed_end,
                label="Fond dédié", gain_db=bed_gain_db,
                source_end_ms=bed_end - bed_start,
            ))
            last_bed_end = bed_end

    return segments


def _kind_rank(kind: SegmentKind) -> int:
    """Ordre de rendu à position égale : génériques, fond, voix, chants."""
    return {SegmentKind.JINGLE_IN: 0, SegmentKind.JINGLE_OUT: 1, SegmentKind.BED: 2,
            SegmentKind.VOICE: 3, SegmentKind.SONG: 4}[kind]


def _check_song_source_integrity(
    segments: list[TimelineSegment], inputs: PlanningInputs,
) -> ValidationCheck:
    """Vérifie que chaque chant source est conservé intégralement, sans coupe ni répétition."""
    songs = sorted(
        (segment for segment in segments if segment.kind is SegmentKind.SONG),
        key=lambda segment: segment.start_ms,
    )
    if len(songs) != len(inputs.song_durations_ms):
        return ValidationCheck(
            "song_source_integrity", "Intégrité des chants", CheckState.BLOCKED,
            "Le nombre de segments ne correspond pas au nombre de chants importés.",
        )
    for number, (song, source_duration_ms) in enumerate(
        zip(songs, inputs.song_durations_ms), start=1
    ):
        if (
            song.source_start_ms != 0
            or song.source_end_ms != source_duration_ms
            or song.duration_ms != source_duration_ms
        ):
            return ValidationCheck(
                "song_source_integrity", f"Intégrité du chant {number}", CheckState.BLOCKED,
                f"Le chant {number} n'est pas utilisé intégralement. Il ne doit être ni coupé, ni bouclé, ni répété.",
            )
    return ValidationCheck(
        "song_source_integrity", "Intégrité des chants", CheckState.PASS,
        "Tous les chants importés sont conservés intégralement, dans leur ordre, sans coupe ni répétition.",
    )


def _duration_check(
    segments: list[TimelineSegment], settings: MontageSettings, inputs: PlanningInputs,
) -> ValidationCheck:
    """Compare la durée calculée à la cible et quantifie le manque de médias."""
    total_ms = max((segment.end_ms for segment in segments), default=0)
    total_s = total_ms / 1000.0
    voice_ms = sum(inputs.voice_durations_ms)
    songs_ms = sum(inputs.song_durations_ms)
    jingles_ms = (inputs.jingle_in_ms or 0) + (inputs.jingle_out_ms or 0)
    source_summary = (
        f"Sources mesurées : voix {_format_duration(voice_ms)}, chants {_format_duration(songs_ms)} "
        f"({len(inputs.song_durations_ms)} titre(s)), génériques {_format_duration(jingles_ms)}."
    )
    target_min_ms = _ms(settings.target_duration_min_s)
    target_max_ms = _ms(settings.target_duration_max_s)

    if total_s < settings.target_duration_min_s:
        missing_ms = target_min_ms - total_ms
        detail = (
            f"Durée calculée : {_format_duration(total_ms)}, inférieure à la plage annoncée "
            f"({_format_duration(target_min_ms)} – {_format_duration(target_max_ms)}). "
            f"Il manque {_format_duration(missing_ms)} pour atteindre le minimum. {source_summary} "
            "Les chants sont utilisés intégralement ; aucun silence artificiel, boucle ou répétition ne sera ajouté. "
            "Ajoutez des médias audio suffisants pour atteindre la durée souhaitée."
        )
        return ValidationCheck(
            "duration_target", "Durée cible du programme", CheckState.WARNING, detail,
        )

    if total_s > settings.target_duration_max_s:
        excess_ms = total_ms - target_max_ms
        detail = (
            f"Durée calculée : {_format_duration(total_ms)}, supérieure à la plage annoncée "
            f"({_format_duration(target_min_ms)} – {_format_duration(target_max_ms)}) de "
            f"{_format_duration(excess_ms)}. {source_summary} "
            "Aucun chant n'est coupé automatiquement pour réduire la durée."
        )
        return ValidationCheck(
            "duration_target", "Durée cible du programme", CheckState.WARNING, detail,
        )

    return ValidationCheck(
        "duration_target", "Durée cible du programme", CheckState.PASS,
        f"Durée calculée : {_format_duration(total_ms)}, dans la plage annoncée. "
        f"{source_summary} Les chants sont conservés intégralement.",
    )


def _format_duration(total_ms: int) -> str:
    hours, remainder = divmod(total_ms, 3_600_000)
    minutes, remainder = divmod(remainder, 60_000)
    seconds = round(remainder / 1000.0)
    if hours:
        return f"{hours} h {minutes:02d} min {seconds:02d} s"
    return f"{minutes} min {seconds:02d} s"


# ---------------------------------------------------------------------------
# Validation indépendante de la géométrie d'une timeline.
# ---------------------------------------------------------------------------

def check_timeline_constraints(segments: list[TimelineSegment]) -> list[ValidationCheck]:
    """Revérifie les règles A–G et les marges du fond dédié sur la géométrie.

    Fonction pure : elle ne sait rien du planificateur et peut contrôler
    n'importe quelle timeline (tests, contrefactuels, régression).
    """
    voices = [s for s in segments if s.kind is SegmentKind.VOICE]
    songs = [s for s in segments if s.kind is SegmentKind.SONG]
    beds = [s for s in segments if s.kind is SegmentKind.BED]
    checks: list[ValidationCheck] = []

    checks.append(_check_voice_order(voices))
    checks.append(_check_voice_gap(voices))
    checks.append(_check_song_starts_after_voice_start(songs, voices))
    checks.append(_check_voice_ends_before_song_end(songs, voices))
    checks.append(_check_song_solo(songs, voices))
    checks.append(_check_song_ends_before_next_voice_end(songs, voices))
    checks.append(_check_no_song_overlap(songs))
    checks.append(_check_bed_margins(beds, voices))
    checks.append(_check_boundary_voice_bed(beds, voices))
    return checks


def _check_voice_order(voices: list[TimelineSegment]) -> ValidationCheck:
    for previous, current in zip(voices, voices[1:]):
        if current.start_ms < previous.end_ms:
            return ValidationCheck(
                "voice_order", "Ordre des interventions vocales", CheckState.BLOCKED,
                "Deux interventions vocales se chevauchent ou sont désordonnées.",
            )
    return ValidationCheck(
        "voice_order", "Ordre des interventions vocales", CheckState.PASS,
        f"{len(voices)} intervention(s) dans l'ordre d'enregistrement, sans chevauchement.",
    )


def _check_voice_gap(voices: list[TimelineSegment]) -> ValidationCheck:
    for index, (previous, current) in enumerate(zip(voices, voices[1:]), start=1):
        gap = current.start_ms - previous.end_ms
        if gap < MIN_VOICE_GAP_MS:
            return ValidationCheck(
                "voice_gap_30s", f"Espacement des voix {index} / {index + 1}", CheckState.BLOCKED,
                f"La voix {index + 1} commence {gap / 1000.0:.1f} s après la fin de la voix "
                f"{index} : le profil impose au moins 30 secondes.",
            )
    return ValidationCheck(
        "voice_gap_30s", "Espacement des voix", CheckState.PASS,
        "Au moins 30 secondes séparent la fin de chaque voix du début de la suivante.",
    )


def _check_song_starts_after_voice_start(
    songs: list[TimelineSegment], voices: list[TimelineSegment],
) -> ValidationCheck:
    for number, song in enumerate(songs, start=1):
        voice = voices[number - 1]
        if song.start_ms <= voice.start_ms:
            return ValidationCheck(
                "song_starts_after_voice_start", f"Début du chant {number}", CheckState.BLOCKED,
                f"Le chant {number} doit commencer strictement après le début de la voix {number}.",
            )
    return ValidationCheck(
        "song_starts_after_voice_start", "Début des chants", CheckState.PASS,
        "Chaque chant commence après le début de la voix qui l'accompagne.",
    )


def _check_voice_ends_before_song_end(
    songs: list[TimelineSegment], voices: list[TimelineSegment],
) -> ValidationCheck:
    for number, song in enumerate(songs, start=1):
        voice = voices[number - 1]
        if voice.end_ms >= song.end_ms:
            return ValidationCheck(
                "voice_ends_before_song_end", f"Fin de la voix {number}", CheckState.BLOCKED,
                f"La voix {number} doit se terminer avant la fin du chant {number}.",
            )
    return ValidationCheck(
        "voice_ends_before_song_end", "Fin des voix accompagnées", CheckState.PASS,
        "Chaque voix se termine avant la fin de son chant.",
    )


def _check_song_solo(
    songs: list[TimelineSegment], voices: list[TimelineSegment],
) -> ValidationCheck:
    for number, song in enumerate(songs, start=1):
        covered = sorted(
            (max(song.start_ms, v.start_ms), min(song.end_ms, v.end_ms))
            for v in voices
            if v.start_ms < song.end_ms and v.end_ms > song.start_ms
        )
        cursor = song.start_ms
        best_run = 0
        for start, end in covered:
            best_run = max(best_run, start - cursor)
            cursor = max(cursor, end)
        best_run = max(best_run, song.end_ms - cursor)
        if best_run < MIN_SONG_SOLO_MS:
            return ValidationCheck(
                "song_solo_30s", f"Chant seul du chant {number}", CheckState.BLOCKED,
                f"Le chant {number} ne compte que {best_run / 1000.0:.1f} s continues sans voix "
                "(30 s minimum requises).",
            )
    return ValidationCheck(
        "song_solo_30s", "Périodes de chant seul", CheckState.PASS,
        "Chaque chant joue au moins 30 secondes continues sans aucune voix.",
    )


def _check_song_ends_before_next_voice_end(
    songs: list[TimelineSegment], voices: list[TimelineSegment],
) -> ValidationCheck:
    for number, song in enumerate(songs, start=1):
        if number >= len(voices):
            return ValidationCheck(
                "song_ends_before_next_voice_end", f"Chant {number} sans voix suivante",
                CheckState.BLOCKED,
                f"Le chant {number} doit se terminer avant la fin d'une voix suivante : "
                "aucune n'existe.",
            )
        next_voice = voices[number]
        if song.end_ms >= next_voice.end_ms:
            return ValidationCheck(
                "song_ends_before_next_voice_end", f"Fin du chant {number}", CheckState.BLOCKED,
                f"Le chant {number} doit se terminer avant la fin de la voix {number + 1}.",
            )
    return ValidationCheck(
        "song_ends_before_next_voice_end", "Fin des chants", CheckState.PASS,
        "Chaque chant se termine avant la fin de la voix suivante.",
    )


def _check_no_song_overlap(songs: list[TimelineSegment]) -> ValidationCheck:
    for previous, current in zip(songs, songs[1:]):
        if current.start_ms < previous.end_ms:
            return ValidationCheck(
                "no_song_overlap", "Chevauchement des chants", CheckState.BLOCKED,
                "Deux chants sont audibles simultanément : interdiction absolue.",
            )
    return ValidationCheck(
        "no_song_overlap", "Chevauchement des chants", CheckState.PASS,
        "Aucun chevauchement entre chants ; l'ordre est conservé.",
    )


def _check_bed_margins(
    beds: list[TimelineSegment], voices: list[TimelineSegment],
) -> ValidationCheck:
    for bed in beds:
        companion = max(
            voices,
            key=lambda voice: min(bed.end_ms, voice.end_ms) - max(bed.start_ms, voice.start_ms),
            default=None,
        )
        if companion is None:
            return ValidationCheck(
                "bed_margins", "Marges du fond dédié", CheckState.BLOCKED,
                "Un segment de fond dédié n'accompagne aucune voix.",
            )
        if bed.start_ms < companion.start_ms - BED_MAX_MARGIN_MS or \
                bed.end_ms > companion.end_ms + BED_MAX_MARGIN_MS:
            return ValidationCheck(
                "bed_margins", "Marges du fond dédié", CheckState.BLOCKED,
                "Le fond dédié dépasse la marge autorisée de 5 secondes autour de la voix.",
            )
    return ValidationCheck(
        "bed_margins", "Marges du fond dédié", CheckState.PASS,
        "Le fond dédié respecte la marge maximale de 5 secondes autour des voix.",
    )



def _check_boundary_voice_bed(
    beds: list[TimelineSegment], voices: list[TimelineSegment],
) -> ValidationCheck:
    """Vérifie que le fond dédié couvre toute la première et la dernière voix."""
    if not voices:
        return ValidationCheck(
            "boundary_voice_bed", "Fonds dédiés des voix de début et de fin",
            CheckState.BLOCKED, "Aucune intervention vocale ne peut être accompagnée.",
        )

    boundary_voices = [(1, voices[0])]
    if len(voices) > 1:
        boundary_voices.append((len(voices), voices[-1]))

    for number, voice in boundary_voices:
        cursor = voice.start_ms
        for bed in sorted(beds, key=lambda segment: segment.start_ms):
            if bed.end_ms <= cursor:
                continue
            if bed.start_ms > cursor:
                break
            cursor = max(cursor, bed.end_ms)
            if cursor >= voice.end_ms:
                break
        if cursor < voice.end_ms:
            return ValidationCheck(
                "boundary_voice_bed", "Fonds dédiés des voix de début et de fin",
                CheckState.BLOCKED,
                f"Le fond dédié ne couvre pas toute la voix {number}. La première et la dernière intervention doivent rester accompagnées par ce fond pendant toute leur durée.",
            )

    return ValidationCheck(
        "boundary_voice_bed", "Fonds dédiés des voix de début et de fin",
        CheckState.PASS,
        "Le fond dédié couvre toute la première et toute la dernière intervention.",
    )
