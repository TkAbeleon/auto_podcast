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

La durée habituelle annoncée est comprise entre **1 h 25 et 1 h 30**. Le choix entre une durée cible exacte et une durée libre dans cette plage reste à préciser.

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

Le gain du fond dédié est réduit d'une valeur configurable exprimée en dB (gain relatif).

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

> Cette section décrit comment le moteur livré (v0.2.0) implémente les règles ci-dessus. Elle ne modifie aucune règle absolue : elle documente les choix déterministes pris là où la spécification laisse plusieurs placements possibles, et les conventions configurables tant que les valeurs définitives ne sont pas validées.

### Algorithme de placement (déterministe, sans IA)

Le planificateur (`backend/src/autopodcast/domain/planning.py`) place les éléments dans l'ordre éditorial, en millisecondes entières :

1. Le générique d'ouverture occupe le début de la timeline (protégé, placé tel quel).
2. La voix 1 démarre après une avance du fond dédié égale à `bed_lead_in_s` (≤ 5 s, règle de marge).
3. Pour chaque voix N (avec chant N disponible et une voix N+1 existante) :
   - le chant N commence après la fin de la voix N : `max(début voix N + song_entry_delay_s, fin voix N + 1 ms, fin du chant N−1 + 1 s)` ;
   - le fichier du chant est conservé intégralement et joue seul jusqu'à sa fin ; les 30 secondes sont un minimum, pas une durée imposée ;
   - la voix N+1 commence à `max(fin voix N + 30 s, fin du chant N)` : le chant n'est pas recouvert par la voix suivante et l'espacement minimal entre voix reste respecté ;
   - aucun chant n'est accéléré, bouclé, coupé ou répété pour atteindre la durée cible.
4. Le fond dédié accompagne explicitement la première et la dernière voix (règle section 3) et, pour les voix intermédiaires, comble les espaces laissés sans chant (« se relayer avec les chants ») : il démarre à la fin du chant précédent ou jusqu'à 5 s avant la voix, et s'arrête quand le chant suivant entre ou à la fin de la voix (+ marge pour la dernière voix).
5. Le générique de fin suit la marge du fond dédié de la dernière voix.

Conséquences : chaque chant est diffusé intégralement en passage musical seul avant la voix suivante. Un chant plus court que 30 secondes rend la règle C impossible et bloque le montage ; les chants excédentaires (sans voix suivante) bloquent également le montage. Si les médias disponibles ne permettent pas d'atteindre 1 h 25, le moteur affiche un avertissement de durée insuffisante sans ajouter de silence artificiel, de boucle ou de répétition. Le rapport détaille aussi la durée mesurée des voix, des chants et des génériques ainsi que le temps manquant. Une vérification distincte confirme que chaque chant est conservé intégralement.

### Validation

Un validateur indépendant (`check_timeline_constraints`) revérifie la géométrie produite : règles A à G, marges du fond dédié, ordre des voix. Son rapport alimente la zone de validation de l'éditeur. Des tests d'injection de fautes vérifient qu'il attrape des géométries invalides, indépendamment du planificateur.

### Ducking (règle G) — conventions configurables

- atténuation du chant sous une voix : `song_duck_attenuation_db` (défaut −12 dB), réglage conservé pour les placements avec chevauchement ; la politique v1 « musique prioritaire » ne superpose pas chant et voix ;
- atténuation constante du fond dédié : `bed_attenuation_db` (défaut −18 dB), appliquée au fond dédié ;
- attaque/relâchement linéaires : `duck_attack_s` (0,5 s) et `duck_release_s` (1,5 s), disponibles pour les placements avec ducking ;
- fondu de 20 ms aux bornes des chants et du fond dédié, uniquement pour éviter les clics (aucune coupure de contenu).

Les valeurs exprimées en dB sont des gains relatifs appliqués aux sources, pas des niveaux absolus en dBFS ni des mesures de sonie intégrée en LUFS. Cette correction ne modifie pas arbitrairement les gains existants.

Les réglages d'atténuation du chant et du fond dédié restent des gains relatifs en dB. La référence radio EBU R 128 fixe une cible de sonie intégrée pour le programme complet de −23 LUFS ; le plafond de crête vraie de production s'exprime en dBTP. Ces valeurs ne sont pas des atténuations à appliquer séparément aux fonds. La v1 ne réalise pas encore de mastering EBU R 128 : elle conserve les gains configurables et rapporte actuellement la crête d'échantillon en dBFS.

### Entrée des chants

`song_entry_delay_s` (défaut 15 s) fixe un délai minimal depuis le début de la voix N. Avec la politique v1 « musique prioritaire », le chant ne commence toutefois jamais avant la fin de la voix N ; une valeur configurée plus grande est également respectée.

### Couverture du fond dédié

Si le fichier du fond dédié est plus court qu'un passage vocal planifié, la validation bloque le rendu (`bed_coverage`) : le moteur ne doit pas laisser une partie de la première ou de la dernière voix sans fond dédié.

### Point 5 des « à préciser » (paramètres DSP des marqueurs)

La détection des silences-marqueurs utilise le RMS par canal sur des fenêtres de 10 ms (ajustable), seuil dBFS par épisode (défaut −40, non calibré). Ces paramètres restent exposés et modifiables par requête de segmentation.

## 9. Points restant à préciser (hors v1)

1. La plage 1 h 25–1 h 30 est-elle une plage acceptable, ou l'utilisateur choisira-t-il une durée cible exacte pour chaque épisode ? *(en v1 : plage souple, avertissement hors plage)*
2. Les génériques protégés sont-ils également exclus de toute modification de gain lors du mastering global ? *(en v1 : aucun mastering appliqué)*
3. Le niveau en décibels du fond dédié s'applique-t-il aussi au chant lorsqu'il sert de fond, ou faut-il des réglages distincts ? *(en v1 : réglages distincts)*
4. Quelles valeurs définitives d'atténuation, d'attaque, de relâchement et de remontée du volume faut-il appliquer au chant sous une voix ? *(en v1 : conventions configurables, section 8)*

---

**Statut :** conception fonctionnelle validée pour les règles absolues ; les valeurs de convention ci-dessus restent ajustables dans les réglages de montage jusqu'à calibration sur des enregistrements réels.
