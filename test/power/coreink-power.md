# M5Stack Core Ink: where the power goes

Bench measurements of the M5Stack Core Ink's current, explained from the
board's schematic, for anyone writing battery-powered firmware for it
(Arduino-ESP32, M5Unified). One board, supplied by a Nordic PPK2 at 3.7 V
unless stated, 2026-12-07 to 12-14.

## In short

- **Deep sleep costs 1.37 mA**, not the ESP32's microamps: half is
  resistors that draw whenever the board is on, the rest mostly the two
  converters. That alone is 33 mAh a day: at most 12 days on the 390 mAh
  cell. No firmware setting changes it. At 3.3 V it is 2.1 mA.
- **Switched off** (power latch released) the board draws **~1 µA**.
- **A fired RTC alarm adds 0.64 mA** until cleared. `M5.begin()` clears it
  by default.
- **Wake sources barely matter**: ext1 or a ULP polling every 20-100 ms
  are within ~5 µA of each other.
- **A panel refresh costs mostly time**: 41-43 mA, of which ~40 mA is the
  ESP32 waiting at 240 MHz.
- **There are two panels.** Older boards (GDEW0154M09) need a clear on
  every wake or they ghost; newer ones (GDEW0154D67) do not. A display
  firmware polling every 5 minutes lasts 4-5 days on an M09 board with the
  clear, about 7 days on a D67 board without it.
- **WiFi peaks at 270-340 mA** (1 ms means): short, twisted supply leads.

## How the board is powered

![Block diagram: battery and USB feed a 5 V boost converter through two diodes, then a 3.3 V buck converter for the ESP32 and the e-paper; the RTC runs on the battery; a power switch enables the boost converter while PWR_TRIG is low, which the power button, the RTC's interrupt, GPIO12 and USB can each pull low](img/coreink-block-diagram.svg)

Read from M5Stack's schematic (<https://docs.m5stack.com/en/core/CoreInk>);
component names are the schematic's. The excerpts are redrawn (KiCad
sources in `schematic/`).

![Schematic excerpt, power: USB through D8 and a PTC fuse to the charger and through D9, the battery through D10, into the SY7088 boost converter (5 V, feedback R43/R44, enable PS_EN with R35 to ground), then the SY8089 buck converter (3.3 V, feedback R39/R40). Below: Q4 (P-MOSFET) from the battery, its gate pulled up by R32 and connected through R36 to PWR_TRIG; Q4's drain drives PS_EN through R50 and the battery divider R41/R42 with C30 to GPIO35. Q5 (N-MOSFET) pulls PWR_TRIG low when GPIO12 (through D14) or USB (through D19 and R51) drives its gate; R33 pulls the gate down](img/coreink-power-sch.svg)

The battery feeds an SY7088 boost converter (5 V), then an SY8089 buck
(3.3 V for the ESP32, the panel and one RTC pull-up): every milliamp is
converted twice. USB feeds the same boost converter through a second
diode.

**The power switch**: the boost converter runs while `PWR_TRIG` is low.
Four things pull it low: the power button (while pressed), the RTC's `INT`
(until its flag is cleared), GPIO12 through Q5 (the latch, while the ESP32
holds it high), and USB (always). Hence:

- applying battery voltage does not start the board; the button or the
  RTC does;
- firmware must set GPIO12 high at once (a global constructor works), and
  hold it through deep sleep;
- with USB connected the board cannot switch off;
- the side switch (GPIO37/38/39, 10 kΩ pull-ups) can wake the ESP32 from
  deep sleep but cannot start a board that is off.

![Schematic excerpt, wake-up: the BM8563 RTC on the battery, its INT pulled up by R38 to the battery; D13 connects PWR_TRIG to INT, D12 connects GPIO19 (pulled up by R37 to the 3.3 V rail) to INT. The power button S1 pulls PWR_TRIG low through D6 and GPIO27 (R19 pull-up, C2) through D5. The side switch's three contacts pull GPIO37, GPIO39 and GPIO38 to ground, each with a 10 kΩ pull-up and 1 µF](img/coreink-wake-sch.svg)

**The RTC's `INT`** has two 10 kΩ pull-ups, to the battery (R38, 0.37 mA)
and through a diode to 3.3 V (R37, 0.27 mA): 0.64 mA while a fired alarm
holds it low. Writing 0 to the BM8563's register 0x01 clears flags and
enables. Firmware that sleeps before `M5.begin()` must do it itself.

**Always-on resistors**, at 3.7 V: the boost feedback divider (~0.34 mA),
the battery divider for GPIO35 (0.15 mA), the buck feedback divider
(~0.10 mA), `PWR_TRIG`'s and the enable line's pull-ups (0.07 mA):
**~0.66 mA**, half the floor.

## Measured figures

| State or step | Current | Charge, time |
|---|---|---|
| Off (latch released) | ~1 µA | |
| Deep sleep (any wake source) | 1.36-1.38 mA | 2.01 mA with the RTC's `INT` low |
| Light sleep | 2.9 mA | |
| CPU idle / busy, 240 MHz | 40 / 46.5 mA | |
| CPU idle / busy, 80 MHz | 31 / 36.5 mA | |
| `M5.begin()` with a full panel clear | 43 mA | 303 mC, 7.1 s |
| Quality refresh, first / next | 43 mA | 184 / 95 mC, 4.3 / 2.2 s |
| Fast refresh, first / next | 41 mA | 28 / 11 mC, 0.7 / 0.26 s |
| WiFi join, WPA2 + DHCP (with or without cached channel) | 65-69 mA, peaks 265-340 | 70-75 mC, 1.1 s |
| Connected idle, modem sleep / power save off | 50 / 130 mA | |
| HTTP GET 3.8 kB / 0.7 kB, LAN | ~150 mA | 13-16 / 6-8 mC |
| `M5.Power.timerSleep()` until the rail drops | 43 mA | 92 mC, 2.15 s |

From the probe's 8 runs; the panel figures are for the newer panel (D67).
The first refresh in a mode takes two to three times as long as the next.

## A real display firmware

A firmware that wakes every 5 minutes, joins WiFi, fetches two small JSON
documents, redraws and deep-sleeps, measured with step markers in one-hour
runs:

| | Per wake | Per day | On 390 mAh |
|---|---|---|---|
| D67 board, clear on every wake (14 °C) | 633 mC (the clear 350) | 82 mAh | 4.8 days |
| D67 board, no clear (20-21 °C) | 220-300 mC | 50-56 mAh | 7-7.7 days |
| M09 boards, with clear, on battery | | | 3.9 and 5.25 days (run-downs) |

Without the clear, deep sleep is ~60% of the energy. A weak WiFi signal
(-82 dBm) moved a run by ~6 mAh a day, so compare variants step by step,
not by the day.

**The two panels.** M5GFX reads the panel's id and picks
`Panel_GDEW0154M09` or `Panel_GDEW0154D67` (SSD1681); nothing on the
outside tells them apart.

| | M09 (older) | D67 (newer) |
|---|---|---|
| clear on every wake | needed: it ghosts at once without | not needed |
| with M5GFX 0.2.28 | as expected | a quality refresh right after a quality clear shows nothing; a first quality refresh without a clear goes black; a first refresh in `epd_fast` works |
| busy line | low while busy | high while busy |
| temperature | slower in the cold | `M5.begin()` 1.34 s at 20-21 °C, 2.54 s at 19 °C, nothing between |

**Tried, not worth it**:

- **80 MHz**: −19 mC a wake, ~3%.
- **Light sleep while the panel is busy** (woken by the busy line):
  `M5.begin()`'s wait 62 → 17 mC, nothing in the draw. But 3 of 5 runs
  drew 30-50% more in every step with the CPU or radio on, for the whole
  run (none of 9 runs without it); cause not found. Test such a change
  over several power-ons.
- **Board switched off between polls**, restarted by the BM8563 timer:
  1 µA off, a timer start with cold boot ~220-230 mC: ~19 mAh a day, about
  3 weeks. The cost: no wake on the side switch, and above 255 s the timer
  counts whole minutes from the chip's next tick, so it fired up to a
  minute early.

**Low battery**: reading the battery before the radio and switching off
below 3.4 V leaves 0.8-0.9 µA until a charger or the power button starts
the board. Two boards run down last polled at 3.05 and 3.14 V; the cell
sits at 3.6-3.8 V for days and then falls fast, so 3.4 V loses little.
For another board, log a run-down rather than copy the threshold.

## Measuring it yourself

![The PPK2 supplies the Core Ink's BAT pin and measures the current; D0 and D1 read the marker pins G25 and G26; a PC drives the PPK2 over USB; the Core Ink's own USB is unplugged](img/coreink-ppk2-setup.svg)

A PPK2 in source mode on `BAT` (pin 2) and `GND` (pin 1), the cell
disconnected, 100 kHz; logic VCC to `3V3` (pin 6), D0/D1 to G25/G26 (pins
16/14) as step markers. The test firmware ends each run by switching off
with an RTC alarm 20 s ahead, so one press of the power button starts a
series.

Pitfalls met:

1. **USB on the Core Ink powers the board.** It runs, the markers come,
   and the PPK2 reads ~0.03 mA. Check every run's sleep current.
2. **The supply alone does not start the board**: press the power button.
   A board that starts by itself has a fired RTC alarm pending, and reads
   0.64 mA high until it is cleared.
3. **The logic inputs need the board's 3V3** and read high without it;
   leave unused inputs open, so "all high" means no reference. The board
   switching off raises D0 and D1 together: not a marker.
4. **The logic inputs drop out** for a few samples in bursts: ignore
   levels under 0.2 ms (use 1 ms pulses) and discard a pulse train off its
   grid.
5. **`ppk2-api` 0.9.2's `get_samples()` loses its 4-byte alignment** after
   a read shorter than a sample: pass it whole samples only.
6. **Control runs**: repeat the plain build under the same conditions, and
   watch the steps a change should not touch.
7. **Note the room temperature** with every run, and use the PPK2's fixed
   device name (`/dev/serial/by-id/...`).

Not measured: the M09 panel on the PPK2, other supply voltages and
temperatures, more boards, and the split of the floor's unexplained
~0.7 mA.
