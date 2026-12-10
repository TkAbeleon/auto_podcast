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
from autopodcast.domain.planning import PlanningInputs, plan_alternance_timeline
from autopodcast.domain.timeline import SegmentKind, TimelinePlan
from autopodcast.infrastructure.audio.audio_analysis import ensure_at_sample_rate, probe_audio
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
        settings = episode.montage_settings

        def job(reporter: ProgressCallback) -> dict[str, Any]:
            return self._run_montage(episode_id, settings, reporter)

        self._episodes.set_status(episode_id, EpisodeStatus.RENDERING)
        return self._tasks.submit(TASK_KIND, episode_id, job)

    def _run_montage(
        self, episode_id: str, settings: MontageSettings, reporter: ProgressCallback,
    ) -> dict[str, Any]:
        try:
            # 1-2. Voix off nettoyée (segmentation exécutée ici si nécessaire).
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

            if plan.has_blocking_conflicts:
                # 5. Conflit signalé, aucune règle violée, aucun rendu.
                blocked = [check.label for check in plan.checks if check.state.value == "blocked"]
                message = (
                    "Conflits bloquants : " + "; ".join(blocked)
                    if blocked else "Conflits bloquants détectés."
                )
                reporter.log(message, level="warning")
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
            renderer = TimelineRenderer(plan, sources, settings)
            result = renderer.render(
                output,
                progress=lambda fraction, message: reporter(0.4 + 0.58 * fraction, message),
            )
            self._persist_render_info(episode_id, result)
            self._episodes.set_status(episode_id, EpisodeStatus.COMPLETED)
            reporter.log(
                f"Rendu disponible : montage.wav ({result['size_bytes']} octets, "
                f"crête {result['peak_dbfs']:.1f} dBFS) — téléchargement prêt.",
                level="success",
            )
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
        except ApplicationError:
            self._episodes.set_status(episode_id, EpisodeStatus.FAILED)
            raise
        except Exception as exc:
            logger.exception("Échec du montage de l'épisode %s", episode_id)
            self._episodes.set_status(episode_id, EpisodeStatus.FAILED)
            raise ApplicationError(
                "montage_failed", "Le montage a échoué pendant le traitement audio."
            ) from exc

    def _ensure_voice_clean(
        self, episode_id: str, settings: MontageSettings, reporter: ProgressCallback,
    ) -> Path:
        cleaned = self._media.work_path(episode_id, "voice_off_clean.wav")
        stored = self._read_stored_segments(episode_id)
        if cleaned.is_file() and stored:
            # La piste nettoyée doit couvrir la dernière borne segmentée ;
            # sinon (seuil changé, ancienne segmentation) on relance tout.
            last_end_ms = int(stored[-1]["end_ms"])
            duration_ms = probe_audio(cleaned).duration_ms
            if last_end_ms <= duration_ms + 50:
                return cleaned
            logger.info(
                "Épisode %s : piste nettoyée incohérente avec les bornes, nouvelle segmentation",
                episode_id,
            )
        elif cleaned.is_file():
            # Piste présente sans bornes persistées : on reségmente pour
            # garantir la cohérence entre bornes et fichier de travail.
            logger.info(
                "Épisode %s : bornes d'interventions absentes, nouvelle segmentation",
                episode_id,
            )
        reporter(0.05, "Segmentation de la voix off")
        voice = self._media.find_by_role(episode_id, MediaRole.VOICE_OFF)
        if voice is None:  # pragma: no cover - vérifié à l'entrée
            raise ConflictError(
                "voice_off_missing", "Importez d'abord la source de voix off de cet épisode."
            )
        source = self._media.source_path(voice)
        reporter.log(f"Segmentation de « {voice.original_filename} » (seuil {settings.silence_threshold_dbfs} dBFS)")
        try:
            marker_settings = SilenceMarkerSettings(
                silence_threshold_dbfs=settings.silence_threshold_dbfs
            )
            result = segment_voice_off(source, cleaned, marker_settings)
        except ValueError as exc:
            raise ApplicationError("segmentation_failed", str(exc)) from exc
        except (OSError, RuntimeError) as exc:
            raise ApplicationError(
                "audio_unreadable", "Le fichier audio n'a pas pu être lu."
            ) from exc
        self._persist_segments(episode_id, result.track.segments, settings.silence_threshold_dbfs)
        reporter.log(
            f"Segmentation terminée : {len(result.track.segments)} intervention(s) conservée(s), "
            f"{result.removed_marker_duration_ms / 1000.0:.1f} s de marqueurs retirés.",
            level="success",
        )
        logger.info(
            "Segmentation : %d intervention(s), %d ms de marqueurs retirés",
            len(result.track.segments), result.removed_marker_duration_ms,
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
    ) -> None:
        payload = {
            "silence_threshold_dbfs": threshold_dbfs,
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

    def _check_bed_coverage(self, plan: TimelinePlan, bed_source: Path | None) -> TimelinePlan:
        """Avertit si le fond dédié est plus court que sa couverture planifiée.

        Le fond est le seul élément que le profil autorise à couper : un
        fichier trop court ne bloque pas le montage, mais le silence qui suit
        doit être signalé honnêtement.
        """
        if bed_source is None or not plan.segments:
            return plan
        bed_duration = probe_audio(bed_source).duration_ms
        longest = max((s.duration_ms for s in plan.segments if s.kind is SegmentKind.BED),
                      default=0)
        if longest == 0:
            return plan
        from autopodcast.domain.timeline import CheckState, ValidationCheck

        if bed_duration < longest:
            detail = (
                f"Le fond dédié dure {bed_duration / 1000.0:.1f} s mais sa couverture "
                f"planifiée demande jusqu'à {longest / 1000.0:.1f} s : il s'arrêtera avant "
                "la fin de certains passages (le profil autorise de couper le fond)."
            )
            state = CheckState.WARNING
        else:
            detail = "Le fond dédié couvre l'ensemble de ses passages planifiés."
            state = CheckState.PASS
        checks = list(plan.checks) + [ValidationCheck(
            "bed_coverage", "Couverture du fond dédié", state, detail,
        )]
        return replace(plan, checks=tuple(checks))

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
        inputs = PlanningInputs(
            voice_durations_ms=voice_durations,
            song_durations_ms=tuple(duration_ms(path) or 0 for path in sources.songs),
            jingle_in_ms=duration_ms(sources.jingle_in),
            jingle_out_ms=duration_ms(sources.jingle_out),
            bed_ms=duration_ms(sources.bed),
        )
        plan = plan_alternance_timeline(inputs, settings)
        plan = self._check_bed_coverage(plan, sources.bed)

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
        try:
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

    def _read_stored_segments(self, episode_id: str) -> list[dict[str, int]]:
        path = self._media.work_path(episode_id, "voice_off_segments.json")
        if not path.is_file():
            return []
        try:
            data = json.loads(path.read_text(encoding="utf-8"))
            return list(data.get("segments", []))
        except (json.JSONDecodeError, ValueError, OSError):
            return []
