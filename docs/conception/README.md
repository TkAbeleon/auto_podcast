# Conception du projet

Ce dossier regroupe les décisions importantes et les documents de conception de l'application d'automatisation de montage podcast.

> Les documents marqués comme brouillons décrivent des orientations en cours de validation. Une règle non confirmée ne doit pas être considérée comme une exigence définitive.

## Documents

### Interface utilisateur

- [Conception de l'interface Web](interface/01-interface-utilisateur.md) — direction visuelle, navigation, écrans, éditeur multipiste et parcours utilisateur.
- [Index des sept maquettes](interface/README.md) — tableau de bord, épisodes, création, bibliothèque, profils, éditeur et export.

### Backend

- [Architecture du backend](backend/01-architecture-backend.md) — première brique modulaire, séparation des couches, API initiale et règles métier transversales.
- [Contrat API — Épisodes et profils](backend/02-contrat-api-episodes.md) — routes, rôles de médias, réglages et segmentation (implémenté).
- [Contrat API — Analyse, montage et diffusion](backend/03-contrat-api-montage.md) — analyse réelle, génération du montage, timeline et diffusion audio (implémenté).

### Règles communes à tous les podcasts

- [Piste source de voix off](regles-communes/01-voix-off.md) — une source vocale par unité de traitement ; le seuil de séparation dépend du profil.

### Profils de podcast

- [Profil 01 — Alternance voix / chants](profils/01-alternance-voix-chants.md) — profil existant avec chants et fond dédié.
- [Profil 02 — Sessions vocales autonomes](profils/02-sessions-voix-off.md) — un fichier source, séparateurs de 7 secondes, un podcast indépendant par section, avec génériques d’ouverture et de fermeture distincts et exports numérotés (implémenté).

### Suivi des travaux

- [Backlog](TODO.md) — travaux restant à faire, dont le ducking adaptatif du profil 01 et l'implémentation du profil 02.

## Principes généraux

- Le moteur audio est réalisé en Python.
- Seules les bibliothèques Python autorisées dans `requirements.txt` peuvent être utilisées.
- L'interface utilisateur principale est une application Web en HTML, CSS et JavaScript.
- Le backend et le frontend communiquent par une API dont les contrats sont documentés.
- Les règles communes s'appliquent à tous les profils ; un profil peut ajouter des contraintes plus spécifiques.
- Les règles propres à un profil de podcast restent séparées des règles générales de l'application.
- Les maquettes servent de référence visuelle et ne remplacent pas les spécifications métier.
