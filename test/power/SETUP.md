# Lab setup: Core Ink + PPK2

What the bench needs, how it is wired, and the rules that keep the numbers
honest. The steps themselves are in [TESTPLAN.md](TESTPLAN.md).

## Equipment

| Item | Note |
|---|---|
| Nordic Power Profiler Kit II (PPK2) | firmware as shipped with nRF Connect for Desktop; note its version in each run's `--note` |
| A **spare** M5Stack Core Ink | its internal battery is disconnected for these tests; do not use a display that is in service |
| CoreInk Proto Base (M037), or flying leads on the bottom header | for `BAT`, `GND`, `3V3`, `G25`, `G26` |
| Linux machine (here: Linux Mint) | USB for the PPK2; a second USB port for flashing the Core Ink |
| Short leads, ideally twisted pairs | supply leads under 15 cm keep the inrush of the WiFi radio from dropping the voltage at the board |
| Optional: a switchable USB hub | to cut the Core Ink's USB from a script instead of by hand |

## The board

1. **Set it up with the real firmware first** (browser flasher or a build of
   `firmware/minimed-coreink`), with the lab's WiFi and a reachable proxy. The
   probe reads WiFi and proxy from that setup (NVS namespace `minimed`); it
   never needs credentials of its own. Without them the WiFi and HTTP steps are
   skipped, and the report says so.
2. **Flash the probe**: see "Software" below.
3. **Disconnect the internal battery.** Open the case and unplug the cell, or
   cut and insulate its lead if it is soldered (check first; M5Stack's pages
   do not say). From here on the board runs only on the PPK2.

## Wiring

![The PPK2's VOUT and GND to the Core Ink's BAT and GND, its logic VCC and GND to 3V3 and GND, D0 to G25 and D1 to G26](img/coreink-ppk2-setup.svg)

```
PPK2                         Core Ink bus (Proto Base header)
-----                        --------------------------------
VOUT  ---------------------- pin 2   BAT
GND   ---------------------- pin 1   GND

Logic port
VCC   ---------------------- pin 6   3V3   (reference level for the logic inputs)
GND   ---------------------- pin 1   GND
D0    ---------------------- pin 16  G25   MARK_SEG: high during a measured segment
D1    ---------------------- pin 14  G26   MARK_ID: step id as pulses before each segment
```

Pin numbers follow M5Stack's "CoreInk-Bus" table: 1 GND, 2 BAT, 3 5V_IN,
4 5V_OUT, 5 EXT_RST, 6 3V3, 7 G13, 8 G14, 9 G21, 10 G22, 11 G18, 12 G36,
13 G34, 14 G26, 15 G23, 16 G25. Check against the board in hand before
powering up; a wrong pin on `BAT` is the one mistake that can damage it.

**Source mode** (the default in `ppk2_capture.py`): the PPK2 *is* the
battery. It supplies `BAT` at the voltage you choose and measures what flows,
100,000 samples a second, from under a microamp to 1 A. That gives runs at
any point of a cell's discharge (4.1, 3.7, 3.4 V ...) without waiting for a
real battery, and the low end of the curve is where the next phase's
*Please charge* threshold lives.

## Rules while measuring

- **No USB on the Core Ink.** A cable powers the board through its own
  regulator and makes every reading wrong. Flash, unplug, measure. Serial
  output is not needed: the marker pins carry everything the analysis uses.
- **The PPK2's logic VCC must be connected** (to `3V3`), or D0/D1 read
  nothing. The markers draw microamps from the board; that is within the
  measurement's noise and the same for every step.
- **D2-D7 stay unconnected.** With the board unpowered the logic inputs have
  no reference and read high; the script takes D2-D7 all high as "board not
  powered yet" and ignores the markers then. (While the board is switched off
  in step 21 only D0/D1 read high; the analysis recognises that from the step
  order.)
- **One variable at a time.** Same board, same leads, same WiFi spot, same
  proxy, at room temperature. Write anything unusual in `--note`.
- **Supply voltage stays within 3.0-4.4 V** (a LiPo's range); the script
  refuses anything else. Never connect `BAT` while the internal cell is still
  attached.
- **Repeatability before conclusions**: three runs per configuration, and a
  difference smaller than the spread between runs is not a difference.

## Software

On the lab machine, after cloning the repository:

```bash
# Arduino CLI and the same core and libraries as the firmware
# (versions: .github/workflows/firmware.yml)
arduino-cli core update-index
arduino-cli core install esp32:esp32@3.3.11
# --no-deps: M5Unified would otherwise pull the newest M5GFX
arduino-cli lib install --no-deps M5GFX@0.2.28 M5Unified@0.2.21 ArduinoJson@7.4.3

# flash the probe (USB on the Core Ink, battery disconnected or PPK2 off)
FQBN=esp32:esp32:m5stack_coreink:PartitionScheme=huge_app
arduino-cli compile --fqbn "$FQBN" --upload -p /dev/ttyACM0 test/power/coreink-power-probe

# host side
uv venv test/power/host/.venv        # or python3 -m venv + pip, the same
uv pip install --python test/power/host/.venv -r test/power/host/requirements.txt
sudo usermod -aG dialout "$USER"     # once; log out and in again
```

Then unplug the Core Ink's USB and run, from the repository root (with the
venv's `python3`, `test/power/host/.venv/bin/python3`, or the venv activated):

```bash
python3 test/power/host/ppk2_capture.py --voltage 3700 --repeat 3 --note "board #3, 21 C, desk spot B"
```

The supply alone does not start a Core Ink: when the script asks, **press the
board's power button** once. It waits for that as long as it takes, reminding
every ten minutes. The probe then runs (about five minutes), switches itself
off for 20 s and starts the next run on its RTC alarm, so one press covers the
whole series. Each run's report is printed and saved in
`test/power/results/<date>-<time>-<mV>mV/`; the script cuts the supply after
the last run.
