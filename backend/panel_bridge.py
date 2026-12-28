"""Forward whitelisted public display fields to the P4 USB console."""
import argparse
import hashlib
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
    if "research" in state or "kitchen" in state:
        data = state.get("kitchen") or state["research"]
        text = data.get("p4_text", data["text"]) if data["status"] in ("loading", "error") else data["text"]
        mode = {"draft": 1, "posting": 2, "published": 3, "error": 3}.get(data["status"], 0)
        # The P4 console link is ASCII-only: emojis and other non-ASCII
        # characters become spaces so the draft stays readable on-device.
        text = "".join(c if c == "\n" or " " <= c <= "~" else " " for c in text)
        text = re.sub(r"[^\S\n]{2,}", " ", text).strip(" ")
        if not text or len(text) > 1500:
            text, mode = "Open the browser panel to review the full text.", 0
        if "kitchen" in state and state["page"] == 1 and data.get("view") == "ingredients":
            mode = 4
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


def display_frames(state, legacy_kitchen=False):
    if legacy_kitchen and "kitchen" in state:
        # Old firmware only accepts scrollable plain text on page 91.
        data = state["kitchen"]
        content = data["text"]
        if data.get("recipe"):
            title, _, rest = content.partition("\n\nINGREDIENTS\n")
            ingredients, _, steps = rest.partition("\n\nMETHOD\n")
            if steps:
                section = ("INGREDIENTS\n" + ingredients if data.get("view") == "ingredients"
                           else "STEPS\n" + steps)
                content = title + "\n\n" + section
        text = "KITCHEN\n" + content
        if len(text) > 1500:
            text = data["text"]
        state = {**state, "page": 91, "kitchen": {**data, "text": text}}
    yield from frames(state)


P4_SERIAL_SHA256 = "aabba7d74400de6c31f4c610f0522734712ee6288aa90d722b8b684d364541f5"


def main():
    import serial
    parser = argparse.ArgumentParser()
    parser.add_argument("port", help="ESP32-P4 console port or auto for the paired P4")
    parser.add_argument("--legacy-kitchen", action="store_true", help="Use the read-only News text view on older P4 firmware")
    args = parser.parse_args()
    from serial.tools.list_ports import comports
    identity = None
    while True:
        try:
            if args.port == "auto":
                matches = [p for p in comports() if p.serial_number and
                           hashlib.sha256(p.serial_number.upper().encode()).hexdigest() == P4_SERIAL_SHA256]
            else:
                matches = [p for p in comports() if p.device == args.port
                           and (not identity or (p.serial_number or "").upper() == identity)]
            if len(matches) == 1:
                device = matches[0]
                identity = (device.serial_number or "").upper()
                serve(serial, device.device, args.legacy_kitchen)
        except (serial.SerialException, OSError) as exc:
            print("Display disconnected, reconnecting:", type(exc).__name__, flush=True)
        time.sleep(2)


def map_ack(port, expected):
    deadline = time.monotonic() + 3
    while time.monotonic() < deadline:
        line = port.readline().strip()
        if line == expected:
            return
        if line.startswith((b"PIXELS ", b"DISPLAYED ")):
            raise ValueError(f"Expected {expected!r}, got {line[:40]!r}")
    raise ValueError(f"Timeout waiting for {expected!r}")


def transfer_map(port, state):
    import io
    from PIL import Image

    event = state["event"]
    data = state["maps"]
    label = short(data.get("message") or data["place"], 88)
    if data["status"] != "ready":
        port.write(f"MAP {event} {data['status']} {label}\n".encode())
        return
    with urlopen(f"http://127.0.0.1:8765/maps/{event}.jpg", timeout=3) as response:
        with Image.open(io.BytesIO(response.read())) as image:
            rgb = image.convert("RGB")
            if rgb.size != (512, 260):
                raise ValueError("Unexpected map size")
            pixels = bytearray()
            channels = iter(rgb.tobytes())
            for r, g, b in zip(channels, channels, channels):
                pixels.extend(((g & 28) << 3 | b >> 3, r & 248 | g >> 5))
    port.write(f"MAP {event} loading {label}\n".encode())
    # Pace USB writes with a device acknowledgement every 64 lines.
    for offset in range(0, len(pixels), 3328):
        chunk = pixels[offset:offset+3328]
        port.write(b"".join(b"PX " + chunk[i:i+52].hex().encode() + b"\n"
                            for i in range(0, len(chunk), 52)))
        port.write(b"MAP_ACK\n")
        map_ack(port, f"PIXELS {offset+len(chunk)}".encode())
    port.write(f"MAP_END {zlib.crc32(pixels):08x}\n".encode())
    map_ack(port, f"DISPLAYED {event}".encode())


def spots_view(port, state):
    data, event = state["maps"], state["event"]
    if data.get("view", "map") == "map":
        port.write(f"SPOT_BACK {event}\n".encode())
    else:
        places = data.get("spots", [])
        first = 5 if data["view"] == "second" else 0
        rows = places[first:first+5]
        notice = short(data.get("notice", ""), 88)
        port.write(f"SPOTS {event} {first} {len(rows)} {len(places)} {notice}\n".encode())
        for item in rows:
            label = short(item["name"], 68) or "Attraction"
            port.write(f"SPOT_ROW {short(item['rating'], 14)}|{label}\n".encode())
        port.write(f"SPOT_VIEW {event}\n".encode())
    map_ack(port, f"SPOT_SHOWN {event}".encode())
    print("P4 confirmed", data.get("view", "map"), flush=True)


def serve(serial, name, legacy_kitchen=False):
    last = None
    last_view = None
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
                spot = re.fullmatch(r"SPOT_ACTION ([0-9a-f]{16}) (20[567]|21[0-9])", line)
                if spot and last == spot[1]:
                    code = int(spot[2])
                    action = {205: "open", 206: "back", 207: "page"}.get(code, "select")
                    body = json.dumps(dict(event=last, action=action,
                                           index=code-210 if code >= 210 else None)).encode()
                    try:
                        with urlopen(Request("http://127.0.0.1:8765/maps/spots", body,
                                             {"Content-Type": "application/json"}), timeout=20):
                            pass
                    except (URLError, TimeoutError):
                        print("Place action unavailable", flush=True)
                if last and line == "MAP_GO " + last:
                    body = json.dumps(dict(event=last)).encode()
                    try:
                        with urlopen(Request("http://127.0.0.1:8765/maps", body,
                                     {"Content-Type": "application/json"}), timeout=40):
                            pass
                    except (URLError, TimeoutError):
                        last = None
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
            view = state.get("kitchen", {}).get("view")
            if "maps" in state:
                view = state["maps"].get("view", "map")
            if last != state["event"] or view != last_view:
                retries = 0
            elif deadline is not None and time.monotonic() >= deadline and retries < 2:
                retries += 1
            else:
                time.sleep(0.5)
                continue
            if "maps" in state:
                try:
                    if last != state["event"] or deadline is not None:
                        transfer_map(port, state)
                        if state["maps"]["status"] == "ready":
                            print("P4 confirmed map", flush=True)
                        if view != "map":
                            spots_view(port, state)
                    else:
                        spots_view(port, state)
                except (URLError, TimeoutError, ValueError) as exc:
                    print("Map transfer failed:", exc, flush=True)
                    if retries < 2:
                        last, last_view, deadline = state["event"], view, time.monotonic()+1
                        continue
                    port.write(f"MAP {state['event']} error Map transfer failed. Retry from panel.\n".encode())
                last, last_view, deadline = state["event"], view, None
                continue
            for frame in display_frames(state, legacy_kitchen):
                port.write((frame + "\n").encode())
                time.sleep(0.06)
            deadline = time.monotonic() + 2 if "research" in state or "kitchen" in state else None
            print("Sent", state["tab"], flush=True)
            last = state["event"]
            last_view = view
            time.sleep(0.5)


if __name__ == "__main__":
    main()
