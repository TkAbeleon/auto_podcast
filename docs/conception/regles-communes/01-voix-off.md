# Règle commune — piste de voix off

> **Statut : règle générale confirmée, détails de détection audio à préciser.**
> Cette règle s'applique à tous les profils de podcast. Elle ne remplace pas les contraintes temporelles supplémentaires définies par un profil particulier.

## 1. Une seule piste de voix off par épisode

- Chaque épisode utilise une seule piste/source de voix off pour l'ensemble de l'émission.
- Cette piste contient toutes les interventions parlées du narrateur.
- Il s'agit de la même voix tout au long de l'épisode.
- Les interventions sont déjà enregistrées dans leur ordre éditorial ; le moteur doit conserver cet ordre.
- Le moteur ne doit pas traiter chaque intervention comme un fichier vocal indépendant lorsque l'entrée est fournie sous la forme d'un enregistrement unique.

## 2. Séparation des interventions

- Les différentes interventions sont séparées dans l'enregistrement par un **silence continu d'au moins 20 secondes**.
- Un silence de 20 secondes ou plus sert de délimiteur entre deux segments vocaux successifs.
- Une pause plus courte que 20 secondes ne suffit pas, à elle seule, à déclarer une nouvelle intervention.
- Les segments détectés sont numérotés et conservés dans l'ordre du fichier source.
- Le moteur ne doit ni permuter ni réordonner les segments.

## 3. Analyse et détection

Le backend devra analyser l'enregistrement afin d'identifier les plages de voix et les silences qui servent de séparateurs.

Le seuil de 20 secondes est confirmé, mais les paramètres DSP nécessaires à la détection restent à définir :
- seuil énergétique ou niveau de silence en dBFS ;
- méthode d'analyse et granularité des fenêtres ;
- traitement des bruits de fond, respirations et fins de mots ;
- éventuelle marge de sécurité autour des frontières détectées ;
- règle de prévisualisation et de correction d'une détection incertaine.

**Ne pas coder un seuil de niveau audio arbitraire.** Une première implémentation devra isoler la détection dans un service dédié et rendre ses paramètres explicites/configurables après validation.

## 4. Distinction entre l'enregistrement source et la timeline finale

Le silence d'au moins 20 secondes est une règle de séparation des interventions dans la source vocale.

Les profils peuvent imposer des contraintes temporelles supplémentaires lors du montage final. Ces contraintes s'appliquent après segmentation et doivent rester définies dans le document du profil concerné.

Pour le profil « Alternance voix / chants avec fonds superposés », la contrainte déjà définie de 30 secondes entre deux interventions dans la timeline finale reste une contrainte propre à ce profil. Elle est distincte du séparateur de 20 secondes dans l'enregistrement source.

## 5. Représentation métier prévue

Le backend représentera la voix off comme :
- une seule ressource/piste de voix off par épisode ;
- une référence vers l'enregistrement source ;
- une liste ordonnée de segments vocaux détectés ;
- les positions de début et de fin de chaque segment ;
- les intervalles de silence entre les segments.

Le modèle ne doit pas être une liste libre de pistes de voix indépendantes. Les segments appartiennent à la piste de voix off unique.

## 6. Point restant à confirmer

La règle est interprétée comme **un seul enregistrement source contenant toutes les interventions**. Si l'intention est plutôt « un seul narrateur, mais plusieurs fichiers audio », la représentation du stockage devra être adaptée sans changer l'ordre ni la règle des 20 secondes lorsqu'un enregistrement continu est fourni.
