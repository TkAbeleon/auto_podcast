# Auto Podcast

**Auto Podcast** est une application Web de montage automatique d'émissions radio et de podcasts. Elle construit des timelines audio à partir de voix off, de chants, de génériques et de fonds musicaux, en respectant les contraintes définies par chaque profil de podcast.

Le projet utilise des traitements audio déterministes par **DSP**, sans intelligence artificielle ni machine learning.

> **État du projet : développement initial.** Le socle backend Python, l'API de santé et une première segmentation de la voix off sont présents. Sept maquettes HTML décrivent l'interface cible. Le frontend de production, la gestion des épisodes, la bibliothèque réelle de médias et le moteur complet de montage restent à développer.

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
- [Règle commune de voix off](docs/conception/regles-communes/01-voix-off.md) — enregistrement unique et silences-marqueurs de 20 secondes.
- [Profil 01 — Alternance voix / chants](docs/conception/profils/01-alternance-voix-chants.md) — contraintes propres au premier format étudié.

## Démarrer le backend

Deux scripts selon votre situation :

| Situation | Commande |
|---|---|
| Le venv n'est **pas** activé (crée `.venv`, l'active, installe les dépendances si besoin, lance) | `./start-with-venv.sh` |
| Le venv est **déjà activé** (lance directement) | `./start.sh` (ajouter `--install` au premier lancement) |

Options communes : `--open` (ouvrir le navigateur), `--help`. `start-with-venv.sh` accepte aussi `--no-install`.

Méthode manuelle :

    pip install -r requirements.txt
    cd backend
    PYTHONPATH=src uvicorn autopodcast.api.app:get_app --factory --host 127.0.0.1 --port 8765

Interface Web : http://127.0.0.1:8765/app/ — Documentation OpenAPI : http://127.0.0.1:8765/api/v1/docs. Voir [backend/README.md](backend/README.md).

## 4. Maquettes de l'interface

Les maquettes sont conservées dans `docs/conception/interface/Maquette/`. Elles servent de **référence visuelle et ergonomique**, pas de frontend déjà fonctionnel ni de contrat API.

| Écran | Maquette |
|---|---|
| Tableau de bord | [Ouvrir la maquette](docs/conception/interface/Maquette/tableau_de_bord_auto_podcast/code.html) |
| Épisodes | [Ouvrir la maquette](docs/conception/interface/Maquette/pisodes_auto_podcast/code.html) |
| Création d'un épisode | [Ouvrir la maquette](docs/conception/interface/Maquette/cr_ation_d_un_pisode_auto_podcast/code.html) |
| Bibliothèque audio | [Ouvrir la maquette](docs/conception/interface/Maquette/biblioth_que_audio_auto_podcast/code.html) |
| Profils et règles | [Ouvrir la maquette](docs/conception/interface/Maquette/profils_et_r_gles_de_podcast_auto_podcast/code.html) |
| Éditeur de montage | [Ouvrir la maquette](docs/conception/interface/Maquette/diteur_de_montage_auto_podcast/code.html) |
| Export d'un épisode | [Ouvrir la maquette](docs/conception/interface/Maquette/export_de_l_pisode_auto_podcast/code.html) |

Les maquettes utilisent actuellement des données d'exemple, Tailwind chargé par CDN, des polices Google et Material Symbols. Ne pas recopier automatiquement ces dépendances ou ces données dans la version de production. Les valeurs affichées dans les maquettes ne constituent pas nécessairement des paramètres métier validés.

Voir [docs/conception/interface/README.md](docs/conception/interface/README.md) pour l'inventaire et les limites détaillées.

## 5. Architecture actuelle du dépôt

```text
auto_podcast/
├── CLAUDE.md
├── README.md
├── .gitignore
├── requirements.txt
├── start.sh                     # Démarrage (venv déjà activé)
├── start-with-venv.sh           # Démarrage (crée/active le venv)
│
├── frontend/                    # Squelette Web HTML/CSS/JS natifs (servi sous /app)
│
├── backend/
│   ├── README.md
│   ├── src/autopodcast/
│   │   ├── api/                 # FastAPI : app, routeurs, schémas, erreurs
│   │   ├── application/         # Cas d'utilisation
│   │   ├── config/              # Configuration
│   │   ├── domain/              # Entités et règles métier
│   │   └── infrastructure/      # Adaptateurs techniques et audio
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

Le dossier `frontend/` de production n'est pas encore créé. Les maquettes HTML restent dans la documentation.

## 6. Technologies et environnement

### Backend

- Python 3.11+.
- Serveur HTTP de base basé sur la bibliothèque standard.
- `soundfile` et `numpy` pour la première implémentation de segmentation vocale.
- Autres traitements à réaliser uniquement avec les dépendances autorisées dans `requirements.txt`.

### Frontend prévu

- HTML.
- CSS.
- JavaScript.
- Application Web accessible depuis un navigateur.

Aucun framework frontend n'est encore retenu. Privilégier les technologies natives tant qu'une décision différente n'a pas été validée.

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

Adresse locale par défaut :

`http://127.0.0.1:8765`

Vérifier l'état du backend :

```bash
curl http://127.0.0.1:8765/api/v1/health
```

Réponse indicative :

```json
{
  "status": "ok",
  "service": "auto-podcast-backend",
  "version": "0.1.0"
}
```

Variables d'environnement :

| Variable | Défaut | Description |
|---|---|---|
| `AUTO_PODCAST_HOST` | `127.0.0.1` | Adresse d'écoute |
| `AUTO_PODCAST_PORT` | `8765` | Port HTTP |
| `AUTO_PODCAST_LOG_LEVEL` | `INFO` | Niveau de journalisation |

Le serveur écoute volontairement sur l'interface locale par défaut. L'accès réseau, l'authentification, le déploiement et le service des fichiers frontend ne sont pas encore configurés.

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

Les tests de segmentation génèrent des fichiers audio temporaires. Aucun fichier audio réel n'est nécessaire pour les tests synthétiques.

**Important :** la présence de tests dans le dépôt ne signifie pas qu'ils ont été exécutés dans tous les environnements. Toujours exécuter les tests après une modification et rapporter leur résultat réel.

## 10. Voix off : règle commune à tous les profils

Chaque épisode possède une seule source d'enregistrement de voix off, avec le même narrateur et les interventions déjà dans leur ordre éditorial.

Pendant l'enregistrement, un silence continu d'au moins **20 secondes** est laissé entre deux interventions. Ce silence est un marqueur technique :
- il sert à repérer les frontières des interventions ;
- il est supprimé après segmentation ;
- il ne doit jamais être diffusé ni apparaître comme une pause dans la timeline finale ;
- les pauses plus courtes restent à l'intérieur de l'intervention, sauf règle explicitement définie par le profil.

Le backend contient une première implémentation dans :
- `backend/src/autopodcast/domain/voice_off.py` ;
- `backend/src/autopodcast/infrastructure/audio/voice_off_segmenter.py` ;
- `backend/src/autopodcast/application/segment_voice_off.py`.

Le service analyse les fichiers par blocs, détecte les silences internes selon un seuil RMS/dBFS configuré, puis écrit les interventions bout à bout dans un nouveau WAV float32. Le fichier source n'est pas modifié.

Le seuil dBFS n'est pas encore calibré avec des enregistrements réels : il est donc obligatoire dans `SilenceMarkerSettings`. La fenêtre de 10 ms est un réglage technique initial ajustable, pas une règle métier définitive.

## 11. État des fonctionnalités

| Fonctionnalité | État |
|---|---|
| Architecture backend modulaire initiale | Présente |
| API de santé | Présente |
| Modèle métier de voix off unique | Présent |
| Détection et retrait des marqueurs de 20 secondes | Première implémentation |
| Calibration du seuil sur des voix réelles | À faire |
| Gestion et persistance des épisodes | À développer |
| Bibliothèque réelle de médias | À développer |
| API métier pour les écrans Web | À concevoir |
| Frontend Web de production | À développer |
| Planificateur de timeline par profil | À développer |
| Traitements DSP complets et export final | À développer |

## 12. Règles de contribution

- Lire `CLAUDE.md` avant de modifier le code.
- Lire les documents de conception qui concernent la fonctionnalité.
- Créer une branche de travail ; ne pas pousser directement sur `main`.
- Garder les modules spécialisés et les fonctions courtes.
- Ajouter des tests pour les nouvelles règles métier et les traitements audio.
- Définir les contrats API avant de relier un écran à un endpoint.
- Ne pas introduire de dépendance Python non autorisée.
- Ne pas inventer de règle métier à partir d'une valeur d'exemple des maquettes.
- Mettre à jour le README et les documents de conception lorsque le comportement du projet évolue.
- Ouvrir une pull request avec un résumé, les tests exécutés et les points restant à valider.

## Licence

Aucune licence open source n'est encore définie. Ne pas supposer que le contenu du dépôt peut être redistribué ou réutilisé sans restriction.
