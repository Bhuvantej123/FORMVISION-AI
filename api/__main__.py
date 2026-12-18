"""Run the API: python -m api [--port 8000] [--lan]"""

from __future__ import annotations

import argparse
import logging
from pathlib import Path

from waitress import serve

from .app import create_app

TLS_DIR = Path("data/tls")


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--port", type=int, default=8000)
    parser.add_argument("--lan", action="store_true", help="Also let a phone on the same Wi-Fi use the app, over HTTPS so its camera works")
    parser.add_argument("--lan-port", type=int, default=8443, help="The HTTPS port for --lan")
    args = parser.parse_args()
    logging.basicConfig(level=logging.INFO)
    app = create_app()
    print(f"FORMVISION on this computer: http://localhost:{args.port}", flush=True)
    if args.lan:
        open_to_lan(args.port, args.lan_port)
    serve(app, host="127.0.0.1", port=args.port, threads=8, max_request_body_size=2 * 1024**3)


def open_to_lan(port: int, lan_port: int) -> None:
    from .lan import HttpsGateway, ensure_certificate, lan_addresses

    addresses = lan_addresses()
    if not addresses:
        raise SystemExit("This computer isn't on a local network. Connect it to the same Wi-Fi as the phone, then try again.")
    try:
        HttpsGateway(port, *ensure_certificate(TLS_DIR, addresses), port=lan_port).start()
    except OSError as error:
        raise SystemExit(f"Port {lan_port} can't be opened ({error}). Close the other copy of FORMVISION, or pass --lan-port.") from error
    print(f"On a phone on the same Wi-Fi:  https://{addresses[0]}:{lan_port}", flush=True)
    for other in addresses[1:]:
        print(f"  or, if that doesn't open:    https://{other}:{lan_port}", flush=True)
    print(
        "The phone warns that the connection isn't private, because this computer made its own certificate. Choose to continue.\n"
        "Anyone on this Wi-Fi can open that address, so use it only on a network you trust.",
        flush=True,
    )


if __name__ == "__main__":
    main()
