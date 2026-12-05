# Contrat API — Épisodes et profils (v1)

Premier contrat métier. Les routes sont minces ; la logique est dans `application/episodes.py` et `domain/episode.py`.

## Routes

| Méthode | Chemin | Succès | Erreurs |
|---|---|---|---|
| GET | `/api/v1/profiles` | 200, liste de `{id, name}` | — |
| POST | `/api/v1/episodes` | 201, épisode | 400 `invalid_episode`, 422 `validation_error` |
| GET | `/api/v1/episodes` | 200, liste triée par modification décroissante | — |
| GET | `/api/v1/episodes/{id}` | 200, épisode | 404 `episode_not_found` |

Épisode : `{id, title, profile_id, status, created_at, updated_at}` (dates ISO 8601 UTC).
Création : `{"title": "...", "profile_id": "alternance-voix-chants"}`. Le titre est normalisé (espaces) et limité à 120 caractères.

## Décisions

- **Profils** : seul `alternance-voix-chants` (profil 01) est spécifié ; aucun autre n'est inventé.
- **Statut** : seul `draft` existe tant que l'analyse et le montage ne sont pas implémentés.
- **Stockage provisoire** : métadonnées dans `data/episodes.json` (écriture atomique, dossier configurable par `AUTO_PODCAST_DATA_DIR`, ignoré par git). Ce n'est pas un choix définitif : le dépôt est derrière le protocole `EpisodeRepository`, remplaçable par une base de données sans toucher aux routes ni au domaine. Aucun fichier audio n'y est stocké.
- Pas encore : modification, suppression, durées, import audio, rôles.
- `GET /api/v1` liste désormais ces routes (amélioration documentée du contrat initial).

## Import de la voix off

| Méthode | Chemin | Succès | Erreurs |
|---|---|---|---|
| GET | `/api/v1/episodes/{id}/media` | 200, liste de médias | 404 `episode_not_found` |
| POST | `/api/v1/episodes/{id}/media/voice-off` (multipart, champ `file`) | 201, média | 400 `unsupported_format` / `invalid_filename` / `invalid_audio_content` / `empty_file`, 404, 409 `voice_off_already_imported`, 413 `file_too_large`, 422 |

Média : `{id, episode_id, role, original_filename, format, size_bytes, created_at}`. Aucun chemin interne n'est exposé.

Règles et décisions :
- Une seule source de voix off par épisode (règle commune) : un second import renvoie 409. Remplacer ou supprimer une source n'est pas encore défini.
- Formats acceptés : wav, flac, mp3, ogg. Le **contenu réel** est vérifié par sa signature (octets d'en-tête) et doit correspondre à l'extension ; le type MIME du navigateur est ignoré. La signature ne prouve pas que le fichier est décodable : cela relève de la segmentation.
- Nom d'origine nettoyé (aucun chemin, caractères sûrs). Le fichier est stocké sous un nom fixe.
- Taille maximale : 500 Mo (`Settings.max_upload_bytes`), contrôlée en flux ; le fichier partiel est supprimé en cas de dépassement. L'en-tête `Content-Length` est testé en amont, mais Starlette lit d'abord le corps multipart : une vraie limite en amont relève du serveur frontal.
- Stockage : `data/episodes/<id>/source/voice_off.<ext>` + `media.json`. La source n'est jamais écrasée ni modifiée ; les traitements écriront ailleurs.
- Pas encore : segmentation via l'API, autres rôles (chants, génériques, fonds), seuil dBFS (non calibré).
