# Testing

There is no automated test suite. The firmware is verified on the board,
the appliance on a Pi, the shared display rules by running the same cases
through the frontends.

## Firmware test builds

Compile-time switches for testing only. Set them with
`--build-property "compiler.cpp.extra_flags=..."`; `LAYOUT_TEST` is a
`#define` in the sketch.

| Switch | What it does |
|---|---|
| `-DPLAN_A_RETRY_CYCLES=2` | on plan B, try plan A again every 2 cycles instead of 12 |
| `-DPORTAL_AP_TEST=1` | open the setup portal on every boot and store nothing |
| `LAYOUT_TEST 1` | compose every screen once with made-up data, an alarm included |
| `-DBROWNOUT_TEST=1` | a flash or power-on counts as a brownout: *Please charge*, then a battery check every 10 s; add `-DLOW_POWER_RESUME_MV=4500` to keep it there on USB |
| `-DBATTERY_LOG=1` | every poll sends the battery voltage at rest and with WiFi up (`nohistory?bat=..&batw=..&v=..`); the proxy logs a line per poll (`journalctl -u carelink2-proxy \| grep battery`): for run-downs |
| `-DBATT_EMPTY_TEST=1` | the battery icon always on its empty step (with the *!*), to see it on USB |
| `-DLOW_BATT_MV=4500` | moves the 3.4 V low-battery threshold above the battery, so the *Please charge* path runs on USB |
| `-DWATCHDOG_TEST_S=20` | hang every scheduled poll after the WiFi join; the watchdog cuts it off after 20 s (redraw, 60 s, then 300 s; *Update failed - see Network* from the third) |
| `-DPOWER_MARKERS=1` | marks the firmware's phases on G25/G26 for the PPK2 bench (`test/power/`, `ppk2_capture.py --firmware`) |
| `-DCPU_MHZ=80` | the whole wake at 80 MHz (measured: ~3% less energy) |
| `-DLIGHT_SLEEP_REFRESH=1` | light sleep while the panel refreshes (measured: not shippable, see the firmware README) |

Every test build shows its version with `-beta` (*Device & Network*, and the
battery log). **A test build must never be left on a board**:
`PORTAL_AP_TEST` keeps a board out of monitoring altogether. After testing,
flash the release build and watch one full cycle.

## What "verified" means here

- **Firmware**: flash it and watch at least one full wake cycle on the
  serial console *and* on the panel; several if the change is about timing.
  A switch wake draws from the RTC snapshot, a poll from fresh data: test
  both paths. Read the serial log without resetting the board (pyserial
  resets it on open).
- **Appliance**: run `provision.sh` on a Pi (re-running it is the upgrade
  path, so it must be safe to repeat), then the checks each section of
  `appliance/README.md` gives. A proxy change is installed on the Pi and
  checked against the working tree by checksum.
- **Off the board and off the Pi**:

```bash
python -m py_compile proxy/*.py appliance/renew_login.py appliance/setup-ap/setup_ap_server.py desktop/*.py
python3 desktop/gen_faults.py --check      # fault tables in step with faults.cpp
node --check proxy/display/display.js
for s in appliance/*.sh appliance/*/*.sh; do bash -n "$s"; done
```

## The shared display rules

The firmware, the desktop monitor and the proxy's page read `nohistory`
by the same rules ([display-messages.md](display-messages.md)). A rule
change is tested by editing a saved answer (`lastConduitUpdateServerDateTime`,
`lastSG`, `lastAlarm`, the 24-hour shares, ...) and running it through:

- the desktop: `python3 desktop/minimed_desktop.py --check --file case.json`;
- the page: a stub around the proxy's real handler serving the edited
  answer, opened in a browser or with `google-chrome --headless
  --dump-dom` (under the proxy's CSP: no violations);
- the firmware: compile, and on the board where the case can be made live.

The cases kept so far: a current reading, an empty answer (with and without
a login wanted), a reading 65 minutes old, no sensor value, a low alarm 2
and 16 minutes old, the same with the glucose recovered,
an unparseable alarm time, an unknown fault id and one below 100 (`84`), a
pump banner, the pump out of range, shares that do not add up, every field
null, and HTML in a text field (shown as text). The trend and events
endpoints: live data, gaps, a lone reading, a trend ending 40 minutes ago,
and a 404 (an older proxy) on each URL.

## Not tested yet

- A real brownout: the voltage it happens at, how fast a charger lifts a
  nearly empty battery past 3.8 V.
- A watchdog reset on battery (the latch held through a software reset on
  battery, and through a watchdog reset on USB).
- On the panel: the trend across a DST change, a sensor gap, *No WiFi - see
  Network*, *for N days*, an alarm followed by a stopped proxy (*No link to
  proxy* should replace it from the third failed poll).
- The desktop monitor on Windows and macOS (install, sound, a night awake);
  the page in a phone browser; the alarm sound by ear.
- Events: a manual, cancelled, extended or dual-wave bolus.
- Travel: the 60/60/60/120 s retries during a longer outage; a network with
  no 2.4 GHz radio (the Pi should run no hotspot); the setup hotspot coming
  up by itself on a boot with no known network (only the forced path was
  tried); `FORCE=1` on the setup hotspot while the travel hotspot is up.
- The proxy: a real refused token refresh from CareLink (the HTTP code is
  assumed to be 400, 401 or 403).
- The flasher *with* erasing, on a new or wiped board (should end in the
  setup portal); the setup page's "Change settings" refill.
- `STAY_HOME=1` on a fresh Pi (only run on one already provisioned).
- The history store: decrypting a backup, a restore from the raw files
  alone.
