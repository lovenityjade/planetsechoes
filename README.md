<p align="center">
  <img src="web/assets/planets-echoes.png" width="680" alt="Final Fantasy VII — Planet’s Echoes">
</p>

<p align="center">
  A PlayStation exploration randomizer by <strong>TheLovenityJade</strong><br>
  <a href="https://planetsechoes.com/">Website</a> ·
  <a href="https://discord.gg/wew3qaqPbB">Discord</a> ·
  <a href="KNOWN_ISSUES.md">Known Issues · Problèmes connus</a> ·
  <a href="tracker/README.md">Companion tracker</a>
</p>

> **AI-assisted development** — TheLovenityJade used AI to help write and test the code for the Planet’s Echoes randomizer.
>
> **Développement assisté par IA** — TheLovenityJade a utilisé l’IA pour aider à écrire et à tester le code du randomizer Planet’s Echoes.

Rediscover Final Fantasy VII like never before! Planet’s Echoes transforms the PS1 classic into an open-world randomizer. Explore freely, recruit unexpected allies, uncover legendary secrets, conquer randomized bosses, and forge your own destiny. Every seed is a new adventure. The Planet is calling. Will you answer?

## Development status

**Public alpha.** The generator verifies three North American MODE2/2352 tracks, builds one PS1 CD with its own title seal, field events, shuffled rewards and native tracker, then verifies the sectors. Both a direct NPC victory and a victory after the final boss have reached the credits in DuckStation. A successful build does not establish that every rule is implemented, balanced or beatable.

**Console play.** TheLovenityJade confirmed the game runs on her PS3 and PS Vita. PS1 and PS2 hardware tests are still pending. The in-game tracker works offline.

**[Build locally on PC](docs/offline-patch.md).** Choose **Build on this PC** in an up-to-date Chromium browser such as Chrome, Edge or Brave. Only your seed and settings are sent. Your three US BIN files stay on your computer. Firefox supports WebAssembly but lacks the direct ZIP save picker used here. Allow about 3 GB of free space. Choose **Build locally**, then **Save ZIP**. Extract the archive and open the CUE to play. There is no server download link for a local build.

**Server option**

1. [Generate a disc](https://planetsechoes.com/?lang=en) or [open the French version](https://planetsechoes.com/?lang=fr). Pick a difficulty and duration, customise your objectives or import tournament rules.
2. Choose **Generate disc**, read the terms and select your three original US PS1 BIN files in any order. Your browser loads the PS1 menu graphics and music locally. **Upload and generate** starts the transfer to the server.
3. Save the private link. If interrupted, open it within one hour of the last successful upload and reselect any missing tracks. The running bird and progress bar follow the upload, build, verification and packaging stages.
4. Download and extract the ZIP. If you use DuckStation, open the CUE file. The server deletes its three input copies before delivery. Your ZIP expires after 24 hours. **Delete now** revokes the link and removes the files immediately. Anyone with the link can download or delete the result. Never share a link, game file, memory card or BIOS in a bug report.

For self-hosting or local-only generation, see [the service guide](docs/private-service.md).

## Playing a seed

New presets use **Original** dungeons. Start at the approach, explore forks and dead ends, use ladders and choose floors from the Shinra lifts. Story switches are already open. Your seed's keys still matter, including at the mansion staircase and the sealed door in Cosmo Canyon. **Compact** shortens the routes. Old tournament files without a layout load as Compact. The layout changes the seed hash, so check the seal before using an existing save.

- Talk to the pilot and choose **Take the helm**. Fly with the directional pad and **Circle**. Press **Square** when the destination appears. On foot, walk to an arrow. When several prompts overlap, **R1** cycles through the nearby paths. **Square** uses the indicated path, **Circle** talks or collects.
- If you see **Requires Highwind**, check the item tracker. The pilot lets you fly from the start. Some routes still require the **Highwind** key item. With Progressive Vehicles, it comes after the Buggy, Tiny Bronco and submarine.
- In **Original**, take the stairs in Crew quarters to the outer deck, visit Operations for a mission briefing or see your current racer in the chocobo hold. In **Map tracker**, press **Square** aboard the ship and use the arrows to browse its cabins.
- Inside a region in **Map tracker**, press **Select** to jump to the next room with unfinished checks. Empty rooms remain available for orientation. Moving the map cursor leaves the party in place.
- Press **Triangle → Echoes** for the [in-game tracker](docs/native-tracker.md), objectives and settings. Use **Select** to see tracker squares on the large world map. Ordinary encounters start disabled by default. To use the [web companion](tracker/README.md), import the private tracking files and enable **Echoes → Web tracker** in-game for DuckStation.
- Press **Cross** to back out of a field prompt. On the bridge, walk to the **Crew quarters** arrow and press **Square**. Talk to the instructor with **Circle** for repeatable **Battle practice**, even with encounters off. The crew member offering rest restores HP and MP when inns are enabled. Regular rewards and permanent deaths apply. Practice never checks off locations or bosses and is hidden in Pacifist mode.
- To change the leader or travel with fewer members, open **Triangle → Echoes → Party** and select your party in order, then choose **Confirm**. Hidden recruits stay off the map. Ask around town for rumors.

## Development

Use an isolated Linux workspace with a C compiler and Python 3.14. Run `make setup native`, then `make test`. Build web metadata with `make web`. Chromium tests use `make test-web` after installing the browser with Playwright in the workspace. For private playthroughs and memory card reboots, see the [player disc tests](docs/field-tests.md). The extra environment switches `PE_RETAIL=1` and `PE_DUCK=1` enable private media and emulator tests respectively. Tests requiring real game data skip cleanly in a public checkout.

Use `.tmp/venv/bin/python -m psx.build --help` for the single-disc CLI and `.tmp/venv/bin/python -m psx.qualify --extended .tmp/pristine/ff7-?.bin` for the matrix of disc builds. Keep all working files under the ignored `.tmp/` directory, separate from `web/`.

## Community and credits

Created by TheLovenityJade. Inspired by [Free Enterprise](https://github.com/HungryTenor/FreeEnterprise4) and [Worlds Collide](https://github.com/ff6wc/WorldsCollide). Thanks to the FFVII reverse engineering community, [ff7tk](https://github.com/sithlord48/ff7tk) and the [FFVII technical wiki](https://ff7-mods.github.io/ff7-flat-wiki/FF7/). The fallback web fonts are [Barlow](web/assets/fonts/barlowsemicondensed-OFL.txt) and [Chakra Petch](web/assets/fonts/chakrapetch-OFL.txt) under the SIL Open Font License.

The [US PlayStation decompilation](https://github.com/2ez4gcx/ff7-ps1-decomp) helped identify the field interpreter, battle results, memory card preview and portrait routines. [Makou Reactor](https://github.com/myst6re/makoureactor) documents the field formats used to build the adventure.

Unofficial fan project. No affiliation with or endorsement by Square Enix. No original discs, BIOS, game builds or user saves are distributed here. Please keep them out of issues and pull requests.

© SQUARE ENIX  
CHARACTER DESIGN: TETSUYA NOMURA  
LOGO ILLUSTRATION: © YOSHITAKA AMANO
