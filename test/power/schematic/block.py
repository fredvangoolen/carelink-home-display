"""The Core Ink's power and wake structure as a block diagram (SVG), our own drawing."""
import sys

W, H = 1000, 620
out = []
def add(s): out.append(s)

POWER, CTRL, SIG, GREY = "#c0392b", "#1f5fa8", "#555555", "#9a9a9a"

def box(x, y, w, h, title, sub=(), fill="#ffffff", stroke="#333", tcol="#222"):
    add('<rect x="%d" y="%d" width="%d" height="%d" rx="8" fill="%s" stroke="%s" stroke-width="1.6"/>' % (x, y, w, h, fill, stroke))
    lines = [title] + list(sub)
    y0 = y + h / 2 - (len(lines) - 1) * 8 + 5
    for i, t in enumerate(lines):
        add('<text x="%d" y="%.0f" text-anchor="middle" font-size="%d"%s fill="%s">%s</text>'
            % (x + w / 2, y0 + i * 16, 15 if i == 0 else 12, ' font-weight="bold"' if i == 0 else "", tcol if i == 0 else "#555", t))

def line(pts, col, w=2.4, arrow=True, dash=False):
    d = "M" + " L".join("%d,%d" % p for p in pts)
    add('<path d="%s" fill="none" stroke="%s" stroke-width="%s"%s%s/>'
        % (d, col, w, ' stroke-dasharray="6 4"' if dash else "", ' marker-end="url(#a%s)"' % col[1:] if arrow else ""))

def label(x, y, t, col="#333", anchor="start", size=12):
    add('<text x="%d" y="%d" font-size="%d" fill="%s" text-anchor="%s">%s</text>' % (x, y, size, col, anchor, t))

add('<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 %d %d" width="%d" height="%d" font-family="Helvetica, Arial, sans-serif">' % (W, H, W, H))
add('<title>M5Stack Core Ink: power and wake-up, block diagram</title>')
add('<desc>Battery and USB feed a 5 V boost converter, then a 3.3 V buck converter for the ESP32, e-paper and RTC. A power switch enables the boost converter while PWR_TRIG is low: the power button, the RTC interrupt, GPIO12 or USB pull it low.</desc>')
add('<defs>' + "".join(
    '<marker id="a%s" viewBox="0 0 10 10" refX="9" refY="5" markerWidth="7" markerHeight="7" orient="auto-start-reverse">'
    '<path d="M0,0 L10,5 L0,10 z" fill="%s"/></marker>' % (c[1:], c) for c in (POWER, CTRL, SIG, GREY)) + '</defs>')
add('<rect width="%d" height="%d" fill="#ffffff"/>' % (W, H))
add('<text x="30" y="34" font-size="20" font-weight="bold" fill="#222">M5Stack Core Ink: power and wake-up</text>')

# power sources
box(30, 70, 150, 56, "USB-C", ["5 V in, serial"])
box(30, 170, 150, 56, "Charger", ["TP4057"])
box(30, 280, 150, 66, "Battery", ["390 mAh LiPo", "= header pin BAT"], fill="#fff4f2", stroke=POWER)
line([(105, 126), (105, 170)], POWER)
line([(105, 226), (105, 280)], POWER)
label(112, 153, "via D8, fuse", "#666", size=11)

# diode OR into the boost converter
box(240, 166, 140, 64, "Diodes", ["D9 from USB", "D10 from the battery"], fill="#fbfbfb")
line([(180, 198), (240, 198)], POWER)
line([(180, 313), (210, 313), (210, 214), (240, 214)], POWER)
label(186, 192, "USB", POWER, size=11)
label(186, 330, "battery, always", POWER, size=11)

box(420, 160, 150, 76, "Boost 5 V", ["SY7088", "on while EN is high"], fill="#fff4f2", stroke=POWER)
line([(380, 198), (420, 198)], POWER)
box(630, 160, 150, 76, "Buck 3.3 V", ["SY8089", "MCU_VDD rail"], fill="#fff4f2", stroke=POWER)
line([(570, 198), (630, 198)], POWER)
label(575, 190, "5 V", POWER, size=11)

# the 3.3 V loads
box(830, 70, 150, 56, "E-paper", ["1.54 in, SPI"])
box(830, 160, 150, 76, "ESP32-PICO-D4", ["the MCU; GPIO35 reads", "the battery voltage"], fill="#f2f6fc", stroke=CTRL)
box(830, 280, 120, 66, "RTC", ["BM8563", "on the battery"], fill="#f2f6fc", stroke=CTRL)
line([(780, 198), (830, 198)], POWER)
line([(805, 198), (805, 98), (830, 98)], POWER)
label(786, 216, "3.3 V", POWER, size=11)
# RTC power straight from the battery (drawn as a dashed line below everything)
line([(105, 346), (105, 370), (870, 370), (870, 346)], POWER, dash=True)
label(300, 364, "the RTC and its INT pull-up R38 run on the battery, whether the board is on or off", POWER, size=11)

# power switch
box(420, 430, 170, 76, "Power switch", ["Q4 + Q5", "EN high while PWR_TRIG low"], fill="#f2f6fc", stroke=CTRL)
line([(505, 430), (505, 236)], CTRL)
label(512, 290, "EN (PS_EN)", CTRL, size=11)
# what pulls PWR_TRIG low
box(30, 430, 150, 56, "Power button", ["also read on GPIO27"])
line([(180, 458), (420, 458)], CTRL)
label(190, 452, "pulls PWR_TRIG low", CTRL, size=11)
line([(915, 346), (915, 470), (590, 470)], CTRL)
label(600, 464, "RTC INT: low after an alarm", CTRL, size=11)
line([(968, 236), (968, 490), (590, 490)], CTRL)
label(600, 504, "GPIO12: the latch", CTRL, size=11)
line([(30, 98), (12, 98), (12, 580), (505, 580), (505, 506)], CTRL)
label(20, 574, "USB 5 V: holds the board on", CTRL, size=11)
# reads
line([(890, 280), (890, 236)], SIG)
label(884, 262, "INT on GPIO19, I2C", SIG, anchor="end", size=11)

# side switch and the rest
box(600, 520, 170, 56, "Side switch", ["GPIO37/38/39 only"], fill="#fbfbfb", stroke=GREY, tcol="#555")
line([(770, 548), (812, 548), (812, 224), (830, 224)], GREY)
box(600, 60, 180, 70, "Also on the board", ["USB serial (CP2104), buzzer,", "LED, Grove, expansion bus"], fill="#fbfbfb", stroke=GREY, tcol="#555")

label(30, 612, "Drawn from M5Stack's published schematic and documentation; only the power and wake-up paths in detail.", "#777", size=11)
add('</svg>')
open(sys.argv[1], "w").write("\n".join(out) + "\n")
