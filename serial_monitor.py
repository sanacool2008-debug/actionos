import os
import sys
import time
from pathlib import Path

import serial

PORT = sys.argv[1] if len(sys.argv) > 1 else "COM8"
SECONDS = int(sys.argv[2]) if len(sys.argv) > 2 else 90
TRIGGER = Path(__file__).resolve().parent / "record_now"

s = serial.Serial(PORT, 115200, timeout=1)
# Release reset lines so the chip runs after the open toggles them.
s.rts = False
s.dtr = False

end = time.time() + SECONDS
try:
    while time.time() < end:
        chunk = s.readline()
        if chunk:
            sys.stdout.write(chunk.decode(errors="replace"))
            sys.stdout.flush()
        if TRIGGER.exists():
            try:
                TRIGGER.unlink()
            except OSError:
                pass
            s.write(b"R")
            s.flush()
            print(">>> sent 'R' record command", flush=True)
finally:
    s.close()
