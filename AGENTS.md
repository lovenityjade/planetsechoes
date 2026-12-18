# Planet’s Echoes — principes de conception

Ces consignes s’appliquent à l’ensemble du projet.

## Priorité 0 — génération sans envoi des disques

Le serveur calcule et vérifie la seed sans recevoir les disques. Le moteur local vérifie les trois BIN US en flux (CRC32 et SHA-256), applique un patch versionné et reconstruit un BIN/CUE unique hors ligne. Vérifier la parité avec le générateur de référence, les erreurs, la confidentialité des courses et les volumes transférés. Les applications web, Android, PS3 et PS Vita ainsi que la migration publique viendront après la validation du socle.

## Changelogs Discord

- Toujours consigner les changements majeurs et les correctifs dans le changelog Discord. Publier un seul bloc daté par journée de changements (heure de Montréal, America/Toronto) dans chaque salon linguistique, en anglais d’abord puis en français.
- Si le bloc du jour existe déjà, modifier ce même message pour ajouter les changements ultérieurs, même majeurs. Préserver les entrées précédentes, regrouper les correctifs par thème et condenser le bloc si nécessaire. Aucun message supplémentaire par bug, commit ou version le même jour.
- Indiquer clairement si le changement est en développement, en test ou disponible, son effet pour les joueurs et les éventuelles actions requises.
- Vérifier les publications existantes avant l’envoi pour éviter les doublons. Si Discord est inaccessible, conserver le texte à publier et signaler que l’envoi reste en attente. Ne jamais diffuser de seeds privées, de liens de téléchargement personnels ni de données de jeu.

## Principes de jeu

- **Priorité au solo.** Concevoir et tester une aventure complète, intéressante et terminable sans connexion à un multiworld.
- **Priorité au jeu sur console.** Préserver un parcours complet à la manette avec le tracker en jeu, sans dépendre d’un émulateur externe, de ses journaux ou de ses sauvegardes instantanées. Vérifier l’impact des changements sur le disque, la mémoire, l’affichage et les sauvegardes. Distinguer les essais sur chaque console des tests en émulation et préciser ce qui a réellement été joué.
- **Exploration avant collection.** Pour chaque nouveau check, préciser quelle découverte, décision de parcours ou interaction il apporte. Évaluer aussi les détours, les répétitions et le rythme de la partie. Compter pour un objectif ne suffit pas à justifier un check.
- **Qualité avant quantité.** Éviter les quotas artificiels, les récompenses systématiques à la première victoire contre chaque espèce et la multiplication des achats obligatoires. Ne pas ajouter une fonctionnalité dans le seul but de rivaliser avec un autre randomizer.
- **Donjons authentiques.** Conserver par défaut les salles, embranchements et chemins secondaires qui donnent envie d’explorer. Ouvrir les mécanismes bloqués par le scénario. Garder Compact en option. Vérifier les retours et les solutions de secours.
- **Accessibilité.** Permettre aux débutants de lancer une partie avec des préréglages clairs et aux vétérans de personnaliser leurs règles. Expliquer les effets des options et préserver la variété des stratégies de victoire.
- **Identité de FFVII.** S’inspirer de Free Enterprise et de Worlds Collide pour la liberté de parcours et les objectifs. Privilégier les événements facultatifs, les interactions entre personnages, les mythes et les rumeurs de cour d’école propres à FFVII. Les rumeurs doivent laisser au joueur le plaisir de trouver la destination exacte.
- **SekaiLink en extension.** Réserver la future intégration multiworld à SekaiLink. Préserver l’autonomie, le rythme et l’équilibre du solo. Archipelago ne fait pas partie de la feuille de route.

## Qualité du rendu final

Appliquer le même soin à tout ce que le public voit, lit, entend ou utilise. Conserver la transparence sur l’assistance par IA. Retravailler les textes génériques, les visuels incohérents et les détails qui donnent une impression de travail inachevé.

Avant de publier, vérifier les éléments modifiés dans leur contexte réel.

- **Jeu et interface PS1.** Respecter les polices, fenêtres, icônes et commandes natives de FFVII. Tester à la manette en 4:3, lire les textes les plus longs et vérifier le décor après fermeture des menus.
- **Site et tracker.** Parcourir les écrans sur mobile et ordinateur, au clavier et au pointeur. Vérifier la lisibilité, les contrastes, les états de chargement et d’erreur, ainsi que les parcours touchés par la modification.
- **Discord.** Relire les messages du point de vue d’un nouveau membre. Vérifier les accès, les liens, les rôles, l’ordre des salons et le cadrage des icônes à leur taille réelle. Garder les espaces anglais et français distincts, anglais en premier.
- **Textes et communication.** Employer une voix naturelle et précise, propre à Planet’s Echoes. Relire chaque langue séparément. Vérifier les affirmations sur les fonctionnalités et distinguer ce qui est disponible, partiel ou prévu.
- **Vidéos et visuels.** Regarder chaque export final en entier dans son format de diffusion, avec le son et les sous-titres lorsqu’ils existent. Reprendre les plans où le joueur semble bloqué, les cadrages coupés et les séquences qui donnent une fausse impression du jeu.

Corriger les défauts repérés puis vérifier à nouveau le résultat. Si une vérification reste impossible, la signaler explicitement et garder le livrable concerné en révision.
