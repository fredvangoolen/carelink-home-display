"""Pull symbol definitions and pin positions out of KiCad's .kicad_sym libraries."""
import glob, os, re
SYMDIR = glob.glob("/var/lib/flatpak/runtime/org.kicad.KiCad.Library.Symbols/x86_64/stable/*/files/symbols")[0]

def block(text, start):
    d = 0
    for j in range(start, len(text)):
        if text[j] == '(':
            d += 1
        elif text[j] == ')':
            d -= 1
            if d == 0:
                return text[start:j + 1]

def get(lib, name):
    t = open(os.path.join(SYMDIR, lib + ".kicad_sym")).read()
    i = t.find('(symbol "%s"\n' % name)
    if i < 0:
        i = t.find('(symbol "%s"' % name)
    return block(t, i)

def pins(sym_text):
    out = {}
    for m in re.finditer(r'\(pin (\w+) \w+\s*\(at ([-\d.]+) ([-\d.]+) ([-\d.]+)\)\s*\(length ([-\d.]+)\)', sym_text):
        pass
    # robust: find each "(pin " block
    for m in re.finditer(r'\(pin ', sym_text):
        b = block(sym_text, m.start())
        at = re.search(r'\(at ([-\d.]+) ([-\d.]+)(?: ([-\d.]+))?\)', b)
        name = re.search(r'\(name "([^"]*)"', b).group(1)
        num = re.search(r'\(number "([^"]*)"', b).group(1)
        out[num] = (name, float(at.group(1)), float(at.group(2)))
    return out

if __name__ == "__main__":
    for lib, n in [("Device","R"),("Device","C"),("Device","D"),("Device","D_Schottky"),("Device","L"),
                   ("Device","Q_PMOS"),("Device","Q_NMOS"),("Switch","SW_Push"),("power","GND"),("power","PWR_FLAG"),("Timer_RTC","PCF8563T")]:
        s = get(lib, n)
        print(lib, n, "extends" if "(extends" in s else "", pins(s))
