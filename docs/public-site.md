# Several patients on one Pi, on a public network (design, not built)

Status: **designed 2026-11-29, not implemented.** Build it when a school (or
another public place) actually asks for it. Nothing below exists in the code
yet; where this document says "today" it means the home setup as built.

The home setup assumes a trusted household network: the proxy speaks plain
HTTP on port 8081, has no login, and serves one patient. A school network
breaks every one of those assumptions. This document collects the design for
a provisioning choice, `SITE=public`, that puts one Pi in a school and serves
the displays of several patients there.

## Decisions taken

- **Hardware: Raspberry Pi 4, 2 GB.** The 1 GB model is discontinued and the
  price difference is small. Measured on a delivered set's Pi (2 GB, Debian 13,
  64-bit) on 2026-11-29: about 245 MB in use in normal running, the proxy
  itself about 36 MB; a token renewal (Firefox in Xvfb, x11vnc, noVNC,
  selenium-wire) peaks at about 880 MB on top (available memory fell from
  about 1600 to 920 MB). An extra proxy per patient adds about 36 MB, and
  renewals run one at a time, so 2 GB is ample for several patients.
- **Displays reach the Pi only over its own hotspot, `carelink-travel`.** The
  Pi is the only device on the school network, with nothing listening there.
  This gives WiFi-level encryption (WPA2, a key per Pi) and access control
  without TLS on the displays, and needs no firmware change.
- **One proxy process per patient**, each on its own port. The proxy already
  handles one account per process; running several is the smallest change.
- **The display gets the hotspot password from an administrator**, pasted
  into its setup page (below). It cannot learn it from the proxy in this
  setup.

## Why the home setup is not fit for a school network

| Exposure today | On a school network |
|---|---|
| Glucose data over plain HTTP on 8081 | readable by anyone who can sniff the network; health data of a minor |
| No login on the proxy | anyone on the network reads `/carelink` (the full record), `nohistory` and `/display` |
| `/carelink/fallback` | hands out the hotspot password to anyone |
| Token upload page (only while a token is wanted, same origin only) | in that window any device can post its own CareLink token, and the displays then show somebody else's glucose with nothing on screen to say so |
| No `Host` header check (DNS rebinding, parked in [runbook.md](runbook.md)) | a malicious web page in any browser on the network can read the record through that browser |
| mDNS advertises `carelink-<name>.local` | the Pi announces itself to the whole school |

TLS between displays and proxy, with a pinned certificate and a token per
display, was considered and set aside: a TLS handshake on every wake costs
the ESP32 about 1-2 s of CPU and 40-50 KB of heap, so noticeably more battery
per poll; browsers on caregivers' devices would warn about the self-signed
certificate; and school WiFi is often 802.1X (WPA2-Enterprise), behind a
captive portal or with client isolation, none of which the firmware handles.
Revisit only if the displays must use the school WiFi itself (for example
because the hotspot does not reach them; see "Range" below).

## The home setup with plan B in a school: what is still at risk

A tempting shortcut is to take a home set as it is, put the Pi on the
school network and let the displays use plan B. The displays' side is then
fine: their traffic to the Pi goes over `carelink-travel`, encrypted with
WPA2 under a key only the Pi and the displays know. The risk is the **Pi's
other side**: in the home setup, everything that listens on the Pi listens
on the school network too.

| Risk | What can happen | Severity |
|---|---|---|
| Proxy on 8081, no login, no encryption | anyone on the school network reads `/carelink` (the full record), `nohistory` and `/display`; with a WiFi uplink the traffic can be sniffed as well | **high**: health data of a minor, open to hundreds of devices |
| `/carelink/fallback` | hands anyone the hotspot password; with it they join `carelink-travel` too, and plan B protects nothing any more | **high**: undoes the one protection plan B gives |
| Token upload while a token is wanted | after an expiry, any device can post its own CareLink token; the displays then show somebody else's glucose with nothing to say so | **high while the window is open**: wrong values, not only leaked ones |
| No `Host` check (DNS rebinding) | a malicious web page in any browser on the network reads the record through that browser | medium |
| noVNC during a renewal | for up to 15 minutes the VNC page is reachable from the whole school network, behind an 8-character VNC password | medium, short window |
| Setup hotspot after a boot without a network | for 5 minutes, whoever reads the label on the Pi can move it onto their own WiFi; a label is far more readable in a school than in a home | medium, if the label is visible |
| mDNS | the Pi announces itself as `carelink-<name>.local` | low, but makes the rest easier to find |
| SSH | key only, no passwords | low |

Practical problems on top:

- School WiFi is often 802.1X (WPA2-Enterprise) or behind a captive portal;
  the Pi's setup page handles neither, so it takes a cable or the school
  IT's help.
- School IT may see an unknown device serving a web page and block it -
  rightly - and the displays stop.
- With health data open on the school network, the school (and whoever
  placed the set) carries the consequences of a leak under the GDPR, even if
  nobody ever looks.

**The minimum if it ever has to be done this way**: one nftables rule that
drops 8081, 6080 and 5353 on every interface except the hotspot (this alone
closes the proxy, `/carelink/fallback` and the token upload), no label on
the Pi or one out of sight, renewals over the hotspot (the travel hotspot's
firewall must then let 6080 through during a renewal), and a cable uplink.
That is the core of `SITE=public` below, for one patient. The rest of the
design (endpoints off, the `Host` check, several proxies) protects against
somebody who gets onto the hotspot after all.

In short: the home setup with plan B in a school protects the radio link
between display and Pi, and leaves the Pi itself open to the school
network. Do not deploy it without at least that rule.

## The setup

```
school network ── (cable) ── Pi ── WPA2 hotspot carelink-travel ── displays
     only outbound HTTPS to CareLink        a key per Pi; proxies and nothing else
```

### How it is provisioned

```bash
SITE=public PATIENTS="sam alex" REBOOT_TIME=02:00 ./provision.sh
```

- `SITE=home` (the default) is today's setup, unchanged.
- `PATIENTS` names the patients (neutral short names, no real names needed).
  Re-running stays the upgrade path; a longer list adds a patient.
- **Ports are stable.** The mapping lives in `/etc/carelink/patients`
  (`name port`); a new patient gets the next free port from 8081 up, and an
  existing one keeps theirs. Removing a name never shifts the others, so no
  display breaks.
- A patient no longer listed has their proxy stopped and disabled; the token
  stays until someone removes it deliberately.
- At the end it prints the patients and their ports, and where the hotspot
  password is (never the password itself).

### What `SITE=public` sets up

| Part | `SITE=home` (today) | `SITE=public` |
|---|---|---|
| Proxies | one, `carelink2-proxy.service` | one per patient, `carelink2-proxy@<name>.service`; token in `/var/lib/carelink/<name>/logindata.json` |
| Uplink | WiFi or cable | **cable** expected; the hotspot then picks its own channel (`IDLE_CHANNEL`) and the school network needs no 2.4 GHz |
| Displays reach the proxy | over the household WiFi, plan B as backup | **over `carelink-travel` only** |
| Firewall, uplink side | open | **closed**: only replies to the Pi's own outbound traffic (and SSH, see the choices below) |
| mDNS | advertised on every interface | limited to the hotspot (`allow-interfaces=uap0` in avahi), or off; displays use `10.43.0.1` |
| `/carelink` (full record), `/carelink/fallback` | served | **off**; displays only need `nohistory`, `trend` and `trend12h` |
| Token upload page | while a token is wanted | **off**; a token arrives only through `renew.sh` on the Pi |
| `Host` header check | parked | **on**: only `10.43.0.1`, `localhost` and the Pi's own name |
| `/display` page | on | off (nobody on the hotspot has a browser) |
| Setup hotspot | on | off: it is a door through the boundary, and a cable makes it unnecessary |
| WiFi watchdog | on | only if the uplink is WiFi |
| Reboot for updates | 14:00 | default 02:00, outside school hours |

### Changes per file

- `proxy/carelink_client2_proxy.py`
  - `--port N` (today `PORT = 8081` is fixed).
  - `--public`: no `/carelink`, no `/carelink/fallback`, no `/display`, no
    token POST; refuse any `Host` that is not an IP address, `localhost` or
    the Pi's own name (the rule already worked out in the runbook's loophole
    table). Without the flag the proxy behaves exactly as today.
- `proxy/systemd/carelink2-proxy@.service` (new template):
  `-t /var/lib/carelink/%i/logindata.json --port <from /etc/carelink/patients> --public`.
  The port can be passed through an `EnvironmentFile` per instance written by
  `provision.sh`.
- `appliance/travel-ap/carelink-travel-ap.sh`: its nftables table
  `carelink_travel_ap` accepts only TCP 8081 on `uap0` today. It must accept
  the ports in `/etc/carelink/patients`, plus 6080 while a renewal runs (if
  renewals are done over the hotspot, see the choices below).
- New nftables table `carelink_public`, loaded at boot (a small unit or an
  include in `/etc/nftables.conf`): on every interface except `lo` and `uap0`,
  accept established/related traffic and drop the rest (SSH per the choices
  below). The bind address stays `0.0.0.0`; the firewall is the guarantee,
  because `10.43.0.1` only exists once the hotspot is up.
- `appliance/renew.sh`: `renew.sh <name>` sets `TOKEN_FILE` and
  `PROXY_SERVICE=carelink2-proxy@<name>.service` itself; both are already
  read from the environment, so this is a thin wrapper.
- `appliance/provision.sh`: the `SITE` and `PATIENTS` switches, the port
  registry, the per-patient units, avahi limited to the hotspot, the setup
  hotspot skipped, the 02:00 default. Install paths stay as they are, so a
  Pi can be re-provisioned either way.
- **Firmware: no change.** 0.11 does everything needed.
- Docs when built: this file becomes the description of a feature;
  [travel.md](travel.md) (plan B as the only route), `appliance/README.md`
  (security model in public mode), [runbook.md](runbook.md), [testing.md](testing.md),
  and a one-page summary for the school's IT and data protection officer.

### Setting up a display

The display cannot learn the hotspot password here: learning goes through
`/carelink/fallback` over the household network, which public mode switches
off. An administrator enters it once per display, by copy and paste, so
nobody types 24 random characters on a phone:

1. On a laptop, read the password from the Pi:
   `sudo cat /etc/carelink/travel-ap.psk` (at the bench over SSH, or through
   the Raspberry Pi Connect shell).
2. Put the display in setup mode (a new display, or *Device & Network*, hold
   the switch 5 s, *Yes*). Join the display's setup network with the same
   laptop and open its page.
3. Fill in WiFi 1 = `carelink-travel` and paste the password (slot 0 is
   required by the firmware, so the hotspot goes there, not in *Fallback*);
   Proxy = `10.43.0.1`; Port = that patient's port. Leave the patient name
   empty (see "The panel" below).
4. Save. The page tests each network on save, so the hotspot must be up and
   in range.

Check afterwards on the debug page (a short press on *Device & Network*):
*WiFi 1 carelink-travel*; a second press, *LAST POLLS*, shows the polls
succeeding. The proxy then fills nothing into *Fallback* (the endpoint
answers 404), which is correct.

Set aside:

| Way | Why not |
|---|---|
| Learn it at the bench: display on a home WiFi with the Pi briefly serving `/carelink/fallback`, then taken to school | the display carries a household's WiFi password into the school, and tries that network for nothing once an hour |
| `firmware/tools/nvs-slot-edit/` over USB | per display: flash the tool, write, flash the firmware again. Fine for support, too much as the normal route |
| A QR code with the password as text, for a phone to copy | workable, but the password then exists on paper. If used, keep it in the administrator's records; **never stick it on the Pi**, where anyone in the school can read it |

The hotspot password is the key to every patient's data on that Pi: it is
for the administrator, not for teachers. Each display keeps it unencrypted in
its flash (no flash encryption on these boards), so a lost or stolen display
means: a new password on the Pi (delete `/etc/carelink/travel-ap.psk`, re-run
`provision.sh`) and every display set up again.

### Renewing a token

`renew.sh <name>`, one patient at a time. Each patient needs **their own
CareLink care-partner account**: a new sign-in invalidates every other
session on the same account (seen 2026-11-15; [runbook.md](runbook.md),
"dedicated care-partner account"), so two proxies on one account would knock
each other out. Link exactly one patient to each account: the proxy shows the
first patient it finds.

## Choices to confirm when building

Proposed defaults, not yet confirmed:

1. **SSH on the school side: closed.** Remote access only through Raspberry
   Pi Connect (outbound), or on site with a laptop on the hotspot.
2. **Renewals over the hotspot only.** Whoever renews joins `carelink-travel`
   with a laptop, so the noVNC page never shows on the school network. The
   alternative is the school network during the 15-minute renewal window,
   behind the VNC password.
3. **Raspberry Pi Connect: kept**, signed in to an account only the
   administrator controls. Without it and without SSH there is no remote
   access at all.

## Range

The Pi 4's antenna is printed on the board, with no connector, and the
displays' own small antennas are the weak side of the link. In order:

1. **Placement first**: a plastic case (a metal case or an aluminium heatsink
   case shields the antenna), high and in the open, the WiFi country code
   set (BE), so the Pi uses the right transmit limit. Walk around with a
   display and read the *Signal* row on *Device & Network*: about -67 dBm
   or better is good, -75 gives the odd slow fetch, below about -80 regular
   trouble (measured on these boards).
2. **A USB WiFi adapter with an external antenna** as the radio for
   `carelink-travel`. Choose the chipset for access point mode under Linux:
   MediaTek (in-kernel mt76 driver family, e.g. MT7612U, MT7610U, MT7601U);
   many Realtek adapters need out-of-tree drivers and fail as an access
   point. Plug it into a USB 2 port (black) or use a short extension: the
   Pi 4's USB 3 ports radiate noise at 2.4 GHz. A moderate antenna (2-5 dBi)
   helps both directions, since antenna gain works for receiving as well as
   sending, which more transmit power does not. The EU limit at 2.4 GHz is
   100 mW (20 dBm) radiated, antenna included. A second radio also removes
   the one-channel limit of the built-in chip. It needs changes to
   `carelink-travel-ap.sh` (which creates `uap0` as a virtual interface on
   `wlan0`) and to `provision.sh`; not designed in detail yet.
3. A Compute Module on a carrier board with an antenna connector works too,
   but is a different build; not worth it for range alone.

## Beyond the network

- **The token on the Pi** is root-only (0600), but whoever takes the SD card
  can read the patients' CareLink data for up to a week. Place the Pi out of
  reach (a locked cabinet). In an emergency, signing in to the account
  elsewhere invalidates the stolen token.
- **The panel is the most visible leak in a classroom**: glucose, alarms and
  the patient name are readable by anyone passing. Leave the patient name
  empty on the setup page, and think about where each display stands.
- **The journal** keeps proxy logs (no glucose values, but times and
  addresses); persistent as today.
- **Organisation**, for the school's data protection officer, not for this
  project to decide: health data of a minor (a special category under the
  GDPR), the parents' consent, who holds each CareLink account, who can see
  the displays, who renews tokens, who keeps the hotspot password, and what
  happens to the Pi and the displays when a patient leaves (strip the token,
  wipe the displays: the runbook's handover steps).
- **School IT** gets a simple story: one device on a cable, outbound HTTPS to
  CareLink only, nothing listening. If they register devices, the Pi's MAC is
  all they need (the displays never touch their network).

## Not covered, and open

- CareLink with several accounts polling from one address: probably fine,
  not tested.
- The hotspot with WPA3 instead of WPA2: the ESP32 supports WPA3 as a
  client; whether the Pi 4's chip runs it reliably as an access point is
  untested.
- Many displays on one hotspot: the built-in chip's access point mode is
  meant for a handful of clients; how many is untested.
- Travelling: both proxies hand out the same hotspot, but in public mode the
  Pi is meant to stay put. A public Pi taken on a trip has no plan A at all.

## Test plan when built

On a spare Pi, never on pi.hole (it is also the house DNS server):

1. Provision with two patients; both proxies up on their ports, tokens
   installed with `renew.sh <name>`.
2. A display per patient on the hotspot, each on its port; data and
   *LAST POLLS* checked.
3. From a laptop on the uplink side: nothing answers on 8081-808x, 6080,
   5353, 22 (unless choice 1 says otherwise); `nmap` the Pi.
4. From a laptop on the hotspot: `/carelink`, `/carelink/fallback`,
   `/display` and a token POST refused; a request with a foreign `Host`
   refused.
5. Add a third patient: the first two keep their ports. Remove one: the
   others untouched.
6. Reboot: everything back without a hand; the hotspot up, the firewall
   loaded before the proxies answer.
7. Re-provision as `SITE=home`: today's behaviour back.
