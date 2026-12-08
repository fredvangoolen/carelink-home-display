"""Crop a KiCad SVG export to its drawing, on a white background."""
import re, sys, io
import cairosvg
from PIL import Image
src, dst = sys.argv[1], sys.argv[2]
svg = open(src).read()
m = re.search(r'viewBox="([-\d.]+) ([-\d.]+) ([-\d.]+) ([-\d.]+)"', svg)
vx, vy, vw, vh = map(float, m.groups())
W = 3000
png = cairosvg.svg2png(bytestring=svg.encode(), output_width=W)
im = Image.open(io.BytesIO(png)).convert("RGBA")
bbox = im.getchannel("A").getbbox()
s = vw / im.width
pad = 0.02 * vw
x0, y0 = vx + bbox[0] * s - pad, vy + bbox[1] * s - pad
w, h = (bbox[2] - bbox[0]) * s + 2 * pad, (bbox[3] - bbox[1]) * s + 2 * pad
svg = re.sub(r'width="[^"]+" height="[^"]+"', 'width="%dmm" height="%dmm"' % (w / vw * 297, h / vw * 297), svg, count=1)
svg = svg.replace(m.group(0), 'viewBox="%.0f %.0f %.0f %.0f"' % (x0, y0, w, h), 1)
i = svg.find(">", svg.find("<svg")) + 1
svg = svg[:i] + '\n<rect x="%.0f" y="%.0f" width="%.0f" height="%.0f" fill="#ffffff"/>' % (x0, y0, w, h) + svg[i:]
open(dst, "w").write(svg)
print(dst, "%.0f x %.0f mm" % (w / vw * 297, h / vw * 297))
