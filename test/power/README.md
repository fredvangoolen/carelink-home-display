# Power measurements on the Core Ink

Bench tools to find out where the display's battery goes, with a Nordic
PPK2. The aim, for the next phase: run as long as possible on one charge,
and show *Please charge* reliably before the battery is gone.

| File | What |
|---|---|
| [SETUP.md](SETUP.md) | the bench: equipment, wiring (PPK2 as the battery, two marker pins), rules while measuring, software install |
| [TESTPLAN.md](TESTPLAN.md) | purpose, method, the steps and what each answers, pass criteria, runs, outputs, phase 2 |
| [coreink-power-probe/](coreink-power-probe/) | firmware for a spare Core Ink: a fixed sequence of steps (sleep with and without the ULP, wakes, CPU, panel, WiFi, HTTP, board off), each marked on G25/G26 |
| [host/ppk2_capture.py](host/ppk2_capture.py) | drives the PPK2, cuts the trace by the markers, writes a report per run |
| [results/](results/) | one folder per run: report, CSVs, metadata |
| [CLAUDE.md](CLAUDE.md) | guidance for a Claude Code session on the lab machine |

Quick start, once the bench is wired (SETUP.md):

```bash
arduino-cli compile --fqbn esp32:esp32:m5stack_coreink:PartitionScheme=huge_app \
  --upload -p /dev/ttyACM0 test/power/coreink-power-probe     # then unplug USB
python3 test/power/host/ppk2_capture.py --voltage 3700 --repeat 3 --note "board, temperature, spot"
# then press the Core Ink's power button once; the three runs follow by themselves
```

What was measured, written up for any Core Ink developer:
[coreink-power.md](coreink-power.md).

The probe measures primitives in isolation; it is not the product. What it
finds is checked against the real firmware in phase 2 (TESTPLAN.md, section 8).

Status: first lab session 2026-12-07. The probe runs on hardware and the
capture works with a real PPK2, after two fixes to the capture script
(CLAUDE.md, "Verified in the first lab session").
