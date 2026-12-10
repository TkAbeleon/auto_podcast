"""Inspection et préparation des fichiers audio (DSP déterministe, sans IA).

Toutes les opérations sont réalisées avec SoundFile et NumPy/SciPy, dans la
liste des dépendances autorisées. Les sources ne sont jamais modifiées : les
copies de travail sont écrites dans un dossier dédié.

Le rééchantillonnage est effectué par blocs avec recouvrement : chaque
échantillon de sortie est calculé avec le support complet du filtre
polyphase, ce qui donne un résultat identique à un traitement monobloc
sans charger un long enregistrement entier en mémoire.
"""

from __future__ import annotations

from dataclasses import dataclass
import json
import math
from pathlib import Path

import audioread
import numpy as np
import soundfile as sf
from scipy.signal import resample_poly

_PROBE_BLOCK_FRAMES = 1_000_000
_RESAMPLE_CHUNK_FRAMES = 1_000_000
# Demi-longueur du filtre Kaiser par défaut de scipy.signal.resample_poly
# (10 * max(up, down) taps dans le domaine suréchantillonné).
_SCIPY_FILTER_HALF_TAPS = 10


@dataclass(frozen=True, slots=True)
class AudioProbe:
    """Métadonnées mesurées sur un fichier audio (aucune estimation inventée)."""

    format: str
    sample_rate: int
    channels: int
    frames: int
    duration_ms: int
    peak_dbfs: float
    rms_dbfs: float
    size_bytes: int


def _to_dbfs(value: float) -> float:
    if value <= 0.0:
        return -math.inf
    return 20.0 * math.log10(value)


def probe_audio(path: str | Path) -> AudioProbe:
    """Ouvre le fichier, lit ses métadonnées et mesure crête et RMS par blocs."""
    source = Path(path)
    if not source.is_file():
        raise FileNotFoundError(f"Fichier audio introuvable : {source}")

    peak = 0.0
    sum_squares = 0.0
    total_frames = 0
    with sf.SoundFile(str(source), mode="r") as audio:
        sample_rate = int(audio.samplerate)
        channels = int(audio.channels)
        info_format = str(audio.format)
        while True:
            block = audio.read(frames=_PROBE_BLOCK_FRAMES, dtype="float64", always_2d=True)
            if block.shape[0] == 0:
                break
            peak = max(peak, float(np.max(np.abs(block))))
            sum_squares += float(np.sum(block * block))
            total_frames += block.shape[0]

    if total_frames == 0:
        raise ValueError("Le fichier audio est vide.")
    rms = math.sqrt(sum_squares / (total_frames * channels))
    return AudioProbe(
        format=info_format,
        sample_rate=sample_rate,
        channels=channels,
        frames=total_frames,
        duration_ms=int(round(total_frames * 1000.0 / sample_rate)),
        peak_dbfs=_to_dbfs(peak),
        rms_dbfs=_to_dbfs(rms),
        size_bytes=source.stat().st_size,
    )


def measure_rms_dbfs(
    path: str | Path, start_ms: int = 0, end_ms: int | None = None,
) -> float:
    """Mesure le RMS d'une plage source sans charger le fichier entier en mémoire."""
    source = Path(path)
    if not source.is_file():
        raise FileNotFoundError(f"Fichier audio introuvable : {source}")
    if isinstance(start_ms, bool) or not isinstance(start_ms, int) or start_ms < 0:
        raise ValueError("start_ms doit être un entier positif ou nul.")
    if end_ms is not None and (
        isinstance(end_ms, bool) or not isinstance(end_ms, int) or end_ms <= start_ms
    ):
        raise ValueError("end_ms doit être strictement supérieur à start_ms.")

    sum_squares = 0.0
    total_samples = 0
    with sf.SoundFile(str(source), mode="r") as audio:
        rate = int(audio.samplerate)
        total_frames = int(audio.frames)
        first = int(round(start_ms * rate / 1000.0))
        last = total_frames if end_ms is None else int(round(end_ms * rate / 1000.0))
        # Les bornes en ms sont arrondies depuis les frames pendant la segmentation.
        # Tolérer uniquement l'écart d'arrondi maximal de 0,5 ms en fin de fichier.
        exact_end_ms = total_frames * 1000.0 / rate
        if end_ms is not None and last > total_frames and abs(end_ms - exact_end_ms) <= 0.5:
            last = total_frames
        if first >= total_frames or last > total_frames or last <= first:
            raise ValueError("La plage RMS demandée dépasse les limites du fichier audio.")
        audio.seek(first)
        remaining = last - first
        while remaining > 0:
            block = audio.read(
                frames=min(_PROBE_BLOCK_FRAMES, remaining),
                dtype="float64",
                always_2d=True,
            )
            if block.shape[0] == 0:
                break
            sum_squares += float(np.sum(block * block))
            total_samples += int(block.size)
            remaining -= block.shape[0]
    if total_samples == 0:
        raise ValueError("La plage audio à mesurer est vide.")
    return _to_dbfs(math.sqrt(sum_squares / total_samples))


def resample_file_by_blocks(
    source_path: str | Path,
    output_path: str | Path,
    target_rate: int,
    subtype: str = "FLOAT",
) -> Path:
    """Rééchantillonne un fichier par blocs, sans le charger entièrement.

    Chaque échantillon écrit dispose du support complet du filtre : le
    résultat est identique (au flottement près) à un traitement monobloc.
    La source n'est jamais modifiée.
    """
    source = Path(source_path)
    destination = Path(output_path)
    destination.parent.mkdir(parents=True, exist_ok=True)

    with sf.SoundFile(str(source), mode="r") as reader:
        source_rate = int(reader.samplerate)
        channels = int(reader.channels)
        total_in = int(reader.frames)
        if source_rate == target_rate:
            raise ValueError("La source est déjà à la fréquence cible.")
        if total_in <= 0:
            raise ValueError("Le fichier audio est vide.")

        divisor = math.gcd(source_rate, target_rate)
        up = target_rate // divisor
        down = source_rate // divisor
        half_taps = _SCIPY_FILTER_HALF_TAPS * max(up, down)
        support_in = half_taps / up            # support du filtre, en échantillons d'entrée
        chunk = max(_RESAMPLE_CHUNK_FRAMES // down * down, down * max(up, down) * 4)

        buffer: np.ndarray | None = None
        buffer_start = 0                        # index absolu du premier frame du tampon
        next_output = 0                         # index global du prochain échantillon à écrire
        total_outputs = int(math.ceil(total_in * up / down))

        temporary = destination.with_name(f".{destination.stem}.partial.wav")
        try:
            with sf.SoundFile(
                str(temporary), mode="w", samplerate=target_rate, channels=channels,
                format="WAV", subtype=subtype,
            ) as writer:
                while True:
                    block = reader.read(frames=chunk, dtype="float64", always_2d=True)
                    if block.shape[0] == 0:
                        break
                    buffer = block if buffer is None else np.concatenate([buffer, block])
                    window_end = buffer_start + buffer.shape[0]
                    is_final = reader.tell() >= total_in

                    if is_final:
                        keep_until = total_outputs
                    else:
                        # Dernier échantillon de sortie dont le support tient
                        # entièrement dans la fenêtre disponible.
                        keep_until = int(math.floor((window_end - support_in) * up / down))

                    if keep_until > next_output:
                        resampled = resample_poly(buffer, up, down, axis=0)
                        local_start = next_output - int(round(buffer_start * up / down))
                        local_end = keep_until - int(round(buffer_start * up / down))
                        writer.write(resampled[local_start:local_end].astype("float32"))
                        next_output = keep_until

                    # Libère les échantillons d'entrée devenus inutiles (par
                    # multiples de `down` pour préserver l'alignement de grille).
                    consumed = int(math.floor((next_output * down / up) - support_in))
                    consumed = max(0, (consumed // down) * down)
                    drop = min(max(consumed - buffer_start, 0), buffer.shape[0])
                    if drop > 0:
                        buffer = buffer[drop:]
                        buffer_start += drop
        except Exception:
            temporary.unlink(missing_ok=True)
            raise

    temporary.replace(destination)
    return destination



def ensure_soundfile_compatible(
    source_path: str | Path, work_dir: str | Path, key: str,
) -> Path:
    """Fournit un WAV décodable par SoundFile, en conservant la source intacte.

    libsndfile ne sait pas toujours décoder le MP3 selon sa version système.
    Dans ce cas, audioread utilise un backend disponible (FFmpeg ou GStreamer)
    et décode par blocs : les longs enregistrements ne sont pas chargés en RAM.
    """
    source = Path(source_path)
    if not source.is_file():
        raise FileNotFoundError(f"Fichier audio introuvable : {source}")
    try:
        with sf.SoundFile(str(source), mode="r"):
            return source
    except (OSError, RuntimeError, sf.LibsndfileError):
        pass

    work = Path(work_dir)
    work.mkdir(parents=True, exist_ok=True)
    output = work / f"{key}_decoded.wav"
    meta_path = work / f"{key}_decoded.json"
    stat = source.stat()
    meta = {
        "source": str(source.resolve()),
        "source_mtime_ns": stat.st_mtime_ns,
        "source_size": stat.st_size,
    }
    if output.is_file() and meta_path.is_file():
        try:
            if json.loads(meta_path.read_text(encoding="utf-8")) == meta:
                with sf.SoundFile(str(output), mode="r"):
                    return output
        except (OSError, RuntimeError, ValueError, json.JSONDecodeError):
            pass

    temporary = output.with_name(f".{output.stem}.partial.wav")
    try:
        with audioread.audio_open(str(source)) as decoder:
            rate = int(decoder.samplerate)
            channels = int(decoder.channels)
            if rate <= 0 or channels <= 0:
                raise RuntimeError("Métadonnées audio invalides après décodage.")
            with sf.SoundFile(
                str(temporary), mode="w", samplerate=rate, channels=channels,
                format="WAV", subtype="PCM_16",
            ) as writer:
                decoded_frames = 0
                for raw_block in decoder:
                    samples = np.frombuffer(raw_block, dtype="<i2")
                    usable = (samples.size // channels) * channels
                    if usable == 0:
                        continue
                    block = samples[:usable].reshape(-1, channels)
                    writer.write((block.astype(np.float32) / 32768.0))
                    decoded_frames += block.shape[0]
                if decoded_frames == 0:
                    raise RuntimeError("Le décodeur n'a produit aucun échantillon audio.")
        temporary.replace(output)
        meta_path.write_text(json.dumps(meta), encoding="utf-8")
        return output
    except Exception as exc:
        temporary.unlink(missing_ok=True)
        raise RuntimeError(
            f"Impossible de décoder « {source.name} » avec SoundFile ou audioread. "
            "Vérifiez que le backend FFmpeg ou GStreamer est installé."
        ) from exc


def ensure_at_sample_rate(
    source_path: str | Path,
    target_rate: int,
    work_dir: str | Path,
    key: str,
) -> Path:
    """Retourne un fichier audio à la fréquence cible, sans modifier la source.

    Si la source est déjà à la bonne fréquence, elle est utilisée telle quelle.
    Sinon une copie rééchantillonnée (WAV float32) est créée dans ``work_dir``
    sous le nom ``<key>.wav``, réutilisée tant que la source n'a pas changé.
    """
    original = Path(source_path)
    work = Path(work_dir)
    work.mkdir(parents=True, exist_ok=True)
    source = ensure_soundfile_compatible(original, work, key)

    with sf.SoundFile(str(source), mode="r") as audio:
        if int(audio.samplerate) == target_rate:
            return source

    output = work / f"{key}.wav"
    meta_path = work / f"{key}.json"
    stat = original.stat()
    meta = {"source": str(original.resolve()), "source_mtime_ns": stat.st_mtime_ns, "source_size": stat.st_size}
    if output.is_file() and meta_path.is_file():
        try:
            if json.loads(meta_path.read_text(encoding="utf-8")) == meta:
                return output
        except (json.JSONDecodeError, OSError):
            pass

    resample_file_by_blocks(source, output, target_rate)
    meta_path.write_text(json.dumps(meta), encoding="utf-8")
    return output
