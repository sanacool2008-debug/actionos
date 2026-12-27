"""Forward whitelisted public display fields to the P4 USB console."""
import argparse
import json
import re
import zlib
import time
import unicodedata
from urllib.request import Request, urlopen
from urllib.error import URLError


def short(value, limit):
    value = unicodedata.normalize("NFKD", value.replace("–", "-")).encode("ascii", "ignore").decode()
    return " ".join(value.split()).replace("|", " ")[:limit]


def frames(state):
    if "research" in state:
        data = state["research"]
        text = data.get("p4_text", data["text"]) if data["status"] in ("loading", "error") else data["text"]
        mode = {"draft": 1, "posting": 2, "published": 3, "error": 3}.get(data["status"], 0)
        # The P4 console link is ASCII-only: emojis and other non-ASCII
        # characters become spaces so the draft stays readable on-device.
        text = "".join(c if c == "\n" or " " <= c <= "~" else " " for c in text)
        text = re.sub(r"[^\S\n]{2,}", " ", text).strip(" ")
        if not text or len(text) > 1500:
            text, mode = "Open the browser panel to review the full text.", 0
        raw = text.encode("ascii")
        yield f"BRIEF {state['page']} {mode} {state['event']} {zlib.crc32(raw)}"
        # Keep each encoded line within one 64-byte USB serial packet.
        for i in range(0, len(raw), 24):
            yield "PART " + raw[i:i+24].hex()
        yield "DISPLAY"
        return
    menu = state.get("food")
    if menu and menu["status"] != "demo":
        items = menu["items"][:20]
        yield f"MENU {menu['status']} {len(items)}"
        for item in items:
            # The installed P4 firmware accepts 44 ASCII characters for the restaurant.
            prefix = f"{item['rating']}/5  " if item.get("rating") else ""
            store = short(item["store"], 44 - len(prefix)) or "Restaurant"
            yield "ITEM {}|{}|{}|{}".format(item["paise"], short(item["dish"], 54) or "Dish",
                                            prefix + store,
                                            short(item["eta"], 20) or "ETA unavailable")
        yield "END"
    else:
        yield f"SCREEN {int(state['page'])}"


def main():
    import serial
    parser = argparse.ArgumentParser()
    parser.add_argument("port", help="ESP32-P4 console port, not the ReSpeaker")
    args = parser.parse_args()
    from serial.tools.list_ports import comports
    identity = None
    while True:
        try:
            device = next((p for p in comports() if p.device == args.port), None)
            if device and (not identity or device.serial_number == identity):
                identity = device.serial_number
                serve(serial, args.port)
        except (serial.SerialException, OSError) as exc:
            print("Display disconnected, reconnecting:", type(exc).__name__, flush=True)
        time.sleep(2)


def serve(serial, name):
    last = None
    retries = 0
    deadline = None
    port = serial.Serial(port=None, baudrate=115200, timeout=1, write_timeout=3)
    port.port = name
    port.dtr = port.rts = False
    with port:
        time.sleep(3)
        while True:
            while port.in_waiting:
                line = port.readline().decode("ascii", "ignore").strip()
                if last and line == "DISPLAYED " + last:
                    print("P4 confirmed display", flush=True)
                    deadline = None
                match = re.fullmatch(r"DECIDE ([0-9a-f]{16}) (approve|discard)", line)
                if match and match[1] == last:
                    body = json.dumps(dict(event=last, action=match[2])).encode()
                    try:
                        with urlopen(Request("http://127.0.0.1:8765/linkedin/decision",
                                     body, {"Content-Type": "application/json"}), timeout=35):
                            pass
                    except (URLError, TimeoutError):
                        port.write(b"DECISION_ERROR\n")
                        last = None
            try:
                with urlopen("http://127.0.0.1:8765/screen", timeout=2) as response:
                    state = json.load(response)
            except (URLError, TimeoutError):
                time.sleep(2)
                continue
            if last != state["event"]:
                retries = 0
            elif deadline is not None and time.monotonic() >= deadline and retries < 2:
                retries += 1
            else:
                time.sleep(0.5)
                continue
            for frame in frames(state):
                port.write((frame + "\n").encode())
                time.sleep(0.06)
            deadline = time.monotonic() + 2 if "research" in state else None
            print("Sent", state["tab"], flush=True)
            last = state["event"]
            time.sleep(0.5)


if __name__ == "__main__":
    main()
