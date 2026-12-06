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

## Not yet verified (first lab session)

- The `ppk2-api` calls (`list_devices`, `use_source_meter`,
  `set_source_voltage`, `toggle_DUT_power`, `start_measuring`, `get_data`,
  `get_samples`, `digital_channels`) were written from that package's README,
  without a PPK2. Check them against the installed version: in particular
  what `list_devices()` returns and that `digital_channels()` gives channel
  D0 as index 0.
- The probe has compiled but not run. Do a USB rehearsal first (TESTPLAN.md,
  T-R): serial at 115200 shows each step, the WiFi join and the bytes fetched.
- Step 21 (board off, `M5.Power.timerSleep`) must switch the board off on the
  PPK2's supply; if it does not, the probe says "board did not switch off" and
  the step's figures are not an off-state measurement.
- The off-gap analysis skips 3.5 s before the next boot's pulses; check on
  the first trace that this covers the boot (the 3 s settle plus the ROM).

## Where results go next

Findings feed `firmware/minimed-coreink/README.md` ("Energy") and, in phase 2,
an instrumented test build of the real firmware (`-DPOWER_MARKERS=1`, to be
written, driving the same two pins) and the low-battery check before the radio
(*Please charge*, `docs/testing.md`).
