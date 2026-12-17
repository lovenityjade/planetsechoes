"""Run the generator on a private loopback interface, with one registry owner."""
import argparse
import os
import uvicorn
from .app import create_app

def main():
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument("--port", type=int, default=17879)
    args = cli.parse_args()
    os.umask(0o077)
    uvicorn.run(create_app(), host="127.0.0.1", port=args.port, workers=1,
                proxy_headers=False, access_log=False)

if __name__ == "__main__":
    main()

