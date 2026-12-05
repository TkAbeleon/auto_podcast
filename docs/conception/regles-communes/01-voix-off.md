# Règle commune — piste de voix off

> **Statut : règle générale confirmée.**
> Cette règle s'applique à tous les profils de podcast. Elle ne remplace pas les contraintes temporelles supplémentaires définies par chaque profil.

## 1. Une seule source vocale par unité de traitement

- Le traitement reçoit un seul fichier source de voix off, avec le même narrateur et les prises déjà dans leur ordre éditorial.
- Selon le profil, cette source alimente un seul podcast contenant plusieurs interventions (profil 01), ou plusieurs sessions produisant chacune un podcast autonome (profil 02).
- Le moteur conserve strictement l'ordre source ; il ne permute ni ne réorganise les sections.

## 2. Silences-marqueurs : seuil défini par le profil

Le silence utilisé comme séparateur est continu et doit atteindre le seuil propre au profil :

- **Profil 01 — Alternance voix / chants :** au moins 20 secondes entre deux interventions ;
- **Profil 02 — Sessions vocales autonomes :** au moins 7 secondes entre deux sessions qui deviendront deux podcasts distincts.

Le silence-marqueur est un repère technique, pas une pause destinée à être diffusée. Il est entièrement retiré et n'est pas ajouté à la durée du podcast. Une pause plus courte que le seuil du profil reste dans le contenu vocal.

## 3. Résultat de la segmentation

À partir de l'enregistrement source, le traitement produit une liste ordonnée de sections avec leurs bornes exactes dans le fichier d'origine. Les marqueurs sont retirés ; les contenus parlés et les pauses plus courtes que le seuil du profil sont conservés.

L'interprétation des sections dépend du profil : le profil 01 les utilise comme interventions d'un même podcast ; le profil 02 transforme chaque section en un podcast indépendant. Le fichier source original reste intact.

## 4. Détection DSP

Les seuils temporels sont confirmés par profil : 20 secondes pour le profil 01 et 7 secondes pour le profil 02. Les paramètres de détection du silence dans le signal restent à déterminer :
- seuil de niveau audio ou dBFS ;
- fenêtre d'analyse et granularité ;
- comportement en présence de bruit de fond, souffle ou musique ;
- marge de sécurité autour des limites de parole ;
- prévisualisation et correction d'une détection incertaine.

**Ne pas choisir arbitrairement un seuil d'amplitude.** La détection devra être isolée dans un service dédié, testable, et ses paramètres seront validés avant la mise en production.

## 5. Distinction entre marqueur source et espacement du montage

Les marqueurs de 20 secondes (profil 01) ou de 7 secondes (profil 02) existent uniquement dans l'enregistrement initial. Ils sont retirés après segmentation et **ne créent aucun espacement automatique** dans les rendus.

Les règles temporelles appliquées après extraction restent indépendantes des marqueurs source. Les 30 secondes de chant seul du profil 01 ne sont pas les 20 secondes du marqueur d'enregistrement.

## 6. Première implémentation technique

Le premier service de segmentation utilise le RMS de chaque canal sur des fenêtres successives. Une fenêtre est considérée comme silencieuse uniquement si tous les canaux sont sous le seuil configuré. Les fenêtres silencieuses contiguës sont regroupées ; un groupe interne au fichier devient un marqueur lorsque sa durée atteint le seuil du profil (20 secondes pour le profil 01, 7 secondes pour le profil 02).

L'analyse et l'extraction sont effectuées par blocs avec SoundFile et NumPy, déjà déclarés dans `requirements.txt`. La sortie nettoyée est un nouveau fichier WAV float32. Le fichier original reste intact. Les silences au début et à la fin sont conservés, car ils ne séparent pas deux interventions.

Le seuil dBFS n'a pas encore de valeur métier définitive et doit être fourni explicitement. La fenêtre initiale de 10 ms est ajustable. Les tests synthétiques valident le comportement du code, mais ne remplacent pas une calibration avec les vrais enregistrements.

## 7. Représentation métier

Le backend représente :
- une source vocale unique par unité de traitement ;
- une liste ordonnée de sections avec leurs positions source ;
- les durées des silences-marqueurs détectés selon le profil ;
- les sections nettoyées, associées à un podcast ou à plusieurs podcasts selon le profil.

Les marqueurs ne sont pas des segments audio exportables. Ils sont conservés uniquement comme information d'analyse/diagnostic si nécessaire.

