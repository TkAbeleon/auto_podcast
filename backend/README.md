# Backend Auto Podcast

Première brique du backend Python d'Auto Podcast.

## Objectif de cette étape

Cette version pose une base modulaire et exécutable :
- serveur HTTP local ;
- API versionnée sous `/api/v1` ;
- endpoint de santé ;
- configuration par variables d'environnement ;
- journalisation ;
- tests automatisés du contrat HTTP de base.

Le moteur de montage audio, le stockage des épisodes, la bibliothèque de médias et le calcul de timeline ne sont pas encore implémentés.

## Contraintes techniques

- Python 3.11 ou supérieur.
- Aucune dépendance Python tierce ajoutée.
- Les modules utilisés pour ce socle proviennent de la bibliothèque standard Python.
- Les bibliothèques audio autorisées restent celles déclarées dans le `requirements.txt` à la racine du dépôt.

## Lancer le backend

Depuis le dossier `backend` :

```bash
PYTHONPATH=src python -m autopodcast
```

Par défaut, le serveur écoute sur `127.0.0.1:8765`.

Variables d'environnement disponibles :

| Variable | Défaut | Description |
|---|---|---|
| `AUTO_PODCAST_HOST` | `127.0.0.1` | Adresse d'écoute |
| `AUTO_PODCAST_PORT` | `8765` | Port HTTP |
| `AUTO_PODCAST_LOG_LEVEL` | `INFO` | Niveau de journalisation |

Exemple :

```bash
AUTO_PODCAST_HOST=127.0.0.1 AUTO_PODCAST_PORT=8765 PYTHONPATH=src python -m autopodcast
```

Vérifier le serveur :

```bash
curl http://127.0.0.1:8765/api/v1/health
```

Réponse attendue :

```json
{
  "status": "ok",
  "service": "auto-podcast-backend",
  "version": "0.1.0"
}
```

## Lancer les tests

Depuis le dossier `backend` :

```bash
PYTHONPATH=src python -m unittest discover -s tests -v
```

Ou avec pytest (déjà présent dans le requirements du projet) :

```bash
PYTHONPATH=src pytest -q
```

## Organisation

```text
backend/
├── src/
│   └── autopodcast/
│       ├── api/             # HTTP, réponses et routage
│       ├── application/     # Cas d'utilisation et services applicatifs
│       ├── config/          # Configuration et variables d'environnement
│       ├── domain/          # Modèle métier et règles indépendantes
│       └── infrastructure/  # Adaptateurs techniques et journalisation
└── tests/                   # Tests du backend
```

## Contrat API initial

| Méthode | Route | Rôle |
|---|---|---|
| GET | `/api/v1` | Présentation de l'API |
| GET | `/api/v1/health` | Vérifier que le backend répond |

Les routes métier seront ajoutées dans `api/routes.py`, puis reliées à des services de la couche `application`. Le traitement HTTP ne doit pas contenir les règles de montage.

## Décisions encore ouvertes

- accès local, réseau local ou Internet ;
- mécanisme final de communication frontend/backend ;
- persistance des épisodes et médias ;
- contrats détaillés des ressources API ;
- gestion des tâches longues d'analyse et de rendu.

Le serveur standard-library est un socle provisoire, pas une décision irréversible sur l'hébergement final.
