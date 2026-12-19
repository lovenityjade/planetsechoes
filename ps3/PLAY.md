# Planet’s Echoes · PS3 private preview

[Français](#français) · [Test results](VALIDATION.md) · [Known issues](../KNOWN_ISSUES.md)

## English

**Private test only.** A physical PS3 stopped responding while entering Grunt practice. Avoid this encounter until the issue is resolved. Keep a separate backup of your saves.

### Before your first seed

This private preview requires a PS3 that already supports homebrew packages and local PS1 disc images. It was tested with webMAN MOD. Compatibility with an unmodified PS3 has not been established. Install only the project’s verified package. Keep the three original US PS1 **MODE2/2352 BIN** tracks directly in `/dev_hdd0/PSXISO/`, one per disc. Keep the originals and at least 1 GB of free space. Set the console clock correctly and connect to the internet.

The console sends the seed name and settings over HTTPS to generate a small recipe. The three discs stay on your console. The server can see your connection information. Once installed and set up, you can use the controller for every new seed.

### Reusing the discs

Leave about 2 GB free for the first build. It checks each original by CRC32 and SHA-256 and keeps one private merged base (about 841 MB) in `/dev_hdd0/PECHOES/base-v1/`. With room for only the output and temporary files, the app can still build without storing a base.

Keep the three original BINs in PSXISO. Later builds check their names, sizes and modification times, then verify the saved base by SHA-256 while copying it to a new working file. A missing disc stops the build. Changed metadata or a damaged base triggers full verification and a fresh merge. To force a full check, close the app and remove only the dedicated `base-v1` cache folder. Keep the cache private. It contains game data.

### Build and play

1. Open **Planet’s Echoes** under Game. Use Cross to select and Circle to go back. Choose **Presets**, then difficulty and length. Apply the preset before customizing it.
   The footer changes with the selection. L1 and R1 move seven rows on long lists. In the text editor, Square removes the highlighted character and everything after it. On large value lists, Square and Triangle jump backward and forward by 100 choices. The values wrap at the ends.
   On **Starting gil**, press Start to enter an exact amount. Up and Down select a digit. Left and Right change it. Cross confirms and Circle cancels. On the corresponding Mystery Seed list, Start finds a row without changing its weight.
2. Choose **Game rules → Victory**. For example, select three objectives and require two reports. Complete any two and speak to the corresponding NPC for each. With **Victory**, the second report ends the game. With **Black Materia**, the second report unlocks the final battle. **Heart of the Crater** is a separate objective with the Black Materia shuffled into the world.
3. Choose **Seed name** to edit. On the home screen Square rolls another number. Press Start and choose an empty slot to save the current seed and its settings. There are 32 slots. Keep tournament files private. Race Mode masks the name on the home screen. **Show and edit** reveals it. When applying a preset during a race, **Keep Race Mode** applies the preset with spoilers disabled. Leaving Race Mode requires a separate confirmation and makes the name visible.
4. Select **Discs → Create disc**. Let the console finish. Circle requests cancellation at the next checkpoint. When the app reports success, note the eight-character code. **Discs → Check a disc** selects your latest successful build for this session, checks its CUE and displays its local BIN checksum offline. The console keeps the code and checksum in `/dev_hdd0/PECHOES/compile.log` until the next launch. Keep this log private during races. In preview 04p you can change the seed and build again in the same session. If you see **Low memory**, save your settings and reopen the app. Your local base stays on the console. In 04o, reopen the app after each build.
5. Exit the app. Refresh your PS1 game list if needed. Mount `Planets-Echoes-XXXXXXXX.bin` in your PS1 loader, keeping the CUE beside it. Start the PlayStation disc and match the code on the title screen. In the US game, **Circle confirms** and **Cross cancels**.
6. Assign a PS1 internal memory card to **Slot 1**. Leave one block free. **Auto Save** uses file 15 at safe stops. After picking up an item, return to the Highwind and wait for the write to finish before quitting. Use **Triangle → Echoes → Rescue** if you get stuck.

### If something goes wrong

- **Request failed** — Check the date, time and network. Try again with the saved settings.
- **Original disc check failed** — Check all three US tracks. Renaming another format to BIN will not convert it.
- **Interrupted build** — Reload the same saved seed and choose Create disc again. Partial work may need rebuilding. The app keeps existing outputs. Never delete an original or a save to retry.
- **Auto Save paused** — Verify the small 1 beside the internal card name. Turn Auto Save back on in Echoes, then return to the Highwind. Back up your saves before changing cards.

[Report a problem](https://github.com/lovenityjade/planetsechoes/issues/new?template=bug_report.yml) with the package version, screen, error message and steps. Never attach discs, saves or private tournament settings.

## Français

**Test privé uniquement.** Une PS3 a cessé de répondre au lancement du combat d’entraînement contre Grunt. Évite cette rencontre en attendant la correction. Garde une copie de tes sauvegardes à part.

### Avant ta première partie

Cette version privée nécessite une PS3 déjà configurée pour les applications maison et les images de disques PS1. Les essais ont été faits avec webMAN MOD. La compatibilité avec une PS3 sans modification reste à vérifier. Installe seulement le paquet vérifié du projet. Garde les trois **BIN américains MODE2/2352** directement dans `/dev_hdd0/PSXISO/`, un par disque. Conserve les originaux et au moins 1 Go d’espace libre. Vérifie la date, l’heure et la connexion Internet de la console.

La console envoie le nom de la seed et ses réglages par HTTPS. Le serveur voit aussi les informations de connexion et renvoie une petite recette. Les trois disques restent sur ta PS3. Une fois l’installation terminée, tu peux créer tes parties à la manette.

### Réutiliser les disques

Prévois environ 2 Go libres pour la première création. La console vérifie le CRC32 et le SHA-256 des trois originaux et garde une seule base fusionnée (environ 841 Mo) dans `/dev_hdd0/PECHOES/base-v1/`. Si tu as seulement assez de place pour le disque final et les fichiers temporaires, la création reste possible sans conserver de base.

Laisse les trois BIN dans PSXISO. Pour les prochaines seeds, la console vérifie leurs noms, tailles et dates de modification. Elle vérifie le SHA-256 de la base en la copiant dans un nouveau fichier de travail. Un CD manquant bloque la création. Un changement détecté ou une base endommagée déclenche la vérification complète et une nouvelle fusion. Pour forcer cette vérification, ferme l’application et supprime uniquement le dossier de cache `base-v1`. Ne partage jamais ce dossier, il contient des données du jeu.

### Créer une partie et jouer

1. Ouvre **Planet’s Echoes** dans Jeu. Appuie sur Croix pour choisir et sur Rond pour revenir. Sélectionne **Language** pour passer au français. Dans **Préréglages**, choisis la difficulté et la durée. Applique le préréglage avant de personnaliser les règles.
   Les boutons affichés dépendent de la sélection. L1 et R1 déplacent le curseur de sept lignes dans les longues listes. Dans un nom, Carré efface le caractère sélectionné et tout ce qui suit. Sur les grandes plages de valeurs, Carré recule de 100 choix et Triangle avance de 100 choix. La liste revient au début après la dernière valeur.
   Sur **Gils de départ**, appuie sur Start pour entrer un montant précis. Haut et Bas sélectionnent un chiffre. Gauche et Droite le modifient. Croix confirme et Rond annule. Dans la liste des poids de la seed mystère, Start permet de retrouver un montant sans modifier son poids.
2. Ouvre **Règles du jeu → Victoire**. Par exemple, active trois objectifs et demande deux validations. Accomplis deux objectifs au choix et parle à chaque PNJ concerné. Avec **Victoire**, le deuxième PNJ termine la partie. Avec **Matéria noire**, il te donne accès au combat final. **Au cœur du Cratère** se joue seul. Trouve la Matéria noire cachée dans le monde, puis parle au chef d’expédition et affronte Sephiroth.
3. Modifie le **Nom de la seed** ou appuie sur Carré à l’accueil pour tirer un numéro. Appuie sur Start et choisis une case libre parmi les 32 disponibles pour enregistrer la seed et ses règles. Garde les fichiers de tournoi privés. Le mode course masque le nom à l’accueil. **Afficher et modifier** le révèle. Pendant une course, **Garder le mode course** applique le préréglage en laissant les révélations désactivées. Quitter le mode course exige une confirmation et rend le nom visible.
4. Choisis **Disques → Créer le disque**. Laisse la console terminer. Rond demande l’annulation au prochain point de contrôle. Note le code à huit caractères affiché à la fin. **Disques → Vérifier un disque** présélectionne le dernier disque créé dans cette session, vérifie son CUE et affiche l’empreinte du BIN hors ligne. La console conserve le code et l’empreinte dans `/dev_hdd0/PECHOES/compile.log` jusqu’au prochain lancement. Garde ce journal privé pendant les courses. Dans la version 04p, tu peux changer de seed et créer un autre disque dans la même session. Si tu vois **Mémoire faible**, sauvegarde tes réglages et relance l’application. La base locale reste sur la console. En 04o, relance l’application après chaque création.
5. Quitte l’application. Actualise ta liste de jeux PS1 au besoin. Monte `Planets-Echoes-XXXXXXXX.bin` avec ton lanceur PS1 et garde le CUE à côté. Lance le disque PlayStation et vérifie le code à l’écran titre. Dans le jeu américain, **Rond confirme** et **Croix annule**.
6. Assigne une carte mémoire interne PS1 au **port 1**. Laisse un bloc libre. **Auto Save** utilise le fichier 15 aux arrêts sûrs. Après une collecte, reviens au Highwind et attends la fin de l’écriture avant de quitter. Si tu es coincé, utilise **Triangle → Echoes → Rescue**.

### En cas de problème

- **Échec de la demande** — Vérifie la date, l’heure et la connexion. Réessaie avec les réglages enregistrés.
- **Échec du contrôle des originaux** — Vérifie les trois disques américains. Renommer un fichier en BIN ne le convertit pas.
- **Création interrompue** — Recharge la même seed et relance la création. L’application peut devoir refaire une partie du travail. Elle conserve les disques terminés. Garde tes originaux et tes sauvegardes.
- **Auto Save paused** — Vérifie la présence du petit 1 à côté du nom de la carte. Réactive Auto Save dans Echoes et reviens au Highwind. Copie tes sauvegardes avant de changer de carte.

[Signale un problème](https://github.com/lovenityjade/planetsechoes/issues/new?template=bug_report.yml) avec la version du paquet, l’écran, le message et les étapes à reproduire. Ne joins jamais de disque, de sauvegarde ou de réglages de tournoi privés.
