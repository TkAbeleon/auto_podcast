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
- une API FastAPI servie par Uvicorn, écoutant sur 127.0.0.1 ;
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
│   ├── api/              # FastAPI : fabrique, routeurs, schémas Pydantic, erreurs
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

## 8. Modules métier (état v0.2.0)

Les modules suivants sont implémentés et testés :

- `domain/episode.py` : entité épisode, cycle de statuts complet (brouillon, analyse en cours, prêt à vérifier, conflit détecté, montage en cours, terminé, échec).
- `domain/media.py` : rôles de médias du profil 01 (voix off unique, génériques, chants ordonnés, fond dédié).
- `domain/montage.py` : réglages de montage validés (bornes métier en dur pour les règles confirmées, conventions configurables ailleurs).
- `domain/voice_off.py` : piste unique et interventions ordonnées (règle commune).
- `domain/planning.py` : planificateur déterministe du profil 01 + validateur indépendant des règles A–G.
- `domain/timeline.py` : segments de timeline, contrôles de validation, plan sérialisable.
- `domain/tasks.py` : tâches longues (id, état, progression, message, résultat, erreur).
- `application/episodes.py`, `application/media.py` : cas d'utilisation des épisodes et des médias (import par rôle, ordre des chants, suppression, invalidation des artefacts).
- `application/analysis.py` : analyse réelle des médias (mesures DSP).
- `application/segment_voice_off.py`, `application/voice_off_processing.py` : segmentation de la voix off, asynchrone, bornes persistées.
- `application/montage.py` : génération complète (segmentation si besoin, préparation des sources, planification, validation, rendu).
- `application/tasks.py` : gestionnaire de tâches à un travailleur avec progression réelle.
- `infrastructure/storage/` : dépôt JSON des épisodes, stockage des sources, artefacts (analyse, timeline), politique d'import.
- `infrastructure/audio/audio_analysis.py` : mesures et rééchantillonnage polyphase par blocs.
- `infrastructure/audio/mixer.py` : mixeur de timeline par blocs (ducking, fond dédié, formats WAV).
- `infrastructure/audio/voice_off_segmenter.py` : détection et retrait des marqueurs de 20 s.

Chaque domaine possède ses modèles, services et tests. La séparation des couches est maintenue : les routeurs HTTP restent minces.

## 9. Règles de développement

1. Une fonction = une responsabilité claire.
2. Les règles temporelles appartiennent au domaine ou aux services de planification, jamais aux handlers HTTP.
3. Le code DSP ne doit pas être mélangé à la manipulation des requêtes.
4. Les paramètres sont validés à l'entrée puis transmis sous une forme explicite.
5. Les erreurs métier sont distinctes des erreurs techniques et HTTP.
6. Chaque module important possède des tests unitaires.
7. Aucune règle incertaine ne doit être codée comme si elle était définitive.

## 10. Décisions encore ouvertes

- mode d'accès Web : local, LAN ou Internet (l'écoute reste locale par défaut) ;
- authentification et déploiement ;
- stockage définitif des épisodes et des médias (le JSON local reste remplaçable derrière les protocoles de dépôt) ;
- seuil DSP de détection des silences-marqueurs (à calibrer sur des enregistrements réels) ;
- annulation et persistance des tâches (l'état en mémoire reste perdu au redémarrage) ;
- mastering/loudness final (EBU R128) et formats d'export au-delà du WAV ;
- édition manuelle de la timeline après génération (non décidé, non implémenté en v1).

**Décisions prises en v0.2.0 :** FastAPI/Uvicorn est le framework HTTP officiel ; le stockage JSON est en place derrière les protocoles ; les traitements longs passent par le gestionnaire de tâches avec progression réelle ; les contrats épisodes/médias et analyse/montage sont documentés et testés.
