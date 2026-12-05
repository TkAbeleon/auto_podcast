# Interface utilisateur — application Web de montage podcast

> **Statut : implémentée (v0.2.0).**
> HTML, CSS et JavaScript natifs sont retenus pour l'interface. L'application est utilisée depuis un navigateur Web et servie par le backend sous `/app`. Les sept écrans décrits ci-dessous sont connectés aux contrats API réels (aucun bouton fictif, aucune donnée d'exemple). Le détail des routes est dans `docs/conception/backend/02` et `03`.

## État d'implémentation par écran

| Écran | Route | État |
|---|---|---|
| Tableau de bord | `#/tableau-de-bord` | Implémenté : état du moteur, épisodes récents, accès direct |
| Épisodes | `#/episodes` | Implémenté : liste, recherche, filtres, renommage, suppression |
| Création | intégré à `#/episodes` | Implémenté : parcours en 4 étapes (informations, import par rôle, ordre des chants, analyse) |
| Bibliothèque audio | `#/bibliotheque` | Implémenté : médias par épisode, filtres par rôle, aperçu audio, métadonnées d'analyse |
| Profils | `#/profils` | Implémenté : profil 01 (médias attendus et contraintes servis par l'API) |
| Éditeur de montage | `#/editeur/{id}` | Implémenté : timeline SVG multipiste (génériques verrouillés, voix numérotées, chants avec enveloppe de ducking, fond dédié), barre de lecture, inspecteur, zone de validation, réglages, génération avec progression réelle |
| Export | `#/export/{id}` | Implémenté : récapitulatif mesuré (durée, crête, format), lecteur et téléchargement |
| Paramètres | `#/parametres` | Implémenté : informations honnêtes sur l'application et le moteur ; les réglages de montage vivent dans l'éditeur |

Les maquettes restent la référence visuelle et ergonomique (palette officielle, structure des écrans). Les données affichées dans les maquettes n'existent pas dans la production : tous les écrans affichent des données du backend ou un état vide explicite.

---

## Maquettes HTML de référence

Sept maquettes HTML ont été ajoutées dans le dossier `Maquette/` : tableau de bord, liste des épisodes, création, bibliothèque audio, profils, éditeur multipiste et export.

L'inventaire, les liens, les limites des données de démonstration et les consignes de réutilisation sont documentés dans [l'index des maquettes](README.md). Les maquettes sont des références visuelles ; les règles métier restent définies dans les documents communs et les documents des profils.

## 1. Vision du produit

L'application doit donner l'impression d'un **studio audio Web**, spécialisé dans la préparation et le montage automatique d'émissions radio/podcast.

L'interface doit rendre un processus audio complexe compréhensible, sans demander à l'utilisateur de connaître les détails du DSP ou de la programmation temporelle.

L'utilisateur doit pouvoir :
- créer un épisode et choisir son profil de podcast ;
- importer et organiser les fichiers audio ;
- associer les fichiers à leur rôle (générique, voix, chant, fond dédié, etc.) ;
- lancer l'analyse et la génération automatique du montage ;
- comprendre les décisions du moteur et repérer les contraintes non satisfaites ;
- écouter et examiner le résultat ;
- exporter l'épisode et retrouver ses versions.

**Principe d'expérience :** l'application prépare et automatise le montage, puis explique clairement ce qu'elle a produit. Elle ne doit pas masquer les conflits de durée ou enfreindre silencieusement les règles d'un profil.

## 2. Architecture générale de l'application

### Technologies retenues

- **HTML** : structure des pages et des composants.
- **CSS** : thème, disposition, responsive et états visuels.
- **JavaScript** : navigation, interactions, formulaires, visualisation de la timeline et échanges avec le backend.
- **Python** : orchestration, accès aux fichiers, analyse audio, calcul de la timeline, règles des profils, traitements DSP et export.

La CLI n'est pas le mode d'utilisation normal. Elle peut rester utile pour le diagnostic, les tests ou des opérations internes.

Aucun framework JavaScript n'est imposé par cette proposition. La première version peut être réalisée avec HTML, CSS et JavaScript natifs. Toute bibliothèque ou framework supplémentaire devra faire l'objet d'une décision distincte.

La contrainte concernant les dépendances Python reste inchangée : **aucune bibliothèque Python tierce ne doit être ajoutée en dehors de celles autorisées dans `requirements.txt`**.

L'application Web devra échanger avec le moteur Python par un mécanisme qui reste à choisir. Le navigateur ne réalise pas lui-même les traitements DSP.

### Ce qui est décidé et ce qui reste ouvert

- **Décidé :** interface Web accessible depuis un navigateur.
- **Décidé :** frontend HTML/CSS/JavaScript et moteur audio Python.
- **À décider :** application accessible uniquement sur la machine qui exécute Python ou également depuis d'autres machines du réseau/Internet.
- **À décider :** mécanisme précis de communication entre le frontend et Python.
- **À décider :** framework éventuel, hébergement et authentification.

## 3. Direction artistique

### Style général proposé

Un style **Clean Studio / Soft Professional** : moderne, lumineux, calme et précis, avec une identité lavande/améthyste.

L'interface doit évoquer un outil de création audio professionnel, mais rester accueillante et facile à comprendre.

À privilégier :
- grandes zones de travail et espaces respirants ;
- hiérarchie visuelle nette ;
- cartes sobres et surfaces claires ;
- bordures fines plutôt que grosses ombres ;
- arrondis modérés et cohérents ;
- boutons explicites avec verbes d'action ;
- icônes simples, toujours accompagnées d'un libellé lorsque leur sens pourrait être ambigu ;
- animations discrètes uniquement pour confirmer une action ou montrer une progression.

À éviter :
- dégradés violets omniprésents ;
- effets de verre/transparence sur toutes les surfaces ;
- trop de cartes imbriquées ;
- panneaux remplis de réglages avancés dès l'ouverture ;
- couleurs utilisées comme seule indication d'une erreur ou d'un statut.

### Palette officielle

| Nom | Code fourni | Utilisation proposée |
|---|---|---|
| Lavender Mist | `#f4effaff` | Fond général de l'application et grandes zones de respiration |
| Dark Amethyst | `#2f184bff` | Texte principal, titres, sidebar et éléments fortement contrastés |
| Indigo Velvet | `#532b88ff` | Boutons principaux, navigation active, liens et actions importantes |
| Lavender Purple | `#9b72cfff` | Accents, focus, sélection, progression et détails interactifs |
| Wisteria | `#c8b1e4ff` | Fonds secondaires, badges doux, contours et sélections légères |

Les codes sont conservés exactement comme fournis. Dans une feuille CSS, ils peuvent être déclarés ainsi :

```css
:root {
  --lavender-mist: #f4effaff;
  --dark-amethyst: #2f184bff;
  --indigo-velvet: #532b88ff;
  --lavender-purple: #9b72cfff;
  --wisteria: #c8b1e4ff;

  /* Surfaces neutres complémentaires */
  --surface: #ffffff;
  --surface-subtle: #fbf9fd;
  --border-soft: #e7deef;
  --text-muted: #756982;
}
```

Les trois couleurs neutres ci-dessus sont des propositions complémentaires pour les surfaces et les séparateurs ; elles ne remplacent pas la palette officielle.

### Répartition des couleurs

- **Fond de page :** Lavender Mist.
- **Sidebar :** Dark Amethyst, avec texte clair.
- **Contenu et panneaux :** blanc ou surface très légèrement teintée.
- **Action principale :** Indigo Velvet avec texte blanc.
- **Action secondaire :** surface Wisteria ou blanche, texte Dark Amethyst, contour discret.
- **État sélectionné/focus :** Lavender Purple, accompagné d'un contour ou d'un indicateur visible.
- **Séparateurs :** bordure neutre fine.

La couleur des composants audio doit être cohérente et distincte par type de piste. Les libellés, icônes ou motifs doivent toujours compléter la couleur afin que l'information reste compréhensible sans perception des couleurs.

### Typographie et dimensions

Proposition de base :
- police système sans-serif, pour éviter de dépendre d'un service de polices externe ;
- titres de page : 26 à 30 px ;
- titres de section : 18 à 20 px ;
- texte courant : 14 à 16 px ;
- métadonnées et aide : 12 à 13 px ;
- hauteur des contrôles : environ 40 à 44 px ;
- arrondis : 8 à 12 px ;
- espacement basé sur une échelle de 4, 8, 12, 16, 24 et 32 px ;
- ombres très légères, réservées aux menus flottants et panneaux superposés.

Les valeurs pourront être ajustées durant la réalisation de la maquette.

## 4. Structure permanente de l'application

### Sidebar gauche

Sur ordinateur, une barre latérale fixe d'environ 240 à 260 px sert de navigation principale.

En haut :
- logo typographique **Auto Podcast** ;
- petit symbole abstrait évoquant une onde sonore.

Navigation :
1. **Tableau de bord**
2. **Épisodes**
3. **Bibliothèque audio**
4. **Profils de podcast**

En bas :
- **Paramètres**
- indicateur de connexion au moteur : connecté, déconnecté ou indisponible ;
- version de l'application, si nécessaire.

L'entrée active reçoit un fond Wisteria/Lavender Purple suffisamment contrasté, avec un repère visuel. La sidebar peut se réduire en mode compact, mais les libellés doivent rester accessibles.

### Barre supérieure

La barre supérieure du contenu affiche :
- le fil d'Ariane ou le nom de la page ;
- le titre de l'espace de travail courant lorsque l'utilisateur édite un épisode ;
- l'état de sauvegarde ou de synchronisation ;
- l'indicateur de disponibilité du moteur Python ;
- l'action principale de la page, lorsqu'elle existe.

Ne pas multiplier les icônes sans libellé. L'utilisateur doit toujours savoir si le moteur est disponible avant de lancer une analyse ou un rendu.

### Zone principale

La zone principale utilise le fond Lavender Mist, avec un contenu aligné et des largeurs raisonnables. Les pages ordinaires ne doivent pas étirer inutilement les tableaux ou les formulaires sur toute la largeur.

L'éditeur audio constitue l'exception : il doit utiliser presque toute la largeur disponible.

## 5. Écrans de l'application

### 5.1 Tableau de bord

Objectif : retrouver rapidement le travail en cours et démarrer un nouvel épisode.

En-tête :
- titre « Tableau de bord » ;
- courte phrase d'accueil ;
- bouton principal « Nouvel épisode ».

Contenu :
- **Reprendre le montage** : épisodes récemment ouverts ;
- **Épisodes récents** : nom, profil, date de modification, durée cible et statut ;
- **État du moteur** : disponible, occupé ou non connecté ;
- **Activité récente** : analyse terminée, montage généré, export réussi ou échec.

Éviter les graphiques décoratifs sans utilité. Le tableau de bord doit privilégier les actions et les informations opérationnelles.

### 5.2 Liste des épisodes

Cette page sert à retrouver et gérer les projets.

En-tête :
- titre « Épisodes » ;
- bouton « Créer un épisode » ;
- champ de recherche ;
- filtres par profil et par statut.

Chaque ligne ou élément présente :
- nom de l'épisode ;
- profil utilisé ;
- durée cible ;
- durée calculée lorsqu'elle est disponible ;
- dernière modification ;
- statut : brouillon, à analyser, analyse en cours, prêt à vérifier, conflit détecté, rendu en cours, terminé ou échec.

L'action principale est « Ouvrir ». Les actions secondaires (renommer, dupliquer, archiver ou supprimer) restent dans un menu contextuel et demandent une confirmation pour les opérations destructives.

### 5.3 Création d'un épisode

Un parcours guidé en étapes courtes est préférable à un long formulaire.

**Étape 1 — Informations**
- nom de l'épisode ;
- profil de podcast ;
- durée ou plage de diffusion prévue, selon les règles du profil.

**Étape 2 — Import des médias**
- zone de glisser-déposer ;
- bouton de sélection de fichiers ;
- liste des fichiers importés avec nom, format, durée et état de lecture.

**Étape 3 — Attribution des rôles**
- associer les fichiers à leur fonction : générique d'ouverture, voix, chant, fond dédié, générique de fin ;
- afficher les éléments obligatoires manquants ;
- permettre de réordonner les voix et les chants lorsque l'ordre doit être défini par l'utilisateur.

**Étape 4 — Vérification**
- récapitulatif des fichiers et rôles ;
- avertissements sur les fichiers manquants ou illisibles ;
- bouton « Analyser les médias ».

Les champs et rôles affichés doivent s'adapter au profil choisi. Il ne faut pas imposer à tous les profils les champs du premier podcast étudié.

### 5.4 Bibliothèque audio

Objectif : retrouver et réutiliser les fichiers audio sans les réimporter inutilement.

Organisation proposée :
- onglets ou filtres par type : Tous, Génériques, Voix, Chants, Fonds dédiés ;
- recherche par nom ;
- tri par nom, durée, date d'ajout ou type ;
- import de nouveaux fichiers ;
- liste ou grille compacte avec nom, type, durée, format et date ;
- aperçu avec lecture, pause et position de lecture ;
- métadonnées du fichier sélectionné.

Les formes d'onde miniatures peuvent servir d'aperçu visuel, mais ne doivent pas remplacer le nom ni la durée.

La gestion des fichiers physiques (copie, référence externe, déplacement ou suppression) reste à définir.

### 5.5 Profils de podcast

Cette page présente les formats de montage disponibles.

Chaque profil est représenté par :
- un nom ;
- une courte description ;
- une représentation simple de sa structure ;
- les types de médias attendus ;
- les principales contraintes ;
- un état : brouillon, actif ou à compléter.

Le profil « Alternance voix / chants avec fonds superposés » sera le premier profil détaillé. Ses règles restent dans son document dédié et ne doivent pas être recopiées comme règles globales de toute l'application.

### 5.6 Éditeur de montage — écran central

C'est l'écran le plus important de l'application. Il doit donner la priorité à la timeline et à l'écoute.

#### En-tête de l'épisode

Afficher :
- nom de l'épisode ;
- profil de podcast ;
- durée cible ;
- durée actuelle calculée ;
- état de validation ;
- indicateur de sauvegarde ;
- action « Générer le montage » ou « Recalculer », selon l'état.

#### Barre de lecture

Commandes proposées :
- lecture / pause ;
- retour au début ;
- position courante ;
- durée totale ;
- niveau de sortie ;
- zoom de la timeline.

Les commandes doivent être suffisamment espacées et ne pas prendre plus de place que la timeline.

#### Zone centrale : timeline multipiste

La timeline occupe la plus grande partie de l'écran.

Éléments visuels :
- règle temporelle graduée ;
- tête de lecture verticale ;
- blocs audio avec nom et forme d'onde lorsque disponible ;
- pistes alignées sur une même échelle de temps ;
- zoom et défilement horizontal ;
- repères de début et de fin ;
- marqueurs de validation ou de conflit.

Pistes conceptuelles :
1. **Génériques** — ouverture et fermeture, identifiables comme éléments protégés avec un symbole de verrou.
2. **Voix off** — une seule piste/source par épisode, affichant les interventions détectées et numérotées dans leur ordre d'enregistrement.
3. **Chants** — chansons numérotées, ordre visible et absence de chevauchement clairement vérifiable.
4. **Fond dédié** — segments pouvant accompagner les voix et reprendre dans les espaces prévus par le profil.

Convention visuelle proposée :
- génériques : bloc Dark Amethyst avec libellé clair et icône de verrou ;
- voix : bloc Indigo Velvet ;
- chants : bloc Wisteria avec contour Lavender Purple et libellé Dark Amethyst ;
- fond dédié : surface Lavender Mist avec contour Lavender Purple et motif ou pictogramme musical.

Les couleurs seules ne suffisent pas : chaque bloc doit également afficher son type ou son numéro.

Pour le profil voix/chants, l'interface doit rendre visibles :
- les périodes où un chant accompagne une voix ;
- les périodes de chant seul ;
- les relais entre chant et fond dédié ;
- l'interdiction de chevauchement entre deux chants ;
- les relations temporelles entre les segments de voix off N, chant N et voix off N+1 ;
- les limites des interventions détectées dans l'enregistrement unique de voix off ;
- les marqueurs silencieux source d'au moins 20 secondes, indiqués comme repères retirés et jamais comme des blocs conservés dans la timeline finale ;
- les éléments protégés.

Une enveloppe de volume peut représenter le ducking et la remontée du niveau. Les valeurs exactes doivent être affichées dans l'inspecteur ou les détails du bloc, lorsqu'elles sont disponibles.

La génération automatique est la fonction centrale. Les possibilités de déplacement manuel, découpage manuel ou modification directe des blocs ne sont pas encore décidées : la maquette doit d'abord permettre de visualiser et vérifier le résultat, sans présumer des opérations d'édition autorisées.

#### Panneau latéral d'inspection

Lorsqu'un bloc est sélectionné, le panneau affiche les informations utiles :
- nom du fichier source ;
- type et rôle ;
- durée ;
- position sur la timeline ;
- niveau audio et informations de ducking, si disponibles ;
- règles du profil associées ;
- avertissement éventuel.

Le panneau reste contextuel : il ne doit pas afficher simultanément toutes les propriétés de tous les médias.

#### Zone de validation

Une zone dédiée, sous la timeline ou dans un panneau repliable, présente les contrôles du profil.

Pour le premier profil, elle peut notamment afficher :
- génériques protégés ;
- ordre des voix ;
- ordre des chants ;
- absence de chevauchement entre chants ;
- durée minimale de chant seul ;
- contraintes de placement voix/chant ;
- marge du fond dédié ;
- durée totale de l'émission.

Chaque contrôle doit avoir un état explicite : valide, avertissement, bloquant ou non vérifié. Un contrôle bloquant doit expliquer la contrainte concernée et, si possible, les éléments impliqués.

### 5.7 Analyse et génération du montage

Lorsque l'utilisateur lance une analyse ou une génération, afficher une page ou un panneau de suivi.

Informations :
- étape actuelle ;
- progression globale lorsque le moteur peut la calculer ;
- opération en cours ;
- éventuels avertissements ;
- possibilité d'annuler uniquement si l'opération peut être interrompue sans corrompre le projet.

Étapes possibles :
1. vérification des fichiers ;
2. lecture des métadonnées ;
3. analyse audio ;
4. calcul des contraintes et de la timeline ;
5. préparation du rendu ;
6. traitement et export temporaire ;
7. vérification du résultat.

Ne pas inventer un pourcentage lorsque le moteur ne peut pas le mesurer. Préférer un état textuel précis à une barre de progression trompeuse.

### 5.8 Export

L'écran d'export récapitule :
- épisode et profil ;
- durée finale ;
- format de sortie parmi les formats réellement pris en charge ;
- destination du fichier ;
- paramètres de loudness et de niveau de crête, selon le profil et les choix validés ;
- métadonnées de l'épisode, lorsqu'elles sont renseignées.

L'action principale est « Exporter ». Après l'opération, afficher le résultat, l'emplacement du fichier et les éventuelles erreurs.

Les formats, codecs, valeurs de loudness et options exactes d'export restent à valider ; l'interface ne doit proposer que les options réellement disponibles dans le moteur.

### 5.9 Paramètres

Organiser les réglages en sections :
- **Général** : langue et préférences d'affichage ;
- **Bibliothèque** : emplacement ou méthode de gestion des médias ;
- **Audio** : paramètres techniques disponibles ;
- **Traitement** : paramètres globaux autorisés ;
- **Interface** : thème et préférences visuelles, si plusieurs thèmes sont ajoutés.

Les paramètres propres à un profil doivent rester dans la configuration de ce profil ou de l'épisode, pas être mélangés aux réglages globaux.

## 6. États et retours visuels

L'application doit distinguer clairement :
- vide : aucune donnée importée ;
- prêt : les éléments requis sont disponibles ;
- en cours : analyse ou rendu actif ;
- réussi : opération terminée ;
- avertissement : opération possible, mais point à examiner ;
- bloquant : montage impossible sans correction ;
- erreur : opération échouée.

Chaque état associe couleur, texte et éventuellement icône. Ne jamais se baser uniquement sur une couleur.

Les confirmations doivent être réservées aux opérations importantes. Les erreurs doivent expliquer ce qui a échoué, quel élément est concerné et quelle action est possible.

## 7. Responsive et ergonomie

Priorité de conception :
1. ordinateur de bureau ;
2. ordinateur portable ;
3. tablette.

Sur écran étroit :
- la sidebar devient rétractable ;
- les panneaux de bibliothèque et d'inspection peuvent se replier ;
- les tableaux deviennent des listes compactes ;
- la timeline conserve une zone de défilement horizontal.

Le montage multipiste complet est optimisé pour un écran large. Sur téléphone, l'application peut permettre de consulter les épisodes et les statuts, mais l'édition détaillée de la timeline n'est pas une priorité de la première version.

## 8. Accessibilité et qualité d'utilisation

- Contraste suffisant entre textes et surfaces.
- Focus clavier clairement visible.
- Libellés associés à tous les champs.
- Boutons avec noms explicites.
- Icônes accompagnées d'un texte lorsque nécessaire.
- Ne pas transmettre une erreur uniquement par la couleur.
- Durées et positions temporelles affichées dans un format cohérent.
- Espaces suffisants entre contrôles pour éviter les clics accidentels.
- Messages d'erreur compréhensibles, sans jargon DSP inutile.

## 9. Ordre de réalisation recommandé

### Phase 1 — Squelette Web
- structure générale ;
- sidebar et barre supérieure ;
- palette et composants de base ;
- tableau de bord ;
- liste des épisodes.

### Phase 2 — Préparation d'un épisode
- création guidée ;
- import des médias ;
- attribution des rôles ;
- bibliothèque audio ;
- écran de sélection du profil.

### Phase 3 — Éditeur
- timeline multipiste ;
- aperçu audio ;
- panneau d'inspection ;
- validation des contraintes ;
- affichage des états d'analyse et de génération.

### Phase 4 — Finalisation
- export ;
- historique des opérations ;
- paramètres ;
- adaptation responsive et accessibilité.

---

## 10. Décisions encore ouvertes

1. L'application Web est-elle accessible uniquement sur la machine qui exécute Python, sur le réseau local, ou depuis Internet ?
2. Quel mécanisme précis relie JavaScript au moteur Python ?
3. Faut-il autoriser des modifications manuelles de la timeline après génération, ou uniquement la prévisualisation et la validation ?
4. Quels formats d'import et d'export doivent être proposés ?
5. Quelles opérations de gestion des médias sont autorisées : copie dans la bibliothèque, référence au fichier original, déplacement ou suppression ?

**Décision confirmée :** l'application est une application Web utilisant HTML, CSS et JavaScript, avec un moteur audio Python séparé.

**Statut :** proposition complète d'interface en attente de validation. Les détails ergonomiques et les fonctionnalités non confirmées ne sont pas encore des exigences définitives.
