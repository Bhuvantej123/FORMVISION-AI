"""The HTTPS gateway that lets a phone use the app: certificate, pass-through and failure behaviour."""

from __future__ import annotations

import http.client
import socket
import ssl
import threading

import pytest
from flask import Flask, request
from waitress import create_server

from api.lan import HttpsGateway, ensure_certificate, lan_addresses


@pytest.fixture()
def gateway(tmp_path):
    app = Flask(__name__)

    @app.post("/echo")
    def echo():
        return request.get_data()

    server = create_server(app, host="127.0.0.1", port=0, threads=4)
    threading.Thread(target=server.run, daemon=True).start()
    cert, key = ensure_certificate(tmp_path, ["127.0.0.1"])
    gate = HttpsGateway(server.effective_port, cert, key, host="127.0.0.1", port=0)
    gate.start()
    yield gate, cert
    gate.stop()
    server.close()


def test_passes_requests_through_over_verified_tls_and_keeps_the_connection(gateway):
    gate, cert = gateway
    # The certificate itself is the only trust root, so this also proves it names the address.
    client = http.client.HTTPSConnection("127.0.0.1", gate.port, context=ssl.create_default_context(cafile=str(cert)), timeout=10)
    client.connect()
    first = client.sock
    for body in (b"one camera frame", b"x" * 3_000_000):  # A frame, then something as large as an upload
        client.request("POST", "/echo", body=body)
        response = client.getresponse()
        assert response.status == 200
        assert response.read() == body
    assert client.sock is first  # Live mode sends many frames a second, so each must not reconnect
    client.close()


def test_a_client_that_refuses_the_certificate_does_not_disturb_others(gateway):
    gate, cert = gateway
    with pytest.raises(ssl.SSLCertVerificationError):
        http.client.HTTPSConnection("127.0.0.1", gate.port, context=ssl.create_default_context(), timeout=10).request("GET", "/")
    stalled = socket.create_connection(("127.0.0.1", gate.port))  # Connects, but never starts TLS
    client = http.client.HTTPSConnection("127.0.0.1", gate.port, context=ssl.create_default_context(cafile=str(cert)), timeout=10)
    client.request("POST", "/echo", body=b"still here")
    assert client.getresponse().read() == b"still here"
    client.close()
    stalled.close()


def test_an_address_typed_without_https_is_sent_to_the_secure_one(gateway):
    gate, _ = gateway
    client = http.client.HTTPConnection("127.0.0.1", gate.port, timeout=10)
    client.request("GET", "/check/live?exercise=squat")
    response = client.getresponse()
    assert response.status == 307
    assert response.headers["Location"] == f"https://127.0.0.1:{gate.port}/check/live?exercise=squat"


def test_certificate_is_reused_until_the_address_changes(tmp_path):
    cert, _ = ensure_certificate(tmp_path, ["192.168.0.4"])
    first = cert.read_bytes()
    ensure_certificate(tmp_path, ["192.168.0.4"])
    assert cert.read_bytes() == first
    ensure_certificate(tmp_path, ["10.0.0.7"])
    assert cert.read_bytes() != first


def test_port_in_use_is_reported(gateway, tmp_path):
    gate, _ = gateway
    with pytest.raises(OSError):
        HttpsGateway(1, *ensure_certificate(tmp_path, ["127.0.0.1"]), host="127.0.0.1", port=gate.port).start()


def test_lan_addresses_never_include_this_computer_only_ones():
    assert not any(a.startswith(("127.", "169.254.")) for a in lan_addresses())
