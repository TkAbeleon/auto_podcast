# Auto Podcast

**Auto Podcast** est un projet de montage automatique d'émissions radio et de podcasts. Il vise à construire une timeline audio cohérente à partir de voix off, de chants, de génériques et de fonds musicaux, en respectant les règles propres à chaque format d'émission.

Le projet privilégie un traitement audio déterministe par DSP, sans IA ni machine learning.

> **État du projet : développement initial.** Le backend possède son premier socle HTTP et les premiers composants de segmentation de la voix off. Le moteur complet de montage et l'interface Web de production ne sont pas encore terminés.

## Objectifs

- Automatiser le montage d'épisodes selon des profils configurables.
- Préserver l'ordre éditorial des interventions et des éléments musicaux.
- Appliquer des contraintes temporelles propres à chaque profil.
- Contrôler les chevauchements, les transitions et les durées.
- Produire un rendu audio vérifiable et exportable.
- Séparer clairement l'interface, les services applicatifs, les règles métier et les traitements DSP.

## Principes du projet

1. **Pas d'IA/ML :** les analyses et décisions audio s'appuient sur des méthodes DSP déterministes.
2. **Dépendances maîtrisées :** ne pas ajouter de bibliothèque Python tierce en dehors de la liste autorisée dans le fichier requirements.txt.
3. **Architecture modulaire :** chaque fonction appartient à un module spécialisé ; les routes HTTP ne contiennent pas de logique audio.
4. **Profils indépendants :** une règle propre à un podcast ne devient pas automatiquement une règle globale.
5. **Pas de violation silencieuse :** si les contraintes d'un épisode sont incompatibles, le moteur doit signaler le conflit.

## Architecture actuelle

    auto_podcast/
    ├── backend/
    │   ├── src/autopodcast/
    │   │   ├── api/                 # Serveur HTTP, routeur et réponses JSON
    │   │   ├── application/         # Cas d'utilisation et orchestration
    │   │   ├── config/              # Configuration
    │   │   ├── domain/              # Modèles et règles métier
    │   │   └── infrastructure/     # Adaptateurs audio et techniques
    │   ├── tests/                   # Tests unitaires et d'intégration
    │   └── README.md
    ├── docs/
    │   └── conception/
    │       ├── backend/
    │       ├── interface/
    │       ├── profils/
    │       └── regles-communes/
    ├── requirements.txt
    ├── README.md
    └── .gitignore

L'interface de référence actuelle se trouve dans le fichier docs/conception/interface/code.html. Il s'agit d'une maquette de conception, pas encore du frontend de production.

## Technologies

### Backend

- Python 3.11+
- Bibliothèques audio/DSP autorisées dans requirements.txt
- Serveur HTTP minimal basé sur la bibliothèque standard Python pour le socle actuel

### Interface prévue

- HTML
- CSS
- JavaScript
- Application Web accessible depuis un navigateur

Aucun framework frontend ou backend supplémentaire n'est imposé à ce stade.

## Prérequis

- Python 3.11 ou supérieur.
- Linux recommandé pour l'environnement de développement actuel.
- Les dépendances audio système nécessaires aux bibliothèques de requirements.txt (par exemple libsndfile pour SoundFile).
- Git.

## Installation

Depuis la racine du dépôt :

    python3 --version
    python3 -m venv .venv
    source .venv/bin/activate
    python -m pip install --upgrade pip
    python -m pip install -r requirements.txt

Sur les distributions Linux, installe au préalable les paquets système requis par les bibliothèques audio de l'environnement.

## Démarrer le backend

Depuis la racine du dépôt :

    cd backend
    PYTHONPATH=src python -m autopodcast

Le serveur écoute par défaut sur http://127.0.0.1:8765.

Vérifier que le backend répond :

    curl http://127.0.0.1:8765/api/v1/health

Réponse indicative :

    {
      "status": "ok",
      "service": "auto-podcast-backend",
      "version": "0.1.0"
    }

Configuration par variables d'environnement :

| Variable | Valeur par défaut | Description |
|---|---|---|
| AUTO_PODCAST_HOST | 127.0.0.1 | Adresse d'écoute |
| AUTO_PODCAST_PORT | 8765 | Port HTTP |
| AUTO_PODCAST_LOG_LEVEL | INFO | Niveau des journaux |

Le serveur écoute volontairement sur l'interface locale par défaut. L'accès réseau, l'authentification, le déploiement et le service des fichiers frontend ne sont pas encore configurés.

## Lancer les tests

Depuis la racine :

    cd backend
    PYTHONPATH=src python -m unittest discover -s tests -v

Ou avec pytest :

    PYTHONPATH=src pytest -q

Les tests utilisent des fichiers audio temporaires générés pendant leur exécution ; aucun média réel n'est nécessaire.

## Segmentation de la voix off

La règle générale de la voix off est la suivante :

- un seul enregistrement source par épisode ;
- le même narrateur pour toutes les interventions ;
- les interventions sont déjà dans leur ordre éditorial ;
- pendant l'enregistrement, un silence continu d'au moins 20 secondes est laissé entre deux interventions ;
- ce silence est un **marqueur technique** : il est détecté, puis retiré ;
- le marqueur ne doit jamais apparaître dans la timeline finale ;
- les pauses plus courtes restent dans l'intervention, sauf règle explicitement définie par le profil.

Le backend comporte un premier service de segmentation basé sur soundfile et numpy, déjà présents dans requirements.txt. Il lit l'enregistrement par blocs, détecte les marqueurs internes et écrit les interventions bout à bout dans un fichier WAV float32.

### Seuil de silence

Le seuil de niveau audio en dBFS n'a pas encore été validé. Il est donc **obligatoire et explicite** dans SilenceMarkerSettings : aucun seuil par défaut n'est appliqué.

Avant une utilisation réelle, il faudra mesurer plusieurs enregistrements représentatifs et choisir le seuil qui sépare correctement la voix, le bruit de fond et les marqueurs. Le service accepte aussi une durée de fenêtre d'analyse, avec une valeur technique initiale de 10 ms, ajustable.

### Exemple d'utilisation Python

Depuis backend/ avec PYTHONPATH=src, construire explicitement les paramètres puis appeler le cas d'utilisation :

    from autopodcast.application.segment_voice_off import segment_voice_off
    from autopodcast.infrastructure.audio.voice_off_segmenter import SilenceMarkerSettings

    settings = SilenceMarkerSettings(
        silence_threshold_dbfs=threshold_dbfs,  # Valeur à définir après calibration
        frame_duration_ms=10.0,
    )

    result = segment_voice_off(
        source_path="media/voix_off_originale.wav",
        output_path="work/voix_off_sans_marqueurs.wav",
        settings=settings,
    )

    print("Interventions :", len(result.track.segments))
    print("Marqueurs retirés :", result.marker_silences_ms)
    print("Durée source (ms) :", result.source_duration_ms)
    print("Durée nettoyée (ms) :", result.cleaned_duration_ms)
    print("Fichier nettoyé :", result.cleaned_file)

Le fichier nettoyé est en WAV float32. Le service ne modifie pas le fichier source. Il ne positionne pas encore les interventions sur la timeline finale : cette responsabilité appartient au moteur de planification des profils.

## Documentation de conception

Les décisions importantes sont documentées dans docs/conception/README.md.

- docs/conception/interface/01-interface-utilisateur.md
- docs/conception/backend/01-architecture-backend.md
- docs/conception/regles-communes/01-voix-off.md
- docs/conception/profils/01-alternance-voix-chants.md

## État des fonctionnalités

| Fonctionnalité | État |
|---|---|
| Squelette backend modulaire | Initialisé |
| API de santé | Disponible |
| Modèle métier de voix off unique | Disponible |
| Segmentation par marqueur de 20 secondes | Première implémentation |
| Détection DSP avec seuil validé sur des prises réelles | À valider |
| Gestion des épisodes | À développer |
| Bibliothèque de médias | À développer |
| Moteur de timeline | À développer |
| Traitements DSP complets | À développer |
| Interface Web de production | À développer |
| Export final des épisodes | À développer |

## Contribution et règles de développement

- Garder les modules courts et spécialisés.
- Ajouter des tests pour chaque règle métier ou traitement audio.
- Ne pas mettre de logique métier dans les routes HTTP.
- Ne pas ajouter de dépendance Python sans mise à jour autorisée de requirements.txt.
- Mettre à jour les documents de conception quand une règle fonctionnelle est confirmée.
- Ne jamais remplacer une règle confirmée par une hypothèse non validée.

## Licence

Aucune licence open source n'est encore définie. Ne pas supposer que le contenu du dépôt peut être redistribué ou réutilisé sans restriction.
