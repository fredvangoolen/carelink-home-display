# Testing

There is no automated test suite on either side. The firmware is verified on
the board, the appliance on a Pi. This page says how, and what has not been
done yet.

## Firmware test builds

Compile-time switches that exist only for testing. Set them with
`--build-property "compiler.cpp.extra_flags=..."` on the `arduino-cli compile`
command line; `LAYOUT_TEST` is a `#define` in the sketch.

| Switch | What it does |
|---|---|
| `-DPLAN_A_RETRY_CYCLES=2` | on plan B, try plan A again every 2 cycles (10 minutes) instead of every 12 (one hour) |
| `-DPORTAL_AP_TEST=1` | open the setup portal on every boot and store nothing |
| `LAYOUT_TEST 1` | compose every screen once with synthetic data, including an alarm |
| `-DBROWNOUT_TEST=1` | the reset of a flash (or the power button) counts as a brownout: *Please charge*, then a battery check every 10 s. On USB it resumes at the first check; add `-DLOW_POWER_RESUME_MV=4500` to see it stay |
| `-DBATTERY_LOG=1` | every poll asks `nohistory?bat=<mV at rest>&batw=<mV with WiFi up>&v=<version>`, and the proxy logs one journal line per poll (`journalctl -u carelink2-proxy | grep battery`), for run-down tests. A proxy older than this logging answers 404 to that URL |
| `-DLOW_BATT_MV=4500` | overrides the low-battery threshold of the normal build (3.4 V since 0.14: below it a scheduled wake or a power-on draws *Please charge* without starting the radio and switches the board off). Set above the battery's voltage, the whole path runs on USB: the message, then, as the board cannot switch off on USB, a wait as after a brownout until 3.8 V (`-DLOW_POWER_RESUME_MV=4500` to keep it there). The threshold itself is tested on the PPK2 (T-LB, `test/power/host/ppk2_lowbatt.py`) |
| `-DPOWER_MARKERS=1` | for the PPK2 bench (`test/power/`, TESTPLAN.md section 8): marks the firmware's phases on G25/G26 (ids 22-28: boot, `M5.begin()`, WiFi, fetch, draw, pre-sleep, sleep) with the probe's marker protocol; `ppk2_capture.py --firmware` reports per phase, per cycle and per day. The draw waits out the refresh before its marker ends; nothing else changes. Combine with the two below to measure them |
| `-DCPU_MHZ=80` | the whole wake at 80 MHz instead of 240 (the probe: 31 instead of 40 mA while waiting) |
| `-DLIGHT_SLEEP_REFRESH=1` | light sleep (~2.9 mA) instead of M5GFX's busy wait (~40 mA) while the panel refreshes, in `M5.begin()`'s clear and the scheduled draw, woken by the panel's busy line (or a 2 s timer). An idle hook, armed only with the radio off and outside toggle sessions; logs `light sleep: N times, M ms this wake`. Not tried on hardware yet: rehearse on USB with the serial log first |
| `-DWATCHDOG_TEST_S=20` | hang every scheduled poll after the WiFi join and let the watchdog cut it off after 20 s: walks the recovery path (redraw, 60 s, then 300 s; *Update failed - see Network* from the third) |

Every test build shows its version with `-beta` (*Device & Network*: `V0.13-beta`, and in the battery log), so one left on a board is easy to spot.

**A test build must never be left on a board.** `PORTAL_AP_TEST` in particular
keeps the board out of monitoring altogether: it shows a setup page instead of
a glucose reading. After testing, flash the normal build and watch one full
cycle.

`PORTAL_AP_TEST` and `WATCHDOG_TEST_S` announce themselves on the serial
console (the latter on every poll, and it never shows a reading);
`PLAN_A_RETRY_CYCLES` does not. When in doubt about what a board runs,
reflash the normal build.

## What "verified" means here

For anything touching the display, WiFi, the proxy lookup or deep sleep: flash
it, and watch at least one full wake cycle on the serial console and on the
panel — several if the change is about timing, because some failures only show
up now and then. The firmware's README records what was measured and when.

For the appliance: run `provision.sh` on a Pi (re-running it is the upgrade
path, so it must be safe to repeat), then check with the commands each section
of `appliance/README.md` gives.

The proxy and the scripts can at least be syntax-checked off the Pi:

```bash
python -m py_compile proxy/*.py appliance/renew_login.py appliance/setup-ap/setup_ap_server.py desktop/*.py
python3 desktop/gen_faults.py --check      # fault tables in step with faults.cpp
node --check proxy/display/display.js     # if node is at hand
for s in appliance/*.sh appliance/*/*.sh; do bash -n "$s"; done
```

## The desktop monitor and the display page

Both read `nohistory` by the firmware's rules, so test them on the same
cases: a saved answer with its fields changed (the reading's
`lastConduitUpdateServerDateTime`, `lastSG.sg`, `lastAlarm`), shown with
`python3 desktop/minimed_desktop.py --check --file case.json`. The page can
be checked the same way through a stub around the real handler that serves
the edited answer, opened in a browser or with `google-chrome --headless
--dump-dom`. Done on 2026-11-16 for: a current reading, an empty answer
(with and without the proxy asking for a login), a reading 65 minutes old,
no sensor value, a low alarm two minutes old, the same with the glucose
recovered (fault 802), an alarm 16 minutes old, an unparseable alarm time,
an unknown fault id, a pump banner, the pump out of range, and every field
null. Desktop and page gave the same answer each time. HTML in a status
field showed as text on the page, under its CSP, and ran nothing.

On a real Pi, 2026-11-17: a staging set provisioned from the branch
(`provision.sh`, normal switches), files checked by checksum, proxy
restarted with its token kept. From the network: `/display` and its three
files with the security headers, a 404 for every other path under it
(sent unaltered with `curl --path-as-is`, `..` and `%2F` included),
`nohistory` and `fallback` unchanged, the page rendering live data in
Chrome, and `--check` reading it. The page, the desktop monitor from the
command line and from its menu launcher (`install-linux.sh`, Linux Mint
22.3, Cinnamon) were then used by hand and worked.

The name check (`appliance/mdns-name/`), 2026-11-19 on a staging set on
WiFi only: provisioned from the branch, timer enabled, a run with the right
name did nothing. Then the Pi was renamed by hand
(`busctl ... SetHostName s <name>-2`) at 00:16:32; the next timer run, at
00:18:20, logged the wrong name and restarted avahi, and the desktop
resolved the Pi's own `.local` name again. The real trigger, a WiFi drop
that makes avahi rename the Pi, has not been reproduced on purpose.

## The trend screen

2026-11-20, on a staging set: the proxy with `/carelink/trend` installed on
the Pi by hand (checksum against the working tree) and restarted with its
token kept; `nohistory` unchanged (200), `trend` 200 with 191 bytes. The
board on USB, flashed, fetched it on its first cycle (`trend: 36 of 36
readings`; fetch and parse together 159 ms on plan A). The screen was
checked on the panel against live data: line, dot, dashed 70 and 180, dots
below 70, hour labels. Those were `08:00 09:00 10:00` at first, which ran
together; changed to hours only and reflashed, checked on the panel.
`get_trend_data()` was checked on a saved day of CareLink data and on empty
input (no `patientData`, no `sgs`, only zeros: all 404).

The desktop monitor and the display page draw the same chart, 2026-11-20:
the monitor against carelink-piet (`--check` prints the trend line), the
page in headless Chrome under the proxy's CSP (no violations) with live data,
and with a made-up trend for what live data did not show: gaps break the
line, a lone reading is a small dot, and a trend ending 40 minutes ago
stops that far short of now. Not yet seen in a phone browser, or on Windows
and macOS.

The scale follows the readings (it was a fixed 40-300 until the same day):
the three implementations give the same scale for the same seven cases,
from no readings (60-200) to 40 and 400 (40-400). Seen on the page with
live data (60-200, the line about twice as tall) and with a made-up peak
near 290 (top 300, labelled); on the desktop with made-up values. On the
panel the `200` label of the narrowest scale came too close to 180 and was
dropped: the top is labelled only above 200. The zone above 180 is now
dotted like the one below 70. Checked on the panel with live data. Then a finer dotted line at 100, the
pump's target, on all three (its label left out where it would run into
70's); seen on the page with live data, checked on the home board's panel.

Not yet seen: the trend across a DST change (expected: an hour's gap or
overlap for three hours), a sensor gap on the panel (the line should break),
a high peak on the panel (top labelled), and a display against a proxy
without the URL ("No trend from proxy", the other screens unaffected).

## The 12-hour trend

2026-11-25, firmware 0.8-arduino on a board on USB, polling the reference
Pi. `get_trend_data(data, 144)` checked first on that Pi's live data: 144
of 144 slots, the last 36 equal to the live `/carelink/trend`, 567 bytes.
Before the proxy was updated the board asked for `/carelink/trend12h`, got
404, and fell back to `/carelink/trend` (`36 of 36 readings`, logged as
"in 3 h"); the 12-hour view then said *Proxy sends 3 h only*. After the
proxy was installed and restarted (checksum against the working tree):
`trend12h` 200, `trend` unchanged, and the board's next poll read `144 of
144 readings`.

The press, from the serial log: each short press on the trend screen
toggled 3 h and 12 h (redraw under 50 ms), every arrival on the screen
started at 3 h again, and flicks kept working in between.

The desktop monitor and the page, the same day: `fetch_trend()` against
both Pis (144 of 144, 12 h) and against a stand-in for an old proxy (404
on `trend12h`, 36 on `trend`: 36 readings right-aligned, flagged 3 h). The
monitor's window screenshotted at 3 h and, after a click on the chart, at
12 h (hours labelled 03 06 09 12). The page in headless Chrome under the
proxy's CSP with live data, at 3 h, at 12 h after a click on the chart,
and with the old-proxy stand-in (*Proxy sends 3 h only*): no CSP or
script errors. Not yet seen in a phone browser.

Not yet tried on the display:
a press held longer than 3 s, a proxy with readings missing in the older
9 hours, and a 404 on both URLs (no readings at all).

## Meals and boluses on the charts

2026-12-02, `/carelink/events` (desktop and page only; the display does not
read it). `get_events()` on the reference Pi's live `/carelink` of that
evening: 51 events (10 meals, 10 boluses, 31 auto corrections), 3 KB, the
times and kinds matching the CareLink app's own chart over 17:30-20:15
event for event (meals with a wizard bolus at 17:32, 18:06, 18:57, 19:23
and 19:41, corrections 17:14-17:29 and 19:29). Both frontends against a
stand-in serving that data: the page in headless Chrome under the proxy's
CSP at 12 h and 3 h (no CSP or script errors), the monitor's window at 12 h
and 3 h, and `--check` (`events  10 meals, 10 boluses, 31 auto
corrections`). Against a stand-in answering 404 on `events` (an older
proxy): the chart as before, no lanes; `--check` says *proxy has no events
URL*. Later that evening the basal row (134 `BASAL` events, 0.025 and
0.05 U) just over the corrections, which have their own row over the vials, checked the
same way on both frontends at 12 h and 3 h; `--check` counts `134 basal`.
Not yet seen: a manual bolus, a cancelled one, an extended or
dual-wave bolus, and the page in a phone browser.

## The pump's banner before "No sensor data"

2026-11-20, with the pump really suspended (`pumpBannerState`
`DELIVERY_SUSPEND`, `lastSG` empty with `NO_DATA_FROM_PUMP`, pump and phone
in range): the desktop monitor's `--check` against the reference proxy shows
`DELIVERY SUSPEND [pump]` instead of "No sensor data" (now worded "Pump
suspended" on all three); the travel board, flashed, logs the banner. Seen on the panel too (user, same evening): "Pump suspended" shown
over "No sensor data", bold titles and trend labels fine. Not yet seen:
the page with live data.

## "No sensor data since 13:40"

2026-11-21: the panel showed "No sensor data (3 min)" during a gap of 15
minutes or more. The age was that of `lastConduitUpdateServerDateTime`, the
phone's last upload, and the phone keeps uploading without a glucose value
through a sensor gap. All three now show the time of the upload that last
carried a reading ("No sensor data since 13:40"; "for 2 days" past a day),
carried across polls like the bracketed value; with none seen since start,
plain "No sensor data". Firmware 0.7-arduino. Checked: the desktop `Model`
gives "since" with the right clock time for a made-up gap of 25 minutes,
"for 2 days" for one of 2 days, and plain text with no reading seen; the
page's script passes `node --check`; the firmware compiles (`huge_app`, 41%
of flash). Seen on a board on 2026-11-21: a real sensor gap from 21:54,
confirmed at 22:10 on the third poll without a glucose value. The phone's
last upload stayed about 60 s old at every poll (the old firmware would have
shown "No sensor data (1 min)"); the panel showed "No sensor data since
21:54". Not yet seen: the desktop and the page during a real gap, and "for N
days".

## An old alarm over a link fault

2026-11-21, found reading the code: the firmware checked the 15-minute alarm
window only on a poll that got data. A cycle that failed kept the snapshot,
alarm included, and the alarm outranks everything, so an alarm raised just
before the token expired or the proxy went away stayed up ("Low Sensor
Glucose (14:05)") and hid "CareLink login needed" or "No link to proxy" until
a fetch worked again. The desktop and the page already showed no alarm over
a confirmed link fault and checked the window on every render. The firmware
now does the same before each redraw from the snapshot (`expire_alarm()`:
the failed-WiFi path, the no-data path and a button wake). Checked: it
compiles and runs on a board (2026-11-21). Not yet done: an alarm followed
by a stopped proxy, which should show "No link to proxy" in place of the
alarm from the third failed poll on.

## `lastSG` filled from the history

2026-11-22: CareLink sent `lastSG` as `sg 0`, `NO_DATA_FROM_PUMP` while
real readings kept arriving in `sgs`; both boards showed "---" and *No
sensor data* through a rise from 119 to 214 the night before. A logger on
the reference Pi (every 150 s from 2026-11-21 23:00) saw it about once an
hour for one upload, and for 35 minutes from 12:14. The proxy now serves
the newest real reading as `lastSG` in `nohistory`, if it is at most 10
minutes older than the entry. Checked: against a live answer and nine
made-up cases (3 and 10 minutes: filled; 11 minutes, `WARM_UP`, no `sgs`,
only zeros, a reading newer than the entry, a bad stamp: left alone; a real
reading untouched; an empty answer still `""`). Not yet seen: on a Pi
during a real episode.

## The WiFi watchdog's radio cycle

2026-11-20 on a staging set on WiFi only: the router's 2.4 GHz channel
change (every 6 hours) left the chip failing every WPA handshake for 45
minutes, and the watchdog's retries never cleared it; switching the radio
off and on did. With the new watchdog installed (Pi on Ethernet, run with
`IGNORE_ETHERNET=1` and `wlan0` disconnected in software): with one failure
recorded it cycled the radio and was back on the network in 10 s, counter
cleared. With `nmcli con up` forced to fail by a stand-in: run 1 no cycle
(counter 1), runs 2 and 3 cycle the radio (counter 2, 3), the next real run
reconnects and clears the counter; a connected run clears a leftover
counter. Not yet seen: the next real channel change wedging the chip and the
watchdog clearing it unattended.

The hotspot's dispatcher hook (`90-carelink-travel-ap`), same evening on the
same set, on Ethernet and WiFi, started right after a timer run so the timer
could not be what answered: `wlan0` disconnected at 22:34:30, the service
started within a second and the hotspot was on channel 1 (Ethernet, WiFi
unused) at 22:34:32; `wlan0` reconnected at 22:34:43 and the hotspot was back
on the router's channel 6 at 22:34:45. Then on WiFi only (cable out, the
test run detached with `systemd-run`): `wlan0` disconnected at 22:42:39, the
hotspot was down at 22:42:40 ("wlan0 is disconnected"); `wlan0` reconnected
at 22:42:55, the hotspot was up on channel 6 at 22:42:56. Not yet seen: a real
channel change with the hook in place.

## 24-hour statistics that do not add up

2026-11-20, phone out of contact: CareLink sent timeInRange 0 with above 8,
below 6, average 117, and the stats screen drew "In target 0%". The rule
(use a set only when the three add up to 100 within 2, else the last good
set, or "--" with none) checked in the desktop's Model and the page's check
with 0/8/6, 86/8/6, 85/8/6 and none; the board flashed with it shows a good
set (86/8/6) normally. Not yet seen: the board and the page during a real
phone outage.

## The watchdog fail-safe and the debug screen

Tested 2026-11-27 on the home board, on USB, with `-DWATCHDOG_TEST_S=20`
(a hang after every WiFi join). The watchdog fired after 20 s (reset reason
6, `TASK_WDT`); the board stayed powered; the next boot came up with the
snapshot kept (`cold 0`), redrew in 3 s without the network and slept 60 s,
then 300 s after the second abort. From the third, the panel read *Update
failed - see Network*, and *Device & Network* read *Last poll 10:11 cut off*
(checked by eye). A first attempt with the state still in `RTC_DATA_ATTR`
came back as a cold boot after every reset: that is why it is
`RTC_NOINIT_ATTR` now. The normal build then ran its cycles as before (4.5 to
7.2 s awake). The debug screen: a short press on *Device & Network* shows
it, a second press or a flick leaves it, the 5 s hold still offers the
wipe, and all 9 rows fit (checked by eye).

## Network row on every poll, LAST POLLS (0.10)

Found 2026-11-27 on the home board set up for the phone hotspot (slot 0)
and the home WiFi (slot 1): with the hotspot off, *Device & Network* kept
naming the hotspot. The board had already moved to the home WiFi (the next
log said `cached AP` on slot 1), but those polls brought no data while the
Pi was still on the hotspot, and only a poll with data updated the row.
After the fix, on the same board with the hotspot off: a cold boot tried
slot 0, scanned and joined slot 1 in the same wake (12.4 s), fetched, and
*LAST POLLS* read one row with the home network and *ok* (checked by eye).
Not yet seen: the page after a real *no proxy* or *no WiFi* poll.

## Debug page with the WiFi slots and MAC (0.11)

2026-11-27, on the travel board on USB: the page shows the three configured
SSIDs, the MAC, and the counters, with Brownout and Crashes in one row;
all 9 rows fit (checked by eye). The *No WiFi*, *No proxy* and *Plan B*
counters are gone. The page showed at once what the log also said: that
board was still set up for the office WiFi, not the phone hotspot.

## Please charge after a brownout

Tested 2026-11-27 on the home board, on USB, with `-DBROWNOUT_TEST=1`.
With `-DLOW_POWER_RESUME_MV=4500`: the screen drawn once (checked by eye:
battery, plug, *Please charge*), then a check every 10 s reading 4281 mV
and back to sleep, the panel left alone. At the real 3.8 V: the screen,
then 10 s later `low power: 4276 mV - charging, back to polling` and an
ordinary poll. The voltage read before `M5.begin()` (4276 mV) matched
M5Unified's (4271 mV) to 5 mV.

## Alarm history and the press as a wake source (0.12)

2026-11-29, on the home board on USB, a delivered set's Pi with the new proxy
(checksum against the working tree). `nohistory` served `alarmHistory` with
84, 58, 84, 104, 802, newest first. From the serial log, with the board
asleep before each step:

- a press on *Glucose* woke it (`press wake on screen 0`) and drew *LAST
  ALARMS* in 55 ms; after it fell asleep, a press went back to *Glucose*
  (`view 1` -> `view 0`);
- an up flick from sleep woke it through the ULP (`wake 6`) and was read as
  up, not as a press (`toggle wake: back`); down still wakes through ext1;
- a press on *Device & Network* after 20 s asleep went straight to the debug
  page (the case that failed before);
- a 5 s hold on *Device & Network* from sleep opened the wipe dialog,
  counted from the press; answered No, settings kept;
- inside a session: presses on *Glucose* (alarms on and off), *Trend* (3 h /
  12 h) and *Device & Network* (debug, LAST POLLS, info) as before.

The first build armed the ULP next to ext0 on the up pin and the ULP never
started: `esp_sleep_enable_ulp_wakeup()` refuses that pairing on the ESP32.
Hence the ULP watches up and the press, and ext1 down.

Not tested: the extra sleep current of the ULP (battery life), a press-wake
on battery (the power latch), a flick shorter than the 50 ms watch period,
a press from sleep on *Trend* (the same path as *Device & Network*).

## Fault codes below 100

2026-11-29: the display showed *Unknown error code 84 (12:12)* during a pump
battery change; both proxies served `"faultId": "84"`, the table has `084`
(*Pump Battery Removed. Replace Battery*). After the padding fix, checked
off the board with the real lookup code of each frontend: the firmware's
`faults.cpp` compiled on the desktop with a test `main()`, the desktop's
`fault_text()`, and the page's `faultText()` under Node: `84`, `084` and the
number 84 give the battery text, `6` gives *Pump Battery Out Limit*, `780`
is unchanged, `x1` and `1234` stay *Unknown error code*. Not yet seen on a
panel: the next real alarm with a code below 100.

## Not tested yet

- **Please charge from a real brownout**: the voltage a real brownout
  happens at, how fast a charger lifts a nearly empty battery past 3.8 V,
  and whether the draw itself survives on what is left.

- **The watchdog fail-safe on battery**: that the power latch holds through
  a watchdog reset on battery, as it did on USB (a software reset was
  measured to, see lessons.md). A real brownout has not been seen at all: the cause of the
  blank panel of 2026-11-27 is still unknown. *No WiFi - see Network* has
  not been seen on the panel.

- **The alarm sound heard by ear** (desktop *Monitor → Test sound*, and the
  page after *Enable alarm sound*), and the monitor **on Windows and
  macOS**: install from python.org,
  the `.pyw` double-click, the sound through `winsound` and `afplay`, and the
  settings file. Also a whole night with the computer awake, to see that the
  window keeps updating.
- **The display page in a phone browser**, and on the reference Pi (it runs
  `STAY_HOME=1`, which leaves the page in place: the page is not a radio
  feature).

- **Quicker travel hand-over**: partly tested on 2026-11-15, on a trip, with
  the Pi on a phone's WiFi. The Pi, rebooted: its WiFi up at 17 s, the
  hotspot at 25.5 s (126 s before). The display, with the hotspot taken down
  for two minutes under it: one scan, `failed after 10922 ms (1 in a row) ...
  next look in 60 s`, `slot 2 is out of range, forgetting it`, 13.9 s awake;
  60 s later no attempt on the forgotten network, one scan, joined in 4.8 s
  and fetched, 7.9 s awake. Not yet seen: the later steps (60, 60, 120, then
  300 s) during a longer outage, "No link" still appearing only after 10
  minutes, and the setup hotspot still coming up on a boot with no network
  now that its service has an `ExecStopPost`.
- **The proxy's status line and quick retry after an outage**: dry-run on
  the desktop on 2026-11-15 against a scripted stub client (network down,
  data, connection error, refused refresh, dead token, network down again):
  the page showed each state with its reason, the recovery form appeared only
  while a token was wanted, retries stayed at 60 s while CareLink was out of
  reach and doubled (60, 120, 240 s) only after a refusal, and
  `/carelink/nohistory` stayed `""` without data. Not yet seen on a Pi: a
  real refused refresh from CareLink (the HTTP code it answers is assumed to
  be 400, 401 or 403), and a real network outage.
- **The display's "Change settings" refill**: reopening the setup page on a
  configured board and checking that every field comes back filled in.
- **The travel hotspot's revert**: on a network with no 2.4 GHz radio, the Pi
  should stay on 5 GHz and run no hotspot.
- **The travel hotspot's tie to one 2.4 GHz radio**: tested on carelink-01
  on 2026-11-14. Forced to 5 GHz, the Pi was tied back to the 2.4 GHz radio
  by the script's next run (22 s) and stayed there. Booted with a tie to a
  radio that does not exist, it let go 30 s into the boot and joined at once,
  with no setup hotspot. Not yet run: the hourly retry on a network whose
  2.4 GHz radio does not take the Pi, and a tied radio that disappears while
  the Pi is running.
- **One address per network port** (`/etc/sysctl.d/50-carelink-arp.conf`):
  on carelink-01 since 2026-11-13 and still set after a reboot. Not yet
  checked: with cable and WiFi both connected, the cable port no longer
  answers for the WiFi address, and both hotspots still hand out addresses.
- **`FORCE=1` on the setup hotspot while the travel hotspot is up**: the
  travel hotspot should stand aside and come back afterwards.
- **The automatic setup hotspot, rehearsed at home**: a Pi booted with no
  known network raising the hotspot by itself. Only the forced path has been
  exercised.
- **`STAY_HOME=1 ./provision.sh`**: first run on a Pi on 2026-11-15, on the
  reference Pi that is also the house DNS server, with `REBOOT_TIME=02:00`.
  It installed no radio features, kept the 02:00 reboot, and left DNS
  working; afterwards every installed file matched the repository, or
  differed from a travelling Pi's only by user name and reboot time. Not yet
  tried: a first install with `STAY_HOME=1` on a fresh Pi.
- **The browser flasher page** (`docs/flasher/`): first release `v0.1-arduino`
  published on 2026-11-15 and used the same day to update a display in use,
  *without* erasing: flashed without a problem, settings kept. Not yet tried:
  *with* erasing, on a new or wiped board, which should end in the setup
  portal.

## History store

2026-12-03, `proxy/carelink_history.py` on the development machine, against
two real answers of that morning (10 minutes apart) from the reference Pi:
both stored, the second fetched again and skipped; the overlapping 24-hour
windows merged into 290 readings (288 + 2 new); 53 boluses, 117 basal
deliveries, 10 meals, 6 notifications with trigger and clearing times,
3 devices; no name, phone id or plain serial anywhere in `history.db`.
`Clock` checked across both DST changes of 2026 (02:30 on 29 March and
25 October: `NULL` and flagged; the minutes either side right). `rebuild`
gave the same row counts from `raw.db` alone. `backup` with a stand-in for
`age` (the command line it was given checked; real encryption not run):
both files in the outbox, mode 0600, no plain copy left behind. The
status-page line with and without a store, and with one that cannot be
opened (reported, the proxy unaffected). `provision.sh`'s history steps run
with `sudo` redirected into a scratch directory: no key or a malformed one
refused before anything is installed, a good one gives the drop-in, the
backup unit with real paths and the 0700 directories.

The same morning on the reference Pi: `provision.sh` from a `git archive` of
0c27349 with `STAY_HOME=1 REBOOT_TIME=02:00 HISTORY=1
HISTORY_AGE_RECIPIENT=age1...` (exit 0; installed `age` 1.2.1, the drop-in,
the timer, next run 03:32 the following night), then a proxy restart: the
proxy runs with `--history`, the first answer stored (288 readings, 55
boluses, 115 basal deliveries), the status page shows the *History:* line,
`nohistory`, `trend12h` and `events` answer 200 as before. A backup run by
hand for that day with the real `age`: two files in the outbox, owned by the
Pi's user, mode 0600, each starting `age-encryption.org/v1` with one X25519
recipient, no plain SQLite or CareLink text in them, no plain copy left.

Not yet done: decrypting a backup with the private key (only the family
has it), a full night's run by the timer, and a restore from the raw files
alone.
