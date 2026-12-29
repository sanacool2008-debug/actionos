"""Local connector registry. Only the backend reads secret values."""
import json
import os
import sqlite3
from contextlib import contextmanager
from pathlib import Path

ROOT = Path(__file__).parents[1] / ".connect"
PROVIDERS = {"Sarvam": "SARVAM_API_KEY", "Zomato": "ZOMATO_ACCESS_TOKEN",
             "Swiggy": "SWIGGY_ACCESS_TOKEN", "LinkedIn": "LINKEDIN_ACCESS_TOKEN",
             "Firecrawl": "FIRECRAWL_API_KEY", "Tavily": "TAVILY_API_KEY"}


def protect(data, decrypt=False):
    if os.name == "nt":
        import win32crypt
        if decrypt:
            return win32crypt.CryptUnprotectData(data, None, None, None, 1)[1]
        return win32crypt.CryptProtectData(data, "ActionOS", None, None, None, 1)
    from cryptography.fernet import Fernet
    cipher = Fernet(os.environ["ACTIONOS_VAULT_KEY"].encode())
    return cipher.decrypt(data) if decrypt else cipher.encrypt(data)


@contextmanager
def database():
    ROOT.mkdir(mode=0o700, exist_ok=True)
    con = sqlite3.connect(ROOT / "vault.sqlite3")
    try:
        with con:
            con.execute("CREATE TABLE IF NOT EXISTS entries (name TEXT PRIMARY KEY, value BLOB)")
            yield con
    finally:
        con.close()


def save(name, endpoint, token):
    payload = json.dumps([name, endpoint, token]).encode()
    with database() as con:
        con.execute("INSERT OR REPLACE INTO entries VALUES (?,?)", (name, protect(payload)))


def read(name):
    with database() as con:
        row = con.execute("SELECT value FROM entries WHERE name=?", (name,)).fetchone()
    if not row:
        return None
    key, endpoint, token = json.loads(protect(row[0], True))
    if name != key:
        raise ValueError("Connector mismatch")
    return endpoint, token


def credential(key):
    from .guest import active
    if active.get():
        if key in {"SARVAM_API_KEY", "TAVILY_API_KEY", "FIRECRAWL_API_KEY"}:
            return os.getenv("DEMO_" + key)
        return None
    if (ROOT / "vault.sqlite3").exists():
        for label, env in PROVIDERS.items():
            if key == env:
                value = read(label)
                if value:
                    return value[1]
    return os.getenv(key)
