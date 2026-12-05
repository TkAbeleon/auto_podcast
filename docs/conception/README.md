# Conception du projet

Ce dossier regroupe les décisions importantes et les documents de conception de l'application d'automatisation de montage podcast.

> Les documents marqués comme brouillons décrivent des orientations en cours de validation. Une règle non confirmée ne doit pas être considérée comme une exigence définitive.

## Documents

### Interface utilisateur

- [Interface Web](interface/01-interface-utilisateur.md) — direction visuelle, navigation, écrans, éditeur multipiste et parcours utilisateur.

### Backend

- [Architecture du backend](backend/01-architecture-backend.md) — première brique modulaire, séparation des couches, API initiale et décisions techniques ouvertes.

### Profils de podcast

- [Profil 01 — Alternance voix / chants](profils/01-alternance-voix-chants.md) — règles propres au premier format étudié, notamment l'organisation des voix, des chants et des fonds dédiés.

## Principes généraux

- Le moteur audio est réalisé en Python.
- Seules les bibliothèques Python autorisées dans `requirements.txt` peuvent être utilisées.
- L'interface utilisateur principale est une application Web en HTML, CSS et JavaScript.
- Le backend et le frontend communiquent par une API dont les contrats sont documentés.
- Les règles propres à un profil de podcast restent séparées des règles générales de l'application.
