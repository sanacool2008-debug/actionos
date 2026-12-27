"""Separate LAN server for ActionOS Connect. No voice or agent endpoints here."""
import ipaddress
import json
import os
import re
import secrets
import asyncio
import time
from datetime import datetime, timedelta, timezone
from pathlib import Path
from urllib.parse import urlsplit

import segno
import uvicorn
from cryptography import x509
from cryptography.hazmat.primitives import hashes, serialization
from cryptography.hazmat.primitives.asymmetric import ec
from fastapi import FastAPI, HTTPException, Request
from fastapi.responses import FileResponse, JSONResponse

from . import vault, speaker
from .main import app as local_app

HERE = Path(__file__).parent
PORT = 8443


def create_app(origin, pin):
    app = FastAPI(docs_url=None, redoc_url=None, openapi_url=None)
    attempts = []
    session = None
    expires = 0

    app.add_api_route("/voice/audio", speaker.command, methods=["POST"])

    @app.middleware("http")
    async def guard(request, call_next):
        if str(request.base_url).rstrip("/") != origin:
            return JSONResponse({}, 403)
        if request.url.path == "/voice/audio":
            return await call_next(request)
        if request.method != "GET":
            if (request.headers.get("origin") != origin or
                    request.headers.get("content-type") != "application/json"):
                return JSONResponse({}, 403)
            if not request.headers.get("content-length", "").isdigit() or int(request.headers["content-length"]) > 16384:
                return JSONResponse({}, 413)
        if request.url.path not in ("/", "/pair"):
            if not session or time.monotonic() >= expires or request.cookies.get("__Host-session") != session:
                return JSONResponse({}, 401)
        res = await call_next(request)
        res.headers["Cache-Control"] = "no-store"
        res.headers["Content-Security-Policy"] = "default-src 'none'; style-src 'unsafe-inline'; script-src 'unsafe-inline'; connect-src 'self'; frame-ancestors 'none'; base-uri 'none'; form-action 'none'"
        res.headers["Referrer-Policy"] = "no-referrer"
        return res

    @app.get("/")
    async def mobile():
        return FileResponse(HERE / "connect.html")

    @app.post("/pair")
    async def pair(request: Request):
        nonlocal session, expires
        data = await request.json()
        now = time.monotonic()
        attempts[:] = [t for t in attempts if now - t < 60]
        if len(attempts) >= 5:
            raise HTTPException(429, "Wait a minute and retry")
        attempts.append(now)
        if not isinstance(data, str) or not re.fullmatch("[0-9]{8}", data) or not secrets.compare_digest(data, pin):
            raise HTTPException(403, "Incorrect pairing code")
        session = secrets.token_urlsafe(32)
        expires = now + 900
        res = JSONResponse({})
        res.set_cookie("__Host-session", session, secure=True, httponly=True, samesite="strict", max_age=900)
        return res

    @app.post("/lock")
    async def lock():
        nonlocal session
        session = None
        return {}

    @app.get("/entries")
    async def entries():
        with vault.database() as con:
            names = [r[0] for r in con.execute("SELECT name FROM entries ORDER BY name")]
        return [{"name": n, "kind": "Provider" if n in vault.PROVIDERS else "MCP Â· inactive"} for n in names]

    @app.post("/entries")
    async def change(request: Request):
        data = await request.json()
        if not isinstance(data, dict) or not all(isinstance(x, str) for x in data.values()):
            raise HTTPException(422, "Check connector fields")
        name = data.get("name", "").strip()
        if not re.fullmatch(r"[A-Za-z0-9][A-Za-z0-9 _.-]{0,47}", name):
            raise HTTPException(422, "Use a short connector name")
        if data.get("action") == "remove":
            with vault.database() as con:
                con.execute("DELETE FROM entries WHERE name=?", (name,))
            return {}
        endpoint = data.get("endpoint", "").strip()
        token = data.get("token", "").strip()
        if data.get("kind") == "mcp":
            try:
                url = urlsplit(endpoint)
                valid = (url.scheme == "https" and url.hostname and not url.username and
                         not url.password and not url.query and not url.fragment and url.port in (443, None))
            except ValueError:
                valid = False
            if not valid or name.casefold() in {k.casefold() for k in vault.PROVIDERS}:
                raise HTTPException(422, "Use a unique MCP name and HTTPS endpoint without credentials or query")
        elif name not in vault.PROVIDERS or endpoint or not token:
            raise HTTPException(422, "Select a provider and enter a token")
        if token and not re.fullmatch(r"[!-~]{1,12000}", token):
            raise HTTPException(422, "Enter the token without spaces or the Bearer prefix")
        vault.save(name, endpoint, token)
        return {}

    return app


def start(host):
    ip = ipaddress.IPv4Address(host)
    if not ip.is_private or ip.is_unspecified or ip.is_loopback:
        raise ValueError("Select your private LAN address")
    origin = f"https://{ip}:{PORT}"
    vault.ROOT.mkdir(mode=0o700, exist_ok=True)
    key = ec.generate_private_key(ec.SECP256R1())
    now = datetime.now(timezone.utc)
    name = x509.Name([x509.NameAttribute(x509.NameOID.COMMON_NAME, "ActionOS Connect")])
    cert = (x509.CertificateBuilder().subject_name(name).issuer_name(name)
            .public_key(key.public_key()).serial_number(x509.random_serial_number())
            .not_valid_before(now - timedelta(minutes=5)).not_valid_after(now + timedelta(days=30))
            .add_extension(x509.SubjectAlternativeName([x509.IPAddress(ip)]), critical=False)
            .sign(key, hashes.SHA256()))
    password = secrets.token_urlsafe(32)
    pem = vault.ROOT / "local.pem"
    pem.write_bytes(cert.public_bytes(serialization.Encoding.PEM) + key.private_bytes(
        serialization.Encoding.PEM, serialization.PrivateFormat.PKCS8,
        serialization.BestAvailableEncryption(password.encode())))
    pin = f"{secrets.randbelow(10**8):08d}"
    fingerprint = cert.fingerprint(hashes.SHA256()).hex(":")
    (vault.ROOT / "pair.txt").write_text(f"{origin}/\nPairing code {pin}\nCertificate SHA-256 {fingerprint}\n")
    qr = segno.make_qr(origin + "/", version=4, error="M")
    bits = " ".join("".join(map(str, row)) for row in qr.matrix)
    display = HERE.parents[1] / "display"
    (display / "setup.js").write_text("const setup=" + json.dumps({"url": origin + "/", "bits": bits}) + ";\n")
    if not os.getenv("ACTIONOS_DEVICE_TOKEN"):
        os.environ["ACTIONOS_DEVICE_TOKEN"] = secrets.token_urlsafe(32)
        (vault.ROOT / "device.txt").write_text(os.environ["ACTIONOS_DEVICE_TOKEN"])
    local_app.add_api_route("/voice/audio", speaker.command, methods=["POST"])
    app = create_app(origin, pin)
    mobile = uvicorn.Server(uvicorn.Config(app, host=host, port=PORT, access_log=False,
        proxy_headers=False, ssl_keyfile=str(pem), ssl_certfile=str(pem), ssl_keyfile_password=password))
    local = uvicorn.Server(uvicorn.Config(local_app, host="127.0.0.1", port=8765, access_log=False))
    async def serve():
        await asyncio.gather(mobile.serve(), local.serve())
    asyncio.run(serve())


if __name__ == "__main__":
    import sys
    start(sys.argv[1])
