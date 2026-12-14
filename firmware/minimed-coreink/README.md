# Core Ink display firmware

**To put this firmware on a Core Ink you need nothing from this directory.**
Use the [browser flasher](https://fredvangoolen.github.io/carelink-home-display/)
(Chrome or Edge, a USB-C data cable, about a minute); it installs the
[latest release](https://github.com/fredvangoolen/carelink-home-display/releases/latest)
and can update a display in use without touching its settings. The
`esptool` fallback is in [docs/staging-setup.md](../../docs/staging-setup.md).

The rest is for changing the firmware. How it is put together (entry point,
files, one cycle, invariants): [architecture.md](architecture.md). Test
builds: [docs/testing.md](../../docs/testing.md).

## Supported boards: two versions of the Core Ink

The M5Stack Core Ink ships with one of two 1.54" e-paper panels; the board,
the case and M5Stack's product page are the same. This firmware supports
both since 0.16 and tells them apart by itself (M5GFX reads the panel's id
at start-up).

| | Older boards | Newer boards |
|---|---|---|
| Panel | GDEW0154M09 | GDEW0154D67 (SSD1681) |
| Each wake | cleared first, then drawn (a flash, then the reading): without the clear it ghosts | no clear, one flicker |
| A wake costs | not measured with the PPK2; the clear is most of it (~350 mC of a 633 mC wake on a D67 board that still cleared, 0.13 at 14 °C) | 220-300 mC (0.16, 20-21 °C) |
| Battery, off the charger | about 4-5 days (two run-downs, 2026-12-10) | about 7-7.7 days (PPK2, 2026-12-13) |
| Firmware before 0.16 | works | blank screen (0.15 drew, with two flashes a wake) |

Recently bought boards have had the newer panel. A board says which it
has: the *Board* row on *Device & Network* shows the last three bytes of
the WiFi MAC (as the router names the board, `esp32-XXXXXX`) and `M09` or
`D67`, and every boot logs `board: id XXXXXX, mac ..., panel M09|D67`.

## Build and flash

```bash
FQBN=esp32:esp32:m5stack_coreink:PartitionScheme=huge_app
arduino-cli compile --fqbn "$FQBN" --upload -p /dev/ttyACM0 .
```

`huge_app` is not optional: the default scheme leaves 1.2 MB for the app,
which this build (1.3 MB) no longer fits. Requires the `esp32:esp32` core 3.3.11,
**M5Unified** 0.2.21, **M5GFX** 0.2.28 and **ArduinoJson** 7.4.3 (the
versions the CI build pins; install commands in
[docs/staging-setup.md](../../docs/staging-setup.md)). Test builds take
`--build-property "compiler.cpp.extra_flags=-D..."`.

## Hardware facts this firmware depends on

Each was measured on the board, and each has caused a silent failure once.

- **The power latch.** GPIO12 holds the board's power rail on. Out of
  reset the pad is an input, and on battery the rail coasts only ~50-100
  ms. `early_power_hold()`, a global constructor, takes it 147 ms after a
  software reset (238 ms from cold), inside the coast: a crash or watchdog
  reset on battery recovers (verified with a restart loop on battery).
  Deep sleep disables output drivers, so `sleep_until()` holds the pad
  (`gpio_hold_en`); `setup()` releases it first. Without the hold the board
  switches *off* on its first sleep on battery, while on USB nothing shows.
  An off board looks exactly like a hung one.
- **The buttons.** The back button is a bare EN reset with no path to the
  latch: on battery it switches the board **off**. The power button
  switches it on. USB always powers it. The side switch has three contacts
  (G37 up, G39 down, G38 press), all pulling their pin low.
- **The panel sleeps with `powerSaveOn()`, not `sleep()`.** Left powered
  through deep sleep the image washes out; `sleep()` also puts the
  controller in deep sleep, which needs a full reset to leave.
- **Never draw straight to the panel.** M5GFX refreshes the e-paper on
  every drawing call, so a screen built from primitives redraws the whole
  way through, for seconds. Every screen is composed in an off-screen
  canvas and pushed once (`compose()`).
- **The clock comes from the proxy**: the `Date` header of the reply the
  board fetches anyway, set before the body is parsed (the alarm window
  compares against it). No NTP in the five-minute path: a failing NTP
  lookup cost up to 10 s. A header that does not parse is ignored, not
  guessed at.
- **Level wakes.** ext1 and the ULP wake on a level, so a pin already low
  when the board sleeps is not armed, or the board wakes at once, over and
  over, until the battery is flat.
- **`RTC_DATA_ATTR` is zeroed on every boot that is not a deep-sleep wake.**
  State that must survive a watchdog reset is `RTC_NOINIT_ATTR` (`RtcState`),
  and `setup()` decides from the reset reason what a cold boot is.
- **A weak USB port** passes everything but the WiFi radio's inrush and
  then looks like a software hang. Power the board from a proper adapter.

## The panel

**Older panel (M09): a clear on every wake.** `panel_setup()` clears it
just after `M5.begin()` (~1.9 s). Without it residue builds up until a
changed screen cannot be read; no waveform choice substitutes. Tried again
on 2026-12-02 for switch wakes only: it ghosted badly at once. Redraws
within a switch session need no clear (seconds apart); a wake after minutes
of deep sleep does. The likely cause, read in M5GFX: after `init()` the
controller's "old image" buffer is blank, whatever the glass shows, so a
draw over the old image drives the wrong transitions. The untried fix
would be to send the snapshot that is on the glass as the "old" image
first.

**Newer panel (D67): no clear.** A quality refresh straight after a quality
clear shows nothing on the D67 (done in ~250 ms, the glass white), and a
first quality refresh without a clear leaves it black. So since 0.16 the
D67 gets no clear and its first refresh of a wake is a fast one
(`push_screen()`), which flickers once by itself. No ghosting seen. If it
ever ghosts, the way back is 0.15's clear plus one `epd_fastest` refresh
(two flashes a wake).

The D67's start-up takes 1.34 s at 20-21 °C and 2.54 s at 19 °C, nothing in
between: it seems to switch waveform near 20 °C.

## Several WiFi networks, and plan B

Three slots. The one that last worked is tried first with its channel and
BSSID cached (join ~1.2 s); only if that fails is one scan paid, and the
networks in range are tried. Slot 0 keeps the old `wifissid`/`wifipass`
keys, slots 1 and 2 use `ssid1`/`pass1`, `ssid2`/`pass2`.

Slot 2 is **plan B**, the Pi's `carelink-travel` hotspot
([docs/travel.md](../../docs/travel.md)). Slots 0 and 1 are plan A and always
preferred. Plan B is used when no plan A network joins, or when plan A
joins but the proxy does not answer (a holiday-house router that keeps its
clients apart); the board then switches within the same wake. On plan B it
tries plan A again every 12 cycles (`PLAN_A_RETRY_CYCLES`). Only "nothing
answered" switches; a proxy that answers without data is reachable.

**Slot 2 fills itself**: after a cold boot and once a day, over plan A and
only after the proxy answered, the board reads `GET /carelink/fallback` and
writes slot 2 when it differs (a 404 leaves it). Nobody types the hotspot's
random password, and it is never logged.

After a wake that joined nothing the board looks again after 60, 60, 60 and
120 s, then every 300 s; *No link* still appears after 10 minutes. A
remembered network the scan does not see is forgotten. A total WiFi failure
skips the cycle: it **never** falls into setup mode.

## Finding the proxy

A proxy given as a name (`carelink-home.local`) is looked up over mDNS for
an **IPv4** address only: the core asks for IPv6 first once the board has
one, the proxy listens on IPv4, and every connect then failed after 8 s.
The address is remembered across deep sleep, keyed by the name, and looked
up again only when nothing answers there. A lookup that retries draws
*Looking for the proxy* and gives up after 20 s.

## Setup portal

An unconfigured board starts the access point `M5INK_MINIMED_MON` with a
random 12-character password, shown on the panel with a WiFi QR code, and
serves the form at `http://192.168.4.1` as a captive portal (a phone offers
"sign in to network" by itself). The form lists the 2.4 GHz networks in
range; **Test and save** joins each network the board can see, looks up
the proxy over it, and shows the result before anything is stored. A name
not in range is flagged, with a likely match ("Did you mean `seaview
12`?"): a mistyped network name was the costliest setup error so far.
Auto-capitalisation and autocorrect are off; the form is POSTed.

The portal never comes back by itself. To start over: *Device & Network*,
hold the switch pressed in for 5 s, flick to **Yes**, press. That clears
the `minimed` NVS namespace and the snapshot and restarts into the portal.
To change one WiFi slot without that:
[`../tools/nvs-slot-edit/`](../tools/nvs-slot-edit/). The patient's name is
optional: the proxy's `firstName` is used without it.

## The switch from deep sleep: ext1 and the ULP

Three contacts that pull low, and too few hardware wake sources: ext1 can
only wake on *all low* or *any high*, ext0 watches one pin, and on the
ESP32 the ULP wake cannot be combined with ext0. So:

- **ext1** watches down: immediate;
- **the ULP** watches up and the press (`arm_ulp_wake()`): every 50 ms it
  reads both pins, and on a low one stores what it read in RTC memory and
  wakes the CPU; `ulp_woke_on_press()` tells a press from an up flick.

50 ms catches any deliberate flick or press (~100 ms or more); the PPK2
put the ULP's cost within a few µA.

A switch wake does not use the network: it redraws from the snapshot in
RTC memory and stays awake 15 s for more flicks. A poll that falls due
during that session runs inside it without a redraw.

## Energy

Measured with a Nordic PPK2 at 3.7 V through `BAT`, the battery
disconnected; the full write-up is
[test/power/coreink-power.md](../../test/power/coreink-power.md).

| 0.16 on a D67 board, one scheduled wake | Time | Charge |
|---|---|---|
| `M5.begin()` (no clear) | 1.34 s | ~62 mC |
| WiFi join, cached channel and BSSID | ~1.1 s | 70-80 mC |
| fetch (`nohistory`, `trend12h`) | ~0.2 s | ~25 mC |
| draw | 0.55 s | ~23 mC |
| **whole wake** | | **220-300 mC** |
| deep sleep, 1.38 mA | 294 s | ~407 mC |

That is **50-56 mAh a day, 7 to 7.7 days on the 390 mAh cell**. Deep sleep
is ~60% of it and out of the firmware's reach: half of the 1.38 mA is the
board's feedback and divider resistors, and it rises to 2.1 mA at 3.3 V.
An M09 board's clear adds roughly 300 mC a wake (4-5 days in the
run-downs). A weak signal swings a day by about 6 mAh.

Tried and not taken:

| Change | Result |
|---|---|
| CPU at 80 MHz (`-DCPU_MHZ=80`) | −19 mC a wake, ~3%: too small |
| Light sleep while the panel refreshes (`-DLIGHT_SLEEP_REFRESH=1`) | `M5.begin()` 62 → 17 mC, but 3 of 5 runs drew 30-50% more for the whole run, cause unknown: not shippable |
| Board switched off between polls, the BM8563 timer restarts it | 1 µA off, ~3 weeks on a charge, but no switch wake (only the power button), and the timer fires up to a minute early: not needed |
| Poll every 600 s | readings up to 10 minutes old: not recommended |

**Low battery.** Below 3.4 V at rest (read before the radio) a scheduled
wake draws *Please charge* and switches the board off (~1 µA) until a
charger or the power button starts it. Set from two run-downs on
2026-12-10 with `-DBATTERY_LOG=1`: the cells stay at 3.6-3.8 V for days,
pass 3.4 V 1-2 hours before the end and last polled at ~3.05-3.15 V. For a
port to another board, one run-down with that build replaces a guessed
threshold with a measured one.
