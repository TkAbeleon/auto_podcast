# Backend Auto Podcast

Backend Python modulaire de l'application Auto Podcast (FastAPI + Uvicorn).

## État actuel (v0.3.0)

- API HTTP basée sur FastAPI, servie par Uvicorn (fabrique `api/app.py`, routeurs `APIRouter`).
- API versionnée sous /api/v1, documentation OpenAPI interactive.
- Configuration par variables d'environnement, journalisation centralisée.
- Gestion complète des épisodes : création, renommage, suppression, cycle de statuts (brouillon, analyse en cours, prêt à vérifier, conflit détecté, montage en cours, terminé, échec).
- Bibliothèque de médias par rôle : voix off (source unique), génériques, chants ordonnés, fond dédié ; import avec vérification de signature, réordonnancement des chants, suppression.
- Import audio jusqu'à 5 Go par fichier (variable d'environnement `AUTO_PODCAST_MAX_UPLOAD_BYTES`).
- Analyse réelle des médias : durée, fréquence, canaux, crête et RMS mesurés par blocs.
- Segmentation de la voix off (marqueurs de 20 s retirés, bornes persistées).
- Planificateur de timeline du profil 01 : placement déterministe, validateur indépendant des règles A–G, rapport de validation consultable.
- Mixeur DSP par blocs : ducking des chants sous les voix, fond dédié atténué, sorties WAV 16/24 bits ou float32, progression réelle.
- Diffusion audio des résultats (montage, voix nettoyée, sources) : flux continu à mémoire constante, support HTTP Range pour la recherche temporelle, mode téléchargement (`?download=1&filename=…`) avec `Content-Disposition: attachment` et nom de fichier RFC 5987, réponses HEAD acceptées pour la sondage de disponibilité.
- Journal des traitements par tâche (`Task.logs`) : étapes horodatées avec niveau (info, succès, avertissement, erreur), noms de fichiers concernés et messages compréhensibles.
- Noms de fichiers importés préservés (lettres accentuées conservées ; le fichier est stocké sous identifiant interne, le nom n'est jamais utilisé comme chemin).
- Tests automatisés : domaine, DSP et contrats HTTP (143 tests).

Le serveur ne contient pas les règles de montage. Celles-ci résident dans les services applicatifs et le domaine.

## Contraintes techniques

- Python 3.11 ou supérieur.
- Aucune dépendance Python tierce ajoutée en dehors de requirements.txt (fastapi, uvicorn, pydantic, python-multipart ; httpx pour les tests ; soundfile, numpy, scipy pour le DSP).
- Aucun traitement IA/ML : toutes les décisions audio sont déterministes et testables.

## Démarrer le backend

Depuis la racine du dépôt, `./start-with-venv.sh` fait tout (venv, dépendances, lancement) ; `./start.sh` lance directement si le venv est déjà activé. Sinon, installer les dépendances :

    pip install -r requirements.txt

Puis, depuis le dossier backend :

    PYTHONPATH=src uvicorn autopodcast.api.app:get_app --factory --host 0.0.0.0 --port 8765

Ou, avec la configuration par variables d'environnement :

    PYTHONPATH=src python -m autopodcast

Interface Web : http://127.0.0.1:8765/app/ (local) ou http://<IP_DU_SERVEUR>:8765/app/ (réseau local).
Documentation OpenAPI interactive : http://127.0.0.1:8765/api/v1/docs

Adresse locale par défaut :

    http://127.0.0.1:8765

Tester l'API :

    curl http://127.0.0.1:8765/api/v1/health

## Architecture de l'API

- api/app.py : fabrique `create_app` (configuration, services, routeurs, erreurs).
- api/routers/ : un `APIRouter` par fonctionnalité (`meta`, `health`, `profiles`, `episodes`, `settings`, `media`, `processing` + `analysis`, `montage`, `timeline`, `audio`, `tasks`), préfixe `/api/v1`.
- api/schemas.py : schémas Pydantic (le domaine n'en dépend pas).
- api/errors.py : erreurs au format `{"error": {"code", "message"}}` (404, 405, 422, 400 métier, 409 conflit, 413, 500 sans fuite de détails).
- api/dependencies.py : dépendances centralisées (services, tâches).

Les traitements longs (analyse, segmentation, montage) s'exécutent hors des requêtes HTTP via un `TaskManager` à un seul travailleur (en mémoire, sans queue externe) ; chaque tâche expose id, état, progression réelle, message courant, résultat, erreur et journal horodaté des étapes.

## Contrats API

- [Contrat épisodes et médias](../docs/conception/backend/02-contrat-api-episodes.md)
- [Contrat analyse, montage et timeline](../docs/conception/backend/03-contrat-api-montage.md)

## Configuration

| Variable | Valeur par défaut | Description |
|---|---|---|
| AUTO_PODCAST_HOST | 0.0.0.0 | Adresse d'écoute |
| AUTO_PODCAST_PORT | 8765 | Port HTTP |
| AUTO_PODCAST_LOG_LEVEL | INFO | Niveau de journalisation |
| AUTO_PODCAST_DATA_DIR | data/ à la racine | Métadonnées, sources et résultats des épisodes |
| AUTO_PODCAST_FRONTEND_DIR | frontend/ à la racine | Dossier du frontend servi sous /app |
| AUTO_PODCAST_MAX_UPLOAD_BYTES | 5368709120 (5 Go) | Taille maximale d'un fichier audio importé (octets) |

Disposition des données d'un épisode (`data/episodes/<id>/`) :

```text
source/        fichiers importés, jamais réécrits
work/          fichiers intermédiaires (voix nettoyée, bornes, sources rééchantillonnées)
output/        résultat final (montage.wav + montage.json)
media.json     inventaire des médias
analysis.json  rapport d'analyse
timeline.json  plan de montage + rapport de validation
```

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
- application/voice_off_processing.py : exécution asynchrone (tâche) et persistance des bornes.

Le silence continu d'au moins 20 secondes sert de marqueur entre deux interventions. Il est supprimé après segmentation. Il ne devient pas une pause dans la sortie.

Le seuil de silence en dBFS est configurable par épisode (réglages de montage) et par requête. La valeur par défaut (-40 dBFS) reste une convention non calibrée sur les enregistrements du projet.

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

## Montage automatique (profil 01)

- domain/planning.py : placement déterministe (génériques protégés, voix dans l'ordre, chants associés aux voix, fond dédié en relais) et validateur indépendant des règles A–G.
- application/montage.py : orchestration complète (segmentation si nécessaire, rééchantillonnage à la fréquence du projet, planification, validation, rendu) exécutée comme tâche longue avec progression et journal des étapes.
- infrastructure/audio/audio_analysis.py : mesures et rééchantillonnage polyphase par blocs (résultat identique au traitement monobloc, mémoire bornée).
- infrastructure/audio/mixer.py : mixage par blocs d'une seconde, enveloppes de ducking linéaires (attaque/relâchement), fondus de bornes 20 ms du fond et des chants.

Si une règle absolue ne peut pas être satisfaite (chant trop court, chant sans voix suivante, élément manquant), le montage est refusé avec un rapport de validation explicite : aucune règle n'est violée silencieusement.

## Limites connues

- Les formats lisibles dépendent des formats pris en charge par libsndfile/SoundFile (wav, flac, mp3, ogg à la lecture ; wav à l'écriture pour l'export v1).
- Le seuil de silence par défaut (-40 dBFS) est une convention non calibrée sur les enregistrements du projet.
- Les tâches et leur journal sont gardés en mémoire (perdus au redémarrage) ; les artefacts persistés (bornes, timeline, rendu) restent consultables.
- Aucun mastering/loudness EBU R128 : le moteur mesure crête et RMS mais n'applique pas de normalisation (à spécifier).
- La timeline est calculée par le moteur ; l'édition manuelle des blocs n'est pas prévue en v1.
