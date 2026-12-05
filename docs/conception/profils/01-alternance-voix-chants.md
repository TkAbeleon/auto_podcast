# Profil de podcast 01 — Alternance voix / chants avec fonds superposés

> **Statut : brouillon de conception — à valider.**  
> Ce document décrit le premier profil de podcast étudié. Les règles sont propres à ce format et ne doivent pas être imposées automatiquement aux autres profils.

## Interface utilisateur

Ce profil sera piloté depuis l'interface graphique HTML/CSS/JavaScript de l'application. La CLI n'est pas le mode d'utilisation principal. Les étapes générales de création d'un épisode, l'organisation de la timeline et la direction visuelle sont décrites dans [la conception de l'interface](../interface/01-interface-utilisateur.md).

## Règle commune de voix off

La source vocale de ce profil suit la règle commune à tous les podcasts : un seul enregistrement de voix off contient les interventions du même narrateur dans leur ordre éditorial. Deux interventions successives sont séparées dans la source par un silence continu d'au moins 20 secondes. Le backend segmente cette source sans réordonner les interventions.

Cette séparation source de 20 secondes ne remplace pas la contrainte de ce profil sur la timeline finale : la règle spécifique de 30 secondes entre deux interventions reste applicable au montage de ce profil.

## 1. Objectif et structure

L'émission est composée d'un générique d'ouverture, d'interventions vocales, de chants, puis d'une dernière intervention vocale et d'un générique de fin.

Séquence éditoriale :

1. Générique d'ouverture.
2. Voix 1.
3. Alternance ordonnée des voix et des chants.
4. Dernière voix.
5. Générique de fin.

La durée habituelle annoncée est comprise entre **1 h 25 et 1 h 35**. Le choix entre une durée cible exacte et une durée libre dans cette plage reste à préciser.

## 2. Éléments protégés

### Génériques

- Le générique d'ouverture est protégé : aucun montage interne, découpage ou réarrangement.
- Le générique de fin est également protégé.
- Il reste à préciser si « protégé » exclut aussi toute modification de gain lors du mastering global.

### Chants

- Chaque chant doit être conservé intégralement.
- Aucun chant ne peut être coupé arbitrairement pour ajuster la durée de l'émission.
- Deux chants ne doivent **jamais** être audibles simultanément.
- Aucun crossfade qui superpose deux chants n'est autorisé.

## 3. Fonds dédiés

### Première et dernière voix

- La première intervention vocale doit explicitement utiliser le fond dédié.
- La dernière intervention vocale doit explicitement utiliser le fond dédié.

### Marge autour des voix

Pour une intervention accompagnée par le fond dédié :
- il peut commencer au maximum **5 secondes avant** le début de la voix ;
- il peut se terminer au maximum **5 secondes après** la fin de la voix.

Le fond dédié peut être coupé à différents endroits, mais son tempo doit rester inchangé : pas d'accélération ni de ralentissement pour ajuster sa durée.

Le niveau du fond dédié doit être abaissé d'une valeur exprimée en décibels, qui restera configurable.

## 4. Montage souple : fond dédié et chants

Le fond dédié et le chant peuvent se relayer au cours d'une même intervention vocale. Ils ne constituent pas deux modes exclusifs pour toute la durée d'une voix.

Pour les voix intermédiaires, le moteur choisit automatiquement le placement selon la disponibilité temporelle et dans le respect de toutes les règles absolues.

Le chant associé à la voix N commence **après le début de la voix N**. Deux placements sont possibles :
- il commence pendant que la voix N est encore en cours ;
- il commence après la fin de la voix N.

Le chant continue ensuite après la fin de la voix N. Il peut donc fournir un passage musical seul avant l'entrée de la voix N+1.

Un montage mixte peut fonctionner ainsi :
1. La voix commence avec le fond dédié.
2. Le chant associé commence pendant la voix ou après sa fin, selon la disponibilité temporelle.
3. Si la voix est encore en cours, le niveau du chant est abaissé pour qu'il serve de fond.
4. À la fin de la voix, le niveau du chant remonte s'il est toujours en cours.
5. Le chant continue seul pendant la durée requise.
6. Si le chant se termine pendant que la voix suivante est encore en cours, le fond dédié peut reprendre dans l'espace laissé libre.
7. Le chant suivant ne commence qu'après la fin du chant précédent.

Le chant peut donc servir de fond sous une voix, puis redevenir le son principal lorsque la voix se termine. Le fond dédié peut prendre le relais lorsqu'aucun chant n'est en cours.

## 5. Règles temporelles absolues

### A. Début du chant N par rapport à la voix N

- **Le chant N ne doit pas commencer au même instant que la voix N, ni avant elle.**
- La voix N commence d'abord.
- Le chant N peut ensuite commencer **pendant que la voix N est encore en cours, ou après la fin de la voix N**.
- Le moteur choisit entre ces deux placements selon les disponibilités temporelles et les autres contraintes.
- Il n'est donc pas obligatoire que le chant N commence pendant la voix N.

### B. Fin de la voix N par rapport au chant N

- **La voix N doit se terminer avant la fin du chant N.**
- Le chant N doit donc continuer après la fin de la voix N.
- Cette règle s'applique que le chant commence pendant la voix N ou après sa fin.

### C. Au moins 30 secondes de chant sans voix

- **Chaque chant doit comporter au moins une période continue de 30 secondes pendant laquelle il est joué sans aucune voix.**
- Pour le couple voix N / chant N, cette période de chant seul se situe après la fin de la voix N et avant le début de la voix N+1.
- La voix N+1 doit donc commencer au moins 30 secondes après la fin de la voix N, et le chant N doit être audible seul pendant au moins 30 secondes continues dans cet intervalle.
- Une période où le chant est abaissé sous une voix ne compte pas comme une période de chant seul.

### D. Fin du chant N par rapport à la voix N+1

- Le chant N peut continuer pendant le début de la voix N+1.
- **Le chant N doit impérativement se terminer avant la fin de la voix N+1.**
- Le chant N peut également se terminer avant le début de la voix N+1, dès lors que la période d'au moins 30 secondes de chant seul a été respectée.
- Le chant N+1 ne peut commencer qu'après la fin du chant N.

### E. Interdiction absolue de chevauchement entre chants

- Le chant N doit être entièrement terminé avant le début du chant N+1.
- Aucun chevauchement, même bref, entre deux chants.
- Aucun crossfade superposant deux chants.
- L'ordre des chants est strictement conservé.

### F. Ordre des voix

- Respecter strictement l'ordre des voix : voix 1, voix 2, voix 3, etc.
- La voix N+1 commence au moins 30 secondes après la fin de la voix N.
- Aucun réordonnancement ou chevauchement de voix ne doit être introduit par le moteur.

### G. Ducking et remontée du chant

- Lorsqu'un chant joue sous une voix, son niveau doit être abaissé.
- Lorsque la voix se termine, le niveau du chant remonte pour redevenir le son principal s'il est toujours en cours.
- Les valeurs de réduction, d'attaque, de relâchement et la durée des transitions restent à définir.
- Le ducking voix–chant n'autorise jamais un chevauchement chant–chant.

## 6. Exemples de placement

### Exemple A — chant 2 commence pendant voix 2 et continue sous voix 3

1. La voix 2 commence avec le fond dédié.
2. Après le début de la voix 2, le chant 2 commence pendant que la voix 2 est toujours en cours.
3. La voix 2 se termine avant la fin du chant 2.
4. Le chant 2 remonte en volume et joue seul pendant au moins 30 secondes continues.
5. La voix 3 commence après cet intervalle ; le chant 2 peut être encore en cours et accompagne alors le début de la voix 3 à niveau abaissé.
6. Le chant 2 se termine avant la fin de la voix 3.
7. Le fond dédié peut reprendre dans l'espace laissé par la fin du chant 2.
8. Après le début de la voix 3, le chant 3 peut commencer pendant que cette voix est toujours en cours, mais seulement après la fin du chant 2.
9. La voix 3 se termine avant la fin du chant 3.

### Exemple B — chant 2 commence après la fin de voix 2

1. La voix 2 commence avec le fond dédié et se termine.
2. Le chant 2 commence après la fin de la voix 2.
3. Le chant 2 joue seul pendant au moins 30 secondes continues.
4. La voix 3 commence ensuite ; elle peut commencer pendant que le chant 2 est toujours en cours.
5. Le chant 2 se termine avant la fin de la voix 3.
6. Le chant 3 peut commencer après le début de la voix 3, pendant que celle-ci est encore en cours, mais seulement après la fin du chant 2.

## 7. Placement automatique et vérification des contraintes

Le moteur calcule automatiquement les positions temporelles des voix, chants et fonds à partir de leurs durées et des contraintes du profil. L'utilisateur n'a pas à fixer manuellement le départ de chaque chant.

Le moteur doit représenter séparément :
- les génériques protégés ;
- la piste unique de voix off et ses segments détectés, dans leur ordre source ;
- les chants intégraux, dans leur ordre ;
- les fonds dédiés et leurs marges maximales de 5 secondes ;
- les périodes où un chant sert de fond sous une voix ;
- les relais entre fond dédié et chant ;
- les périodes d'au moins 30 secondes où chaque chant est joué sans voix.

Le calcul doit tenir compte des chevauchements réels. Il ne suffit pas d'additionner les durées des fichiers.

Si toutes les contraintes ne peuvent pas être satisfaites, le moteur doit signaler un conflit plutôt que de violer une règle absolue.

### H. Source vocale commune

- Les interventions du profil proviennent de la piste unique de voix off décrite dans [la règle commune](../regles-communes/01-voix-off.md).
- Le segment N correspond à la Nᵉ intervention détectée dans l'enregistrement source ; le moteur conserve cet ordre.
- Le séparateur source est un silence continu d'au moins 20 secondes.
- La contrainte de 30 secondes décrite dans la section F concerne le placement des interventions sur la timeline finale de ce profil et reste distincte du séparateur source.

## 8. Points restant à préciser

1. La plage 1 h 25–1 h 35 est-elle une plage acceptable, ou l'utilisateur choisira-t-il une durée cible exacte pour chaque épisode ?
2. Les génériques protégés sont-ils également exclus de toute modification de gain lors du mastering global ?
3. Le niveau en décibels du fond dédié s'applique-t-il aussi au chant lorsqu'il sert de fond sous une voix, ou faut-il des réglages distincts ?
4. Quelles valeurs d'atténuation, d'attaque, de relâchement et de remontée du volume faut-il appliquer au chant sous une voix ?

---

**Statut :** conception fonctionnelle en cours de validation. Aucun comportement non confirmé ne doit être transformé en règle d'implémentation.
