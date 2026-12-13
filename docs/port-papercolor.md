# Port to the M5Stack PaperColor

Status: **investigated, not started** (2026-12-13). No board yet. Nothing
in `firmware/` has changed. Facts below are from M5Stack's documentation
(docs.m5stack.com/en/core/PaperColor and its Arduino pages), the board's
schematic (V0.5, 2026-04-24), M5GFX's driver for the panel
(`src/lgfx/v1/panel/Panel_ED2208.inl`) and the panel's user manual as
Waveshare publishes it; unverified until a board is on the bench.

**Verdict so far:** the slow refresh is real and no software mode avoids
it (see "The refresh, in detail"). The board is only worth it if the
panel is an overview redrawn once a poll, the LEDs carry the urgent
state, and nobody pages through screens on it.

## Why this board

The plan is three tiers with one firmware:

| tier | board | doc |
|---|---|---|
| low cost | Waveshare ESP32-S3-Touch-ePaper-1.54 | `docs/port-waveshare-s3-154.md` (still to be investigated as that) |
| basic | M5Stack Core Ink | `firmware/minimed-coreink/README.md` |
| advanced | M5Stack PaperColor | this document |

The advanced version shows more at a glance: the value at the top, the
trend always visible in the middle, alarms at the bottom, in colour; and
two RGB LEDs say the state from across the room.

## The board

SKU C151. Schematic dated 2026-04, so a new product; price not stated.

| | PaperColor | Core Ink |
|---|---|---|
| SoC | ESP32-S3R8, 16 MB flash, 8 MB octal PSRAM | ESP32-PICO-D4, no PSRAM |
| panel | 4" E Ink Spectra 6 (ED2208-DOA / EL040EF1), 400×600, white, black, red, yellow, green, blue | 1.54", 200×200, black and white |
| full refresh | 12 s typical at 25 °C (panel manual); "19s" (Waveshare, same panel); "approximately 15 ~ 30 s, depending on the complexity of the color distribution" (M5Stack) | about 2-3 s |
| fast or partial refresh | none: every update is the one full waveform, see below | yes |
| LEDs | 2 RGB, data G21 (`NEO_GRB + NEO_KHZ800`, WS2812-like), power switched by the M5PM1 (`LDO3V3_EN_PP`) | none |
| input | buttons A / B / C on G10 / G9 / G1, power button (click on, double-click off, 3 s download mode) | 3-way switch, top button, power button |
| sound | 1 W speaker, ES8311 codec, AW8737A amplifier (audio power G45, amp enable G46) | buzzer |
| RTC | RX8130CE (0x32), IRQ on G7 and on the M5PM1 | BM8563 |
| power | M5PM1 power chip (0x6e); level L0 keeps only the M5PM1 and the RTC on | GPIO12 latch |
| battery | 1250 mAh; `M5.Power.getBatteryVoltage()` | 390 mAh |
| current | "Standby: 92.53uA" (conditions not stated), "Full Load: 211.97mA" | |
| other | SHT40, microSD, IR transmitter, microphone, Grove port A | |
| size | 70.8 × 103.9 × 8.5 mm, 73 g | 56 × 40 × 16 mm |

Pins (product page pin map):

| function | pin |
|---|---|
| e-paper SCK / MOSI / CS / DC / RST / BUSY | 15 / 13 / 44 / 43 / 12 / 11 (SCK, MOSI shared with microSD) |
| e-paper power | M5PM1 PYG0 |
| RGB LED data | 21 |
| I2C SDA / SCL (M5PM1, RTC, SHT40, codecs) | 3 / 2 |
| buttons A / B / C | 10 / 9 / 1 |
| RTC IRQ | 7 (and M5PM1 PYG2) |

Software: board "M5PaperColor" in the M5Stack board package (≥ 3.2.7),
M5Unified ≥ 0.2.15 (≥ 0.2.21 for the M5PM1 RTC example), M5GFX ≥ 0.2.21,
library `m5stack/M5PM1`. The Core Ink firmware already builds on
M5Unified and M5GFX, so the display, battery and RTC calls carry over.

## The refresh, in detail

**The panel is E Ink's EL040EF1.** M5Stack calls it "ED2208-DOA
(EL040EF1)"; the user manual of Waveshare's 4inch e-Paper HAT+ (E), a
400×600 Spectra 6 module, shows EL040EF1 in its block diagram, so the
manual applies. It is an "all in one IC" panel: source and gate driver,
timing controller, PMIC and the waveform in OTP on the glass; the
controller's name is not published. The schematic shows the usual
external booster parts on the FPC (GDRH/RESEH, PREVGH/PREVGL, an inductor
and a Schottky) and the panel's 3.3 V (`EPD_3V3_L3B`) switched by an
MT9700 load switch from `PY_EPD_EN` (M5PM1 PYG0).

From the panel manual (Waveshare's copy):

| | |
|---|---|
| update time | 12 s typical at 25 °C (no minimum, no maximum, no other temperature) |
| operating temperature | 0 to 50 °C |
| operating current | 15.4 mA typical, 22.7 mA maximum (white to colour stripes; white to 6-colour noise) |
| stand-by current | 55.6 µA |
| refresh interval | at least 180 s, and at least once every 24 h (Waveshare wiki) |
| after cold | "may cause color cast"; 6 hours at 25 °C before refreshing (Waveshare wiki) |
| lifetime in refreshes | not stated |

**No fast mode exists.** In M5GFX's `Panel_ED2208`, `setEpdMode()` picks a
dithering method only (`epd_fastest`: none; `epd_fast`: Bayer;
`epd_text` and `epd_quality`: pair dithering). Every update sends the
same command, `AUTO` (0x17, 0xA7: power on, refresh, power off, deep
sleep), which runs the panel's one waveform from OTP. The driver's own
comment: "A full refresh takes about 15 to 30 s (depends on the image)."
A faster waveform would have to come from E Ink in the panel's OTP; E Ink
announced a "second-generation waveform architecture" for Spectra in
March 2025 (Ripple), with no figures found and nothing in this driver.

**What can be done:**

- *Partial window.* The driver sends only the changed rectangle (command
  0x83); "The refresh takes as long as a full one, but the rest of the
  panel keeps its image instead of flashing." So the value band flashes
  every poll, but a band that did not change stays still.
- *The ESP32 need not wait.* `AUTO` ends in the panel's own deep sleep, so
  the S3 can start the refresh and go to sleep, provided `PY_EPD_EN`
  stays on through the sleep level (to check). Panel energy per refresh:
  15.4 mA × ~20 s ≈ 0.09 mAh, ≈ 25 mAh a day at 288 refreshes; small
  against 1250 mAh. Energy is not the problem; the time is.
- *Don't refresh what didn't change.* The chart moves every poll (the
  window ends now), so it is redrawn every poll; alarms and the stats
  only when they change.

**What it means for the design:**

- Every 5 minutes, the value (and the chart) flashes through colours for
  12-30 s: 4-10 % of the time the top two thirds are unreadable.
- In a dark bedroom a reflective panel is unreadable anyway; at night the
  LEDs are the display.
- Paging through screens with the buttons costs 15-30 s per press and
  breaks the 180 s interval: the Core Ink's extra screens (stats, pump,
  info, LAST ALARMS, LAST POLLS) do not carry over as screens. What
  matters goes on the one screen; the rest stays on the desktop and the
  page.
- Anything urgent (a low, an alarm) shows on the LEDs and the speaker at
  once; the panel follows 15-30 s later.
- Below about 15 °C (a cold room in winter, a car) the refresh is slower
  and colours may cast; the panel is not rated below 0 °C.

## Screen layout

Portrait, 400×600, three bands:

| band | height (first guess) | content |
|---|---|---|
| top | ~170 px | the value, very large, with the trend arrow, age of the reading, link state; the stale banner replaces the age at 20 minutes |
| middle | ~300 px | the trend, always: 3 hours (12 by the B button), with the event lanes of `/carelink/events` (basal, corrections, boluses over, meals under) |
| bottom | ~130 px | the current alarm, else the last 2-3 of `alarmHistory`; "No alarms" when empty |

Colour where it carries meaning, not as decoration (more colour also
means a longer refresh):

- the 70-180 band in the chart a light fill; the line red below 70,
  yellow above 180 (the same thresholds as the LEDs, see below);
- the value red below 70;
- an alarm in red, an alert in yellow;
- boluses and corrections blue, as on the desktop and the page.

The other Core Ink screens (stats, pump, info, LAST ALARMS, LAST POLLS)
do not carry over as screens: at 15-30 s per refresh, paging is not
usable (see "The refresh, in detail"). The time-in-range shares could go
in a line under the chart; setup details (network, MAC, version) on a
screen shown only after setup and on a long press.

Reading `/carelink/events` is new for the display. It was kept off the
Core Ink for its heap; with 8 MB PSRAM that reason is gone here. A 404
(an older proxy) means no lanes, as on the desktop.

## The LEDs

Status from afar, two LEDs, two jobs:

| LED | colour | meaning |
|---|---|---|
| 1, glucose | green | fresh reading in range |
| | yellow | high (threshold: open) |
| | red, blinking | low (threshold: open) |
| | off | anything unknown: stale (20 minutes), link fault, no sensor data, booting |
| 2, events | blue | a meal bolus given within the last N minutes (N: open) |
| | off | none |

Why two: a meal bolus is often given while the value is high, so blue and
yellow would compete for one LED. Why red blinks: red and green are the
pair a colour-blind caregiver confuses.

**The rule that matters: never a stale green.** These LEDs keep the last
colour they were sent for as long as they have power. A hung board, a
watchdog loop, or a proxy that stopped answering would leave a green LED
saying all is well. So:

- LED 1 is set from the same state the screen is drawn from, by the same
  rules (age from epochs, stale at 20 minutes, link states, alarm window);
  no separate logic.
- Every path that cannot vouch for the data turns both LEDs off: the
  stale banner, a link fault, a failed poll past the stale limit, the
  watchdog's snapshot redraw, *Please charge*, setup mode.
- Off means "don't know, look at the screen", never "fine". The handout
  must say so.
- On USB power, green may be a slow heartbeat blink driven by the CPU, so
  a hang shows as a steady colour or dark rather than a reassuring blink.
  Needs the board awake (light sleep), so on USB only.

**Power.** At level L0 the M5PM1 cuts the LED supply, so an LED that
stays lit needs a higher sleep level, and a lit WS2812-type LED draws a
few mA. A first guess (not measured): one lit LED adds 50-120 mAh a day
against the 1250 mAh battery. Proposal: LEDs fully working on USB; on
battery, only red (low) and off. To be decided after the PPK2 figures.

**Delay.** CareLink uploads every 5 minutes and the display polls every
5 minutes, so blue appears 5-10 minutes after the bolus, and a change of
colour can lag a reading by up to one poll.

The LED rules join the shared rules in `docs/display-messages.md` as a
display-only addition (the desktop and the page have no LEDs).

## Controls

| | Core Ink (switch) | PaperColor |
|---|---|---|
| trend 3 h ↔ 12 h | press on the trend screen | B (a 15-30 s refresh) |
| network details | press on info | hold A |
| configuration wipe | hold 5 s, then a dialog | hold B 5 s, then the dialog |
| wake from sleep | any switch move | any button (to check: which buttons can wake the S3 at the chosen sleep level) |

Fewer events than on the other boards: there is one main screen, not a
ring of screens.

## How the code is split

The board layer planned in `docs/port-waveshare-s3-154.md` ("How the code
is split") gets a third column; this board is the easiest of the three
there, because M5Unified knows it:

| function | PaperColor |
|---|---|
| `board_begin(clear)` | `M5.begin` (M5PM1 rails, e-paper power) |
| `board_display()` | `M5.Display` |
| `board_battery_mv()` | `M5.Power` |
| `board_power_off()` | M5PM1 shutdown, RTC timer armed (level L0) |
| `board_beep()` | `M5.Speaker` (audio rail on, amplifier on, wait out the note) |
| `board_input()` | buttons A / B / C |
| `board_arm_wake()` | buttons, RTC IRQ |
| `board_rtc_set()` | `M5.Rtc` (RX8130CE) |
| `board_leds(state)` | new; a no-op on the other boards |

The real work is in `screens.cpp`: 1266 lines written for a fixed
200×200 panel (`PANEL_W`, `PANEL_H` in `screens.h`). The main screen and
the trend get a second layout; the drawing rules for the trend (scale,
70/100/180 lines, gaps, hour labels) stay one function with the size as
a parameter.

## Bench checks, before any port work

| check | passes when |
|---|---|
| refresh of a main-screen mock-up, three colours | time it (BUSY low to high); how it looks while it flashes, from across the room |
| partial window: only the value band | the rest stays still; time it |
| refresh at ~15 °C (a cold bedroom) | time it; colour cast |
| start a refresh, deep-sleep the S3 | the refresh completes; `PY_EPD_EN` held at that sleep level |
| PPK2: one wake (WiFi, fetch, quality refresh) | figure for the day at 288 wakes |
| PPK2: sleep at L0, and at the level that keeps LEDs on, LEDs dark and lit | sleep current, LED cost |
| RTC wake from L0 | the board comes back after 20 s, 50 times in a row |
| buttons as wake source | which buttons wake from which level |
| speaker | a tone heard from another room; its energy |
| LED stale rule | kill the proxy: LEDs off by the 20-minute mark; force a watchdog reset: LEDs off after the snapshot redraw |

## Order of work

1. Buy one board; the bench checks above. Stop here if the refresh is
   unusable every 5 minutes.
2. The board layer (shared with the Waveshare plan), no change in
   behaviour, verified on a Core Ink.
3. The PaperColor half, the 400×600 layout, the events lanes.
4. The LEDs and their stale rule; `docs/display-messages.md` updated.
5. The alarm tone.
6. A run-down on battery with `-DBATTERY_LOG=1`.
7. Release: the workflow builds all boards, the flasher offers them; the
   handout gets a PaperColor page explaining the LEDs (off = look at the
   screen).

## Open questions

Clinical, for the caregivers:

- Red from below 70 (the display's early-warning band) or below 65 (the
  hypo threshold and the pump's low limit)?
- Yellow from 180 (the top of the band) or higher?
- How long does blue stay on after a meal bolus?
- LEDs on battery at all, or on USB only?

Hardware:

- Is a 12-30 s flash every 5 minutes acceptable to look at, with one
  screen and no paging? (Decides whether this board is worth porting to.)
- Does E Ink's 2025 Spectra waveform ever reach this panel's OTP, and
  how fast is it?
- The panel's lifetime at 288 refreshes a day (about 105 000 a year);
  the manual does not state it.
- The price, against the Core Ink and the Waveshare board.
