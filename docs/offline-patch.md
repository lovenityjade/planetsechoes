# P0 · Offline disc construction

**Public PC browser build.** [Planet’s Echoes](https://planetsechoes.com/) offers both local and server generation. A separate [PS3 test application](../ps3/README.md) currently applies a private PC-prepared delta. Android and Vita clients remain future work.

## Build on this PC

Use a current desktop Chromium browser such as Chrome, Edge or Brave in a normal window. Select **Build on this PC**, choose the three original US BINs in any order and allow about 3 GB of free space. Keep the tab open. Choose **Save ZIP** when verification finishes, extract it and open the CUE. No additional application is required. Firefox supports WebAssembly but lacks the [direct save picker](https://developer.mozilla.org/en-US/docs/Web/API/Window/showSaveFilePicker) used by this client. Incompatible browsers stop before file selection. The separate upload flow always requires explicit user action.

Run `make setup wasm` on the build host, then `.tmp/venv/bin/python -m server`. Visit `http://127.0.0.1:17879/ff7pe/`. The server checks for the allowlisted runtime at startup. For production, stage the allowlisted assets with `python -m server.static_release .tmp/site --wasm` into a fresh directory. Activate the static release before restarting the API. It enables the local button when the complete runtime is present under `/srv/ff7pe/current/wasm`. The public endpoint is `POST /api/v2/patch` on the main domain and `POST /ff7pe/api/v2/patch` on the secondary site. The build fetches pinned Pyodide (MPL-2.0), NumPy, Pillow and Zopfli sources or packages. The first browser build loads roughly 20 MB from the same origin. The worker uses WebAssembly for Python and the native codecs, reads immutable files in chunks, and stores the output track in origin-private storage. It streams a ZIP to the chosen file. The scratch directory is removed on completion or cancellation and cleared before a retry after a crash. The browser also holds maps and engine data in memory. Quotas, RAM and private browsing restrictions can prevent completion.

Only JSON is posted to `/ff7pe/api/v2/preview` and `/ff7pe/api/v2/patch` for the local path. Once program files and the recipe have loaded, disc construction needs no network. There is no 24-hour download link for this path.

For private parity tests use `python -m wasm.reference` with standard zlib 1.3.1 and Pillow 12.2.0 in an isolated environment matching the browser libraries. Then run `python -m wasm.check` and `python -m wasm.check --race` with Playwright Chromium. The test substitutes a browser-owned file handle for the OS chooser and compares the saved archive to the reference. PNGs are checked as decoded pixels and metadata. Compression libraries and Pillow versions can change binary output across environments. Keep the generated test files under `.tmp`.

## Division of work

1. The player chooses a PE2 configuration. Only this JSON travels to the recipe service. Keep the request in private local storage for a race.
2. The service resolves the settings, generates placements and independently checks the progression spheres. It returns a procedural patch with the expected plan fingerprint. It has no media input route, disc images, storage jobs or dependency on the disc writer.
3. A compatible offline engine reproduces the plan, checks it against the receipt, then checks the three local source tracks. It constructs the single BIN/CUE and generates the tracker, maps and permitted logs locally. Gameplay does not depend on a server.
4. Protect the source files and require a fresh output directory. The writer removes partial output on handled failures. A process or power loss may leave a partial directory. Future clients must mark a build ready only after verification and keep old saves intact.

### Standalone private server

Use `server.patches:app` with ASGI lifespan enabled. Only the Python modules under `engine/`, `server/__init__.py`, `server/patches.py`, FastAPI and an ASGI runner are needed. Use an isolated runtime with no access to game files. For development bind to loopback only.

```sh
python -m uvicorn server.patches:app --host 127.0.0.1 --port 8749
```

`POST /api/v1/patch` accepts only an uncompressed JSON PE2 envelope of at most 65,536 bytes, with exactly format, version, seed and settings. Use the existing tournament export or `engine.settings.envelope` to retain compatibility defaults. No paths, file parts, upload jobs or original bytes are required. Do not send a seed in the URL. The service replies with `application/vnd.planetsechoes.patch+json`, download name `seed.pepatch`, and no-store. Error codes include 400 for unsupported transport, 413 for size, 415 for media type, 422 for invalid input and 503 for capacity. Before public use add ingress limits, rate control, origin policy, and review race confidentiality. Never fall back to uploading tracks without explicit player consent.

### Wire format and offline API

PEPATCH/1 is a bounded UTF-8 JSON recipe, not a binary diff. Preserve the downloaded bytes exactly. Canonical serialization follows `engine.settings.canonical` with sorted object keys, no extra whitespace or trailing newline. Maximum size is 66,560 bytes.

| Field | Meaning |
| --- | --- |
| format | pepatch/1 |
| writer | ff7-us-raw2352-single/1 |
| version | Exact engine data version |
| seal | Eight uppercase hexadecimal characters shown at the title screen |
| race | Boolean selecting paired or self-contained replay |
| plan_sha256 | SHA-256 of canonical [format, writer, normalized configuration, decisions] |
| configuration | Normalized PE2 export for ordinary games only |

The decisions come from the Plan dataclass before disc-specific references are populated. Top-level decision dictionaries other than settings are ordered lists of pairs so that insertion-order changes are detected. See `engine/patch.py` for the precise serialization. The client recompiles the complete recipe and checks byte equality before touching a track. Reject unknown versions, damaged documents and mismatched race inputs. Increment the writer revision when the local construction contract changes. Archive a compatible engine alongside long-lived tournament rules. This format relies on matching deterministic generation, including random draws and traversal order. Independent implementations need parity fixtures.

```python
from psx.patch import apply_patch

# patch_bytes and the three paths are local. output must not exist.
report = apply_patch(patch_bytes, paths, output, race_config=None)
```

For a race, pass the original private PE2 request dictionary as `race_config`. The downloaded receipt alone cannot rebuild that seed. It omits the seed, settings, placements and answers. This is spoiler reduction, not cryptographic secrecy or protection against a player inspecting a local engine. A hash detects accidental changes against a trusted reference. It does not authenticate an author or prove purchase. Never publish private race requests or original game files.

### Original media and output

The adapter accepts US MODE2/2352 BIN tracks in any order. It hashes each in a single pass with a 1 MiB read buffer. Exact SHA-256 values live in `psx/merge.py`.

| Track | Bytes | CRC32 |
| --- | ---: | --- |
| SCUS-94163 | 747435024 | 1459CBEF |
| SCUS-94164 | 732657408 | A997A8CC |
| SCUS-94165 | 659561952 | 1C27B277 |

The writer reuses the existing merge, field, battle, native menu and sector routines. It checks capacity, sector parity, boot record and extents, computes the final SHA-256 and writes a CUE. The server cannot attest to the final disc hash without media. Reference parity is checked separately against known builds.

**Porting boundary.** CRC and SHA checks are streamed. The desktop writer still relies on memory mappings, Python, native helpers and local assets. A 1 MiB hashing buffer is not a 1 MiB memory budget for disc construction. Android, PS3 and Vita clients will need local random-access I/O, a compatible writer and resource measurements. Conversion to EBOOT.PBP is a later step.

## Reproduction and measurements

Run on Gaming-PC from the private build tree, with project-local scratch storage, native modules, sector library and supplied discs. Keep build products out of Git.

```sh
python -m pytest -q tests/test_patch.py tests/test_service.py
PE_RETAIL=1 python -m pytest -q tests/test_patch.py
```

On 18 December 2026 the isolated service produced **717–991 bytes** across the 20 presets for the same sample seed. Measurements exclude HTTP headers, the one-time local engine installation and sidecars, which are generated locally. In separate server and writer processes with different Python hash seeds, two builds matched the pre-change writer by SHA-256 for every file, including BIN, CUE, maps and tracker. Each track was 840,995,232 bytes (357,566 sectors).

| Case | Receipt or recipe | BIN SHA-256 |
| --- | ---: | --- |
| Standard | 331 bytes | f3cd3aeae79b303ee93f3a0fbdf22b3ce6ec56a023e29a187460e47c86d70339 |
| Private race with shuffled entrances and vendors | 186 bytes plus locally retained request | 0944bbcea237ab6cfd7345c7e37af7b380bd840aa669f8c339b98bd2db22275d |

These measurements cover the reference engine. They establish neither native-console patch performance nor compatibility of every option combination.
