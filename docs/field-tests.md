# Playable disc tests

These private tests boot the generated CUE using a North American PS1 BIOS. The test driver chooses buttons using the seed, the original walkmesh and read-only game state. The player must reach actual entrances, face each actor, collect rewards, and report to the correct NPC. The driver can lose a fight. A successful build or solver result alone cannot produce a passing gameplay result.

The browser and HTTP integration tests use loopback servers with private work directories. On a machine with a restricted CPU budget, set `PE_BUILD_TIMEOUT` in seconds for both real three-disc tests and `PE_WEB_TIMEOUT` for ordinary browser actions. The defaults are 180 and 7 seconds respectively. Neither variable changes the public service timeouts.

## Preparation

Keep the three personal tracks under `.tmp/pristine/ff7-1.bin` through `ff7-3.bin`. Provide a personal BIOS at `.tmp/duck/scph5501.bin` or set `PS1_BIOS`. Use the project virtual environment. For PCSX-ReARMed, place the corresponding libretro C header at `.tmp/libretro/libretro.h` and set `PE_CORE` to the installed software core. DuckStation uses `DUCKSTATION` or `.tmp/duck/DuckStation.AppImage`, Xvfb and a fresh profile. Each run needs a new name. Disc data, screenshots, logs, BIOS files and cards stay private.

```sh
make setup native probe
export PATH="$PWD/.tmp/venv/bin:$PATH" PYTHONPATH=.
export TMPDIR="$PWD/.tmp" XDG_CACHE_HOME="$PWD/.tmp/cache"
export PE_CORE="$HOME/.config/retroarch/cores/pcsx_rearmed_libretro.so"
python tests/trials.py run 10 heart all
python tests/duck_walk.py .tmp/trial/run10 sprint-01 --witness
python tests/reboot.py .tmp/trial/run10 card-01
python tests/menu_roundtrip.py .tmp/trial/run10 menu-01 --visit kalm
python tests/traverse.py .tmp/trial/runheart crater-01 --witness --train 88 --summon
python tests/traverse.py .tmp/trial/runall completion-01
```

`tests/trials.py` creates a new folder for each requested case. Two-digit cases use the difficulty index from 0 to 4 followed by the length index from 0 to 3, in website order. The `presets` argument builds all twenty fixed examples and takes about 17 GB of local storage. The `heart` and `all` cases are deliberately accelerated functional tests with high starting levels and reduced enemy HP. They test the exclusive Heart of the Crater and all 24 compatible objectives respectively.

## Playing every preset

```sh
python -u tests/preset_runs.py league
python -u tests/preset_runs.py replay 00 10 --existing league
```

The first command builds and plays all twenty examples, one disc at a time, beginning with the five Sprints. With case numbers it only plays the requested combinations. The second command boots the first two Sprints from the previous batch in new profiles. Keep about 20 GB free for a fresh batch, plus room for captures. Each case logs controller events to `.tmp/logs/<prefix><case>.out` and emulator errors to the adjacent `.err` file.

The runner checks the configuration, sector count, CUE and SHA-256 of the track before booting. It prints a JSON result for each case. A pass requires a clean exit, one fresh start, the right seal, distinct pickups and NPC approvals, a verified credits result with matching counters and the return to the bridge. Read the training count along with the timer. The controller uses normal crew practice and may lose battles. The runner keeps testing the other cases after a failure and exits with a failure status if any case failed.

## Starting away from the Highwind

```sh
python -u tests/landings.py origins
python -u tests/landings.py selected kalm random-original random-compact
```

The full batch starts New Game in each of the 41 regions using the same settings as `psx.qualify --landings`. Each fixed case includes the keys needed for its starting area. Two additional cases randomize the leader and starting region with Decoupled entrances, once in each layout. The second command limits the batch to three cases. Use an unused profile prefix and optionally supply `--seed`.

The controller verifies the starting room and party, walks out to the world map, boards the Highwind, talks to the pilot and flies back. After entering the original room again it uses Rescue. The same party must reach the bridge with one region visited, zero checks and zero objective approvals. The test builds and removes one temporary disc at a time under `.tmp`. Compare the printed SHA-256 values with the corresponding disc qualification run. Logs and isolated profiles with captures remain available for inspection.

## Dungeon traversal

Build an Original layout with all region keys in the initial inventory, then run the pad survey. The `00` preset has locked doors for the refusal test.

```sh
python tests/trials.py paths explore 00 compact
python tests/overland.py .tmp/trial/pathsexplore ship --ship
python tests/duck_walk.py .tmp/trial/pathsexplore ship-duck --ship --speed 1.5
python tests/survey.py .tmp/trial/pathsexplore walk
python tests/overland.py .tmp/trial/pathsexplore cabinmaps --ship --menus
python tests/survey.py .tmp/trial/pathsexplore mapcheck --quick --menus
python tests/overland.py .tmp/trial/paths00 locked --refused nibel,cosmo,market,snow
python tests/trials.py alt returns shortreturns
python tests/overland.py .tmp/trial/altreturns long-way --returns
python tests/overland.py .tmp/trial/altshortreturns short-way --returns
python tests/reboot.py .tmp/trial/pathsexplore cave --recover crater.chest.748 crater.chest.767
```

The ship test walks from the bridge to the crew quarters and through each active cabin, checks the Operations briefing and chocobo dialogue where present, and returns to the bridge without earning a check. The VRAM test also opens all of these maps from the bridge. Each must load a distinct texture, and Square must restore the current cabin.

The survey boots the game separately for each region and stores a log under `.tmp/logs`. It verifies the floor at both ends of passages, walks to visible actors, tries the lift panels and returns to the world. It visits optional paths in both directions. The interaction count means the player reached talking distance and faced the actor. Use a full playthrough to test reward collection and events. Supply a list of region IDs after the profile for a narrower run. `--quick` skips the exhaustive side paths.

To exercise different field models, build `leader0` through `leader8` in the same way as `explore`. The cases for Tifa and Aerith enable their alternate outfits. Start the survey at Fort Condor to test all twelve ladder directions with the leader selected by the seed. A full prison survey also checks the moving trolley and the jumps across the wagons.

With `--menus`, the PCSX driver opens the native tracker at each first visit. It compares both the world page and the current field page with their nine sectors on the player CD. It zooms, exits with Start in even-numbered rooms or Cross in odd ones, and compares all 18,432 bytes of the two borrowed VRAM rectangles against the state before Triangle. A change of room, position, check count or input lock also fails the test. Use the standard cursor and enable Map Tracker and Minimap. This read-only test locates VRAM by matching the full world map upload in a transient core snapshot. It never restores a state.

With `--returns`, the controller visits every initially accessible Decoupled entrance with a separate Passage exit. For an unlocked passage, it verifies the destination room, walks to its exit and returns to the world. A locked passage must keep the player on the exact same spot without increasing the visit count. The test requires at least one passage of each kind.

With `--recover`, the controller collects the specified untrapped checks, cancels Rescue and checks the exact player position. It then accepts Rescue and compares the check bits, shards, inventory, equipment, gil and active party before and after the return to the bridge. A second emulator boots from the resulting memory card, selects Continue and walks back to each pickup to verify that it cannot be collected twice. Use a start on the Highwind with Auto Save on and Remember Cursor off.

The refusal test presses Square at an inter-area gate, dismisses the missing-key message, checks the player's unchanged position and walks out. The separate field script audit removes all inter-area doors before verifying local connectivity in both directions. A direct flight or Rescue cannot hide a missing return route.

Run `PE_RETAIL=1 python -m pytest tests/test_retail.py::test_original_field_gateways` to compare Original with the gateway tables on the US disc. This catches the loss of an optional branch even if every room is still reachable. It counts directed links between fields, combines duplicate versions of the Nibelheim square and Mideel, and checks that each retained connection works in both directions in the routing graph. Three transitions lead to non-walkable views. The wall now leads directly to the Shinra tower, and the raid starts on its first walkable screen. The comparison excludes event scripts and world-map landings.

## Interpreting a run

- `tests/menu_roundtrip.py` compares DuckStation's resident VRAM before and after Triangle, the world atlas, the local map, zoom, Back and Start. It excludes only the two live framebuffers. It also verifies that the world and local artwork actually reached the GPU. Use a new profile each time. Add `--renderer Vulkan` for a hardware-renderer check.

- `--witness` follows the generator's proposed path with physical movement. Optional minigames are skipped. Race mode intentionally has no private route.
- `--train N` first collects available equipment and recruits, then plays ordinary battles in the crew quarters until the leader reaches level N. It never edits levels or inventory. This can take hundreds of battles. It is a stress test, so its in-game timer cannot predict a human finish time.
- `--summon` seeks actual materia in the seed and uses the retail Materia menu before challenging difficult opponents. The controller only covers a subset of possible combat strategies.
- `--paired knights` equips W-Summon, Final Attack, Phoenix and Magic Plus alongside Knights of Round. `--paired ultima` uses Master Magic, W-Magic and two Mime users. Both strategies require a prepared three-member party with suitable weapon slots and the corresponding materia. Use one of them with `--witness --card <private-card>` in a new profile instead of `--summon`. The driver presses the normal controller buttons and checks the command menu, target cursor and enemy HP before choosing another action.
- Without `--witness`, the driver attempts every enabled check in the full qualification case. A `--limit` stop is partial and does not count as a win.
- A complete run requires the game's victory and credits flags, the correct number of approvals, matching check bits and final percentage. Test output includes the seed seal, team, counters and in-game time. DuckStation's frame counts are estimates. Its F1 snapshots supply read-only observations and are never restored by the walking driver.
- `tests/reboot.py` uses two independent emulator processes and checks the memory card after hearing one rumor, equipping materia, switching Auto Save off and on, and practicing aboard the Highwind. To restart a private playthrough from its most recent file 15, pass `--witness --card .tmp/retro/PROFILE/save/card.mcd` to `tests/traverse.py` in a fresh profile. Only the complete raw memory card is passed to the frontend before boot. The game loads it through Continue.

These runs used an emulator. Separately, TheLovenityJade confirmed the game runs on her PS3 and PS Vita. PS1 and PS2 hardware tests are still pending. The console report does not establish a full playthrough. For each console, record the model, launch method, build and seed hash. Check cold boot, field transitions, menu and tracker rendering, battle return, saving and reloading after a restart. Record the ending separately when reached.

## Beginner balance

All four Beginner presets keep Instant materia, three starting characters at level 16 and unrestricted equipment. The level setting is Hybrid with an adjustment of +5. Average the active team's levels, round down, then average that value with the encounter's reference level, round up and add five. Boss HP uses 100% of the hybrid HP calculation. The level rule also applies to regular enemies, which keep their 55% HP multiplier. Imported tournament rules keep their explicit values.

On PCSX-ReARMed, a level 17 team with the same three members and initial equipment opened the following fights with Ice 3 in Compact. These were separate controlled runs at level 17 to reproduce a player report. The table shows the first enemy's remaining HP after the spell, including any earlier self-damage.

| Encounter | Previous preset | Revised preset | New starting HP |
| --- | ---: | ---: | ---: |
| Guard Scorpion | 0 | 1,418 | 2,045 |
| Air Buster | 0 | 1,619 | 2,245 |
| Aps | 0 | 1,417 | 2,545 |
| CMD. Grand Horn | 0 | 1,472 | 2,645 |
| Jenova BIRTH | 1,160 | 2,817 | 3,645 |

Stronger weapons, elemental weaknesses and spell combinations can still finish a battle in one hit. There is no minimum turn count.

### Repeating the test in Original

```sh
python tests/trials.py sample ice
python tests/ice.py .tmp/trial/sampleice opening
```

The test uses `Highwind 74` (seal `6866C258`), a Beginner Sprint with the starting level changed to 17. Each formation gets a fresh boot with Cloud, Tifa and Vincent. The controller walks to the boss, selects Ice 3 from the Magic menu and verifies the 52 MP cost. It waits for the first loss of party HP after casting without queuing a second attack. Pass `--battle 288` and a new profile name to repeat just Fort Condor.

| Encounter | Level | Max HP | Just before Ice 3 | After Ice 3 | Next party HP loss |
| --- | ---: | ---: | ---: | ---: | --- |
| CMD. Grand Horn | 23 | 2,645 | 2,645 | 1,484 | Tifa 191 |
| Guard Scorpion | 20 | 2,045 | 2,045 | 1,407 | Cloud 59 |
| Air Buster | 21 | 2,245 | 2,245 | 1,615 | Cloud 113 |
| Aps | 23 | 2,545 | 2,204 | 1,397 | Cloud 84, Tifa 85, Vincent 76 |
| Jenova BIRTH | 26 | 3,645 | 3,645 | 2,807 | Cloud 182, Tifa 179 |

The HP losses are observations from one run. Attack choice, target and damage can vary. The regression checks the difficulty, starting boss HP, survival of the opening spell and a subsequent hit on the party.
