# Refonte de l'interface — décembre 2026 (v0.3.0)

Ce document décrit la refonte complète de l'interface Web d'Auto Podcast :
les écrans modifiés, les composants créés, les fonctionnalités défectueuses
corrigées (notamment le téléchargement des résultats du profil 01
« 1 h 30 ») et les vérifications réellement exécutées.

## 1. Objectifs de la refonte

- Une identité visuelle unique sur les sept écrans (palette officielle :
  Lavender Mist, Dark Amethyst, Indigo Velvet, Lavender Purple, Wisteria),
  en cohérence avec les maquettes de `docs/conception/interface/Maquette/`.
- Une bibliothèque d'icônes cohérente (aucun mélange d'émojis, de SVG
  improvisés et de libellés disparates).
- Une responsivité complète : bureau, portable, tablette, smartphone.
- La correction du téléchargement des rendus du profil 01, dont les
  fichiers longs (≈ 1 h 30, plusieurs centaines de Mo) ne pouvaient pas
  être récupérés.
- Un moniteur audio temps réel honnête (mesure du flux réellement lu).
- Un journal des traitements compréhensible (horodatage, gravité, étape,
  fichier concerné, détails d'erreur).

Aucune règle métier de montage n'a été modifiée : planificateur, mixeur et
segmentation restent inchangés fonctionnellement.

## 2. Composants créés

| Composant | Fichier | Rôle |
|---|---|---|
| Bibliothèque d'icônes SVG | `frontend/js/icons.js` | Une seule source d'icônes (trait 24×24, épaisseur 1,8) pour tous les boutons, la navigation et le journal ; les icônes décoratives sont masquées aux lecteurs d'écran. |
| Notifications et confirmation | `frontend/js/ui.js` | Toasts (succès, avertissement, erreur) et modale de confirmation accessible pour les actions destructrices (remplace `window.confirm`). |
| Vumètre temps réel | `frontend/js/audio/level-meter.js` | Mesure Web Audio du flux réellement lu : dBFS, RMS (ballistique), crête (marqueur maintenu 1,4 s), indicateur d'écrêtage réarmable, barres L/R, échelle -60…0 dBFS, historique 10 s. |
| Journal des traitements | `frontend/js/journal.js` | Historique des tâches d'un épisode : horodatage, niveau (info/succès/avertissement/erreur), étape, fichier concerné, détails d'erreur repliables. Rechargé automatiquement pendant les traitements actifs. |
| Aides API téléchargement | `frontend/js/api.js` | `downloadUrl.*` (mode attachment avec nom demandé) et `audioAvailable()` (sonde HEAD, repli Range). |

Composants réutilisés sans duplication : badges de statut, notices,
tableaux d'inspection, timeline SVG, progression (tout provient de
`format.js`, `timeline.js` et de la feuille de style commune).

## 3. Cause exacte du problème de téléchargement (profil 01) et correction

### Cause racine

`backend/src/autopodcast/api/routers/audio.py` servait chaque fichier en
chargeant **l'intégralité du contenu en mémoire** avant de répondre, avec
une boucle d'accumulation quadratique (`data += handle.read(...)`). Un
montage de 1 h 30 en WAV 48 kHz 16 bits stéréo pèse ≈ 1 Go : la réponse
provoquait des dizaines de Go de copies mémoire, bloquait la requête et
faisait échouer le téléchargement. Les petits fichiers d'essai passaient,
ce qui masquait l'anomalie.

### Corrections backend (routes `/episodes/{id}/audio/...`)

- Réponse en **flux continu** (`StreamingResponse`) : lecture par morceaux
  de 256 Ko, mémoire constante quel que soit le poids du fichier.
- `Content-Length` annoncé explicitement (barre de progression fiable).
- Support `Range` conservé (HTTP 206, recherche temporelle du lecteur) et
  étendu aux réponses partielles en flux ; requêtes invalides → 416 avec
  `Content-Range: bytes */taille`.
- Mode téléchargement : `?download=1&filename=…` renvoie
  `Content-Disposition: attachment` avec le nom demandé (RFC 5987 pour les
  accents + repli ASCII translittéré). Sans ce paramètre, la lecture reste
  `inline`.
- Réponses `HEAD` acceptées (méthodes GET + HEAD) : l'interface peut
  vérifier l'existence réelle du fichier avant d'afficher un bouton.
- Correction associée : les noms de fichiers importés conservent désormais
  leurs lettres accentuées (« Générique d'été.wav » ne devient plus
  « G_n_rique_d_t_.wav ») — le nom n'est jamais utilisé comme chemin de
  stockage (identifiant interne UUID).

### Corrections frontend

- L'éditeur expose une carte « Résultat final » avec téléchargement
  (bouton actif uniquement si le fichier existe réellement, nom suggéré
  `Titre_XXhYYmZZs.wav`), et l'écran Export sonde la disponibilité avant
  d'afficher le bouton : plus aucun cas où un clic enregistre une réponse
  d'erreur JSON comme si c'était l'audio.
- La voix off nettoyée (résultat du découpage automatique par silences)
  est désormais accessible : écoute, téléchargement et bouton « Segmenter
  maintenant » dans l'éditeur **et** dans l'assistant de création.
- Pendant le traitement, le bouton passe en état occupé (libellé visible,
  icône animée) ; quand aucun résultat n'existe, un message honnête
  remplace le bouton.

## 4. Le moniteur de décibels (vumètre)

- **Mesure réelle** : `MediaElementAudioSourceNode` + `AnalyserNode`
  (fftSize 2048, lissage désactivé) ; le graphe recolle vers la sortie pour
  que la lecture reste audible. Créé à la première lecture (politique
  autoplay), fermé proprement à la destruction de l'écran.
- **dBFS** : mesure numérique relative au maximum représentable (0 dBFS) ;
  le composant n'est pas un sonomètre acoustique et ne prétend rien mesurer
  côté backend — seules les données du flux lu sont affichées. Les mesures
  statiques du rendu (crête, durée, taille) proviennent du `montage.json`
  écrit par le mixeur.
- **Mono/stéréo** : deux analyseurs systématiques ; certains navigateurs
  annoncent deux canaux même pour un fichier mono, la classification se
  fait donc sur les données réelles par trame (canal droit strictement
  silencieux pendant que le gauche est actif = mono) et se corrige
  d'elle-même. Vérifié en mono (barre unique « Mono ») et en stéréo
  (barres L/R distinctes).
- **Zones** : normale (< -12 dBFS), élevée (-12 → -6), proche saturation
  (> -6, fond rouge) ; LED `CLIP` bloquante à partir de ≈ -0,01 dBFS,
  réarmable au clic.
- **État à l'arrêt** : barres vides, mesures « — », aucune valeur prétendue.
- **Emplacements** : barre de lecture de l'éditeur (montage final), aperçu
  de la bibliothèque, lecteur de l'écran Export.

## 5. Journal des traitements (backend + frontend)

- Le domaine `Task` porte désormais un journal (`Task.logs`) : entrées
  horodatées avec niveau. Le gestionnaire de tâches journalise la mise en
  file, le démarrage, la fin et les échecs ; les services ajoutent leurs
  étapes réelles (segmentation avec nom de fichier et seuil, nombre
  d'interventions et durée des marqueurs retirés, préparation des sources,
  timeline calculée avec nombre de segments et durée, conflits bloquants
  listés, mixage, rendu disponible avec taille et crête).
- L'API `GET /tasks/{id}` et `GET /episodes/{id}/tasks` exposent le
  journal (contrat étendu sans rupture : nouveaux champs, champs existants
  inchangés).
- Le panneau « Journal des traitements » (éditeur et export) liste les
  tâches avec progression, messages, gravité par couleur + icône (la
  couleur ne porte jamais l'information seule), et détails techniques
  repliables en cas d'erreur.

## 6. Harmonisation et ergonomie

- **Palette et style** : `tokens.css` étendu (ombres, états, espacements),
  `app.css` réécrit ; boutons en `inline-flex` avec icônes alignées, états
  survol/actif/désactivé/en cours (icône rotative) visibles.
- **Navigation** : icônes dans la barre latérale ; sur mobile la barre
  devient un en-tête compact avec bouton hamburger (aria-expanded) et
  refermeture automatique après un clic.
- **Tableau de bord** : statistiques réelles (épisodes, terminés, à
  corriger, rendus prêts), actions rapides, état du moteur avec aide au
  démarrage en cas d'échec.
- **Épisodes** : assistant numéroté, icônes par rôle dans les emplacements
  d'import, réordonnancement des chants par boutons d'icônes avec
  infobulles, suppression confirmée par modale, toasts de succès/erreur.
- **Bibliothèque** : onglets avec icônes et compteurs, aperçu avec
  vumètre et téléchargement par fichier, métadonnées réelles.
- **Profils / Paramètres** : cartes harmonisées, mention des
  téléchargements en flux continu.
- **Accessibilité** : libellés conservés partout (une icône ne remplace
  jamais un texte utile), `aria-label` sur les actions iconographiques,
  focus visibles, `prefers-reduced-motion` respecté.

## 7. Responsivité vérifiée

- 1440×900 : disposition complète (timeline + panneau latéral).
- 375×667 (smartphone) : navigation repliée, cartes empilées, aucun
  débordement horizontal (`scrollWidth == clientWidth` vérifié sur le
  tableau de bord et l'éditeur) ; la timeline reste défilable
  horizontalement dans son conteneur, par conception.

## 8. Vérifications réellement exécutées

- **Suite backend** : 143 tests passés (`PYTHONPATH=src pytest -q`),
  dont 13 nouveaux tests couvrant le téléchargement (attachment, nom RFC
  5987, octets identiques, Range 206/416, erreurs JSON quand le fichier
  manque) et le journal des tâches (analyse, montage, échec journalisé).
- **Scénario E2E complet contre le serveur réel** (script
  `e2e_full_flow.py`) : 25/25 contrôles — création d'épisode, import de
  médias réels (voix à 3 interventions + marqueurs de 21 s, génériques,
  2 chants dont un stéréo, fond dédié), analyse, montage terminé
  (timeline 10 segments, rendu 222 s), téléchargement du montage
  (200, `attachment`, octets = taille annoncée, en-tête WAV valide),
  Range 206 avec extrait exact, 416 hors bornes, segmentation (3
  interventions, piste nettoyée plus courte que la source), gros fichier
  stéréo de 346 Mo téléchargé en 0,4 s en flux continu avec
  `Content-Length` exact.
- **Navigateur réel (Chromium piloté)** : les 7 écrans ouverts sans erreur
  console ; vumètre validé en stéréo (L -11,0 dBFS / R -6,1 dBFS,
  crête -3,1 dBFS — valeurs cohérentes avec l'analyse backend du fichier
  joué) et en mono (barre unique, détection automatique) ; état « À
  l'arrêt » honnête après pause ; lien de téléchargement vérifié dans le
  navigateur (200, `audio/wav`, `attachment`, 42 624 044 octets) ; HEAD
  audio 200 ; navigation hamburger mobile ; journal affichant les entrées
  réelles du montage.
- **Syntaxe JavaScript** : tous les modules (`node --check`) passent.

## 9. Limites connues restantes

- La calibration du seuil de silence (-40 dBFS par défaut) reste à
  confirmer sur des enregistrements réels (inchangé, hors périmètre).
- L'export reste limité aux formats WAV pris en charge par libsndfile
  (MP3/FLAC à spécifier).
- Le suivi des traitements reste en mémoire (perte au redémarrage,
  documenté depuis v0.2.0) ; le journal suit le même cycle de vie.
- Le vumètre mesure le flux de lecture du navigateur : pendant un
  traitement backend long, aucune mesure de niveau n'est prétendue
  (conformément à la contrainte du cahier des charges).
