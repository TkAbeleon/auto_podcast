# Backend Auto Podcast

Backend Python modulaire de l'application Auto Podcast.

## État actuel

- API HTTP basée sur FastAPI, servie par Uvicorn (fabrique `api/app.py`, routeurs `APIRouter`).
- API versionnée sous /api/v1.
- Configuration par variables d'environnement.
- Journalisation centralisée.
- Modèle métier d'une source unique de voix off.
- Premier service de détection et de retrait des silences-marqueurs.
- Tests automatisés du contrat HTTP, du domaine et du traitement audio.

Le serveur ne contient pas les règles de montage. Celles-ci résident dans les services applicatifs et le domaine.

## Contraintes techniques

- Python 3.11 ou supérieur.
- Aucune dépendance Python tierce ajoutée en dehors de requirements.txt (fastapi, uvicorn, pydantic, python-multipart ; httpx pour les tests).
- Le service de segmentation utilise soundfile et numpy, déjà présents dans requirements.txt.
- Aucun traitement IA/ML.

## Démarrer le backend

Depuis la racine du dépôt, `./start-with-venv.sh` fait tout (venv, dépendances, lancement) ; `./start.sh` lance directement si le venv est déjà activé. Sinon, installer les dépendances :

    pip install -r requirements.txt

Puis, depuis le dossier backend :

    PYTHONPATH=src uvicorn autopodcast.api.app:get_app --factory --host 127.0.0.1 --port 8765

Ou, avec la configuration par variables d'environnement :

    PYTHONPATH=src python -m autopodcast

Interface Web (squelette) : http://127.0.0.1:8765/app/
Documentation OpenAPI interactive : http://127.0.0.1:8765/api/v1/docs

Adresse locale par défaut :

    http://127.0.0.1:8765

Tester l'API :

    curl http://127.0.0.1:8765/api/v1/health

## Architecture de l'API

- api/app.py : fabrique `create_app` (configuration, routeurs, erreurs).
- api/routers/ : un `APIRouter` par fonctionnalité (`meta`, `health`), préfixe `/api/v1`.
- api/schemas.py : schémas Pydantic (le domaine n'en dépend pas).
- api/errors.py : erreurs au format `{"error": {"code", "message"}}` (404, 405, 422, 400 métier, 500 sans fuite de détails).
- api/dependencies.py : dépendances centralisées.
- infrastructure/storage/upload_policy.py : validation des noms, extensions et tailles pour les futurs imports `UploadFile` (sans route pour l'instant).

Les traitements longs (analyse, rendu) ne doivent pas s'exécuter dans une requête bloquante : un système de tâches (id, état, progression, résultat, erreur) sera conçu plus tard, sans queue externe.

## Configuration

| Variable | Valeur par défaut | Description |
|---|---|---|
| AUTO_PODCAST_HOST | 127.0.0.1 | Adresse d'écoute |
| AUTO_PODCAST_PORT | 8765 | Port HTTP |
| AUTO_PODCAST_LOG_LEVEL | INFO | Niveau de journalisation |
| AUTO_PODCAST_DATA_DIR | data/ à la racine | Métadonnées des épisodes (voir docs/conception/backend/02-contrat-api-episodes.md) |
| AUTO_PODCAST_FRONTEND_DIR | frontend/ à la racine | Dossier du frontend servi sous /app |

## Tests

Depuis backend :

    PYTHONPATH=src python -m unittest discover -s tests -v

Ou :

    PYTHONPATH=src pytest -q

## Segmentation de la voix off

Module métier :
- domain/voice_off.py : piste unique et interventions ordonnées.
- infrastructure/audio/voice_off_segmenter.py : analyse DSP et extraction audio.
- application/segment_voice_off.py : cas d'utilisation qui orchestre le nettoyage.

Le silence continu d'au moins 20 secondes sert de marqueur entre deux interventions. Il est supprimé après segmentation. Il ne devient pas une pause dans la sortie.

Le seuil de silence en dBFS doit être fourni explicitement. Aucun seuil définitif n'est choisi sans calibration sur des enregistrements réels.

Exemple d'appel depuis backend, avec PYTHONPATH=src :

    from autopodcast.application.segment_voice_off import segment_voice_off
    from autopodcast.infrastructure.audio.voice_off_segmenter import SilenceMarkerSettings

    settings = SilenceMarkerSettings(silence_threshold_dbfs=threshold_dbfs)
    result = segment_voice_off(
        "media/voix_off.wav",
        "work/voix_off_clean.wav",
        settings,
    )

Le fichier de sortie est un WAV float32. Le fichier source est préservé. Les silences continus au début et à la fin de l'enregistrement sont conservés : seuls les marqueurs internes séparant deux interventions sont retirés.

## Limites connues

- Les formats lisibles dépendent des formats pris en charge par libsndfile/SoundFile.
- Le seuil de silence par défaut (-40 dBFS) est une convention non calibrée sur les enregistrements du projet.
- Les tâches sont gardées en mémoire (perdues au redémarrage).
- La validation du contenu réel des fichiers importés (au-delà de l'extension) reste à implémenter avec les routes d'import.
- Les épisodes, la bibliothèque, la planification temporelle et le moteur DSP complet restent à développer.
