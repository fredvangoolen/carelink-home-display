# Handoff: power work, state at 2026-12-14

Where the energy work stands, for continuing development on another
machine and coming back to the lab machine (the one with the PPK2) to
measure. Read with `CLAUDE.md` in this folder and the root `CLAUDE.md`.

## T-F0b, T-F1, T-F2 on 0.16 (2026-12-11 to 12-13, desk PC, 19-21 C)

The bench moved to the desk PC; the lab board (`427B5C`) turned out to
have the newer GDEW0154D67 panel, which since 0.16 gets no clear on a
wake (firmware README, "Newer boards"). So these runs measure a D67
board on 0.16, not the M09 boards in service. All at 3.7 V, one hour,
marker builds from `2b03ad3` (the firmware is unchanged since; runs from
`20261213-122103` on record `020bc57`, a docs-only commit made during
that run). WiFi at the desk is weak (rssi -82..-85) and swings a run's
per-day figure by about +-6 mAh: **compare variants per step, not per
day.**

| Run (`results/…-3700mV`) | Build | Room | init (23) | draw (26) | boot (22) | sleep (28) | per day |
|---|---|---|---|---|---|---|---|
| `20261211-205101` | T-F0b | ~21 C | 1.34 s, 53 mC | 19 mC | 63 mA | 1.139 mA | 45.2 * |
| `20261211-221122` | T-F0b | ~21 C | 1.34 s, 61 mC | 23 mC | 66 mA | 1.381 mA | 56.4 |
| `20261212-093541` | T-F0b | 19 C | **2.54 s, 123 mC** | 38 mC | 67 mA | 1.381 mA | 62.1 |
| `20261212-111904` | T-F0b | ~19 C | **2.54 s, 121 mC** | 27 mC | 66 mA | 1.376 mA | 62.4 |
| `20261213-213143` | T-F0b control | 20 C | 1.34 s, 63 mC | 23 mC | 67 mA | 1.415 mA | 56.4 |
| `20261213-224929` | T-F0b control | 20 C | 1.34 s, 61 mC | 23 mC | 65 mA | 1.380 mA | 50.4 |
| `20261212-143244` | T-F1 | 20 C | 1.34 s, 46 mC | 21 mC | 65 mA | 1.414 mA | 54.8 |
| `20261212-174709` | T-F1 | 20 C | 1.34 s, 45 mC | 20 mC | 63 mA | 1.381 mA | 52.5 |
| `20261212-210034` | T-F1 | 20 C | 1.34 s, 45 mC | 20 mC | 62 mA | 1.381 mA | 57.4 |
| `20261213-085320` | T-F2 | 19 C | 2.66 s, 23 mC | 28 mC | **96 mA** | 1.514 mA | 65.5 † |
| `20261213-101858` | T-F2 | 19.6 C | 1.47 s, 17 mC | 26 mC | 66 mA | 1.381 mA | 50.3 |
| `20261213-122103` | T-F2 | 20 C | 1.47 s, 17 mC | 25 mC | 66 mA | 1.382 mA | 54.5 |
| `20261213-133420` | T-F2 | 20 C | 1.47 s, 17 mC | 26 mC | **88 mA** | 1.354 mA | 56.5 † |
| `20261213-201645` | T-F2 | 20 C | 1.47 s, 17 mC | 25 mC | **89 mA** | 1.419 mA | 56.0 † |

\* The board was still on USB for its first ~10 minutes (three wakes of
~30 uC): the report's per-day figure is wrong; its 7 valid cycles give
about 56 mAh a day. Its note does not record the room (~21 C).
† The offset described below.

- **The D67 panel has two speeds.** `M5.begin()` takes 1.34 s or
  2.54 s, nothing in between, the same on every wake of a run; 2.54 s
  in the morning runs at 19 C, 1.34 s at 20-21 C, and not a warm-up
  effect (still 2.54 s after three hours of cycling). Most likely a
  temperature band in the panel's waveform near 20 C; not proven.
- **Baseline (T-F0b).** Whole wake 220-300 mC in the fast band, ~375 mC
  in the slow one; deep sleep 1.38 mA, ~60 % of a cycle. 50-56 mAh a
  day (7-7.7 days on 390 mAh), ~62 in the slow band. Against T-F0 on
  0.13 (633 mC, 81.6 mAh, but with the clear and at 14 C).
- **T-F1 (80 MHz): real but small.** The panel waits draw ~11 mA less:
  init -16 mC, draw -3 mC, every wake (spread +-0.5 mC); WiFi no
  slower. ~1.5 mAh a day (~3 %), smaller than the per-day spread. Not
  worth shipping alone; little left once the waits sleep (T-F3 not run).
- **T-F2 (light sleep in the panel waits): works, but not shippable.**
  USB rehearsal: 5 light sleeps a wake, 1626 ms, each ended by the busy
  line, never the 2 s timer; no hangs, the panel clean after hours.
  Init drops to 17-18 mC in all five runs (-44 mC a wake in the fast
  band, ~-98 mC in the slow one; median 3.4 mA). Light sleep in the
  draw gains nothing: the wake-ups stretch it 0.55 -> 1.02 s and it
  ends at +2 mC. But **3 of 5 T-F2 runs started in a state** where the
  steps with the CPU or radio fully on draw 30-50 % more (boot 88-96 mA
  instead of ~66, WiFi peak ~320 mA instead of ~185, arm 71-78 mA
  instead of ~55) for the whole hour, from the first wake on (before any
  light sleep), deep sleep 1.35-1.51 mA; the panel steps are not
  affected. None of the 9 runs of the other builds shows it (0 of 9 vs
  3 of 5, about 3 % by chance). Ruled out: PPK2 calibration (read
  identical each open), the supply wires, the supply (board reads 3681 mV
  at 3.70 V), a USB hub coming and going (run 5 had no hub event).
  Cause unknown; it costs more than light sleep saves. If picked up:
  light sleep in `M5.begin()` only (the draw gains nothing), then find
  what the build changes at power-on.

Not counted, not committed: a T-F2 run with USB still connected (the
PPK2 read ~0.03 mA throughout), and three runs lost to the PPK2 dropping
off USB (a loose connector on 2026-12-12; once more on 12-13 at 20:13,
cause unknown).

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

- **T-F1 and T-F2 done** (above). T-F3 not run: 80 MHz saves in the
  same waits light sleep removes. Open: the T-F2 offset, and light
  sleep in `M5.begin()` only.
- **An M09 board on 0.16** (with the clear) at room temperature, for the
  figures of the displays in service: T-F0 was 0.13 at 14 C.
- Board off between polls: tried 2026-12-14 with a test build (reverted,
  not committed) on the lab board, 15 minutes on the PPK2 at 3.7 V: off
  1.0 uA, two timer starts of ~220-230 mC (4-6 s), so about 19 mAh a
  day. The BM8563 timer started it up to a minute early (minute counting
  above 255 s, first minute ends at the chip's tick). Not taken: the user
  judged 0.16's battery life enough (power work closed 2026-12-14).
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

- **The lab board (`427B5C`, D67 panel) has the plain 0.16 release
  build** (no test flags, flashed 2026-12-14), with WiFi in NVS. Not a
  test build, so it may stay.
- Use the PPK2's fixed name,
  `/dev/serial/by-id/usb-Nordic_Semiconductor_PPK2_*-if01`, not a
  ttyACM number: those change when the Core Ink's USB is plugged in or
  out. The PPK2 re-enumerates each time a capture closes it. Always
  unplug USB from the Core Ink before a capture: a run with it in reads
  ~0.03 mA and looks fine until you look.
- At the end of a run `ppk2_capture.py` switches the supply off: the
  board is dead until the next capture (or a live supply) powers it.
- Run captures with `python3 -u ... > log 2>&1`, not through `| tail`:
  the "board up" line is the only sign a run has started.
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
