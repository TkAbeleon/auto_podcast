# Maquettes de l'interface Auto Podcast

Ce dossier contient les **sept maquettes HTML de référence** utilisées pour concevoir l'interface Web d'Auto Podcast.

Ces fichiers servent de références visuelles et ergonomiques. Ils ne constituent pas le frontend de production et ne définissent pas, à eux seuls, les règles métier ni les contrats API.

**Document associé :** [Refonte de l'interface — décembre 2026 (v0.3.0)](02-refonte-interface-2026-12.md) — écrans modifiés, composants créés, correction du téléchargement du profil 01, vumètre temps réel, journal des traitements et vérifications exécutées.

## 1. Inventaire

| N° | Écran | Fichier |
|---:|---|---|
| 01 | Tableau de bord | [code.html](Maquette/tableau_de_bord_auto_podcast/code.html) |
| 02 | Épisodes | [code.html](Maquette/pisodes_auto_podcast/code.html) |
| 03 | Création d'un épisode | [code.html](Maquette/cr_ation_d_un_pisode_auto_podcast/code.html) |
| 04 | Bibliothèque audio | [code.html](Maquette/biblioth_que_audio_auto_podcast/code.html) |
| 05 | Profils et règles de podcast | [code.html](Maquette/profils_et_r_gles_de_podcast_auto_podcast/code.html) |
| 06 | Éditeur de montage | [code.html](Maquette/diteur_de_montage_auto_podcast/code.html) |
| 07 | Export de l'épisode | [code.html](Maquette/export_de_l_pisode_auto_podcast/code.html) |

## 2. Rôle de chaque écran

### 01 — Tableau de bord

Vue d'ensemble de l'activité :
- état du moteur audio ;
- action « Nouvel épisode » ;
- épisode à reprendre ;
- derniers épisodes ;
- activité récente.

Les noms, durées, nombres de fichiers et états affichés sont des données fictives de démonstration.

### 02 — Épisodes

Liste des projets avec :
- recherche ;
- filtres par profil et statut ;
- durée cible et durée calculée ;
- date de modification ;
- accès à l'éditeur.

Les filtres et données visibles dans la maquette illustrent le comportement attendu. Ils ne signifient pas que l'API Episodes existe déjà.

### 03 — Création d'un épisode

Parcours guidé en quatre étapes :
1. Informations de l'épisode ;
2. Importation audio ;
3. Attribution des rôles et ordre éditorial ;
4. Vérification avant analyse.

Les profils, formats de fichiers, durées et médias visibles sont des exemples. Les formats d'import réellement proposés devront dépendre des capacités implémentées dans le backend.

### 04 — Bibliothèque audio

Consultation et réutilisation de médias :
- filtres par catégorie (génériques, voix, chants, fonds dédiés) ;
- recherche et tri ;
- aperçu du média sélectionné ;
- métadonnées et utilisation dans les épisodes.

Le système réel de stockage, les règles de copie/référence et les métadonnées disponibles restent à définir.

### 05 — Profils et règles de podcast

Présentation des profils, de leur structure, des médias attendus et des contraintes.

**Attention :** la maquette présente plusieurs profils à titre de démonstration. À ce jour, seul le profil 01 « Alternance voix / chants avec fonds superposés » possède une spécification fonctionnelle détaillée dans `../profils/01-alternance-voix-chants.md`. Ne pas inventer les règles des autres profils.

### 06 — Éditeur de montage

Écran principal de production :
- barre de lecture ;
- timeline multipiste ;
- pistes de génériques, voix off, chants et fond dédié ;
- validation des contraintes ;
- panneau d'inspection du bloc sélectionné.

Les valeurs de durée, de position, d'atténuation et les noms de fichiers sont fictifs. La timeline doit présenter une seule source de voix off par épisode, segmentée en interventions ordonnées.

Les règles du profil 01 doivent être tirées du document métier, pas des valeurs d'exemple ou des phrases provisoires contenues dans la maquette.

### 07 — Export de l'épisode

Récapitulatif des paramètres et du résultat :
- format ;
- destination ;
- loudness et niveau de crête ;
- métadonnées ;
- validation du montage.

Les formats WAV/FLAC/MP3 et les réglages affichés ne doivent être proposés dans la version réelle que s'ils sont effectivement pris en charge et validés par le backend.

## 3. Palette visuelle

Les maquettes s'appuient sur les couleurs officielles :

| Nom | Code |
|---|---|
| Lavender Mist | `#f4effaff` |
| Dark Amethyst | `#2f184bff` |
| Indigo Velvet | `#532b88ff` |
| Lavender Purple | `#9b72cfff` |
| Wisteria | `#c8b1e4ff` |

La direction visuelle est « Clean Studio / Soft Professional » : interface lumineuse, aérée, navigation stable et éditeur multipiste lisible.

## 4. Dépendances et limites des fichiers HTML

Les maquettes sont des prototypes autonomes et peuvent charger :
- Tailwind CSS depuis `cdn.tailwindcss.com` ;
- des polices depuis Google Fonts ;
- Material Symbols depuis Google Fonts.

Elles peuvent donc nécessiter une connexion Internet pour reproduire exactement leur apparence. Ne pas supposer que ces ressources sont disponibles dans l'environnement de production.

Les scripts JavaScript intégrés servent à démontrer des interactions locales. Ils n'appellent pas le backend actuel et ne constituent pas des contrats API.

## 5. Règles de réutilisation

Lors de la création du frontend réel :

- reprendre les principes de mise en page et les composants communs ;
- centraliser les couleurs, espacements, typographies et styles ;
- ne pas copier les données fictives comme des données applicatives ;
- ne pas faire croire qu'une analyse, une génération ou un export a réussi sans réponse réelle du backend ;
- ne pas exposer un bouton qui n'a pas d'action fonctionnelle ;
- connecter les écrans via des contrats API définis et testés ;
- utiliser les spécifications métier comme seule source de vérité pour les règles de montage.

Le fichier `../code.html` à la racine du dossier interface est une ancienne maquette isolée de l'éditeur. La référence actuelle de l'éditeur est celle de ce dossier Maquette, entrée 06.
