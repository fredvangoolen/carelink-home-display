# CareLink proxy appliance

Turns a stock Raspberry Pi into the gateway: the proxy, a way to renew its
CareLink token without SSH skills, and the hotspots for travel. Staging and
support: [docs/runbook.md](../docs/runbook.md).

## Install

```bash
git clone <this repo> && cd carelink-home-display
./appliance/provision.sh
```

Idempotent: re-running is the upgrade, and it keeps an installed token.
It also sets up automatic security updates (Debian security and the
Raspberry Pi archive, which carries the kernel; a needed reboot happens at
14:00, never overnight) and keeps the journal on disk (50 MB).

| Switch | Effect |
|---|---|
| `STAY_HOME=1` | none of the radio features (setup hotspot, WiFi watchdog, travel hotspot), for a Pi that never moves; skips them, does not remove earlier ones |
| `TRAVEL_AP=0` | no travel hotspot only |
| `REBOOT_TIME=HH:MM` | moves the update reboot (e.g. `02:00` on a Pi that is also the house DNS server); give it on every run |
| `HISTORY=1` | the history store, below; `HISTORY_AGE_RECIPIENT=age1...` on the first run |

Left to a human, deliberately (neither should pass through a script or a
log):

```bash
x11vnc -storepasswd ~/.vnc/passwd          # unique per household
sudo systemctl enable --now carelink2-proxy.service
```

## Security model

**Private networks only**: the proxy on 8081 has no login and no
encryption ([docs/public-site.md](../docs/public-site.md) for anything
else). The renewal design is one claim: **nothing listens unless a renewal
is in progress, and then exactly one port is exposed.**

- None of the four display units (`xvfb`, `openbox-session`, `x11vnc`,
  `novnc`) is enabled at boot; `renew.sh` starts them and its `EXIT` trap
  stops them on every path.
- `x11vnc` runs with `-localhost`; `websockify` (6080) is the only
  LAN-facing process.
- The token is `/var/lib/carelink/logindata.json`, `root:root 0600`; the
  renewal runs in a `mktemp` directory shredded afterwards.

Check: `ss -tlnp | grep -E ':6080|:5900'` prints nothing when idle;
mid-renewal 5900 must be on `127.0.0.1` only.

## Renewing a token

Needed only when the refresh chain breaks (the Pi offline for about a week,
or the account signed in elsewhere). The status page (`http://<pi>:8081/`)
says which case:

- *Logged in, but no data from CareLink*: the Pi cannot reach CareLink. No
  renewal; it retries every minute.
- *Valid token required*: CareLink refused. The proxy retries (1 minute,
  doubling to 30); *refused the token refresh* means only a renewal helps.

```bash
/opt/carelink-renewal/renew.sh
```

It prints the link for whoever signs in, waits up to 15 minutes
(`DEADLINE_S`), validates and installs the token, restarts the proxy and
tears everything down. Expected, and not faults: a red "Running without
HTTPS" banner (VncAuth uses no secure-context API; a self-signed
certificate would be worse), a grey screen first, and the browser
vanishing on success (the login script catches the redirect to
`com.medtronic.carepartner:/sso?code=…` and closes it).

## Setup hotspot

A Pi that boots with **no network** (no link, no known WiFi for 90 s)
raises `<hostname>-setup` (WPA2, per-Pi password in
`/etc/carelink/setup-ap.psk`) for **5 minutes**: one page to pick a WiFi
and give its password (`http://10.42.0.1`, captive). While up, SSH, 8081,
6080 and 5900 are dropped on that interface and nothing is forwarded
(nftables `carelink_setup_ap`). A Pi with a network never broadcasts it.

The label is made on the staging laptop (`qrencode`, or `segno` via `uv`),
so the Pi keeps no image of the password:
`appliance/make-label.sh admin@carelink-<name>.local` (`--text` also prints
it). Test: `sudo FORCE=1 /opt/carelink-setup-ap/carelink-setup-ap.sh`;
log: `journalctl -u carelink-setup-ap -b`.

## WiFi watchdog

NetworkManager on a headless Pi takes a disconnect during the WPA key
exchange for a wrong password and stops trying that network for good (one
Pi sat offline 10 hours over it). `carelink-wifi-watchdog.timer` checks
every 2 minutes: no Ethernet, `wlan0` disconnected, no setup hotspot, a
saved network: bring it up by hand. From the second failure in a row it
switches the radio off and on first: a router changing channel once left
the chip failing every handshake until then. Log:
`journalctl -u carelink-wifi-watchdog`. Test on a cabled Pi:
`sudo IGNORE_ETHERNET=1 /opt/carelink-wifi-watchdog/carelink-wifi-watchdog.sh`.

## Own name on the network

After a WiFi drop avahi may decide the name is taken and rename the Pi
`carelink-01-2.local`, for good; the display then cannot find it.
`carelink-mdns-name.timer` (every 2 minutes, on every Pi) compares avahi's
name with `hostname` and restarts avahi when they differ. A restart every
2 minutes means a second machine really has the name.

## Travel hotspot (`carelink-travel`)

The display's plan B ([docs/travel.md](../docs/travel.md)): a WPA2 hotspot
at 10.43.0.1, always up next to the Pi's own connection. Its clients get
DHCP, mDNS and 8081, nothing else (nftables `carelink_travel_ap`; DNS is
dropped, or the setup hotspot's captive rule would answer it). The password
is made once per Pi (`/etc/carelink/travel-ap.psk`) and served to the
household LAN at `GET /carelink/fallback`, from which the display learns
it.

The Pi 4's radio runs one client and one access point **on one channel**,
and the display is 2.4 GHz only. So `carelink-travel-ap.sh` (at boot, every
minute, and from a NetworkManager dispatcher hook on every WiFi change):

- moves the Pi's WiFi to 2.4 GHz by tying its profile to the strongest
  2.4 GHz radio of that network (band alone does not hold against band
  steering); no 2.4 GHz radio, no hotspot, a retry hourly;
- drops that tie whenever the Pi has no network, so a replaced router
  cannot strand it;
- runs on the Pi's channel, or channel 1 on Ethernet;
- stands aside while the setup hotspot runs.

Log: `journalctl -u carelink-travel-ap`.

## History store (optional)

`HISTORY=1` keeps every CareLink answer in SQLite under
`/var/lib/carelink/history` (root only, never served) and writes an
`age`-encrypted copy every night for another machine to fetch:
[docs/data-store.md](../docs/data-store.md).

## Login dependencies

The CareLink login redirects to a custom app scheme Firefox cannot open,
so the code exists only in a 302 the browser never follows: selenium-wire
intercepts it below the browser. It is unmaintained since 2023; replacing
it means replacing the interception (Selenium BiDi), not the driver. Its
pins in `provision.sh`, each needed on Python 3.13: `setuptools<81`
(`pkg_resources`), `pyOpenSSL==24.0.0` (`X509.get_extension()`),
`selenium==4.35.0`. Selenium Manager has no aarch64 build, so geckodriver
is installed by hand and `renew_login.py` names both binaries.
The login process lingers after success (a non-daemon proxy thread), so
`renew.sh` waits on the token file; and a stale `logindata.json` in the
working directory makes the login do nothing, hence the fresh `mktemp`.

## Files

| | |
|---|---|
| `provision.sh` | the installer |
| `renew.sh`, `renew_login.py` | one renewal, torn down on every exit |
| `make-label.sh` | the setup hotspot's label, on the laptop |
| `setup-ap/`, `wifi-watchdog/`, `mdns-name/`, `travel-ap/` | the four network helpers |
| `systemd/` | their units, the four display units, the history backup |
