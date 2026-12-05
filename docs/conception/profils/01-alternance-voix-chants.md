# Profil de podcast 01 — Alternance voix / chants avec fonds superposés

> **Statut : brouillon de compréhension — à valider par l'utilisateur.**  
> Ce document consigne la conception provisoire d'un profil de podcast. Il ne constitue pas encore une spécification définitive ni une décision d'implémentation.

## 1. Objectif du profil

Traiter en priorité un format jugé particulièrement difficile : une émission composée d'un générique d'ouverture, d'interventions vocales et de chants. Les voix et les chants peuvent se chevaucher, mais les chants ne peuvent jamais se chevaucher entre eux. Les fonds dédiés et les chants peuvent se relayer au cours d'une même intervention vocale.

Le projet doit pouvoir accueillir plusieurs profils de podcast. Les règles décrites ici sont propres à ce premier profil et ne doivent pas être imposées automatiquement aux autres formats.

## 2. Structure générale

Séquence éditoriale attendue :

1. Générique d'ouverture.
2. Première intervention vocale.
3. Alternance ordonnée d'interventions vocales et de chants, avec chevauchements voix–chant possibles.
4. Dernière intervention vocale.
5. Générique de fin.

Schéma simplifié :

```text
GÉNÉRIQUE OUVERTURE (protégé)
        |
VOIX 1 + fond dédié
        |
VOIX 2 + fond dédié, puis éventuellement CHANT 2
        |
VOIX 3 + (fin CHANT 2, éventuellement fond dédié, puis CHANT 3)
        |
VOIX 4 + fond dédié
        |
        ...
        |
DERNIÈRE VOIX + fond dédié
        |
GÉNÉRIQUE DE FIN (protégé)
```

Ce schéma est illustratif : le placement exact dépend de la durée des voix et des chants ainsi que de l'espace disponible.

## 3. Durée de l'émission

- Plage de durée habituelle annoncée : **1 h 25 à 1 h 35**.
- La manière de choisir la durée finale dans cette plage reste à définir : durée cible exacte fournie par l'utilisateur, ou durée finale libre à l'intérieur de la plage.

## 4. Éléments protégés

### Génériques

- Le générique d'ouverture est un élément protégé : le montage ne doit pas le modifier.
- Le générique de fin est également traité comme un élément protégé.
- La portée exacte de « ne pas toucher » devra être précisée vis-à-vis d'un éventuel traitement global de mastering appliqué à l'export final.

### Chants

- Les chants doivent être préservés dans leur intégralité : aucune coupe arbitraire de leur contenu pour faire rentrer l'émission dans la durée.
- **Deux chants ne doivent jamais être audibles en même temps. Le chevauchement chant–chant est strictement interdit.**
- Un chant doit donc être terminé avant que le chant suivant commence.
- Aucun crossfade superposant deux chants n'est autorisé dans ce profil.

## 5. Fonds dédiés et fonds constitués par les chants

Le fond dédié et le chant ne sont pas deux modes exclusifs pour toute une voix. Ils peuvent se relayer au cours de la même intervention.

### Fonds dédiés obligatoires et marge autour des voix

- La première intervention vocale doit explicitement utiliser le fond dédié.
- La dernière intervention vocale doit explicitement utiliser le fond dédié.
- Pour chaque intervention accompagnée par le fond dédié, celui-ci peut commencer **au maximum 5 secondes avant** le début de la voix et se terminer **au maximum 5 secondes après** la fin de la voix.
- Cette marge de 5 secondes est le comportement classique du fond dédié ; elle ne doit pas être étendue automatiquement.
- Le fond dédié peut être coupé à différents endroits, à condition de préserver son tempo : pas d'accélération ou de ralentissement pour ajuster sa durée.
- Le niveau du fond dédié doit pouvoir être abaissé d'une valeur explicitement exprimée en décibels. Cette valeur devra être configurable.

### Voix intermédiaires : stratégie souple

Le moteur choisit automatiquement le placement en fonction de la disponibilité temporelle, tout en respectant toutes les règles absolues du profil.

Quand le temps disponible le permet, une voix intermédiaire peut être accompagnée par le fond dédié pendant toute sa durée, puis le chant associé commence après la voix.

Quand le temps ne permet pas de consacrer un fond dédié à toute la voix, le montage peut être mixte :
- la voix commence avec le fond dédié ;
- le chant associé commence pendant que la voix est encore en cours ;
- à la fin de la voix, le niveau du chant remonte pour devenir le premier plan ;
- le chant continue jusqu'à sa fin complète.

Si le chant se termine alors que la voix suivante est toujours en cours, le fond dédié peut éventuellement reprendre pendant l'espace restant. Le chant suivant peut ensuite commencer pendant cette même voix.

Le fond musical formé par les chants est donc **souple** : il peut prendre le relais du fond dédié, puis lui céder à nouveau la place lorsque le placement des chants laisse un espace.

## 6. Exemples de placement

Les exemples ci-dessous illustrent des possibilités, pas une durée fixe ni une règle de placement unique.

### Exemple A — le chant 2 continue sous la voix 3

1. La voix 2 commence avec le fond dédié.
2. Pendant que la voix 2 est encore en cours, le chant 2 commence.
3. Lorsque la voix 2 se termine, le niveau du chant 2 remonte.
4. Le chant 2 joue seul pendant au moins 30 secondes.
5. La voix 3 commence alors que le chant 2 est toujours en cours ; le chant 2 accompagne donc le début de la voix 3.
6. Le chant 2 se termine avant la fin de la voix 3.
7. Le fond dédié peut éventuellement reprendre dans l'espace laissé par la fin du chant 2.
8. Le chant 3 commence pendant que la voix 3 est encore en cours.
9. La voix 3 se termine ; le niveau du chant 3 remonte s'il est toujours en cours.

### Exemple B — le chant 2 est déjà terminé au début de la voix 3

1. Le chant 2 se termine après avoir bénéficié d'au moins 30 secondes de lecture sans voix.
2. La voix 3 commence avec le fond dédié, dans le respect du décalage minimal entre les voix.
3. Après un certain temps, le chant 3 commence pendant que la voix 3 est toujours en cours.
4. La voix 3 se termine ; le niveau du chant 3 remonte s'il est toujours en cours.

Ces deux exemples montrent que la voix suivante peut commencer pendant le chant précédent ou après sa fin. Le fond dédié peut remplir un espace lorsqu'aucun chant n'est en cours.

## 7. Règles temporelles absolues

### A. Aucun chevauchement entre chants

- Le chant N doit être entièrement terminé avant que le chant N+1 commence.
- Aucun chevauchement, même bref, entre deux chants.
- Aucun crossfade superposant deux chants.
- Le contenu intégral de chaque chant doit être conservé.

### B. Au moins 30 secondes de chant sans voix

- **Chaque chant doit comporter au moins une période continue de 30 secondes pendant laquelle il est joué sans aucune voix.**
- Le chant doit donc explicitement bénéficier d'un passage musical seul ; une simple présence en arrière-plan sous la voix ne suffit pas.
- Pour garantir ce passage entre deux interventions, la voix N+1 doit être décalée d'au moins 30 secondes par rapport à la voix N. Interprétation de travail à confirmer : ce décalage est mesuré à partir de la fin de la voix N, et l'intervalle doit permettre au chant concerné de jouer seul.
- Les 30 secondes sans voix ne dispensent pas de respecter les autres contraintes temporelles.

### C. Limite du chant N par rapport à la voix N+1

- Le chant N peut continuer pendant le début de la voix N+1.
- **Le chant N doit impérativement se terminer avant la fin de la voix N+1.**
- Le chant N+1 ne peut commencer qu'après la fin du chant N ; il peut commencer pendant la voix N+1 si celle-ci est toujours en cours.

### D. Ordre éditorial

- Respecter strictement l'ordre des voix : voix 1, voix 2, voix 3, etc.
- Respecter strictement l'ordre des chants : chant 1, chant 2, chant 3, etc.
- Ne jamais permuter, réordonner ou inverser les voix et les chants.
- Les chevauchements autorisés ne changent pas cet ordre.

### E. Chevauchement voix–chant et automation de volume

- Le chevauchement voix–chant est autorisé et fait partie du montage attendu.
- Le chant présent sous une voix peut être traité comme un fond : son niveau doit pouvoir être abaissé pendant la voix et remonter lorsque la voix se termine. Les paramètres précis de cette automation restent à définir.
- Cette souplesse ne permet jamais un chevauchement chant–chant.

## 8. Placement automatique et contraintes de planification

Le moteur doit calculer automatiquement le placement des chants et des voix en fonction des disponibilités temporelles, sans demander à l'utilisateur de fixer manuellement chaque départ.

Il devra représenter séparément :
- les génériques protégés ;
- les interventions vocales dans leur ordre ;
- les chants dans leur ordre et avec leurs bornes temporelles ;
- les fonds dédiés et leur marge maximale de 5 secondes avant/après les voix ;
- les périodes où un chant sert de fond sous une voix ;
- les périodes de relais entre fond dédié et chant ;
- les périodes d'au moins 30 secondes où chaque chant est joué sans voix ;
- les espaces sans chant pouvant accueillir le fond dédié ;
- l'interdiction absolue de chevauchement entre chants ;
- la contrainte de fin du chant N avant la fin de la voix N+1 ;
- le décalage minimal entre les interventions vocales.

Le calcul de durée doit prendre en compte les chevauchements réels. Il ne suffit donc pas d'additionner la durée de tous les fichiers.

Aucune règle de coupe, de déplacement ou de superposition non confirmée ne doit être inventée par l'algorithme. Si toutes les contraintes ne peuvent pas être satisfaites, le moteur doit signaler un conflit plutôt que de violer une règle absolue.

## 9. Points restant à confirmer

1. Le décalage minimal de 30 secondes entre deux voix est-il bien mesuré **à partir de la fin de la voix N jusqu'au début de la voix N+1** ?
2. Les génériques protégés doivent-ils également être exclus de toute modification de gain par le mastering global de sortie ?
3. Le niveau en décibels du fond dédié s'applique-t-il aussi au chant lorsqu'il sert de fond sous une voix, ou faut-il des réglages distincts ?
4. Le relèvement du volume d'un chant à la fin d'une voix doit-il toujours être automatique, avec une valeur et une durée de transition configurables ?

---

**Prochaine étape :** faire valider et corriger cette compréhension avant de transformer ces règles en spécification fonctionnelle, modèle de timeline ou code.
