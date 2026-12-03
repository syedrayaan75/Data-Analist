"""One-step launcher that starts the BookMyShow web app and opens the browser."""

from __future__ import annotations

import argparse
from collections.abc import Sequence
import sys
import threading
import webbrowser

from bookmyshow.config import load_config
from bookmyshow.db import DatabaseError, DatabaseManager
from bookmyshow.web import create_app


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        description="Launch the BookMyShow Python + MySQL web app and open it in a browser.",
    )
    parser.add_argument("--host", default="127.0.0.1", help="Host to bind (default: 127.0.0.1)")
    parser.add_argument("--port", type=int, default=5000, help="Port to bind (default: 5000)")
    parser.add_argument(
        "--no-browser",
        action="store_true",
        help="Start the server without opening a browser tab automatically",
    )
    return parser


def main(argv: Sequence[str] | None = None) -> int:
    args = build_parser().parse_args(argv)
    url = f"http://{args.host}:{args.port}/"

    try:
        config = load_config()
        db = DatabaseManager(config)
        app = create_app(db, auto_init_seed=True)
    except (ValueError, DatabaseError) as exc:
        print(f"Startup failed: {exc}", file=sys.stderr)
        print(
            "Make sure MySQL is running and .env is configured (copy .env.example to .env).",
            file=sys.stderr,
        )
        return 1

    print(f"BookMyShow — Movies in All Cities: {url}")
    if not args.no_browser:
        timer = threading.Timer(1.2, webbrowser.open, args=(url,))
        timer.daemon = True
        timer.start()

    app.run(host=args.host, port=args.port, debug=False)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
