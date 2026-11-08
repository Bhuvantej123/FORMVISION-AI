"""Run the API: python -m api [--port 8000] [--lan]"""

from __future__ import annotations

import argparse
import logging

from waitress import serve

from .app import create_app


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--port", type=int, default=8000)
    parser.add_argument("--lan", action="store_true", help="Also accept connections from your local network, such as a phone on the same Wi-Fi")
    args = parser.parse_args()
    logging.basicConfig(level=logging.INFO)
    host = "0.0.0.0" if args.lan else "127.0.0.1"
    print(f"FORMVISION API on http://{host}:{args.port}/api/v1 (docs: /api/v1/openapi.json)")
    serve(create_app(), host=host, port=args.port, threads=8, max_request_body_size=2 * 1024**3)


if __name__ == "__main__":
    main()
