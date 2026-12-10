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

1. **Done (2026-12-09):** `-DPOWER_MARKERS=1` (ids 22-28, probe
   protocol unchanged, `FW_STEPS` in the script, `--firmware` mode),
   `-DCPU_MHZ=80` and `-DLIGHT_SLEEP_REFRESH=1` in the real firmware;
   TESTPLAN section 8, runs T-F0 to T-F3. Compiled, not yet run.
2. **Still to build:** a shorter switch-off than `timerSleep()` for the
   board-off option.
3. **Open question to read up on:** the probe's `M5.begin()` with the
   clear took 7.1 s, the firmware's whole cycle was timed at 4.3 s. Look at
   what M5Unified does in `begin()` on the Core Ink that the firmware's
   timing may not include (or what the probe does differently) before
   trusting the per-wake split.

## Needs the lab machine (PPK2)

- T-F0 to T-F3 (TESTPLAN section 8): the firmware with `POWER_MARKERS`,
  plain, at 80 MHz, with light sleep during the refresh, and both; three
  one-hour runs each. The real per-wake charge and the daily total
  against the ~79 mAh estimate.
- Cold-boot cost from the off state (decides the board-off option).
- **T-LB first** (TESTPLAN section 8): the 0.14 firmware's switch-off
  below 3.4 V, with `host/ppk2_lowbatt.py`, three runs. It gates the
  v0.14 tag: the release waits for a pass.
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
