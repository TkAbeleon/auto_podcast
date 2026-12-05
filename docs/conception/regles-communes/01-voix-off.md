# Règle commune — piste de voix off

> **Statut : règle générale confirmée.**
> Cette règle s'applique à tous les profils de podcast. Elle ne remplace pas les contraintes temporelles supplémentaires définies par chaque profil.

## 1. Une seule source de voix off par épisode

- Chaque épisode utilise un seul enregistrement source de voix off pour l'ensemble de l'émission.
- Il s'agit du même narrateur pendant tout l'épisode.
- Toutes les interventions sont enregistrées dans ce fichier unique et déjà dans leur ordre éditorial.
- Le moteur conserve strictement cet ordre ; il ne permute ni ne réorganise les interventions.

## 2. Silence de 20 secondes : marqueur d'enregistrement

Lors de l'enregistrement, un silence continu d'au moins **20 secondes** est volontairement laissé entre deux interventions successives.

Ce silence est un **repère technique de segmentation**, pas une pause destinée à être diffusée.

Règles :
- un silence continu de 20 secondes ou plus indique la séparation entre deux interventions ;
- une pause inférieure à 20 secondes ne constitue pas à elle seule un séparateur d'interventions ;
- les segments vocaux sont identifiés dans l'ordre du fichier source ;
- le silence-marqueur est ensuite entièrement supprimé de la piste vocale extraite ;
- le silence-marqueur ne doit pas apparaître dans la timeline finale ni dans le fichier exporté ;
- la durée du marqueur n'est pas ajoutée à la durée de parole.

## 3. Résultat de la segmentation

À partir de l'enregistrement source, le traitement doit produire :
1. une seule piste logique de voix off pour l'épisode ;
2. une liste ordonnée d'interventions vocales ;
3. pour chaque intervention, ses bornes de début et de fin dans le fichier source ;
4. une piste vocale nettoyée ne contenant plus les silences-marqueurs.

Les contenus parlés sont conservés. Seuls les intervalles utilisés comme marqueurs de 20 secondes sont retirés à cette étape. Le moteur ne doit pas supprimer une pause interne à une intervention simplement parce qu'elle est longue, sauf si elle est identifiée comme séparateur selon cette convention d'enregistrement.

Les interventions nettoyées sont ensuite transmises au planificateur du profil. Celui-ci décide de leurs positions dans le montage final, avec les musiques, les fonds et les autres éléments.

## 4. Détection DSP

Le seuil de durée du marqueur est confirmé : 20 secondes minimum. Les paramètres de détection du silence dans le signal restent à déterminer :
- seuil de niveau audio ou dBFS ;
- fenêtre d'analyse et granularité ;
- comportement en présence de bruit de fond, souffle ou musique ;
- marge de sécurité autour des limites de parole ;
- prévisualisation et correction d'une détection incertaine.

**Ne pas choisir arbitrairement un seuil d'amplitude.** La détection devra être isolée dans un service dédié, testable, et ses paramètres seront validés avant la mise en production.

## 5. Distinction entre marqueur source et espacement du montage

Le marqueur de 20 secondes existe uniquement dans l'enregistrement initial. Il est retiré après segmentation et **ne crée aucun espacement automatique** entre les voix dans le montage final.

Un profil peut imposer ses propres règles d'espacement ou de placement après extraction. Pour le profil « Alternance voix / chants avec fonds superposés », la règle spécifique de 30 secondes sur la timeline finale reste indépendante du marqueur source de 20 secondes.

## 6. Première implémentation technique

Le premier service de segmentation utilise le RMS de chaque canal sur des fenêtres successives. Une fenêtre est considérée comme silencieuse uniquement si tous les canaux sont sous le seuil configuré. Les fenêtres silencieuses contiguës sont regroupées ; un groupe interne au fichier et d'une durée d'au moins 20 secondes devient un marqueur à retirer.

L'analyse et l'extraction sont effectuées par blocs avec SoundFile et NumPy, déjà déclarés dans `requirements.txt`. La sortie nettoyée est un nouveau fichier WAV float32. Le fichier original reste intact. Les silences au début et à la fin sont conservés, car ils ne séparent pas deux interventions.

Le seuil dBFS n'a pas encore de valeur métier définitive et doit être fourni explicitement. La fenêtre initiale de 10 ms est ajustable. Les tests synthétiques valident le comportement du code, mais ne remplacent pas une calibration avec les vrais enregistrements.

## 7. Représentation métier

Le backend représente :
- une seule source de voix off par épisode ;
- une liste ordonnée de segments parlés avec leurs positions source ;
- les durées des silences-marqueurs détectés ;
- une représentation compacte des segments parlés après retrait des marqueurs.

Les marqueurs ne sont pas des segments audio exportables. Ils sont conservés uniquement comme information d'analyse/diagnostic si nécessaire.

