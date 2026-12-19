import argparse

import uvicorn


def main() -> None:
    parser = argparse.ArgumentParser(prog="peakybinder")
    sub = parser.add_subparsers(dest="command", required=True)
    serve = sub.add_parser("serve", help="Run the API and web UI")
    serve.add_argument("--host", default="127.0.0.1")
    serve.add_argument("--port", type=int, default=8000)
    args = parser.parse_args()

    if args.command == "serve":
        uvicorn.run("peakybinder.api:app", host=args.host, port=args.port)
