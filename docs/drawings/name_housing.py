#!/usr/bin/env python3
# /// script
# requires-python = ">=3.9"
# dependencies = ["manifold3d", "matplotlib", "numpy"]
# ///
"""Put a name on the front of the 3D-printed Core Ink housing.

    uv run name_housing.py Sam                     letters and outline, as large as fits
    uv run name_housing.py Sam --colors 1          letters only, one colour
    uv run name_housing.py Sam --size 6            capitals 6 mm high
    uv run name_housing.py ""                      no name

Reads CoreInk_Name.3mf (or CoreInk_Name_front.3mf) beside this script, fills
the name in it and cuts the new one, 0.4 mm deep, mirrored: the front prints
face down. The name and its outline are parts of their own, so the slicer can
give each a colour. README.md has the details.

Copyright 2026, Frederik. GPL-3.0.
"""
import argparse
import os
import re
import sys
import zipfile

import manifold3d as m3
import matplotlib
matplotlib.use("Agg")
import numpy as np
from matplotlib.font_manager import FontProperties, get_font
from matplotlib.textpath import TextPath

HERE = os.path.dirname(os.path.abspath(__file__))
FRONT, NAME, OUTLINE = 2, 3, 4    # object ids in the template
MODEL = "3D/3dmodel.model"
SLIC3R = "Metadata/Slic3r_PE_model.config"
BAMBU = "Metadata/model_settings.config"

# Millimetres, from the front's lower left corner as printed.
DEPTH = 0.4                       # two layers of 0.2
OLD_NAME = (8.0, 2.6, 24.0, 12.4)  # x, y, width, height: covers the template's name
CENTRE = (20.0, 8.35)             # between the window and the bottom edge
CLEARANCE = 0.8                   # from the name to a screw hole, the window or an edge
MAX_AUTO_SIZE = 7.5
MIN_SIZE = 2.0
NOZZLE = 0.4


def solid(v, f):
    m = m3.Manifold(m3.Mesh(np.asarray(v, "f4"), np.asarray(f, "u4")))
    if m.status() != m3.Error.NoError:
        sys.exit("The template's housing is not a closed shape: %s" % m.status())
    return m


def read_object(model, oid):
    body = re.search(r'<object id="%d"[^>]*>(.*?)</object>' % oid, model, re.S)[1]
    v = re.findall(r'<vertex x="([^"]+)" y="([^"]+)" z="([^"]+)"', body)
    f = re.findall(r'<triangle v1="(\d+)" v2="(\d+)" v3="(\d+)"', body)
    return solid(np.array(v, float), np.array(f, int))


def write_object(model, oid, m):
    """The model text with this object's mesh replaced, and its triangle count."""
    q = m.to_mesh()
    v, f = np.array(q.vert_properties)[:, :3], np.array(q.tri_verts)
    mesh = ("<mesh><vertices>" + "".join('<vertex x="%.6g" y="%.6g" z="%.6g"/>' % tuple(x) for x in v)
            + "</vertices><triangles>"
            + "".join('<triangle v1="%d" v2="%d" v3="%d"/>' % tuple(x) for x in f)
            + "</triangles></mesh>")
    model, n = re.subn(r'(<object id="%d"[^>]*>(?:(?!</object>).)*?)<mesh>.*?</mesh>' % oid,
                       lambda g: g[1] + mesh, model, count=1, flags=re.S)
    assert n == 1
    return model, len(f)


def letters(text, font, size):
    """The text with capitals `size` mm high, mirrored, centred on 0,0."""
    def outline(s):
        polys = [np.array(p) for p in TextPath((0, 0), s, size=100, prop=font).to_polygons() if len(p) > 3]
        polys = [p[:-1] if np.allclose(p[0], p[-1]) else p for p in polys]
        area = sum(np.sum(p[:, 0] * np.roll(p[:, 1], -1) - np.roll(p[:, 0], -1) * p[:, 1]) for p in polys)
        return m3.CrossSection([p[::-1].copy() if area < 0 else p for p in polys])
    cap = outline("H").bounds()
    k = size / (cap[3] - cap[1])
    c = outline(text).scale((-k, k))
    # Corners a nozzle cannot make anyway, rounded a little.
    c = c.offset(-0.12, m3.JoinType.Round, 2, 48).offset(0.12, m3.JoinType.Round, 2, 48)
    b = c.bounds()
    return c.translate((-(b[0] + b[2]) / 2, -(b[1] + b[3]) / 2))


def grow(c, d):
    return c.offset(d, m3.JoinType.Round, 2, 48) if d else c


def parse_args():
    p = argparse.ArgumentParser(description="Put a name on the front of the 3D-printed Core Ink housing.")
    p.add_argument("name", help='the name; "" for a front without one')
    p.add_argument("--size", type=float, metavar="MM",
                   help="height of a capital letter (default: as large as fits, at most %g)" % MAX_AUTO_SIZE)
    p.add_argument("--colors", type=int, choices=(1, 2), default=2,
                   help="2: letters and an outline around them; 1: letters only (default: 2)")
    p.add_argument("--outline", type=float, default=0.8, metavar="MM",
                   help="width of the outline with --colors 2 (default: 0.8)")
    p.add_argument("--font", metavar="FILE", help="a .ttf or .otf file (default: DejaVu Sans Bold)")
    p.add_argument("--front-only", action="store_true", help="the front without the back")
    p.add_argument("-o", "--output", metavar="FILE", help="default: CoreInk_<name>.3mf in the current folder")
    p.add_argument("--preview", metavar="PNG", help="also draw the front as an image")
    a = p.parse_args()
    if a.size is not None and not a.size >= MIN_SIZE:
        p.error("--size must be at least %g mm" % MIN_SIZE)
    if a.colors == 2 and not a.outline >= NOZZLE:
        p.error("--outline must be at least %g mm; for no outline use --colors 1" % NOZZLE)
    if a.font and not os.path.isfile(a.font):
        p.error("no such font file: %s" % a.font)
    return a


def main():
    a = parse_args()
    name = " ".join(a.name.split())
    font = FontProperties(fname=a.font) if a.font else FontProperties(family="DejaVu Sans", weight="bold")
    template = os.path.join(HERE, "CoreInk_Name%s.3mf" % ("_front" if a.front_only else ""))
    out = a.output or "CoreInk_%s%s.3mf" % (re.sub(r"[^\w-]+", "_", name) or "blank",
                                            "_front" if a.front_only else "")
    if os.path.basename(out) in ("CoreInk_Name.3mf", "CoreInk_Name_front.3mf"):
        sys.exit("%s is this script's template; choose another file with -o" % os.path.basename(out))

    zin = zipfile.ZipFile(template)
    model = zin.read(MODEL).decode()
    front = read_object(model, FRONT)
    x0, y0 = front.bounding_box()[:2]
    front = front.translate((-x0, -y0, 0))
    x, y, w, h = OLD_NAME
    front += m3.Manifold.cube((w, h, DEPTH + 0.1)).translate((x, y, 0))

    text = outer = m3.CrossSection()
    if name:
        chars = get_font(a.font or matplotlib.font_manager.findfont(font)).get_charmap()
        missing = sorted({c for c in name if ord(c) not in chars and c != " "})
        if missing:
            sys.exit("The font has no %s; choose another with --font" % " ".join(missing))
        # Where the name may go: solid plate, in front of and behind it.
        room = grow(front.slice(DEPTH / 2) ^ front.slice(DEPTH + 0.2), -CLEARANCE)
        ring = a.outline if a.colors == 2 else 0

        def at(size):
            t = letters(name, font, size).translate(CENTRE)
            return t, grow(t, ring)

        def fits(size):
            return (at(size)[1] - room).area() < 1e-3

        lo, hi = 0.5, MAX_AUTO_SIZE if a.size is None else 30.0
        if fits(hi):
            lo = hi
        else:
            for _ in range(12):
                mid = (lo + hi) / 2
                lo, hi = (mid, hi) if fits(mid) else (lo, mid)
        largest = int(lo * 10) / 10
        if a.size is None and largest < MIN_SIZE:
            sys.exit("'%s' is too long: it would be under %g mm high" % (name, MIN_SIZE))
        size = a.size or largest
        if a.size and not fits(size):
            sys.exit("'%s' does not fit at %g mm; the largest is %.1f mm" % (name, size, largest))
        text, outer = at(size)
        print("'%s': capitals %.1f mm high, %s" % (name, size, "letters and outline" if ring else "letters only"))
        lost = 1 - grow(grow(text, -NOZZLE / 2), NOZZLE / 2).area() / text.area()
        if lost > 0.1:
            print("Warning: strokes thinner than a %g mm nozzle; the letters may not print well. "
                  "Try a larger size, a bolder font or a shorter name." % NOZZLE)

    parts = {FRONT: front}
    if name:
        parts[FRONT] = front - m3.CrossSection.extrude(outer, DEPTH + 1).translate((0, 0, -1))
        parts[NAME] = m3.CrossSection.extrude(text, DEPTH)
        if a.colors == 2:
            parts[OUTLINE] = m3.CrossSection.extrude(outer - text, DEPTH)

    slic3r, bambu = zin.read(SLIC3R).decode(), zin.read(BAMBU).decode()
    for oid in (FRONT, NAME, OUTLINE):
        if oid in parts:
            model, n = write_object(model, oid, parts[oid].translate((x0, y0, 0)))
            slic3r = re.sub(r'(<object id="%d">.*?lastid=")\d+' % oid, lambda g: g[1] + str(n - 1), slic3r, count=1)
        else:
            model = re.sub(r'<object id="%d".*?</object>' % oid, "", model, flags=re.S)
            model = model.replace('<component objectid="%d"/>' % oid, "")
            slic3r = re.sub(r'<object id="%d">.*?</object>' % oid, "", slic3r, flags=re.S)
            bambu = re.sub(r'<part id="%d".*?</part>' % oid, "", bambu, flags=re.S)
    changed = {MODEL: model, SLIC3R: slic3r, BAMBU: bambu}
    with zipfile.ZipFile(out, "w", zipfile.ZIP_DEFLATED) as z:
        for i in zin.infolist():
            z.writestr(i.filename, changed.get(i.filename) or zin.read(i))
    print("Written: %s" % out)
    if a.preview:
        preview(parts, a.preview)
        print("Written: %s" % a.preview)


def preview(parts, path):
    from matplotlib.figure import Figure
    from matplotlib.patches import PathPatch
    from matplotlib.path import Path
    fig = Figure(figsize=(5, 7))
    ax = fig.add_subplot()
    for oid, colour in ((FRONT, "#e8e2d4"), (OUTLINE, "#222222"), (NAME, "#e07020")):
        if oid not in parts:
            continue
        pts, codes = [], []
        for p in parts[oid].slice(DEPTH / 2).to_polygons():
            q = np.array(p) * (-1, 1)          # as seen, not as printed
            pts += [*q, q[0]]
            codes += [Path.MOVETO] + [Path.LINETO] * (len(q) - 1) + [Path.CLOSEPOLY]
        ax.add_patch(PathPatch(Path(pts, codes), facecolor=colour, edgecolor="black", linewidth=0.5))
    ax.set_xlim(-42, 2)
    ax.set_ylim(-2, 58)
    ax.set_aspect("equal")
    ax.axis("off")
    fig.savefig(path, dpi=100)


if __name__ == "__main__":
    main()
