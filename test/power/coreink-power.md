# M5Stack Core Ink: where the power goes

Bench measurements of the M5Stack Core Ink's current consumption, explained
from the board's schematic, for anyone designing battery-powered firmware
for this board. This page only assumes the board, the Arduino-ESP32 core and
the M5Unified library.

> **Status.** One board, supplied at 3.7 V. Eight complete runs of a 21-step
> test sequence on 2026-12-08: five with the RTC's interrupt line released,
> three with it held low (see "The RTC's interrupt line"). Ranges below are
> over those runs. The room temperature was not recorded; the same room
> read about 14 °C on the following days, and e-paper refreshes are slower
> in the cold. The board turned out to have the newer of the two panels
> the Core Ink ships with (GDEW0154D67, see "Measured since"). Later
> measurements of a real display firmware, at 3.3-4.1 V and at 19-21 °C,
> are in "Measured since", near the end.

## In short

- **Deep sleep costs 1.37 mA on this board**, not the ESP32's own
  microamps. About half of that is resistors that draw current whenever
  the board is on; the rest is mostly the two power converters. Sleep
  alone uses 33 mAh a day: the 390 mAh cell lasts at most 12 days, even if
  the board never wakes. No firmware setting changes this.
- **An RTC alarm that has fired adds 0.64 mA until it is cleared.** The
  RTC's interrupt line then sits low against two 10 kΩ pull-ups. Every
  sleep figure goes up by that much: 2.01 mA in deep sleep. M5Unified's
  `M5.begin()` clears it with its default settings; firmware that sleeps
  before calling it has to clear it itself.
- **Switched off** (power latch released, RTC alarm set) the board draws
  **about 1 µA**, more than 1000 times less than in deep sleep.
- **The ESP32's wake sources barely matter.** ext1, or the ULP polling two
  pins every 20-100 ms, change the deep-sleep current by at most about 5 µA.
- **The display costs mostly time.** During a refresh the board draws
  43 mA, of which about 40 mA is the ESP32 waiting for the panel at
  240 MHz. The first refresh in a waveform mode takes two to three times as
  long as the ones after it.
- **A typical wake** (join WiFi, fetch a few kB, one fast refresh) costs
  about **0.11 C (0.03 mAh)**, about 9 mAh a day at one wake every
  5 minutes.
- **WiFi draws peaks of 270-340 mA** (1 ms means; the true peaks are
  higher). The supply and its leads have to deliver that.
- **There are two panels, and they behave differently.** Older boards
  have a GDEW0154M09, newer ones a GDEW0154D67. On the older one a
  firmware has to clear the panel on every wake or it ghosts; the newer
  one needs no clear, but with M5GFX its first refresh after a clear can
  show nothing at all. The clear decides much of the battery life: a
  display firmware polling every 5 minutes lasts about 7 days on a D67
  board without it, against 4-5 days on an M09 board with it.
- **The floor rises as the battery empties**: 2.1 mA at 3.3 V against
  1.37 mA at 3.7 V (the boost converter at a lower input).

## How the board is powered

![Block diagram: battery and USB feed a 5 V boost converter through two diodes, then a 3.3 V buck converter for the ESP32 and the e-paper; the RTC runs on the battery; a power switch enables the boost converter while PWR_TRIG is low, which the power button, the RTC's interrupt, GPIO12 and USB can each pull low](img/coreink-block-diagram.svg)

What follows is read from M5Stack's schematic of the board, published with
its documentation at <https://docs.m5stack.com/en/core/CoreInk>. The
component names (Q4, R38 and so on) are the schematic's. The two
excerpts below are redrawn (KiCad sources in `schematic/`), with the
connections and values of the original and a layout of our own;
decoupling capacitors, the charger and the expansion connectors are left
out.

![Schematic excerpt, power: USB through D8 and a PTC fuse to the charger and through D9, the battery through D10, into the SY7088 boost converter (5 V, feedback R43/R44, enable PS_EN with R35 to ground), then the SY8089 buck converter (3.3 V, feedback R39/R40). Below: Q4 (P-MOSFET) from the battery, its gate pulled up by R32 and connected through R36 to PWR_TRIG; Q4's drain drives PS_EN through R50 and the battery divider R41/R42 with C30 to GPIO35. Q5 (N-MOSFET) pulls PWR_TRIG low when GPIO12 (through D14) or USB (through D19 and R51) drives its gate; R33 pulls the gate down](img/coreink-power-sch.svg)

**The power path.** The battery (`SYS_BAT`, also the `BAT` pin of the bottom
header) feeds the SY7088 boost converter through a Schottky diode (D10),
board on or off. The boost converter makes 5 V; the SY8089 buck converter
makes the 3.3 V rail (`MCU_VDD`) for the ESP32, the panel and the RTC's
second pull-up from that 5 V. Every milliamp the ESP32 uses is converted
twice. USB feeds the same boost converter through a fuse and a second
diode (D9), and charges the battery through the TP4057.

**The power switch.** The boost converter runs while its enable line
(`PS_EN`) is high. A P-channel MOSFET (Q4) from the battery drives that
line, so Q4 switches the board without carrying its current. Q4's gate is
pulled up to the battery through 100 kΩ (R32) and connects through 47 Ω
(R36) to the line `PWR_TRIG`: while nothing pulls `PWR_TRIG` low, the
board is off. Four things pull it low, each through a diode or a
transistor:

| What | How | Lasts |
|---|---|---|
| The power button | directly | while pressed |
| The RTC | its open-drain `INT` output | until the alarm flag is cleared |
| GPIO12 (the latch) | through an N-channel MOSFET (Q5) | while the ESP32 holds it high |
| USB 5 V | through the same MOSFET | while USB is connected |

This explains what you see when switching on:

- **Applying battery voltage does not start the board.** It sits at about
  1 µA until one of those pulls `PWR_TRIG` low.
- **The firmware has to set GPIO12 high at once.** The power button only
  starts the board; without the latch the board switches off again when it
  is released. Setting it from a global constructor, before `setup()`, works.
- **While USB is connected the board cannot switch off**: USB keeps Q5 on.
- **A board with a fired, uncleared RTC alarm starts as soon as it gets
  supply**, without the button: `INT` is already low.
- **The side switch (GPIO37/38/39) is not connected to the power switch.**
  It has 10 kΩ pull-ups to the 3.3 V rail and switches to ground. It can
  wake the ESP32 from deep sleep but cannot start a board that is off. A
  design that switches the board off between wakes gives up waking on the
  switch; the power button and the RTC are left. (The power button also
  reaches GPIO27, so firmware can read it.)

![Schematic excerpt, wake-up: the BM8563 RTC on the battery, its INT pulled up by R38 to the battery; D13 connects PWR_TRIG to INT, D12 connects GPIO19 (pulled up by R37 to the 3.3 V rail) to INT. The power button S1 pulls PWR_TRIG low through D6 and GPIO27 (R19 pull-up, C2) through D5. The side switch's three contacts pull GPIO37, GPIO39 and GPIO38 to ground, each with a 10 kΩ pull-up and 1 µF](img/coreink-wake-sch.svg)

**The RTC's interrupt line.** The BM8563's `INT` has two 10 kΩ pull-ups:
one to the battery (R38), and one to the 3.3 V rail (R37), which reaches
`INT` through a diode and also goes to GPIO19, where the ESP32 reads it.
The alarm and timer pull `INT` low when they fire, and keep it low while
their flag is set and their interrupt is enabled. Until then, both
pull-ups draw current:

| Path | Current |
|---|---|
| R38, battery to `INT`: 3.7 V / 10 kΩ | 0.37 mA |
| R37, 3.3 V rail through the diode: (3.3 - 0.6) V / 10 kΩ | 0.27 mA |
| **Together** | **0.64 mA**, the difference measured with the line low and released |

Clearing the flag, or disabling the interrupt, releases the line. In the
BM8563 that is control/status register 2 (address 0x01): AF and TF (bits 3
and 2) are the flags, AIE and TIE (bits 1 and 0) enable them; writing 0
clears all four. M5Unified's `M5.begin()` does this by default
(`cfg.disable_rtc_irq = true`), and `M5.Power.timerSleep()` clears and
re-arms the alarm.

This was measured directly. A first version of the test firmware ran its
sleep steps before `M5.begin()` and left the line as it found it: runs
started by the power button read 1.37 mA in deep sleep, runs started by
the RTC alarm 2.01 mA. A second version writes 0 to that register at the
start of each run: runs started by the RTC alarm then read 1.36-1.37 mA,
the same as with the button.

**What draws current whenever the board is on.** Calculated from the
schematic's resistor values, at a 3.7 V battery, before conversion losses:

| Resistors | What for | From the battery |
|---|---|---|
| R43 + R44, 19.7 kΩ at 5 V | the boost converter's feedback divider | ~0.34 mA |
| R41 + R42, 25.1 kΩ | the battery-voltage divider for GPIO35 | 0.15 mA |
| R39 + R40, 27.1 kΩ at 3.3 V | the buck converter's feedback divider | ~0.10 mA |
| R32, 100 kΩ | `PWR_TRIG`'s pull-up, held low by the latch | 0.04 mA |
| R50 + R35, 110 kΩ | the boost converter's enable line, from Q4 | 0.03 mA |
| **Total** | | **~0.66 mA** |

That is about half of the 1.37 mA deep-sleep floor. The rest, about
0.7 mA, is not measured separately: the two converters' own consumption at
almost no load and their losses, the ESP32 in deep sleep (about 10 µA by
its datasheet), and the panel's controller.

## The board's power states

| State | How you get there | What can start it again | Current |
|---|---|---|---|
| **Off** | release the latch (GPIO12 low); `M5.Power.timerSleep()` sets the RTC alarm and does this | the power button, the RTC alarm, USB | ~1 µA |
| **Deep sleep** | `esp_deep_sleep_start()` with the latch held | any ESP32 wake source: timer, ext0/ext1, ULP, plus the above | 1.37 mA (2.01 mA with the RTC's `INT` low) |
| **Light sleep** | `esp_light_sleep_start()` | ESP32 wake sources | 2.90 mA (3.50 mA) |
| **Awake** | | | 31-150 mA, see below |

## Measured figures

Supply 3.70 V on `BAT`, battery disconnected, USB unplugged. Each row is one
segment of the test sequence: the average current over the segment, the
median of its 1 ms means, the highest 1 ms mean, and the charge drawn
(1 mAh = 3.6 C). Ranges are over the runs: per run, steps with several
repeats count as their mean.

### Sleep and off

| What | RTC `INT` released (5 runs) | RTC `INT` low (3 runs) | Notes |
|---|---|---|---|
| Deep sleep, timer wake only | 1.366-1.371 mA | 2.019-2.023 mA | 30 s each |
| Deep sleep, + ext1 on one pin | 1.357-1.373 mA | 2.010 mA | |
| Deep sleep, + ULP reading two RTC pins every 50 ms | 1.359-1.376 mA | 2.012-2.013 mA | |
| Deep sleep, + same ULP program every 100 ms | 1.359-1.364 mA | 2.011-2.012 mA | |
| Deep sleep, + same ULP program every 20 ms | 1.364-1.368 mA | 2.015-2.017 mA | |
| Light sleep, timer wake | 2.83-2.90 mA | 3.50 mA | 5 s |
| Wake from deep sleep and straight back | 1.38-1.40 mC per wake | 1.31-1.32 mC per wake | above the sleep floor; 10 wakes per run |
| Board off, RTC alarm set | ~0.001 mA | ~0.001 mA | 27 s, at the PPK2's floor |

The median of the deep-sleep current is 0.04-0.08 mA below its average
(1.28-1.31 and 1.97-1.98 mA): the converters work in bursts, and the 1 ms means show
short peaks of 55-70 mA a few times a second.

**The wake sources.** In every run the five deep-sleep rows lie within
15 µA of each other, and which row is highest changes from run to run. The
ULP polling every 20 ms draws 4-5 µA more than every 100 ms, in all eight
runs. At 50 ms it is within a few µA of ext1. In the frequency spectrum of the sleep current, none of the ULP rates
(10, 20, 50 Hz) stands above the noise.

### CPU

| What | Average | Notes |
|---|---|---|
| CPU idle (`delay()`), 240 MHz | 39.8-40.4 mA | 5 s |
| CPU busy loop, 240 MHz | 46.1-47.0 mA | |
| CPU idle, 80 MHz | 30.6-30.8 mA | |
| CPU busy loop, 80 MHz | 36.2-36.6 mA | |

Over the five runs with the RTC's `INT` released. With it low, idle at
80 MHz reads 0.5 mA higher; at the other rows the difference is lost in the
spread.

### Display

| What | Duration | Average | Charge | Notes |
|---|---|---|---|---|
| `M5.begin()` with a full panel clear | 7.06 s | 42.9-43.2 mA | 303-305 mC | the most expensive single event measured |
| Quality refresh, first after `M5.begin()` | 4.27 s | 43.0-43.3 mA | 184-185 mC | |
| Quality refresh, the next two | 2.22 s | 42.9-43.2 mA | 95-96 mC | |
| Fast refresh, first after the quality ones | 0.69 s | 41.2-41.5 mA | 28.3-28.5 mC | |
| Fast refresh, the next two | 0.26 s | 40.9-41.2 mA | 10.7-10.9 mC | 9 times cheaper than quality |

Over all eight runs: these steps come after `M5.begin()`, which releases the
RTC's `INT`.

Each refresh redraws the whole screen in M5GFX's `epd_quality` or
`epd_fast` mode and waits for the panel (`waitDisplay()`). The board draws
41-43 mA throughout, only 1-3 mA more than the CPU idling at 240 MHz: most
of a refresh's cost is the ESP32 waiting. What makes the first refresh in
a mode two to three times longer was not investigated; a firmware that
wakes, initialises the display and refreshes once pays the first-refresh
cost every time.

### WiFi and HTTP

| What | Duration | Average | Peak (1 ms) | Charge |
|---|---|---|---|---|
| Join with scan, WPA2, DHCP | 1.08 s | 65.4-67.4 mA | 273-338 mA | 70.6-73.3 mC |
| Join with cached channel and BSSID, DHCP | 1.08 s | 64.7-69.4 mA | 265-333 mA | 69.6-74.7 mC |
| Connected, idle, modem sleep (default) | 5 s | 48.1-54.0 mA | 159-170 mA | |
| Connected, idle, power save off | 5 s | 129.3-130.4 mA | 161-171 mA | |
| HTTP GET, 3.8 kB response, LAN server | 0.085-0.110 s | 148-154 mA | 206-232 mA | 12.9-16.2 mC |
| HTTP GET, 0.7 kB response, LAN server | 0.04-0.06 s | 141-146 mA | 211-233 mA | 5.7-8.2 mC |

Over all eight runs; each run's figure is the mean of three repeats, and
the peak column the mean of their peaks.

Measured on one access point with a strong signal (about -40 dBm). On that
network, connecting with the cached channel and BSSID saved nothing. In
modem sleep the median is 40 mA, the CPU idling: the radio adds its
beacon wake-ups on top.

### Switching off

| What | Duration | Average | Charge |
|---|---|---|---|
| `M5.Power.timerSleep()`, from the call to the rail dropping | 2.15 s | 42.2-43.4 mA | 91-93 mC |

On the Core Ink, M5Unified's `timerSleep()` first puts the display to sleep
and waits for it, then pulses GPIO12 low and high five times, 50 ms each;
the rail drops at the first low. Almost all of the 2.15 s goes before
that, most likely in the display's sleep sequence (not checked
separately). With USB connected the board stays on; `timerSleep()` then
puts the ESP32 in deep sleep with GPIO19 (the RTC's `INT`) as its wake
source, so the alarm restarts the chip instead of switching the board on.

## What it means for a design

**An example budget.** Wake every 5 minutes (288 times a day), join WiFi,
fetch 3.8 kB, refresh the panel once in fast mode, deep-sleep again:

| Item | Per wake | Per day |
|---|---|---|
| Deep-sleep floor, 1.37 mA around the clock | | 32.9 mAh |
| Wake 1.4 + join 71 + fetch 13 + first fast refresh 28 mC | 113 mC | 9.1 mAh |
| **Total** | | **42 mAh: about 9 days on 390 mAh** |

- **With an RTC alarm left pending**, the floor is 2.01 mA: 48.2 mAh a day
  and 57 mAh in total, about 7 days. Clear it.
- **With `M5.begin()` and a full clear on every wake** (305 mC), add
  24 mAh a day: 66 mAh in total, about 6 days. Many applications do this;
  it is the most expensive single item. Initialise the display without
  clearing it, and refresh in fast mode where the ghosting is acceptable.
  Whether that is possible depends on the panel ("Measured since"): the
  older M09 ghosts without the clear.
- **Light-sleep while the panel refreshes.** The ESP32 waiting at 240 MHz is
  most of a refresh's cost; at 80 MHz it is 9 mA less, and in light sleep
  (2.9 mA) almost nothing. Measured later in a real firmware: it works,
  with a caveat ("Measured since").

**Switching off instead of deep sleep.** Between wakes the board then draws
about 1 µA instead of 1.37 mA. In exchange, every wake pays a switch-off
(92 mC through `M5.Power.timerSleep()`) and a cold boot, whose cost is
**not yet measured**. Without the cold boot the same example comes to about
16 mAh a day, under half of deep sleep's 42 mAh. The cold boot, including
whatever the firmware has to initialise again, decides how much of that
remains. A shorter switch-off sequence than `timerSleep()`'s, one that does
not wait for the display, would save most of its 92 mC.

**Smaller points:**

- **Keep modem sleep on** while connected and waiting: 50 mA instead of
  130 mA.
- **Run the CPU at 80 MHz** where speed does not matter: about 9 mA less
  than at 240 MHz, idle or busy.
- **Light sleep (2.9 mA) saves little over deep sleep (1.37 mA)** on this
  board, and resumes faster.
- **For waking on the side switch, ext1 and a ULP polling loop cost the
  same** within a few µA, so choose by what the wake logic needs. (ext0 was
  not measured.)
- **Half the floor is fixed by the board.** Larger feedback and divider
  resistors would lower it; that is a hardware change.

## Measured since (2026-12-09 to 12-13)

The same board, now running a real display firmware (wake every 5 minutes,
join WiFi, fetch two small JSON documents, redraw, deep sleep) built with
step markers on the same two pins, one-hour runs, three or more per
configuration. Only the conclusions are here; the figures behind them are
with the runs.

**The two panels.** M5GFX reads the panel's ID at start-up and picks a
driver: `Panel_GDEW0154M09` for the older panel, `Panel_GDEW0154D67`
(Solomon SSD1681) for the newer. Nothing on the outside tells them apart;
a firmware can log which driver M5GFX chose. What differs:

| | GDEW0154M09 (older) | GDEW0154D67 (newer) |
|---|---|---|
| clear on every wake | needed: without it the panel ghosts at once | not needed: no ghosting seen without it |
| refresh after a clear (M5GFX 0.2.28) | as expected | the D67 driver sends the panel's update command only on a mode change, so a quality refresh straight after a quality clear shows nothing, and a first quality refresh without a clear goes black; a first refresh in `epd_fast` works |
| busy line | low while busy | high while busy |
| temperature | slower in the cold | two speeds: `M5.begin()` took 1.34 s at 20-21 °C and 2.54 s at 19 °C, nothing in between, the same on every wake of a run (probably a temperature band in the panel's waveform; not proven) |

**What a wake costs** on the D67 board without a clear, at 3.7 V and
20-21 °C: 220-300 mC (about 375 mC at 19 °C); deep sleep is then about
60 % of all the energy, and the day comes to 50-56 mAh, 7-7.7 days on
390 mAh. The same firmware with a clear on every wake, on the same board
at about 14 °C: 633 mC a wake, the clear alone 350 mC, 82 mAh a day,
4.8 days. An M09 board, which needs the clear, has not been measured
with the PPK2; two of them ran down on battery in 3.9 and 5.25 days.

**At a weak WiFi signal** (-82 dBm) the join and fetch alone moved a
one-hour run between 50 and 57 mAh a day. Compare firmware variants step
by step, not by the day.

**80 MHz while waiting for the panel**: about 11 mA less during the
waits, 19 mC a wake, about 1.5 mAh a day (3 %); WiFi no slower. Small.

**Light sleep while waiting for the panel** (a FreeRTOS idle hook that
enters light sleep while the panel reports busy, woken by the busy line
changing level, with a 2 s timer as a safety net): `M5.begin()`'s wait
fell from 62 to 17 mC (from about 122 to 23 mC at 19 °C), the busy line
ended every light sleep, and the panel stayed clean. In the draw it gained
nothing: the wake-ups stretched it from 0.55 to 1.02 s. But in 3 of 5
one-hour runs the board started in a state in which everything with the
CPU or radio fully on drew 30-50 % more (boot 88-96 mA instead of about
66, WiFi peaks about 320 instead of 185 mA), from the first wake on and for
the whole run, which cost more than the light sleep saved. None of 9 runs
of the same firmware without the hook showed it. The cause was not found;
the supply, the wiring and the PPK2's calibration were ruled out. Test
anything like this over several power-ons before relying on it.

**At low battery.** At 3.3 V the deep-sleep floor is 2.1 mA. A firmware
that reads the battery before starting the radio, and switches the board
off (latch released, no RTC alarm) below a threshold, leaves it drawing
0.8-0.9 µA until a charger or the power button starts it again: checked
three times. Two boards ran down on battery polled for the last time at
3.05 and 3.14 V; the cell is flat around 3.6-3.8 V for days and then
falls fast, so a threshold around 3.4 V loses little running time. Find
the threshold for another board by logging a run-down rather than copying
this one.

**Switched off between polls** instead of deep sleep, the same firmware
restarted by the BM8563's countdown timer (state kept in NVS): 1.0 µA
while off, and a timer start, cold boot included, of about 220-230 mC,
no more than a wake from deep sleep. Two starts, measured coarsely (2 s
means): about 19 mAh a day, roughly three weeks on 390 mAh. The side
switch can then no longer wake the board, only the power button. Mind
the timer: above 255 s it counts whole minutes, and the first one ends
at the chip's next minute tick, so a 300 s countdown started the board
up to a minute early.

## Measuring it yourself

![The PPK2 supplies the Core Ink's BAT pin and measures the current; D0 and D1 read the marker pins G25 and G26; a PC drives the PPK2 over USB; the Core Ink's own USB is unplugged](img/coreink-ppk2-setup.svg)

The setup used here:

- **A Nordic PPK2 in source mode, as the battery.** Its VOUT goes to the
  bottom header's `BAT` (pin 2), its GND to `GND` (pin 1). Disconnect the
  internal cell first.
- **100,000 samples a second.** The PPK2's logic inputs D0 and D1 go to G25
  (pin 16) and G26 (pin 14). The test firmware raises G25 for exactly the
  measured part of each step, and pulses G26 to number the step.
- **Series of runs on one button press.** At the end of a run the test
  firmware switches the board off with an RTC alarm 20 s ahead, which
  starts the next run. The first run needs the power button.

Pitfalls, all met in practice:

1. **USB on the Core Ink powers the board.** Every reading is then wrong.
   Flash, unplug, measure.
2. **The supply alone does not start the board.** Press the power button
   after switching the supply on. A board that starts without it has a
   fired RTC alarm pending.
3. **How the board was started changes the sleep figures.** After an RTC
   start, everything before the alarm is cleared reads 0.64 mA high (see
   "The RTC's interrupt line"). Clear it at the start of the test firmware.
4. **The PPK2's logic inputs take their reference from the logic port's VCC**,
   which has to go to the board's `3V3` (pin 6). While the board is
   unpowered, the inputs read high:

    - before the supply is on, all eight read high;
    - while the board is switched off with the supply on, D0 and D1 read high.

    Leave the unused inputs unconnected. Then "all high" tells you there's no
    reference, and you can ignore the markers at that moment. The moment the
    board switches off, D0 and D1 rise together: that is not a marker.

5. **The logic inputs show short dropouts.** In bursts, a few samples
   (under 0.05 ms) every 5 ms or so, 150-270 per run on most runs; the
   current samples were fine. Debounce the markers: ignore levels shorter
   than 0.2 ms. Our pulses are 1 ms. Check the spacing as well: once, an
   announcement of 16 pulses arrived as 20, with two gaps 1.1 ms too long
   (cause not found). A count from a train that is not on its 2 ms grid is
   thrown away rather than trusted.
6. **`ppk2-api` 0.9.2's `get_samples()` loses its 4-byte sample alignment**
   when a serial read is shorter than the sample it still has to complete.
   It then decodes garbage until it happens to realign. Pass it whole
   samples only (a multiple of 4 bytes) and keep the remainder for the next
   read.
7. **Keep the supply leads short and twisted** (under 15 cm). WiFi's inrush
   otherwise drops the voltage at the board.
8. **A run with USB still connected looks fine** until you look at the
   numbers: the board runs, the markers come, and the PPK2 reads almost
   nothing (about 0.03 mA in deep sleep). Check the sleep current of every
   run.
9. **Check the steps your change should not affect.** A boot step or a
   WiFi peak that moves is a warning that something else changed; that is
   how the light-sleep state above was found. Repeat the plain build as
   a control under the same conditions.
10. **Write the room temperature down with every run.** On e-paper it
    changes the refresh time, and on the D67 it moves the panel between
    two speeds.
11. **Use the PPK2's fixed device name** (`/dev/serial/by-id/...` on
    Linux), not a numbered port: those change when the Core Ink's USB is
    plugged in or out. A loose USB connector on the PPK2 made it drop off
    mid-run; the capture then stops with an I/O error.

## Not measured yet

- Where the 2.15 s of `M5.Power.timerSleep()` go, and a faster switch-off.
- Why the first refresh in a waveform mode takes longer.
- The state in which the board drew 30-50 % more after a power-on, with
  light sleep in the firmware.
- A board with the older M09 panel, with its clear, at room temperature.
- The split of the unexplained ~0.7 mA of the floor between the converters
  and the rest.
- Other supply voltages (4.1 V, 3.4 V, and down to where WiFi and the panel
  fail), more boards, a controlled range of temperatures.
