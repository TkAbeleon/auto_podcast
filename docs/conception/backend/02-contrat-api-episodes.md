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
