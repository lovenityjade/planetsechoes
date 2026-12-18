# Planet’s Echoes for PS3 · private alpha 01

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
