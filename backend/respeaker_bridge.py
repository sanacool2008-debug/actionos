"""USB voice bridge. Defaults to wake-only monitoring with no audio transfer."""
import argparse
import base64
import io
import json
import os
from pathlib import Path
import time
from urllib.request import Request, build_opener, ProxyHandler
import wave

import serial
from serial.tools.list_ports import comports

PRIVATE = Path(__file__).resolve().parent / ".connect"


def capture(port):
    deadline = time.monotonic() + 12
    buf = bytearray()
    size = None
    payload = bytearray()
    while time.monotonic() < deadline:
        # pyserial.readline reads single bytes and can overflow the USB FIFO.
        buf.extend(port.read(max(1, min(32768, port.in_waiting))))
        while b"\n" in buf:
            line, _, buf = buf.partition(b"\n")
            line = line.strip()
            if line == b"SILENCE":
                return None
            if line.startswith(b"PCM "):
                size = int(line[4:])
                if not 0 < size <= 192000 or size % 2:
                    raise ValueError("Unexpected audio size")
            elif line == b"END":
                raw = base64.b64decode(payload, validate=True)
                if len(raw) != size:
                    raise ValueError(f"Incomplete USB recording {len(raw)}/{size}")
                return raw
            elif size is not None:
                payload.extend(line)
                if len(payload) > 256000:
                    raise ValueError("Excess USB data")
    raise TimeoutError(f"Capture timed out after {len(payload)} encoded bytes")


def send(pcm):
    wav = io.BytesIO()
    with wave.open(wav, "wb") as out:
        out.setparams((1, 2, 16000, 0, "NONE", ""))
        out.writeframes(pcm)
    origin = "http://127.0.0.1:8765"
    token = os.getenv("ACTIONOS_DEVICE_TOKEN") or (PRIVATE / "device.txt").read_text().strip()
    client = build_opener(ProxyHandler({}))
    req = Request(origin + "/voice/audio", data=json.dumps({
        "audio_base64": base64.b64encode(wav.getvalue()).decode()
    }).encode(), headers={"Authorization": "Bearer " + token, "Content-Type": "application/json"})
    with client.open(req, timeout=50) as response:
        return json.load(response)


def playback(port, encoded):
    with wave.open(io.BytesIO(base64.b64decode(encoded, validate=True))) as wav:
        if wav.getparams()[:3] != (1, 2, 16000) or not 0 < wav.getnframes() <= 480000:
            raise ValueError("Unexpected speech format")
        pcm = wav.readframes(wav.getnframes())
    port.write(f"PLAY {len(pcm)}\n".encode())
    for i in range(0, len(pcm), 96):
        port.write(base64.b64encode(pcm[i:i+96]) + b"\n")
    port.write(b"END\n")


def unavailable(port, enabled):
    if enabled:
        try:
            path = PRIVATE / "aparna-en-IN-offline.json"
            print("Playing offline service notice", flush=True)
            playback(port, json.loads(path.read_text(encoding="utf-8"))["audio_base64"])
            return
        except (OSError, ValueError, EOFError, wave.Error, KeyError, TypeError):
            pass
    port.write(b"STOP\n")


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("port")
    parser.add_argument("--commands", action="store_true", help="Send post-wake speech to Sarvam via ActionOS")
    parser.add_argument("--playback", action="store_true", help="Enable spoken replies")
    parser.add_argument("--seconds", type=int, default=0)
    args = parser.parse_args()
    if not any(p.device == args.port and p.vid == 0x303A and
               (p.serial_number or "").upper() == "28:84:85:3A:3C:A4" for p in comports()):
        raise SystemExit("ReSpeaker S3 identity mismatch")
    port = serial.Serial(port=None, baudrate=115200, timeout=0.25, write_timeout=3)
    port.port = args.port
    port.dtr = port.rts = False
    start = time.monotonic()
    with port:
        port.reset_input_buffer()
        while not args.seconds or time.monotonic() - start < args.seconds:
            line = port.readline(600).decode(errors="replace").strip()
            if not line:
                continue
            if line.startswith(("READY ", "ALEXA ", "PLAY", "E (", "W (")) or "audio:" in line:
                print(round(time.monotonic()-start, 1), line, flush=True)
            if not args.commands or not line.startswith("ALEXA ") or not line[6:].isdigit():
                continue
            port.write(f"CAPTURE {line[6:]}\n".encode())
            try:
                data = capture(port)
                if data is None:
                    print("Silence", flush=True)
                    continue
                print("Received PCM bytes", len(data), flush=True)
                result = send(data)
                print("Opened", result["intent"], flush=True)
                if args.playback and result.get("audio_base64"):
                    playback(port, result["audio_base64"])
                else:
                    unavailable(port, args.playback)
            except (ValueError, OSError, wave.Error, EOFError, KeyError) as error:
                print("Voice request failed", type(error).__name__, str(error)[:120], flush=True)
                unavailable(port, args.playback)


if __name__ == "__main__":
    main()
