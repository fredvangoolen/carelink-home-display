# Changelog

What changed in each display firmware release, newest first, so you can
see whether an upgrade is worth it. Flash a release from the browser:
[docs/staging-setup.md](docs/staging-setup.md). The version shows on the
*Device & Network* screen.

**Gateway** marks a feature that also needs an up-to-date Pi: re-run
`appliance/provision.sh` (see [appliance/README.md](appliance/README.md)).
The Pi side has its own version number, shown at the bottom of the
proxy's status page (`http://<pi>:8081/`) and at the end of
`provision.sh`; its changes are listed after the display's. The desktop
app (`desktop/`) has a version of its own too, under *Monitor → About*;
the live page is part of the gateway.

## Display firmware

### 0.22 — not released yet
- With no current reading, the last one stays up big, in brackets
  (*[132]*), for up to 20 minutes, readable from a distance; then *---* as
  before. It is the newest CareLink has, also one the display itself missed
  or that came in before it started.
- The time the reading was taken, right of *mg/dL*. The bottom row is now
  *Screen updated* and the time (was *Updated 4 min ago*).
- *<40* and *>400* when the glucose is off the sensor's scale; these showed
  as *---*, like a lost signal.
- *No sensor data since* waits until the number in brackets is gone.
- No trend arrow without a current reading.

### 0.21 — 2026-12-16
- *Battery low - charge soon* is gone from the message strip: it stood
  there most of a day and looked like a pump alarm. A low display battery
  now shows as the empty battery symbol with a bold *!* to its right.
  *Please charge* is unchanged.

### 0.20 — 2026-12-14
- The gateway's version moved to the *Debug* screen (last row, under the
  battery voltage); *Device & Network* shows the display's version only.

### 0.19 — 2026-12-14
- *Device & Network*: the Version row also shows the gateway's version
  ("0.19, gateway 1.1"); only the firmware's with a gateway before 1.1.
- *Pump & Sensor*: the sensor's change time with the day written out
  ("change Wednesday 20:30").

### 0.18 — 2026-12-14
- *Pump & Sensor*: insulin left as the big number, with "51% of 300 U"
  under it; the sensor's time left, with the day and time to change it.
- *Pump & Sensor* and *Glucose, last 24 h*: rows spread over the screen,
  small print in bold.
- *Last alarms*: a flick turns a whole page instead of moving one alarm
  (was 0.17, not released on its own).

### 0.16 — 2026-12-11
- Newer Core Ink (D67 panel): one flicker a wake instead of two.
- *Device & Network* shows the board id and the panel type.

### 0.15 — 2026-12-11
- Newer Core Ink (D67 panel): the screen stayed blank. **Required for
  these boards.**

### 0.14 — 2026-12-11
- Below 3.4 V the display draws *Please charge* and switches itself off,
  instead of running flat mid-redraw.
- *Battery low - charge soon* under 3.7 V (silent).
- *Weak WiFi* when a poll fails on a poor signal.

### 0.13 — 2026-12-02
- An alarm cleared on the pump disappears from the display after one poll.
  **Gateway.**
- *Last alarms*: the last 10, text in full, scrolled with the switch.

### 0.12 — 2026-11-29
- *Last alarms*: a short press on the glucose screen. **Gateway.**
- The press wakes the display too, not only a flick.
- Fault codes below 100 are recognised.

### 0.10 and 0.11 — 2026-11-27
- Debug pages for support: *Last polls*, the WiFi networks set up, the MAC
  address.

### 0.9 — 2026-11-27
- A watchdog: a poll that hangs no longer leaves the display stuck; it
  shows the last data and tries again next time.
- *No WiFi* and *Update failed* messages.
- *Please charge* after the battery could not carry the WiFi radio.

### 0.8 — 2026-11-25
- Trend screen: press the switch in for 12 hours. **Gateway.**

### 0.7 — 2026-11-21
- "No sensor data since 13:40" instead of a bare *No sensor data*.
- No old alarm shown over a connection fault.

### 0.2 to 0.6 — 2026-11-20
- The trend screen: the last 3 hours, a scale that follows the readings,
  a line at 100. **Gateway.**
- *Pump suspended* before *No sensor data*.
- 24-hour statistics shown only when they add up.

### 0.1 — 2026-11-15
- First release of this firmware.

## Gateway (Pi)

### 1.3 — not released yet
- Live page: the last reading in brackets, its time, *<40* and *>400*, as
  on the display (0.22).
- A "no data" entry right after a reading below 40 (or above 400) no longer
  brings back the reading before it.

### 1.1 — 2026-12-14
- Every answer carries the gateway's version (`X-Gateway-Version`); the
  live page shows it at the bottom, the desktop app under *About* and
  *Show proxy answer*.

### 1.0 — 2026-12-14
- Stable: in daily use in two homes for weeks without a fix. Same
  features as 0.8; from now on the version shows on the status page and
  at the end of `provision.sh`.

### 0.8 — 2026-12-06
- The display's battery voltage and firmware version in the proxy's log.

### 0.7 — 2026-12-03
- An optional history store on the Pi (`HISTORY=1`).

### 0.6 — 2026-12-02
- Alarms cleared on the pump flagged, for display 0.13.
- Meals, boluses, corrections and basal on the desktop's and the live
  page's charts.

### 0.5 — 2026-11-29
- An alarm log, so the display's *Last alarms* (0.12) has 10 entries
  (CareLink keeps only a few); the alarms on the desktop and the live page.

### 0.4 — 2026-11-25
- The 12-hour trend, for display 0.8.

### 0.3 — 2026-11-22
- A reading CareLink hid behind "no data" is shown again.

### 0.2 — 2026-11-20
- The 3-hour trend, for display 0.2; the live page `/display`.
- WiFi watchdog: cycles the radio after a failed reconnect.
- The travel hotspot reacts at once when the Pi's WiFi goes down or up.
- The Pi gets its network name back after a WiFi drop.

### 0.1 — 2026-11-15
- First release: the proxy, browser token renewal, the setup and travel
  hotspots.

## Desktop app

### 1.6 — not released yet
- The last reading in brackets, its time, *<40* and *>400*, as on the
  display (0.22).

### 1.5 — 2026-12-14
- The gateway's version under *About* and in *Show proxy answer*.

### 1.4 — 2026-12-02
- An alarm cleared on the pump drops after one poll.
- Meals, boluses, corrections and basal in lanes over and under the chart.

### 1.3 — 2026-11-29
- The alarm log behind a red *Alarms* button.

### 1.2 — 2026-11-25
- A 12-hour trend, the default view; "3 h | 12 h" toggles.

### 1.1 — 2026-11-21
- The 3-hour trend chart.
- The display's message rules: *Pump suspended*, "No sensor data since",
  24-hour statistics only when they add up.
- A Linux launcher for the applications menu.

### 1.0 — 2026-11-16
- First release: the display's main screen in a window, with sound.
