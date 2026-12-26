"""Unpack the exact Edge Impulse export used by the wake detector."""
from pathlib import Path
from hashlib import sha256
from zipfile import ZipFile

root = Path(__file__).resolve().parent
archive = root.parents[1] / "sarvam-cpp-mcu-v5-impulse-#1.zip"
if sha256(archive.read_bytes()).hexdigest() != "b0a85593f993eb51d2f6d6ac7b33b0ee843a8c4b2608a12dbdd58897c1964cea":
    raise SystemExit("Unexpected Sarvam export. Review the new model before building.")
with ZipFile(archive) as model:
    model.extractall(root / "ei")
