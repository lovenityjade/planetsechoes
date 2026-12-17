# Planet’s Echoes · Deux trackers

Le tracker natif est destiné au menu PS1 et doit fonctionner hors ligne. Le compagnon HTML facultatif sert de deuxième écran, notamment pour le streaming. Il n’envoie rien au site du randomizer.

## Essayer le compagnon avec BizHawk

1. Place ce dossier sur le PC qui exécute BizHawk, dans un emplacement accessible en écriture. Depuis la racine du projet, lance `python3 tracker/bridge.py` avec Python 3.10 ou plus récent.
2. Ouvre [le compagnon](http://127.0.0.1:17877/) dans un navigateur récent. Le mode simulation est disponible immédiatement.
3. Charge une partie de FFVII PS1 NTSC-U dans BizHawk. Dans Tools → Lua Console, ouvre le fichier `echoes.lua` situé à côté de `bridge.py`. Utilise une seule instance par dossier.
4. Vérifie l'équipe active et le chemin du fichier live.json indiqué dans la console. La version du jeu n'est pas détectée automatiquement. Ferme le script avant de changer de jeu.
5. Pour tester une collecte, clique sur **Simuler des changements**. Le compagnon conserve une copie figée et continue de recevoir les observations en arrière-plan. Quitter la simulation réaffiche la dernière observation.
6. Arrête le script et la passerelle (Ctrl+C) après utilisation. Le dernier relevé reste dans live.json et peut être supprimé. Il contient les octets de l’équipe et des indicateurs de collecte.

Le script lit uniquement la RAM. Un relevé a lieu toutes les 30 images. Après quatre secondes de silence, la dernière observation affichée est signalée comme périmée. Le service HTTP écoute seulement sur 127.0.0.1. Aucune ROM, sauvegarde ou connexion à un serveur distant n'est requise pour simuler.

## État technique

Le profil américain est expérimental, à valider dans BizHawk avec FFVII. Seuls 21 objets clés, 8 trésors et les trois places de l'équipe active sont lus. Les indicateurs reflètent l'état en mémoire, y compris après chargement d'une sauvegarde. Ils ne représentent pas un historique permanent. Les adresses des nouvelles données de seed, des boss et objectifs restent à définir avec le patch. DuckStation n'a pas encore de connecteur.

La passerelle génère echoes.lua et flags.h depuis le même catalogue. Modifier reader.lua.in et bridge.py pour faire évoluer le profil. native.c produit le masque de collecte et la simulation sans écrire dans la sauvegarde. Le menu natif et son intégration au disque restent à réaliser. Le jeu ne dépendra ni de Lua ni de Python.

Sources locales sous references/sources
- ff7-ps1-decomp/src/itemmenu/text.c, tableau D_8009D2C8.
- ff7tk/src/data/FF7Save_Types.h, équipe à 0x04F8 et objets à 0x0BE4, soit une base de savemap en RAM principale à 0x9C6E4.
- ff7-flat-wiki/docs/FF7/Savemap.md et ff7tk/src/data/FF7FieldItemList.h pour les bits individuels.

Tests Linux avec GCC et liblua 5.4 depuis la racine du projet

```sh
TMPDIR="$PWD/.tmp" python3 -B tracker/test_tracker.py
```

Les tests exécutent le script Lua sur une mémoire simulée et comparent séparément les 29 indicateurs Python et C. Ils ne remplacent pas un test en jeu.
