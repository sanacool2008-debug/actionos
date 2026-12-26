"""Decode TRAINING blocks from a serial capture log into WAV files."""
import base64
import struct
import sys
from pathlib import Path

log = Path(sys.argv[1] if len(sys.argv) > 1 else "wake_scores.log")
out_dir = Path(sys.argv[2] if len(sys.argv) > 2 else "training_raw")
out_dir.mkdir(exist_ok=True)

SAMPLE_RATE = 16000
blocks = []
sums = []
in_block = False
chunks = []
pending_sum = None
for line in log.read_text(errors="replace").splitlines():
    if "TRAINING_SUM" in line:
        try:
            pending_sum = int(line.split("TRAINING_SUM", 1)[1].strip())
        except ValueError:
            pending_sum = None
        continue
    if "TRAINING_BEGIN" in line and "TD:" not in line:
        in_block = True
        chunks = []
        pending_sum = None
    elif in_block and "TD:" in line:
        payload = line.split("TD:", 1)[1]
        end_idx = payload.find("TRAINING_END")
        if end_idx >= 0:
            chunks.append(payload[:end_idx])
            in_block = False
            if chunks:
                blocks.append("".join(chunks))
                sums.append(pending_sum)
        else:
            chunks.append(payload)
    elif "TRAINING_END" in line:
        in_block = False
        if chunks:
            blocks.append("".join(chunks))
            sums.append(pending_sum)

existing = len(list(out_dir.glob("train_*.wav")))
ok = 0
for idx, b64 in enumerate(blocks):
    pcm = base64.b64decode(b64)
    if len(pcm) != SAMPLE_RATE * 10 * 2:
        print(f"skip truncated block {idx}: {len(pcm)} bytes")
        continue
    samples = struct.unpack(f"<{len(pcm)//2}h", pcm)
    if sums[idx] is not None and sum(samples) != sums[idx]:
        print(f"skip block {idx}: checksum mismatch")
        continue
    ok += 1
    wav_path = out_dir / f"train_{existing + idx:03d}.wav"
    with open(wav_path, "wb") as f:
        f.write(b"RIFF")
        f.write(struct.pack("<I", 36 + len(pcm)))
        f.write(b"WAVEfmt ")
        f.write(struct.pack("<IHHIIHH", 16, 1, 1, SAMPLE_RATE,
                            SAMPLE_RATE * 2, 2, 16))
        f.write(b"data")
        f.write(struct.pack("<I", len(pcm)))
        f.write(pcm)
    print(f"{wav_path} ({len(pcm)} bytes PCM, checksum OK)")

print(f"decoded {ok} verified block(s) of {len(blocks)}")
