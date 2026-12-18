# PECH00003 private validation · 2026-12-18

**Status: development preview.** No public PS3 release. This report covers the package built from the application code in `470d53b`. The package SHA-256 is `ebf27d3ad0f9cbd749073a2960a32d01fdc2ddc77ceccd685526b15e823028d7`. The project uses AI-assisted development. Tests below distinguish the app, the PPU test harness, a Linux build matching the browser libraries and the PS1 game itself.

## Confirmed

| Environment | Evidence | Scope |
|---|---|---|
| Host editor | Every field and 25 goals, 20 difficulty/duration pairs selected through menu actions | The saved PE2 configuration and recomputed receipt match the corresponding web preset. Tests use a simulated input sequence. |
| PPU probe in RPCS3 4.93 | 22 matching receipt hashes | Includes ordered placement commitments, all 20 preset recipes, a reference and a race. |
| PPU editing probe | FDF8DACF | Base merge and editing in separate jobs. Both final files compared byte for byte. |
| PPU online probe | 8E6A9DD5 | HTTPS, three source checks, merge, edit, sector scan and final publication in one job. Both files compared byte for byte. Details in [README](README.md). |
| Developer SELF in RPCS3 | EAC3C4EF | Used controller input to configure Easy / Sprint, switched to French and generated the track. Repeating the build reported an existing output. Both published files subsequently matched the Linux browser reference byte for byte. BIN SHA-256 `14e6dae914c61f65ac122998e30592fad90263985a7fa53a2451664874cd3bdd`. |
| Installed PKG in RPCS3 | PECH00003 | Removed external QA libraries and test certificates from the emulated console. Launched the installed package, requested a seed, cancelled verification and checked for leftover work or output. |
| Physical PS3 | PECH00003 | Uploaded the package over the private LAN and verified SHA-256 on readback. Captured installation, XMB launch, English first screen, Beginner / Sprint, save, roll, reload, French switch and start of local construction. Used webMAN virtual pad input and an XR1 Lite capture card. |
| Linux browser-matched reference | A5412E88 | 357566 sectors, 264 checks, 593 fields, SHA-256 `02fcbef27a996076ab015f0fc48ca229b218058e2bef2e241605e453d5dc0b12`. |
| DuckStation | A5412E88 reference | Confirmed title seal, New Game, Highwind flight, landing at Kalm and a pickup in field 335. |
| PCSX-ReARMed | A5412E88 reference | Two pickups at Kalm, Rescue and a cold restart retained both check bits and player state. A separate run collected six shards, reported to Bugenhagen, completed the credits and returned to the bridge at 8/264 checks (3.03%). |

The console generated the seed name for the hardware run. The Linux reference used the same public test number and preset independently. Source tracks, snapshots, saves, PKGs and generated game images stay out of the repository.

## Diagnostic revision 03b

The first hardware attempt stopped during map production after reaching 56%. The error screen wrongly suggested a source issue despite a successful original-track check. No incomplete output was published and no staging directory remained. The revised app reports stage transitions and code locations for failures, releases serialized event sections before room packing, and reports room progress separately.

The diagnostic PKG reused the previous EBOOT and replaced four Python modules. Its SHA-256 is `ff75a84f8b79e257edc595b6a91bccdaa2e6475b54e8b1870a2d189125b7319a`. Verified the package by readback before installation and each replaced script after installation. A second controller run with the updated modules under RPCS3 loaded the same A5412E88 configuration, completed, and matched the reference BIN and CUE via `cmp`. Firmware installation tests and a developer SELF run are distinct.

The physical console reloaded the saved Beginner / Sprint configuration, verified all three tracks, packed the rooms, rendered the atlas and published A5412E88 in about 15 minutes. The BIN was 840995232 bytes, the CUE 86 bytes. The isolated work directory was gone after publication. The previous failure did not recur. The precise root cause of the first failure remains unknown.

### Offline verification revision 03c

The next private package added read-only verification of existing discs. PKG SHA-256 `62df3a8857c87c5e2b5723a2048f668dee1d8d97611f49148f3496ba19fe9a39`. The application validates the full CUE and displays the BIN hash locally. A wrong CUE or malformed identifier is rejected. The PS3-supplied originals and generated disc were never sent to the service.

On the physical console, 03c checked the disc made by 03b. The CUE passed exact comparison and all 64 SHA-256 digits matched the Linux reference above. The PS3 mounted the BIN, displayed the A5412E88 title seal and accepted New Game and Skip. The pilot enabled world flight. Landing at Kalm and collecting an X-Potion advanced the in-game tracker to 1/264.

With no internal card assigned the game paused Auto Save and allowed play to continue. Rescue returned the party to the Highwind. After assigning the existing PS1 card to slot 1 and retrying through Echoes, the game wrote file 15 into a free block. The existing occupied block retained its original digest. After PS3 Reset Game, Continue selected file 15 on card 1. Loading it returned to the Highwind with A5412E88, 1/264 checks and Auto Save on. This was a game restart, not a power cycle. The 03c staging tree contained 440 files including the runtime, application, licenses, UI resources and certificate bundle. No disc image or memory card was staged.

### Regression runs on Gaming-PC

The general suite passed 449 tests with 58 environment-dependent skips. The overlapping private runs covered the skipped groups with local US tracks (52 passed), Chromium and the remaining game integrations (238 passed, one DuckStation scenario skipped). The separate `test_duckstation_bridge` run then passed with the private emulator enabled. Do not add the totals. Most of these checks preceded the room progress change. The bridge test confirms the first tracked Kalm pickup and manual Sector 5 Key simulation in the desktop companion. The app is independent of that companion.

## Recovery preview 04

The initial RPCS3 package was built with the free-space check linked against libsysfs. During a fresh build of A5412E88 the emulator process was terminated at merge 9%. Only a receipt marker and a 32514048-byte temporary BIN remained. The first retry exposed an unsupported lstat call in the PPU runtime. The remaining data were intact. Replacing the two Python modules in the emulated installation with the 04b versions and loading slot 2 again reached verification, recovery and a fresh merge. The retry finished with no staging directory left. Both the BIN and CUE matched the Linux reference byte for byte using cmp. The BIN has the same 02fc…0b12 digest listed above and the CUE SHA-256 is `e7816dda27f27a33f29267d9d667734481f536f5f8bdac9d4486b21f86fa17ff`. This exercise used an abruptly terminated emulator process with the host filesystem still online.

The 04c package (SHA-256 `0e24938239dcc71180c111973c3379a9c47272b21780e643deb864da569ad570`) reuses the 04 executable and includes the later menu and seed slot changes. Its staged pe_*.py files matched the sources at `3863213`. This is a private candidate. Prior hardware results apply to 03b and 03c.

On Gaming-PC, 74 tests with PE_RETAIL enabled passed, including the private reference and race builds. After the latest menu changes all 53 PS3-specific tests passed separately. The latter include simulated network failure and retry, refusal of invalid media, request body checks, controller privacy in both languages, default location text widths and low-space handling. Host process-exit tests cover failures before, between and after the two renames. They use synthetic tracks. These tests do not simulate HDD write-cache loss or complete power failure on a console.

## Reproduce the game checks

Set up the private test tree as in [field tests](../docs/field-tests.md). Use standard zlib 1.3.1 and Pillow 12.2.0 for the browser reference. Set BASE to the directory containing the reference build for the test seed, including the PE2 export, CUE and BIN. Use unique profile names.

```sh
node ps3/locale.mjs
python -m pytest -q tests/test_ps3_*.py
python tests/duck_walk.py "$BASE" fresh-duck --collect --limit 1
python tests/reboot.py "$BASE" fresh-card --recover kalm.ground.328 kalm.chest.330
python tests/traverse.py "$BASE" fresh-win --witness
```

## Open release checks

Generate a fresh disc on the final package and test longer routes on hardware. Test physical controller input, insufficient space, interruptions, retry, invalid media and offline behavior. Review bilingual text fitting, the elapsed time on hardware and the package contents. Recipe agreement alone does not prove all rule combinations playable. The website's game limitations still apply.
