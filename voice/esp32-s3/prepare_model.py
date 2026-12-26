"""Unpack the exact Edge Impulse export used by the wake detector."""
from pathlib import Path
from hashlib import sha256
from zipfile import ZipFile

root = Path(__file__).resolve().parent
archive = root.parents[1] / "sarvam-cpp-mcu-v4-impulse-#1.zip"
if sha256(archive.read_bytes()).hexdigest() != "06b2d76dcbd1028425ad15f4cd2ae9d66a7e9c5db9a858bb16deb3e3f015a166":
    raise SystemExit("Unexpected Sarvam export. Review the new model before building.")
with ZipFile(archive) as model:
    model.extractall(root / "ei")
