# Profil de podcast 01 — Alternance voix / chants avec fonds superposés

> **Statut : brouillon de compréhension — à valider par l'utilisateur.**  
> Ce document consigne la conception provisoire d'un profil de podcast. Il ne constitue pas encore une spécification définitive ni une décision d'implémentation.

## 1. Objectif du profil

Traiter en priorité un format jugé particulièrement difficile : une émission composée d'un générique d'ouverture, d'interventions vocales et de chants dont le placement peut se chevaucher avec les voix, puis d'une voix de clôture et d'un générique de fin.

Le projet doit pouvoir accueillir plusieurs profils de podcast. Les règles décrites ici sont propres à ce premier profil et ne doivent pas être imposées automatiquement aux autres formats.

## 2. Structure générale

Séquence éditoriale attendue :

1. Générique d'ouverture.
2. Première intervention vocale.
3. Alternance d'interventions vocales et de chants, avec chevauchements voix–chant possibles.
4. Dernière intervention vocale.
5. Générique de fin.

Schéma simplifié :

```text
GÉNÉRIQUE OUVERTURE (protégé)
        |
VOIX 1 + fond dédié
        |
VOIX 2 / CHANT(S) / FONDS (selon la place disponible)
        |
VOIX 3 / CHANT(S) / FONDS (selon la place disponible)
        |
        ...
        |
DERNIÈRE VOIX + fond dédié
        |
GÉNÉRIQUE DE FIN (protégé)
```

Ce schéma décrit les éléments et leur ordre général ; le placement exact des débuts et fins de chants reste à préciser.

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
- Cette interdiction ne concerne pas le chevauchement entre une voix et un chant.

## 5. Fonds dédiés

- La première intervention vocale doit explicitement utiliser le fond dédié.
- La dernière intervention vocale doit explicitement utiliser le fond dédié.
- Le fond dédié peut être coupé à différents endroits, à condition de préserver son tempo : pas d'accélération ou de ralentissement pour ajuster sa durée.
- Le niveau du fond doit pouvoir être abaissé d'une valeur explicitement exprimée en décibels. Cette valeur devra être configurable.

## 6. Voix intermédiaires et choix du fond

Pour les autres interventions vocales, plusieurs stratégies sont envisagées selon le temps disponible :

1. **Fond dédié puis chant après la voix**, lorsque la place dans la timeline le permet.
2. **Montage mixte**, lorsque le temps ne permet pas de réserver toute la place au fond dédié puis au chant.
3. **Chant utilisé comme fond sous la voix**, dans le cas le plus contraint.

Le choix doit être fait sans réordonner les chants. Les chants doivent conserver leur ordre d'apparition prévu.

## 7. Chevauchements et continuité musicale

### Règle confirmée : aucun chevauchement entre chants

- Deux chants ne peuvent jamais se chevaucher, même brièvement.
- Le chant 2 doit être terminé avant que le chant 3 commence.
- L'ordre des chants doit être conservé.
- Cette interdiction est absolue, y compris pour les transitions : pas de crossfade entre deux chants.

### Chevauchement voix–chant

Le chevauchement entre une voix et un chant est autorisé en général. Un chant peut être en cours lorsqu'une voix commence, et une voix peut être en cours lorsqu'un chant commence.

### Ambiguïté à résoudre pour la voix 3 et le chant 2

La précision donnée comporte deux indications incompatibles si « avant voix 3 » désigne le début de la voix 3 :

- la voix 3 peut commencer pendant que le chant 2 est encore en cours ;
- le chant 2 doit terminer avant la voix 3.

Ces deux conditions ne peuvent pas être vraies simultanément sur une même timeline. Il faut préciser le repère visé par « avant voix 3 ». Aucune des deux interprétations n'est considérée comme validée pour le moment.

### Espaces entre les chants

- Si un espace sans chant apparaît entre deux chants alors qu'une voix est toujours en cours, le fond dédié peut être ajouté dans cet espace.
- L'ajout du fond dédié ne doit pas provoquer de chevauchement entre deux chants.

## 8. Contraintes de planification à respecter

Le moteur de timeline de ce profil devra au minimum représenter séparément :
- les génériques protégés ;
- les interventions vocales ;
- les chants, avec leur ordre et leurs bornes temporelles ;
- les fonds dédiés ;
- les chevauchements voix–chant autorisés ;
- l'interdiction absolue de chevauchement entre chants ;
- les espaces éventuels entre deux chants.

Le calcul de durée devra prendre en compte les chevauchements réels. Il ne suffit donc pas d'additionner la durée de tous les fichiers.

Aucune règle de coupe, de déplacement ou de superposition non confirmée ne doit être inventée par l'algorithme.

## 9. Points restant à confirmer

1. Pour la voix 3 et le chant 2, « le chant 2 doit terminer avant voix 3 » signifie-t-il avant le **début** de la voix 3, avant sa **fin**, ou avant le **chant 3** ?
2. La plage 1 h 25–1 h 35 représente-t-elle une plage acceptable, ou l'utilisateur choisira-t-il une durée cible exacte pour chaque épisode ?
3. Les génériques protégés doivent-ils également être exclus de toute modification de gain par le mastering global de sortie ?
4. Le niveau en décibels du fond dédié s'applique-t-il aussi aux chants lorsqu'ils servent de fond sous une voix, ou faut-il un réglage distinct ?
5. Lorsqu'une voix commence pendant un chant, existe-t-il une règle de durée maximale pendant laquelle ce chant peut continuer sous cette voix ?

---

**Prochaine étape :** faire valider et corriger cette compréhension avant de transformer ces règles en spécification fonctionnelle, modèle de timeline ou code.
