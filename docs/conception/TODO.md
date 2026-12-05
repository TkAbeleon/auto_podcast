# Backlog fonctionnel et technique

Ce document distingue les règles définies des travaux restant à implémenter. Une fonctionnalité indiquée « à faire » ne doit pas être présentée comme disponible.

## Profil 01 — Alternance voix / chants

### Ducking adaptatif — implémenté

Le backend mesure le RMS de chaque chant et de chaque intervention vocale. Il calcule un gain séparé pour chaque chevauchement, à partir de l'écart cible configurable. Une réduction minimale est toujours appliquée ; si les mesures sont indisponibles, le gain de secours configuré est utilisé. Les rampes d'attaque et de relâchement existantes restent actives.

Réglages disponibles : `voice_background_margin_db` (défaut 10 dB), `song_duck_min_attenuation_db` (défaut −1 dB), `song_duck_attenuation_db` (secours, défaut −12 dB), `duck_attack_s` et `duck_release_s`.

La marge initiale doit encore être écoutée et calibrée sur des émissions réelles ; les mesures RMS ne remplacent pas une analyse de masquage fréquentiel ni la sonie LUFS du programme.

## Profil 02 — Sessions vocales autonomes

<badge>Implémenté</badge> Le backend et l’interface prennent en charge la segmentation à 7 secondes, les deux génériques distincts et la génération/téléchargement des sorties numérotées `nom_source_1.wav`, `nom_source_2.wav`, etc. Les tests d’intégration sont ajoutés ; leur exécution reste à confirmer.
