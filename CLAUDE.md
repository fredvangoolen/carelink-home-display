# CLAUDE.md

This file provides guidance to Claude Code (claude.ai/code) when working with code in this repository.

## What this is

A remote display for a Medtronic MiniMed 770G/780G insulin pump, for the
people who care for a Type-1 diabetes patient. Three programs, one project:

| Directory | What | Runs on | Licence |
|---|---|---|---|
| `firmware/minimed-coreink/` | the display: wakes every ~5 minutes, polls the proxy, redraws, deep-sleeps | M5Stack Core Ink (ESP32-PICO-D4, 1.54" e-paper, buzzer) | GPL-3.0 |
| `firmware/tools/nvs-slot-edit/` | one-shot sketch to change a WiFi slot in NVS | same board | GPL-3.0 |
| `desktop/` | the display's main screen in a window, for a caregiver's computer and for debugging; stdlib Python + Tk | Windows, macOS, Linux | GPL-3.0 |
| `proxy/` | holds the CareLink login, polls CareLink Cloud, re-serves the data on port 8081 | Raspberry Pi | AGPL-3.0 |
| `appliance/` | `provision.sh` and friends: turns a stock Pi into the proxy, with browser token renewal and the travel hotspots | Raspberry Pi | AGPL-3.0 |
| `test/power/` | bench energy measurements: a probe firmware for a spare Core Ink and a PPK2 capture script (its own CLAUDE.md) | Core Ink + Linux host with a Nordic PPK2 | GPL-3.0 |
| `docs/` | markdown, plus drawings in `img/` and the one-page handout in `handout/` (HTML source and its PDF) | | |

This is a medical-adjacent device in daily use. Timestamps, DST and alarm
handling have each produced silent, plausible-looking wrong answers before;
treat changes there as risky.

## The contract between the two halves

The firmware and the proxy share no code, only three URLs. A change to either
JSON shape is a breaking change for the other side — change both or neither.
`desktop/` and the proxy's own `/display` page read `nohistory` too:

- `GET /carelink/nohistory` — current pump data. If a field changes and the
  display breaks, look at the real response with `curl`; do not assume.
  One field is not as CareLink sent it: when `lastSG` is a `NO_DATA_FROM_PUMP`
  entry and `sgs` has a real reading at most 10 minutes older, that reading
  is served as `lastSG` (docs/carelink-api.md).
  One field is added: `alarmHistory`, the last 10 notifications (from the
  proxy's own log, `alarmlog.json` beside the token: CareLink holds only
  a few), newest first, `[{"faultId": "84", "dateTime": "<local>", "type":
  "ALARM"|"ALERT"}]`, for the display's alarm screen (`ALARM_HISTORY` in
  the proxy and in `types.h`). An older proxy leaves it out.
  One flag is added: `lastAlarm.cleared: true` when CareLink lists that
  notification as cleared on the pump (its `dateTime` is then the time of
  clearing). An older proxy leaves it out.
- `GET /carelink/trend` — the last 3 hours for the trend screen:
  `{"end": "<local timestamp>", "step": 300, "sg": [36 values, oldest first,
  0 = none]}`, or 404. `end` is local wall clock, read like
  `lastAlarm.dateTime`. All three frontends draw it the same way: the
  window ends now; the scale follows the readings but always shows 70 and
  180 (at least 60-200, within 40-400, ends rounded to 20; the top labelled
  only above 200); a finer line at 100, the pump's target, always; a gap
  breaks the line; hours only on the axis; a failed
  fetch keeps the previous trend.
- `GET /carelink/trend12h` — the same for 12 hours, 144 values; its last 36
  are `/carelink/trend`'s. All three frontends read it for a 12-hour view
  and fall back to `/carelink/trend` on a 404 only (an older proxy); the
  12-hour view then says "Proxy sends 3 h only". Same drawing rules, hours
  labelled every third hour (ticks every hour). The display starts at 3
  hours and toggles with a press of the switch on the trend screen; the
  desktop and the page start at 12 and toggle with "3 h | 12 h" over the
  chart or a click on it.
- `GET /carelink/events` — meals and boluses from CareLink's `markers`
  (its last 24 hours), for the desktop's and the page's charts only (not
  the display): `{"events": [{"t": "<local timestamp>", "type": "MEAL" |
  "BOLUS" | "CORRECTION" | "BASAL", "amount": grams or units}, ...]}`,
  oldest first, or 404 without patient data. `BOLUS` is one a person gave
  (the wizard's `RECOMMENDED`, or manual), `CORRECTION` the pump's
  `AUTOCORRECTION`, `BASAL` auto mode's micro-basal for the 5 minutes from
  `t` (`AUTO_BASAL_DELIVERY`; none outside auto mode). Drawn in a lane over
  the chart (from the top: a basal row of step bars, thin blue bars for
  corrections, a row of vials for boluses) and one under it (a fork and
  knife per meal), a dashed line from lane to lane at every meal and
  bolus, amounts written out in the 3-hour view; a frontend ignores a
  type it does not know; a 404 (an older proxy) means no lanes,
  any other failure keeps the previous list. A URL of its own so the
  display's requests and heap stay as they were.
- `GET /carelink/fallback` — `{"ssid": ..., "psk": ...}` for the Pi's travel
  hotspot, or 404. The display stores it in WiFi slot 2.
- Every answer carries `X-Gateway-Version: <VERSION>` (none before
  gateway 1.1); the desktop and the page show it, the firmware ignores it.

Three frontends read `nohistory` — the firmware, `desktop/minimed_desktop.py`
and `proxy/display/display.js` — and must apply the same rules: reading age
from epochs, the stale banner at 20 minutes, `lastSG.sensorState`
`SG_BELOW_40_MGDL`/`SG_ABOVE_400_MGDL` (sent with `sg` 0) as *<40*/*>400*,
with no current reading the last one big in brackets until it is 20 minutes
old (not in `WARM_UP`; taken from the trend's newest when that is later),
the reading's own time (never later than its upload) beside the unit, the link states, the alarm
window with `lastAlarm.dateTime` read as local time (checked on every
redraw, and no alarm over a confirmed link fault), low/high alarms
dropped once the reading recovers, a `cleared` alarm shown on the first
poll that carries it and dropped from the next (keyed by its `GUID`), and
with no reading but the pump in
range of the phone, the pump's banner before "No sensor data"; "No sensor
data since HH:MM" with the last reading's time (not
`lastConduitUpdateServerDateTime`, which keeps moving through a sensor
gap), and only once the bracketed number is gone, "for N days" past a day; DELIVERY_SUSPEND
reads "Pump suspended"; `lastAlarm.faultId` padded to three digits before
the fault-table lookup ("84" is "084"); the 24-hour shares used only when they add up to
100 (within 2), else the last good set. Change them in all three or none.
`docs/display-messages.md` describes the messages and their order; keep it
in step.

Plan A / plan B (docs/travel.md) spans firmware slot 2, `appliance/travel-ap/`
and that endpoint. Document it as one feature, in `docs/travel.md`.

## Firmware

Start with `firmware/minimed-coreink/README.md` (build, measured timings,
hardware quirks) and `architecture.md` (entry point, file layout,
invariants).

```
FQBN=esp32:esp32:m5stack_coreink:PartitionScheme=huge_app
arduino-cli compile --fqbn "$FQBN" --upload -p <port> firmware/minimed-coreink
```

- `huge_app` is not optional: the default scheme leaves too little room.
- Config lives in NVS (`Preferences`, namespace `minimed`). An app upload does
  not touch NVS. To change a WiFi slot without redoing setup, use
  `firmware/tools/nvs-slot-edit/` (passwords via stdin, never printed), then
  reflash the real firmware.
- `main` is one cycle, not a loop: deep sleep restarts the sketch.
- A total WiFi failure skips the cycle. It must never fall into setup mode,
  which would strand a working monitor over a hiccup.
- The fault tables (`faults.cpp`) are generated data. Extend them; do not
  restructure them. After a change, run `python3 desktop/gen_faults.py`: it
  copies them to `desktop/faults.py` and `proxy/display/faults.js`, which are
  never edited by hand.
- ArduinoJson rejects input that looser parsers accept (an empty string from a
  proxy with a dead token, for one). Check what the proxy really sends.
- **Test builds** (`-DPLAN_A_RETRY_CYCLES=2`, `-DPORTAL_AP_TEST=1`,
  `-DWATCHDOG_TEST_S=20`, `-DBROWNOUT_TEST=1`, `-DBATTERY_LOG=1`, `-DLOW_BATT_MV=4500`, `-DPOWER_MARKERS=1`,
  `-DCPU_MHZ=80`, `-DLIGHT_SLEEP_REFRESH=1`, `-DBATT_EMPTY_TEST=1`, `LAYOUT_TEST`) must never be
  left on a board; see
  docs/testing.md.
- A watchdog bounds every scheduled poll (3 minutes; toggle sessions are not watched); the next boot redraws
  the last snapshot and sleeps. `RtcState` is `RTC_NOINIT_ATTR` so it
  survives that reset; `setup()` decides what a cold boot is from the reset
  reason. Anything new that blocks for long (the setup portal) must call
  `watchdog_off()` first. Below 3.4 V at rest (read after `M5.begin()`,
  before the radio; from the 2026-12-10 run-down logs) a scheduled wake or a
  power-on draws *Please charge* and drops the power latch: the board is off
  (~1 µA) until a charger or the power button starts it. A brownout reset,
  the fallback, also draws *Please charge* and checks the battery every 10 s
  before `M5.begin()` (which would wipe it) until it reads 3.8 V.
- Power the board from a proper adapter. A weak USB port passes everything
  except the WiFi radio's inrush and then looks like a software hang
  (docs/lessons.md).
- There is no MicroPython build any more. Comments that mention "the
  MicroPython build" or "the Inkplate" are history, explaining why something
  is the way it is.

## Proxy

Everything builds on `proxy/carelink_client2.py` (`CareLinkClient`):

- `carelink_client2_proxy.py` — the daemon. Serves `GET /` (status),
  `/carelink`, `/carelink/nohistory`, `/carelink/trend`, `/carelink/trend12h`, `/carelink/events`, `/carelink/fallback`, and `/display`
  (the live page in `proxy/display/`, from a fixed table of four files, with
  a strict CSP: it shows CareLink text on the origin that accepts the token
  POST, so data goes in as text only, never as HTML). When the token is
  invalid it serves a small web page to recover without SSH.
- `carelink_history.py` — the optional history store (`--history DIR`):
  a writer thread behind a queue, so it can never stall polling or serving;
  `rebuild`, `backup` and `summary` on the command line.
- `carelink_client2_cli.py` — one-shot or repeating download to a file.
- `carelink_carepartner_api_login.py` — browser login (Firefox, a human, a
  reCAPTCHA) that writes `logindata.json`. The token refreshes itself after
  that but expires if not refreshed for a week.

Read `docs/carelink-api.md` before changing auth or request logic: it encodes
hard-won findings about an undocumented API. The auth model differs by account
role (`PATIENT`, `PATIENT_OUS`, `CARE_PARTNER`); get it wrong and you get no
data rather than an error.

The login depends on selenium-wire, which is unmaintained; the version pins in
`appliance/provision.sh` are each there for a reason stated next to them.

## Appliance

`appliance/provision.sh` is idempotent and re-running it is the upgrade path.
It installs to fixed places on the Pi (`/usr/local/carelink`,
`/var/lib/carelink`, `/opt/carelink-*`, `/etc/carelink`); keep those stable so
an existing Pi upgrades in place. It never handles the VNC password and never
enables the display chain at boot — both deliberate, see
`appliance/README.md`, "Security model".

The home setup assumes a private, trusted network (no login, plain HTTP).
Public networks (a school): `docs/public-site.md`; do not build it unasked.

Switches: `TRAVEL_AP=0` leaves out the display's fallback hotspot;
`STAY_HOME=1` leaves out all three radio features (setup hotspot, WiFi
watchdog, fallback hotspot) for a Pi that never moves; `HISTORY=1` (with
`HISTORY_AGE_RECIPIENT=age1...` on the first run) keeps every CareLink answer
in SQLite on the Pi (`proxy/carelink_history.py`, the proxy's `--history`,
docs/data-store.md), off by default, never served on the network, with an
`age`-encrypted nightly backup for another machine to fetch; `REBOOT_TIME=HH:MM`
moves the unattended-upgrade reboot from 14:00 (02:00 on the reference Pi,
which is also the house DNS server).

## Never commit

- `logindata.json` (live CareLink session) and `data-*.json` (patient data).
  Both are in `.gitignore`; do not remove those entries or force-add.
- Real names of people, households, WiFi networks or host names. The docs and
  comments use neutral ones (`carelink-01`, `seaview 12`, `office`, `Sam`).
  This repository is meant to be public.

## Verification

No test suite, linter or build step beyond the Arduino compile. See
docs/testing.md for what counts as verified and what is still untested.
What can be checked off the board and off the Pi:

```bash
python -m py_compile proxy/*.py appliance/renew_login.py appliance/setup-ap/setup_ap_server.py desktop/*.py
python3 desktop/gen_faults.py --check      # fault tables in step with faults.cpp
node --check proxy/display/display.js
for s in appliance/*.sh appliance/*/*.sh; do bash -n "$s"; done
python3 desktop/minimed_desktop.py --check --file case.json   # one nohistory case, by the shared rules
```

A change to the `nohistory` rules is tested by running the same edited
answers through the desktop (`--check`) and the page, and comparing.

## Releases

`.github/workflows/firmware.yml` builds the firmware on every push to
`firmware/` with pinned versions (ESP32 core, M5GFX, M5Unified,
ArduinoJson): the ones it was measured on, so change them deliberately. A tag
`v<VERSION_STR>` (from `firmware/minimed-coreink/screens.h`; the build fails
on a mismatch) makes a GitHub release and updates the browser flasher
(`docs/flasher/`).

Three version numbers, each in `CHANGELOG.md`: the firmware
(`VERSION_STR`), the gateway, i.e. proxy, live page and appliance together
(`VERSION` in `proxy/carelink_client2_proxy.py`), and the desktop app
(`VERSION` in `desktop/minimed_desktop.py`). Add the entry before tagging;
gateway and desktop releases are tagged `gateway-v<VERSION>` and
`desktop-v<VERSION>` (no workflow).
