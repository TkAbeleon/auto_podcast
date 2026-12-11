"""Montage automatique d'un épisode : timeline + rendu audio (tâche longue).

Séquence du traitement, exécutée hors de la requête HTTP :

1. vérification des prérequis (voix off importée) ;
2. segmentation de la voix off si la piste nettoyée est absente ;
3. préparation des sources : rééchantillonnage déterministe à la fréquence
   du projet quand c'est nécessaire (copies dans work/audio, sources intactes) ;
4. calcul de la timeline par le planificateur du profil, avec rapport de
   validation ;
5. si conflit bloquant : sauvegarde de la timeline et de l'état « conflit
   détecté », sans rendu ;
6. sinon : rendu du mélange par blocs, sortie dans output/, état « terminé ».

La progression réelle est rapportée à chaque étape et à chaque bloc de mixage.
Les bornes des interventions segmentées sont persistées dans
``work/voice_off_segments.json`` : la timeline reste reconstruisible après
redémarrage sans relancer la segmentation.
"""

from collections.abc import Callable
import re
from dataclasses import replace
import json
import logging
from pathlib import Path
from typing import Any

from autopodcast.application.episodes import EpisodeService
from autopodcast.application.errors import ApplicationError, ConflictError
from autopodcast.application.media import MediaService
from autopodcast.application.segment_voice_off import segment_voice_off
from autopodcast.application.tasks import TaskManager
from autopodcast.domain.episode import EpisodeStatus
from autopodcast.domain.media import MediaItem, MediaRole
from autopodcast.domain.montage import MontageSettings
from autopodcast.domain.profiles import SESSIONS_VOIX_OFF
from autopodcast.domain.planning import PlanningInputs, plan_alternance_timeline
from autopodcast.domain.timeline import CheckState, SegmentKind, TimelinePlan, TimelineSegment, ValidationCheck
from autopodcast.domain.voice_off import MINIMUM_VOICE_GAP_MS
from autopodcast.infrastructure.audio.audio_analysis import (
    ensure_at_sample_rate, ensure_soundfile_compatible, measure_rms_dbfs, probe_audio,
)
from autopodcast.infrastructure.audio.mixer import RenderSources, TimelineRenderer
from autopodcast.infrastructure.audio.voice_off_segmenter import (
    SilenceMarkerSettings,
    VoiceOffAudioSegmenter,
)

logger = logging.getLogger(__name__)

TASK_KIND = "montage_render"

ProgressCallback = Callable[[float, str], None]


class MontageService:
    def __init__(
        self, episodes: EpisodeService, media: MediaService, tasks: TaskManager,
        default_threshold_dbfs: float,
    ) -> None:
        self._episodes = episodes
        self._media = media
        self._tasks = tasks
        self._default_threshold = default_threshold_dbfs

    def start_montage(self, episode_id: str) -> Any:
        episode = self._episodes.get_episode(episode_id)
        if self._media.find_by_role(episode_id, MediaRole.VOICE_OFF) is None:
            raise ConflictError(
                "voice_off_missing", "Importez d'abord la source de voix off de cet épisode."
            )
        if episode.profile_id == SESSIONS_VOIX_OFF.id:
            if self._media.find_by_role(episode_id, MediaRole.OPENING_JINGLE) is None:
                raise ConflictError("opening_jingle_missing", "Importez le générique d'ouverture du profil 02.")
            if self._media.find_by_role(episode_id, MediaRole.ENDING_JINGLE) is None:
                raise ConflictError("ending_jingle_missing", "Importez le générique de fermeture du profil 02.")
        settings = episode.montage_settings
        logger.info(
            "Montage demandé : épisode=%s profil=%s marge_voix_fond=%.1f dB ducking_secours=%.1f dB",
            episode_id, episode.profile_id, settings.voice_background_margin_db,
            settings.song_duck_attenuation_db,
        )

        def job(reporter: ProgressCallback) -> dict[str, Any]:
            return self._run_montage(episode_id, settings, reporter)

        self._episodes.set_status(episode_id, EpisodeStatus.RENDERING)
        return self._tasks.submit(TASK_KIND, episode_id, job)

    def _run_montage(
        self, episode_id: str, settings: MontageSettings, reporter: ProgressCallback,
    ) -> dict[str, Any]:
        try:
            episode = self._episodes.get_episode(episode_id)
            logger.info(
                "Traitement audio démarré : épisode=%s titre=%s profil=%s",
                episode_id, episode.title, episode.profile_id,
            )
            if episode.profile_id == SESSIONS_VOIX_OFF.id:
                return self._run_sessions_montage(episode_id, settings, reporter)

            # Profil 01 : voix off nettoyée (segmentation exécutée si nécessaire).
            voice_clean = self._ensure_voice_clean(episode_id, settings, reporter)

            # 3. Sources à la fréquence du projet.
            reporter(0.15, "Préparation des sources audio")
            sources, media_ids, songs = self._prepare_sources(episode_id, voice_clean, settings)
            reporter.log(
                f"Sources préparées à {settings.sample_rate} Hz : "
                f"{len(sources.songs)} chant(s), "
                f"générique d'ouverture {'présent' if sources.jingle_in else 'absent'}, "
                f"générique de fin {'présent' if sources.jingle_out else 'absent'}, "
                f"fond dédié {'présent' if sources.bed else 'absent'}."
            )

            # 4. Durées réelles et planification.
            reporter(0.35, "Calcul de la timeline")
            plan = self._plan_timeline(episode_id, settings, sources, media_ids, songs)
            self._media.artifacts.save_timeline(episode_id, plan)
            reporter.log(
                f"Timeline calculée : {len(plan.segments)} segment(s), "
                f"durée totale {plan.total_duration_ms / 1000.0:.1f} s."
            )
            logger.info(
                "Timeline calculée : épisode=%s segments=%d durée=%.2f min conflits_bloquants=%d avertissements=%d",
                episode_id, len(plan.segments), plan.total_duration_ms / 60_000.0,
                sum(check.state is CheckState.BLOCKED for check in plan.checks),
                sum(check.state is CheckState.WARNING for check in plan.checks),
            )

            if plan.has_blocking_conflicts:
                blocked = [check.label for check in plan.checks if check.state is CheckState.BLOCKED]
                conflict_message = (
                    "Conflits bloquants : " + "; ".join(blocked)
                    if blocked else "Conflits bloquants détectés."
                )
                reporter.log(conflict_message, level="warning")
                logger.warning(
                    "Rendu annulé : épisode=%s contrôles bloquants=%s",
                    episode_id,
                    ", ".join(check.check_id for check in plan.checks if check.state is CheckState.BLOCKED),
                )
                # 5. Conflit signalé, aucune règle violée, aucun rendu.
                self._episodes.set_status(episode_id, EpisodeStatus.CONFLICT_DETECTED)
                reporter(1.0, "Conflits détectés : correction requise")
                return {
                    "rendered": False,
                    "status": EpisodeStatus.CONFLICT_DETECTED.value,
                    "validation": [check.to_dict() for check in plan.checks],
                    "total_duration_ms": 0,
                    "message": "Le montage ne peut pas être rendu : corrigez les points bloquants.",
                }

            # 6. Rendu par blocs.
            reporter.log("Mixage du rendu final (par blocs, sans chargement complet en mémoire)")
            output = self._media.output_path(episode_id, "montage.wav")
            logger.info(
                "Rendu audio lancé : épisode=%s sortie=%s fréquence=%d Hz format=%s",
                episode_id, output.name, settings.sample_rate, settings.output_format,
            )
            renderer = TimelineRenderer(plan, sources, settings)
            result = renderer.render(
                output,
                progress=lambda fraction, message: reporter(0.4 + 0.58 * fraction, message),
            )
            self._persist_render_info(episode_id, result)
            reporter.log(
                f"Rendu disponible : montage.wav ({result['size_bytes']} octets, "
                f"crête {result['peak_dbfs']:.1f} dBFS) — téléchargement prêt.",
                level="success",
            )
            logger.info(
                "Rendu audio terminé : épisode=%s fichier=%s durée=%.2f min crête=%.2f dBFS taille=%d octets",
                episode_id, output.name, result["duration_ms"] / 60_000.0,
                result["peak_dbfs"], result["size_bytes"],
            )
            self._episodes.set_status(episode_id, EpisodeStatus.COMPLETED)
            reporter(1.0, "Montage terminé")
            return {
                "rendered": True,
                "status": EpisodeStatus.COMPLETED.value,
                "validation": [check.to_dict() for check in plan.checks],
                "total_duration_ms": plan.total_duration_ms,
                "output": {
                    "filename": output.name,
                    "size_bytes": result["size_bytes"],
                    "duration_ms": result["duration_ms"],
                    "sample_rate": result["sample_rate"],
                    "channels": result["channels"],
                    "peak_dbfs": result["peak_dbfs"],
                },
                "segments": len(plan.segments),
            }
        except ApplicationError as exc:
            logger.error(
                "Erreur applicative pendant le montage : épisode=%s code=%s message=%s",
                episode_id, exc.code, exc.message,
            )
            self._episodes.set_status(episode_id, EpisodeStatus.FAILED)
            raise
        except Exception as exc:
            logger.exception("Échec du montage de l'épisode %s", episode_id)
            self._episodes.set_status(episode_id, EpisodeStatus.FAILED)
            raise ApplicationError(
                "montage_failed", "Le montage a échoué pendant le traitement audio."
            ) from exc


    def _run_sessions_montage(self, episode_id: str, settings: MontageSettings, reporter: ProgressCallback) -> dict[str, Any]:
        """Génère un podcast autonome par section vocale (profil 02)."""
        voice = self._media.find_by_role(episode_id, MediaRole.VOICE_OFF)
        opening = self._media.find_by_role(episode_id, MediaRole.OPENING_JINGLE)
        ending = self._media.find_by_role(episode_id, MediaRole.ENDING_JINGLE)
        if not voice or not opening or not ending:
            raise ConflictError("profile_media_missing", "Le profil 02 exige la voix off et les deux génériques.")
        logger.info("Profil sessions voix off : début épisode=%s", episode_id)
        voice_clean = self._ensure_voice_clean(episode_id, settings, reporter)
        bounds = self._read_stored_segments(episode_id)
        logger.info("Profil sessions voix off : épisode=%s sessions_détectées=%d", episode_id, len(bounds))
        if not bounds:
            raise ApplicationError("segmentation_failed", "Aucune session vocale n'a été détectée.")
        reporter.log(
            f"{len(bounds)} session(s) vocale(s) détectée(s) : un podcast autonome sera généré par session."
        )
        audio_dir = self._media.work_path(episode_id, "audio_placeholder").parent / "audio"
        audio_dir.mkdir(parents=True, exist_ok=True)
        opening_path = ensure_at_sample_rate(self._media.source_path(opening), settings.sample_rate, audio_dir, opening.id)
        ending_path = ensure_at_sample_rate(self._media.source_path(ending), settings.sample_rate, audio_dir, ending.id)
        voice_path = ensure_at_sample_rate(voice_clean, settings.sample_rate, audio_dir, "sessions_voice")
        opening_ms = probe_audio(opening_path).duration_ms
        ending_ms = probe_audio(ending_path).duration_ms
        voice_ms = probe_audio(voice_path).duration_ms
        source_stem = re.sub(r"[^A-Za-z0-9_-]+", "_", Path(voice.original_filename).stem).strip("._-")[:64] or "session"
        outputs = []
        cursor = 0
        for index, item in enumerate(bounds, 1):
            duration = int(item["end_ms"]) - int(item["start_ms"])
            if duration <= 0 or cursor + duration > voice_ms + 50:
                raise ApplicationError("segmentation_inconsistent", "Les bornes vocales ne correspondent pas au fichier nettoyé.")
            voice_start = opening_ms
            voice_end = voice_start + duration
            end_ms = voice_end + ending_ms
            plan = TimelinePlan(
                profile_id=SESSIONS_VOIX_OFF.id,
                segments=(
                    TimelineSegment(SegmentKind.JINGLE_IN, 0, opening_ms, "Générique d'ouverture", media_id=opening.id, source_start_ms=0, source_end_ms=opening_ms, protected=True),
                    TimelineSegment(SegmentKind.VOICE, voice_start, voice_end, f"Session {index}", source_start_ms=cursor, source_end_ms=cursor + duration),
                    TimelineSegment(SegmentKind.JINGLE_OUT, voice_end, end_ms, "Générique de fermeture", media_id=ending.id, source_start_ms=0, source_end_ms=ending_ms, protected=True),
                ),
                checks=(
                    ValidationCheck("voice_integrity", "Voix intégrale", CheckState.PASS, "Section conservée intégralement."),
                    ValidationCheck("jingles_integrity", "Génériques protégés", CheckState.PASS, "Les deux génériques sont repris intégralement."),
                ),
                total_duration_ms=end_ms,
            )
            filename = f"{source_stem}_{index}.wav"
            output = self._media.output_path(episode_id, filename)
            rendered = TimelineRenderer(plan, RenderSources(jingle_in=opening_path, jingle_out=ending_path, voice_clean=voice_path), settings).render(
                output,
                progress=lambda fraction, message, n=index: reporter(
                    0.15 + 0.8 * ((n - 1 + fraction) / len(bounds)), f"Podcast {n}/{len(bounds)} : {message.lower()}"
                ),
            )
            outputs.append({"index": index, "filename": filename, "duration_ms": rendered["duration_ms"],
                            "size_bytes": rendered["size_bytes"], "sample_rate": rendered["sample_rate"],
                            "channels": rendered["channels"], "peak_dbfs": rendered["peak_dbfs"]})
            reporter.log(
                f"Podcast {index}/{len(bounds)} prêt : {filename} "
                f"({rendered['size_bytes']} octets, crête {rendered['peak_dbfs']:.1f} dBFS) — téléchargement prêt.",
                level="success",
            )
            cursor += duration
        logger.info(
            "Profil sessions voix off terminé : épisode=%s podcasts_générés=%d",
            episode_id, len(outputs),
        )
        manifest = {
            "profile_id": SESSIONS_VOIX_OFF.id,
            "output_count": len(outputs),
            "outputs": outputs,
            "total_duration_ms": sum(x["duration_ms"] for x in outputs),
        }
        path = self._media.output_path(episode_id, "montage.json")
        path.parent.mkdir(parents=True, exist_ok=True)
        tmp = path.with_suffix(".json.tmp")
        tmp.write_text(json.dumps(manifest, ensure_ascii=False, indent=2), encoding="utf-8")
        tmp.replace(path)
        self._episodes.set_status(episode_id, EpisodeStatus.COMPLETED)
        reporter(1.0, f"{len(outputs)} podcast(s) généré(s)")
        return {"rendered": True, "status": EpisodeStatus.COMPLETED.value, "profile_id": SESSIONS_VOIX_OFF.id,
                "output_count": len(outputs), "outputs": outputs,
                "total_duration_ms": sum(x["duration_ms"] for x in outputs)}

    def _ensure_voice_clean(
        self, episode_id: str, settings: MontageSettings, reporter: ProgressCallback,
    ) -> Path:
        cleaned = self._media.work_path(episode_id, "voice_off_clean.wav")
        episode = self._episodes.get_episode(episode_id)
        minimum_marker_ms = 7_000 if episode.profile_id == SESSIONS_VOIX_OFF.id else MINIMUM_VOICE_GAP_MS
        stored_data = self._read_segmentation_data(episode_id)
        stored = list(stored_data.get("segments", []))
        if cleaned.is_file() and stored:
            expected_duration = stored_data.get("cleaned_duration_ms")
            duration_matches = (
                expected_duration is not None
                and abs(probe_audio(cleaned).duration_ms - int(expected_duration)) <= 50
            )
            settings_match = (
                float(stored_data.get("silence_threshold_dbfs", 999.0)) == float(settings.silence_threshold_dbfs)
                and int(stored_data.get("minimum_marker_duration_ms", 0)) == minimum_marker_ms
            )
            if duration_matches and settings_match:
                logger.info(
                    "Segmentation réutilisée : épisode=%s interventions=%d durée_nettoyée=%.2f min",
                    episode_id, len(stored), probe_audio(cleaned).duration_ms / 60_000.0,
                )
                return cleaned

        logger.info(
            "Segmentation de la voix off : épisode=%s seuil=%.1f dBFS marqueur_min=%d ms",
            episode_id, settings.silence_threshold_dbfs, minimum_marker_ms,
        )
        reporter(0.05, "Segmentation de la voix off")
        voice = self._media.find_by_role(episode_id, MediaRole.VOICE_OFF)
        if voice is None:
            raise ConflictError("voice_off_missing", "Importez d'abord la source de voix off de cet épisode.")
        reporter.log(
            f"Segmentation de « {voice.original_filename} » (seuil {settings.silence_threshold_dbfs} dBFS)"
        )
        work_audio = self._media.work_path(episode_id, "audio_placeholder").parent / "audio"
        try:
            voice_source = ensure_soundfile_compatible(
                self._media.source_path(voice), work_audio, voice.id,
            )
            marker_settings = SilenceMarkerSettings(
                silence_threshold_dbfs=settings.silence_threshold_dbfs,
                minimum_marker_duration_ms=minimum_marker_ms,
            )
            result = segment_voice_off(voice_source, cleaned, marker_settings)
        except ValueError as exc:
            raise ApplicationError("segmentation_failed", str(exc)) from exc
        except (OSError, RuntimeError) as exc:
            logger.exception(
                "Lecture de la voix off impossible : épisode=%s fichier=%s chemin=%s détail=%s",
                episode_id, voice.original_filename, self._media.source_path(voice), exc,
            )
            raise ApplicationError(
                "audio_unreadable",
                f"Impossible de lire « {voice.original_filename} » : {exc}",
            ) from exc
        self._persist_segments(
            episode_id, result.track.segments, settings.silence_threshold_dbfs,
            minimum_marker_ms, result.cleaned_duration_ms,
        )
        reporter.log(
            f"Segmentation terminée : {len(result.track.segments)} intervention(s) conservée(s), "
            f"{result.removed_marker_duration_ms / 1000.0:.1f} s de marqueurs retirés.",
            level="success",
        )
        logger.info(
            "Segmentation terminée : épisode=%s interventions=%d durée_nettoyée=%.2f min",
            episode_id, len(result.track.segments), result.cleaned_duration_ms / 60_000.0,
        )
        return cleaned

    def _persist_render_info(self, episode_id: str, result: dict[str, Any]) -> None:
        """Mémorise les mesures du rendu pour une consultation rapide."""
        payload = {
            "filename": "montage.wav",
            "duration_ms": result["duration_ms"],
            "sample_rate": result["sample_rate"],
            "channels": result["channels"],
            "size_bytes": result["size_bytes"],
            "peak_dbfs": result["peak_dbfs"],
        }
        path = self._media.output_path(episode_id, "montage.json")
        path.parent.mkdir(parents=True, exist_ok=True)
        temporary = path.with_suffix(".json.tmp")
        temporary.write_text(json.dumps(payload, ensure_ascii=False, indent=2), encoding="utf-8")
        temporary.replace(path)

    def _persist_segments(
        self, episode_id: str, segments: tuple, threshold_dbfs: float,
        minimum_marker_duration_ms: int = MINIMUM_VOICE_GAP_MS, cleaned_duration_ms: int | None = None,
    ) -> None:
        payload = {
            "silence_threshold_dbfs": threshold_dbfs,
            "minimum_marker_duration_ms": minimum_marker_duration_ms,
            "cleaned_duration_ms": cleaned_duration_ms,
            "segments": [
                {"start_ms": segment.start_ms, "end_ms": segment.end_ms} for segment in segments
            ],
        }
        path = self._media.work_path(episode_id, "voice_off_segments.json")
        path.parent.mkdir(parents=True, exist_ok=True)
        temporary = path.with_suffix(".json.tmp")
        temporary.write_text(json.dumps(payload, ensure_ascii=False, indent=2), encoding="utf-8")
        temporary.replace(path)

    def _prepare_sources(
        self, episode_id: str, voice_clean: Path, settings: MontageSettings,
    ) -> tuple[RenderSources, dict[str, str | None], list[MediaItem]]:
        """Rééchantillonne si besoin et retourne les fichiers à la fréquence du projet."""
        work_audio = self._media.work_path(episode_id, "audio_placeholder").parent / "audio"
        work_audio.mkdir(parents=True, exist_ok=True)

        def prepared(source: Path, key: str) -> Path:
            return ensure_at_sample_rate(source, settings.sample_rate, work_audio, key)

        voice_item = self._media.find_by_role(episode_id, MediaRole.VOICE_OFF)
        jingle_in = self._media.find_by_role(episode_id, MediaRole.OPENING_JINGLE)
        jingle_out = self._media.find_by_role(episode_id, MediaRole.ENDING_JINGLE)
        bed = self._media.find_by_role(episode_id, MediaRole.DEDICATED_BED)
        songs = self._media.songs_in_order(episode_id)
        logger.info(
            "Préparation des médias : épisode=%s voix=%s générique_ouverture=%s générique_fin=%s fond_dédié=%s chants=%d",
            episode_id, bool(voice_item), bool(jingle_in), bool(jingle_out), bool(bed), len(songs),
        )

        media_ids: dict[str, str | None] = {
            "jingle_in": jingle_in.id if jingle_in else None,
            "jingle_out": jingle_out.id if jingle_out else None,
            "bed": bed.id if bed else None,
        }
        sources = RenderSources(
            jingle_in=prepared(self._media.source_path(jingle_in), jingle_in.id)
            if jingle_in else None,
            jingle_out=prepared(self._media.source_path(jingle_out), jingle_out.id)
            if jingle_out else None,
            bed=prepared(self._media.source_path(bed), bed.id) if bed else None,
            voice_clean=prepared(voice_clean, "voice_clean") if voice_item else None,
            songs=tuple(prepared(self._media.source_path(song), song.id) for song in songs),
        )
        return sources, media_ids, songs

    def _plan_timeline(
        self,
        episode_id: str,
        settings: MontageSettings,
        sources: RenderSources,
        media_ids: dict[str, str | None],
        songs: list[MediaItem],
    ) -> TimelinePlan:
        """Mesure les durées réelles des sources préparées et applique le profil."""
        def duration_ms(path: Path | None) -> int | None:
            if path is None:
                return None
            return probe_audio(path).duration_ms

        voice_durations = self._voice_durations(episode_id, sources.voice_clean)
        song_probes = tuple(probe_audio(path) for path in sources.songs)

        voice_levels: list[float] = []
        voice_item = self._media.find_by_role(episode_id, MediaRole.VOICE_OFF)
        stored_voice_bounds = self._read_stored_segments(episode_id)
        if voice_item is not None and voice_durations and len(stored_voice_bounds) == len(voice_durations):
            work_audio = self._media.work_path(episode_id, "audio_placeholder").parent / "audio"
            voice_source = ensure_soundfile_compatible(
                self._media.source_path(voice_item), work_audio, voice_item.id,
            )
            for bounds in stored_voice_bounds:
                voice_start_ms = int(bounds["start_ms"])
                voice_end_ms = int(bounds["end_ms"])
                if voice_end_ms <= voice_start_ms:
                    raise ApplicationError(
                        "voice_measurement_failed", "Une intervention vocale est vide après segmentation."
                    )
                voice_levels.append(measure_rms_dbfs(voice_source, voice_start_ms, voice_end_ms))

        inputs = PlanningInputs(
            voice_durations_ms=voice_durations,
            song_durations_ms=tuple(item.duration_ms for item in song_probes),
            jingle_in_ms=duration_ms(sources.jingle_in),
            jingle_out_ms=duration_ms(sources.jingle_out),
            bed_ms=duration_ms(sources.bed),
            voice_rms_dbfs=tuple(voice_levels),
            song_rms_dbfs=tuple(item.rms_dbfs for item in song_probes),
        )
        logger.info(
            "Mesures sources : épisode=%s voix=%d chants=%d rms_voix=%s rms_chants=%s",
            episode_id, len(voice_durations), len(song_probes),
            [round(value, 1) for value in voice_levels],
            [round(item.rms_dbfs, 1) for item in song_probes],
        )
        plan = plan_alternance_timeline(inputs, settings)
        for segment in plan.segments:
            if segment.kind is SegmentKind.SONG and segment.duck_gain_intervals_db:
                logger.info(
                    "Ducking calculé : épisode=%s %s gains=%s dB (marge cible=%.1f dB)",
                    episode_id, segment.label,
                    [round(gain, 1) for _, _, gain in segment.duck_gain_intervals_db],
                    settings.voice_background_margin_db,
                )

        # Association des fichiers réels aux segments (le planificateur ne
        # connaît que les durées).
        segments = []
        song_index = 0
        for segment in plan.segments:
            media_id = None
            if segment.kind is SegmentKind.JINGLE_IN:
                media_id = media_ids["jingle_in"]
            elif segment.kind is SegmentKind.JINGLE_OUT:
                media_id = media_ids["jingle_out"]
            elif segment.kind is SegmentKind.BED:
                media_id = media_ids["bed"]
            elif segment.kind is SegmentKind.SONG:
                if song_index < len(songs):
                    media_id = songs[song_index].id
                    song_index += 1
            segments.append(replace(segment, media_id=media_id))
        return replace(plan, segments=tuple(segments))

    def _voice_durations(self, episode_id: str, voice_clean: Path | None) -> tuple[int, ...]:
        """Durées des interventions, en ms, dans leur ordre d'enregistrement."""
        stored = self._read_stored_segments(episode_id)
        if stored:
            return tuple(
                int(segment["end_ms"]) - int(segment["start_ms"]) for segment in stored
            )
        # Fallback : analyse de détection seule (aucune écriture audio).
        voice = self._media.find_by_role(episode_id, MediaRole.VOICE_OFF)
        if voice is None or voice_clean is None:
            return ()
        source = self._media.source_path(voice)
        work_audio = self._media.work_path(episode_id, "audio_placeholder").parent / "audio"
        try:
            source = ensure_soundfile_compatible(source, work_audio, voice.id)
            settings = SilenceMarkerSettings(
                silence_threshold_dbfs=self._threshold_for(episode_id)
            )
            analysis = VoiceOffAudioSegmenter(settings).analyze(source)
        except (OSError, ValueError, RuntimeError) as exc:
            raise ApplicationError(
                "segmentation_missing",
                "Les bornes des interventions vocales sont indisponibles ; "
                "segmentez d'abord la voix off.",
            ) from exc
        self._persist_segments(episode_id, analysis.track.segments, settings.silence_threshold_dbfs)
        return tuple(segment.duration_ms for segment in analysis.track.segments)

    def _threshold_for(self, episode_id: str) -> float:
        episode = self._episodes.get_episode(episode_id)
        return episode.montage_settings.silence_threshold_dbfs

    def _read_segmentation_data(self, episode_id: str) -> dict[str, Any]:
        path = self._media.work_path(episode_id, "voice_off_segments.json")
        if not path.is_file():
            return {}
        try:
            data = json.loads(path.read_text(encoding="utf-8"))
            return data if isinstance(data, dict) else {}
        except (json.JSONDecodeError, ValueError, OSError):
            return {}

    def _read_stored_segments(self, episode_id: str) -> list[dict[str, int]]:
        return list(self._read_segmentation_data(episode_id).get("segments", []))
