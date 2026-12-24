"""Adds the typography to the rendered frames and writes looping WebPs plus a still for reduced motion.

  python scripts/3d/compose.py <frames-dir> <ttf-dir> [scene ...] [--test]
"""
import glob
import os
import sys
from PIL import Image, ImageDraw, ImageFont

test = "--test" in sys.argv
FR, TTF, *only = [a for a in sys.argv[1:] if a != "--test"]
OUT = os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "..", "assets", "3d")
os.makedirs(OUT, exist_ok=True)
F = {"D": "bricolage-grotesque-latin-800-normal", "B": "bricolage-grotesque-latin-400-normal", "S": "instrument-serif-latin-400-italic",
     "M": "jetbrains-mono-latin-400-normal", "MB": "jetbrains-mono-latin-700-normal"}
font = lambda k, s: ImageFont.truetype(os.path.join(TTF, F[k] + ".ttf"), s)
PAPER, SOFT = "#f2efe9", "#c9c4bb"

CARDS = {
    "thriftelier": ("#ff8a5c", "AGENT SKILL", "Thriftelier", "Premium UI at thrift-store prices.",
                    ["An agent skill that designs web UI to a", "senior standard while a cheap-model", "squad writes most of the code."],
                    ["Claude Code", "Codex", "Cursor"]),
    "snugbolt": ("#8fb0ff", "WINDOWS APP", "Snugbolt", "Fast AI that stays home.",
                 ["A private AI chat and coding app for your", "own PC. Runs open models locally,", "no account, no telemetry."],
                 ["Rust", "Tauri", "llama.cpp"]),
    "sweeplark": ("#5fe3cd", "WINDOWS APP", "Sweeplark", "Small bird. Clean PC.",
                  ["A light PC cleaner, optimizer and health", "monitor with an offline AI assistant.", "It previews first and logs every change."],
                  ["Rust", "Tauri", "Svelte"]),
    "k4": ("#ff8a5c", "ANDROID + WINDOWS APP", "K4 Audio", "Your music. Every screen.",
           ["A free, ad-free music player for", "YouTube Music and JioSaavn, with", "lyrics, downloads and playlists."],
           ["Kotlin", "Compose", "Rust"]),
}


def spaced(d, xy, s, f, fill, sp, right=False):
    w = sum(d.textlength(c, f) + sp for c in s) - sp
    x = xy[0] - w if right else xy[0]
    for c in s:
        d.text((x, xy[1]), c, font=f, fill=fill); x += d.textlength(c, f) + sp


def overlay(name, W, H):
    im = Image.new("RGBA", (W, H)); d = ImageDraw.Draw(im)
    if name == "hero":
        grad = Image.linear_gradient("L").resize((W, 150)).point(lambda v: int(v * .72))
        im.paste((5, 4, 4, 255), (0, H - 150), grad)
        spaced(d, (48, 38), "hello, world. i'm", font("M", 21), PAPER, 1)
        spaced(d, (W - 48, 38), "BUILT IN DELHI", font("MB", 19), "#ff9a6b", 3, True)
        d.text((48, H - 86), "Independent developer", font=font("S", 50), fill=PAPER)
        spaced(d, (W - 48, H - 60), "APPS / AI TOOLS / AUTOMATION / WEB", font("M", 19), SOFT, 2, True)
        return im
    acc, kind, title, tag, body, tech = CARDS[name]
    spaced(d, (56, 54), kind, font("MB", 19), acc, 3)
    d.text((52, 76), title, font=font("D", 88), fill=PAPER)
    d.text((56, 186), tag, font=font("S", 38), fill=acc)
    for i, l in enumerate(body): d.text((56, 256 + i * 34), l, font=font("B", 25), fill=SOFT)
    x, f = 56, font("M", 19)
    for t in tech:
        w = d.textlength(t, f) + 32
        d.rounded_rectangle((x, 388, x + w, 426), 19, outline=acc + "99", width=2); d.text((x + 16, 394), t, font=f, fill=PAPER); x += w + 10
    return im


for name in only or ["hero", *CARDS]:
    fs = sorted(glob.glob(os.path.join(FR, name + "_*.png")))
    if test: fs = fs[len(fs) // 3:][:1]
    W, H = Image.open(fs[0]).size
    ov = overlay(name, W, H)
    m = Image.new("L", (W * 2, H * 2)); ImageDraw.Draw(m).rounded_rectangle((0, 0, W * 2 - 1, H * 2 - 1), 64, fill=255); m = m.resize((W, H), Image.LANCZOS)
    edge = Image.new("RGBA", (W, H)); ImageDraw.Draw(edge).rounded_rectangle((1, 1, W - 2, H - 2), 31, outline=(242, 239, 233, 40), width=2)
    out = []
    for p in fs:
        im = Image.open(p).convert("RGBA"); im.alpha_composite(ov); im.alpha_composite(edge); im.putalpha(m); out.append(im)
    out[len(out) // 3 if not test else 0].save(os.path.join(OUT, name + "-still.webp"), quality=86, method=6)
    if test: continue
    path = os.path.join(OUT, name + ".webp")
    out[0].save(path, save_all=True, append_images=out[1:], duration=50 if name == "hero" else 62, loop=0, quality=40 if name == "hero" else 64, method=4, minimize_size=False)
    print(name, len(out), "frames", round(os.path.getsize(path) / 1e6, 2), "MB", flush=True)
