# Backend — première brique et architecture modulaire

> **Statut : socle technique initial — architecture métier à compléter.**

## 1. Objectif

Construire le backend Python comme un ensemble de modules spécialisés. Chaque fonction doit être placée dans la couche qui porte sa responsabilité. Le serveur HTTP ne doit contenir ni règles de montage, ni logique DSP.

L'interface Web peut être spécifiée et conçue complètement avant l'implémentation de toutes les fonctions backend : elle dépend de contrats d'API stables, pas de l'organisation interne des modules Python. Les contrats API détaillés devront toutefois être définis entre les deux couches avant chaque intégration fonctionnelle.

## 2. Contraintes

- Python 3.11+.
- Utiliser exclusivement les bibliothèques Python déjà autorisées dans `requirements.txt`.
- Ne pas ajouter Flask, FastAPI, Django ou une autre dépendance non autorisée.
- Aucun traitement IA/ML.
- Respecter la séparation frontend HTML/CSS/JavaScript et backend Python.

## 3. Première brique livrée

Le dossier `backend/` fournit :
- une configuration indépendante ;
- un point d'entrée exécutable ;
- un serveur HTTP local basé sur la bibliothèque standard ;
- un routeur indépendant du serveur ;
- un format de réponse API commun ;
- les premières routes `GET /api/v1` et `GET /api/v1/health` ;
- une journalisation centralisée ;
- des tests HTTP automatisés.

Cette brique vérifie que le processus backend démarre et que le navigateur peut interroger une API. Elle ne réalise encore aucune opération sur les épisodes ou les fichiers audio.

## 4. Organisation des couches

```text
backend/
├── src/autopodcast/
│   ├── api/              # Transport HTTP, routeur, réponses, routes
│   ├── application/      # Cas d'utilisation et orchestration métier
│   ├── config/           # Configuration et variables d'environnement
│   ├── domain/           # Entités, valeurs et règles métier
│   └── infrastructure/   # Adaptateurs audio, fichiers, journalisation
└── tests/                # Tests indépendants du code de production
```

### Responsabilités

- `api` : reçoit une requête, appelle un cas d'utilisation et transforme son résultat en réponse HTTP.
- `application` : coordonne les actions métier sans dépendre du protocole HTTP.
- `domain` : porte les règles métier indépendantes du navigateur, du stockage et du DSP.
- `infrastructure` : implémente les accès aux fichiers et les adaptateurs audio à l'aide des dépendances autorisées.
- `config` : centralise les paramètres de fonctionnement.

Les dépendances doivent aller vers le cœur métier : le domaine ne doit pas importer le serveur HTTP.

## 5. API initiale

| Méthode | Route | Fonction |
|---|---|---|
| GET | `/api/v1` | Décrire l'API disponible |
| GET | `/api/v1/health` | Vérifier que le backend répond |

Les routes utilisent des réponses JSON cohérentes. Les routes inconnues renvoient 404 et les méthodes non prises en charge renvoient 405.

## 6. Configuration de lancement

- `AUTO_PODCAST_HOST` : adresse d'écoute, par défaut `127.0.0.1`.
- `AUTO_PODCAST_PORT` : port HTTP, par défaut `8765`.
- `AUTO_PODCAST_LOG_LEVEL` : niveau de logs, par défaut `INFO`.

L'écoute locale par défaut évite d'exposer le serveur sur le réseau sans décision explicite. L'accès réseau, l'authentification et le déploiement ne sont pas encore traités.

## 7. Règle métier commune : voix off et marqueurs

Tous les profils utilisent une seule source de voix off par épisode. Cette source contient les interventions du même narrateur, déjà enregistrées dans leur ordre.

Lors de l'enregistrement, un silence continu d'au moins 20 secondes est laissé entre deux interventions pour servir de marqueur. **Ce silence est retiré après segmentation et n'est pas diffusé.**

Le modèle de domaine dans `domain/voice_off.py` :
- représente la source unique avec `VoiceOffTrack` ;
- représente les interventions avec `VoiceSegment` et leurs positions dans le fichier original ;
- valide que les intervalles source sont ordonnés et séparés par le marqueur d'au moins 20 secondes ;
- calcule les positions compactées des segments après suppression des marqueurs, sans modifier la durée du contenu parlé.

Le traitement audio est séparé dans `infrastructure/audio/voice_off_segmenter.py` et orchestré par `application/segment_voice_off.py` :
- lecture du fichier par blocs afin de limiter l'utilisation de la mémoire ;
- calcul du RMS par canal sur des fenêtres d'analyse ;
- détection des silences internes continus d'au moins 20 secondes ;
- conservation des silences de début et de fin, qui ne séparent pas deux interventions ;
- extraction des plages vocales dans l'ordre et écriture d'un nouveau WAV float32 ;
- préservation du fichier source.

Le seuil d'amplitude/dBFS est obligatoire dans `SilenceMarkerSettings` : aucun seuil par défaut n'est imposé. La valeur de 10 ms pour la fenêtre d'analyse est un paramètre technique initial ajustable, pas une règle métier. Le seuil de niveau doit être calibré sur des enregistrements représentatifs avant une utilisation réelle.

Le marqueur source de 20 secondes ne constitue pas un silence à garder dans le montage final. Les règles d'espacement final sont définies séparément par chaque profil. Pour le profil 01, la contrainte de 30 secondes sur la timeline finale reste indépendante.

## 8. Modules métier à ajouter progressivement

Les modules suivants sont des candidats d'organisation, pas encore des engagements fonctionnels :

- épisodes et projets ;
- bibliothèque et inspection des médias ;
- profils de podcast et validation de configuration ;
- analyse audio et segmentation de la voix off ;
- calcul de timeline et validation des contraintes ;
- traitements de voix, chants et fonds ;
- mixage, loudness et export ;
- suivi des tâches longues.

Chaque domaine devra avoir ses propres modèles, services, interfaces et tests. Il ne faut pas créer un fichier unique qui regroupe toutes les fonctions.

## 9. Règles de développement

1. Une fonction = une responsabilité claire.
2. Les règles temporelles appartiennent au domaine ou aux services de planification, jamais aux handlers HTTP.
3. Le code DSP ne doit pas être mélangé à la manipulation des requêtes.
4. Les paramètres sont validés à l'entrée puis transmis sous une forme explicite.
5. Les erreurs métier sont distinctes des erreurs techniques et HTTP.
6. Chaque module important possède des tests unitaires.
7. Aucune règle incertaine ne doit être codée comme si elle était définitive.

## 10. Décisions encore ouvertes

- mode d'accès Web : local, LAN ou Internet ;
- mécanisme de communication et contrats complets frontend/backend ;
- stockage des épisodes et des médias ;
- seuil DSP de détection des silences-marqueurs ;
- exécution et suivi des analyses/rendus longs ;
- politique de sauvegarde, reprise et annulation des tâches.

**Limite de cette livraison :** le serveur HTTP standard est un socle minimal pour démarrer. Il pourra être remplacé si les besoins de déploiement l'exigent, sans déplacer les règles métier hors des couches `application` et `domain`.
