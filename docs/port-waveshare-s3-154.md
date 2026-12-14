# Port to the Waveshare ESP32-S3-Touch-ePaper-1.54 (planned)

Prepared 2026-12-09, not started; one board (V2, touch, battery) ordered.
The controls below are agreed. `firmware/tools/ws154-bringup/` checks the
hardware facts when the board arrives.

**Why**: the same 200×200 black-and-white size and the SSD1681 controller
of the Core Ink's newer panel (2 s full refresh), touch, an ESP32-S3 with
8 MB PSRAM, perhaps a lower sleep floor than the Core Ink's 1.37 mA (to
measure first). It lacks the 3-way switch (touch replaces it) and the
buzzer (an ES8311 codec and a speaker instead).

## The board

Pins from Waveshare's examples (`waveshareteam/ESP32-S3-ePaper-1.54`,
`V2/user_config.h`), unverified:

| function | pin | Core Ink |
|---|---|---|
| e-paper SCK / MOSI / CS / DC / RST / BUSY | 12 / 13 / 11 / 10 / 9 / 8 | 18 / 23 / 9 / 15 / 0 / 4 |
| e-paper power / audio power (low = on) | 6 / 42 | none |
| battery latch (high = on) | 17 | 12 |
| I2C SDA / SCL (RTC 0x51, SHTC3 0x70, touch 0x38, ES8311) | 47 / 48 | 21 / 22 |
| touch INT / RST (FT6336) | 21 / 7 | |
| RTC INT (PCF85063) | 5 | 19 (BM8563) |
| PWR / BOOT button | 18 / 0 | 27 / 5 |
| battery (ADC, ×2 divider) | 4 | 35 |

```
FQBN=esp32:esp32:esp32s3:CDCOnBoot=cdc,PSRAM=opi,FlashMode=qio,PartitionScheme=huge_app
```

Serial is the S3's own USB: it re-enumerates on every wake, so a wake's
first lines can be lost.

## Controls

| | Core Ink | Touch board |
|---|---|---|
| next / previous screen | flick down / up | tap right / left half |
| detail view (LAST ALARMS, debug, 12 h trend), and back | press | long press (700 ms, < 25 px movement) |
| scroll LAST ALARMS | flick | tap left = newer, right = older |
| configuration wipe | hold 5 s | hold PWR 5 s (a touch hold is too easy) |
| wake | any switch move | a tap, PWR or BOOT (ext1 on the touch INT: no ULP needed) |

If a waking tap's position is lost by the time the firmware reads the
touch controller, it counts as "next". Gesture code:
`firmware/tools/ws154-bringup/gesture.h`.

## Code

One sketch for both boards, picked by `CONFIG_IDF_TARGET_ESP32S3`, so the
shared rules cannot drift. The ~40 M5Unified call sites, the latch, the
switch and the ULP move behind a board layer: `board_begin`,
`board_display` (a `LovyanGFX&`: here M5GFX's `Panel_GDEW0154D67` on this
board's pins), `board_battery_mv`, `board_power_off`, `board_beep`,
`board_input`, `board_arm_wake`, `board_rtc_set`. The screen logic works
on four events, NEXT, PREV, DETAIL, HOLD. Portal and NVS unchanged.

## Order of work

1. Bring-up (`ws154-bringup`: I2C scan, panel and ghosting, touch, battery
   against a meter, deep sleep and its wakes, RTC restart from off), and the
   PPK2: sleep with and without touch armed, off, a refresh, a WiFi join.
2. The board layer in the Core Ink firmware, no change in behaviour,
   verified on a Core Ink.
3. The touch board's half; a test build.
4. The alarm tone through the ES8311, heard from another room.
5. A battery run-down with `-DBATTERY_LOG=1`.
6. Release both from the workflow and the flasher; a touch version of the
   handout and the controls drawing.

Open: one refresh per wake enough against ghosting; whether the RTC INT can
start an off board; touch's sleep cost; speaker loudness; battery capacity;
touch reach at the panel's edges.
