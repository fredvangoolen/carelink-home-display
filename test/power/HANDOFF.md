# Handoff: power work, state at 2026-12-08

Where the energy work stands, for continuing development on another
machine and coming back to the lab machine (the one with the PPK2) to
measure. Read with `CLAUDE.md` in this folder and the root `CLAUDE.md`.

## Done and pushed (main at `a48c01d`)

- Probe v3 (`coreink-power-probe/`, `PROBE_VERSION "3"`): clears the RTC's
  `INT` at the start of every run. **The spare board has v3 on it.**
- `host/ppk2_capture.py`: marker deglitch (`GLITCH`, `marker_glitches`),
  start/off-edge rules, unreadable id trains. Marker protocol unchanged.
- Eight runs at 3.7 V from 2026-12-08 in `results/` (5 with `INT`
  released, 3 with it low). This is T-1 of TESTPLAN.md, done.
- `coreink-power.md` + `.pdf` (stand-alone write-up, no project names;
  rebuild the PDF with `host/md2pdf.py`, command in its header).
- `schematic/`: KiCad excerpts of the power path and wake-up, plus the
  block diagram; `schematic/build.sh` regenerates, runs ERC, exports the
  SVGs to `img/` and writes `netlist.txt`.
- `firmware/minimed-coreink/README.md`, "Energy": measured figures, the
  per-wake estimate for the firmware (~580 mC, ~79 mAh/day, ~5 days) and
  the re-ranked options.

## Can be done on any machine

1. **The `-DPOWER_MARKERS=1` test build of the real firmware** (TESTPLAN
   section 8): drive G25 (MARK_SEG) and G26 (MARK_ID, 1 ms high / 1 ms
   low pulses) around boot, `M5.begin()`, WiFi, fetch, draw, sleep, with
   step ids that do not clash with the probe's (`STEPS` in
   `ppk2_capture.py`, END_ID 30). Either extend `STEPS` or give the
   script a second id table; changing the protocol means changing both
   sides and saying so in the commit. Never leave the build on a board
   in service. Compile check:
   `arduino-cli compile --fqbn esp32:esp32:m5stack_coreink:PartitionScheme=huge_app --build-property "compiler.cpp.extra_flags=-DPOWER_MARKERS=1" firmware/minimed-coreink`
2. **Variants to measure afterwards**, each behind its own test flag:
   80 MHz outside WiFi; light sleep while the panel refreshes (wake on its
   busy line instead of M5GFX's busy wait); a shorter switch-off than
   `timerSleep()` for the board-off option.
3. **Open question to read up on:** the probe's `M5.begin()` with the
   clear took 7.1 s, the firmware's whole cycle was timed at 4.3 s. Look at
   what M5Unified does in `begin()` on the Core Ink that the firmware's
   timing may not include (or what the probe does differently) before
   trusting the per-wake split.

## Needs the lab machine (PPK2)

- The firmware with `POWER_MARKERS`, over hours: the real per-wake charge
  and the daily total against the ~79 mAh estimate.
- The variants above, three runs each against that baseline.
- Cold-boot cost from the off state (decides the board-off option).
- T-2 (4.1 V and 3.4 V, x3 each) and T-V (3.3 down to 3.0 V, one step
  at a time): the threshold for *Please charge*.
- Still unexplained: the first refresh in a mode being slower; the
  remaining ~0.7 mA of the floor; a 16-pulse id once read as 20; the
  logic-input dropouts (handled by the deglitch, cause unknown).

## Lab machine notes

- PPK2 on `/dev/ttyACM0`; the Core Ink flashes on another ttyUSB/ttyACM
  port. Always unplug USB from the Core Ink before a capture.
- KiCad 10 is a Flatpak: `flatpak run --command=kicad-cli org.kicad.KiCad`
  (`build.sh` uses it; set `KC` elsewhere). Its sandbox cannot write to
  `/tmp`; outputs go in the repo folder.
- `gh` is logged in and set up as git's credential helper. No git
  identity is configured: commit with `GIT_AUTHOR_*`/`GIT_COMMITTER_*`
  set to the same noreply identity as the earlier commits, or set one.
- Not committed, on the lab machine only: the `trace_1khz.csv.gz` files
  (by rule) and run `results/20261207-224603-3700mV/` (its `meta.json`
  has the host name; the script no longer records it). Delete or keep.
