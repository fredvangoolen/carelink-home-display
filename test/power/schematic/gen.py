"""Generate two KiCad schematics: excerpts of the M5Stack Core Ink's power
and wake circuitry, redrawn with standard symbols. Connections and values
from M5Stack's schematic; layout our own. Grid unit U = 2.54 mm."""
import math, re, sys, uuid as _uuid
import kilib

U = 2.54
def uid(): return str(_uuid.uuid4())
def mm(v): return round(v * U, 4)


CUSTOM = {
    # name: (box half-width, half-height in units, [(num, name, side, offset)])
    "SY7088": (3, 3, [("6", "IN", "L", 2), ("3", "EN", "L", -2), ("1", "LX", "T", -1),
                      ("7", "OUT", "R", 2), ("5", "FB", "R", -2), ("4", "GND", "B", 0)]),
    "SY8089": (3, 3, [("4", "IN", "L", 2), ("1", "EN", "L", -2),
                      ("3", "SW", "R", 2), ("5", "FB", "R", -2), ("2", "GND", "B", 0)]),
}

def custom_symbol(name, hw, hh, pins, lib="coreink"):
    out = ['(symbol "%s:%s" (pin_names (offset 1.016)) (exclude_from_sim no) (in_bom yes) (on_board yes)' % (lib, name),
           '(property "Reference" "U" (at 0 %s 0) (effects (font (size 1.27 1.27))))' % mm(hh + 1),
           '(property "Value" "%s" (at 0 %s 0) (effects (font (size 1.27 1.27))))' % (name, mm(-hh - 1)),
           '(property "Footprint" "" (at 0 0 0) (effects (font (size 1.27 1.27)) (hide yes)))',
           '(property "Datasheet" "" (at 0 0 0) (effects (font (size 1.27 1.27)) (hide yes)))',
           '(symbol "%s_0_1" (rectangle (start %s %s) (end %s %s) (stroke (width 0.254) (type default)) (fill (type background))))'
           % (name, mm(-hw), mm(hh), mm(hw), mm(-hh)),
           '(symbol "%s_1_1"' % name]
    for num, pname, side, off in pins:
        if side == "L":   x, y, a = -hw - 1, off, 0
        elif side == "R": x, y, a = hw + 1, off, 180
        elif side == "T": x, y, a = off, hh + 1, 270
        else:             x, y, a = off, -hh - 1, 90
        out.append('(pin passive line (at %s %s %d) (length 2.54) (name "%s" (effects (font (size 1.27 1.27)))) '
                   '(number "%s" (effects (font (size 1.27 1.27)))))' % (mm(x), mm(y), a, pname, num))
    out.append('))')
    return "\n".join(out), {num: (pname, mm(x2), mm(y2)) for (num, pname, x2, y2) in
                            [(n, p, *(( -hw - 1, o) if s == "L" else (hw + 1, o) if s == "R" else (o, hh + 1) if s == "T" else (o, -hh - 1)))
                             for n, p, s, o in pins]}


class Sheet:
    def __init__(self, project, title, comments):
        self.project, self.title, self.comments = project, title, comments
        self.root = uid()
        self.libs = {}       # lib_id -> (text, pins)
        self.items = []
        self.syms = {}

    def lib(self, lib, name):
        lid = "%s:%s" % (lib, name)
        if lid not in self.libs:
            if lib == "coreink":
                hw, hh, pins = CUSTOM[name] if name in CUSTOM else self.esp
                txt, p = custom_symbol(name, hw, hh, pins)
            else:
                t = kilib.get(lib, name)
                p = kilib.pins(t)
                txt = t.replace('(symbol "%s"' % name, '(symbol "%s"' % lid, 1)
            self.libs[lid] = (txt, p)
        return lid

    def place(self, lib, name, ref, value, x, y, rot=0, mirror=None, fields=None, show_ref=True, hide_value=False):
        lid = self.lib(lib, name)
        pins = self.libs[lid][1]
        X, Y = mm(x), mm(y)
        def tf(px, py):
            if mirror == "x": py = -py
            if mirror == "y": px = -px
            r = math.radians(rot)
            qx = px * math.cos(r) - py * math.sin(r)
            qy = px * math.sin(r) + py * math.cos(r)
            return (round(X + qx, 4), round(Y - qy, 4))
        pinpos = {n: tf(px, py) for n, (nm, px, py) in pins.items()}
        # field placement: beside the body
        if fields is None:
            if rot in (90, 270) and name in ("R", "C", "L", "Polyfuse"):
                fields = ((0, -1.6, 0, "center"), (0, 1.8, 0, "center"))
            elif name in ("D", "D_Schottky", "Crystal", "SW_Push") and rot in (0, 180):
                fields = ((0, -1.8, 0, "center"), (0, 1.9, 0, "center"))
            elif name in ("SW_Push",):
                fields = ((1.2, -0.4, 0, "left"), (1.2, 0.5, 0, "left"))
            elif name in ("Q_PMOS", "Q_NMOS"):
                fields = ((1.6, -0.4, 0, "left"), (1.6, 0.5, 0, "left"))
            elif lib == "coreink":
                hh = (CUSTOM[name] if name in CUSTOM else self.esp)[1]
                fields = ((0, -(hh + 2.4), 0, "center"), (0, -(hh + 1.2), 0, "center"))
            elif name.startswith("PCF"):
                fields = ((2.0, -5.6, 0, "left"), (2.0, -4.7, 0, "left"))
            else:
                fields = ((0.9, -0.3, 0, "left"), (0.9, 0.6, 0, "left"))
        self.syms[ref] = pinpos
        self.items.append(("sym", lid, ref, value, X, Y, rot, mirror, fields, pins, show_ref, hide_value))
        return pinpos

    def pin(self, ref, num): return self.syms[ref][num]
    def P(self, x, y): return (mm(x), mm(y))

    def wire(self, *pts):
        pts = [p if isinstance(p[0], float) and False else p for p in pts]
        for a, b in zip(pts, pts[1:]):
            self.items.append(("wire", a, b))

    def junction(self, p): self.items.append(("junction", p))
    def nc(self, p): self.items.append(("nc", p))
    def label(self, name, p, angle=0): self.items.append(("label", name, p, angle))
    def text(self, s, p, size=1.27, bold=False): self.items.append(("text", s, p, size, bold))
    def gnd(self, p, n=[0]):
        n[0] += 1
        self.place("power", "GND", "#PWR%02d" % n[0], "GND", p[0] / U, p[1] / U, fields=((0, 3.2, 0, "center"),) * 2, show_ref=False)
    def flag(self, p, n=[0]):
        n[0] += 1
        self.place("power", "PWR_FLAG", "#FLG%02d" % n[0], "PWR_FLAG", p[0] / U, p[1] / U, fields=((0, -3.0, 0, "center"),) * 2, show_ref=False, hide_value=True)

    def write(self, path):
        o = ['(kicad_sch (version 20250114) (generator "eeschema") (generator_version "9.0")',
             '(uuid "%s") (paper "A4")' % self.root,
             '(title_block (title "%s") (company "Redrawn excerpt, not M5Stack\'s drawing")' % self.title]
        for i, c in enumerate(self.comments, 1):
            o.append('(comment %d "%s")' % (i, c))
        o.append(')')
        o.append('(lib_symbols')
        for lid, (txt, _) in self.libs.items():
            o.append(txt)
        o.append(')')
        for it in self.items:
            k = it[0]
            if k == "wire":
                (ax, ay), (bx, by) = it[1], it[2]
                o.append('(wire (pts (xy %s %s) (xy %s %s)) (stroke (width 0) (type default)) (uuid "%s"))' % (ax, ay, bx, by, uid()))
            elif k == "junction":
                o.append('(junction (at %s %s) (diameter 0) (color 0 0 0 0) (uuid "%s"))' % (*it[1], uid()))
            elif k == "nc":
                o.append('(no_connect (at %s %s) (uuid "%s"))' % (*it[1], uid()))
            elif k == "label":
                _, name, (x, y), a = it
                just = {0: "left bottom", 180: "right bottom", 90: "left bottom", 270: "right bottom"}[a]
                o.append('(label "%s" (at %s %s %d) (effects (font (size 1.27 1.27)) (justify %s)) (uuid "%s"))' % (name, x, y, a, just, uid()))
            elif k == "text":
                _, s, (x, y), size, bold = it
                o.append('(text "%s" (exclude_from_sim no) (at %s %s 0) (effects (font (size %s %s)%s) (justify left)) (uuid "%s"))'
                         % (s, x, y, size, size, " (bold yes)" if bold else "", uid()))
            elif k == "sym":
                _, lid, ref, value, X, Y, rot, mirror, fields, pins, show_ref, hide_value = it
                o.append('(symbol (lib_id "%s") (at %s %s %d)%s (unit 1) (exclude_from_sim no) (in_bom yes) (on_board yes) (dnp no) (uuid "%s")'
                         % (lid, X, Y, rot, " (mirror %s)" % mirror if mirror else "", uid()))
                if fields:
                    (rx, ry, ra, rj), (vx, vy, va, vj) = fields
                    rpos, vpos = (X + mm(rx), Y + mm(ry)), (X + mm(vx), Y + mm(vy))
                else:
                    rpos, vpos, rj, vj = (X, Y - mm(5)), (X, Y + mm(5)), "center", "center"
                jr = "" if rj == "center" else " (justify %s)" % rj
                jv = "" if vj == "center" else " (justify %s)" % vj
                fa = rot if rot in (90, 270) else 0
                o.append('(property "Reference" "%s" (at %s %s %d) (effects (font (size 1.27 1.27))%s%s))'
                         % (ref, round(rpos[0], 4), round(rpos[1], 4), fa, jr, "" if show_ref else " (hide yes)"))
                o.append('(property "Value" "%s" (at %s %s %d) (effects (font (size 1.27 1.27))%s%s))'
                         % (value, round(vpos[0], 4), round(vpos[1], 4), fa, jv, " (hide yes)" if hide_value else ""))
                o.append('(property "Footprint" "" (at %s %s 0) (effects (font (size 1.27 1.27)) (hide yes)))' % (X, Y))
                o.append('(property "Datasheet" "" (at %s %s 0) (effects (font (size 1.27 1.27)) (hide yes)))' % (X, Y))
                for n in pins:
                    o.append('(pin "%s" (uuid "%s"))' % (n, uid()))
                o.append('(instances (project "%s" (path "/%s" (reference "%s") (unit 1)))))' % (self.project, self.root, ref))
        o.append('(sheet_instances (path "/" (page "1")))')
        o.append(')')
        open(path, "w").write("\n".join(o) + "\n")


def esp_excerpt(sh, pins, x, y, ref="U1"):
    """The ESP32's side: one box with the GPIOs this sheet uses (pin numbers =
    GPIO numbers, not the package's)."""
    n = len(pins)
    hh = n + 1
    sh.esp = (6, hh, [(str(g), "GPIO%d" % g, "L", hh - 1 - 2 * i) for i, g in enumerate(pins)])
    CUSTOM["ESP32_" + "_".join(map(str, pins))] = sh.esp
    return sh.place("coreink", "ESP32_" + "_".join(map(str, pins)), ref, "ESP32-PICO-D4 (excerpt)", x, y)


# ======================================================================
# Sheet 1: power path and power switch
# ======================================================================
def sheet_power(path):
    s = Sheet("coreink-power-excerpt", "M5Stack Core Ink: power path and power switch",
              ["Connections and values from M5Stack's Core Ink schematic; layout and drawing our own.",
               "Omitted: decoupling capacitors, the TP4057 charger, the 5 V bus output.",
               "ESP32 pins are numbered by GPIO. PWR_TRIG continues on sheet 2."])
    P = s.P
    s.text("Battery and USB into the boost converter", P(8, 8), 1.6, True)
    # USB_5V -> D8 -> FU1 -> CHG -> D9 -> BST_IN
    d8 = s.place("Device", "D", "D8", "1N5819", 13, 12, rot=180)
    s.label("USB_5V", P(8, 12)); s.wire(P(8, 12), d8["2"])
    s.wire(d8["1"], P(17, 12))
    fu = s.place("Device", "Polyfuse", "FU1", "PTC 1A", 17, 14.5, fields=((1.0, -0.3, 0, "left"), (1.0, 0.7, 0, "left")))
    s.wire(P(17, 12), fu["1"])
    d9 = s.place("Device", "D", "D9", "1N5819", 22, 17, rot=180)
    s.wire(fu["2"], P(17, 17), d9["2"])
    s.label("CHG", P(17, 17), 180)
    s.text("to the charger", P(11.5, 18.4), 1.0)
    d10 = s.place("Device", "D_Schottky", "D10", "SS34", 22, 22, rot=180)
    s.label("SYS_BAT", P(8, 22)); s.wire(P(8, 22), d10["2"])
    s.text("battery + (header pin BAT)", P(8, 23.3), 1.0)
    s.wire(d9["1"], P(27, 17)); s.wire(d10["1"], P(27, 22), P(27, 17))
    s.junction(P(27, 17))
    s.label("BST_IN", P(27, 22), 0)

    # boost: SY7088
    s.text("5 V boost, always fed from the battery", P(33, 8), 1.6, True)
    u5 = s.place("coreink", "SY7088", "U5", "SY7088", 42, 19)
    s.wire(P(27, 17), P(31, 17), u5["6"])
    s.junction(P(31, 17))
    l2 = s.place("Device", "L", "L2", "2.2uH", 35, 12, rot=90)
    s.wire(P(31, 17), P(31, 12), l2["1"] if l2["1"][0] < l2["2"][0] else l2["2"])
    far = l2["2"] if l2["1"][0] < l2["2"][0] else l2["1"]
    s.wire(far, P(41, 12), u5["1"])
    s.wire(u5["3"], P(35, 21))
    s.label("PS_EN", P(35, 21), 180)
    r35 = s.place("Device", "R", "R35", "100k", 35, 23.5)
    s.wire(P(35, 21), r35["1"]); s.junction(P(35, 21)) if False else None
    s.gnd(r35["2"])
    s.gnd(u5["4"])
    s.wire(u5["7"], P(50, 17))
    r43 = s.place("Device", "R", "R43", "15k", 50, 19.5)
    r44 = s.place("Device", "R", "R44", "4.7k", 50, 22.5)
    s.wire(P(50, 17), r43["1"]); s.junction(P(50, 17))
    s.wire(u5["5"], r43["2"]); s.junction(r43["2"])
    s.gnd(r44["2"])
    s.label("SYS_P050", P(53, 17), 0)
    s.text("5 V", P(53, 18.3), 1.0)

    # buck: SY8089
    s.text("3.3 V buck, from the 5 V", P(60, 8), 1.6, True)
    u3 = s.place("coreink", "SY8089", "U3", "SY8089", 66, 19)
    s.wire(P(50, 17), P(60, 17), u3["4"])
    s.junction(P(60, 17))
    s.wire(P(60, 17), P(60, 21), u3["1"])
    s.gnd(u3["2"])
    l3 = s.place("Device", "L", "L3", "2.2uH", 74, 17, rot=90)
    a, b = sorted([l3["1"], l3["2"]])
    s.wire(u3["3"], a); s.wire(b, P(80, 17))
    r39 = s.place("Device", "R", "R39", "22k", 78, 19.5)
    r40 = s.place("Device", "R", "R40", "5.1k", 78, 22.5)
    s.junction(P(78, 17)); s.wire(P(78, 17), r39["1"])
    s.wire(u3["5"], r39["2"]); s.junction(r39["2"])
    s.gnd(r40["2"])
    s.label("MCU_VDD", P(80, 17), 0)
    s.text("3.3 V rail", P(80, 18.3), 1.0)

    # power switch
    s.text("Power switch: anything that pulls PWR_TRIG low switches the board on", P(8, 30), 1.6, True)
    q4 = s.place("Device", "Q_PMOS", "Q4", "Si2301", 32, 40, mirror="x")
    s.label("SYS_BAT", P(33, 34), 0)
    s.wire(P(33, 34), q4["S"])
    r32 = s.place("Device", "R", "R32", "100k", 26, 38.5)
    s.wire(r32["1"], P(26, 36), P(33, 36)); s.junction(P(33, 36))
    s.wire(r32["2"], q4["G"]); s.junction(r32["2"])
    r36 = s.place("Device", "R", "R36", "47", 26, 42.5)
    s.wire(r32["2"], r36["1"])
    q5 = s.place("Device", "Q_NMOS", "Q5", "Si2302", 25, 50)
    s.wire(r36["2"], q5["D"])
    s.junction(P(26, 46))
    s.wire(P(26, 46), P(20, 46))
    s.label("PWR_TRIG", P(20, 46), 180)
    s.text("from the power button and the RTC (sheet 2)", P(8, 47.3), 1.0)
    s.gnd(q5["S"])
    # Q5's gate: GPIO12 via D14, USB via D19 + R51, pulled down by R33
    s.wire(q5["G"], P(19, 50)); s.junction(P(19, 50))
    d14 = s.place("Device", "D", "D14", "1N4148", 14, 50, rot=180)
    s.wire(d14["1"], P(17, 50), P(19, 50)); s.junction(P(17, 50))
    s.label("GPIO12", P(9, 50), 180); s.wire(P(9, 50), d14["2"])
    s.text("the latch", P(5, 51.6), 1.0)
    r33 = s.place("Device", "R", "R33", "10k", 17, 53.5)
    s.wire(P(17, 50), r33["1"]); s.gnd(r33["2"])
    d19 = s.place("Device", "D", "D19", "1N4148", 10, 60, rot=180)
    r51 = s.place("Device", "R", "R51", "5.1k", 15, 60, rot=90)
    a, b = sorted([r51["1"], r51["2"]])
    s.wire(d19["1"], a); s.wire(b, P(19, 60), P(19, 50))
    s.label("USB_5V", P(6, 60), 180); s.wire(P(6, 60), d19["2"])
    s.text("USB keeps the board on", P(3, 63.6), 1.0)
    # Q4's drain: the boost converter's enable, and the battery divider
    s.wire(q4["D"], P(33, 44)); s.junction(P(33, 44))
    r50 = s.place("Device", "R", "R50", "10k", 37, 44, rot=90)
    a, b = sorted([r50["1"], r50["2"]])
    s.wire(P(33, 44), a); s.wire(b, P(42, 44))
    s.label("PS_EN", P(42, 44), 0)
    s.text("enables the boost converter", P(42, 45.3), 1.0)
    r41 = s.place("Device", "R", "R41", "20k", 33, 46.5)
    s.wire(P(33, 44), r41["1"])
    r42 = s.place("Device", "R", "R42", "5.1k", 33, 49.5)
    c30 = s.place("Device", "C", "C30", "1uF", 37, 49.5)
    s.wire(r41["2"], c30["1"], P(41, 48)); s.junction(r41["2"]); s.junction(c30["1"])
    s.gnd(r42["2"]); s.gnd(c30["2"])
    s.label("GPIO35", P(41, 48), 0)
    s.text("battery voltage (ADC)", P(41, 49.3), 1.0)

    esp = esp_excerpt(s, [12, 35], 70, 46)
    s.wire(esp["12"], P(60, esp["12"][1] / U)); s.label("GPIO12", P(60, esp["12"][1] / U), 180)
    s.wire(esp["35"], P(60, esp["35"][1] / U)); s.label("GPIO35", P(60, esp["35"][1] / U), 180)

    # power flags: the nets that come from outside this excerpt
    s.wire(P(10, 12), P(10, 10)); s.junction(P(10, 12)); s.flag(P(10, 10))
    s.wire(P(13, 22), P(13, 20)); s.junction(P(13, 22)); s.flag(P(13, 20))
    s.flag(r35["2"])
    s.write(path)


# ======================================================================
# Sheet 2: the RTC's interrupt line and the buttons
# ======================================================================
def sheet_wake(path):
    s = Sheet("coreink-wake-excerpt", "M5Stack Core Ink: RTC interrupt and buttons",
              ["Connections and values from M5Stack's Core Ink schematic; layout and drawing our own.",
               "Omitted: decoupling and crystal load capacitors.",
               "ESP32 pins are numbered by GPIO. PWR_TRIG continues on sheet 1."])
    P = s.P
    s.text("RTC: INT pulls PWR_TRIG low (switches the board on) and GPIO19 low", P(8, 8), 1.6, True)
    u4 = s.place("Timer_RTC", "PCF8563T", "U4", "BM8563", 20, 26)
    s.label("SYS_BAT", P(20, 18), 90); s.wire(P(20, 18), u4["8"])
    s.gnd(u4["4"])
    x1 = s.place("Device", "Crystal", "X1", "32.768kHz", 12, 26, rot=90, fields=((-3.6, -0.3, 0, "center"), (-3.6, 0.7, 0, "center")))
    top, bot = sorted([x1["1"], x1["2"]], key=lambda p: p[1])
    osci, osco = u4["1"], u4["2"]
    s.wire(osci, (top[0], osci[1]), top); s.wire(osco, (bot[0], osco[1]), bot)
    s.nc(u4["7"])
    s.wire(u4["5"], P(28, u4["5"][1] / U)); s.label("GPIO21", P(28, u4["5"][1] / U), 0)
    s.wire(u4["6"], P(28, u4["6"][1] / U)); s.label("GPIO22", P(28, u4["6"][1] / U), 0)
    yi = u4["3"][1] / U
    s.wire(u4["3"], P(36, yi))
    s.label("RTC_INT", P(31, yi), 0)
    r38 = s.place("Device", "R", "R38", "10k", 36, yi - 1.5)
    s.label("SYS_BAT", P(36, yi - 6), 90); s.wire(P(36, yi - 6), r38["1"])
    s.junction(P(36, yi))
    d13 = s.place("Device", "D", "D13", "1N4148", 41, yi)
    s.wire(P(36, yi), d13["1"])
    s.wire(d13["2"], P(47, yi)); s.label("PWR_TRIG", P(47, yi), 0)
    s.wire(P(38, yi), P(38, yi + 6)); s.junction(P(38, yi))
    d12 = s.place("Device", "D", "D12", "1N4148", 41, yi + 6)
    s.wire(P(38, yi + 6), d12["1"])
    s.wire(d12["2"], P(54, yi + 6)); s.junction(P(52, yi + 6))
    r37 = s.place("Device", "R", "R37", "10k", 52, yi + 4.5)
    s.wire(r37["2"], P(52, yi + 6))
    s.label("MCU_VDD", P(52, yi + 1), 90); s.wire(P(52, yi + 1), r37["1"])
    s.label("GPIO19", P(54, yi + 6), 0)

    # power button
    s.text("Power button: switches the board on, and reads on GPIO27", P(64, 8), 1.6, True)
    sw1 = s.place("Switch", "SW_Push", "S1", "POWER", 86, 22)
    s.wire(sw1["2"], P(90, 22)); s.gnd(P(90, 22))
    s.wire(P(80, 19), P(80, 25)); s.wire(P(80, 22), sw1["1"]); s.junction(P(80, 22))
    d6 = s.place("Device", "D", "D6", "1N4148", 76, 19, rot=180)
    d5 = s.place("Device", "D", "D5", "1N4148", 76, 25, rot=180)
    s.wire(d6["1"], P(80, 19)); s.wire(d5["1"], P(80, 25))
    s.wire(d6["2"], P(71, 19)); s.label("PWR_TRIG", P(71, 19), 180)
    s.wire(d5["2"], P(60, 25)); s.junction(P(67, 25)); s.junction(P(64, 25))
    r19 = s.place("Device", "R", "R19", "10k", 67, 23.5)
    s.wire(r19["2"], P(67, 25))
    s.label("MCU_VDD", P(67, 21), 90); s.wire(P(67, 21), r19["1"])
    c2 = s.place("Device", "C", "C2", "1uF", 64, 26.5)
    s.gnd(c2["2"])
    s.label("GPIO27", P(60, 25), 180)

    # side switch
    s.text("Side switch: three contacts to ground, ESP32 inputs only", P(8, 40), 1.6, True)
    for i, (g, rr, cc, contact) in enumerate([(37, "R25", "C9", "1"), (39, "R24", "C8", "2"), (38, "R23", "C7", "T")]):
        x = 16 + 16 * i
        r = s.place("Device", "R", rr, "10k", x, 48.5)
        s.label("MCU_VDD", P(x, 44), 90); s.wire(P(x, 44), r["1"])
        s.wire(r["2"], P(x, 52)); s.junction(r["2"])
        c = s.place("Device", "C", cc, "1uF", x + 4, 51.5)
        s.wire(r["2"], c["1"]); s.gnd(c["2"])
        sw = s.place("Switch", "SW_Push", "S3" + "ABC"[i], "S3 contact " + contact, x, 54, rot=90,
                     fields=((-3.4, -0.3, 0, "center"), (-3.4, 0.7, 0, "center")))
        top, bot = sorted([sw["1"], sw["2"]], key=lambda p: p[1])
        s.wire(P(x, 52), top); s.gnd(bot)
        s.wire(r["2"], P(x - 4, 50)) if False else None
        s.label("GPIO%d" % g, r["2"], 0) if False else None
        s.wire(P(x, 50), P(x - 3, 50)); s.junction(P(x, 50)) if (P(x, 50) != r["2"]) else None
        s.label("GPIO%d" % g, P(x - 3, 50), 180)

    esp = esp_excerpt(s, [19, 21, 22, 27, 37, 38, 39], 100, 46)
    for gp in (19, 21, 22, 27, 37, 38, 39):
        s.wire(esp[str(gp)], P(90, esp[str(gp)][1] / U)); s.label("GPIO%d" % gp, P(90, esp[str(gp)][1] / U), 180)

    s.flag(u4["4"]); s.wire(P(20, 20), P(18, 20)); s.junction(P(20, 20)); s.flag(P(18, 20)); s.flag(P(67, 21))
    s.write(path)


def write_lib(path):
    """The custom symbols as a library too, so KiCad finds them (sym-lib-table)."""
    o = ['(kicad_symbol_lib (version 20251024) (generator "kicad_symbol_editor") (generator_version "10.0")']
    for name, (hw, hh, pins) in CUSTOM.items():
        txt, _ = custom_symbol(name, hw, hh, pins)
        o.append(txt.replace('(symbol "coreink:%s"' % name, '(symbol "%s"' % name, 1))
    o.append(")")
    open(path, "w").write("\n".join(o) + "\n")


if __name__ == "__main__":
    out = sys.argv[1]
    sheet_power(out + "/coreink-power.kicad_sch")
    sheet_wake(out + "/coreink-wake.kicad_sch")
    write_lib(out + "/coreink.kicad_sym")
    open(out + "/sym-lib-table", "w").write(
        '(sym_lib_table (version 7)\n  (lib (name "coreink") (type "KiCad") (uri "${KIPRJMOD}/coreink.kicad_sym") (options "") (descr "Core Ink excerpt symbols"))\n)\n')
    for n in ("coreink-power", "coreink-wake"):
        open(out + "/%s.kicad_pro" % n, "w").write("{}\n")
