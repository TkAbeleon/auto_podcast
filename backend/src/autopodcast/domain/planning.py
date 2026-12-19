"""Planificateur de timeline pour le profil 01 « Alternance voix / chants ».

Algorithme déterministe : aucune IA, aucune aléatoire. À partir des durées
et niveaux RMS mesurés (interventions vocales et chants), des génériques,
du fond dédié et des réglages de l'épisode, il calcule les positions finales
en respectant les règles temporelles absolues du profil :

- A : le chant N commence strictement après le début de la voix N ;
- B : la voix N se termine avant la fin du chant N ;
- C : chaque chant joue au moins 30 secondes continues sans aucune voix ;
- D : le chant N se termine avant la fin de la voix N+1 ;
- E : aucun chevauchement ni crossfade entre deux chants ;
- F : l'ordre des voix est conservé, la voix N+1 commence au moins 30 s
  après la fin de la voix N ;
- G : le chant est atténué sous la voix et remonte quand la voix se termine.

Planification globale (v0.3) : toutes les contraintes sont des bornes
inférieures (« x ≥ y + c »). Le calendrier **minimal** s'obtient donc en
plaçant chaque élément le plus tôt possible, et il minimise la durée totale.
Un paramètre de relâchement ρ ∈ [0, 1] (0 = chevauchements maximaux,
1 = chaque chant joué seul avant la voix suivante) permet ensuite de se
rapprocher de la durée idéale : la durée est monotone en ρ, et la recherche
dichotomique est déterministe. Voir la section 8 du document du profil.

Un validateur indépendant (``check_timeline_constraints``) revérifie la
géométrie produite : le moteur signale les conflits au lieu de violer une
règle. Les choix d'implémentation (délai d'entrée des chants, marges
effectives) sont documentés dans
docs/conception/profils/01-alternance-voix-chants.md.

Les silences-marqueurs de 20 secondes de la source n'apparaissent jamais
ici : le planificateur reçoit uniquement les interventions déjà extraites.
"""

from dataclasses import dataclass
import math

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
BED_MIN_SOURCE_MS = 1_000      # Un fond dédié plus court qu'une seconde ne peut pas être répété proprement.
BED_MIN_SEGMENT_MS = 500       # Pas de relais de fond dédié plus court (inaudible).
BED_JOINT_FADE_MS = 5          # Fondu de chaque côté d'un raccord entre deux répétitions du fond.
RHO_SCALE = 1_000_000          # Résolution du paramètre de relâchement.


@dataclass(frozen=True, slots=True)
class PlanningInputs:
    """Durées réelles et niveaux RMS des médias disponibles."""

    voice_durations_ms: tuple[int, ...]
    song_durations_ms: tuple[int, ...]
    jingle_in_ms: int | None
    jingle_out_ms: int | None
    bed_ms: int | None
    voice_rms_dbfs: tuple[float, ...] = ()
    song_rms_dbfs: tuple[float, ...] = ()
    bed_rms_dbfs: float | None = None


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
    elif inputs.bed_ms < BED_MIN_SOURCE_MS:
        checks.append(ValidationCheck(
            "bed_present", "Fond dédié exploitable", CheckState.BLOCKED,
            "Le fond dédié dure moins d'une seconde : il ne peut pas être répété proprement "
            "pour couvrir une voix.",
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

    decision = _choose_relaxation(inputs, settings)
    segments = _place_segments(inputs, settings, decision.rho)
    checks.extend(check_timeline_constraints(
        segments,
        song_entry_delay_ms=_ms(settings.song_entry_delay_s),
        bed_source_ms=inputs.bed_ms,
    ))
    checks.append(_check_song_source_integrity(segments, inputs))
    checks.append(_check_voice_source_integrity(segments, inputs))
    checks.append(_check_jingles(segments, inputs))
    checks.append(_check_bed_coverage(segments, inputs))
    checks.append(_duration_check(segments, settings, inputs, decision))

    total = max((segment.end_ms for segment in segments), default=0)
    return TimelinePlan(
        profile_id="alternance-voix-chants",
        segments=tuple(segments),
        checks=tuple(checks),
        total_duration_ms=total,
    )


# ---------------------------------------------------------------------------
# Calendrier global : positions des voix et des chants.
# ---------------------------------------------------------------------------

@dataclass(frozen=True, slots=True)
class _Schedule:
    voices: tuple[tuple[int, int], ...]
    songs: tuple[tuple[int, int], ...]
    total_ms: int
    # (numéro de séquence, contrainte dominante, temps ajouté à l'espacement de 30 s)
    binding: tuple[tuple[int, str, int], ...] = ()


@dataclass(frozen=True, slots=True)
class _Decision:
    rho: int
    min_total_ms: int
    max_total_ms: int
    ideal_ms: int
    binding: tuple[tuple[int, str, int], ...]


def _schedule(inputs: PlanningInputs, settings: MontageSettings, rho: int) -> _Schedule:
    """Calendrier des voix et des chants pour un relâchement ρ (en millionièmes).

    Pour chaque séquence voix N / chant N / voix N+1, les bornes inférieures sont :
    - début du chant : ≥ début voix N + délai d'entrée (A), ≥ fin du chant N-1 + 1 s (E),
      assez tôt pour que le chant dure au-delà de la voix N + 30 s (B, C) ;
    - début de la voix N+1 : ≥ fin voix N + 30 s (F), ≥ début du chant seul + 30 s (C),
      assez tard pour que le chant se termine avant la fin de la voix N+1 (D).
    ρ = 0 choisit la borne la plus basse (calendrier minimal exact) ; ρ = 1 place le
    chant après la voix et la voix suivante à la fin du chant (calendrier séquentiel).
    """
    voice_ms = inputs.voice_durations_ms
    song_ms = inputs.song_durations_ms
    entry_ms = _ms(settings.song_entry_delay_s)
    lead_ms = min(_ms(settings.bed_lead_in_s), BED_MAX_MARGIN_MS)
    tail_ms = min(_ms(settings.bed_tail_out_s), BED_MAX_MARGIN_MS)

    voices: list[tuple[int, int]] = []
    songs: list[tuple[int, int]] = []
    binding: list[tuple[int, str, int]] = []
    start = (inputs.jingle_in_ms or 0) + lead_ms
    previous_song_end: int | None = None

    for index, duration in enumerate(voice_ms):
        end = start + duration
        voices.append((start, end))
        if index + 1 >= len(voice_ms):
            break
        if index < len(song_ms):
            length = song_ms[index]
            after_previous = previous_song_end + SONG_GAP_MS if previous_song_end is not None else 0
            entry_floor = start + entry_ms
            # Première voix : le fond dédié occupe au moins la moitié avant le relais au chant.
            if index == 0:
                entry_floor = max(entry_floor, start + (duration + 1) // 2)
            floor_start = max(entry_floor, after_previous)
            earliest = max(floor_start, end + MIN_SONG_SOLO_MS - length, end - length + 1)
            latest = max(floor_start, end + 1)
            song_start = earliest + (latest - earliest) * rho // RHO_SCALE
            song_end = song_start + length
            songs.append((song_start, song_end))
            candidates = {
                "solo_30s": max(song_start, end) + MIN_SONG_SOLO_MS,
                "song_ends_before_next_voice_end": song_end - voice_ms[index + 1] + 1,
                "voice_gap_30s": end + MIN_VOICE_GAP_MS,
            }
            low = max(candidates.values())
            # Dernière transition : la dernière voix est exclusivement sur fond dédié.
            if index == len(voice_ms) - 2:
                low = max(low, song_end)
            high = max(low, song_end)
            next_start = low + (high - low) * rho // RHO_SCALE
            if rho == 0:
                dominant = max(candidates, key=lambda name: (candidates[name], name))
                binding.append((index + 1, dominant, next_start - (end + MIN_VOICE_GAP_MS)))
            previous_song_end = song_end
        else:
            next_start = end + MIN_VOICE_GAP_MS
        start = next_start

    total = voices[-1][1] + tail_ms + (inputs.jingle_out_ms or 0)
    return _Schedule(tuple(voices), tuple(songs), total, tuple(binding))


def _choose_relaxation(inputs: PlanningInputs, settings: MontageSettings) -> _Decision:
    """Choisit ρ pour approcher la durée idéale sans sortir des durées légales.

    La durée légale minimale (ρ = 0) et la durée séquentielle (ρ = 1) bornent les
    calendriers explorés ; la cible idéale est ramenée dans cet intervalle. Recherche
    dichotomique déterministe (la durée est monotone en ρ).
    """
    low = _schedule(inputs, settings, 0)
    high = _schedule(inputs, settings, RHO_SCALE)
    target_min = _ms(settings.target_duration_min_s)
    target_max = _ms(settings.target_duration_max_s)
    ideal = min(max(_ms(settings.target_duration_ideal_s), target_min), target_max)
    wanted = min(max(ideal, low.total_ms), high.total_ms)

    if wanted <= low.total_ms:
        rho = 0
    elif wanted >= high.total_ms:
        rho = RHO_SCALE
    else:
        left, right = 0, RHO_SCALE
        while right - left > 1:
            middle = (left + right) // 2
            if _schedule(inputs, settings, middle).total_ms < wanted:
                left = middle
            else:
                right = middle
        below = abs(_schedule(inputs, settings, left).total_ms - wanted)
        above = abs(_schedule(inputs, settings, right).total_ms - wanted)
        rho = left if below <= above else right
    return _Decision(rho, low.total_ms, high.total_ms, ideal, low.binding)


def _place_segments(
    inputs: PlanningInputs, settings: MontageSettings, rho: int = 0,
) -> list[TimelineSegment]:
    """Construit les segments de la timeline à partir du calendrier global."""
    schedule = _schedule(inputs, settings, rho)
    voices = list(schedule.voices)
    songs = list(schedule.songs)
    bed_tail_ms = min(_ms(settings.bed_tail_out_s), BED_MAX_MARGIN_MS)
    segments: list[TimelineSegment] = []

    if inputs.jingle_in_ms:
        segments.append(TimelineSegment(
            kind=SegmentKind.JINGLE_IN, start_ms=0, end_ms=inputs.jingle_in_ms,
            label="Générique d'ouverture", media_id=None, protected=True,
            source_end_ms=inputs.jingle_in_ms,
        ))

    segments.extend(_plan_bed_segments(voices, songs, inputs, settings))

    cleaned_cursor = 0
    for number, (start, end) in enumerate(voices, start=1):
        duration = end - start
        segments.append(TimelineSegment(
            kind=SegmentKind.VOICE, start_ms=start, end_ms=end,
            label=f"Voix {number}", source_start_ms=cleaned_cursor,
            source_end_ms=cleaned_cursor + duration,
        ))
        cleaned_cursor += duration

    for number, (start, end) in enumerate(songs, start=1):
        gain_intervals = _song_duck_gain_intervals_db(
            number, start, end, voices, inputs, settings
        )
        segments.append(TimelineSegment(
            kind=SegmentKind.SONG, start_ms=start, end_ms=end,
            label=f"Chant {number}", media_id=None, source_end_ms=end - start,
            duck_gain_db=min((gain for _, _, gain in gain_intervals), default=None),
            duck_intervals_ms=tuple((a, b) for a, b, _ in gain_intervals),
            duck_gain_intervals_db=gain_intervals,
        ))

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


def _adaptive_background_gain_db(
    background_rms_dbfs: float | None,
    voice_rms_dbfs: float | None,
    fallback_attenuation_db: float,
    margin_db: float,
    minimum_attenuation_db: float = -1.0,
    maximum_attenuation_db: float = -30.0,
) -> float:
    """Calcule le gain du fond en privilégiant nettement l'intelligibilité de la voix.

    Le fond suit la marge RMS cible et l'atténuation est plafonnée à 30 dB :
    même pour une source très forte, une présence musicale résiduelle est conservée.
    """
    if (
        background_rms_dbfs is None
        or voice_rms_dbfs is None
        or not math.isfinite(background_rms_dbfs)
        or not math.isfinite(voice_rms_dbfs)
    ):
        return max(maximum_attenuation_db, min(minimum_attenuation_db, fallback_attenuation_db))
    # RMS après gain = RMS du fond + gain. Le chant n'est jamais amplifié.
    # Le plafond évite de supprimer totalement le fond du mixage.
    required_gain_db = voice_rms_dbfs - margin_db - background_rms_dbfs
    return max(maximum_attenuation_db, min(minimum_attenuation_db, required_gain_db))


def _song_duck_gain_intervals_db(
    song_number: int,
    song_start: int,
    song_end: int,
    voices: list[tuple[int, int]],
    inputs: PlanningInputs,
    settings: MontageSettings,
) -> tuple[tuple[int, int, float], ...]:
    """Calcule un gain adapté pour chaque portion de chant sous une intervention."""
    song_index = song_number - 1
    song_level = (
        inputs.song_rms_dbfs[song_index]
        if song_index < len(inputs.song_rms_dbfs)
        else None
    )
    intervals: list[tuple[int, int, float]] = []
    for voice_index in (song_index, song_index + 1):
        if voice_index >= len(voices):
            break
        voice_start, voice_end = voices[voice_index]
        overlap_start = max(song_start, voice_start)
        overlap_end = min(song_end, voice_end)
        if overlap_start >= overlap_end:
            continue
        voice_level = (
            inputs.voice_rms_dbfs[voice_index]
            if voice_index < len(inputs.voice_rms_dbfs)
            else None
        )
        gain_db = _adaptive_background_gain_db(
            song_level,
            voice_level,
            settings.song_duck_attenuation_db,
            settings.voice_background_margin_db,
            settings.song_duck_min_attenuation_db,
        )
        intervals.append((overlap_start, overlap_end, gain_db))
    return tuple(intervals)


def _bed_gain_for_interval(
    voice_index: int,
    inputs: PlanningInputs,
    settings: MontageSettings,
) -> float:
    voice_level = (
        inputs.voice_rms_dbfs[voice_index]
        if voice_index < len(inputs.voice_rms_dbfs)
        else None
    )
    # Même ducking RMS modéré que les chants, avec une atténuation de secours
    # propre au fond dédié si l'une des deux mesures est indisponible.
    return _adaptive_background_gain_db(
        inputs.bed_rms_dbfs,
        voice_level,
        settings.bed_attenuation_db,
        settings.voice_background_margin_db,
    )


def _plan_bed_segments(
    voices: list[tuple[int, int]],
    songs: list[tuple[int, int]],
    inputs: PlanningInputs,
    settings: MontageSettings,
) -> list[TimelineSegment]:
    """Relais exclusif du fond dédié et des chants ; aucune superposition."""
    lead_ms = min(_ms(settings.bed_lead_in_s), BED_MAX_MARGIN_MS)
    tail_ms = min(_ms(settings.bed_tail_out_s), BED_MAX_MARGIN_MS)
    last_number = len(voices)
    floor = inputs.jingle_in_ms or 0
    intervals: list[tuple[int, int, int]] = []

    for number, (v_start, v_end) in enumerate(voices, start=1):
        if number == 1 and number == last_number:
            intervals.append((max(v_start - lead_ms, floor), v_end + tail_ms, number - 1))
            continue
        if number == 1:
            begin = max(v_start - lead_ms, floor)
            first_song_start = songs[0][0] if songs else v_end + tail_ms
            end = min(v_end + tail_ms, first_song_start)
            intervals.append((begin, end, number - 1))
            continue
        if number == last_number:
            # La dernière voix ne commence qu'après la fin du dernier chant.
            last_song_end = max((song_end for _, song_end in songs), default=0)
            begin = max(v_start - lead_ms, floor, last_song_end)
            intervals.append((begin, v_end + tail_ms, number - 1))
            continue

        cursor = max(v_start - lead_ms, floor)
        for song_start, song_end in sorted(songs):
            if song_end <= cursor or song_start >= v_end:
                continue
            if song_start > cursor:
                intervals.append((cursor, song_start, number - 1))
            cursor = max(cursor, song_end)
        if cursor < v_end:
            intervals.append((cursor, v_end, number - 1))

    segments: list[TimelineSegment] = []
    previous_end = 0
    for begin, end, voice_index in intervals:
        begin = max(begin, previous_end)
        if end - begin < BED_MIN_SEGMENT_MS and not _is_boundary_interval(begin, end, voices):
            continue
        gain_db = _bed_gain_for_interval(voice_index, inputs, settings)
        segments.extend(_split_bed_interval(begin, end, inputs.bed_ms or 0, gain_db))
        previous_end = end
    return segments


def _is_boundary_interval(begin: int, end: int, voices: list[tuple[int, int]]) -> bool:
    for number in {1, len(voices)}:
        v_start, v_end = voices[number - 1]
        if begin <= v_start and end >= v_end:
            return True
    return False


def _split_bed_interval(
    begin: int, end: int, bed_ms: int, gain_db: float,
) -> list[TimelineSegment]:
    """Découpe un intervalle de fond en portions consécutives de la source."""
    pieces: list[TimelineSegment] = []
    cursor = begin
    repeat = 1
    while cursor < end:
        length = min(bed_ms, end - cursor)
        label = "Fond dédié" if repeat == 1 else f"Fond dédié (répétition {repeat})"
        pieces.append(TimelineSegment(
            kind=SegmentKind.BED, start_ms=cursor, end_ms=cursor + length, label=label,
            gain_db=gain_db, source_start_ms=0, source_end_ms=length,
        ))
        cursor += length
        repeat += 1
    return pieces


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


_BINDING_LABELS = {
    "voice_gap_30s": "espacement minimal de 30 s entre voix (règle F)",
    "solo_30s": "30 s continues de chant seul (règle C)",
    "song_ends_before_next_voice_end": "fin du chant avant la fin de la voix suivante (règle D)",
}


def _duration_check(
    segments: list[TimelineSegment], settings: MontageSettings, inputs: PlanningInputs,
    decision: _Decision,
) -> ValidationCheck:
    """Compare la durée calculée à la cible et explique les cas impossibles."""
    total_ms = max((segment.end_ms for segment in segments), default=0)
    voice_ms = sum(inputs.voice_durations_ms)
    songs_ms = sum(inputs.song_durations_ms)
    jingles_ms = (inputs.jingle_in_ms or 0) + (inputs.jingle_out_ms or 0)
    source_summary = (
        f"Sources mesurées : voix {_format_duration(voice_ms)}, chants {_format_duration(songs_ms)} "
        f"({len(inputs.song_durations_ms)} titre(s)), génériques {_format_duration(jingles_ms)}."
    )
    target_min_ms = _ms(settings.target_duration_min_s)
    target_max_ms = _ms(settings.target_duration_max_s)
    window = f"{_format_duration(target_min_ms)} – {_format_duration(target_max_ms)}"
    bounds = (
        f"Durées légales possibles avec ces sources : de {_format_duration(decision.min_total_ms)} "
        f"(chevauchements maximaux) à {_format_duration(decision.max_total_ms)} (chaque chant joué "
        "seul avant la voix suivante)."
    )

    if decision.min_total_ms > target_max_ms:
        excess_ms = decision.min_total_ms - target_max_ms
        detail = (
            f"Durée cible impossible : le montage légal le plus court dure "
            f"{_format_duration(decision.min_total_ms)}, soit {_format_duration(excess_ms)} de plus "
            f"que le maximum ({window}). {source_summary} {_binding_explanation(decision, inputs)} "
            "Aucune règle n'est assouplie et aucun contenu n'est coupé : raccourcissez les "
            "interventions ou retirez des chants."
        )
        return ValidationCheck("duration_target", "Durée cible du programme",
                               CheckState.WARNING, detail)

    if decision.max_total_ms < target_min_ms:
        missing_ms = target_min_ms - decision.max_total_ms
        detail = (
            f"Durée calculée : {_format_duration(total_ms)}, inférieure à la plage annoncée "
            f"({window}) : même la durée maximale exploitable est insuffisante. "
            f"Il manque {_format_duration(missing_ms)} pour atteindre le minimum. {source_summary} "
            "Les chants sont utilisés intégralement ; aucun silence artificiel, boucle ou "
            "répétition de contenu ne sera ajouté. Ajoutez des médias audio suffisants pour "
            "atteindre la durée souhaitée."
        )
        return ValidationCheck("duration_target", "Durée cible du programme",
                               CheckState.WARNING, detail)

    ideal_gap = total_ms - decision.ideal_ms
    sign = "+" if ideal_gap >= 0 else "−"
    position = (
        f"Durée calculée : {_format_duration(total_ms)} (idéal {_format_duration(decision.ideal_ms)}, "
        f"écart {sign}{_format_duration(abs(ideal_gap))}), dans la plage annoncée ({window})."
    )
    state = CheckState.PASS if target_min_ms <= total_ms <= target_max_ms else CheckState.WARNING
    return ValidationCheck(
        "duration_target", "Durée cible du programme", state,
        f"{position} {bounds} {source_summary} Les chants sont conservés intégralement.",
    )


def _binding_explanation(decision: _Decision, inputs: PlanningInputs) -> str:
    """Résume les contraintes qui allongent le calendrier légal minimal."""
    voices = len(inputs.voice_durations_ms)
    base = f"Voix cumulées : {_format_duration(sum(inputs.voice_durations_ms))}, plus " \
           f"{max(voices - 1, 0)} espacement(s) de 30 s."
    totals: dict[str, tuple[int, int]] = {}
    for _, name, extra in decision.binding:
        count, seconds = totals.get(name, (0, 0))
        totals[name] = (count + 1, seconds + max(extra, 0))
    parts = [
        f"{count} séquence(s) limitée(s) par {_BINDING_LABELS[name]}"
        + (f" (+{_format_duration(extra)} au-delà des 30 s)" if extra > 0 else "")
        for name, (count, extra) in sorted(totals.items())
    ]
    return base + (" Contraintes responsables : " + " ; ".join(parts) + "." if parts else "")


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

def check_timeline_constraints(
    segments: list[TimelineSegment], *, song_entry_delay_ms: int = 0,
    bed_source_ms: int | None = None,
) -> list[ValidationCheck]:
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
    checks.append(_check_song_entry_delay(songs, voices, song_entry_delay_ms))
    checks.append(_check_voice_ends_before_song_end(songs, voices))
    checks.append(_check_song_solo(songs, voices))
    checks.append(_check_song_ends_before_next_voice_end(songs, voices))
    checks.append(_check_no_song_overlap(songs))
    checks.append(_check_bed_margins(beds, voices))
    checks.append(_check_boundary_voice_bed(beds, voices))
    checks.append(_check_bed_no_overlap(beds))
    checks.append(_check_bed_song_exclusivity(beds, songs, voices))
    if bed_source_ms is not None:
        checks.append(_check_bed_duplication(beds, bed_source_ms))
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
                f"Le chant {number} doit se terminer avant une voix suivante : aucune n'existe.",
            )
        next_voice = voices[number]
        if number == len(voices) - 1:
            if song.end_ms > next_voice.start_ms:
                return ValidationCheck(
                    "song_ends_before_next_voice_end", f"Fin du chant {number}",
                    CheckState.BLOCKED,
                    "Le dernier chant doit être terminé avant le début de la dernière voix : "
                    "cette voix est accompagnée exclusivement par le fond dédié.",
                )
        elif song.end_ms >= next_voice.end_ms:
            return ValidationCheck(
                "song_ends_before_next_voice_end", f"Fin du chant {number}", CheckState.BLOCKED,
                f"Le chant {number} doit se terminer avant la fin de la voix {number + 1}.",
            )
    return ValidationCheck(
        "song_ends_before_next_voice_end", "Fin des chants", CheckState.PASS,
        "Les chants intermédiaires se terminent avant la fin de la voix suivante ; "
        "le dernier chant se termine avant le début de la dernière voix.",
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
    """Première voix : première moitié sous fond ; dernière : voix entière sous fond."""
    if not voices:
        return ValidationCheck(
            "boundary_voice_bed", "Fonds dédiés des voix de début et de fin",
            CheckState.BLOCKED, "Aucune intervention vocale ne peut être accompagnée.",
        )

    def covered_until(start: int, end: int) -> int:
        cursor = start
        for bed in sorted(beds, key=lambda segment: segment.start_ms):
            if bed.end_ms <= cursor:
                continue
            if bed.start_ms > cursor:
                break
            cursor = max(cursor, bed.end_ms)
            if cursor >= end:
                break
        return cursor

    first = voices[0]
    first_half_end = first.start_ms + (first.duration_ms + 1) // 2
    if covered_until(first.start_ms, first_half_end) < first_half_end:
        return ValidationCheck(
            "boundary_voice_bed", "Fond dédié de la première voix", CheckState.BLOCKED,
            "Le fond dédié doit couvrir au minimum la première moitié de la première voix "
            "avant le relais éventuel au chant.",
        )

    last = voices[-1]
    if covered_until(last.start_ms, last.end_ms) < last.end_ms:
        return ValidationCheck(
            "boundary_voice_bed", "Fond dédié de la dernière voix", CheckState.BLOCKED,
            "La dernière voix doit être couverte intégralement par le fond dédié, sans chant.",
        )

    return ValidationCheck(
        "boundary_voice_bed", "Fonds dédiés des voix de début et de fin",
        CheckState.PASS,
        "La première moitié de la première voix est sous fond dédié ; la dernière voix est "
        "couverte intégralement par le fond dédié.",
    )


def _check_song_entry_delay(
    songs: list[TimelineSegment], voices: list[TimelineSegment], delay_ms: int,
) -> ValidationCheck:
    for number, song in enumerate(songs, start=1):
        if number <= len(voices) and song.start_ms < voices[number - 1].start_ms + delay_ms:
            return ValidationCheck(
                "song_entry_delay", f"Délai d'entrée du chant {number}", CheckState.BLOCKED,
                f"Le chant {number} commence moins de {delay_ms / 1000.0:.1f} s après le début "
                f"de la voix {number} (réglage song_entry_delay_s).",
            )
    return ValidationCheck(
        "song_entry_delay", "Délai d'entrée des chants", CheckState.PASS,
        f"Chaque chant commence au moins {delay_ms / 1000.0:.1f} s après le début de sa voix.",
    )


def _check_bed_no_overlap(beds: list[TimelineSegment]) -> ValidationCheck:
    ordered = sorted(beds, key=lambda segment: segment.start_ms)
    for previous, current in zip(ordered, ordered[1:]):
        if current.start_ms < previous.end_ms:
            return ValidationCheck(
                "bed_no_overlap", "Fond dédié sans superposition", CheckState.BLOCKED,
                "Deux portions du fond dédié se superposent : le niveau du fond serait augmenté.",
            )
    return ValidationCheck(
        "bed_no_overlap", "Fond dédié sans superposition", CheckState.PASS,
        "Les portions du fond dédié (et leurs répétitions) ne se superposent jamais.",
    )


def _check_bed_song_exclusivity(
    beds: list[TimelineSegment], songs: list[TimelineSegment], voices: list[TimelineSegment],
) -> ValidationCheck:
    """Interdit toute superposition temporelle entre le fond dédié et un chant."""
    for bed in beds:
        for song in songs:
            overlap_start = max(bed.start_ms, song.start_ms)
            overlap_end = min(bed.end_ms, song.end_ms)
            if overlap_start < overlap_end:
                return ValidationCheck(
                    "bed_song_exclusivity", "Exclusivité fond dédié / chant", CheckState.BLOCKED,
                    "Le fond dédié et un chant se chevauchent. Ils doivent se relayer sans "
                    "aucun instant de superposition, y compris pendant la première et la dernière voix.",
                )
    return ValidationCheck(
        "bed_song_exclusivity", "Exclusivité fond dédié / chant", CheckState.PASS,
        "Le fond dédié et les chants ne se chevauchent jamais.",
    )


def _check_bed_duplication(beds: list[TimelineSegment], bed_source_ms: int) -> ValidationCheck:
    """Chaque portion lit la source depuis son début, sans étirement ni silence ajouté."""
    repeats = 0
    for bed in beds:
        if (bed.source_start_ms != 0 or bed.source_end_ms != bed.duration_ms
                or bed.duration_ms > bed_source_ms):
            return ValidationCheck(
                "bed_duplication", "Duplication du fond dédié", CheckState.BLOCKED,
                "Une portion du fond dédié n'est pas une lecture directe de sa source "
                "(étirement, ralentissement ou durée supérieure à la source).",
            )
        if bed.duration_ms == bed_source_ms:
            repeats += 1
    return ValidationCheck(
        "bed_duplication", "Duplication du fond dédié", CheckState.PASS,
        f"{len(beds)} portion(s) du fond dédié, toutes lues à vitesse normale depuis le début "
        "de la source ; la source est répétée bord à bord quand elle est trop courte.",
    )


def _check_voice_source_integrity(
    segments: list[TimelineSegment], inputs: PlanningInputs,
) -> ValidationCheck:
    voices = sorted((s for s in segments if s.kind is SegmentKind.VOICE), key=lambda s: s.start_ms)
    cursor = 0
    if len(voices) != len(inputs.voice_durations_ms):
        return ValidationCheck(
            "voice_source_integrity", "Intégrité des voix", CheckState.BLOCKED,
            "Le nombre de voix planifiées ne correspond pas aux interventions segmentées.",
        )
    for number, (voice, duration) in enumerate(zip(voices, inputs.voice_durations_ms), start=1):
        if (voice.duration_ms != duration or voice.source_start_ms != cursor
                or voice.source_end_ms != cursor + duration):
            return ValidationCheck(
                "voice_source_integrity", f"Intégrité de la voix {number}", CheckState.BLOCKED,
                f"La voix {number} n'est pas conservée intégralement et dans l'ordre de la source.",
            )
        cursor += duration
    return ValidationCheck(
        "voice_source_integrity", "Intégrité des voix", CheckState.PASS,
        "Toutes les interventions vocales sont conservées intégralement et dans leur ordre.",
    )


def _check_jingles(segments: list[TimelineSegment], inputs: PlanningInputs) -> ValidationCheck:
    jin = [s for s in segments if s.kind is SegmentKind.JINGLE_IN]
    jout = [s for s in segments if s.kind is SegmentKind.JINGLE_OUT]
    voices = [s for s in segments if s.kind is SegmentKind.VOICE]
    ok = (
        len(jin) == 1 and len(jout) == 1 and bool(voices)
        and jin[0].protected and jout[0].protected
        and jin[0].start_ms == 0 and jin[0].duration_ms == inputs.jingle_in_ms
        and jout[0].duration_ms == inputs.jingle_out_ms
        and jin[0].end_ms <= min(v.start_ms for v in voices)
        and jout[0].start_ms >= max(v.end_ms for v in voices)
    )
    if not ok:
        return ValidationCheck(
            "jingles_integrity", "Génériques protégés", CheckState.BLOCKED,
            "Un générique est absent, modifié, ou n'est pas à son emplacement éditorial.",
        )
    return ValidationCheck(
        "jingles_integrity", "Génériques protégés", CheckState.PASS,
        "Les génériques d'ouverture et de fin sont intacts et à leur place éditoriale.",
    )


def _check_bed_coverage(segments: list[TimelineSegment], inputs: PlanningInputs) -> ValidationCheck:
    beds = [s for s in segments if s.kind is SegmentKind.BED]
    voices = [s for s in segments if s.kind is SegmentKind.VOICE]
    bed_ms = inputs.bed_ms or 0
    longest_run = 0
    run_start = run_end = None
    for bed in sorted(beds, key=lambda s: s.start_ms):
        if run_end is not None and bed.start_ms == run_end:
            run_end = bed.end_ms
        else:
            run_start, run_end = bed.start_ms, bed.end_ms
        longest_run = max(longest_run, run_end - run_start)
    repeats = sum(1 for bed in beds if bed.label != "Fond dédié")
    detail = (
        f"Fond dédié de {_format_duration(bed_ms)} ; plus longue couverture continue "
        f"{_format_duration(longest_run)}"
        + (f", obtenue en répétant le fond ({repeats} répétition(s), sans accélération ni silence ajouté)."
           if repeats else ".")
    )
    return ValidationCheck("bed_coverage", "Couverture du fond dédié",
                           CheckState.PASS if voices else CheckState.BLOCKED, detail)
