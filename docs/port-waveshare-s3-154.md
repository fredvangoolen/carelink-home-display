# Port to the Waveshare ESP32-S3-Touch-ePaper-1.54

Status: **prepared, not started** (2026-12-09); the controls below are
agreed. One board (V2, touch, with
battery) is on order. Nothing in `firmware/minimed-coreink/` has changed
yet; the bring-up sketch in `firmware/tools/ws154-bringup/` checks the
hardware facts below on the day the board arrives.

## Why this board

The same 200×200 black-and-white panel size as the Core Ink, but a
controller (SSD1681 command set) that does a full refresh in about 2 s
(Waveshare: 2 s full, 0.4 s partial). On the Core Ink the panel is 84 % of a
wake: a separate clear (303 mC) and a quality redraw (184 mC), see the
Energy section of `firmware/minimed-coreink/README.md`. If one quality
refresh per wake is enough here, a wake costs roughly 200 mC instead of
580, and the day roughly 40-45 mAh instead of 79. An estimate until the
PPK2 has measured it.

What it lacks: the 3-way switch (touch replaces it) and the buzzer (an
ES8311 codec with a speaker instead).

## The board

Pins from Waveshare's example code (`waveshareteam/ESP32-S3-ePaper-1.54`,
`02_Example/*/V2/user_config.h`); the documentation gives none. Unverified
until the bring-up has run.

| function | pin | Core Ink equivalent |
|---|---|---|
| e-paper SCK / MOSI / CS / DC / RST / BUSY | 12 / 13 / 11 / 10 / 9 / 8 | 18 / 23 / 9 / 15 / 0 / 4 |
| e-paper power (low = on) | 6 | none |
| audio power (low = on) | 42 | none |
| battery latch (high = on) | 17 | 12 |
| I2C SDA / SCL (RTC 0x51, SHTC3 0x70, touch 0x38, ES8311) | 47 / 48 | 21 / 22 |
| touch INT / RST (FT6336) | 21 / 7 | none |
| RTC INT (PCF85063) | 5 | 19 (BM8563) |
| PWR button / BOOT button | 18 / 0 | 27 / 5 (top button) |
| battery voltage (ADC1 ch 3, ×2 divider) | 4 | 35 |
| SD card (1-bit SDMMC) CLK / CMD / D0 | 39 / 41 / 40 | none |

ESP32-S3-PICO-1-N8R8: 8 MB flash, 8 MB octal PSRAM. Build:

```
FQBN=esp32:esp32:esp32s3:CDCOnBoot=cdc,PSRAM=opi,FlashMode=qio,PartitionScheme=huge_app
```

Serial is the S3's own USB (CDC on boot): it disconnects in deep sleep and
re-enumerates on every wake, so a wake's first lines can be lost.

## Controls

The rule asked for: **tap left / right** moves through the main screens,
**a long press** on a screen that has a detail view enters it, **a long
press** again leaves it.

| | Core Ink (switch) | Touch board |
|---|---|---|
| next screen (main → trend → stats → pump → info) | flick down | tap the right half |
| previous screen | flick up | tap the left half |
| main → LAST ALARMS | press | long press |
| leave LAST ALARMS | press | long press |
| scroll LAST ALARMS | flick | tap left = newer, tap right = older |
| info → network details (debug) | press | long press |
| debug → LAST POLLS → info | press, press | tap right / left between debug and LAST POLLS, long press leaves |
| trend 3 h ↔ 12 h | press | long press (the 12-hour view is trend's detail) |
| configuration wipe | hold 5 s, then a dialog | hold PWR 5 s, then the dialog (a touch hold is too easy to do by accident) |
| wake from sleep | any switch move | a tap, PWR or BOOT |

Gesture rules (in `firmware/tools/ws154-bringup/gesture.h`, the code the
port will reuse): a long press is a touch held 700 ms without moving more
than 25 px, and fires while the finger is still down; a tap is any shorter
touch, left or right by where it started (x < 100). Swipes are not used.

A tap that wakes the board from deep sleep may be gone by the time the
firmware can read the touch controller (the Core Ink needed the ULP to keep
which pin woke it). The bring-up measures it; if the position is lost, a
waking tap counts as "next", as the Core Ink's flick does when its
direction is unknown.

No ULP is needed: the touch controller holds its INT line low while
touched, so ext1 (which the S3 can do on any low input, unlike the
ESP32) wakes on touch, PWR, BOOT and the RTC together.

## How the code is split

One sketch for both boards, not a copy: the shared rules (reading age,
alarm window, stale banner, `faultId` padding, the screens) must not drift
between them, as they must not drift between the three frontends. The
board is picked by the build target (`CONFIG_IDF_TARGET_ESP32S3`).

The Core Ink specifics are few: about 40 call sites of M5Unified
(`M5.begin`, `M5.Display`, `M5.Power` battery and `timerSleep`, `M5.Rtc`,
`M5.Speaker.tone`), the GPIO12 latch, the switch pins and the ULP watcher.
They move behind a small board layer:

| function | Core Ink | touch board |
|---|---|---|
| `board_begin(clear)` | `M5.begin` | latch, rails, `LGFX_WS154` (M5GFX's `Panel_GDEW0154D67` on this board's pins), touch reset |
| `board_display()` | `M5.Display` | the `LGFX_WS154` instance; both are `LovyanGFX&`, so `screens.cpp` and `M5Canvas` stay as they are |
| `board_battery_mv()` | `M5.Power` | ADC GPIO4 × 2 |
| `board_power_off()` | latch GPIO12 low | latch GPIO17 low |
| `board_beep()` | `M5.Speaker.tone` | ES8311 + speaker, audio rail on, wait out the note |
| `board_input()` | the switch: up / down / press / hold | touch: tap left / tap right / long press, PWR hold |
| `board_arm_wake()` | ext1 down + ULP up and press | ext1 touch INT, PWR, BOOT |
| `board_rtc_set()` | `M5.Rtc` (BM8563) | PCF85063 over I2C |

The screen logic (`run_toggle_session`, `screen_step`, `rtc.view`) then
works on four events, NEXT, PREV, DETAIL and HOLD, whichever board made
them. On the Core Ink: down = NEXT, up = PREV, press = DETAIL, hold =
HOLD, exactly as now. On the touch board: tap right, tap left, long press,
PWR hold.

The setup portal and NVS are unchanged.

## Bring-up checks

`firmware/tools/ws154-bringup/` (serial menu, one letter per check):

| key | check | passes when |
|---|---|---|
| `i` | I2C scan | 0x38, 0x51, 0x70 and the codec answer |
| `p` | panel through M5GFX's SSD1681 driver | TL top left, text not mirrored, one quality refresh ~2 s |
| `g` | 10 fast redraws, then one quality refresh | no ghost left after the quality refresh; else the port keeps a clear per wake |
| `t` | touch | taps left/right and long presses classified right; TL corner reads near (0, 0) |
| `b` | battery | within ~50 mV of a multimeter at the cell |
| `s` | deep sleep, ESP timer, touch/PWR/BOOT armed | wakes after 20 s, or on a tap; reports which pin, and whether the tap position survived the boot |
| `r` | deep sleep, woken by the RTC INT | wakes after 20 s, ext1 reports RTC |
| `o` | power off, RTC timer armed (battery only) | the board comes back after 20 s; if not, the low-battery switch-off has no automatic restart here and "off between polls" is out |
| `x` | power off (battery only) | the board goes dark |

With the PPK2 (`test/power/`): sleep current with touch in monitor mode
and without (if it costs much, a tap cannot be the wake source and only
PWR/BOOT wake the board), off current, one quality refresh, a WiFi join.

Still to add to the bring-up: a tone through the ES8311 and speaker, and how
loud it is from another room. The Core Ink's buzzer is the alarm; this has
to match it before the port can be used.

## Order of work

1. Bring-up on the new board (the checks above), and the PPK2 figures.
2. The board layer in the Core Ink firmware, with no change in behaviour,
   verified on a Core Ink (the toggle and the scheduled paths, a test
   build of each).
3. The touch board's half of that layer; a test build on the new board.
4. The alarm tone.
5. A run-down on battery, with `-DBATTERY_LOG=1`, as for the Core Ink.
6. Release: the workflow builds both, the flasher offers both; the
   handout and the controls drawing get a touch version.

## Open questions

- Is one quality refresh per wake enough against ghosting on this panel?
  (Decides most of the energy gain.)
- Does the RTC INT reach the power circuit (switch an off board on)?
- Does touch in monitor mode cost too much to stay armed in deep sleep?
- How loud is the speaker, and how much does a beep cost?
- The battery's capacity (not stated by Waveshare); the label on the cell.
- Which part of the panel can the touch reach; the edges of a 1.54" touch
  panel are often less reliable.
