# Backend Auto Podcast

Première brique du backend Python d'Auto Podcast.

## Objectif de cette étape

Cette version pose une base modulaire et exécutable :
- serveur HTTP local ;
- API versionnée sous `/api/v1` ;
- endpoint de santé ;
- configuration par variables d'environnement ;
- journalisation ;
- modèle métier de la source unique de voix off ;
- tests automatisés.

La détection DSP réelle des marqueurs, le stockage des épisodes, la bibliothèque de médias et le calcul de timeline ne sont pas encore implémentés.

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

Vérifier le serveur :

```bash
curl http://127.0.0.1:8765/api/v1/health
```

## Lancer les tests

Depuis le dossier `backend` :

```bash
PYTHONPATH=src python -m unittest discover -s tests -v
```

Ou avec pytest :

```bash
PYTHONPATH=src pytest -q
```

## Organisation

```text
backend/
├── src/autopodcast/
│   ├── api/             # HTTP, réponses et routage
│   ├── application/     # Cas d'utilisation
│   ├── config/          # Configuration
│   ├── domain/          # Entités et règles métier
│   └── infrastructure/  # Adaptateurs techniques
└── tests/
```

## Modèle métier : voix off unique

Le domaine contient `VoiceOffTrack` et `VoiceSegment` :
- un seul enregistrement source de voix off par épisode ;
- des segments parlés ordonnés ;
- au moins 20 secondes entre deux segments dans la source, utilisées comme marqueur d'enregistrement ;
- suppression des marqueurs dans la représentation vocale compactée ;
- conservation de la durée et de l'ordre de toutes les interventions parlées.

La propriété `compacted_segments` calcule les nouvelles positions des interventions après retrait des marqueurs. Elle ne réalise pas elle-même la découpe physique du fichier audio et ne décide pas des positions des voix dans le montage final.

La détection DSP réelle reste à développer. Le seuil de niveau audio et les paramètres de segmentation doivent être validés avant cette étape.

## Contrat API initial

| Méthode | Route | Rôle |
|---|---|---|
| GET | `/api/v1` | Présentation de l'API |
| GET | `/api/v1/health` | Vérifier que le backend répond |

Les routes métier seront ajoutées dans `api/routes.py`, puis reliées à des services de la couche `application`. Le traitement HTTP ne doit pas contenir les règles de montage.

