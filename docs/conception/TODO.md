# Backlog fonctionnel et technique

Ce document distingue les règles définies des travaux restant à implémenter. Une fonctionnalité indiquée « à faire » ne doit pas être présentée comme disponible.

## Profil 01 — Alternance voix / chants

### À FAIRE — ducking adaptatif selon le niveau réel des sources

Le ducking actuel utilise une atténuation fixe configurée par épisode. Il ne tient pas encore compte du niveau sonore propre à chaque chant.

Comportement attendu :
- mesurer le niveau réel de chaque chant ;
- mesurer le niveau réel des interventions vocales qui chevauchent ce chant ;
- calculer une atténuation adaptée au niveau d'origine du chant et au niveau de la voix concernée ;
- garantir que la voix reste clairement intelligible et que le chant joue réellement en arrière-plan ;
- appliquer l'atténuation uniquement pendant les chevauchements voix/chant, puis faire remonter le chant selon le réglage de relâchement ;
- garder le traitement déterministe, DSP uniquement, sans IA ni ML.

La marge cible entre la voix et le chant, la méthode de mesure finale et la calibration sur de vrais enregistrements restent à définir. Ne pas inventer une valeur présentée comme règle métier. Le réglage fixe actuel reste le comportement existant tant que le ducking adaptatif n'est pas implémenté et validé.

## Profil 02 — Sessions vocales autonomes

**Spécification initiale écrite :** [Profil 02 — Sessions vocales autonomes](profils/02-sessions-voix-off.md).

À implémenter :
- segmentation avec un marqueur interne de silence d'au moins 7 secondes, sans modifier le seuil de 20 secondes du profil 01 ;
- association de chaque section détectée à un podcast de sortie indépendant ;
- utilisation d'un seul fichier de générique au début et à la fin de chaque sortie ;
- génération, suivi et export de plusieurs podcasts à partir d'un seul fichier de voix off ;
- absence de limite de durée et absence de cible temporelle pour ce profil.

Le profil reste non activé dans la liste des profils disponibles jusqu'à la livraison complète du flux multi-sorties et de ses tests.