# Power measurements on the Core Ink

Where the display's battery goes, measured on a spare Core Ink with a Nordic
PPK2 (2026-12-07 to 12-14). Findings, for any Core Ink developer:
**[coreink-power.md](coreink-power.md)** ([PDF](coreink-power.pdf)).

## Method

- **The PPK2 is the battery**: source mode on the bottom header's `BAT`
  (pin 2) and `GND` (pin 1), internal cell disconnected, 100 kHz, one trace
  per run.
- **Markers**: the firmware raises G25 (pin 16, PPK2 D0) during a measured
  step and numbers it with pulses on G26 (pin 14, D1); the logic port's VCC
  goes to `3V3` (pin 6). `host/ppk2_capture.py` cuts the trace by step and
  writes a report per run.
- **Two firmwares**: `coreink-power-probe/`, a fixed sequence of
  primitives (sleep modes, CPU, panel, WiFi, HTTP, board off); and the real
  display firmware built with `-DPOWER_MARKERS=1` (`--firmware`: per phase,
  per wake, per day).
- **At least three runs per configuration** (the probe ~5 minutes, the
  firmware one hour); a difference smaller than the spread between runs is
  none.

```
PPK2 VOUT -> BAT (2)   GND -> GND (1)   VCC -> 3V3 (6)   D0 -> G25 (16)   D1 -> G26 (14)
```

## What was run

| Series | What | Found |
|---|---|---|
| Probe, 8 runs at 3.7 V | every primitive | deep sleep 1.37 mA, half of it board resistors; off ~1 µA; a pending RTC alarm +0.64 mA; ULP and ext1 within µA; a panel clear ~300 mC |
| T-F0, 0.13 on a D67 board | the release firmware, clearing every wake | 633 mC a wake (the clear 350), 82 mAh/day, 4.8 days |
| T-LB, 3.3 V | the low-battery switch-off | *Please charge*, then 0.8-0.9 µA until charged; floor 2.1 mA at 3.3 V |
| T-F0b, 0.16 on the D67 | no clear | 220-300 mC a wake, 50-56 mAh/day, 7-7.7 days; the D67 starts in 1.34 s above ~20 °C, 2.54 s below |
| T-F1, 80 MHz | | −3%: not taken |
| T-F2, light sleep in the panel waits | | saves in `M5.begin()`, but 3 of 5 runs drew 30-50% more throughout, cause unknown: not taken |
| Board off between polls | BM8563 timer restart | ~19 mAh/day (3 weeks), but no switch wake: not taken |

Per-run reports, CSVs and metadata are in `results/`; traces stay on the
lab machine.

## Running it

```bash
arduino-cli lib install --no-deps M5GFX@0.2.28 M5Unified@0.2.21 ArduinoJson@7.4.3
uv venv host/.venv && uv pip install --python host/.venv -r host/requirements.txt
FQBN=esp32:esp32:m5stack_coreink:PartitionScheme=huge_app
arduino-cli compile --fqbn "$FQBN" --upload -p /dev/ttyACM0 coreink-power-probe   # then unplug USB
host/.venv/bin/python3 host/ppk2_capture.py --voltage 3700 --repeat 3 --note "board, room °C"
# press the Core Ink's power button once; the runs follow by themselves
```

The probe reads WiFi and proxy from the real firmware's settings (NVS
`minimed`): set the board up with it first. Pitfalls met on the way are in
the write-up, "Measuring it yourself".
