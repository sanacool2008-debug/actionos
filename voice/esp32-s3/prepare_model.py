"""Unpack the exact Edge Impulse export used by the wake detector."""
from pathlib import Path
from hashlib import sha256
from zipfile import ZipFile

root = Path(__file__).resolve().parent
archive = root.parents[1] / "sarvam-cpp-mcu-v1-impulse-#1.zip"
if sha256(archive.read_bytes()).hexdigest() != "551b4876e510331597f2bf6480c0a663407f336fd34865f967b563529aa0d2e0":
    raise SystemExit("Unexpected Sarvam export. Review the new model before building.")
with ZipFile(archive) as model:
    model.extractall(root / "ei")
