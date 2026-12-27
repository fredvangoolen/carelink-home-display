# Runbook: staging, delivering and supporting a set

A set is one Raspberry Pi (the gateway: the proxy, holding the CareLink
login) and one Core Ink display (holding no credential), installed in a
patient's home. On site, work from the
[installation checklist](home-installation-checklist.md); your own
computer's needs are in [staging-setup.md](staging-setup.md). Moving a
running gateway to a Pi 5: [migrate-pi5.md](migrate-pi5.md).

```
sensor -> pump -(Bluetooth)-> patient's phone -> CareLink cloud
       -(polled every 300 s)-> Pi proxy -(home network, every 300 s)-> display
```

Tell anyone receiving a set:

- **Read-only.** Nothing in it can change the pump or acknowledge an alarm.
- **Not a medical device.** The pump and the phone stay the alarms.
- **About five minutes behind**, and **dependent on the patient's phone**:
  phone off or offline means no data, which is correct.

## Staging the Pi

Everything on your own bench. A set arrives at the house provisioned and
tested, needing only the network and one sign-in.

1. **Image the card**: Raspberry Pi OS **Lite** 64-bit. In Imager: hostname
   `carelink-<name>` (the display finds the Pi by name), your own admin
   user (never `pi`), SSH **public key only**, WiFi blank, the patient's
   locale and time zone (the display reads local wall-clock time).
2. **Update and check SSH**:
   ```bash
   sudo apt update && sudo apt full-upgrade -y && sudo reboot
   sudo sshd -T | grep -E '^(passwordauthentication|permitrootlogin)'   # both: no
   ```
3. **Provision**:
   ```bash
   git clone <this repository> && cd carelink-home-display
   ./appliance/provision.sh
   ```
   Idempotent: re-running it is the upgrade, and it keeps an installed
   token. Switches (`STAY_HOME=1`, `TRAVEL_AP=0`, `HISTORY=1`,
   `REBOOT_TIME`): [appliance/README.md](../appliance/README.md).
4. **VNC password**, unique per household (it is read out over the phone;
   only the first 8 characters count). Record it against the hostname;
   it cannot be recovered, only reset over SSH.
   ```bash
   x11vnc -storepasswd ~/.vnc/passwd
   ```
5. **Rehearse the sign-in, take no token.** Run
   `/opt/carelink-renewal/renew.sh`, open the link, enter the VNC password,
   see the CareLink page load, Ctrl-C. **Do not sign in**: the token is
   fetched in the home.
6. **Remote access** (Raspberry Pi Connect: outbound only, opens no port):
   ```bash
   sudo apt install -y rpi-connect-lite
   rpi-connect signin && rpi-connect shell on && loginctl enable-linger
   ```
   Check from connect.raspberrypi.com, reboot, check again.
7. **Label the setup hotspot** on your laptop, stick it on the Pi, delete
   the image (it holds the password):
   `appliance/make-label.sh admin@carelink-<name>.local`.

### The CareLink account

**One dedicated care-partner account per set**, invited by the patient
from their own account, linked to exactly one patient (the proxy shows the
first it finds), used by nothing else. The invitation is the authorisation,
and the patient can withdraw it without changing their password.

**One account carries one live session.** A new browser login kills every
other session of that account, but not visibly: the old Pi keeps serving on
its access token for hours, then fails its first refresh (`ERROR: failed
to refresh token`). So never sign in on a spare while a set runs on the same
account; move the token instead, and take the first successful *refresh*,
not fetch, as proof.

Decide per set who holds the account's password and two-factor device; a
renewal needs both. CareLink decides per sign-in whether to ask for a tick
box, a picture CAPTCHA or a two-factor code. A sign-in takes about 6
minutes.

## Staging the display

1. **Flash** the release with the [browser flasher](https://fredvangoolen.github.io/carelink-home-display/)
   (or build it: [firmware README](../firmware/minimed-coreink/README.md)).
2. **Configure** on its setup portal: the household WiFi, the proxy as
   `carelink-<name>.local` (the **name**, never an address: routers reassign
   leases), port `8081`. Leave *2nd network*, *Fallback* and *Patient*
   empty: the fallback is learned from the proxy, the name comes from
   CareLink. Put the network that is always present in slot 0: a wrong
   slot 0 costs ~12 s of radio on every cold boot.
3. **Watch one full cycle** on the serial console (115200 baud). Healthy:
   ```
   wifi: connected in 1178 ms, ip 192.168.1.30   (rssi -75 dBm or better)
   fetch+parse: 107 ms, ok=1
   sleeping 300 s (awake ...)
   ```
   A cold boot above ~15 s means slot 0 is wrong. Then leave it a day.
4. **Wipe it** before it leaves: *Device & Network*, hold the switch in
   5 s, *Yes*.

## Before it leaves the bench

- [ ] Password SSH off (`sshd -T`).
- [ ] `ss -tlnp`: port 22 and 8081 only (with `carelink-travel` up also 53
  on `10.43.0.1`); **no 5900 or 6080**.
- [ ] `systemctl is-enabled xvfb openbox-session x11vnc novnc`: `disabled`
  four times. Enabling them discards the security design.
- [ ] Sign-in rehearsed, and the renewal torn down cleanly: no listeners, no
  `firefox-esr`/`geckodriver`, no `/tmp/carelink-renew.*`,
  `systemctl --failed` empty.
- [ ] No token: `/var/lib/carelink/` empty, `carelink2-proxy` disabled.
- [ ] `sudo journalctl | grep -c refresh_token` is 0.
- [ ] Mains pulled and restored: the Pi is back in Connect, nothing on
  5900/6080.
- [ ] `unattended-upgrades` active; everything pending installed.
- [ ] Timers enabled: `carelink-setup-ap`, `carelink-wifi-watchdog.timer`,
  `carelink-travel-ap.timer` (not with `STAY_HOME=1`),
  `carelink-mdns-name.timer` (always).
- [ ] Label on the Pi, image deleted; VNC password recorded.
- [ ] The display ran a day, runs the **release** build (not `-beta`), and
  is wiped.
- [ ] The care-partner account exists, is linked, has never signed in.

## In the home

Only two things happen on site: the network, and the sign-in. If you find
yourself changing anything else, take the set home.

| How the Pi connects | When |
|---|---|
| **Ethernet** (preferred) | a free router port |
| **Home WiFi** | no port: a boot without network raises the setup hotspot for 5 minutes; scan the label, pick the WiFi |
| **Away from home** | the Pi joins the local WiFi the same way; the display falls back to the Pi's own hotspot ([travel.md](travel.md)) |

- **Private networks only**: the proxy has no login. A shared flat or a
  bridged guest network deserves a second thought; a school is out
  ([public-site.md](public-site.md)).
- The display is **2.4 GHz only**.
- **mDNS**: `ping carelink-<name>.local` from a phone. If the network blocks
  it, give the Pi a DHCP reservation and enter that address on the
  display.
- **Proper power adapters**: a weak supply fails only at the WiFi inrush
  and looks like a software hang.
- **Placement**: where people pass, not a bedside. *Signal* on *Device &
  Network* must read *fair* or *good*.

## Handing it over

Four things, no more:

1. **What it shows**: reading, trend arrow, time; flick for the other
   screens.
2. **What normal looks like**: a few minutes old. A gap shows a reason at
   the bottom after ~15 minutes ([display-messages.md](display-messages.md)).
3. **How to tell it is stuck**: e-paper keeps its image without power, so
   **check the time on the screen**. Remedy: unplug both, 10 s, replug,
   wait 5 minutes.
4. **The renewal call**, perhaps twice a year: only they can do the sign-in.
   They need the noVNC link, the VNC password and the account's login with
   its two-factor code. **You never ask for the CareLink password**: say so,
   so that a phishing attempt later is obvious. Expect a red "without
   HTTPS" banner (harmless: VncAuth needs no secure context), a grey
   screen, and the browser **vanishing** on success.

Leave the VNC password written down; note the router model; one contact
route, always the same.

## Remote support

Use Raspberry Pi Connect's shell (a Raspberry Pi ID with two-factor on).
Never port-forward SSH, and never put remote access in front of 8081 or
6080.

```bash
systemctl is-active carelink2-proxy
curl -s localhost:8081/carelink/nohistory | head -c 300
sudo journalctl -u carelink2-proxy --since -1h | tail -20
ss -tlnp | grep -E ':6080|:5900'          # must print nothing
sudo ls -l /var/lib/carelink/             # token mtime advancing = refresh chain alive
```

### Reading a fault

The bottom line of the display (the household reads it out) and the
proxy's page, `http://<pi>.local:8081/`, say which link broke:

| Display says | Where it broke | Do |
|---|---|---|
| *No sensor data since …* | sensor, pump or phone not uploading | nothing; it clears itself |
| *No new reading for …* | all answers, reading unchanged 20 min: the phone app, or a stuck proxy | phone fine? restart the proxy |
| *Proxy has no data* | the Pi's internet, a CareLink outage or error (page: *Logged in, but no data*) | the proxy retries every minute; `ping clcloud.minimed.eu` |
| *CareLink login needed* | token refused (page: *Valid token required*) | the proxy retries (1 min, doubling to 30); *refused the token refresh* means a renewal; most often the account signed in elsewhere |
| *No link to proxy* | display on WiFi but cannot reach the Pi: Pi down, mDNS, or a network keeping clients apart | check the WiFi name on the display letter by letter first |
| *No WiFi* | joins no network | WiFi name, 2.4 GHz |
| *Weak WiFi*, *Update failed - see Network* | signal under -67 dBm, polls cut off by the watchdog | move the display; the *Debug* screen |

| Other symptom | Cause |
|---|---|
| Display frozen on the version splash | power adapter too weak for the WiFi inrush |
| Proxy not found, Pi up | avahi renamed the Pi `…-2.local`; the name check fixes it within 2 min (`journalctl -u carelink-mdns-name`) |
| Pi on WiFi dropped off and came back | WiFi watchdog (`journalctl -u carelink-wifi-watchdog`); daily drops at fixed times: fix the router's 2.4 GHz channel |
| At home but on `carelink-travel` | household WiFi does not reach the proxy; it retries hourly |
| No data since a date, all healthy | ask first: new phone, new password, new sensor |

**Debug screens** (short press on *Device & Network*): *DEBUG SINCE RESET*
shows the WiFi slots, the MAC, polls started/with data, watchdog cut-offs,
brownout/crash resets, awake average/longest and battery mV; a second press
shows *LAST POLLS* (time, network, result, the last 8). Counters live in
RAM. Brownouts above 0 with a charged battery point at an aged battery or
a weak adapter. A short press on *Glucose* shows the last 10 alarms.

### Do not, remotely

- Start the display chain and leave it; run `renew.sh` unattended (it
  listens for its full 15 minutes).
- Change the proxy address on a display you cannot reach.
- Reboot the Pi at night.

**Monthly**: token mtime advancing, `systemctl --failed` empty, disk not
full, `/var/log/unattended-upgrades/` shows runs, `journalctl --list-boots`
has no surprises.

## Security

The design rests on one boundary: **the household network is trusted,
nothing outside it is.**

| Port | What | Reachable | When |
|---|---|---|---|
| 22 | SSH, key only | LAN | always |
| 8081 | proxy data, status page, `/display` | LAN, **no authentication** | always |
| 5900 | x11vnc | loopback only | during a renewal |
| 6080 | noVNC | LAN | during a renewal |
| 80 | setup page | setup hotspot only, everything else dropped | 5 min after a boot without network |

`carelink-travel` gives its clients DHCP, mDNS and 8081, nothing else. The
proxy hands its password to the LAN (`/carelink/fallback`), which adds
nothing: the LAN reaches 8081 directly.

**Rules**: display units never enabled at boot; 6080, 5900 and 8081 never
forwarded; one VNC password per household; one care-partner account per
set; key-only SSH; the household types the CareLink password, never you.

**The token** (`root:root 0600`) sits on an unencrypted card: disk
encryption would stop unattended reboots. A lost Pi is answered by revoking
the care-partner access, not by trusting the file mode.

**Known gaps**, accepted for a trusted home network:

| Gap | Fix if ever needed |
|---|---|
| The proxy serves the data to the whole LAN without a login | `ufw`: 8081 from the display only |
| No `Host` header check: a malicious page in a browser in the house can read the data by DNS rebinding | answer only IP addresses, `localhost` and the Pi's own names; roll out by logging first (a display set up with an alias name would break). Parked |
| A token may be POSTed while one is wanted (same origin, 16 KB cap) | a per-device secret |
| The renewal screen is plain VNC (8-byte DES) over the LAN, a full desktop, for 15 minutes | TLS on websockify; a kiosk browser |
| geckodriver downloaded without a checksum | pin a SHA-256 |
| selenium-wire unmaintained; it is required for the login ([lessons](lessons.md)) | Selenium BiDi network interception |
| `systemctl start novnc` is passwordless for the admin user | inherent to on-demand renewal |
| The display's NVS holds the WiFi password, readable over USB | wipe a display before it leaves a house |

### Decommissioning

Have the patient remove the care partner; delete the account or change its
password (that kills the tokens). Shred the SD card: never reuse a card for
another patient. Wipe the display on the device.
