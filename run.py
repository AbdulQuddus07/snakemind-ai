"""Entry point for SnakeMind AI: starts local HTTP server and opens browser."""

import argparse
import os
import threading
import webbrowser

from server import create_server
from storage.db import DEFAULT_DB_PATH


def parse_args() -> argparse.Namespace:
    """Parse optional CLI arguments for port, database path, and browser launch."""
    parser = argparse.ArgumentParser(description="Run the SnakeMind AI local server.")
    parser.add_argument("--port", type=int, default=8000, help="Localhost port (default: 8000).")
    parser.add_argument("--db", default=DEFAULT_DB_PATH, help="SQLite database path.")
    parser.add_argument(
        "--no-browser", action="store_true", help="Do not open the browser automatically."
    )
    return parser.parse_args()


def main() -> None:
    """Create the database/server, open the browser, and serve until interrupted."""
    args = parse_args()
    base_dir = os.path.dirname(os.path.abspath(__file__))
    web_dir = os.path.join(base_dir, "web")
    db_path = args.db if os.path.isabs(args.db) else os.path.join(base_dir, args.db)

    server, _controller, _db = create_server(
        host="127.0.0.1", port=args.port, db_path=db_path, web_dir=web_dir
    )
    actual_port = server.server_address[1]
    url = f"http://127.0.0.1:{actual_port}/"
    print(f"SnakeMind AI server running at {url} (Ctrl+C to stop)")

    if not args.no_browser:
        threading.Timer(0.25, lambda: webbrowser.open(url)).start()

    try:
        server.serve_forever()
    except KeyboardInterrupt:
        print("\nShutting down SnakeMind AI server...")
    finally:
        server.shutdown()
        server.server_close()


if __name__ == "__main__":
    main()
