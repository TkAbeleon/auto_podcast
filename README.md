# Auto Podcast

**Auto Podcast** est une application Web de montage automatique d'émissions radio et de podcasts. Elle construit des timelines audio à partir de voix off, de chants, de génériques et de fonds musicaux, en respectant les contraintes définies par chaque profil de podcast.

Le projet utilise des traitements audio déterministes par **DSP**, sans intelligence artificielle ni machine learning.

> **État du projet : v0.3.0 — refonte complète de l'interface.** Le cycle complet est utilisable : création d'épisode, import des médias par rôle (jusqu'à 5 Go par fichier), analyse réelle, segmentation de la voix off, planification de la timeline du profil 01 (règles A–G avec signalement des conflits), rendu du mélange par blocs (ducking des chants, fond dédié atténué), écoute et téléchargement du résultat. La bibliothèque audio permet l'import, la recherche, le tri et l'envoi vers l'éditeur, qui embarque lui aussi un panneau d'import des médias. La v0.3.0 harmonise les sept écrans (identité visuelle unique, bibliothèque d'icônes SVG commune, responsive complet), corrige le téléchargement des rendus longs (flux continu sans chargement en mémoire, noms de fichiers préservés), ajoute un vumètre temps réel (dBFS, RMS, crête, écrêtage, stéréo/mono), un journal des traitements horodaté et l'écoute/téléchargement de la voix off nettoyée. Les points encore ouverts sont listés en section 11.

## 1. Objectifs

- Automatiser le montage de podcasts selon des profils configurables.
- Préserver l'ordre éditorial des voix et des éléments musicaux.
- Respecter les contraintes temporelles propres à chaque profil.
- Contrôler les chevauchements, les transitions, les niveaux audio et la durée finale.
- Signaler les conflits plutôt que violer silencieusement une règle.
- Séparer l'interface Web, les services applicatifs, le domaine métier et les traitements DSP.

## 2. Règles générales du projet

1. **Pas d'IA/ML.** Les analyses et décisions audio reposent sur des méthodes DSP déterministes.
2. **Dépendances Python strictes.** Utiliser uniquement les bibliothèques tierces déjà autorisées dans [requirements.txt](requirements.txt). Les lignes commentées de ce fichier ne sont pas actives. Ne pas ajouter de dépendance sans validation explicite.
3. **Architecture modulaire.** Une responsabilité par module. Les routes HTTP ne contiennent ni règles de montage ni code DSP.
4. **Profils indépendants.** Une règle propre à un podcast ne devient pas automatiquement une règle générale.
5. **Pas de modification silencieuse du contenu protégé.** Si les contraintes sont incompatibles, le moteur doit signaler le conflit.
6. **Interface Web.** Le produit utilise HTML, CSS et JavaScript dans le navigateur ; Python assure l'orchestration et le traitement audio.

## 3. Documents à lire en premier

- [Instructions pour Claude Code](CLAUDE.md) — contexte persistant, contraintes de développement et règles de contribution.
- [Index de conception](docs/conception/README.md) — décisions fonctionnelles et techniques.
- [Conception de l'interface Web](docs/conception/interface/01-interface-utilisateur.md) — identité visuelle, navigation et écrans.
- [Index des maquettes](docs/conception/interface/README.md) — sept maquettes HTML de référence.
- [Architecture backend](docs/conception/backend/01-architecture-backend.md) — couches et responsabilités Python.
- [Contrat API épisodes](docs/conception/backend/02-contrat-api-episodes.md) et [contrat API montage](docs/conception/backend/03-contrat-api-montage.md) — contrats HTTP implémentés.
- [Règle commune de voix off](docs/conception/regles-communes/01-voix-off.md) — enregistrement unique et silences-marqueurs de 20 secondes.
- [Profil 01 — Alternance voix / chants](docs/conception/profils/01-alternance-voix-chants.md) — contraintes propres au premier format étudié, avec les décisions d'implémentation de la v1.
- [Refonte de l'interface — décembre 2026](docs/conception/interface/02-refonte-interface-2026-12.md) — contenu de la v0.3.0, cause et correction du problème de téléchargement, vérifications exécutées.

## Démarrer l'application

Deux scripts selon votre situation :

| Situation | Commande |
|---|---|
| Le venv n'est **pas** activé (crée `.venv`, l'active, installe les dépendances si besoin, lance) | `./start-with-venv.sh` |
| Le venv est **déjà activé** (lance directement) | `./start.sh` (ajouter `--install` au premier lancement) |

Options communes : `--open` (ouvrir le navigateur), `--help`. `start-with-venv.sh` accepte aussi `--no-install`.

Méthode manuelle :

    pip install -r requirements.txt
    cd backend
    PYTHONPATH=src uvicorn autopodcast.api.app:get_app --factory --host 0.0.0.0 --port 8765

**Interface Web : http://127.0.0.1:8765/app/ (local) ou http://<IP_DU_SERVEUR>:8765/app/ (réseau local).** — Documentation OpenAPI : http://127.0.0.1:8765/api/v1/docs. Voir [backend/README.md](backend/README.md).

## 4. Maquettes de l'interface

Les maquettes sont conservées dans `docs/conception/interface/Maquette/`. Elles servent de **référence visuelle et ergonomique** ; les écrans de production reprennent leur structure (palette officielle, navigation, éditeur multipiste) avec les données réelles du backend.

| Écran | Maquette | Écran de production |
|---|---|---|
| Tableau de bord | [Ouvrir la maquette](docs/conception/interface/Maquette/tableau_de_bord_auto_podcast/code.html) | `#/tableau-de-bord` |
| Épisodes | [Ouvrir la maquette](docs/conception/interface/Maquette/pisodes_auto_podcast/code.html) | `#/episodes` (liste + assistant de création en 4 étapes) |
| Création d'un épisode | [Ouvrir la maquette](docs/conception/interface/Maquette/cr_ation_d_un_pisode_auto_podcast/code.html) | intégré à `#/episodes` |
| Bibliothèque audio | [Ouvrir la maquette](docs/conception/interface/Maquette/biblioth_que_audio_auto_podcast/code.html) | `#/bibliotheque` (import par rôle, onglets, recherche, tri, aperçu, envoi vers l'éditeur) |
| Profils et règles | [Ouvrir la maquette](docs/conception/interface/Maquette/profils_et_r_gles_de_podcast_auto_podcast/code.html) | `#/profils` |
| Éditeur de montage | [Ouvrir la maquette](docs/conception/interface/Maquette/diteur_de_montage_auto_podcast/code.html) | `#/editeur/{id}` |
| Export d'un épisode | [Ouvrir la maquette](docs/conception/interface/Maquette/export_de_l_pisode_auto_podcast/code.html) | `#/export/{id}` |

Les maquettes utilisent des données d'exemple, Tailwind chargé par CDN, des polices Google et Material Symbols. La version de production n'utilise aucun framework : HTML/CSS/JavaScript natifs, palette officielle uniquement. Les valeurs affichées dans les maquettes ne constituent pas des paramètres métier.

Voir [docs/conception/interface/README.md](docs/conception/interface/README.md) pour l'inventaire et les limites détaillées.

## 5. Architecture du dépôt

```text
auto_podcast/
├── CLAUDE.md
├── README.md
├── .gitignore
├── requirements.txt
├── start.sh                     # Démarrage (venv déjà activé)
├── start-with-venv.sh           # Démarrage (crée/active le venv)
│
├── frontend/                    # Interface Web de production (servie sous /app)
│   ├── index.html
│   ├── css/                     # tokens.css (palette officielle) + app.css
│   └── js/                      # modules ES : api, icônes, ui, journal, vumètre, écrans, timeline SVG
│
├── backend/
│   ├── README.md
│   ├── src/autopodcast/
│   │   ├── api/                 # FastAPI : fabrique, routeurs, schémas, erreurs
│   │   ├── application/         # Cas d'utilisation (épisodes, médias, analyse, montage, tâches)
│   │   ├── config/              # Configuration
│   │   ├── domain/              # Entités et règles métier (voix off, montage, planning, timeline)
│   │   └── infrastructure/      # Adaptateurs : stockage JSON, DSP audio (analyse, rééchantillonnage, mixeur)
│   └── tests/
│
└── docs/
    └── conception/
        ├── backend/
        ├── interface/
        │   └── Maquette/
        ├── profils/
        └── regles-communes/
```

## 6. Technologies et environnement

### Backend

- Python 3.11+.
- FastAPI + Uvicorn (framework HTTP officiel, décision validée).
- `soundfile` et `numpy` pour la segmentation de la voix off et le mixage ; `scipy` pour le rééchantillonnage polyphase déterministe.
- Autres traitements réalisés uniquement avec les dépendances autorisées dans `requirements.txt`.

### Frontend

- HTML, CSS et JavaScript natifs (modules ES), sans framework ni dépendance de build.
- Palette officielle et direction « Clean Studio / Soft Professional ».
- Timeline multipiste rendue en SVG dans le navigateur.
- Bibliothèque d'icônes SVG unique (`frontend/js/icons.js`) : mêmes proportions et épaisseur de trait partout, aucun mélange d'émojis ou de symboles improvisés.
- Vumètre temps réel (`frontend/js/audio/level-meter.js`) : mesure Web Audio du flux réellement lu (AnalyserNode), dBFS, RMS avec ballistique, crête avec marqueur maintenu, indicateur d'écrêtage réarmable, barres gauche/droite (une barre pour une source mono), échelle graduée -60…0 dBFS et historique de 10 s.
- Journal des traitements (`frontend/js/journal.js`) : historique horodaté des tâches (analyse, segmentation, montage) avec niveau de gravité et détails d'erreur consultables ; les entrées proviennent du champ `Task.logs` écrit réellement par le backend.
- Responsive : navigation repliable sur mobile (hamburger), dispositions empilées sur tablette, aucun débordement horizontal.

### Dépendances système

Certaines bibliothèques audio peuvent nécessiter des composants système, par exemple `libsndfile` pour SoundFile. Ces composants ne sont pas des bibliothèques Python supplémentaires.

## 7. Installation du backend

Depuis la racine du dépôt :

```bash
python3 --version
python3 -m venv .venv
source .venv/bin/activate
python -m pip install --upgrade pip
python -m pip install -r requirements.txt
```

Installe au préalable les dépendances système audio nécessaires à ta distribution Linux.

## 8. Démarrer l'API

Depuis la racine :

```bash
cd backend
PYTHONPATH=src python -m autopodcast
```

Adresse locale : `http://127.0.0.1:8765` — depuis un autre appareil : `http://<IP_DU_SERVEUR>:8765`.

Vérifier l'état du backend :

```bash
curl http://127.0.0.1:8765/api/v1/health
```

Réponse indicative :

```json
{
  "status": "ok",
  "service": "auto-podcast-backend",
  "version": "0.3.0"
}
```

Variables d'environnement :

| Variable | Défaut | Description |
|---|---|---|
| `AUTO_PODCAST_HOST` | `0.0.0.0` | Adresse d'écoute |
| `AUTO_PODCAST_PORT` | `8765` | Port HTTP |
| `AUTO_PODCAST_LOG_LEVEL` | `INFO` | Niveau de journalisation |
| `AUTO_PODCAST_DATA_DIR` | `data/` à la racine | Métadonnées, sources et résultats |
| `AUTO_PODCAST_FRONTEND_DIR` | `frontend/` à la racine | Dossier du frontend servi sous `/app` |
| `AUTO_PODCAST_MAX_UPLOAD_BYTES` | `5368709120` (5 Go) | Taille maximale d'un fichier audio importé, en octets |

Le serveur écoute sur toutes les interfaces réseau (`0.0.0.0`) par défaut. Depuis un autre appareil du même réseau, utilisez `http://<IP_DU_SERVEUR>:8765/app/`. L'accès dépend du pare-feu et du réseau ; aucune authentification n'est configurée. N'exposez pas directement ce serveur sur Internet.

## 9. Tests

Depuis la racine :

```bash
cd backend
PYTHONPATH=src python -m unittest discover -s tests -v
```

Ou avec pytest :

```bash
PYTHONPATH=src pytest -q
```

Les tests génèrent des fichiers audio synthétiques temporaires ; aucun fichier audio réel n'est nécessaire. La suite couvre le domaine (voix off, réglages, planification profil 01), le DSP (segmentation, rééchantillonnage, mixeur) et les contrats HTTP (épisodes, médias, analyse, montage, audio, journal des tâches).

**Important :** la présence de tests dans le dépôt ne signifie pas qu'ils ont été exécutés dans tous les environnements. Toujours exécuter les tests après une modification et rapporter leur résultat réel.

## 10. Voix off : règle commune à tous les profils

Chaque épisode possède une seule source d'enregistrement de voix off, avec le même narrateur et les interventions déjà dans leur ordre éditorial.

Pendant l'enregistrement, un silence continu d'au moins **20 secondes** est laissé entre deux interventions. Ce silence est un marqueur technique :
- il sert à repérer les frontières des interventions ;
- il est supprimé après segmentation ;
- il ne doit jamais être diffusé ni apparaître comme une pause dans la timeline finale ;
- les pauses plus courtes restent à l'intérieur de l'intervention, sauf règle explicitement définie par le profil.

Le backend l'implémente dans :
- `backend/src/autopodcast/domain/voice_off.py` ;
- `backend/src/autopodcast/infrastructure/audio/voice_off_segmenter.py` ;
- `backend/src/autopodcast/application/segment_voice_off.py` et `application/voice_off_processing.py`.

Le service analyse les fichiers par blocs, détecte les silences internes selon un seuil RMS/dBFS configuré, puis écrit les interventions bout à bout dans un nouveau WAV float32. Le fichier source n'est pas modifié. Les bornes des interventions sont persistées (`work/voice_off_segments.json`) pour alimenter le planificateur.

Le seuil dBFS n'est pas calibré avec des enregistrements réels : la valeur par défaut (-40 dBFS) est une convention modifiable par épisode dans les réglages de montage et par requête de segmentation. La fenêtre de 10 ms est un réglage technique initial ajustable, pas une règle métier définitive.

## 11. État des fonctionnalités

| Fonctionnalité | État |
|---|---|
| Architecture backend modulaire (FastAPI, couches séparées) | Présente |
| API de santé et documentation OpenAPI | Présente |
| Modèle métier de voix off unique | Présent |
| Détection et retrait des marqueurs de 20 secondes | Implémentée (seuil non calibré, configurable) |
| Gestion et persistance des épisodes (créer, renommer, supprimer, statuts) | Implémentée |
| Bibliothèque de médias par rôle (voix, génériques, chants ordonnés, fond dédié) | Implémentée |
| Import audio jusqu'à 5 Go par fichier (limite configurable par environnement) | Implémenté |
| Bibliothèque audio : import, onglets par rôle, recherche, tri, aperçu, envoi vers l'éditeur | Implémentée |
| Panneau d'import des médias directement dans l'éditeur | Implémenté |
| Analyse réelle des médias (durée, fréquence, crête, RMS) | Implémentée |
| Planificateur de timeline du profil 01 (règles A–G + validation) | Implémenté |
| Mixage DSP par blocs (ducking des chants, fond dédié, WAV 16/24/float) | Implémenté |
| Suivi des traitements longs (progression réelle, messages) | Implémenté |
| Journal des traitements horodaté (étapes, fichiers, erreurs) par tâche | Implémenté |
| Écoute des résultats (HTTP 206, recherche temporelle) | Implémenté |
| Téléchargement des résultats en flux continu (montage, voix off nettoyée, sources) avec nom de fichier préservé (accents compris) et sondage de disponibilité | Implémenté |
| Vumètre temps réel (dBFS, RMS, crête, écrêtage, mono/stéréo, historique) dans l'éditeur, la bibliothèque et l'export | Implémenté |
| Interface Web de production (7 écrans connectés, identité visuelle unique, icônes cohérentes) | Implémentée |
| Responsivité (bureau, portable, tablette, smartphone) | Implémentée |
| Notifications et confirmations ergonomiques (toasts, modale de confirmation des suppressions) | Implémentées |
| Calibration du seuil de silence sur des voix réelles | À faire |
| Gestion manuelle de la timeline après génération | Non décidé (hors v1) |
| Formats d'export autres que WAV (MP3/FLAC selon libsndfile) | À préciser et valider |
| Loudness/mastering final (EBU R128…) | À spécifier |
| Autres profils de podcast | En attente de spécification |

## 12. Règles de contribution

- Lire `CLAUDE.md` avant de modifier le code.
- Lire les documents de conception qui concernent la fonctionnalité.
- Créer une branche de travail ; ne pas pousser directement sur `main` sans demande explicite du propriétaire.
- Garder les modules spécialisés et les fonctions courtes.
- Ajouter des tests pour les nouvelles règles métier et les traitements audio.
- Définir les contrats API avant de relier un écran à un endpoint.
- Ne pas introduire de dépendance Python non autorisée.
- Ne pas inventer de règle métier à partir d'une valeur d'exemple des maquettes.
- Mettre à jour le README et les documents de conception lorsque le comportement du projet évolue.

## Licence

Aucune licence open source n'est encore définie. Ne pas supposer que le contenu du dépôt peut être redistribué ou réutilisé sans restriction.
