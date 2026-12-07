# CLAUDE.md — power measurements (test/power)

Guidance for a Claude Code session on the lab machine. The repository's root
CLAUDE.md applies too (no real names of people, networks or hosts in
anything committed; the user approves commits, pushes and flashing).

## What this is

A spare Core Ink, its internal battery disconnected, powered by a Nordic PPK2
in source mode through `BAT`/`GND`. The probe firmware
(`coreink-power-probe/`) runs a fixed sequence of steps and marks each on G25
(MARK_SEG) and G26 (MARK_ID, the step id as pulses); `host/ppk2_capture.py`
records current and markers at 100 kHz and reports per step. Read
README.md, SETUP.md and TESTPLAN.md first.

## Rules

- **Never measure with USB on the Core Ink**: it powers the board and every
  number is wrong. Flash, ask the user to unplug, then capture.
- **The marker protocol is a contract**: step ids, END_ID (30), pulse timing
  and the meaning of MARK_SEG are defined in the probe and mirrored in
  `STEPS` in `ppk2_capture.py`. Change both or neither, and say so in the
  commit.
- **Supply voltage 3.0-4.4 V only**; the script refuses anything else. Lower
  steps (T-V) one at a time.
- **Never leave the probe on a display in service**, and never use one for
  these tests: this is a spare board.
- Results: commit `report.md`, `segments.csv`, `events.csv`, `meta.json`;
  never the `trace_1khz.csv.gz` files (ignored). Every run's `meta.json`
  records the commit; do not edit results by hand, rerun
  `ppk2_capture.py --analyse <run>` instead.
- Conclusions need three runs per configuration and a difference larger than
  the spread between them.

## Verified in the first lab session (2026-12-07)

- `ppk2-api` 0.9.2 on a real PPK2: `list_devices()` returns port names,
  D0 is bit 0. But `get_samples()` loses the 4-byte word alignment after a
  read shorter than the sample it has to finish, and decodes garbage from
  then on (false marker edges, wrong step ids). The script hands it whole
  samples only; keep that.
- The logic inputs take their reference from the board's 3V3. Before
  power-on all eight read high (masked: D2-D7 must stay unconnected); while
  the board is off in step 21 D0/D1 read high. The analysis takes the off
  period from the rail drop to the board driving the pins low at power-on.
- USB rehearsal (T-R) passed: every step runs, WiFi joins, the proxy answers.
- Step 21: the board does switch off on the PPK2's supply (about 1 µA).
  On USB it cannot, and M5Unified resets the chip instead of returning, so
  "board did not switch off" never prints there; the trace is the proof.
- A board that never ran the real firmware has no `minimed` namespace: set
  it up first (SETUP.md, "The board"), or the WiFi and HTTP steps are skipped.

## Where results go next

Findings feed `firmware/minimed-coreink/README.md` ("Energy") and, in phase 2,
an instrumented test build of the real firmware (`-DPOWER_MARKERS=1`, to be
written, driving the same two pins) and the low-battery check before the radio
(*Please charge*, `docs/testing.md`).
