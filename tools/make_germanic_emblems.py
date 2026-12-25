#!/usr/bin/env python3
"""Provisional art of the Germanic civs (cimb, sueb, cher): struct textures from the forum atlases, session
background circle, player emblem, waypoint banner and garrison flag, in the layouts of the other civs.

Motifs: cimb = Nordic sun wheel, sueb = Suebian knot, cher = stag antlers (Cherusci, from *herut*, stag).

Usage: python3 tools/make_germanic_emblems.py [folder with the forum atlases]
The atlases are only needed to rebuild structural/<civ>/struct.png.
"""
import math
import sys
from pathlib import Path

import numpy as np
from PIL import Image, ImageDraw, ImageFilter

sys.path.insert(0, str(Path(__file__).resolve().parent))
from make_hiber_emblems import noise  # noqa: E402

MOD = Path(__file__).resolve().parent.parent
SKINS, SESSION = MOD / "art/textures/skins", MOD / "art/textures/ui/session"
ATLAS = {"cimb": "*texturasEscandinavFINAIS*.png", "sueb": "*texturasgermaFINAIS*.png", "cher": "*texturasQuerusPROVAS*.png"}
CLOTH = {"cimb": (92, 22, 22), "sueb": (24, 34, 86), "cher": (34, 64, 28)}
NAME = {"cimb": "Cimbrian", "sueb": "Suebian", "cher": "Cheruscan"}


def motif(civ, size, width, color):
    """The mark of the civ, drawn at 4x and reduced."""
    big = size * 4
    im = Image.new("RGBA", (big, big), (0, 0, 0, 0))
    d = ImageDraw.Draw(im)
    c, R, w = big / 2, big * 0.40, int(width * 4)

    def stroke(points):
        pts = [(c + R * x, c - R * y) for x, y in points]
        d.line(pts, fill=color, width=w, joint="curve")
        for x, y in (pts[0], pts[-1]):
            d.ellipse([x - w / 2, y - w / 2, x + w / 2, y + w / 2], fill=color)

    def arc(cx, cy, r, a0, a1, n=60):
        return [(cx + r * math.cos(math.radians(a)), cy + r * math.sin(math.radians(a))) for a in np.linspace(a0, a1, n)]

    if civ == "cimb":
        stroke(arc(0, 0, 1, 0, 360, 120))
        stroke(arc(0, 0, 0.3, 0, 360, 80))
        for a in range(0, 360, 90):
            x, y = math.cos(math.radians(a)), math.sin(math.radians(a))
            stroke([(0.3 * x, 0.3 * y), (x, y)])
    elif civ == "sueb":
        stroke([(1.05 * math.sin(t) * 0.95, 0.62 * math.sin(2 * t)) for t in np.linspace(0, 2 * math.pi, 160)])
        stroke([(0.62 * math.sin(2 * t), 0.95 * math.sin(t)) for t in np.linspace(0, 2 * math.pi, 160)])
    else:
        for s in (-1, 1):
            stroke([(s * x, y) for x, y in [(0.10, -0.55), (0.18, -0.2), (0.45, 0.05), (0.72, 0.35), (0.78, 0.7), (0.62, 1.0)]])
            stroke([(s * x, y) for x, y in [(0.22, -0.14), (0.16, 0.15), (0.22, 0.42)]])
            stroke([(s * x, y) for x, y in [(0.45, 0.05), (0.40, 0.4), (0.44, 0.68)]])
            stroke([(s * x, y) for x, y in [(0.72, 0.35), (0.95, 0.45), (1.05, 0.68)]])
        stroke([(-0.16, -0.5), (-0.22, -0.68), (0, -1.0), (0.22, -0.68), (0.16, -0.5), (-0.16, -0.5)])
    return im.resize((size, size), Image.LANCZOS)


def background_circle(civ):
    S = 512
    base = 0.17 + 0.05 * noise(S, 1, 2.5) + 0.03 * noise(S, 2, 8)
    rgb = np.stack([base * 255, base * 255, base * 242], -1)
    yy, xx = np.mgrid[0:S, 0:S]
    r = np.hypot(xx - S / 2 + 0.5, yy - S / 2 + 0.5)
    alpha = np.clip((S / 2 - r) * 2, 0, 1) * 255
    rgb *= (1 - 0.25 * (r / (S / 2)) ** 3)[..., None]
    mark = np.zeros((S, S))
    m = np.asarray(motif(civ, 380, 20, (255, 255, 255, 255)).split()[3]).astype(float) / 255
    mark[66:446, 66:446] = m
    shadow = np.roll(np.roll(mark, 3, 0), 3, 1)
    rgb = rgb * (1 - 0.35 * shadow[..., None]) + 38 * mark[..., None]
    out = np.dstack([np.clip(rgb, 0, 255), alpha]).astype(np.uint8)
    Image.fromarray(out, "RGBA").save(SESSION / f"icons/bkg/background_circle_{civ}.png")


def emblem(civ):
    """Player emblem, 128 px: bronze disc with the engraved mark."""
    S = 512
    n = noise(S, 7, 1.5)
    yy, xx = np.mgrid[0:S, 0:S]
    r = np.hypot(xx - S / 2, yy - S / 2) / (S / 2)
    light = 1.12 - 0.35 * (xx + yy) / (2 * S)
    disc = (0.75 + 0.35 * n) * light
    col = np.stack([disc * 176, disc * 126, disc * 62], -1)
    rim = (r > 0.86)
    col[rim] *= 0.62
    im = Image.fromarray(np.dstack([np.clip(col, 0, 255), np.clip((0.97 - r) * 80, 0, 1) * 255]).astype(np.uint8), "RGBA")
    dark = motif(civ, 420, 24, (48, 28, 12, 255))
    im.alpha_composite(dark.filter(ImageFilter.GaussianBlur(3)), (50, 50))
    im.alpha_composite(motif(civ, 420, 18, (246, 214, 140, 255)), (46, 46))
    im.resize((128, 128), Image.LANCZOS).save(SESSION / f"portraits/emblems/emblem_{civ}.png")


def banner(civ):
    im = Image.open(SKINS / "props/banner_numi.png").convert("RGBA")
    x0, y0, x1, y1 = 4, 4, 236, 218                              # cloth area of banner_numi
    w, h = x1 - x0, y1 - y0
    n = noise(max(w, h), 3, 0.8)[:h, :w]
    cloth = np.stack([c * (0.8 + 0.5 * n) for c in CLOTH[civ]] + [np.full_like(n, 255)], -1).astype(np.uint8)
    im.paste(Image.fromarray(cloth, "RGBA"), (x0, y0))
    d = ImageDraw.Draw(im)
    gold = (196, 150, 62, 255)
    for y in (y0 + 10, y1 - 12):
        d.rectangle([x0 + 6, y - 3, x1 - 6, y + 3], outline=gold, width=2)
    im.alpha_composite(motif(civ, 150, 6.5, gold), (x0 + (w - 150) // 2, y0 + (h - 150) // 2))
    im.save(SKINS / f"props/banner_{civ}.png")


def garrison_flag(civ):
    """The light parts take the player colour, like garrison_flag_moch."""
    im = Image.open(SKINS / "props/garrison_flag_moch.png").convert("RGBA")
    field = Image.new("RGBA", (128, 112), (120, 120, 120, 255))
    ImageDraw.Draw(field).rectangle([3, 3, 124, 108], outline=(235, 235, 235, 255), width=5)
    field.alpha_composite(motif(civ, 92, 5, (240, 240, 240, 255)), (18, 10))
    im.paste(field, (0, 0))
    im.save(SKINS / f"props/garrison_flag_{civ}.png")


def actors(civ):
    common = MOD / "art/actors/props/special/common"
    for src, dst in ((f"{common}/hiber_waypoint_flag.xml", f"{common}/{civ}_waypoint_flag.xml"),
                     (f"{common}/garrison_flag_hiber.xml", f"{common}/garrison_flag_{civ}.xml")):
        text = Path(src).read_text(encoding="utf-8")
        Path(dst).write_text(text.replace("_hiber.png", f"_{civ}.png").replace("Hibernian", NAME[civ]), encoding="utf-8")


def struct(civ, folder):
    src = next(Path(folder).glob(ATLAS[civ]))
    out = SKINS / f"structural/{civ}/struct.png"
    out.parent.mkdir(parents=True, exist_ok=True)
    Image.open(src).convert("RGB").resize((2048, 1024), Image.LANCZOS).convert("RGBA").save(out, optimize=True)


if __name__ == "__main__":
    for c in ATLAS:
        if len(sys.argv) > 1:
            struct(c, sys.argv[1])
        if c != "sueb":                      # the Suebi have their own circle and emblem
            background_circle(c)
            emblem(c)
        banner(c)
        garrison_flag(c)
        actors(c)
    print("ok")
