# Core Ink monitor — Arduino port

## Installing it

**To put this firmware on a Core Ink you do not need anything from this
directory.** Use the [browser flasher](https://fredvangoolen.github.io/carelink-home-display/): Chrome or
Edge, a USB-C data cable, one button, about a minute. It installs the
[latest release](https://github.com/fredvangoolen/carelink-home-display/releases/latest) and can update a display in use
without touching its settings. Details, and the `esptool` fallback, are in
[docs/staging-setup.md](../../docs/staging-setup.md).

The rest of this README is for changing the firmware.

## Supported boards: two versions of the Core Ink

The M5Stack Core Ink ships with one of two 1.54" e-paper panels; the
board, the case and M5Stack's product page are the same. This firmware
supports both since 0.16 and tells them apart by itself (M5GFX reads the
panel's id at start-up).

| | Older boards | Newer boards |
|---|---|---|
| Panel | GDEW0154M09 | GDEW0154D67 (SSD1681) |
| Each wake | the panel is cleared first, then drawn (a flash, then the reading): without the clear it ghosts | no clear, one flicker |
| A wake costs | not measured with the PPK2; the clear is most of it (~350 mC of a 633 mC wake on a D67 board that still cleared, 0.13 at 14 °C) | 220-300 mC (0.16, 20-21 °C) |
| Battery, off the charger | about 4-5 days (two run-downs, 2026-12-10) | about 7-7.7 days (PPK2, 2026-12-13) |
| Firmware before 0.16 | works | blank screen (0.15 drew, with two flashes a wake) |

Recently bought boards have had the newer panel. A board says which it
has: the *Board* row on *Device & Network* ends in `M09` or `D67`, and
every boot logs `board: id XXXXXX, mac ..., panel M09|D67`. Why the two
behave differently: "Newer boards: the GDEW0154D67 panel" below; the
energy figures: "Energy" below and `test/power/coreink-power.md`.

## About this port

A C++ port of a MicroPython program, `main_m5coreink.py`, and what the Core
Inks run. That program is no longer in this repository; where this README or
a comment says "the MicroPython build" or names that file, it is explaining
where a decision came from.

How the port is put together — the entry point, the files, the cycle — is in
[architecture.md](architecture.md).

**Read [the Core Ink hardware notes](../../docs/coreink-micropython-notes.md) first.** Its hardware facts are
language-independent — the power latch, the panel's refresh behaviour, the
toggle wake rules, the epoch, the UIFlow `boot.py` trap — and this port
depends on every one of them.

## Status

| Phase | | |
|---|---|---|
| 0 | toolchain, splash, power-hold gate | done |
| 1 | config, WiFi, fetch, clock, parse | done |
| 2 | main screen | done |
| 3 | deep sleep, RTC state, toggle | done |
| 4 | remaining screens, fault tables, alarms | done |
| 5 | AP config portal | done |
| 6 | soak and cutover | done |

All four screens confirmed against live pump data on the panel. Two bugs
found that way and only that way, both invisible from the serial console:
the RTC snapshot was re-initialised on every wake (so every toggle wake drew
the secondary screens from nothing), and the IP was read after the radio had
been powered down. See `1429da6` - the lesson is that the scheduled-poll path
and the toggle path draw from different sources, and testing the first says
nothing about the second.

## Build and flash

```bash
FQBN=esp32:esp32:m5stack_coreink:PartitionScheme=huge_app
arduino-cli compile --fqbn "$FQBN" .
arduino-cli compile --fqbn "$FQBN" --upload -p /dev/ttyACM0 .
```

`huge_app` is not optional: the default 4 MB scheme reserves two OTA slots
this project never uses and leaves only 1.2 MB for the app, which the
WiFi + JSON build already fills to 88%.

Requires `esp32:esp32` core 3.3.11 and libraries **M5Unified** 0.2.21,
**M5GFX** 0.2.28 and **ArduinoJson** 7.4.3; the install commands, and how to
flash a released build without any of this, are in
[docs/staging-setup.md](../../docs/staging-setup.md).

## Several WiFi networks

Up to three, tried in a way that costs nothing in the steady state. The slot
that last worked is remembered in RTC memory and tried first, with its
channel and BSSID cached so `WiFi.begin()` can skip hunting for the access
point. Only if that fails is a scan paid — once — after which the new network
becomes the remembered one.

Measured on this board, moving between home WiFi and a phone hotspot:

| | |
|---|---|
| remembered network present | **1176 ms** — same as the single-network build |
| surroundings changed (8 s timeout + scan + connect) | 15.9 s, once |

Trying networks in turn instead would spend the full attempt timeout on an
absent network on *every* wake at whichever site is listed second. Scanning
only attempts networks actually in range.

Slot 0 keeps the original `wifissid`/`wifipass` NVS keys, so a device
configured before this existed needs no reconfiguration; slots 1 and 2 use
`ssid1`/`pass1` and `ssid2`/`pass2`. The setup portal offers all three pairs.

### Plan B: the Pi's hotspot

Slot 2 is not a third ordinary network but the **fallback**: the
`carelink-travel` hotspot the Pi runs next to its own WiFi connection (see
`appliance/travel-ap`, and [docs/travel.md](../../docs/travel.md) for both halves together). Slots 0 and 1 are plan A and are
always preferred. Plan B is used only when plan A does not work:

- no plan A network in range, or it refuses to associate;
- **plan A joins fine but the proxy does not answer** — a holiday-house
  router that keeps its clients apart. Measured 2026-11-02: joined in 3 s,
  every mDNS lookup failed. The board then switches to plan B within the
  same wake. While plan B is still untried, the proxy lookup budget is
  6 s instead of 20 s and "Looking for the proxy" is not drawn.

Once on plan B the board stays there (remembered like any other network)
but tries plan A again every 12 cycles — one hour — and returns as soon as
the proxy answers there. Only "nothing answered" triggers a switch; a proxy
that answers with no data or wants a login is reachable, and switching
networks would not change what it says. Changing networks also drops the
cached proxy address, which differs per network (10.43.0.1 on the hotspot).

Before this, slot 2 was an ordinary third network. A board with something
there that is not the Pi's hotspot will now only use it as a last resort.

**Slot 2 fills itself.** The proxy serves its Pi's hotspot at
`GET /carelink/fallback` (`{"ssid": ..., "psk": ...}`, or 404 when the Pi has
none). After a cold boot, and then once a day (`FALLBACK_CHECK_CYCLES`, 288),
the board asks — only over plan A, the household network the proxy trusts,
and only in a cycle where the proxy has already answered, so a dead proxy
costs nothing — and writes slot 2 when the answer differs. Nobody types the
hotspot's 24-character random password into a phone, and a re-provisioned
Pi's new password reaches the display at home instead of failing on a trip.
The proxy is authoritative for slot 2 when it offers one; a 404 leaves slot 2
as it is, and slots 0 and 1 are never touched. The password is never logged.

Verified on hardware 2026-11-10 against carelink-01: an empty slot 2 →
`learned 'carelink-travel' from the proxy`; a wrong password there →
`new password for ...`; with plan A then blocked, the learned password
joined the hotspot and fetched; a proxy answering 404 → `the proxy offers
none`.

That first test found a latent bug in the HTTP reader: the header loop ran
only `while (client.connected())`, and a reply small enough to arrive whole
lets the proxy close before the headers are read — so it stopped after the
first header and left the rest in the body (62 bytes of JSON arrived as 133).
It now also continues while data is buffered.

A total WiFi failure still just skips the cycle and retries on a later wake —
it must never fall into AP setup mode, which would strand a working monitor
over a hiccup.

**After a wake that joined nothing, the board looks again sooner**: after 60,
60, 60 and 120 s (`WIFI_RETRY_S`), then once per 300 s as before. Measured
2026-11-15 on a trip, before this: the Pi's hotspot came up 126 s after the Pi
was plugged in, the display had looked just before, and it first joined at
375 s. The steps add up to one poll period, and only the first failure and the
one at the 300 s mark count toward the fail streak, so "No link" still
appears after the same 10 minutes. Two things keep those extra wakes short:
one scan now serves both plans (each plan used to scan for itself), and a
remembered network that the scan does not see at all is forgotten, so later
wakes do not wait out the 8 s attempt on it before scanning.

## Finding the proxy by name: IPv4, looked up once

A proxy given as a name (`carelink-home.local`) is looked up asking for an **IPv4**
address only. The core's own lookup (`NetworkManager::hostByName`) asks for
IPv6 first as soon as the board has a global IPv6 address. On a network with
IPv6 the Pi answers with one, the proxy listens on IPv4 only, and the connect
then fails after 8 s. Three such cycles read *No link to proxy*, and a cold
boot cleared it only until the board got its IPv6 address again. Measured:
fetches of 2.9 s and 9.0 s and intermittent "No link" before; 8 ms lookups
and 0.1 s fetches after.

The address is then **remembered across deep sleep** and looked up again only
when nothing answers there, so a proxy that moved to a new address is found
in the same cycle. The lookup is mDNS, multicast, which WiFi does not
retransmit: even IPv4-only it once took 2.2 s with a microwave running on
the same band. The cache is keyed by the configured name, so a new setting
never reuses the old address. Tested by poisoning the cache with an address
nobody answers on (`-DDEBUG_STALE_PROXY=1`): 8 s connect timeout, a 10 ms
lookup, and that cycle's data still arrived.

A lookup that has to retry shows *Looking for the proxy* on the panel instead
of leaving it white, and gives up after 20 s. An address entered as a number
is used as-is.

## Configuration

Normally you never touch this: an unconfigured device starts an access
point, `M5INK_MINIMED_MON`, and serves a setup form at
`http://192.168.4.1`.

The access point's password is **random**, 12 characters, new each time the
portal starts, and shown on the panel with a WiFi QR code: scan it with a
phone camera, or type the name and password on a laptop. It used to be a fixed
`123456789`, printed in this repo — and with WPA2, knowing the password is
enough to decrypt a recorded setup session, home WiFi password included. The
form itself is still plain HTTP; WPA2 under it is what protects it, and only
while that password is secret. Once a client joins, the panel switches to the
"connection established" screen and the password is no longer shown.

It is also a **captive portal**: a DNS server on the board answers every name
with `192.168.4.1`, so a phone's connectivity check lands on the form and the
phone offers "sign in to network" by itself. Without that, a phone sees a
network with no internet, keeps using mobile data, and `http://192.168.4.1`
typed into its browser goes nowhere.

**It guards against typing mistakes**, the costliest setup error so far: a
board set up at a holiday house as `Seaview12`, for the network `seaview 12`,
never joined it, and that read as a router keeping its clients apart until
the spelling was spotted.

- The networks in range are scanned when the portal starts (before the
  access point is up) and offered in a list above each name field, strongest
  first, with signal strength. Picking one copies the exact name; the field
  stays editable for a network that is elsewhere (home, while setting up on
  holiday) or hidden. Only 2.4 GHz networks appear, which is all the display
  can use. "Scan again" rescans.
- **Test and save** tests before anything is stored. Each network the board
  can see is joined with the given password (the access point stays up; it
  moves to that network's channel, so a phone may drop off for a moment), and
  the proxy is looked up and connected to over it. That catches a wrong
  password, a mistyped proxy name, and a network that keeps its devices
  apart. The result page lists each network; the panel shows a summary too,
  for a phone that dropped off.
- A name that is not in range is not tested but flagged, with the network it
  most likely meant when they match ignoring case, spaces and punctuation
  ("Did you mean `seaview 12`?").
- A network with a name but no password is flagged: the display ignores it.
- The fields have auto-capitalisation, autocorrect and spellcheck off — a phone
  capitalises the first letter by itself, and names and passwords are
  case-sensitive.
- The form is POSTed, so passwords are not in the URL.

Nothing is stored until the person has seen the results and saves ("Save
anyway" when there is a warning, since one can be expected); "Change
settings" reopens the form as it was. A test build,
`-DPORTAL_AP_TEST=1` via `compiler.cpp.extra_flags`, opens the portal on every
boot of a configured board and stores nothing, so the whole flow can be tried
without wiping a working device. It returns to the portal after every save,
by design — reflash the normal build afterwards.

A WiFi password containing `%`, `&` or a space works: `WebServer::arg()`
URL-decodes the form.

Once configured, the portal never comes back by itself — a total WiFi or
proxy failure is not a reason to drop into setup. To start over, for a typo
in the proxy name or a board moving house, **wipe it from the device**: flick
to the *Device & Network* screen, hold the toggle pressed in for 5 seconds,
flick down to **Yes** and press. That clears the `minimed` NVS namespace
and the RTC snapshot (so the next setup does not open on the last patient's
reading) and restarts into the portal. The dialog opens on **No**, and 15
seconds without an answer also counts as No. The hold also works from sleep:
it counts from the press that wakes the board.

The press wakes the board from deep sleep too; see "Waking on the switch"
below.

To seed settings over the cable instead, they live in NVS under the namespace
`minimed`, read via `Preferences`.
Credentials are deliberately **not** in this repo. Until the AP portal
arrives in phase 5, seed them by generating an NVS image and flashing it to
the `nvs` partition at `0x9000` (`0x5000` long in every 4 MB scheme):

```bash
cat > /tmp/nvs.csv <<'EOF'
key,type,encoding,value
minimed,namespace,,
wifissid,data,string,YOUR_SSID
wifipass,data,string,YOUR_PASSWORD
proxyaddr,data,string,192.168.1.5
ntpserver,data,string,pool.ntp.org
patient,data,string,Sam
proxyport,data,u16,8081
timezone,data,i32,1
EOF
python nvs_partition_gen.py generate /tmp/nvs.csv /tmp/nvs.bin 0x5000
esptool --chip esp32 --port /dev/ttyACM0 write-flash 0x9000 /tmp/nvs.bin
```

`patient` is optional — the proxy reports `firstName`, so a device never told
a name still shows the right one; the setting only overrides it.

## Waking on the switch: ext1 and the ULP

Between polls the board is in deep sleep: the main CPU is off and only the
RTC domain runs. What can wake it then:

| Wake source | What it can do |
|---|---|
| timer | the poll every 5 minutes |
| ext0 | watch **one** pin for a level |
| ext1 | watch a set of pins, on the ESP32 only for *all low* or *any high* |
| ULP co-processor | run a tiny program that can read pins and wake the CPU |

The side switch has three contacts (G37 up, G39 down, G38 press), and all
three pull their pin **low**. ext1 can therefore cover only one of them
usefully: *all low* over several pins would need up and down at once, and
*any high* is the wrong polarity. ext0 covers one more. Two wake sources,
three contacts: until 0.12 the press was no wake source at all, and only
worked within 15 s of a flick, never right after a poll.

The third contact needs the ULP. On the ESP32 the ULP wake cannot be
combined with ext0 (documented in `esp_sleep.h`; seen on this board on
2026-11-29, when `esp_sleep_enable_ulp_wakeup()` refused while ext0 was
armed). So the split is:

- **ext1**: down, a hardware level wake, immediate;
- **ULP**: up *and* the press (`arm_ulp_wake()`). Its program reads both
  pins' RTC input bits; if either is low, it stores what it read in RTC
  slow memory (`ULP_SEEN_WORD`), wakes the CPU and stops its own timer.
  `ulp_woke_on_press()` reads that value back, so the board knows a press
  from an up flick. `stop_ulp_wake()` at every boot stops the ULP (it keeps
  running through a wake that was not its own) and hands the pins back to
  the digital side.

This is the job the ULP is made for: Espressif built it to do small,
regular work while the CPU sleeps (read a sensor, watch or count pulses on
a pin, keep a little data in RTC memory) and wake the CPU only when
something needs it; one of Espressif's own examples counts pulses on a pin
in deep sleep. Its limits: it is a small state machine with a handful of
instructions, and it **polls**, it does not react to an edge. The newer
ESP32-S2 and S3 have a more capable RISC-V ULP; the Core Ink has the
original ESP32.

**Why 50 ms** (`ULP_WATCH_PERIOD_US`). A timer starts the program at a fixed
interval, and it only sees a contact that is closed at that moment. A
shorter interval catches shorter taps but runs the ULP more often, which
costs current; a longer one is cheaper but lets a quick tap or flick fall
between two looks. At 50 ms (20 looks a second) anything held for 50 ms or
more is always seen, and a deliberate press or flick by hand lasts about
100 ms or more. Each look takes microseconds, so the average extra current
should be small, but it **has not been measured**: if battery life drops
noticeably, 80-100 ms is the first thing to try; if short flicks up get
missed, go lower. Down has no such trade-off: ext1 reacts at once.

The rule of `arm_toggle_wake()` holds for the ULP too: a pin already low
when the board goes to sleep is not watched, or the board would wake at
once, over and over.

## The large reading uses DejaVu72

The reading is drawn in DejaVu72 (75 px tall here), not DejaVu40 at double
size: it is narrower, and leaves the trend arrows 17 px instead of 10 px, and
the arrows are what turn a number into a direction. All geometry is computed
from `fontHeight()`/`textWidth()` at runtime, never from fixed pixel values.

## Fault tables were generated, not transcribed

`faults.cpp` was generated from `main_m5coreink.py`'s `faultIdMapping` (137
entries) and `faultIdTable` (63), plus the low/high glucose id sets, by a
script in the phase 4 commit. Hand-transcribing 200 lines of
reverse-engineered pump data is exactly the kind of job that produces one
silently wrong entry. That program is gone from this repository, so
`faults.cpp` is now the source: add entries there, and check each one twice.

Verified on device against the Python's own answers: 002, 816, 802, 011 and
an unknown 999 all resolve identically, and the glucose-recovered checks
agree.

## The panel needs a clear on every wake

`M5.begin()`'s `clear_display` gates exactly one thing — `Display.clear()` —
and it must be **true**. The sketch's `M5.begin()` is the only one, so
`false` means the panel is never cleared and residue accumulates until a
changed screen cannot be read.

Waveform choice is not a substitute. Both the quality two-pass on every draw
and a black/white conditioning flush on cold boot were tried on hardware and
neither helped; only the per-wake clear did. It costs ~1.9 s (2.35 s -> 4.28 s
per cycle), which is worth paying.

**Tried again on 2026-12-02, and given up again: no clear on a wake by the
switch.** The idea: inside a switch session tens of redraws in a row, all
without a clear, ghost only faintly (only the inverted band of a reading
above 180 leaves a trace on the next screen), so a flick or press from
sleep could draw over the last image too, and only the scheduled poll
would clear. On hardware the ghosting after such a wake was very visible,
straight away. What differs is not what was drawn but how long the image
had stood: seconds between redraws within a session, minutes of deep sleep
before a wake. Whether the panel itself (the image settling while it
stands) or the controller (its old-image buffer lost over sleep and
init) causes it was not found out; either way a wake without the clear
ghosts. So every wake keeps the clear, the switch's included, and the
redraws within a session stay as they are.

Background on ghosting, and a reading of M5GFX that points at the
controller's old-image buffer as the cause: [e-paper-ghosting.md](e-paper-ghosting.md).

Estimated cost, for the record: the clear is ~1.9 s awake per wake (measured); at an
assumed ~50 mA that is ~0.03 mAh, so ~7-8 mAh a day over 288 polls (about a
tenth of the battery) and under 1 % for the switch wakes. Not current
measurements: see the PPK2 plan below.

## Newer boards: the GDEW0154D67 panel

Later Core Ink batches have a GDEW0154D67 panel (SSD1681) where the boards
this was developed on have the GDEW0154M09; M5GFX picks the driver by
reading the panel's id. On the D67, a quality-mode refresh straight after
the quality-mode clear in `M5.begin()` shows nothing: it reports done in
~250 ms instead of ~1 s, the glass stays white, and so does every quality
refresh after it until the refresh mode changes once. Every screen of
this firmware, the setup portal's included, stayed blank on such a board
(2026-12-11), while M5Stack's factory test, which starts in `epd_text`,
drew. 0.15 worked around it with one `epd_fastest` refresh after the
clear. The D67's quality refresh is also a full flashing refresh by
itself, so clear plus draw flashed it twice a wake.

Since 0.16 the clear is no longer done by `M5.begin()` but just after it
(`panel_setup()`), and only on the M09. The D67 gets no clear, and its
first refresh of a wake is always a fast one (`push_screen()`): without
the clear, a first refresh in quality mode leaves the D67 black, and
fastest-then-quality gave a correct image but two flashes again. A fast
refresh right after start-up flickers once by itself (the driver sends
the image inverted, then normal), so a D67 now flickers once a wake, a
switch wake as before. No ghosting seen in the first hours (2026-12-11);
the 0.15 clear plus prime is the way back if it ghosts.

Every boot logs `board: id XXXXXX, mac ..., panel M09|D67`, and *Device &
Network* has a *Board* row with the same id (the last three bytes of the
WiFi MAC, as the router names the board: `esp32-XXXXXX`) and the panel
type, for an inventory: ten rows now, the gap between them shrinking if
they would not fit.

## Measured on this board

| | |
|---|---|
| WiFi association | 1178 ms |
| fetch + parse | 102 ms |
| awake per cycle | **4284 ms** |
| awake per day | **~20 min** |
| free RAM | 275 KB |
| image size | ~1.3 MB |

Of a cycle, the panel takes ~2.3 s of e-paper waveform, WiFi association 1.2 s, and the application logic about
0.1 s. The cycle was 2.0–2.3 s before the per-wake clear became necessary.

Battery life was never timed against the poll interval; the current is now
measured (next section), and the arithmetic there answers the 600 s
question: 4.8 days at 300 s measured, about 6.7 at 600 s by the same figures.

### Energy: measured on a spare board (2026-12-08)

Measured with a Nordic PPK2 powering a spare Core Ink at 3.7 V through
`BAT`, internal battery disconnected, running a probe firmware that steps
through one thing at a time (`test/power/`; eight runs). The full write-up,
with the board's power path from its schematic, is
`test/power/coreink-power.md`. The table is the probe's; this firmware
itself was measured after it (T-F0, below the table).

| | |
|---|---|
| deep sleep, the board's floor | **1.37 mA** (half of it the board's feedback and divider resistors) |
| light sleep | 2.9 mA |
| CPU waiting, 240 / 80 MHz | 40 / 31 mA |
| `M5.begin()` with the panel clear | **303 mC**, 7.1 s |
| quality refresh, first after `M5.begin()` | **184 mC**, 4.3 s |
| fast refresh, first / next | 28 / 11 mC |
| WiFi join, cached channel and BSSID | 70-75 mC (peaks 265-340 mA) |
| GET of 3.8 kB / 0.7 kB | 13-16 / 6-8 mC |
| connected, modem sleep / no power save | 50 / 130 mA |
| ULP every 20 ms instead of 100 ms | +5 µA |
| board switched off (`timerSleep()`) | ~1 µA; the switch-off itself 92 mC, 2.2 s |

**This firmware, measured** (T-F0, 2026-12-09/10: a `-DPOWER_MARKERS=1`
build of 0.13 at 3.7 V, three one-hour runs, `test/power/results/`):

| Step of a scheduled wake | Time | Charge |
|---|---|---|
| boot, to `M5.begin()` | 0.06 s | 4 mC |
| `M5.begin()` with the panel clear | 7.06 s | **350 mC** |
| WiFi join | 1.14 s | 78 mC |
| fetch (`nohistory`, `trend12h`), radio off | 0.17 s | 25 mC |
| draw, to the end of the refresh | 2.75 s | **138 mC** |
| arm the wake sources, panel power save | 0.15 s | 8 mC |
| **whole wake** | **11.8 s** | **633 mC** |
| deep sleep until the next wake (1.385 mA) | 294 s | 407 mC |

A cycle is 1040 mC: **81.6 mAh a day, 4.8 days on 390 mAh**, in line with
the 3.9 and 5.25 days of the 2026-12-10 run-down. The clear is 55 % of a
wake and a third of the battery, the draw 22 % of a wake; the floor is
39 % of the battery. One fetch in the third run took 20.9 s (a 2.1 C
wake), which takes that run to 92.6 mAh a day: a slow network costs
directly.

Caveats: the bench was at about 14 C, the displays in service at about
21 C, and the e-paper refresh is slower in the cold, so a wake at room
temperature is probably somewhat cheaper. The floor depends on the
battery voltage through the boost converter: 1.385 mA at 3.7 V, 2.1 mA at
3.3 V (T-LB). The 4.3 s cycle timed earlier (above) was the outlier; the
clear alone takes 7 s.

**0.16 on a D67 board** (T-F0b, 2026-12-11 to 12-13, the same marker
build of 0.16 at 3.7 V, a room at 19-21 C, `test/power/HANDOFF.md`).
The lab board has the newer panel, which since 0.16 gets no clear, so
these figures are for D67 boards; an M09 board on 0.16 still clears and
has not been measured at room temperature. `M5.begin()` takes 1.34 s
(~62 mC) at 20-21 C and 2.54 s (~122 mC) at 19 C, nothing in between:
the panel seems to switch waveform near 20 C. The draw is 0.55 s,
~23 mC. A whole wake is 220-300 mC (~375 mC in the slower band), deep
sleep 1.38 mA as before, now ~60 % of a cycle: **50-56 mAh a day, 7 to
7.7 days on 390 mAh** (~62 mAh, 6.3 days, in the slower band). At a
weak signal (rssi -82) WiFi and fetch alone swing a run by about
6 mAh a day.

Not an issue here, but worth knowing: an RTC alarm that has fired holds the
BM8563's `INT` low against two pull-ups, +0.64 mA, until cleared.
`M5.begin()` clears it by default (`disable_rtc_irq`), and this firmware
sets no RTC alarm. A design that does (option 5) must clear it.

| # | Change | Gain, measured or estimated | Trade-off |
|---|---|---|---|
| 1 | Measure the firmware itself (`POWER_MARKERS` build) | done (T-F0, above); the basis for the rows below | a test build; never left on a board |
| 2 | No panel clear on every wake | up to ~300 mC a wake, ~24 mAh a day, the largest single item | ghosted very visibly without it (2026-12-02, above), so probably not viable |
| 3 | Light sleep while the panel refreshes, woken by its busy line | measured (T-F2, `-DLIGHT_SLEEP_REFRESH=1`, D67 on 0.16): `M5.begin()` 62 -> 17 mC a wake (122 -> 23 in the slower band); none in the draw, which the wake-ups stretch from 0.55 to 1.02 s | 3 of 5 runs started in a state where everything with the CPU or radio on drew 30-50 % more, for the whole run, cause unknown (none in 9 runs of other builds): not shippable until that is understood |
| 4 | CPU at 80 MHz | measured (T-F1): the panel waits ~11 mA less, -19 mC a wake, ~1.5 mAh a day (~3 %); WiFi no slower | small; mostly the same waits option 3 removes |
| 5 | Switch the board off between polls, BM8563 timer to restart | tried 2026-12-14 on a D67 board (a test build, not kept): off 1.0 µA instead of 1.38 mA; a timer start, cold boot included, ~220-230 mC, like a deep-sleep wake; about 19 mAh a day, roughly 3 weeks on 390 mAh, from two starts measured coarsely | the side switch cannot wake an off board (only the power button can); the state goes to NVS before every switch-off; the BM8563's timer counts whole minutes above 255 s and its first minute ends at the chip's next tick, so it started the board up to a minute early unless that is counted in. Not taken: the battery life of 0.16 was judged enough |
| 6 | Light sleep in the 15 s switch session instead of the busy loop | ~40 mA -> 2.9 mA while it waits, ~0.15 mAh per use | matters only with frequent use |
| 7 | Static IP instead of DHCP | perhaps 0.2-0.5 s of WiFi | breaks on another network and on plan B |
| 8 | Poll every 600 s | ~79 -> ~56 mAh a day | readings up to 10 min old for a 5-minute CGM: not recommended |
| - | ULP period, ext1 vs ULP | within a few µA either way | leave the ULP at 50 ms |
| - | Lower WiFi transmit power | a little while sending | worse at weak spots: not recommended |

Already right: the radio goes off before drawing, the channel, BSSID and
proxy address are cached, modem sleep stays on (the Arduino default), there
is no awake window after a poll, and every wake source is hardware or the
ULP.

**Order if this is picked up**: (1), (3) and (4) are measured (above).
Next: light sleep in `M5.begin()` only, once the T-F2 offset is
explained; the deep-sleep floor is now the largest share, so switching
off (5) is the remaining big item, only as a deliberate choice, since it
costs the press wake.

**Battery voltage logging** (`-DBATTERY_LOG=1`, a test build). Every poll
carries the battery voltage at rest (before the radio starts) and with WiFi
up, and the proxy logs one journal line per poll:

```
journalctl -u carelink2-proxy | grep "display <ip> battery"
```

A run-down on battery then gives the discharge curve and the last voltage
the board reached before it went dark, without a cable, a meter or opening
the case. That is what the threshold for *Please charge* before the radio
starts was set from: two boards run down on 2026-12-10 polled for the last
time at 3046 and 3144 mV at rest (after 3.9 and 5.25 days, the second from
a full charge), and passed 3.4 V 2 h 15 min and 1 h 20 min before that. The
release firmware (0.14) draws *Please charge* and switches off below 3.4 V;
the cells stay flat around 3.6-3.8 V for days and then fall fast, so a
higher threshold buys margin for little running time. Charging back to
~4.2 V took about 2.5 hours on USB. The same option is worth keeping for **porting to other
battery-powered boards**: their cells, regulators and power latches differ,
so a low-battery threshold copied from this board would be a guess, and one
run-down with this log replaces the guess with a measurement. It also shows
how far the WiFi start pulls the cell down, which is where a weak battery
fails first.

### Power hold, from reset

The rail is latched by GPIO12 and coasts only briefly with it floating, so
how fast firmware takes the latch decides whether a crash on battery recovers
or switches the board off for good.

| | assert |
|---|---|
| software reset — the crash case | 147 ms |
| cold boot | 238 ms |

Most of it is the stock bootloader validating the image. **Verified on battery** with a restart loop
counting in `RTC_NOINIT_ATTR` memory: the count keeps climbing, so 147 ms is
inside the coast and the self-recovery property survives the port.

Note `RTC_DATA_ATTR` is **not** suitable for anything that must outlive a
crash — it lives in `.rtc.bss`, which ESP-IDF zeroes on every boot that is
not a deep-sleep wake. That is the right behaviour for the state snapshot
(which must be discarded on a cold boot) and
the wrong one for a reboot counter.
