# Web tracker guide

[English](#getting-started) · [Français](#suivre-sa-partie)

## Getting started

1. Extract the private ZIP. Open [the web tracker](https://planetsechoes.com/tracker.html?lang=en), click **Import** and choose `tracker.json` with the optional `maps.json`. Compare the hash with the title screen.
2. Click a numbered square to browse checks. Toggle an item or a recruit to try another route. **Reset simulation** restores the last actual reading. The tracker does not write to your game.
3. For live updates, open the matching CUE in DuckStation. Enable BIOS TTY logging and file logging at Info level. The profile settings are `TTYLogging = true` under `[BIOS]`, plus `LogToFile = true` and `LogLevel = Info` under `[Logging]`.
4. On foot, turn on **Triangle → Echoes → Web tracker** and close the menu. Choose **Connect emulator → Follow a local log** in the browser and select DuckStation’s active log file.
5. Click **Here** and change rooms. Readings pause during menus, battles and movies. If **Last reading** persists, check the hash and the selected log.

## Local bridge

If the live file picker is unavailable, download this repository and run the following command from its root with Python 3.10 or later. Replace the example path with your DuckStation log.

```sh
python3 tracker/bridge.py --log "/path/to/duckstation.log"
```

Open [the local tracker](http://127.0.0.1:17877/ff7pe/tracker.html?lang=en), import the same files, then select **Connect emulator → Local companion**. Stop the bridge with Ctrl+C. For BizHawk, load `tracker/echoes.lua` in **Tools → Lua Console** and run `python3 tracker/bridge.py` to read `tracker/live.log`. The Lua path has only been tested with simulated APIs.

For a one-time update, select **Read a saved log** or **Read a memory card** with a raw 128 KiB PS1 card. Keep logs, saves, maps, seed files and private links out of public reports.

# Suivre sa partie

Le [tracker intégré au disque](../docs/native-tracker.md) se lance à pied depuis **Triangle → Echoes → Map tracker**, y compris hors connexion. Le [compagnon HTML](https://planetsechoes.com/tracker.html?lang=fr) propose aussi une vue côte à côte pour l’ordinateur. Le jeu ne dépend d’aucun serveur après génération.

## Fichiers personnels

Après extraction du ZIP privé, utilise **Importer** pour ouvrir `tracker.json` et `maps.json`. Ce dernier est facultatif. Il contient les images et marqueurs tirés des disques du joueur. La liste interactive reste disponible sans image. Seules les options de la seed s’affichent. Aucun emplacement secret des Turks ou de Sephiroth ne figure dans les données de navigation.

Les carrés utilisent les mêmes couleurs que le menu du jeu. Un chiffre dans un coin signale plusieurs points superposés. Clique pour afficher les destinations ou les checks correspondants. Une fois dans la salle, **Vu** marque un repérage. Clique sur la ligne du check pour le simuler. Clique sur un objet ou une recrue pour tester son effet sur les accès. **Annuler la simulation** revient au dernier état réel reçu. Le zoom va de 1× à 4×. **Ici** suit la salle actuellement visitée.

Les salles de passage continuent d’apparaître dans la liste, sans carré. Le compteur indique les checks faits et le total pour la sélection en cours. **Prochaine salle à faire** passe à la prochaine salle de cette région qui contient un check visible et inachevé. Le bouton respecte ta recherche et tes filtres. Cette navigation ne déplace jamais le groupe.

## DuckStation en direct

1. Dans les paramètres de DuckStation, autorise les messages TTY du BIOS et le journal sur fichier, au niveau Info. Les réglages correspondants du profil sont `[BIOS] TTYLogging = true`, `[Logging] LogToFile = true` et `[Logging] LogLevel = Info`.
2. Dans une zone de Planet’s Echoes, ouvre **Triangle → Echoes** et active **Web tracker**. Cette option est désactivée au départ. Sur console, laisse-la désactivée et utilise le tracker intégré.
3. Ouvre le compagnon, importe les fichiers de ta seed puis choisis **Relier l’émulateur → Suivre un journal local** dans un navigateur compatible. Sélectionne le journal DuckStation. La lecture s’effectue sur ton ordinateur. Le bouton **Ici** suit la progression.
4. Ferme les menus en jeu pour reprendre les relevés. Les combats et les cinématiques suspendent les mises à jour. Une longue pause signale « Dernier relevé ». Le chargement d’une sauvegarde précédente peut retirer des checks dans la vue réelle.

La [sortie de la console PlayStation](https://psx-spx.consoledev.net/kernelbios/#bios-tty-console-std_io) passe par la fonction du BIOS `A0(3E)`. [DuckStation](https://github.com/stenzek/duckstation/blob/master/src/core/cpu_core.cpp) connaît cette sortie. Le [serveur IPC historique a été retiré](https://github.com/stenzek/duckstation/commit/19698559). La passerelle ne demande aucune commande de débogage, aucun accès au processus de l’émulateur et aucune écriture de RAM.

## Passerelle facultative et BizHawk

Si le navigateur ne sait pas suivre un journal local, exécute depuis la racine du dépôt, avec Python 3.10 ou ultérieur, la commande suivante en indiquant le chemin de ton journal.

```sh
python3 tracker/bridge.py --log "/chemin/vers/duckstation.log"
```

Avec BizHawk, charge la partie US modifiée dans le cœur PSX et ouvre `tracker/echoes.lua` dans Tools → Lua Console. Le script produit un fichier local `tracker/live.log`. La commande `python3 tracker/bridge.py` l’utilise par défaut. Ouvre [la vue locale](http://127.0.0.1:17877/ff7pe/tracker.html), importe les fichiers de partie, puis sélectionne **Relier l’émulateur → Compagnon local**. Arrête la passerelle avec Ctrl+C après utilisation.

Les deux lecteurs suivent cinq plages connues du jeu. Une trame valide contient 195 octets, un identifiant de seed et une somme de contrôle. Le pont local ne sert que l’interface, la dernière trame valide et sa date. L’interface vérifie le hash avant tout changement. La compatibilité de la partie Lua est testée avec une simulation des API BizHawk. Elle reste à confirmer dans BizHawk lui-même.

## Hors ligne

**Lire une carte mémoire** accepte une image brute de carte PS1 de 128 Kio. Seuls les blocs actifs portant le hash de la seed sont proposés. **Lire un relevé enregistré** importe la dernière trame complète du journal. Ces deux actions produisent un relevé ponctuel. Elles ne modifient jamais le fichier.

Le journal, la carte, les images et les fichiers de seed sont privés. N’envoie aucun de ces fichiers dans une issue publique.
