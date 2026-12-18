"""Let a phone on the same Wi-Fi use the app over HTTPS.

Phones only open their camera on a secure page, and Waitress has no TLS. So Waitress stays private to
this computer, and this small gateway accepts HTTPS from the local network and passes it on.
The certificate is made here and used only here. No traffic leaves the local network.
"""

from __future__ import annotations

import asyncio
import contextlib
import datetime as dt
import ipaddress
import logging
import os
import socket
import ssl
import threading
from collections.abc import Coroutine
from pathlib import Path

from cryptography import x509
from cryptography.hazmat.primitives import hashes, serialization
from cryptography.hazmat.primitives.asymmetric import ec
from cryptography.x509.oid import ExtendedKeyUsageOID, NameOID

log = logging.getLogger(__name__)

_VALID_DAYS = 365  # Phones refuse certificates that last much longer than a year
_RENEW_BEFORE = dt.timedelta(days=14)
_CHUNK = 64 * 1024
_HANDSHAKE_S = 15.0
_TLS_HELLO = b"\x16"  # Every secure connection starts with this byte


def lan_addresses() -> list[str]:
    """This computer's private IPv4 addresses, the one used to reach the network first."""
    found: list[str] = []
    with contextlib.suppress(OSError), socket.socket(socket.AF_INET, socket.SOCK_DGRAM) as probe:
        probe.connect(("192.0.2.1", 9))  # Only picks a route. UDP connect sends nothing.
        found.append(probe.getsockname()[0])
    with contextlib.suppress(OSError):
        found += [info[4][0] for info in socket.getaddrinfo(socket.gethostname(), None, socket.AF_INET)]
    usable = []
    for address in dict.fromkeys(found):
        ip = ipaddress.ip_address(address)
        if ip.is_private and not ip.is_loopback and not ip.is_link_local and not ip.is_unspecified:
            usable.append(address)
    return usable


def ensure_certificate(folder: Path, addresses: list[str]) -> tuple[Path, Path]:
    """A self-signed certificate for these addresses. Reused while it fits, so a phone warns only once."""
    cert_path, key_path = folder / "cert.pem", folder / "key.pem"
    if key_path.exists() and _covers(cert_path, addresses):
        return cert_path, key_path

    folder.mkdir(parents=True, exist_ok=True)
    key = ec.generate_private_key(ec.SECP256R1())
    name = x509.Name([x509.NameAttribute(NameOID.COMMON_NAME, "FORMVISION on this computer")])
    now = dt.datetime.now(dt.UTC)
    names = [x509.DNSName("localhost"), *(x509.IPAddress(ipaddress.ip_address(a)) for a in ["127.0.0.1", *addresses])]
    certificate = (
        x509.CertificateBuilder()
        .subject_name(name)
        .issuer_name(name)
        .public_key(key.public_key())
        .serial_number(x509.random_serial_number())
        .not_valid_before(now - dt.timedelta(days=1))
        .not_valid_after(now + dt.timedelta(days=_VALID_DAYS))
        .add_extension(x509.SubjectAlternativeName(names), critical=False)
        # It vouches only for this server. It can never be used to sign certificates for other sites.
        .add_extension(x509.BasicConstraints(ca=False, path_length=None), critical=True)
        .add_extension(x509.ExtendedKeyUsage([ExtendedKeyUsageOID.SERVER_AUTH]), critical=False)
        .sign(key, hashes.SHA256())
    )
    key_path.write_bytes(key.private_bytes(serialization.Encoding.PEM, serialization.PrivateFormat.PKCS8, serialization.NoEncryption()))
    with contextlib.suppress(OSError):
        os.chmod(key_path, 0o600)
    cert_path.write_bytes(certificate.public_bytes(serialization.Encoding.PEM))
    return cert_path, key_path


def _covers(cert_path: Path, addresses: list[str]) -> bool:
    try:
        certificate = x509.load_pem_x509_certificate(cert_path.read_bytes())
        names = certificate.extensions.get_extension_for_class(x509.SubjectAlternativeName).value
    except (OSError, ValueError, x509.ExtensionNotFound):
        return False
    listed = {str(ip) for ip in names.get_values_for_type(x509.IPAddress)}
    fresh = certificate.not_valid_after_utc - dt.datetime.now(dt.UTC) > _RENEW_BEFORE
    return fresh and set(addresses) <= listed


class HttpsGateway:
    """Accepts HTTPS on `host:port` and passes the bytes to the plain server on this computer.

    An address typed without "https://" reaches the same port as plain HTTP, and is sent to the secure one.
    """

    def __init__(self, upstream_port: int, cert: Path, key: Path, *, host: str = "0.0.0.0", port: int = 8443) -> None:
        self._upstream_port = upstream_port
        self._address = (host, port)
        self.port = port
        self._tls = ssl.SSLContext(ssl.PROTOCOL_TLS_SERVER)
        self._tls.load_cert_chain(cert, key)
        self._tls.set_alpn_protocols(["http/1.1"])
        self._seen: set[str] = set()
        self._tasks: set[asyncio.Task] = set()
        self._listener: socket.socket | None = None
        # The selector loop can watch a socket without reading from it, which telling HTTP from HTTPS needs.
        self._loop = asyncio.SelectorEventLoop()
        self._thread = threading.Thread(target=self._loop.run_forever, name="https-gateway", daemon=True)

    def start(self) -> None:
        """Start in the background. Raises OSError here if the port is taken."""
        listener = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
        try:
            listener.bind(self._address)
            listener.listen(64)
        except OSError:
            listener.close()
            raise
        listener.setblocking(False)
        self._listener = listener
        self.port = listener.getsockname()[1]
        self._loop.set_exception_handler(_quiet)
        self._thread.start()
        self._loop.call_soon_threadsafe(self._spawn, self._accept(listener))

    def stop(self) -> None:
        if self._listener is None:
            return
        with contextlib.suppress(TimeoutError):
            asyncio.run_coroutine_threadsafe(self._close(), self._loop).result(timeout=5)
        self._listener.close()
        self._listener = None
        self._loop.call_soon_threadsafe(self._loop.stop)
        self._thread.join(timeout=5)

    async def _close(self) -> None:
        for task in self._tasks:
            task.cancel()
        await asyncio.gather(*self._tasks, return_exceptions=True)

    def _spawn(self, work: Coroutine) -> None:
        task = self._loop.create_task(work)
        self._tasks.add(task)
        task.add_done_callback(self._tasks.discard)

    async def _accept(self, listener: socket.socket) -> None:
        while True:
            try:
                client, peer = await self._loop.sock_accept(listener)
            except OSError:  # That one client gave up while connecting
                await asyncio.sleep(0.05)
                continue
            self._spawn(self._greet(client, peer[0]))

    async def _greet(self, client: socket.socket, peer: str) -> None:
        if peer not in self._seen:
            self._seen.add(peer)
            log.info("%s reached this computer", peer)
        try:
            first = await asyncio.wait_for(self._peek(client), _HANDSHAKE_S)
            if first == _TLS_HELLO:
                reader, writer = await self._streams(client, self._tls)
                await self._serve(reader, writer)
            elif first:
                reader, writer = await self._streams(client, None)
                await asyncio.wait_for(self._redirect(reader, writer), _HANDSHAKE_S)
        except (OSError, TimeoutError) as error:
            # Expected while a phone is still showing its certificate warning.
            log.debug("%s disconnected: %s", peer, error)
        finally:
            client.close()

    async def _peek(self, client: socket.socket) -> bytes:
        """The first byte the client sends, left in place for whoever handles the connection."""
        readable = asyncio.Event()
        self._loop.add_reader(client, readable.set)
        try:
            await readable.wait()
        finally:
            self._loop.remove_reader(client)
        return client.recv(1, socket.MSG_PEEK)

    async def _streams(self, client: socket.socket, tls: ssl.SSLContext | None) -> tuple[asyncio.StreamReader, asyncio.StreamWriter]:
        reader = asyncio.StreamReader()
        protocol = asyncio.StreamReaderProtocol(reader)
        transport, _ = await self._loop.connect_accepted_socket(
            lambda: protocol, client, ssl=tls, ssl_handshake_timeout=_HANDSHAKE_S if tls else None
        )
        return reader, asyncio.StreamWriter(transport, protocol, reader, self._loop)

    async def _redirect(self, reader: asyncio.StreamReader, writer: asyncio.StreamWriter) -> None:
        try:
            head = (await reader.readuntil(b"\r\n\r\n")).decode("latin-1").split("\r\n")
        except (asyncio.IncompleteReadError, asyncio.LimitOverrunError):
            writer.close()
            return
        host = next((line.split(":", 1)[1].strip() for line in head[1:] if line.lower().startswith("host:")), "")
        parts = head[0].split(" ")
        path = parts[1] if len(parts) == 3 and parts[1].startswith("/") else "/"
        status = f"307 Temporary Redirect\r\nLocation: https://{host}{path}" if host else "400 Bad Request"
        writer.write(f"HTTP/1.1 {status}\r\nContent-Length: 0\r\nConnection: close\r\n\r\n".encode("latin-1"))
        await writer.drain()
        writer.close()
        with contextlib.suppress(OSError):
            await writer.wait_closed()

    async def _serve(self, reader: asyncio.StreamReader, writer: asyncio.StreamWriter) -> None:
        try:
            up_reader, up_writer = await asyncio.open_connection("127.0.0.1", self._upstream_port)
        except OSError:
            writer.close()
            return
        pumps = [asyncio.create_task(_pump(reader, up_writer)), asyncio.create_task(_pump(up_reader, writer))]
        try:
            # Either side hanging up ends the connection. Browsers simply open another.
            await asyncio.wait(pumps, return_when=asyncio.FIRST_COMPLETED)
        finally:
            for pump in pumps:
                pump.cancel()
            await asyncio.gather(*pumps, return_exceptions=True)
            for end in (writer, up_writer):
                end.close()
            with contextlib.suppress(OSError, TimeoutError):
                await asyncio.wait_for(writer.wait_closed(), 5)  # Let the last bytes out first


async def _pump(source: asyncio.StreamReader, sink: asyncio.StreamWriter) -> None:
    with contextlib.suppress(OSError, ssl.SSLError):  # A phone leaving Wi-Fi or locking its screen is normal
        while chunk := await source.read(_CHUNK):
            sink.write(chunk)
            await sink.drain()


def _quiet(_loop: asyncio.AbstractEventLoop, context: dict) -> None:
    # A phone that has not accepted the certificate yet drops the connection. That is expected.
    error = context.get("exception")
    level = logging.DEBUG if isinstance(error, (OSError, ssl.SSLError)) else logging.WARNING
    log.log(level, "HTTPS gateway: %s", context.get("message"), exc_info=error)
