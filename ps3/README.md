# Planet’s Echoes for PS3

[Controller guide · English](PLAY.md#english) · [Guide à la manette · Français](PLAY.md#français)

Controller artwork comes from [Input Prompts Pixel 16× by Kenney](https://kenney-assets.itch.io/input-prompts-pixel-16), released under [CC0 1.0](https://creativecommons.org/publicdomain/zero/1.0/). The packed sheet is stored as `ps3/prompts.png`. The build combines each pair of PlayStation symbol tiles and scales them with nearest-neighbor sampling.

## Controller preview · PECH00003

This is a private test build. Keep the three US MODE2/2352 tracks in `/dev_hdd0/PSXISO`. Leave space for a new track and temporary field storage. Use a working internet connection and an accurate clock for HTTPS. The build uses the local PS1 writer and no longer needs the private alpha's reusable game layout.

1. Choose **Presets**, then difficulty, duration and **Apply preset**. Applying a preset replaces customized rules. English is the initial language. Choose **Language** for French.
2. Open **Game rules**. Use Up and Down to move, Left and Right to change values, Cross to select and Circle to go back. L1 and R1 move seven rows. In long numeric lists, Square and Triangle move by 100 entries.
3. Under Victory select objectives and targets. Required reports is the number of distinct NPC turn-ins needed. The final NPC gives the shared reward. Heart of the Crater is exclusive. The seed service and local writer enforce the same constraints.
4. On the home page Square rolls a new number. In the seed editor select a position with Up or Down, change the character with Left or Right, truncate with Square and confirm with Cross. Circle abandons edits.
5. Save a copy in a free slot, or use Start from the home page. Load restores the PE2 seed and rules. The 32 JSON slots under `/dev_hdd0/PECHOES` can contain private tournament settings. Never share a race file until authorized. Race Mode hides the name on the home screen and in saved slots. Choose **Seed name → Show and edit** only off stream. This display precaution does not encrypt local files.
6. Allow at least 1 GB free. Save the seed first so you can retry the exact same rules after an interruption. Choose **Discs → Create disc**. The completed BIN and CUE are written to PSXISO. Existing outputs block regeneration. Circle requests cancellation between stages. A network failure does not trigger a disc upload.
7. **Discs → Check a disc** reads the selected generated BIN locally, validates the CUE contents and displays the SHA-256 in four groups of 16 hexadecimal digits. Concatenate the four groups to compare with a trusted reference. This operation requires no network access and never edits the disc. A matching CUE only confirms the track declaration. The local session log `/dev_hdd0/PECHOES/compile.log` records `Built` after a successful build and `Readback` after a separate offline check. Each entry contains the disc code and BIN SHA-256. Relaunching resets the log.

8. Before playing, assign a PS1 internal memory card to **Slot 1** in the PS3 menu. Check for the small **1** next to the card name. Leave a block free for file 15. If you see **Auto Save paused**, check the assignment, return to **Triangle → Echoes → Auto Save**, turn it back on and return to the Highwind. Wait for the write to finish before quitting.

### Shared PS3 and Vita cache design

`psx/base_cache.py` streams at most 1 MiB at a time. PS3 uses this module starting with preview 04m. A future Vita client can supply its own private writable directory and three source paths. The removable-storage test simulates separate input, cache and output directories under `ux0:` with synthetic data. It forbids reopening an original on the fast path, changes enumeration order after restart and removes the source directory. There is no Vita generator binary or Vita hardware benchmark yet. Do not ship the cache with a client or put it under the game loader’s scan path.

The fixed base SHA-256 is independent of seed, settings and server replies. The metadata stamp is a change detector. A same-size substitution retaining both filename and timestamp may evade that detector, but its contents are never used on the fast path. Only bytes matching the pinned base digest may enter customization. The first build and rebuilds still check both CRC32 and SHA-256 of each original. Cache creation requires space for both copies. The separate disc inspection command remains available after generation.

### After a reset during generation

Reload the saved configuration and choose **Create disc** again. The console requests a fresh receipt and checks the three source files. Preview 04m and later can reuse a previously verified base. It restarts unfinished packing if the private work directory belongs to the same receipt. If the final BIN already moved into PSXISO, it checks the entire BIN against the local checksum recorded before publication, then finishes the CUE. It refuses unexpected files, changed output and work directories from older builds without a matching marker. Never delete an original to make space.

See [private validation](VALIDATION.md) for tested versions, real hardware observations and remaining checks.

### Private packaging

Complete the prerequisites under the PPU test section. Use Node 22 and a CA bundle with the ISRG Root X1 and X2 labels. Run `sh ps3/studio.sh` to produce a uniquely named package under `.tmp/ps3`. The build stages a fresh directory. The package gate checks the files against the pinned Python archive, the project source list in `ps3/runtime-files.txt`, the native ELF sections, the rendered logo, the license files and the two CA roots. The standalone installer carries the [native notices](notices/README.md) under `USRDIR/notices` as well as the Python and game-tool notices under `USRDIR/py314`. The archive also provides the native notices alongside the package. Review additions to that list before shipping new modules. The package must never contain test media, QA entry points, seed settings or a generated disc. Do not distribute before reviewing the contents and validating on physical hardware. The developer SELF uses `STUDIO=1 sh ps3/pyqa.sh` and the unpacked runtime in PECHOES. The installed variant reads its own runtime and CA roots from the game's USRDIR.

After installing the candidate in an isolated RPCS3 profile, run the following on the build host. Use the unpacked package staging folder for STAGE and the directory ending in game/PECH00003 for INSTALLED. Keep the original Python source archive in the build directory.

```sh
python -m ps3.package_check "$STAGE" "$INSTALLED"
PE_PS3_STAGE="$STAGE" PE_PS3_INSTALLED="$INSTALLED" python -m pytest -q tests/test_ps3_*.py
```

The installed executable must match the staged one, allowing a 48-byte packaging trailer. This comparison checks installation integrity. It does not establish the provenance of the compiled executable. Review the build inputs separately.

## Online private alpha 02 · PECH00002

Once installed, this profile needs the three original US BINs on the console in `/dev_hdd0/PSXISO/`, free space for the new track (allow 1 GB), an accurate system clock and Internet access. No PC or manual per-seed patch transfer is needed while playing. Never share the package. Its reusable layout contains private game-derived data and must be built locally using your own discs.

- Up and Down select a row. Left and Right change its value. On the first row L1 and R1 select the seed digit. Square rolls a new number. Start remembers one configuration on disk. Triangle rescans the original tracks. Circle cancels local work or exits.
- Choose 1–17 Planet Shards or a shortcut for 6, 10, 14 or 17. Bring them to Bugenhagen to win. Choose one of six shop price tiers. Fixed pool keeps the profile's stock. Shuffle redistributes it between vendors. Special progression purchases are independent.
- Cross requests a recipe over HTTPS and starts local construction. Only the generated seed name, format, version and settings enter the request body. The server also sees normal connection metadata. Disc bytes, filenames, local digests, saves and console IDs are never request fields. There is no upload fallback. A failed request ends the run. Press Cross to retry.
- The app checks all originals, verifies the reusable layout by SHA-256, inserts 270 rewards locally, updates the goal and seed identifiers, and checks rewritten sectors by readback. Find the new BIN and CUE in PSXISO. An existing output blocks publication.

This profile derives a separate console hash from the server's PE2 plan commitment. It keeps one fixed world, party start, boss layout and victory type. The console shuffles within each reward type and progression sphere. A PC seed with the same number will differ. Full web settings, race mode, web tracker parity, hardware gameplay and Vita support are unverified or unavailable.

### Private build and audit

Use a clean private build tree and the toolchain below. Put the verified source tracks at `.tmp/pristine/ff7-1.bin` through `ff7-3.bin`. Build the native PS1 helpers first. Set CA_BUNDLE to a ca-certificates bundle containing the ISRG Root X1 and X2 comment labels. Start with fresh scenario and offline.pek outputs whenever the writer or profile changes.

```sh
CONSOLE=1 sh ps3/build.sh
CONSOLE=1 sh ps3/build.sh qa
python -m ps3.audit /path/to/PSXISO 12345678 6 Cheap 1
```

The package is `.tmp/ps3/Planets-Echoes-Online.pkg`. The separate QA executable uses a fixed test seed. The audit recreates the receipt locally, verifies the sector checksums and compares each script and dialogue to the expected permutation. Run without Python optimization so assertions are active.

## PPU recipe parity test

This developer target embeds a single-threaded CPython 3.14.6 interpreter using the PS3 SDK. Its default recipe test has no disc input, web requests or UI. The separate disc probes below require explicit local fixtures. Run on the private build host using Python 3.14, PS3DEV, PSL1GHT and a clean project-local temporary directory. The build verifies the Python source archive and uses the SDK's zlib. Its source adaptations live under the private build tree.

```sh
sh ps3/python.sh
python wasm/prepare.py
make native
sh ps3/pyqa.sh
```

Use an isolated RPCS3 profile with a writable `/dev_hdd0/PECHOES` directory. Extract `.tmp/ps3/stdlib.zip` into its empty `py314` subdirectory. The package includes Python's license. Use a directory because RPCS3 can fail when stat probes a path nested inside a ZIP file. Launch `.tmp/ps3/pyqa.self` once, with no previous python.log or compile.log. The probe computes receipts for a reference configuration, every difficulty and duration pair, and a race seed. Compare the receipt digests against the host using the following command, replacing the final argument with the corresponding host directory.

```sh
python -m ps3.verify_parity .tmp/ps3 /path/to/dev_hdd0/PECHOES
```

On 2026-12-18 the PPU probe under RPCS3 firmware 4.93 and the Linux reference produced 22 matching rows. Their combined SHA-256 was `9a1a868e991dab165d31aa84745bdc795f1c92747753b1454077678012ba9ce6`. The reference seed seal was `FDF8DACF`. The probe is separate from the private alpha UI.

A match tests the rules and the recipe. Full BIN and CUE parity requires a separate run of the disc writer.

## PPU merge probe

Prepare the pinned Zopfli input with `python wasm/prepare.py` before building the probe. In an isolated emulator profile, place the three verified US tracks in PSXISO. Create an empty `PECHOES/merge-test.enabled` file next to the py314 directory. Launch the same probe. It refuses to overwrite merge-test.bin or merge-test.cue. Remove the marker to return to recipe testing.

On 2026-12-18 RPCS3 generated 357495 sectors. The scanner found no invalid sectors. Both merge-test.bin and its CUE compared equal byte for byte to the Linux merge with the same basename. The BIN SHA-256 was `c5c695b1b115facabb72a53937e35fe2b45ccfcd8cc9405b2c37d1b4ac617819`. This is the base track before seed edits. The probe also checks an intentionally damaged sector, LZSS and tight gzip round trips.

## Reference writer on Cell · developer probe

The PPU builds map images, battle portraits and the title from verified player tracks. A pinned subset of Pillow 13 uses horizontal filtering first to match the browser's Pillow 12.2.0. Changing filter order changes 16 tall maps in the reference. The isolated emulator must have space for the new track and a temporary field snapshot. The latter avoids retaining every original field in RAM. The reference comparison uses standard zlib 1.3.1 and Pillow 12.2.0 as described in [the browser test](../docs/offline-patch.md).

- For the editing test only, copy the verified base merge to a fresh `PECHOES/Planets-Echoes-FDF8DACF.bin`. Use a PE2 export for P0 reference with Auto Save on and Original dungeons as `PECHOES/edit-test.json`. Never point this fixture at an original, a hard link or a shared track. This test edits its scratch file in place.
- For the full online test put a public test configuration in `PECHOES/full-test.json` and the two trusted service roots in `PECHOES/roots.pem`. This takes precedence over editing and merge tests. An optional `full-test.pepatch` is compared against the HTTPS response. Only use an isolated test profile. Remove the test inputs after the run.
- Compare both files using `cmp` with matching basenames. The receipt comparison covers the ordered placement commitment. The writer also checks the merge hash, XA sectors, extents, boot entry and length before publishing the CUE last.

On 2026-12-18 the editing probe in RPCS3 matched the browser reference BIN and CUE byte for byte. FDF8DACF contained 357566 sectors with BIN SHA-256 `0eb5da5df229900e125c039b690588ba71af48b2269fd647200fc36fca5debb5`. The base merge and editing were separate runs. This does not establish controller, installation or gameplay compatibility.

The online race probe under RPCS3 on the same day sent a 603-byte PE2 configuration and received the expected 186-byte receipt over HTTPS. It verified three local originals, merged them, applied the seed, verified sectors and published the BIN and CUE in PSXISO. Both compared equal with the browser-matched Linux build. The temporary stage directory was gone after completion. Seal `8E6A9DD5` had 357595 sectors and SHA-256 `91bdb6d44ceaeb29e214cba94af8e1574431fbccf49899172fdc9debf24d4c06`. This was a synthetic public test configuration with Race Mode, Final Showdown, Zack's prayer and randomized palettes. The probe loaded the settings from a test file. No personal tournament was used.

## Legacy private alpha 01 · PECH00001

This prototype tests the last step of local disc construction. A private build host creates a compressed delta from an existing verified seed disc and three user-provided originals. The native PS3 application reads those same original tracks, applies the delta and verifies the resulting BIN on disk. It has no network client, settings editor or support for the public service’s small procedural recipes. Keep the delta private because it can include game data. Never commit or distribute test media.

## Console layout

- Put the three original North American MODE2/2352 BINs directly in `/dev_hdd0/PSXISO/`. The current scanner takes the first file of each expected size. It then checks both CRC32 and SHA-256. Avoid same-size duplicates.
- Put a trusted, locally prepared patch in `/dev_hdd0/PECHOES/`. The filename is eight uppercase hex digits followed by `.pe3`. The format has no signature. The final hash checks for corruption only.
- Keep at least 1 GB free for the output. Select a patch with Left or Right, press Triangle to rescan, Cross to start or Circle to cancel or exit. The interface uses the website fonts and logo. When the disc menu is readable, its own glyphs display the patch ID and status.
- A successful build writes `Planets-Echoes-XXXXXXXX.bin` and the matching CUE under `/dev_hdd0/PSXISO/`. Existing output blocks a second build. A power loss may leave a partial file under PECHOES or a lone BIN during the two final renames. Inspect both directories before retrying. Original tracks are opened read-only.

## Build and check

Use a private Linux build tree with the Python requirements, native helpers and [PS3DEV](https://github.com/ps3dev/ps3dev) installed. Set PS3DEV and PSL1GHT to the SDK root. The tested SDK was nightly-2026-12-16, with GCC 13.2.0 and PSL1GHT 17aa4365. From the repository root, run the following with project-local caches and TMPDIR.

```sh
sh ps3/build.sh
python -m ps3.prepare .tmp/wasm/pilref/base .tmp/ps3/FDF8DACF.pe3 .tmp/pristine/ff7-?.bin
```

The first command builds `.tmp/ps3/Planets-Echoes.pkg` and `main.self`. Build the optional unattended test executable with `sh ps3/build.sh qa` in an isolated RPCS3 profile. It selects the first patch automatically. Compare both files in PSXISO with the reference using cmp after completion. The package itself contains only the application, its icon and metadata. Test firmware, original discs and deltas stay outside it.

## Test format PE3A

All integers are unsigned 32-bit big-endian. The header contains ASCII PE3A, the eight-byte seal, the output length and the 32-byte SHA-256 of the expected BIN. Each sequential record gives the zero-based disc number, byte offset, uncompressed byte count and compressed length. Zero compressed length copies the range directly. Otherwise a zlib stream holds the XOR difference. Each range is sector aligned and bounded to 256 sectors. This keeps the writer’s input, difference and decompression buffers under 2 MiB combined. The GUI has additional framebuffer and display memory costs.

The private FDF8DACF fixture required 131,257,737 bytes of patch data for 840,995,232 bytes of output. This is an intermediate test format. The public recipe cannot be converted to PE3A without running the reference writer first.
