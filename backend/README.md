# Backend Auto Podcast

Backend Python modulaire de l'application Auto Podcast.

## État actuel

- Serveur HTTP minimal basé sur la bibliothèque standard.
- API versionnée sous /api/v1.
- Configuration par variables d'environnement.
- Journalisation centralisée.
- Modèle métier d'une source unique de voix off.
- Premier service de détection et de retrait des silences-marqueurs.
- Tests automatisés du contrat HTTP, du domaine et du traitement audio.

Le serveur ne contient pas les règles de montage. Celles-ci résident dans les services applicatifs et le domaine.

## Contraintes techniques

- Python 3.11 ou supérieur.
- Aucune dépendance Python tierce ajoutée en dehors de requirements.txt.
- Le service de segmentation utilise soundfile et numpy, déjà présents dans requirements.txt.
- Aucun traitement IA/ML.

## Démarrer le backend

Depuis le dossier backend :

    PYTHONPATH=src python -m autopodcast

Adresse locale par défaut :

    http://127.0.0.1:8765

Tester l'API :

    curl http://127.0.0.1:8765/api/v1/health

## Configuration

| Variable | Valeur par défaut | Description |
|---|---|---|
| AUTO_PODCAST_HOST | 127.0.0.1 | Adresse d'écoute |
| AUTO_PODCAST_PORT | 8765 | Port HTTP |
| AUTO_PODCAST_LOG_LEVEL | INFO | Niveau de journalisation |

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

- Le seuil dBFS doit être validé sur les enregistrements du projet.
- Les formats lisibles dépendent des formats pris en charge par libsndfile/SoundFile.
- L'API HTTP n'expose pas encore l'import ni la segmentation de fichiers.
- Les épisodes, la bibliothèque, la planification temporelle et le moteur DSP complet restent à développer.
