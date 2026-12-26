"""Unpack the exact Edge Impulse export used by the wake detector."""
from pathlib import Path
from hashlib import sha256
from zipfile import ZipFile

root = Path(__file__).resolve().parent
archive = root.parents[1] / "sarvam-cpp-mcu-v2-impulse-#1.zip"
if sha256(archive.read_bytes()).hexdigest() != "c1cd9b22b3ce4d4d3b05994df04077538f7034a7972c3c2a688c00e0ba820c2e":
    raise SystemExit("Unexpected Sarvam export. Review the new model before building.")
with ZipFile(archive) as model:
    model.extractall(root / "ei")
