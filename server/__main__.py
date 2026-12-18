"""Run the generator on a private loopback interface, with one registry owner."""
import argparse
import json
import os
from pathlib import Path
import uvicorn
from .app import create_app
from .jobs import ROOT

def main():
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument("--port", type=int, default=17879)
    cli.add_argument("--public", action="store_true", help="Only the HTTPS API behind Caddy")
    args = cli.parse_args()
    os.umask(0o077)
    if args.public:
        private = Path(os.environ["STATE_DIRECTORY"])/".tmp"
        (private/"cache").mkdir(parents=True, exist_ok=True, mode=0o700)
        os.environ.update(TMPDIR=str(private), XDG_CACHE_HOME=str(private/"cache"))
        chunks = json.loads((ROOT/".tmp/chunks.json").read_bytes())
        app = create_app(private/"jobs", public=True, chunk_hashes=chunks,
                         max_jobs=64, max_active=8, cleanup_interval=5)
    else:
        app = create_app()
    uvicorn.run(app, host="127.0.0.1", port=args.port, workers=1,
                proxy_headers=False, access_log=False, server_header=False,
                limit_concurrency=128 if args.public else None)

if __name__ == "__main__":
    main()

