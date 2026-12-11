# Handoff: power work, state at 2026-12-11

Where the energy work stands, for continuing development on another
machine and coming back to the lab machine (the one with the PPK2) to
measure. Read with `CLAUDE.md` in this folder and the root `CLAUDE.md`.

## Done and pushed (main at `69c4146`)

- **T-F0** (TESTPLAN section 8, `-DPOWER_MARKERS=1`, plain build): three
  one-hour runs at 3.7 V, `results/20261209-215037-3700mV`,
  `20261209-225921-3700mV`, `20261210-195014-3700mV`. Bench at ~14 C for
  all three (run 1's note does not say so). A normal wake: 11.79 s,
  ~0.63 C, of which `M5.begin()` with the panel clear is 7.06 s (so the
  README's 4.3 s cycle was the outlier, not the probe's 7.1 s); draw
  2.7 s, WiFi join 1.14 s, fetch 0.15-0.19 s; deep sleep 1.385 mA.
  81.6 mAh/day, 4.8 days on 390 mAh (runs 1 and 2). Run 3 had one fetch
  of 20.9 s (a 31.9 s wake of 2.13 C), which takes its average to
  92.6 mAh/day: left as measured.
- **T-LB passed 3 of 3** (`results/20261211-{095955,124728,133033}-lowbatt`):
  the 0.14 release build's switch-off below 3.4 V. At 3.3 V a scheduled
  wake or a power-on draws *Please charge* without WiFi and the board then
  draws 0.8-0.9 uA; at 4.1 V it stays off; a press then polls normally.
  This was the gate for the v0.14 tag (see below).
- `host/ppk2_lowbatt.py` reworked (commit `69c4146` explains each point):
  presses are waited for (no set minute at the bench; a too-short press
  is detected), the switch-on spike is not WiFi, WiFi is judged on 1 ms
  means over 120 mA, the supply changes only while the board rests, and
  an `AlignedReader` checks the PPK2's sample counter (bits 18-23) so a
  slipped byte stream can no longer pass as a measurement.
- `host/ppk2_capture.py`: `git_rev()` ignores untracked files (result
  folders no longer make a run "-dirty").

## Decisions waiting for the user

- **Tag v0.14.** T-LB has passed; the tag makes the GitHub release and
  updates the browser flasher (`docs/flasher/`), so only on request.

## Can be done on any machine

1. **Move the `AlignedReader` into `ppk2_capture.py`** (or share it), before
   T-F1. The capture keeps its leftover bytes through a run, so it does not
   have the step-change fault, but a byte lost on the USB line would decode
   the rest of the run shifted, markers included. Mind the marker rule in
   `CLAUDE.md`: the protocol itself does not change.
2. **README "Energy"** (`firmware/minimed-coreink/README.md`): replace the
   ~580 mC / ~79 mAh estimate with the T-F0 figures above, and add the
   temperature caveat (bench at ~14 C, displays in service at ~21 C) and
   the deep-sleep draw at 3.3 V (2.1 mA, against 1.385 mA at 3.7 V: the
   boost converter at a lower input).
3. Still to build: a shorter switch-off than `timerSleep()` for the
   board-off option.

## Needs the lab machine (PPK2)

- **T-F1 to T-F3** (TESTPLAN section 8): `-DPOWER_MARKERS=1` plus
  `-DCPU_MHZ=80`, plus `-DLIGHT_SLEEP_REFRESH=1` (USB rehearsal first:
  check the "light sleep: N times, M ms" line), and all three; flash,
  rehearse, three one-hour runs each, compared with T-F0.
- Cold-boot cost from the off state (decides the board-off option).
- T-2 (4.1 V and 3.4 V, x3 each) and T-V (3.3 down to 3.0 V, one step
  at a time).
- Still unexplained: the first refresh in a mode being slower; the
  remaining ~0.7 mA of the floor; a 16-pulse id once read as 20; the
  logic-input dropouts (handled by the deglitch, cause unknown).

## Needs no PPK2: the spare board on USB

- **Ghosting of *Please charge*.** At ~14 C the message showed a gray
  gradient behind it, dark at the top, lighter towards the bottom. The
  refresh did finish before the switch-off (the wake lasted ~12.5 s, the
  draw ~5 s), so the cold waveform is the likely cause. Check at room
  temperature: build with `-DLOW_BATT_MV=4500` (above the USB voltage, so
  every wake draws the message), run on USB in a ~21 C room. Clean there:
  temperature. Ghosted there too: look at the switch-off after all (on
  USB the board does not cut its power, so the difference matters). Then
  reflash the release build.
- The flicker at wake-up on the bench is also put down to the 14 C
  waveform (displays in service on 0.13 at ~21 C look normal); a plain
  0.13 or 0.14 on the spare board in the cold room would confirm it.

## Lab machine notes

- **The spare board has the plain 0.14 release build** (no test flags),
  with the lab's WiFi in NVS. Not a test build, so it may stay; a marker
  build goes on for T-F1.
- PPK2 on `/dev/ttyACM0`; the Core Ink (CH9102) came up as
  `/dev/ttyACM1`. Check with `udevadm info -q property -n <port>`
  (PPK2: vendor 1915; CH9102: 1a86) before flashing. Always unplug USB
  from the Core Ink before a capture.
- Opening the Core Ink's serial port drives DTR/RTS: it can reset the
  board or count as a switch flick.
- The power button needs a press of about 2 s: a short one lets go before
  the firmware holds the power (the board is off again within 2 s).
  `ppk2_lowbatt.py` says so and waits; `ppk2_capture.py` does not.
- Bench room at about 14 C: it lengthens the e-paper refresh and changes
  its look. Say so in a run's `--note`.
- KiCad 10 is a Flatpak: `flatpak run --command=kicad-cli org.kicad.KiCad`
  (`build.sh` uses it; set `KC` elsewhere). Its sandbox cannot write to
  `/tmp`; outputs go in the repo folder.
- `gh` is logged in and set up as git's credential helper. No git
  identity is configured: commit with `GIT_AUTHOR_*`/`GIT_COMMITTER_*`
  set to the same noreply identity as the earlier commits, or set one.
- Not committed, on the lab machine only: the `trace_1khz.csv.gz` files
  (by rule).
