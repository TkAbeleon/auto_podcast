# Profil de podcast 01 — Alternance voix / chants avec fonds superposés

> **Statut : brouillon de conception — à valider.**  
> Ce document décrit le premier profil de podcast étudié. Les règles sont propres à ce format et ne doivent pas être imposées automatiquement aux autres profils.

## Interface utilisateur

Ce profil sera piloté depuis l'interface graphique HTML/CSS/JavaScript de l'application. La CLI n'est pas le mode d'utilisation principal. Les étapes générales de création d'un épisode, l'organisation de la timeline et la direction visuelle sont décrites dans [la conception de l'interface](../interface/01-interface-utilisateur.md).

## Règle commune de voix off — marqueur d'enregistrement

La voix off provient d'un seul enregistrement du même narrateur, contenant toutes les interventions dans leur ordre éditorial. Pendant l'enregistrement, un silence continu d'au moins 20 secondes est laissé entre deux interventions pour permettre leur repérage.

Ce silence est uniquement un marqueur technique : le backend l'utilise pour segmenter la source, puis le supprime entièrement. Il ne doit pas apparaître dans la timeline finale ni être ajouté à la durée du programme.

Les interventions extraites, sans ces marqueurs, sont ensuite positionnées par le moteur selon les règles du présent profil.

## 1. Objectif et structure

L'émission est composée d'un générique d'ouverture, d'interventions vocales, de chants, puis d'une dernière intervention vocale et d'un générique de fin.

Séquence éditoriale :

1. Générique d'ouverture.
2. Voix 1.
3. Alternance ordonnée des voix et des chants.
4. Dernière voix.
5. Générique de fin.

La durée visée est comprise entre **1 h 25 et 1 h 35**, avec une durée idéale d'environ **1 h 30**. Le planificateur recherche, parmi les calendriers légaux, celui qui se rapproche le plus de la durée idéale (voir la section 8).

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

- **Première voix :** le fond dédié couvre au minimum la première moitié de l'intervention. Le chant peut ensuite prendre le relais. Le fond dédié s'arrête au début du chant : aucun chevauchement n'est autorisé.
- **Dernière voix :** elle est accompagnée intégralement et exclusivement par le fond dédié. Le dernier chant doit être terminé avant le début de cette voix.
- Si le fond dédié est trop court, il peut être dupliqué bord à bord, sans superposition de ses répétitions.

### Marge autour des voix

Pour une intervention accompagnée par le fond dédié :
- il peut commencer au maximum **5 secondes avant** le début de la voix ;
- il peut se terminer au maximum **5 secondes après** la fin de la voix.

Le fond dédié peut être coupé à différents endroits, mais son tempo doit rester inchangé : pas d'accélération ni de ralentissement pour ajuster sa durée.

Le gain du fond dédié est réduit d'une valeur configurable exprimée en dB (gain relatif).

## 4. Montage souple : fond dédié et chants

Le fond dédié et le chant peuvent se relayer au cours d'une même intervention vocale. Ils ne constituent pas deux modes exclusifs pour toute la durée d'une voix.

Pour les voix intermédiaires, le moteur choisit automatiquement le placement selon la disponibilité temporelle et dans le respect de toutes les règles absolues.

Le chant associé à la voix N commence **après le début de la voix N**. Deux placements sont possibles :
- il commence pendant que la voix N est encore en cours ;
- il commence après la fin de la voix N.

Le chant continue ensuite après la fin de la voix N. Il peut donc fournir un passage musical seul avant l'entrée de la voix N+1.

Pour les voix intermédiaires, un montage mixte peut fonctionner ainsi :
1. La voix commence avec le fond dédié si aucun chant n'est en cours.
2. Le chant associé commence pendant la voix ou après sa fin, selon la disponibilité temporelle.
3. Le fond dédié s'arrête exactement au début du chant : ils ne sont jamais audibles simultanément.
4. Si la voix est encore en cours, le chant est abaissé pour servir de fond.
5. À la fin de la voix, le chant remonte s'il est toujours en cours.
6. Si le chant se termine pendant la voix suivante, le fond dédié peut reprendre après la fin du chant.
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

- Respecter strictement l'ordre des interventions extraites de la piste unique de voix off.
- La voix N+1 commence au moins 30 secondes après la fin de la voix N sur la timeline finale.
- Aucun réordonnancement ou chevauchement de voix ne doit être introduit par le moteur.
- Cette règle de 30 secondes est spécifique à ce profil ; elle ne doit pas être confondue avec les silences-marqueurs de 20 secondes retirés de l'enregistrement source.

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
- la piste source unique de voix off et ses interventions extraites, sans les silences-marqueurs de 20 secondes ;
- les chants intégraux, dans leur ordre ;
- les fonds dédiés et leurs marges maximales de 5 secondes ;
- les périodes où un chant sert de fond sous une voix ;
- les relais entre fond dédié et chant ;
- les périodes d'au moins 30 secondes où chaque chant est joué sans voix.

Le calcul doit tenir compte des chevauchements réels. Il ne suffit pas d'additionner les durées des fichiers.

Si toutes les contraintes ne peuvent pas être satisfaites, le moteur doit signaler un conflit plutôt que de violer une règle absolue.

## 8. Implémentation v1 (moteur livré)

> Cette section décrit comment le moteur de planification globale (v0.3) implémente les règles ci-dessus. Elle ne modifie aucune règle absolue : elle documente les choix déterministes pris là où la spécification laisse plusieurs placements possibles, et les conventions configurables tant que les valeurs définitives ne sont pas validées.

### Algorithme de planification globale (v0.3, déterministe, sans IA)

Le planificateur (`backend/src/autopodcast/domain/planning.py`) ne place plus les séquences une à une
en blocs rigides « voix → chant complet → voix suivante » : il calcule un **calendrier global**, en
millisecondes entières. Toutes les règles du profil s'écrivent comme des bornes inférieures
(« x ≥ y + c »), donc :

1. Pour chaque séquence voix N / chant N / voix N+1, le chant N commence au plus tôt à
   `max(début voix N + song_entry_delay_s, fin chant N−1 + 1 s, fin voix N + 30 s − durée du chant)` : il
   peut donc commencer **pendant** la voix N (règle A) tout en la dépassant d'au moins 30 s (règles B, C).
2. La voix N+1 commence au plus tôt à `max(fin voix N + 30 s, début du chant seul + 30 s, fin du chant N − durée de la voix N+1 + 1 ms)` :
   elle peut démarrer **pendant** que le chant N continue (il est alors atténué), à condition que le chant
   se termine avant la fin de la voix N+1 (règle D).
3. Le chant N+1 ne commence qu'après la fin du chant N (règle E).
4. Le calendrier obtenu en prenant chaque borne la plus basse est le **minimum exact** de durée légale
   (un système de bornes inférieures admet une plus petite solution, qui minimise aussi la fin).

**Les 30 secondes ne sont comptées qu'une fois.** La période de 30 s de chant seul après la fin de la
voix N *est* l'espacement minimal de 30 s entre les voix N et N+1 : la voix N+1 commence à
`fin voix N + 30 s` au plus tôt, jamais `+ 60 s`.

**Chevauchements autorisés exploités** : chant qui démarre sous sa voix (ducké), voix suivante qui entre sous la fin du chant (ducké). Le fond dédié et les chants se relaient sans jamais se superposer. **Jamais** : deux chants simultanés, fond et chant simultanés, un chant coupé ou répété, une voix raccourcie, un générique modifié.

#### Durée cible : relâchement ρ

Le calendrier minimal est souvent plus court que 1 h 25. Un paramètre de relâchement ρ ∈ [0, 1]
interpole, séquence par séquence et selon les durées réelles, entre le calendrier minimal (ρ = 0) et le
calendrier séquentiel (ρ = 1 : chant après la voix, voix suivante à la fin du chant). Le gain n'est donc
pas réparti à parts égales : chaque séquence cède l'écart propre à ses durées. La durée totale est
monotone en ρ ; une recherche dichotomique déterministe choisit le ρ qui rapproche la durée de
`target_duration_ideal_s` (ramenée entre le minimum et le maximum légaux). Trois situations :

- **Durée légale dans la plage 1 h 25 – 1 h 35 possible** : le calendrier le plus proche de 1 h 30 est retenu ;
- **Durée légale minimale supérieure à la cible maximale** : aucune règle n'est assouplie ; le contrôle
  `duration_target` signale que la cible est impossible, avec les contraintes responsables (voix cumulées,
  espacements de 30 s, chants limités par les règles C ou D) ;
- **Durée maximale exploitable inférieure au minimum** : le contrôle signale le temps manquant ; aucun
  contenu, silence, boucle ou répétition n'est créé.

Exemple de la mission (voix 57 min 21 s en 16 interventions, 15 chants totalisant 1 h 03 min 33 s,
génériques 1 min 16 s) : calendrier légal minimal ≈ 1 h 09 min, calendrier séquentiel ≈ 2 h 02 min 20 s,
calendrier retenu ≈ 1 h 30 min 00 s.

Le calendrier validé est exactement celui du rendu : le mixeur lit la timeline produite, sans recalcul.

### Validation

Un validateur indépendant (`check_timeline_constraints`) revérifie la géométrie : règles A à G,
**délai d'entrée des chants**, marges du fond dédié, ordre des voix, **absence de superposition du fond
dédié**, **exclusivité fond/chant** (aucun chevauchement fond/chant, quelle que soit la voix), **duplication du fond** (lecture directe depuis le début de la source, jamais étirée). Le
planificateur ajoute l'intégrité des chants, des voix et des génériques, la couverture du fond et la
durée. Toute erreur bloquante empêche le rendu ; les avertissements ne concernent que des situations
qui ne violent aucune règle (par exemple une durée hors plage). Des tests d'injection de fautes
vérifient que le validateur attrape des géométries invalides indépendamment du planificateur.

### Ducking (règle G) — ducking adaptatif DSP adouci

Le moteur mesure le niveau RMS de chaque intervention vocale directement sur sa plage d'origine, ainsi que le RMS de chaque chant complet. Les mesures sont déterministes et effectuées par blocs ; les fichiers sources ne sont pas modifiés.

Pour chaque chevauchement voix/chant, le gain est calculé séparément :
`gain_dB = clamp(RMS_voix_dBFS − marge_cible_dB − RMS_chant_dBFS, −30 dB, −1 dB)`.

Le mixage privilégie nettement l'intelligibilité de la voix : la marge cible par défaut est de 20 dB. Les fonds sont visés environ 20 dB sous le niveau RMS vocal. La réduction maximale est limitée à 30 dB, afin de conserver une présence musicale résiduelle sans couper le fond. Les fonds ne sont jamais amplifiés. Si une mesure est indisponible ou non finie, le moteur utilise le gain de secours configuré.

Réglages configurables par épisode :
- `voice_background_margin_db` (défaut 20 dB) : écart RMS visé entre la voix et le fond pendant le chevauchement ; une valeur plus élevée rend le fond plus discret ;
- `song_duck_min_attenuation_db` (défaut −1 dB) : atténuation minimale, même lorsque le chant est déjà faible ;
- `song_duck_attenuation_db` (défaut −24 dB) : gain de secours si les niveaux ne peuvent pas être mesurés ;
- `duck_attack_s` (défaut 0,8 s) et `duck_release_s` (défaut 2,2 s) : transitions progressives à l'entrée et à la sortie de chaque voix.

Les transitions utilisent une courbe smoothstep plutôt qu'une interpolation linéaire : le changement de volume commence et se termine progressivement, sans mouvement brusque. Un chant qui chevauche deux interventions peut recevoir deux gains différents, chacun calculé avec le niveau RMS de la voix concernée. Le chant retrouve son niveau nominal après la voix.

Le fond dédié suit la même logique RMS voix-prioritaire, calculée une fois par intervention : sa cible est le même écart voix/fond (défaut 20 dB), et sa réduction est plafonnée à 30 dB (entre −30 et −1 dB). Si une mesure est indisponible, `bed_attenuation_db` sert de gain de secours (défaut −24 dB). Des fondus smoothstep d'environ 180 ms aux bornes évitent les changements brusques entre les segments de fond.

Les valeurs RMS mesurent le niveau moyen d'une plage audio ; elles ne remplacent pas une mesure de sonie intégrée LUFS ni une analyse fréquentielle de masquage. Ces valeurs sont un préréglage plus doux à valider sur des enregistrements réels. La référence radio EBU R 128 concerne la sonie du programme complet, pas l'atténuation individuelle des fonds. La v1 ne réalise pas de mastering EBU R 128.

### Entrée des chants

`song_entry_delay_s` (défaut 15 s) fixe le délai minimal entre le début de la voix N et l'entrée du chant N.
Le chant peut commencer pendant la voix N (au plus tôt après ce délai) ou après sa fin ; le planificateur
choisit selon les durées réelles et le relâchement ρ.

### Couverture du fond dédié et duplication

Le fond dédié couvre au minimum la première moitié de la première voix et intégralement la dernière voix. Il ne se superpose jamais à un chant. **Si sa source est plus courte que la plage à couvrir, elle est dupliquée** : portions consécutives bord à bord du même fichier, lues depuis le début, à vitesse normale, au gain relatif configuré. Aucune portion n'en recouvre une autre. Au raccord, un fondu de 5 ms de chaque côté évite le clic ; il n'y a pas de fondu enchaîné. Les voix, chants et génériques ne sont jamais dupliqués. Sous les voix intermédiaires, le fond comble uniquement les espaces sans chant.



### Point 5 des « à préciser » (paramètres DSP des marqueurs)

La détection des silences-marqueurs utilise le RMS par canal sur des fenêtres de 10 ms (ajustable), seuil dBFS par épisode (défaut −40, non calibré). Ces paramètres restent exposés et modifiables par requête de segmentation.

## 9. Points restant à préciser (hors v1)

1. Plage 1 h 25–1 h 35 et idéal 1 h 30 : réglables par épisode (`target_duration_min_s`, `target_duration_max_s`, `target_duration_ideal_s`). *(le planificateur vise l'idéal, avertit hors plage)*
2. Les génériques protégés sont-ils également exclus de toute modification de gain lors du mastering global ? *(en v1 : aucun mastering appliqué)*
3. Le niveau en décibels du fond dédié s'applique-t-il aussi au chant lorsqu'il sert de fond, ou faut-il des réglages distincts ? *(en v1 : réglages distincts)*
4. Quelles valeurs définitives d'atténuation, d'attaque, de relâchement et de remontée du volume faut-il appliquer au chant sous une voix ? *(en v1 : conventions configurables, section 8)*

---

**Statut :** conception fonctionnelle validée pour les règles absolues ; les valeurs de convention ci-dessus restent ajustables dans les réglages de montage jusqu'à calibration sur des enregistrements réels.
