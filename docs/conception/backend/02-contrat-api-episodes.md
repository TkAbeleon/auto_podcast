# Contrat API — Épisodes et profils (v1)

Contrat implémenté et testé (voir `backend/tests/test_episodes_api.py`, `test_media_roles_api.py`). Les routes sont minces ; la logique est dans `application/episodes.py`, `application/media.py` et `domain/episode.py`.

## Routes

| Méthode | Chemin | Succès | Erreurs |
|---|---|---|---|
| GET | `/api/v1/profiles` | 200, liste de `{id, name}` | — |
| GET | `/api/v1/profiles/{profile_id}` | 200, détail (description, médias attendus, contraintes) | 404 `profile_not_found` |
| POST | `/api/v1/episodes` | 201, épisode | 400 `invalid_episode`, 422 `validation_error` |
| GET | `/api/v1/episodes` | 200, liste triée par modification décroissante | — |
| GET | `/api/v1/episodes/{id}` | 200, épisode | 404 `episode_not_found` |
| PATCH | `/api/v1/episodes/{id}` | 200, épisode renommé | 400 `invalid_episode`, 404, 422 |
| DELETE | `/api/v1/episodes/{id}` | 204 | 404, 409 `task_already_running` |

Épisode : `{id, title, profile_id, status, created_at, updated_at}` (dates ISO 8601 UTC).
Création : `{"title": "...", "profile_id": "alternance-voix-chants"}`. Le titre est normalisé (espaces) et limité à 120 caractères.

## Statuts d'épisode

`draft` → `analyzing` → `ready_to_check` → `rendering` → `completed`,
avec `conflict_detected` (conflits bloquants signalés par le planificateur) et `failed` (échec de traitement).
Toute modification des médias (import, suppression, réordonnancement) invalide l'analyse et la timeline et ramène l'épisode à `draft`.

## Décisions

- **Profils** : seul `alternance-voix-chants` (profil 01) est spécifié ; aucun autre n'est inventé. Le détail du profil (médias attendus, contraintes) est servi par `GET /profiles/{id}`.
- **Stockage provisoire** : métadonnées dans `data/episodes.json` (écriture atomique, dossier configurable par `AUTO_PODCAST_DATA_DIR`, ignoré par git). Le dépôt reste derrière le protocole `EpisodeRepository`, remplaçable par une base de données sans toucher aux routes ni au domaine. Aucun fichier audio n'y est stocké.
- Renommage et suppression : ajoutés en v1 (suppression = épisode + dossier de données complet, refusée pendant un traitement actif).
- `GET /api/v1` liste l'ensemble des routes disponibles.

## Médias par rôle

| Méthode | Chemin | Succès | Erreurs |
|---|---|---|---|
| GET | `/api/v1/episodes/{id}/media` | 200, liste de médias | 404 `episode_not_found` |
| POST | `/api/v1/episodes/{id}/media` (multipart : `file`, `role`, `order_index` optionnel) | 201, média | 400 `unsupported_format` / `invalid_filename` / `invalid_audio_content` / `invalid_role` / `empty_file`, 404, 409 `media_already_imported`, 413 `file_too_large`, 422 |
| POST | `/api/v1/episodes/{id}/media/voice-off` (multipart, champ `file`) | 201, média | 400 (codes ci-dessus), 404, 409 `voice_off_already_imported`, 413, 422 |
| PATCH | `/api/v1/episodes/{id}/media/{media_id}` (`{"order_index": n}`) | 200, média réordonné | 400 `invalid_media_operation`, 404 `media_not_found`, 422 |
| DELETE | `/api/v1/episodes/{id}/media/{media_id}` | 204 | 404, 409 `task_already_running` |

Média : `{id, episode_id, role, original_filename, format, size_bytes, created_at, order_index}`. Aucun chemin interne n'est exposé.

Rôles du profil 01 : `voice_off` (source unique), `opening_jingle`, `ending_jingle`, `dedicated_bed` (uniques), `song` (multiple, ordonné).

Règles et décisions :
- Une seule source de voix off par épisode (règle commune) : un second import renvoie 409 avec le code contractuel `voice_off_already_imported`. La suppression explicite reste possible (elle retire aussi les artefacts de segmentation).
- Les génériques et le fond dédié sont uniques (409 `media_already_imported`).
- L'ordre des chants suit une sémantique d'insertion : placer un chant en position N renumérote les suivants ; l'ordre éditorial reste complet (1..n).
- Formats acceptés : wav, flac, mp3, ogg. Le **contenu réel** est vérifié par sa signature (octets d'en-tête) et doit correspondre à l'extension ; le type MIME du navigateur est ignoré. La signature ne prouve pas que le fichier est décodable : cela relève de l'analyse.
- Nom d'origine nettoyé (aucun chemin, caractères sûrs). Les fichiers sont stockés sous des noms techniques.
- Taille maximale : 500 Mo (`Settings.max_upload_bytes`), contrôlée en flux ; le fichier partiel est supprimé en cas de dépassement. L'en-tête `Content-Length` est testé en amont, mais Starlette lit d'abord le corps multipart : une vraie limite en amont relève du serveur frontal.
- Stockage : `data/episodes/<id>/source/<fichier>` + `media.json`. La source n'est jamais écrasée ni modifiée ; les traitements écrivent dans `work/` et `output/`.

## Réglages de montage d'un épisode

| Méthode | Chemin | Succès | Erreurs |
|---|---|---|---|
| GET | `/api/v1/episodes/{id}/settings` | 200, réglages | 404 |
| PUT | `/api/v1/episodes/{id}/settings` | 200, réglages | 400 `invalid_settings`, 404, 422 |

Champs : `silence_threshold_dbfs`, `song_entry_delay_s`, `bed_lead_in_s`, `bed_tail_out_s`, `bed_attenuation_db`, `song_duck_attenuation_db`, `duck_attack_s`, `duck_release_s`, `sample_rate` (44100/48000), `output_format` (wav_16/wav_24/wav_float), `target_duration_min_s`, `target_duration_max_s`, `target_duration_ideal_s`.
Les bornes métier sont validées par le domaine (marge du fond dédié ≤ 5 s, seuil de silence < 0, etc.) ; les valeurs d'atténuation et de ducking sont des conventions modifiables documentées dans le profil 01.

## Segmentation de la voix off et tâches

| Méthode | Chemin | Succès | Erreurs |
|---|---|---|---|
| POST | `/api/v1/episodes/{id}/voice-off/segmentation` | 202, tâche | 400 `invalid_threshold`, 404, 409 `voice_off_missing` / `task_already_running`, 422 |
| GET | `/api/v1/tasks/{task_id}` | 200, tâche | 404 `task_not_found` |
| GET | `/api/v1/episodes/{id}/tasks` | 200, liste des tâches de l'épisode | 404 |

Corps optionnel : `{"silence_threshold_dbfs": -40}`.
Tâche : `{id, kind, episode_id, status (queued|running|succeeded|failed), progress, message, result, error, created_at, updated_at}` (le champ `message` donne l'étape courante).
Résultat de segmentation : `threshold_dbfs`, `segments[{start_ms,end_ms}]`, `marker_silences_ms`, `removed_marker_duration_ms`, `source_duration_ms`, `cleaned_duration_ms`. Les bornes sont également persistées dans `work/voice_off_segments.json` pour le planificateur.
Erreur : `{code, message}` (`segmentation_failed`, `audio_unreadable`, `task_failed`), sans chemin ni trace.

Décisions :
- **Seuil dBFS par défaut : -40 dBFS** (`Settings.default_silence_threshold_dbfs`), valeur usuelle par convention retenue sur instruction du propriétaire. Elle n'est **pas calibrée** sur de vraies prises ; le seuil reste modifiable par requête (entre -120 et 0 exclu) et par épisode dans les réglages. Le segmenteur lui-même continue d'exiger un seuil explicite : le défaut vit dans la configuration.
- Règles inchangées : marqueur = silence continu ≥ 20 s, retiré ; pauses < 20 s conservées ; ordre d'origine ; silences de début et de fin conservés.
- Le traitement s'exécute hors de la requête HTTP (un seul travailleur, en mémoire, sans queue externe). L'état des tâches est **perdu au redémarrage** et il n'y a pas d'annulation. La segmentation est grossière en progression (étape unique) : le segmenteur DSP n'émet pas d'étape intermédiaire.
- Une seule segmentation active par épisode. La voix nettoyée est écrite dans `data/episodes/<id>/work/voice_off_clean.wav` ; la source n'est jamais modifiée.
