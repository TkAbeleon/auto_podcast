# Conception du projet

Ce dossier regroupe les décisions importantes et les documents de conception de l'application d'automatisation de montage podcast.

> Les documents marqués comme brouillons décrivent des orientations en cours de validation. Une règle non confirmée ne doit pas être considérée comme une exigence définitive.

## Documents

### Interface utilisateur

- [Interface HTML/CSS/JavaScript](interface/01-interface-utilisateur.md) — décision sur l'interface graphique, la palette de couleurs, l'organisation fonctionnelle et les points techniques encore ouverts.

### Profils de podcast

- [Profil 01 — Alternance voix / chants](profils/01-alternance-voix-chants.md) — règles propres au premier format étudié, notamment l'organisation des voix, des chants et des fonds dédiés.

## Principes généraux

- Le moteur audio est réalisé en Python.
- Seules les bibliothèques Python autorisées dans `requirements.txt` peuvent être utilisées.
- L'interface utilisateur principale est construite avec HTML, CSS et JavaScript ; la CLI n'est pas le parcours utilisateur normal.
- Les règles propres à un profil de podcast doivent rester séparées des règles générales de l'application.
