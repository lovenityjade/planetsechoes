"""Only these program files can be served by the optional browser builder."""
from pathlib import Path

RUNTIME = Path(__file__).resolve().parents[1]/".tmp/wasm/runtime"
FILES = frozenset({
    "worker.js","engine.zip","codecs.wasm","ZOPFLI-LICENSE.txt","PYODIDE-LICENSE.txt","PYTHON-LICENSE.txt",
    "pyodide.mjs","pyodide.asm.mjs","pyodide.asm.wasm","python_stdlib.zip","pyodide-lock.json",
    "numpy-2.4.6-cp314-cp314-pyemscripten_2026_0_wasm32.whl",
    "pillow-12.2.0-cp314-cp314-pyemscripten_2026_0_wasm32.whl",
})


def installed(directory=RUNTIME):
    return all((directory/name).is_file() and (directory/name).resolve()==directory/name for name in FILES)
