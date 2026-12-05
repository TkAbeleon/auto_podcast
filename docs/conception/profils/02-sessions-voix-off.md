# Profil de podcast 02 — Sessions vocales autonomes

> **Statut : spécification fonctionnelle initiale définie ; implémentation non réalisée.**
> Un seul enregistrement de voix off est transformé en plusieurs podcasts autonomes. Ce profil ne modifie pas le profil 01.

## 1. Objectif

L'utilisateur fournit **un seul fichier source de voix off** contenant plusieurs sections enregistrées l'une après l'autre.

Le moteur repère les séparations grâce à un silence continu d'au moins **7 secondes**. Chaque section ainsi isolée devient **un podcast indépendant**.

- Un seul fichier source peut produire un ou plusieurs podcasts.
- Sans marqueur interne d'au moins 7 secondes, le fichier donne une seule session et donc un seul podcast.
- L'ordre des sections reste celui de l'enregistrement.
- Le moteur ne regroupe pas plusieurs sections dans un même podcast.

## 2. Règle de segmentation

- Un silence continu d'au moins **7 000 ms** est un marqueur de séparation entre deux sessions.
- Un silence de moins de 7 secondes reste à l'intérieur de la session vocale ; il n'est pas utilisé comme séparateur.
- Le marqueur de 7 secondes est entièrement retiré : il ne doit apparaître dans aucun podcast exporté.
- Les sections vocales sont conservées intégralement et dans leur ordre source.
- Le seuil d'amplitude/RMS et la granularité de détection suivent le service de segmentation commun et restent configurables ; aucune valeur d'amplitude non validée ne doit être inventée.
- Le seuil de 7 secondes est propre à ce profil. Il ne remplace pas le seuil de 20 secondes du profil 01.

## 3. Structure d'un podcast généré

Chaque session vocale produit exactement cette structure :

1. Générique.
2. Section de voix off correspondante, intégralement.
3. Le même générique.

Le fichier de générique est importé **une seule fois** et réutilisé à l'identique au début et à la fin de chaque podcast.

Le générique est protégé : il est repris intégralement, sans découpage interne, accélération, ralentissement ni modification de son contenu.

Exemple pour trois sections détectées :

- Podcast 1 : générique → session vocale 1 → même générique.
- Podcast 2 : générique → session vocale 2 → même générique.
- Podcast 3 : générique → session vocale 3 → même générique.

Il s'agit de trois sorties distinctes, pas d'un seul long podcast comprenant trois génériques successifs.

## 4. Durée

- Aucune durée minimale n'est imposée.
- Aucune durée maximale n'est imposée.
- Aucune cible de 1 h 25, 1 h 30 ou 1 h 35 ne s'applique.
- Le moteur ne coupe, n'accélère, ne boucle et ne répète jamais la voix pour atteindre une durée.
- La durée de chaque sortie est la somme de la durée du générique d'ouverture, de la section vocale complète et du même générique de fermeture.
- Aucun silence artificiel ne doit être ajouté pour atteindre une durée cible.

## 5. Éléments exclus de ce profil

Ce profil ne comporte pas de chants séparés, de fond dédié, de ducking musical, d'alternance voix/chant, de règle de 30 secondes de chant seul ni de cible de durée globale.

Le montage ne comporte que le générique commun et la section vocale concernée.

## 6. Entrées attendues

- **Voix off :** un fichier source contenant toutes les sessions, dans l'ordre.
- **Générique :** un seul fichier audio, réutilisé à l'ouverture et à la fermeture de chaque sortie.

Il n'est pas nécessaire d'importer deux fichiers distincts pour le générique d'ouverture et le générique de fermeture.

## 7. Résultat attendu

Pour N sections vocales détectées, le traitement produit N podcasts indépendants, chacun avec le même générique au début, une seule section vocale complète et le même générique à la fin.

Chaque rendu doit être identifié et téléchargeable séparément. Une erreur sur une sortie ne doit pas conduire à fusionner silencieusement plusieurs sessions.

## 8. Points d'implémentation à prévoir

- Le seuil minimal du marqueur doit être fourni par le profil (7 000 ms), et non codé globalement à 20 000 ms.
- Le modèle de segmentation doit pouvoir représenter les sections d'un lot source sans imposer qu'elles soient toutes des interventions d'un seul épisode.
- Le traitement doit gérer une entrée de lot et une collection de sorties (une sortie par section).
- Le fichier du générique doit être réutilisé deux fois par sortie sans dupliquer le fichier source sur disque.
- La création, le stockage, le statut et l'export des N podcasts issus du même fichier doivent être définis dans le contrat applicatif/API.
- Le profil ne doit pas être déclaré comme disponible dans l'application tant que l'import, la génération multi-sorties, le suivi et l'export ne sont pas réellement implémentés.

### Point à décider avant l'implémentation

Le traitement des silences au tout début ou à la toute fin du fichier source reste à préciser : seuls les marqueurs internes séparent actuellement des sections. Ne pas supprimer arbitrairement une marge de début ou de fin avant validation de cette règle.