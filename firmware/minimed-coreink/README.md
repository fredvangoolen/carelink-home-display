# Core Ink monitor — Arduino port

## Installing it

**To put this firmware on a Core Ink you do not need anything from this
directory.** Use the [browser flasher](https://fredvangoolen.github.io/carelink-home-display/): Chrome or
Edge, a USB-C data cable, one button, about a minute. It installs the
[latest release](https://github.com/fredvangoolen/carelink-home-display/releases/latest) and can update a display in use
without touching its settings. Details, and the `esptool` fallback, are in
[docs/staging-setup.md](../../docs/staging-setup.md).

The rest of this README is for changing the firmware.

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

**Two things were never measured** and would show where battery life goes:

- current, rather than time — everything here is timing, never milliamps
- battery life at a 600 s poll instead of 300 s. If it roughly doubles, awake
  time dominates and is worth attacking; if it barely moves, deep sleep
  dominates and no amount of awake-time work will help

If awake time does dominate, the lever is clearing the panel every *fourth*
wake instead of every wake (~4.28 s → ~2.9 s). M5's own factory firmware
clears once per ten updates, so once per wake is likely conservative — though
its device never sleeps, so its panel controller keeps state ours loses.

### Energy: where it probably goes, and what could be done (not yet investigated)

An analysis from 2026-11-29, for later; nothing below has been measured or
changed. It starts from the timings above and the handout's 4-5 days on
battery.

**One cycle**: boot and power latch ~0.2 s, panel clear and redraw ~2.3 s,
WiFi join (cached channel and BSSID) ~1.2 s, `nohistory` + `trend12h` 0.1-0.3 s;
about 4.3 s every 300 s, 12-16 s when it scans or moves to plan B. Then deep
sleep, watched by the timer, ext1 (down) and the ULP (up and press, every
50 ms).

**Rough budget, assumed currents**: 4.3 s awake at perhaps 60-100 mA is
20-35 mAh a day. The battery is about 390 mAh; 4-5 days means 80-95 mAh a
day. The gap, 50-70 mAh a day, is a steady 2-3 mA, far more than the ESP32's
deep sleep (microamps) or the ULP at 50 ms (a few microamps at most). If that
holds, the board itself in deep sleep (power latch, regulators, panel, RTC)
uses most of the battery, and shaving awake time changes little. That is the
600 s question above.

| # | Change | Gain | Trade-off |
|---|---|---|---|
| 1 | Measure first: an INA219 in the battery lead, or a 600 s test build for a day | decides which of the rest are worth doing | an evening; no risk |
| 2 | No panel clear on every wake: draw over the last image, a full clear every N cycles | 2.3 s -> ~1 s, about -30 % awake time; a wake that hangs then leaves the last reading instead of a blank panel | ghosting (every 12th ghosted badly in the MicroPython build); a single wake without the clear already ghosted very visibly (2026-12-02, above), so probably not viable |
| 3 | CPU at 80 MHz instead of 240 (`setCpuFrequencyMhz`) | tens of mA less over the whole wake | drawing and parsing take milliseconds longer; WiFi needs at least 80 MHz |
| 4 | Light sleep with GPIO wake during the 15 s switch session, instead of the busy loop | the session costs ~0.5 mAh per use now, then almost nothing | only matters with frequent use; more complex wake handling |
| 5 | Switch the board off between polls and let the BM8563's alarm switch it on again | the big lever if sleep current dominates: mA to microamps, perhaps 2-3x battery life | the side switch can no longer wake an off board (only the power button can), undoing 0.12's press wake; every wake a cold boot, so the RTC snapshot, counters and alarm list must go to flash each cycle (wear); the watchdog and brownout paths need rethinking |
| 6 | Static IP instead of DHCP | perhaps 0.2-0.5 s of WiFi | breaks on another network and on plan B; has to be configured |
| 7 | ULP at 80-100 ms | microamps | short taps missed more easily |
| 8 | Poll every 600 s | halves the awake energy | readings up to 10 min old for a 5-minute CGM: not recommended |
| 9 | Lower WiFi transmit power | a little less while sending | worse at weak spots (-88 dBm at the debug desk): not recommended |

Already right: the radio goes off before drawing, the channel, BSSID and
proxy address are cached, there is no awake window after a poll, and every
wake source is hardware or the ULP, never the main CPU polling.

**Order if this is picked up**: measure (1); 80 MHz (3), low risk; the panel
clear (2) if awake time turns out to matter; board power-off (5) only if
sleep current dominates, and only as a deliberate choice, since it costs the
press wake. Leave the ULP period and the 300 s poll alone.

**Measurement plan with a Nordic PPK2** (Power Profiler Kit II), for when
one is at hand; nothing of it is built yet.

- **Wiring, source mode (preferred).** The CoreInk's internal battery
  disconnected; the PPK2 powers the board at 3.7-4.0 V through `BAT` (pin 2)
  and `GND` (pin 1) of the CoreInk bus, reachable on the Proto Base header,
  and measures at the same time. No battery involved, no charging, and the
  voltage can be set, a nearly empty one included (the *Please charge*
  path). The alternative, ampere-meter mode in series with the real
  battery, also needs the battery lead broken.
- **No USB while measuring.** A cable on the CoreInk powers the board and
  makes the reading worthless: flash, unplug, measure. That step stays
  manual unless a switchable USB hub is added.
- **Phase markers.** A test build toggles a free pin (G25 or G26, on the
  Proto Base header) at each phase - WiFi on, fetch, drawing, sleep - into
  the PPK2's logic inputs, which it records beside the current. Each slice
  of the trace gets a label without a serial cable.
- **Automation.** The PPK2 is scriptable over USB from the desktop with the
  open-source Python package `ppk2-api` (to be checked against the device
  first; Nordic's own Power Profiler app is a GUI). A script measures
  unattended for hours, reduces the 100 kHz samples as it goes, and reports:
  sleep current between wakes; charge per poll cycle, split by phase; the
  cost of a switch session and of a press wake; a projected battery life for
  390 mAh.
- **What to compare**, an hour or two each: the release build; 80 MHz; the
  panel cleared every 4th wake; the ULP at 50 and 100 ms. The sleep current
  decides whether option 5 (board off between polls) is worth its cost.
- An INA219 inside the Proto Base was considered: it fits (about 23 x 20 mm
  in 56 x 40 mm), but it must sit in series with the cell, which also means
  the internal battery disconnected and a cell in the base, and it needs a
  separate logger, since the CoreInk cannot sample it while asleep. With the
  standard 0.1 ohm shunt it resolves ~0.1 mA. The PPK2 is the simpler route.

**Battery voltage logging** (`-DBATTERY_LOG=1`, a test build). Every poll
carries the battery voltage at rest (before the radio starts) and with WiFi
up, and the proxy logs one journal line per poll:

```
journalctl -u carelink2-proxy | grep "display <ip> battery"
```

A run-down on battery then gives the discharge curve and the last voltage
the board reached before it went dark, without a cable, a meter or opening
the case. That is what the threshold for *Please charge* before the radio
starts is to be set from (the board was seen to start at ~3.2 V for the last
time, 2026-12-05). The same option is worth keeping for **porting to other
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
