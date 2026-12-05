# Interface utilisateur — application de montage podcast

> **Statut : orientation validée, détails d'ergonomie provisoires.**
> Ce document décrit l'interface utilisateur générale de l'application. Il ne remplace pas les règles propres à chaque profil de podcast.

## 1. Décision principale

L'application sera pilotée par une **interface graphique construite avec HTML, CSS et JavaScript**.

- L'interface CLI n'est pas l'interface principale destinée à l'utilisateur.
- L'utilisateur doit pouvoir préparer, lancer, suivre et vérifier un montage depuis l'interface graphique.
- Python reste responsable du moteur audio : analyse, calcul de la timeline, traitements DSP et export.
- L'interface présente les informations et transmet les actions au moteur Python ; elle ne remplace pas le moteur audio.
- La palette de couleurs définie dans ce document constitue la base visuelle du projet.

La présence éventuelle de `click`, `rich` ou `tqdm` dans `requirements.txt` ne signifie donc pas que le produit doit être une application CLI. Ces outils peuvent rester utiles pour des commandes internes, le diagnostic ou le développement, sans devenir le parcours normal de l'utilisateur.

## 2. Technologies de l'interface

### Technologies retenues

- **HTML** pour la structure des pages et des composants.
- **CSS** pour la présentation, la mise en page, les états visuels et l'adaptation aux différentes tailles d'écran.
- **JavaScript** pour les interactions, la validation côté interface, l'affichage de la progression et les échanges avec le moteur.

À ce stade, aucune bibliothèque ou aucun framework JavaScript supplémentaire n'est décidé. La première conception privilégie les fonctionnalités natives du navigateur.

### Séparation des responsabilités

| Partie | Responsabilité |
|---|---|
| Interface HTML/CSS/JS | Navigation, formulaires, bibliothèque de médias, timeline visuelle, paramètres, progression et rapports |
| Application Python | Orchestration, accès aux médias, analyse audio, règles des profils, calcul temporel et traitements DSP |
| Échanges interface–Python | Transmettre les paramètres et actions, recevoir les états, résultats et erreurs |

Le mode exact de communication et de lancement reste à concevoir. L'interface devra communiquer avec le moteur Python ; elle ne pourra pas exécuter directement les traitements DSP Python dans le navigateur.

La solution devra respecter la contrainte du projet : **ne pas ajouter de bibliothèque Python tierce en dehors de la liste autorisée dans `requirements.txt`**. Une éventuelle couche de communication devra donc être choisie en tenant compte de cette contrainte, notamment en évaluant les possibilités de la bibliothèque standard Python avant toute nouvelle dépendance.

## 3. Direction visuelle

L'interface doit être :

- aérée, avec des espaces suffisants entre les sections ;
- intuitive, avec des actions compréhensibles et des libellés explicites ;
- bien organisée, avec une hiérarchie visuelle régulière ;
- cohérente d'un écran à l'autre ;
- suffisamment lisible pour travailler sur une timeline audio complexe ;
- sobre : éviter l'accumulation de cartes, bordures, couleurs et commandes visibles en même temps.

L'utilisateur doit identifier rapidement où il se trouve, ce qu'il peut faire et dans quel état se trouve son épisode.

## 4. Palette de couleurs officielle

Les couleurs fournies pour le projet sont :

| Nom | Valeur | Usage recommandé |
|---|---|---|
| Lavender Mist | `#f4effaff` | Fond général clair |
| Dark Amethyst | `#2f184bff` | Texte principal, titres et éléments très contrastés |
| Indigo Velvet | `#532b88ff` | Actions principales, navigation active et éléments importants |
| Lavender Purple | `#9b72cfff` | Accents secondaires, indicateurs et éléments sélectionnés |
| Wisteria | `#c8b1e4ff` | Fonds secondaires légers, séparateurs et zones de regroupement |

Les valeurs sont conservées telles que fournies. Elles pourront être déclinées en variables CSS :

```css
:root {
  --lavender-mist: #f4effaff;
  --dark-amethyst: #2f184bff;
  --indigo-velvet: #532b88ff;
  --lavender-purple: #9b72cfff;
  --wisteria: #c8b1e4ff;
}
```

Principes d'utilisation :
- privilégier Lavender Mist comme surface générale ;
- utiliser Dark Amethyst pour le texte afin de conserver une lecture nette ;
- réserver Indigo Velvet aux actions principales et à la navigation mise en évidence ;
- utiliser Lavender Purple comme accent, sans en faire la couleur de tous les composants ;
- utiliser Wisteria avec parcimonie pour différencier des surfaces ou groupes secondaires ;
- ne jamais utiliser la couleur seule pour communiquer une erreur, un avertissement ou la validité d'une règle : ajouter un libellé ou une icône.

## 5. Organisation fonctionnelle envisagée

Cette organisation est une première proposition de navigation, à ajuster au fil de la conception.

### Navigation principale

1. **Tableau de bord** — vue d'ensemble et accès rapide aux épisodes.
2. **Épisodes** — créer, retrouver et gérer les projets de montage.
3. **Bibliothèque audio** — consulter les génériques, voix, chants et fonds disponibles.
4. **Profils de podcast** — choisir le format de montage et consulter ses règles.
5. **Paramètres** — préférences générales et paramètres techniques.

### Parcours de création d'un épisode

Le parcours utilisateur devrait être guidé par étapes :

1. Créer un épisode et choisir son profil de podcast.
2. Importer ou sélectionner les médias nécessaires.
3. Vérifier les médias détectés et leurs métadonnées.
4. Lancer l'analyse audio.
5. Demander la génération automatique du montage.
6. Examiner la timeline et les éventuels conflits de contraintes.
7. Écouter et vérifier le résultat.
8. Lancer l'export et consulter son état.

L'application doit présenter clairement les étapes terminées, celles qui restent à effectuer et les éventuels blocages.

## 6. Écran central de montage

La timeline est un élément central de l'application. Elle doit permettre de comprendre le montage sans devoir lire une description textuelle.

Organisation envisagée :

- une zone supérieure pour le nom de l'épisode, son profil, sa durée cible et son état ;
- une bibliothèque ou un panneau de sources pour retrouver les fichiers importés ;
- une grande zone centrale consacrée à la timeline multipiste ;
- des pistes visuellement distinctes pour les génériques, les voix, les chants et les fonds dédiés ;
- un panneau d'inspection pour consulter les propriétés de l'élément sélectionné ;
- une zone de validation indiquant les contraintes respectées, les avertissements et les erreurs bloquantes.

Pour le profil « alternance voix / chants », la timeline devra rendre visibles les chevauchements autorisés entre voix et musique, les périodes de chant sans voix, les relais du fond dédié et l'interdiction de chevauchement entre deux chants. Les couleurs de la timeline devront rester cohérentes et ne pas être confondues avec la palette générale sans convention explicite.

## 7. Lisibilité, confort et accessibilité

- Utiliser des titres, sous-titres et libellés explicites.
- Regrouper les paramètres par objectif plutôt que d'afficher une longue liste.
- Garder les actions principales visibles et les options avancées dans des zones dédiées.
- Afficher les durées et les positions temporelles de manière cohérente.
- Prévoir des états visuels distincts pour le chargement, l'analyse, le rendu, la réussite et l'échec.
- Fournir des retours compréhensibles : une erreur doit expliquer le problème et, lorsque possible, l'action corrective.
- Prévoir un focus clavier visible, des libellés associés aux champs et un contraste suffisant.
- Concevoir d'abord l'écran de montage pour un écran d'ordinateur, tout en évitant de rendre les autres pages inutilisables sur une fenêtre plus étroite.

## 8. Points restant à décider

1. **Mode de lancement :** application locale ouverte dans le navigateur, application desktop avec fenêtre intégrée, ou autre mode.
2. **Communication avec Python :** choix du mécanisme d'échange entre l'interface et le moteur, sans ajouter de dépendance Python non autorisée.
3. **Structure exacte de navigation :** pages séparées ou parcours guidé intégré.
4. **Comportement de la timeline :** niveau de zoom, déplacement, sélection, lecture d'aperçu et éventuelles corrections manuelles autorisées.
5. **Identité visuelle détaillée :** typographie, icônes, rayons, ombres, espacements et états interactifs.
6. **Priorité responsive :** taille minimale d'écran et fonctionnalités à conserver sur tablette.

Aucun de ces points non décidés ne doit être transformé en exigence technique définitive sans validation.

---

**Décision confirmée :** l'application destinée à l'utilisateur dispose d'une interface HTML/CSS/JavaScript. La CLI n'est pas le mode d'utilisation principal.

**Statut :** conception de l'interface en cours.
