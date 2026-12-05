# Instructions permanentes pour Claude Code — Auto Podcast

## 1. Mission

Tu travailles sur le dépôt public `TkAbeleon/auto_podcast`, une application Web de montage automatique de podcasts et d'émissions radio.

Ton rôle est de poursuivre le développement en respectant les décisions fonctionnelles et techniques du propriétaire du projet. Le produit n'est pas un simple concaténateur audio : il construit une timeline multipiste sous contraintes.

## 2. Lecture obligatoire avant toute modification

Commence chaque nouvelle tâche en vérifiant l'état du dépôt et en lisant, dans cet ordre :

1. `README.md` — état général, installation et structure.
2. `docs/conception/README.md` — index des décisions.
3. `docs/conception/interface/01-interface-utilisateur.md` — conception globale de l'interface.
4. `docs/conception/interface/README.md` — inventaire des maquettes.
5. `docs/conception/regles-communes/01-voix-off.md` — règle transversale de voix off.
6. Le document du profil de podcast concerné, notamment `docs/conception/profils/01-alternance-voix-chants.md`.
7. `docs/conception/backend/01-architecture-backend.md` et `backend/README.md` avant de modifier le backend.
8. Les fichiers de code et les tests existants avant de créer ou remplacer un module.

Inspecte également `git status`, la branche active et les derniers commits. Ne supprime ni n'écrase jamais des modifications préexistantes non liées à la tâche.

## 3. Hiérarchie des sources de vérité

En cas de différence ou de contradiction, applique cet ordre :

1. Instructions explicites les plus récentes du propriétaire du projet.
2. Règles métier communes validées.
3. Règles du profil de podcast concerné.
4. Architecture et spécification de l'interface.
5. Maquettes HTML, utilisées comme références visuelles et ergonomiques.
6. Données d'exemple présentes dans le code des maquettes.

**Les maquettes ne sont pas la source de vérité des règles métier.** Elles contiennent des données fictives, des réglages de démonstration et certains textes provisoires. Ne transforme pas ces valeurs en constantes ou en comportements définitifs si les documents métier ne les confirment pas.

Si une contradiction métier importante subsiste, ne choisis pas arbitrairement : isole le comportement, documente la contradiction et demande une décision avant de l'implémenter.

## 4. Contraintes techniques non négociables

### Python et audio

- Python 3.11+.
- Utiliser exclusivement les bibliothèques Python tierces déclarées dans le `requirements.txt` racine.
- Les lignes commentées du fichier requirements ne sont pas des dépendances actives.
- **Décision validée : FastAPI est le framework HTTP officiel du backend.** Son intégration est désormais explicitement autorisée et constitue la prochaine tâche technique prioritaire.
- Les dépendances directes autorisées pour cette migration sont :
  - `fastapi` : framework API ;
  - `uvicorn` : serveur ASGI ;
  - `pydantic` : schémas et validation des contrats API, lorsque le code l'importe directement ;
  - `python-multipart` : réception des fichiers avec `UploadFile` ;
  - `httpx` : dépendance de test uniquement si elle est nécessaire à `TestClient`.
- Starlette est une dépendance de FastAPI : ne pas la déclarer/pinner séparément sauf si le code du projet l'utilise directement et qu'une raison technique est documentée.
- Claude est autorisé à ajouter ces dépendances dans `requirements.txt`, avec des contraintes de versions compatibles avec Python 3.11+, puis à mettre à jour les instructions d'installation. Ne pas installer de dépendance en dehors de ce fichier.
- Aucune autre dépendance Python tierce ne peut être ajoutée sans autorisation explicite.
- Les modules de la bibliothèque standard Python sont autorisés.
- Pas d'IA, de machine learning ni de service de transcription automatique.
- Les traitements audio doivent rester déterministes et testables.

### Frontend

- Application Web utilisant HTML, CSS et JavaScript.
- Aucun framework frontend n'a encore été approuvé.
- Par défaut, privilégier HTML/CSS/JavaScript natifs et éviter d'ajouter un framework ou une dépendance de build sans validation.
- Respecter la palette officielle :
  - Lavender Mist : `#f4effaff`
  - Dark Amethyst : `#2f184bff`
  - Indigo Velvet : `#532b88ff`
  - Lavender Purple : `#9b72cfff`
  - Wisteria : `#c8b1e4ff`
- Reproduire la direction Clean Studio / Soft Professional : lumineuse, aérée, claire, hiérarchie stable et éditeur multipiste prioritaire.

### Architecture

- FastAPI est la couche HTTP officielle ; Uvicorn sert l'application ASGI.
- Utiliser une fabrique d'application FastAPI et des routeurs `APIRouter` séparés par ressource/fonctionnalité.
- Garder les schémas Pydantic dans la couche API ; le domaine conserve ses modèles métier indépendants de Pydantic et de FastAPI.
- Garder frontend, API, services applicatifs, domaine et infrastructure séparés.
- Les handlers HTTP ne contiennent aucune règle métier ni opération DSP.
- Le domaine ne dépend ni du serveur HTTP, ni du navigateur, ni du stockage concret.
- Une fonction et un module doivent avoir une responsabilité claire.
- Utiliser l'injection de dépendances lorsque cela évite un couplage inutile.
- Distinguer les erreurs métier, les erreurs techniques et les erreurs HTTP.
- Ne pas ajouter une base de données ou un système de stockage sans documenter le choix et les migrations nécessaires.

## 5. Règles métier communes — source de voix off

Une unité de traitement reçoit une seule source de voix off, dans l'ordre éditorial, avec le même narrateur. Le profil détermine l'interprétation de cette source : profil 01 = interventions d'un même podcast ; profil 02 = plusieurs sections, chacune devenant un podcast autonome.

Les seuils de silence sont propres aux profils : profil 01 = au moins 20 secondes ; profil 02 = au moins 7 secondes.

Le silence-marqueur est supprimé et ne doit jamais apparaître dans les exports. Une pause plus courte que le seuil propre au profil reste dans le contenu vocal. Ne transforme pas ces seuils en règle globale unique.

Le seuil d'amplitude/RMS en dBFS n'est pas encore calibré sur des prises réelles. Ne choisis pas un seuil arbitraire comme valeur officielle. Rends-le explicite/configurable et documente tout essai.

## 6. Règles propres au profil 01 — Alternance voix / chants

Lire intégralement le document du profil concerné avant d'écrire son algorithme : profil 01 (`docs/conception/profils/01-alternance-voix-chants.md`) ou profil 02 (`docs/conception/profils/02-sessions-voix-off.md`).

Points structurants à préserver :

- Génériques d'ouverture et de fin protégés.
- Première et dernière intervention avec fond dédié.
- Chants conservés intégralement.
- Aucun chevauchement entre deux chants, même bref ; aucun crossfade chant/chant.
- Ordre des voix et ordre des chants strictement respectés.
- Le chant N commence après le début de la voix N : soit pendant la voix, soit après sa fin.
- La voix N se termine avant la fin du chant N.
- Chaque chant doit avoir au moins 30 secondes continues où il joue sans aucune voix.
- Le chant N doit se terminer avant la fin de la voix N+1.
- Le fond dédié peut se relayer avec les chants ; son tempo ne doit pas être modifié.
- Marge maximale du fond dédié : jusqu'à 5 secondes avant ou après la voix, selon les règles du profil.
- Le niveau du chant doit baisser lorsqu'il accompagne une voix et remonter lorsque la voix se termine, si le chant continue.

Ne confonds jamais le marqueur source de 20 secondes (règle commune) et les 30 secondes de chant seul / d'espacement sur la timeline finale (règles du profil 01).

Les valeurs d'atténuation, d'attaque, de relâchement et plusieurs paramètres de niveau restent à confirmer. Ne traite pas les nombres montrés dans la maquette comme des décisions validées.

## 6 bis. Règles propres au profil 02 — Sessions vocales autonomes

Lire `docs/conception/profils/02-sessions-voix-off.md` avant toute implémentation.

- Une source unique de voix off est importée pour un lot.
- Chaque silence interne continu d'au moins 7 secondes sépare deux sessions ; ce marqueur est retiré.
- Chaque session produit un podcast indépendant, dans l'ordre source.
- Structure de chaque sortie : générique → voix off complète → même générique.
- Un seul fichier de générique est importé et réutilisé au début et à la fin de chaque sortie.
- Aucune durée cible ou limite de durée n'est imposée.
- Pas de chant, pas de fond dédié et pas de ducking.
- Le profil reste non disponible dans l'application tant que le pipeline de génération multi-sorties n'est pas réellement implémenté.

Ne change jamais le seuil de 20 secondes du profil 01 pour implémenter les 7 secondes du profil 02 : le seuil doit être configurable par profil.

## 7. Les maquettes de l'interface

Les sept fichiers de référence sont dans `docs/conception/interface/Maquette/`. L'index se trouve dans `docs/conception/interface/README.md`.

Les maquettes sont des prototypes HTML autonomes. Certaines chargent Tailwind CSS depuis un CDN, Google Fonts et Material Symbols. Elles présentent des données de démonstration et des interactions locales.

Quand tu construis le frontend de production :

- conserve la structure et les intentions UX des maquettes ;
- ne suppose pas que les données affichées existent dans le backend ;
- ne conserve pas les données d'exemple comme données réelles ;
- ne simule pas une réussite de sauvegarde, d'analyse, de génération ou d'export sans action backend réelle ;
- adapte l'import aux formats réellement pris en charge ;
- ne lie pas un bouton à une action fictive ;
- utilise les couleurs et composants communs plutôt que de recopier sept applications indépendantes ;
- garde l'éditeur multipiste optimisé pour un grand écran ;
- dans l'éditeur, représente la voix off comme une source unique avec ses interventions ordonnées, pas comme plusieurs narrateurs ou sources indépendantes.

La maquette du profil montre plusieurs profils à titre illustratif. Les profils 01 et 02 disposent désormais de documents de spécification ; le profil 02 n'est toutefois pas encore implémenté ni disponible dans l'application. Les autres profils ne doivent pas recevoir de règles inventées.

## 8. FastAPI : décision et tâche de migration prioritaire

**Le choix de FastAPI est validé.** La première tâche de Claude après lecture du dépôt est de migrer le petit serveur HTTP artisanal actuel vers FastAPI, sans réécrire le moteur audio ni modifier les règles métier.

### Portée de la migration

1. Ajouter les dépendances runtime autorisées (`fastapi`, `uvicorn`, `python-multipart`, et `pydantic` si importé directement) dans le `requirements.txt` racine. Ajouter `httpx` uniquement comme dépendance de test si nécessaire pour les tests avec `TestClient`.
2. Créer une fabrique d'application FastAPI dans la couche API (par exemple `api/app.py`) et garder le point d'entrée/lancement distinct.
3. Remplacer le routeur et le serveur HTTP personnalisés par des routeurs FastAPI (`APIRouter`) modulaires. Éviter de conserver deux implémentations HTTP concurrentes.
4. Préserver les contrats existants :
   - `GET /api/v1`
   - `GET /api/v1/health`
   - même préfixe `/api/v1` et mêmes informations JSON de santé, sauf amélioration documentée et couverte par des tests.
5. Ajouter les tests de routes et de réponses HTTP, en plus des tests de domaine et DSP déjà présents.
6. Mettre à jour `backend/README.md` et le README racine avec la nouvelle commande de lancement, par exemple `uvicorn autopodcast.api.app:app --app-dir src --host 127.0.0.1 --port 8765` (ou une commande équivalente clairement documentée).
7. Supprimer les anciens composants HTTP devenus inutiles uniquement après avoir vérifié qu'aucun code ni test ne les utilise encore.

### Règles d'architecture FastAPI

- Les fonctions de route restent minces : valider l'entrée, appeler un cas d'utilisation, convertir le résultat en réponse HTTP.
- Ne jamais placer un traitement DSP, un calcul de timeline ou une règle de profil dans une route FastAPI.
- Utiliser des schémas Pydantic pour les contrats HTTP, mais ne pas faire dépendre les entités métier de Pydantic.
- Prévoir une gestion cohérente des exceptions métier et des réponses 4xx/5xx, sans exposer de chemins internes ou de traces.
- Centraliser les dépendances d'application (services, configuration, stockage) au lieu d'instancier les traitements dans chaque route.
- Les imports de fichiers audio devront utiliser `UploadFile` et `python-multipart`, avec validation du type, de la taille, du nom et de la destination. Ne pas implémenter toutes les routes d'import pendant la migration si leur contrat n'a pas encore été conçu.
- Configurer CORS seulement lorsque l'origine réelle du frontend est connue ; ne pas utiliser une politique wildcard permissive avec credentials.
- Garder l'écoute locale par défaut (`127.0.0.1`) tant que l'exposition réseau n'a pas été décidée.

### Traitements longs

Le montage audio peut être long. Ne pas exécuter un rendu de plusieurs minutes directement dans une requête HTTP en bloquant le serveur. Concevoir plus tard une abstraction de tâches (identifiant, état, progression, résultat, erreur, annulation si sûre). Ne pas considérer `BackgroundTasks` comme un système de file de travaux durable pour les rendus longs. Aucun gestionnaire de queue externe ne doit être ajouté sans autorisation.

### Critères d'acceptation de la migration

- Le backend démarre avec Uvicorn et expose la documentation OpenAPI interactive de FastAPI.
- Les deux routes existantes fonctionnent et conservent leur contrat.
- Les tests API, domaine et segmentation audio passent.
- Les modules `domain/voice_off.py`, `infrastructure/audio/voice_off_segmenter.py` et `application/segment_voice_off.py` restent indépendants de FastAPI et inchangés fonctionnellement.
- Les dépendances sont inscrites dans `requirements.txt`, pas installées manuellement hors du fichier.
- Les README et instructions de démarrage sont cohérents.
- La migration est proposée dans une branche et une PR ; ne pas fusionner sans autorisation.

## 9. Contrats API et intégration

Avant de connecter un écran métier :

1. définir la ressource et le cas d'utilisation ;
2. définir le contrat JSON (entrée, sortie, erreurs, statuts) ;
3. définir les validations et règles métier concernées ;
4. ajouter les tests de service et d'API ;
5. connecter le frontend à ce contrat.

Ne suppose pas que des routes Episodes, Media, Profiles, Timeline ou Export existent déjà.

Pour les tâches longues d'analyse et de rendu, ne bloque pas une requête HTTP durant tout le traitement sans avoir conçu le suivi, le statut et la gestion des erreurs.

## 10. Qualité, tests et sécurité

- Ajouter ou mettre à jour les tests pour chaque nouvelle fonctionnalité.
- Tester les cas limites et les conflits métier, pas seulement les cas nominaux.
- Exécuter les tests disponibles et rapporter les commandes et résultats réels.
- Ne prétends jamais qu'un test a réussi s'il n'a pas été exécuté.
- Ne jamais écraser la source audio ; produire des fichiers de travail distincts.
- Éviter de charger un épisode entier en RAM ; traiter par blocs lorsque c'est adapté.
- Valider les chemins de fichiers reçus de l'interface.
- Ne pas exposer le serveur local sur toutes les interfaces réseau sans décision explicite.
- Ne pas exposer les chemins absolus, secrets ou traces internes dans les réponses HTTP.
- Conserver les logs utiles sans y enregistrer de secrets.

## 11. Méthode de travail attendue

Pour chaque tâche :

1. Comprendre la demande et lire les documents/fichiers concernés.
2. Faire un plan court avant une modification importante.
3. Implémenter par petites unités cohérentes.
4. Ajouter des tests.
5. Exécuter les tests et vérifier le diff.
6. Mettre à jour la documentation correspondante.
7. Résumer ce qui a été modifié, ce qui a été vérifié et ce qui reste à décider.

Sur GitHub :

- Par défaut, travailler sur une branche dédiée et ouvrir une pull request.
- **Exception prioritaire : lorsque le propriétaire demande explicitement un commit direct vers `main`, travailler directement sur `main` et y pousser les commits ciblés.** Cette instruction explicite prévaut sur la procédure par défaut.
- Ne jamais fusionner une pull request sans demande explicite du propriétaire.

## 12. Ordre de continuation recommandé

Le projet n'est pas encore au stade du moteur complet. Avance de façon incrémentale :

1. **Migrer le serveur HTTP artisanal vers FastAPI** conformément à la section 8, préserver les routes et les tests, puis ouvrir une PR.
2. Examiner les sept maquettes et établir les composants/écrans communs.
3. Créer le squelette frontend de production sans inventer de backend.
4. Définir les contrats API nécessaires à chaque écran.
5. Implémenter progressivement les cas d'utilisation backend : épisodes, médias, profils.
6. Finaliser la segmentation de voix off après calibration sur de vrais enregistrements.
7. Concevoir puis tester le planificateur temporel du profil 01.
8. Ajouter mixage, traitements DSP et export après validation du plan.

Ne commence pas par implémenter tout le montage audio dans un seul module. Ne transforme pas l'ensemble des profils montrés dans les maquettes en fonctionnalités supposées déjà spécifiées.
