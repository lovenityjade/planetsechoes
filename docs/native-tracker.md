# Tracker de la version PlayStation

## Exploration

Dans la version joueur, parler au pilote sur la passerelle donne les commandes du Highwind. Le joueur survole le monde, choisit où atterrir et rejoint les lieux à pied. Les listes de téléportation entre destinations ou salles et la collecte à distance sont réservées à la version de débogage. Garder les interactions physiques avec les coffres, objets et PNJ.

Le réglage **Donjons → Original** conserve les embranchements, les culs-de-sac, les échelles, les sauts et les ascenseurs. Les verrous liés au scénario sont ouverts. Les objets clés de la seed restent nécessaires. Avec les entrées d’origine, on peut par exemple rejoindre le sous-sol en passant par le manoir de Nibelheim. Si la clé manque, on garde la main sur place. Le mélange des entrées sépare les régions pour préserver la logique du tirage. En mode **Decoupled**, la flèche Passage peut mener à une autre région. Si une clé manque, le message indique laquelle et laisse l’équipe sur place. La sortie World map reste accessible.

Approche une flèche. Utilise R1 si plusieurs passages sont à portée, puis Carré pour prendre celui qui s’affiche. Rond sert à examiner un objet, ouvrir un coffre ou parler. Si tu es arrivé en vol, la sortie vers le monde te rend le Highwind à sa position de départ. Pour écourter les trajets, choisis **Compact** avant la génération. Les anciens fichiers sans ce choix se chargent en Compact.

En mode Original, les quartiers de l’équipage donnent sur le pont extérieur, la salle des opérations et l’écurie. L’officier des opérations rappelle les objectifs et leurs destinataires. Le chocobo de l’écurie porte la couleur du coureur choisi à la ferme. Lui parler ne valide aucun check. En mode Compact, la passerelle et les quartiers restent accessibles.

À bord, ouvre Map et appuie sur Carré pour afficher la salle actuelle. Avec Map Tracker, les flèches parcourent les cartes des salles du Highwind. Carré revient à la salle où se trouve l’équipe. Si seule la minicarte est activée, elle montre uniquement l’endroit actuel.

Sur la carte du monde, Select fait défiler les vues du jeu. Avec Map Tracker, les carrés à contour noir sont dessinés sur la grande carte uniquement. Ils partagent les coordonnées de l’atlas et laissent le curseur du joueur au premier plan. Chaque point regroupe les checks visibles de toutes les entrées qui le partagent. Un point passe au gris une fois ces checks terminés. En course avec entrées mélangées, une entrée encore inconnue ne révèle que son accès.

## Commandes actuelles

Ouvrir le menu principal avec Triangle, puis sélectionner **Echoes** sous Config. Le sous-menu donne accès au tracker, aux objectifs et à la légende. On y change les rencontres ordinaires, la sortie vers le tracker web et la composition de l’équipe lorsque les options le permettent. En vol, Triangle ramène à bord du Highwind. À pied, Triangle ouvre le menu sur la carte du monde.

Party affiche les compagnons recrutés et encore disponibles. Choisir les combattants dans l’ordre, puis Confirm. Croix retire le dernier choix. Si le leader change, le jeu recharge les modèles en conservant la position du groupe et le triangle du sol. Une prévisualisation dans le tracker reste indépendante de la composition de l’équipe.

Save utilise sa ligne habituelle. Une partie Ironman autorise la suspension depuis Echoes dans les zones où elle peut être écrite. Remember Cursor mémorise la dernière entrée de la liste. Les fenêtres de confirmation restent indépendantes.

Le menu utilise les fenêtres, la police, les commandes et les couleurs du moteur US de FFVII. Il fonctionne hors connexion.

| Commande | Effet |
| --- | --- |
| L1 et R1 | Changer d’onglet. |
| Haut et bas | Choisir un lieu, un check ou un objet. |
| Gauche et droite | Changer de page ou de salle dans le détail. |
| Rond | Ouvrir une région puis une salle. Une fois la liste des checks ouverte, marquer un check comme vu. |
| Select | Sur la carte du monde, parcourir les destinations au même point. Dans une région, passer à la prochaine salle où il reste un check. |
| Carré | Afficher l’endroit actuel depuis Map. Depuis un autre onglet, revenir à Map. |
| L2 et R2 | Réduire ou agrandir la carte autour de la sélection, de 1× à 4×. |
| Croix | Revenir en arrière. |
| Start | Reprendre immédiatement la partie. |

Dans Items et Crew, Rond simule la prise ou la perte d’un objet ou d’une recrue. La mention Sim apparaît en haut et le carré de l’entrée modifiée devient violet. L’onglet Map recalcule alors l’accessibilité. Triangle annule la simulation. Quitter le tracker oublie à la fois la simulation et les marques « vu ». Seuls les véritables ramassages et validations en jeu sont enregistrés sur la carte mémoire.

| Carré à bord noir | Signification |
| --- | --- |
| Vert | Accessible avec les objets et les personnages actuels. |
| Jaune | Une partie des checks restants est ouverte. |
| Rouge | Une condition manque. |
| Violet | Raccourci autorisé par la logique Glitch. |
| Orange | Combat. |
| Bleu | Achat. |
| Gris | Terminé. |
| Blanc | Marqué comme vu pendant cette consultation. |

Les salles de passage restent consultables, sans carré de check. Le point de position est bleu avec un centre blanc. La sélection possède un cadre blanc supplémentaire. La disponibilité d’un combat n’indique pas sa difficulté.

## Intégration

Le générateur décode la texture de la carte du monde dans le fichier WM0.TXZ du joueur et les tuiles des décors à partir des fichiers DAT et MIM. Les coordonnées du joueur et des objets sont projetées sur les images à l’aide de la caméra de la scène. Les miniatures statiques ne reproduisent pas les animations, l’éclairage dynamique ou les effets de transparence de chaque décor.

Les données de navigation excluent les personnages secrets et les emplacements désactivés. Le fichier maps.json privé contient les cartes pour le compagnon HTML. Le fichier tracker.json contient la logique et les adresses de lecture. Le disque fonctionne seul, sans ces fichiers.

Le module invité est chargé par le menu de sélection forcée d’équipe, que les nouveaux scripts de terrain ont remplacé. Le menu de formation standard et l’écran de nommage conservent leurs propres entrées. Les outils de compilation contrôlent la taille du module, le jeu d’instructions du R3000A et le nombre de secteurs par carte.

Les décors restent en mémoire vidéo quand le menu est ouvert. La première carte consultée copie les deux zones qu’elle utilise, soit les tuiles et leur palette. Les cartes suivantes réemploient une seconde zone en RAM pour les lectures du CD. La sortie par Croix ou Start restitue les deux zones avant de rendre la main au jeu. Consulter les autres menus sans ouvrir la carte ne déclenche aucune copie.

Pour mettre à jour une image antérieure à ce correctif, importer le même fichier `seed.json`, générer à nouveau le disque et démarrer avec la carte mémoire habituelle. Charger la sauvegarde du jeu via Continue. Un instantané d’émulateur peut rétablir l’ancien code et son état vidéo.
