# Port to the M5Stack PaperColor (investigated)

Investigated 2026-12-13 from M5Stack's documentation, the schematic (V0.5),
M5GFX's `Panel_ED2208` and the panel manual; no board yet. Meant as the
"advanced" display: a 4" colour panel with the value, the trend and alarms
on one screen, and two RGB LEDs readable across the room.

**Verdict**: every update takes 12-30 s, and no software mode avoids it.
Worth it only as one overview redrawn once a poll, with the LEDs carrying
the urgent state and no paging through screens.

## The board

| | PaperColor | Core Ink |
|---|---|---|
| SoC | ESP32-S3R8, 16 MB flash, 8 MB PSRAM | ESP32-PICO-D4 |
| panel | 4" E Ink Spectra 6 (EL040EF1), 400×600, six colours | 1.54" 200×200, black and white |
| refresh | 12 s typical at 25 °C, 15-30 s by M5Stack; no fast or partial mode | 0.3-2 s |
| LEDs | 2 RGB (WS2812-like, G21), power switched by the M5PM1 | none |
| input / sound | buttons A/B/C (G10/G9/G1), power button / speaker via ES8311 | 3-way switch / buzzer |
| RTC / power | RX8130CE / M5PM1 power chip (level L0: only PM1 and RTC on) | BM8563 / GPIO12 latch |
| battery | 1250 mAh | 390 mAh |

M5Unified and M5GFX support it (board "M5PaperColor", M5Unified ≥ 0.2.21),
so the display, battery, RTC and speaker calls carry over.

**The refresh.** M5GFX's `setEpdMode()` only picks a dithering; every update
runs the panel's one OTP waveform (`AUTO`, 0x17). A partial window keeps the
rest of the panel still but takes as long. The panel sleeps by itself after
`AUTO`, so the ESP32 need not wait (~25 mAh a day for 288 refreshes). The
manual asks for at least 180 s between refreshes, and the colours may cast
below ~15 °C (not rated under 0 °C). So: the top two thirds flash for
12-30 s every 5 minutes; no paging; urgent states go to the LEDs and the
speaker at once.

## Design

- **Screen**, portrait, three bands: the value with trend arrow and age
  (~170 px); the trend always, 3 h or 12 h, with the event lanes of
  `/carelink/events` (~300 px; PSRAM removes the heap reason the Core Ink
  skips them); the current alarm or the last few (~130 px). Colour only
  where it means something: red below 70, yellow above 180, alarms red,
  alerts yellow, boluses blue.
- **LEDs**: LED 1 green in range, yellow high, red blinking low; LED 2 blue
  after a meal bolus. **Never a stale green**: LED 1 is set from the same
  state as the screen, and every path that cannot vouch for the data
  (stale, link fault, watchdog redraw, *Please charge*, setup) turns both
  off. Off means "look at the screen". A lit LED costs mA (a higher sleep
  level): perhaps LEDs on USB, only red on battery; measure first.
- **Controls**: B toggles 3 h / 12 h, hold A for network details, hold B
  5 s for the wipe; any button wakes.
- **Code**: a third column in the board layer of the
  [Waveshare plan](port-waveshare-s3-154.md), plus `board_leds()`; the work
  is a second layout in `screens.cpp` (written for 200×200).

## Before any port work

Buy one board and check: the refresh time and look of a mock-up from
across the room (stop here if unusable every 5 minutes), a partial window,
a refresh at ~15 °C, a refresh completing while the S3 sleeps, the PPK2
(one wake; sleep at L0 and with LEDs lit), an RTC wake from L0 50 times,
which buttons wake, the speaker from another room, the LED stale rule
(kill the proxy; force a watchdog reset).

Open, for the caregivers: red from 70 or 65; yellow from 180 or higher;
how long blue stays on; LEDs on battery at all. For the hardware: the
panel's lifetime at ~105,000 refreshes a year; the price.
