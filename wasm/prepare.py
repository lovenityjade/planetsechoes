"""Fetch only build inputs identified by digest. Reuse verified local copies."""
import hashlib
import json
import tarfile
import urllib.request
from pathlib import Path

root = Path(".tmp/wasm")
root.mkdir(parents=True,exist_ok=True)


def fetch(name,url,digest):
    dest = root/name
    if not dest.exists():
        data = urllib.request.urlopen(url,timeout=90).read()
        if hashlib.sha256(data).hexdigest()!=digest:
            raise ValueError(name)
        dest.write_bytes(data)
    if hashlib.sha256(dest.read_bytes()).hexdigest()!=digest:
        raise ValueError(f"Invalid cached file {name}")
    return dest


version = "314.0.8"
fetch("PYODIDE-LICENSE.txt", f"https://raw.githubusercontent.com/pyodide/pyodide/{version}/LICENSE",
      "1f256ecad192880510e84ad60474eab7589218784b9a50bc7ceee34c2b91f1d5")
fetch("PYTHON-LICENSE.txt", "https://raw.githubusercontent.com/python/cpython/v3.14.2/LICENSE",
      "b0e25a78cffb43f4d92de8b61ccfa1f1f98ecbc22330b54b5251e7b6ba010231")
pkg = fetch(f"pyodide-{version}.tgz",
    f"https://registry.npmjs.org/pyodide/-/pyodide-{version}.tgz",
    "9a52704e0ae5b07aaacb8e4fed9f1658e8024694a078695ea45ac79dee4cefcb")
src = fetch("z.tar.gz",
    "https://files.pythonhosted.org/packages/74/21/3b6af43a663b22b00e738bb0642931a2579e15da6852613d56c6aa535d28/zopfli-0.4.3.tar.gz",
    "d3a50f91a13cea9bafe025de8fd87a005eb26de02a4f0c193127ddbf23ac8ebe")
for archive in (pkg,src):
    with tarfile.open(archive) as tar:
        tar.extractall(root,filter="data")
lock = json.loads((root/"package/pyodide-lock.json").read_bytes())
(root/"vendor").mkdir(exist_ok=True)
for key in ("numpy","pillow"):
    entry = lock["packages"][key]
    name = entry["file_name"]
    fetch("vendor/"+name,f"https://cdn.jsdelivr.net/pyodide/v{version}/full/{name}",entry["sha256"])
