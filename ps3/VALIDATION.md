# PECH00003 private validation · 2026-12-18

**Status: development preview.** No public PS3 release. The initial results cover the package built from the application code in `470d53b`. The package SHA-256 is `ebf27d3ad0f9cbd749073a2960a32d01fdc2ddc77ceccd685526b15e823028d7`. The project uses AI-assisted development. Tests below distinguish the app, the PPU test harness, a Linux build matching the browser libraries and the PS1 game itself.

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

## Installed package checks · 04c and 04d

The 04c package was installed in RPCS3 and on the physical PS3. The private package transfer was checked by reading the installer back, then the four installed controller and writer scripts were compared against the build host. The hardware session and RPCS3 independently saved the same synthetic race configuration via controller actions. The two configuration files had identical SHA-256 digests. The home screen masked the name in RPCS3.

RPCS3 built 357566 sectors and the BIN and CUE matched the browser-matched PC build byte for byte. The race output had no seed export or spoiler logs. In an isolated QA folder only, the saved test configuration was paired with a copy of the RPCS3 output for gameplay testing. The race walkthrough was refused. A PCSX-ReARMed exploration run reached 25 checks. Continue restored the last safe checkpoint with 24. After training to level 26, both Junon fights that had stopped earlier runs awarded their checks. The next run reached 34 checks and returned to the title screen at the underwater boss. This does not establish a full race completion.

In a separate RPCS3 profile, an empty media directory stopped the job before networking. Temporarily withholding the trust bundle produced the French request error. Restoring the bundle and retrying three synthetic tracks of the right sizes reached source verification and failed without any output. Original media were never present in the fault profile.

The 04d package (SHA-256 `67b845c6ec565db6ef0678693c76c5cae049c484bbe1ecff70e5d68e58896dcf`) includes the weight and controller changes in `a8afdef`. The package gate checked 440 entries. All 65 PS3 tests passed with the staged and installed directories. The RPCS3 controller test set the first weight to 1, cleared it and loaded the saved race. EBOOT matched its staged prefix with a 48-byte trailer. The gate checks runtime contents and installation integrity. It is not a legal or licensing review.

On the physical PS3, 04c finished building the new race disc in about 14 minutes. The status log reached publication, the temporary directory disappeared and the PSXISO folder contained the expected 840995232-byte BIN and exact 86-byte CUE. The capture device stopped providing usable frames at application launch. Hardware progress was checked using the local status log, output metadata and CUE. The BIN stayed on the console. The subsequent 04e offline check below verifies its SHA-256. No claim of hardware gameplay on this second disc is made.

On RPCS3 the installed 04d completed the same race in about four minutes. Both output files passed cmp against both 04c and the PC reference. The reference BIN SHA-256 is `f7e9fb16d21c2c6d46064c2870ed19b48b30b77bcabbd2b530b7912f5a7e0b90` and CUE SHA-256 is `8e3daa1f045e53a99a550883a438f17df8ea7fb1ccf6fd222f30982fa1403239`. No private race configuration is included here.

## Local checksum and controller checks · 04e

Private installer SHA-256 `d95f2f2130c34f7704a02c336851908064c9864483d5dee8f09c14e7e5a229b7`. The package gate checked 440 entries. All 67 PS3 tests passed. The installed application ran on RPCS3 and the physical PS3. Capture resumed on the console. Offline inspection of the 04c race disc on both systems matched the PC reference above, including all 64 hex digits on the physical display. The result also matched the new local readback log. The user-supplied images stayed on each device.

Both controller sessions applied Normal / Standard and saved a fresh configuration. The two files matched by SHA-256. The installed RPCS3 app generated 7BD2826B. Both files passed cmp against a separate PC build. BIN SHA-256 `9ebd8b1e36bce0c42ed79d52ff1709ba84931396ba6802c570ea2794e7a66843`, CUE SHA-256 `4705b40e98439fac1340d308d7bcc3ddfdf9ae8dd8aae906e4febb77afb34dbc`.

The PCSX-ReARMed walkthrough of that reference reached the credits and returned to room 72 with 21/270 checks (7.78%), 12 shards, 5 recruits and two reports. The in-game clock showed 00:40:15. No boss was defeated on this route. This is an assisted route using the progression witness.

The physical 04e build took just under 14 minutes. The work directory disappeared. The 840995232-byte BIN and 86-byte CUE stayed in PSXISO. The sheet matched the PC reference byte for byte. The build and separate offline readback SHA-256 values matched the reference above. The session passed `ps3.verify_readback` for 357566 sectors. The app exited with Result 0.

## Contextual controller prompts · 04f

The private package built from `8c7d70a` has SHA-256 `50ab4b7d7261312f1e1ca0254cd2a820d6aebea5c7b0c648a00f7a7cbec36fd5`. RPCS3 required interactive PKG installation. The headless attempt left the dedicated title directory empty and the installed-payload test caught it. After interactive installation, the 440-entry package check and all 69 PS3 tests passed. These counts precede the separate log comparison test.

RPCS3 showed the English and French controller prompts in context. Checked Start on the home screen, Square for text trimming, L1/R1 for paging, and the single Circle prompt during offline inspection. The French verification screen reported the correct digest for 7BD2826B. Triangle changed starting gil from 1200 to 1300. The customized seed was saved to a new slot.

RPCS3 generated the modified configuration as 8ADAD1FF. The BIN and CUE matched the independent PC reference byte for byte. BIN SHA-256 `e32d44111f70f5ca98972645d1e5548ba91d67c02db61e3415d19d7ce14d35f3`, CUE SHA-256 `6614fe31d4944e173f91cd0b1650d27687c90cf318a8c11e379ba2b8fddf416b`. The build and separate readback passed `ps3.verify_readback`. The app exited with Result 0.

The private installer was verified on the physical PS3. Installed EBOOT.BIN, pe_app.py and pe_menu.py were identical to RPCS3. The captured HDMI signal showed the English home page, French language selection and contextual prompts. The webMAN virtual controller reloaded the saved Normal / Standard settings. Triangle changed 1200 to 1300 gil, Square restored 1200. Circle cancelled a readback of 7BD2826B and returned to the disc list. The app exited with Result 0. The physical disc was generated with 04e.

## Blocking hardware incident · 7BD2826B

The physical PS3 mounted the 04e output using webMAN MOD. The title code and in-game Echoes screen both showed 7BD2826B. New Game and Skip led to the Highwind. Echoes showed 0/270 checks and 0/2 reports. Auto Save was switched off for this session. The bridge rendered normally after closing the menu. The crew quarters instructor offered Battle practice and the opponent list.

The console owner confirmed a crash on 2026-12-18. After selecting Grunt the captured image stayed on the same blurred transition for over three minutes. The PS3 stopped answering controller requests, FTP, ping and address resolution. Both Ethernet bridge ports still reported carrier. This is a release blocker. The observations do not identify whether the game, PS3 emulator, loader, plugin or hardware caused it. No power or reset command was issued.

Using the identical reference image on Gaming-PC, both PCSX-ReARMed and DuckStation completed Grunt, returned to room 74, and walked back to room 72. Cloud gained 66 EXP and 38 gil with checks unchanged. Neither emulator reproduces the physical failure in these runs. The controller path and timing differ from webMAN. Use a local controller for the hardware repeat, with the same verified output and no remote input. Record the console model and loader settings. If it repeats, compare a separate vanilla battle under the same loader before assigning a cause.

### Isolating the transition on Gaming-PC · 2026-12-18

The retail dispatcher calls SysBattleSwirlInit before loading BATTLE.X into RAM at 0x801B0000, unpacking it to 0x800A0000 and entering the battle module. The swirl can still be visible while other work runs. A frozen image alone cannot identify the failing instruction. See the FFVII US decompilation, src/main/144D8.c and src/main/swirl.c.

Three private diagnostic copies keep the same title code. Never identify them by that code, distribute them or use them in a race. All three passed the raw sector scan. The source SHA-256 stayed unchanged.

- **No swirl** changes the transition instructions and sector integrity bytes in sector 33 only. SHA-256 `b3e8b69eb6654d27fb8716ae1aea3b1ac87f50459d76459bc0566ff40b3ec33d`.
- **Short seek** keeps the original animation and identical compressed battle code. It copies 65 sectors of payload from LBA 357498 into an empty gap starting at 54500 and updates both the ISO directory and YAMADA entry. The old copy remains in place. The gap is specific to this image. SHA-256 `027e3b285894acaf2b4d1941ae71e27ce45a1e395fbb84111845b06cfdf7e19e`.
- **Tail padding** appends 300 blank XA sectors and updates only the primary volume descriptor's sector count and parity. The directory, YAMADA, battle, results and every other existing sector remain identical. The test checks all 357866 sectors. SHA-256 `42c07054d35cde1d58102ed707a0b22c8137f6d6c90c415360027dee9f3020ac`.

All three variants won Grunt and returned to the bridge with 66 EXP and 38 gil in PCSX-ReARMed. DuckStation also passed the no-swirl and short-seek variants. PCSX-ReARMed observations below count frames from the controller selection. The first and last samples match 24 bytes each. The entry sample matches 16 bytes. These are emulator observations only.

| Image | VBlank mode 3 | First sample | Last sample | Entry sample | Mode 2 | First battle tick observed |
| --- | --- | ---: | ---: | ---: | ---: | ---: |
| Reference | +10 | 47 | 72 | 73 | 292 | 537 |
| No swirl | absent | 47 | 72 | 73 | 292 | 537 |
| Short seek | +10 | 29 | 54 | 55 | 240 | 485 |
| Tail padding | +10 | 47 | 72 | 73 | 292 | 537 |

A second reference run matched all 132481 compressed bytes in RAM at frame 72 and all 16384 bytes of the relocated initializer and loot table at frame 102. The battle started and returned to the bridge.

A separate synthetic MIPS test executes the entry shim twice. It verifies the return address reached, stack adjustment, saved register, zeroed source, exact 16 KiB copy and untouched boundaries. This test does not emulate PS3 cache behavior.

The independent boot matrix checks all eight training opponents, all four trapped chests and Fort Condor on this seed. Each run requires the expected formation, live enemy HP and an advancing battle counter over 90 frames. Highway and Mount use the same Grunt formation (310). Cliff and Underwater use 512. Fort Condor uses 412. All 13 entries passed independently on both the reference and short-seek tracks in PCSX-ReARMed. These are entry checks only. Keep the physical warning in place until a local controller run verifies the transition, rewards, return and save reload. If vanilla also fails, investigate the console and loader before changing game code.

## Reproduce the game checks

For 04e and later, build and run **Check a disc** on that output before exiting the app. Preserve the local compile.log privately before launching again. Compare against a trusted PC output with its CUE alongside it.

```sh
python -m ps3.verify_readback "$REFERENCE_BIN" "$SESSION_LOG"
```

This reads only the supplied files. The app checks the exact CUE before writing a readback entry. The utility checks for a matching build followed by a matching readback. The log is diagnostic evidence and is not signed. A separate inspection after relaunch can be compared manually.

Set up the private test tree as in [field tests](../docs/field-tests.md). Use standard zlib 1.3.1 and Pillow 12.2.0 for the browser reference. Set BASE to the directory containing the reference build for the test seed, including the PE2 export, CUE and BIN. Use unique profile names.

```sh
node ps3/locale.mjs
python -m pytest -q tests/test_ps3_*.py
python tests/duck_walk.py "$BASE" fresh-duck --collect --limit 1
python tests/reboot.py "$BASE" fresh-card --recover kalm.ground.328 kalm.chest.330
python tests/traverse.py "$BASE" fresh-win --witness
# Only for the private 7BD2826B reference
python tests/ps3_grunt.py "$BASE" fresh-grunt
python tests/ps3_grunt.py "$BASE" fresh-grunt-duck --duck
python tests/ps3_grunt.py "$BASE" trace-original --trace
python tests/ps3_grunt.py "$BASE" trace-bypass --trace --no-swirl
python tests/ps3_grunt.py "$BASE" trace-relocated --trace --short-seek
python tests/ps3_grunt.py "$BASE" trace-padded --trace --tail-pad
python tests/ps3_entries.py "$BASE" original-entries
python tests/ps3_entries.py "$BASE" relocated-entries --variant .tmp/grunt-trace-relocated
python -m pytest -q tests/test_guest.py -k battle_entry
```

## Isolated volume test on Gaming-PC

On 2026-12-18 a private Linux mount namespace held a read-only bind mount of the three originals and a separate tmpfs for both PECHOES and PSXISO. The test replaced the PS3 free-space query with statvfs on that volume. The first attempt refused to build with 64 MiB free. The second started with 1152 MiB and the volume was reduced to 64 MiB during merge. The actual write failed with ENOSPC. Both attempts left the work and output directories empty.

A third attempt exited with code 42 during world editing after a complete merge, leaving only private work. The retry recovered and produced the 357566-sector 7BD2826B BIN and CUE. Both passed cmp against the PC reference, and the three source CRC32 and SHA-256 checks passed after the retry. This tests the Linux writer path with the console transaction code. Physical HDD failure, firmware storage reporting and power loss remain unverified.

From the private test tree with the browser-matched libraries and 1152 MiB of spare memory, run under the Gaming-PC temperature guard:

```sh
PYTHONPATH=.tmp/wasm/pil:. LD_LIBRARY_PATH="$PWD/.tmp/wasm/zlib-1.3.1" \
  python ../film-guard.py unshare -Ur -m --propagation private python -u tests/ps3_volume.py "$BASE"
```

## Controller and web parity · 04g to 04j

On Gaming-PC, RPCS3 installed 04g and retained Race Mode through a preset change. The name stayed hidden and the user had to confirm leaving Race Mode. The controller entered 1,101,200 gil and saved this synthetic configuration. The generated race BIN and CUE matched the PC reference byte for byte. Independent offline readback verified 357566 sectors and the app exited with Result 0.

Installing 04h and 04i exposed two display issues. Inactive objective quotas were included in the count and the singular report text used the plural. With 04j the saved configuration loaded from slot 7. Both languages showed three selected objectives, two drawn and one required report. The French screen still uses some web option names in English. The footer uses Kenney sprites with localized action labels.

The Node preview and Python recipe replay agreed on the seal and five icons for 20 presets, 25 individual objectives, a random subset and a race. The 46 non-race tracker manifests matched. The race preview omitted the tracker and the recipe omitted the configuration. This exercises the editor and recipe interfaces, not 47 full disc builds.

The private 04j PKG has SHA-256 `37c130b5842e92bc50f9c7d43d9c3b6b3170a37493479efde826c7ca19995614`. All 440 staged entries passed inspection against RPCS3. Run `python -m ps3.bundle STAGE INSTALLED` with the original build inputs and the tested PKG beside STAGE. The resulting private ZIP includes the bilingual guide, notices and checksums. Its SHA-256 was `e58dc30efdbd9577eb7544f692ff2177d33052cf7b72b922f8cc6fd02f5e7769`. Distribution review remains open.

The installed test run passed 94 tests, including an independent reconstruction of all eight Kenney icons and a byte search for each in the linked PPU ELF before SELF compression. RPCS3 generated 702CEB6E. The BIN and CUE matched the PC build byte for byte. A separate offline readback matched all 357566 sectors. The app exited with Result 0.

- BIN SHA-256 `ec978612cee06f1237890201e89452ea050f30770a27a6eea52d57da7e55c208`
- CUE SHA-256 `f56b54d5f1d95988dc834919e898abe22306e82742c760b98d83096cd2373a4f`

PCSX-ReARMed played the matching PC reference to credits with 45 of 270 checks (16.67%) and one report at frame 232124. This route did not require a boss. The physical console was still unresponsive during the 04j run.

## Localized controller and private errors · 04k and 04l

On 2026-12-18 RPCS3 installed 04k on Gaming-PC. The default language was English. The French controller reloaded the earlier three-objective draw from slot 7 and saved it in slot 8. The two PE2 files were byte-identical. The 96 checks included the actual Barlow widths for field labels and enumerated choices. The US item names stay in the original language, including the All materia, even where the entrance setting All reads Toutes. The studio font now contains œ and Œ.

04l kept the 04k executable and updated the installed menus and language table. The installer SHA-256 is `97edcf0ec50add4e2f4f4f4df6e5c67b7e4525838bbb0a6033f4337dc2afb14d`. The private ZIP SHA-256 is `c088da7f2a93580c32b84e407a2e0e4fa8116f7d27100055d02246ed30bb966e`. The installed package passed all 440 entry checks and 99 tests. Tests exercise hidden race draws, unexpected file errors and static validation messages in engine/settings.py. With a direct Victory reward and Final Showdown, both languages explained how to fix the conflict before starting a request. RPCS3 showed the correct ligature in Au cœur du Cratère and the French NPC title Chef d’expédition.

The controller selected Heart of the Crater with Final Showdown on Normal / Standard and saved to slot 9. The local configuration, Node web preview and PC reference agreed on 901C09BB, icons [11, 6, 4, 4, 0] and the tracker manifest without the PS1 memory interface. The working directory marker matched the SHA-256 of the independently compiled receipt committing the full plan. The canonical request body was 521 bytes and the matching receipt was 725 bytes, excluding transport overhead.

The 04l RPCS3 build compared byte for byte with the PC output. The 357593-sector track left 2257 sectors of margin. The controller selected Check a disc, the local SHA-256 readback matched the build and reference, and the application exited with Result 0. The temperature guard recorded a peak of 80.25 °C for RPCS3. The PS3 capture at 15:53 EST still showed the same transition and Ethernet address resolution failed.

- BIN SHA-256 `bb68ee6d0dab0c8e9b2d009002be9b7de88ced54249ddf2d9b19f55adc9cf43b`
- CUE SHA-256 `7d39cdd464853473e2a971c497669961f0c525beceb9768b49a4bfdb3aa573b4`

### Final Showdown, cold boot and Rescue · 901C09BB

PCSX-ReARMed played the byte-identical PC reference using the controller route below. The game started with Cloud alone at level 9. The driver gathered recruits and gear, fought 256 practice battles, and trained Cloud to 95. This is a completion check, with no inference about normal balance or the probability of prayers. These practice battles used formations 417, 610 and 810. They did not repeat Grunt (310).

The expedition chief accepted Heart in room 767 at frame 1211373. The party bytes changed from 00 01 03 (Cloud, Barret, Aerith) to 00 FF FF in battle. The capture shows Cloud alone and Knights of Round selected. After the credits, the original three returned to the Highwind at frame 1225247 with 19/270 checks, 7.04%, one report and 5:38:42 of game time. Peak temperature for the run was 80.75 °C.

A fresh PCSX-ReARMed process booted the RPCS3-generated CUE and BIN using the previous raw 128 KiB card and Continue. The profile used the reference seed.json and disc.json for validation. All completion fields and counters agreed except the emulator frame number, which restarted on boot. A separate new game on the RPCS3 output collected two rewards in Kalm, cancelled Rescue, then accepted it. Another cold boot retained the party, items, gear, stats, gil and both check bits. Revisiting rooms 328 and 330 did not grant the rewards again.

```sh
python tests/traverse.py "$REFERENCE" pe04l-duel --witness --train 95 --summon
python tests/traverse.py "$RPC_OUTPUT" pe04l-resume --witness --card .tmp/retro/pe04l-duel/save/card.mcd
python tests/reboot.py "$RPC_OUTPUT" pe04l-rescue --recover kalm.ground.328 kalm.chest.330
```

The physical console still showed the frozen transition at 15:59 EST. No reset was issued during that test.

## Physical PS3 · 04l · December 18, evening

The installer matched the private reference. The installed executable matched RPCS3 and the menu and settings modules matched their source package. The webMAN virtual pad selected Heart of the Crater and Final Showdown and saved a new profile in slot 4. The first three slots were byte-identical after exit.

The physical build ran from approximately 20:06:59 to 20:21:00 EST. Checking the inputs and merging took about five minutes. The initial checks ended around 20:09:27, the merge reached 23% at 20:11:53, room packing began around 20:14:35, the atlas at 20:17:00, parity at 20:18:40, sector checks around 20:19:27 and hashing at 20:20:29. Polling was approximate.

The web preview and pinned PC generator agreed on D420D192, icons [7, 10, 5, 11, 4], 270 checks and the tracker manifest excluding the console ABI. The physical stage marker matched the 725-byte recipe compiled independently. The BIN was 357593 sectors. The console build and offline readback passed ps3.verify_readback with SHA-256 `04b2bb8b7d616c6bd8d925388a087ebe5a5674480d8df43d7ffa42d6208500a6`. The CUE compared byte for byte with the PC reference. The initial host run using zlib-ng and Pillow 13 gave a different BIN. Use zlib 1.3.1 and Pillow 12.2.0 for this comparison. The console app exited with Result 0.

The new disc booted through webMAN. The title and Echoes displayed the same code. The tracker showed one required report, the Kalm route to Caves of Gaia, Round Island and two local checks. The bridge rendered normally after closing the map. Flight to Kalm followed the indicated route. One NPC rumor and a Missing Score pickup were exercised. Rescue returned to room 72. A private copy of the PS1 card showed the matching seed, one collected check and Auto Save on. Both pre-existing save blocks and their directory entries remained unchanged. After quitting to XMB and relaunching the disc, Continue, slot 1 and file 15 restored Cloud at level 9 aboard the Highwind. Echoes still showed D420D192 and 1/270.

## Console base reuse · 04m

Private installer SHA-256 `3430e58a9a1a03298177c18a59745239e2463a87f2902ac34d4424d5c39488d8`. Private archive SHA-256 `7be9565dcdb29e702f26a5134f76ebacc1d82f894ffb4b13f486bdc6d4e189d9`. The installed RPCS3 package passed all 441 entry checks and 112 host tests. Synthetic cases include cache corruption, interrupted copy, low space, changed media, lost media and page eviction. Randomized page tests caught a displaced write during development. The fix drains the old page before changing its offset.

RPCS3 built D420D192 from the saved physical configuration. The first generation verified the original discs and created a private 840828240-byte base. The BIN and CUE compared byte for byte with the pinned PC output.

The second 04m build in the same RPCS3 process reused the base, reached routes at 77% and exited. The PPU log showed CELL_ENOMEM twice on 1 MiB allocation requests with only 0x7a000 bytes available. No final files were published. This is a separate incident from the physical Grunt crash. Do not distribute 04m.

## Peak memory during repeated builds · 04n

04n releases the parsed field sections after atlas generation and drops the route graph before compression. It also collects cycles around each generation. The PPU package was installed in the same isolated RPCS3 profile with the interrupted working directory intact.

04n rebuilt D420D192 in RPCS3 from the interrupted 04m stage. The resulting BIN and CUE matched the reference byte for byte. A second build in the same process still failed, this time during routes at 65%. RPCS3 reported CELL_ENOMEM and exit status -1. Garbage collection alone is insufficient.

On the physical PS3, 04m checked the originals and created the base. Cancel during world editing left the verified base in place. After installing 04n the executable, app, writer, cache, world and console I/O modules matched the isolated installation. Loading slot 5 and starting the build at 20:42:39 EST reached reuse at 20:42:42 and battles by 20:44:57. This took about 2 min 18 s to reach customization compared with about 5 min on 04l. The seeds differed. The 726-byte recipe marker matched the host. The web preview and pinned generator agreed on F7CF78FA, icons [9, 4, 0, 3, 11], tracker data and 270 checks.

## One writer session per launch · 04o

Private installer SHA-256 `5a55f181c0137e26e058a69257ed21b958d89fec7d499c83d5c4dc79b71006ed`. Private archive SHA-256 `f14de249e6f46c1c9b9156f3548dc3534e019c2b76dc1271c58549e6d64db9c6`. The RPCS3 installation passed 441 entry checks. All 117 host tests passed, including the simulated removable storage test. That test does not execute Vita code.

Once the Party stage begins, a second build requires reopening the application. This guard also covers cancellation after that point. Editing, saving and offline inspection remain available. Preflight and network failures can be retried directly. The guard is a workaround for the repeated writer allocation failure, not a verified memory reclamation fix.

The physical 04n build was observed complete by 20:53:20 EST, roughly 10 min 41 s after confirmation. The separate offline readback and build digest matched the pinned PC reference for 357566 sectors, SHA-256 `356b76560324ab0916cd898f0a48780a7c72143b4904dd95a264900ab6c30d9c`. The CUE passed byte comparison. This is a timing sample, not a controlled same-seed benchmark.

RPCS3 04o loaded a copy of that same profile in slot 11 and generated F7CF78FA using its own local base. Both files passed byte comparison. Selecting Create disc again displayed the restart instruction in English and French. The log contained only one network stage across all three attempts. After the physical PS3 04o upgrade, EBOOT.BIN and five relevant Python modules matched RPCS3. The 840828240-byte base and stamp were still present. The physical build above used 04n. After the upgrade, webMAN mounted the physical 04n output and the title screen showed F7CF78FA. A subsequent Grunt test on this disc is documented below. A complete 04o hardware generation and the repeat guard on physical hardware remain unverified.

## Second physical Grunt incident · F7CF78FA

On December 18 the owner requested a repeat on the new disc. The PS1 card was backed up and compared with the prior copy before New Game. Cloud was level 9, alone, with 0/270 checks and 0/2 reports. Auto Save was turned off in Echoes. Using webMAN virtual input, the instructor in room 74 offered Battle practice → Choose opponent → Grunt. The transition froze again. The console still answered ping at 20:59:30 EST. Probes failed from 20:59:32 onward while both bridge links retained carrier. The captured transition remained visible at 21:00:17. The capture later showed color bars and then XMB. No reset or power command was sent by the test runner.

The physical BIN had matched the reference on independent readback. Both PCSX-ReARMed (with loader trace) and DuckStation completed Grunt on that reference, gained 66 EXP and 38 gil and returned to room 72. The trace showed battle initialization at +537 frames. Run tests/ps3_grunt.py on either pinned incident image. Diagnostic variants are restricted to the original reference. Two different seeds now reproduce the hardware failure under the same loader and virtual input. These tests cannot isolate a cause. The next control is an ordinary battle on an unmodified disc under the same loader with a local controller. If that passes, compare short seek and tail padding. Moving the module changes both seek distance and distance from the track end. Padding changes only the latter. Neither experiment proves the cause without a hardware comparison.

## Comparison with the US station battle

The station encounter and the MP practice entry both load formation 300. The first is on unmodified US CD 1. The second is entered in room 74 with Auto Save off. Each run uses a fresh PCSX-ReARMed profile. The script verifies the original CRC32 and SHA-256 or the pinned seed and BIN digest, checks the entire loaded module in RAM, fights both MPs and verifies return to the field and the rewards. Do not use these timings as a PS3 crash location.

| Private disc | BATTLE.X LBA | Full module in RAM | First MP observed | Battle VBlank mode | EXP / gil |
| --- | ---: | ---: | ---: | ---: | ---: |
| Retail US CD 1 | 17699 | 45 | 92 | 246 | 32 / 20 |
| 7BD2826B | 357498 | 66 | 156 | 310 | 48 / 26 |
| F7CF78FA | 357498 | 66 | 156 | 310 | 48 / 26 |
| 7BD2826B, same module moved | 54500 | 48 | 104 | 258 | 48 / 26 |

Values count emulator frames from the first observation of VBlank mode 3. The Grunt table above counts from controller input. The two randomized builds use 150% EXP and 125% gil with rounding for each opponent. The comparison between the two 7BD2826B images isolates placement. The retail comparison also changes the field, player stats and game code. All four runs passed. The corresponding physical control is still outstanding.

```sh
python tests/ps3_station.py station-original
python tests/ps3_station.py station-normal --training "$BASE"
python tests/ps3_station.py station-second --training "$SECOND"
python tests/ps3_station.py station-near --training "$BASE" --short-seek .tmp/grunt-trace-relocated
```

Here BASE is the 7BD2826B reference, SECOND is F7CF78FA, and the short-seek image is created by the earlier trace command. The packaging path rejects both private diagnostic metadata and debug navigation.

## Repeated writer allocations · 04p

The Grunt freeze happens during PS1 gameplay. A separate failure in the PS3 app happened while building a second disc. An instrumented private SELF used the PS3 allocator's `mallinfo` and the same saved configuration for three consecutive customizations. Each started with a fresh copy of the verified local base. This isolates the writer from networking and the menu guard. No diagnostic executable, source disc or saved configuration is part of the installer.

The original writer failed on the second pass at 65% when compressing the first world map texture archive. RPCS3 reported a failed 4 MiB allocation with 0x37a000 bytes available. The allocator still reported many smaller free chunks. This path previously surfaced as an invalid stream. The PPU codec now reports an allocation failure separately.

The new writer reads triangle coordinates and neighbours from their original field section on demand. It keeps the projected centres, areas and connected groups for routing. The LZSS encoder stores only the next 18 cost decisions in a 32-entry ring and retains three bytes of token data per input byte instead of eight. The old and new encoders produced identical streams for 440 synthetic inputs, 789 field files and 22 world map files. Of those field inputs, 82 were compared as stored bytes. Both encoders' outputs were decoded and compared to the input.

At the first world sample (38%), allocated memory fell from 163099 to 101887 KiB. These are allocator samples, not full-process peak measurements. All three optimized BINs matched the 357566-sector F7CF78FA reference by SHA-256 and direct byte comparison. The optimized process finished normally. No CELL_ENOMEM was logged. This test exercised the writer on the same settings three times. The installed controller workflow is tested separately.

### Private installer

The SHA-256 of the private 04p installer is `13c667a04e5b7277fe660d97c13457691eb8d58a58f70e413584100a0c90f5ea`. RPCS3 installed all 449 expected files. The package check and the PS3 and storage tests passed (152 tests with the private US media). The installer includes eight native notices in `USRDIR/notices`. Their presence does not establish distribution permission for every asset.

The private archive SHA-256 is `9fdbeb38abe69f8e5de63198fbb3a814c0085defb326ae6115e68806364fd937`. In the installed 04p app in RPCS3, one controller session started with a real interrupted stage from 04n. It rebuilt D420D192 in English, verified it, switched to French, loaded a different saved configuration, built F7CF78FA and verified it. Navigation used the emulated controller. Each check opened on the newly created entry (10 of 13, then 12 of 14). Both builds reused the base. The session log recorded two network stages, two completed builds and two matching offline readbacks. The process exited with result 0, no CELL_ENOMEM and no leftover stage for either disc. Peak host temperature during the session was 87 °C.

| Seal | Sectors | BIN SHA-256 | Reference comparison |
| --- | ---: | --- | --- |
| D420D192 | 357593 | `04b2bb8b7d616c6bd8d925388a087ebe5a5674480d8df43d7ffa42d6208500a6` | BIN and CUE identical |
| F7CF78FA | 357566 | `356b76560324ab0916cd898f0a48780a7c72143b4904dd95a264900ab6c30d9c` | BIN and CUE identical |

One issue remained visible on the interrupted run. The progress display went from 9% to 1% when starting a cached copy. The load screen also gave instructions to choose an empty save slot. Both were corrected after 04p. The installed workflow above tests disc construction. Neither RPCS3 nor the checksum comparisons exercise the PS3's PS1 emulator.

## Open release checks

Resolve the Grunt incident first. Exercise the revised settings with a physical controller. Verify battle return, progression, save recovery and completion on the latest hardware build. Repeat invalid-media and offline tests on hardware. Review bilingual text fitting on a TV and distribution permissions. Recipe agreement alone does not prove all rule combinations playable. The website's game limitations still apply.
