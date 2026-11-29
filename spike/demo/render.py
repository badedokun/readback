#!/usr/bin/env python3
"""Render a record.py recording to an MP4 (with sound) and a poster PNG.

The terminal is replayed through a terminal emulator (pyte) frame by frame; a caption bar
shows who is speaking. Audio is Readback's own speech and tone, and the spoken answer, each
placed at the time it happened.

Usage: python3 spike/demo/render.py <recording-dir> <out.mp4>
Needs: ffmpeg, and Python packages pyte and Pillow (e.g. in a venv:
       pip install pyte==0.8.2 pillow==12.2.0).
"""
import json, subprocess, sys, tempfile
from datetime import datetime
from pathlib import Path

import pyte
from PIL import Image, ImageDraw, ImageFont

REC = Path(sys.argv[1]).resolve()
OUT = Path(sys.argv[2]).resolve()
FPS = 15
W, H = 1280, 720
FONT = "/System/Library/Fonts/Menlo.ttc"
BG, FG = (24, 24, 27), (228, 228, 231)
# Account details Claude Code prints that a public video must not show. Replaced with
# spaces of the same length, so the byte offsets and the layout stay the same.
REDACT = [b"\xc2\xb7 Claude Ultra", b"\xc2\xb7 Claude Max", b"\xc2\xb7 Claude Pro"]
NEVER_SHOWN = [Path.home().name]            # the user name: the render fails if it appears

# Glyphs Claude Code uses that Menlo lacks, drawn as the nearest Menlo has.
GLYPHS = {"\u23fa": "\u25cf", "\u23bf": "\u2514", "\u273b": "*", "\u273d": "*", "\u2722": "*", "\u00b7": "\u00b7", "\u23f8": "\u2016"}

PALETTE = {"black": (39, 39, 42), "red": (248, 113, 113), "green": (74, 222, 128), "brown": (250, 204, 21),
           "yellow": (250, 204, 21), "blue": (96, 165, 250), "magenta": (232, 121, 249), "cyan": (34, 211, 238),
           "white": (228, 228, 231), "default": None}


class Screen(pyte.Screen):
    # pyte 0.8.2 rejects some private-mode sequences Claude Code sends.
    def report_device_status(self, *a, **k): pass

    def select_graphic_rendition(self, *a, **k):
        k.pop("private", None)
        super().select_graphic_rendition(*a, **k)


def colour(c, fallback):
    if c in PALETTE:
        return PALETTE[c] or fallback
    if isinstance(c, str) and len(c) == 6:
        try:
            return tuple(int(c[i:i + 2], 16) for i in (0, 2, 4))
        except ValueError:
            pass
    return fallback


meta = json.loads((REC / "meta.json").read_text())
cols, rows = meta["cols"], meta["rows"]
t0, t1 = meta["t_start"], meta["t_end"]
chunks = [json.loads(l) for l in (REC / "tty.jsonl").read_text().splitlines() if l]
stream = b"".join(c["b"].encode("latin1") for c in chunks)
for r in REDACT:
    stream = stream.replace(r, b" " * len(r))
ends, pos = [], 0
for c in chunks:
    pos += len(c["b"].encode("latin1"))
    ends.append((c["t"], pos))

said = [json.loads(l) for l in (REC / "events.jsonl").read_text().splitlines() if l]
log = [json.loads(l) for l in (REC / "data" / "readback.log").read_text().splitlines() if l]
iso = lambda s: datetime.fromisoformat(s.replace("Z", "+00:00")).timestamp()
listens = [iso(e["ts"]) for e in log if e["ev"] == "permission.listening"]
answer = REC / "answer.aiff"
ans_dur = float(subprocess.run(["afinfo", str(answer)], capture_output=True, text=True).stdout.split("estimated duration: ")[1].split()[0])
# The fake microphone plays answer.raw from the start of each window; it has 0.7 s of lead silence.
answers = [{"t": t + 0.7, "dur": ans_dur - 0.0, "file": str(answer), "text": "Go ahead."} for t in listens]

captions = [(e["t"], e["t"] + e["dur"], "READBACK", e["text"].strip()) for e in said if e["kind"] == "say"]
captions += [(a["t"], a["t"] + a["dur"], "YOU", a["text"]) for a in answers]
captions += [(e["t"], e["t"] + 1.2, "TONE", "approved") for e in said if e["kind"] == "tone"]

font = ImageFont.truetype(FONT, 18)
bold = ImageFont.truetype(FONT, 18, index=1)
cap_font = ImageFont.truetype(FONT, 22)
cw = font.getbbox("M")[2]
ch = 22
ox, oy = (W - cw * cols) // 2, 14

# Poster: one second into Readback's first spoken prompt.
first = min((c[0] for c in captions if c[2] == "READBACK"), default=t0)
poster = int((first - t0 + 1.0) * FPS)

screen = Screen(cols, rows)
feed = pyte.ByteStream(screen)
fed = 0
frames = Path(tempfile.mkdtemp(prefix="rb-frames-"))
n_frames = int((t1 - t0) * FPS) + FPS     # one more second on the last frame
for i in range(n_frames):
    t = t0 + i / FPS
    upto = max([p for (ct, p) in ends if ct <= t], default=0)
    if upto > fed:
        feed.feed(stream[fed:upto])
        fed = upto
    text = "\n".join(screen.display)
    for word in NEVER_SHOWN:
        if word and word in text:
            sys.exit(f"frame {i}: '{word}' is on screen; add it to REDACT or change the recording")
    img = Image.new("RGB", (W, H), BG)
    d = ImageDraw.Draw(img)
    for y in range(rows):
        line = screen.buffer[y]
        for x in range(cols):
            c = line[x]
            if c.data in (" ", "") and c.bg == "default":
                continue
            fg = colour(c.fg, FG)
            bg = colour(c.bg, None)
            if c.reverse:
                fg, bg = (bg or BG), fg
            px, py = ox + x * cw, oy + y * ch
            if bg:
                d.rectangle([px, py, px + cw, py + ch], fill=bg)
            d.text((px, py), GLYPHS.get(c.data, c.data), font=bold if c.bold else font, fill=fg)
    # Caption bar: who is speaking.
    now = [c for c in captions if c[0] <= t < c[1]]
    d.rectangle([0, H - 64, W, H], fill=(9, 9, 11))
    if now:
        who, words = now[-1][2], now[-1][3]
        tag = {"READBACK": ((250, 204, 21), "Readback says"), "YOU": ((96, 165, 250), "You say"),
               "TONE": ((74, 222, 128), "Tone")}[who]
        d.rounded_rectangle([24, H - 50, 24 + 16 + len(tag[1]) * 13, H - 14], 8, fill=tag[0])
        d.text((32, H - 46), tag[1], font=cap_font, fill=(9, 9, 11))
        d.text((48 + len(tag[1]) * 13, H - 46), f"“{words}”" if who != "TONE" else "approved", font=cap_font, fill=FG)
    img.save(frames / f"{i:05d}.png")
    if i == poster:
        img.save(OUT.with_suffix(".png"))

# Audio: every sound at its offset, mixed.
sounds = [e for e in said] + answers
inputs, filters = [], []
for k, s in enumerate(sounds):
    inputs += ["-i", s["file"]]
    ms = max(0, int((s["t"] - t0) * 1000))
    filters.append(f"[{k + 1}:a]adelay={ms}|{ms},aformat=channel_layouts=stereo[a{k}]")
mix = "".join(f"[a{k}]" for k in range(len(sounds)))
filters.append(f"{mix}amix=inputs={len(sounds)}:normalize=0[aout]")
subprocess.run(["ffmpeg", "-y", "-loglevel", "error", "-framerate", str(FPS), "-i", str(frames / "%05d.png"), *inputs,
                "-filter_complex", ";".join(filters), "-map", "0:v", "-map", "[aout]",
                "-c:v", "libx264", "-pix_fmt", "yuv420p", "-crf", "28", "-preset", "slow",
                "-c:a", "aac", "-b:a", "96k", "-shortest", str(OUT)], check=True)
print(f"{OUT} ({OUT.stat().st_size // 1024} KB, {n_frames / FPS:.1f} s), poster {OUT.with_suffix('.png')}")
