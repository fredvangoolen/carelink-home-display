# Test plan: Core Ink energy characterisation

## 1. Purpose

Measure where the Core Ink's energy goes, step by step, so the next phase can
(a) make it run as long as possible on one charge and (b) show *Please charge*
reliably before the battery is gone. The firmware analysis behind this is in
`firmware/minimed-coreink/README.md`, "Energy"; the incident that started it
(a display that ran flat without the message, 2026-12-05) in
`docs/testing.md`.

Questions this plan answers, in order of how much they decide:

1. **Sleep current between polls**, board-level. The rough budget says 2-3 mA;
   if true, sleep dominates and only switching the board off between polls
   (RTC alarm) is a big lever.
2. **The cost of the ULP** watching the switch at 20, 50 and 100 ms.
3. **The cost of one poll cycle**, part by part: wake, panel clear, WiFi join,
   HTTP, panel draw.
4. **The CPU's share**: idle and busy, 240 against 80 MHz; light sleep.
5. **The board switched off**, with only the RTC alive.
6. **Behaviour against supply voltage**, down to where the board stops: the
   basis for the *Please charge* threshold.

## 2. Items under test

| Item | Version |
|---|---|
| Hardware | one spare M5Stack Core Ink, internal battery disconnected; note the unit in `--note` |
| Probe firmware | `test/power/coreink-power-probe/`, at the repository commit recorded in each run's `meta.json` |
| Host software | `test/power/host/ppk2_capture.py`, same commit |
| Instrument | Nordic PPK2, source mode, 100 kHz |

The probe isolates primitives, not the product: it does what the firmware
does (same core, libraries, panel calls, WiFi calls, ULP program), one thing
per segment. Phase 2 (section 8) measures the real firmware.

## 3. Method

- **One trace per run.** The PPK2 powers the board (source mode) and records
  current plus two logic inputs. The probe runs a fixed sequence of steps; it
  raises MARK_SEG (G25) for exactly the measured part of each step and, just
  before, announces the step's id as pulses on MARK_ID (G26). The host script
  cuts the trace by those edges, so every number in the report belongs to a
  named step, with sample precision (10 µs).
- **Charge, not just current.** For events (a WiFi join, a panel draw) the
  figure that matters is charge per event (µC) or energy (mJ); for states
  (sleep, idle) it is average and median current. The median shows the floor
  of a state without its spikes.
- **Repeats inside a run** (3 for events, 10 for wakes) and **three runs per
  configuration**; the report gives means and the spread.
- **Supply voltages**: 4.1 V (full), 3.7 V (nominal), 3.4 V (nearly empty);
  then lower in 100 mV steps until steps fail (section 6, T-V).
- **Controls**: same board, leads, position, WiFi spot and proxy throughout;
  room temperature recorded. Before the first run of a day, a run with the
  board disconnected (open VOUT) checks the PPK2's zero offset.

## 4. Steps (the probe's sequence)

Ids are the contract between the probe and the host script.

| Id | Step | Measured segment | Reported | Question |
|---|---|---|---|---|
| 1 | deep sleep, timer only | 30 s | avg, median | 1 |
| 2 | deep sleep + ext1 (down pin) | 30 s | avg, median | 1 |
| 3 | deep sleep + ext1 + ULP 50 ms (production) | 30 s | avg, median | 1, 2 |
| 4 | same, ULP 100 ms | 30 s | avg, median | 2 |
| 5 | same, ULP 20 ms | 30 s | avg, median | 2 |
| 6 | wake from deep sleep, 10 x 2 s sleeps | sleep + wake | charge per wake above the floor | 3 |
| 7/8 | CPU idle (`delay`) / busy, 240 MHz | 5 s | avg | 4 |
| 9/10 | the same at 80 MHz | 5 s | avg | 4 |
| 11 | light sleep, timer | 5 s | avg | 4 |
| 12 | `M5.begin()` with panel clear, as every firmware wake | the call | charge, duration | 3 |
| 13 | panel draw, quality waveform (x3) | draw + wait | charge, duration | 3 |
| 14 | panel draw, fast waveform (x3) | draw + wait | charge, duration | 3 |
| 15 | WiFi join with scan, DHCP included (x3) | join | charge, duration | 3 |
| 16 | WiFi join with cached channel and BSSID (x3) | join | charge, duration | 3 |
| 17 | WiFi joined and idle, modem sleep (default) | 5 s | avg | 3 |
| 18 | WiFi joined and idle, no power save | 5 s | avg | 3 |
| 19 | GET `/carelink/nohistory` (x3) | request to close | charge, duration | 3 |
| 20 | GET `/carelink/trend12h` (x3) | request to close | charge, duration | 3 |
| 21 | board off, RTC alarm switches it on after 30 s | rail drop to next boot | avg, median | 1, 5 |
| 30 | end of run | - | - | - |

## 5. Pass criteria for a run

A run counts when:

- `meta.json` says `complete: true` (the end marker arrived);
- every step appears, or a skip is explained (no WiFi settings, proxy
  unreachable) in the run's note;
- repeats of one event differ by less than 20 % in charge; WiFi steps may
  exceed that, which is itself a finding (note the RSSI from the serial log
  of a USB rehearsal);
- the sleep steps' median is flat (no periodic spikes beyond the ULP's).

A run that fails these is kept in `results/` but marked as such in its
report, and not used for conclusions.

## 6. Test runs

| Run | What | Purpose |
|---|---|---|
| T-0 | open VOUT, 30 s | PPK2 zero offset |
| T-1 | full sequence at 3.7 V, x3 | the baseline |
| T-2 | full sequence at 4.1 V and 3.4 V, x3 each | how the costs move with the cell's charge |
| T-V | sequence at 3.3, 3.2, 3.1, 3.0 V | where WiFi, the panel and the boot start failing: the floor for *Please charge* |
| T-R | a USB rehearsal before T-1: probe on USB, serial log watched, no PPK2 | checks the sequence runs, WiFi joins and the proxy answers, so the PPK2 runs are not wasted |

## 7. Outputs

Each run writes `results/<date>-<time>-<mV>mV/` with `report.md` (per step),
`segments.csv` (every repeat), `events.csv` (marker edges, exact), the 1 ms
trace (`trace_1khz.csv.gz`, not committed) and `meta.json` (commit, voltage,
PPK2 port, host, note). Reports and CSVs are committed; traces stay on the
lab machine.

From T-1 and T-2, a **battery-life model**: sleep current x time + per-poll
charge x 288 polls a day + switch sessions, against 390 mAh. It must name
which line dominates and how many days each optimisation in the firmware
README would add.

## 8. Phase 2 (not in the probe)

- **The real firmware, instrumented** (T-F): the display firmware built
  with `-DPOWER_MARKERS=1` marks its phases on the same two pins, ids
  22-28 (`FW_STEPS` in `ppk2_capture.py`, `PM_*` in the sketch):

  | Id | Phase |
  |---|---|
  | 22 | boot: first code to just before `M5.begin()` |
  | 23 | `M5.begin()` with the panel clear |
  | 24 | WiFi join |
  | 25 | fetch: `nohistory`, `trend12h`, plan B learning, radio off |
  | 26 | the scheduled draw, to the end of the refresh |
  | 27 | arming the wake sources, panel power save |
  | 28 | deep sleep, and the next wake's ROM boot |
  | 40, 41 | derived, not markers: the whole wake and the whole cycle |

  `ppk2_capture.py --firmware --duration-s 3600` records from the first
  marker for an hour (10 ms trace bins), and the report adds the charge
  per day implied by the whole cycles. The markers themselves cost about
  0.35 s at ~40 mA a wake (~2 % of it): compare builds that all carry them.
  Procedure:
  1. The spare board needs the real firmware's settings (WiFi, proxy) in
     NVS, as for the probe (SETUP.md), and a proxy that answers.
  2. Build and flash one variant (below); a USB rehearsal first, serial log
     watched: phases in order, polls every 5 minutes, and for light sleep
     the `light sleep: N times, M ms this wake` line.
  3. Unplug USB, start the capture, press the power button. The first cycle
     is a cold boot; the report's per-day line uses whole cycles only.
     **Do not touch the switch** during a run: toggle sessions are not
     marked and would land in a cycle.
  4. Three one-hour runs per variant, a fresh power-button start each.

  Variants (`--build-property "compiler.cpp.extra_flags=..."`):

  | Run | Flags | Expected from the probe |
  |---|---|---|
  | T-F0 | `-DPOWER_MARKERS=1` | baseline: ~580 mC a wake, ~79 mAh a day; settles the 7.1 s vs 4.3 s question (23 against the whole wake) |
  | T-F1 | `-DPOWER_MARKERS=1 -DCPU_MHZ=80` | 23, 26 and the waits cheaper by ~9 mA; WiFi (24) about the same |
  | T-F2 | `-DPOWER_MARKERS=1 -DLIGHT_SLEEP_REFRESH=1` | 23 and 26 near the panel's own current; perhaps ~400 mC less a wake |
  | T-F3 | all three | whether 80 MHz still adds anything once the waits sleep |

  For T-F2, also look at the panel after a few cycles (ghosting must be no
  worse than the plain build's) and at the serial log of the rehearsal (the
  light sleeps must end when the refresh does, not on the 2 s timer each
  time). Light sleep from an idle hook is new here: if the rehearsal hangs,
  resets or skips refreshes, stop and report rather than measure.
- **Optimisation variants still to build**: board off between polls (a
  shorter switch-off than `timerSleep()`); panel clear every N wakes;
  light sleep in switch sessions.
- **The low-battery path** (T-LB): since 0.14 the release firmware
  itself, no test flag: below 3.4 V at rest (read after `M5.begin()`,
  before the radio) a scheduled wake or a power-on draws *Please charge*
  and switches the board off. The threshold comes from the run-down logs
  of two boards (2026-12-10: last polls at 3046 and 3144 mV, 3.4 V reached
  2 h 15 min and 1 h 20 min before them). On the spare board, set up with
  the lab's WiFi and a proxy that answers, the PPK2 as the battery, USB
  unplugged: `host/ppk2_lowbatt.py` steps the supply and judges each step
  from the current (a WiFi peak is a second with a 1 ms mean over 120 mA, from the T-F0
  runs: WiFi join 160-305 mA, every other step 74 mA at most; off
  is 10 s under 20 µA; a wake is a second averaging over 10 mA):

  | Step | Supply | Held | Press | Pass when |
  |---|---|---|---|---|
  | 1 | 3.7 V | 7 min | power button | a poll (WiFi peak) |
  | 2 | 3.5 V | 7 min | | a poll |
  | 3 | 3.3 V | 7 min | | a wake, no WiFi peak, then off (~1 µA) |
  | 4 | 4.1 V | 2 min | | stays off: only a charger or the button starts it |
  | 5 | 4.1 V | 2 min | power button | a poll |
  | 6 | 3.3 V | 7 min | | a wake, no WiFi peak, off |
  | 7 | 3.3 V | 1 min | power button | the same: message, off, no WiFi |

  A step with a press waits for it, however long, and is held from the
  press: nobody needs to be at the bench at a set minute, only to come by
  three times (the start, after step 4, after step 6). Hold the button
  for about 2 s: a short press lets go before the firmware holds the
  power, and the board is off again within 2 s (the script says so and
  waits for another press). A peak in the 3 s
  after the board was off is the switch-on (1301 mA in a rehearsal, the
  boost's capacitors), not WiFi, which starts 8 s later. Single samples
  are not used: the rehearsal also had ~1 A ones through a whole wake.
  The supply changes only while the board rests: a step that ends in a
  wake runs on (60 s at most) until deep sleep or off, so no wake reads
  its battery on one side of a change and polls on the other.

  By eye: *Please charge* on the panel after steps 3, 6 and 7 (e-paper
  keeps it: a look at the next press will do). The steps
  keep 100 mV from the threshold, because the board's ADC reading can sit
  some tens of mV from the PPK2's voltage (`--above`/`--below` to change
  them). The current alone is the evidence: the marker capture cannot run
  at the same time (one script owns the PPK2). Run it three times;
  a single FAIL is a finding, not noise.
