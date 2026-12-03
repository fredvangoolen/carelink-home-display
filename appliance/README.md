# CareLink proxy appliance

Turns a Raspberry Pi into a CareLink proxy that a household can keep running
themselves. The hard part is not serving the data — it is what happens when
the CareLink session finally expires, because recovering it needs a browser,
a login and a CAPTCHA, and the household has no browser on the Pi and no
business using a terminal.

So the Pi grows a browser only when it needs one. A virtual display, a window
manager and Firefox are started on demand, shared read-write over noVNC, and
torn down the moment a token has been captured. A household member opens a
link, sees the real CareLink login page, solves the CAPTCHA, and the browser
disappears when it worked.

## Security model

**For private networks only.** Everything below assumes the Pi sits on a
network you trust, such as a household's: the proxy on 8081 has no login and
no encryption, and anyone on that network can read the patient's data. Do
not put this setup on a school, office or other public network; see
[docs/public-site.md](../docs/public-site.md).

The whole design is one claim: **nothing is listening unless a renewal is
actually in progress, and when it is, exactly one port is exposed.**

- `x11vnc` runs with `-localhost`, so it refuses anything but loopback.
  `websockify` is the only LAN-facing process. One point of exposure, not two.
- None of the four display units is enabled at boot. `renew.sh` starts them
  and its `EXIT` trap stops them, including when it fails or is interrupted.
- The token lives at `/var/lib/carelink/logindata.json`, `root:root 0600`.
  The renewal runs in a fresh `mktemp` directory that is shredded afterwards.
- `provision.sh` never generates, stores or prints the VNC password.

Verify the claim at any time:

```bash
ss -tlnp | grep -E ':6080|:5900'
```

Idle that prints nothing. Mid-renewal it must show **5900 on `127.0.0.1` only**
and 6080 on `0.0.0.0`. If 5900 shows `0.0.0.0`, `-localhost` did not take and
there are two exposed services instead of one.

Keep it LAN-only: do not forward 6080 or 5900 on the household router, and do
not put remote access in front of *this* service. It belongs in the same trust
boundary as the original CareLink login.

## Install

```bash
git clone <this repo> && cd carelink-home-display
./appliance/provision.sh
```

Idempotent — re-running is how you upgrade, and it converges an existing box
without touching an installed token.

It keeps the **system log on disk** (capped at 50 MB): Raspberry Pi OS keeps
it in RAM only, which loses the reason for any unexpected reboot.

It also turns on **automatic security updates** (`unattended-upgrades`):
Debian security plus the Raspberry Pi archive, which carries the kernel and
firmware and is not in Debian's defaults. When an update needs a reboot, the
box reboots at **14:00**, never overnight, when the monitor matters most. The
display misses about two minutes. Check what it did with
`journalctl -u unattended-upgrades` or `/var/log/unattended-upgrades/`.

Two steps are deliberately left to a human:

```bash
x11vnc -storepasswd ~/.vnc/passwd          # unique per household
sudo systemctl enable --now carelink2-proxy.service
```

`provision.sh` creates `~/.vnc` (mode 0700) for it; `x11vnc -storepasswd`
will not, and fails with `No such file or directory` without it. On a box
provisioned before that, run `mkdir -p -m 700 ~/.vnc` first.

The password is not automated because it should never pass through a script,
a log or a transcript. VNC auth truncates to 8 characters, so anything longer
is decoration; that is tolerable only because of how little is exposed and for
how short a time.

## Fallback setup hotspot

A proxy taken somewhere with WiFi only - a holiday house, a household with
no free router port - has no way to be told the WiFi password. So when the
Pi boots with **no network at all** (no Ethernet link and no known WiFi for
90 seconds), it raises a WPA2 hotspot, `<hostname>-setup`, for **5 minutes**.
A phone that scans the label joins it and is taken to one page: pick a
network, give its password, Connect. The Pi joins, keeps the network for next
time, and the hotspot closes. A Pi that has a network never broadcasts it.

It is a door through the trusted-LAN boundary, so it is kept small:

- only when there is no network, and only for 5 minutes per boot;
- a password unique to each Pi, made once by `provision.sh` and kept in
  `/etc/carelink/setup-ap.psk` (root, 0600) across re-runs;
- while it is up, hotspot clients reach the setup page and nothing else:
  SSH, 8081, 6080 and 5900 are dropped on that interface and nothing is
  forwarded (nftables table `carelink_setup_ap`, removed with the hotspot);
- the page takes a WiFi name and password and does nothing else.

**The label** is made on the staging laptop, not on the Pi, which then needs
no QR tool and keeps no image of the password:

```bash
appliance/make-label.sh admin@carelink-<name>.local     # --text also prints the password
```

It writes `carelink-<name>-setup-ap-label.png` (a WiFi QR code, via
`qrencode` or `segno` through `uv`). Print it, stick it on the Pi, delete the
file.

To test without unplugging anything:
`sudo FORCE=1 /opt/carelink-setup-ap/carelink-setup-ap.sh` raises it for 5
minutes even with a network present. The service is `carelink-setup-ap`;
`journalctl -u carelink-setup-ap -b` says what it did at boot.

## WiFi watchdog

NetworkManager on a headless Pi treats a disconnect during the WPA key
exchange as a wrong password, asks for a new one, finds nobody to ask, and
stops connecting to that network for good. One router hiccup is enough:
carelink-01 sat offline for 10 hours after its router steered it to a radio
whose WPA2/WPA3 announcement did not match its key exchange
(`IE in 3/4 msg does not match`, then `no secrets: No agents were available`).

`carelink-wifi-watchdog.timer` checks every 2 minutes. With no Ethernet link,
`wlan0` disconnected, no setup hotspot up and a saved WiFi network, it brings
the saved networks up by hand, most recently used first. It does nothing on
Ethernet. `journalctl -u carelink-wifi-watchdog` lists every reconnect, which
also shows a flaky router.

Retrying is not always enough. A router that changes its 2.4 GHz channel
(one did so every 6 hours) can leave the Pi's WiFi chip failing every WPA
handshake (`4-Way Handshake failed - pre-shared key may be incorrect`), with
the right password, until the radio is switched off and on: the radio is
shared with the travel hotspot and works on one channel at a time. So from
the second failed run in a row the watchdog cycles the radio before trying
again (`failed N time(s) in a row; switching the radio off and on first` in
the journal). The count lives in `/run/carelink-wifi-watchdog.fails` and
starts over at a reboot or a successful connection. Test it on a Pi that is on the cable with
`sudo IGNORE_ETHERNET=1 /opt/carelink-wifi-watchdog/carelink-wifi-watchdog.sh`.

## Own name on the network

The display finds the proxy by its mDNS name, `carelink-01.local`. When
avahi decides another machine already has that name, it renames the Pi to
`carelink-01-2.local` and never changes back, so the display can no longer
find the proxy. This happened on 2026-11-18 to a Pi on WiFi only: the router
dropped its WiFi for two minutes, and during the reconnect avahi reported a
"Host name conflict". Most likely it heard its own announcement come back,
because no other machine had the name. Restarting avahi brought the name
back.

`carelink-mdns-name.timer` checks every 2 minutes. It asks avahi which name
it uses (over D-Bus), compares it with `hostname`, and restarts avahi when
they differ. It never touches the radio, so a `STAY_HOME=1` Pi has it too.
`journalctl -u carelink-mdns-name` lists every restart. If the restart line
comes back every 2 minutes, a second machine really does use the name;
rename one of the two. To test it, rename the Pi by hand and wait 2 minutes:
`sudo busctl call org.freedesktop.Avahi / org.freedesktop.Avahi.Server SetHostName s carelink-01-2`.

## Display fallback hotspot (carelink-travel)

The display normally reaches the proxy over the household network (plan A).
Some networks never let it: a holiday-house router may keep its clients
apart, and the display may simply not know that WiFi. So the Pi also runs a
private WPA2 hotspot, `carelink-travel` at 10.43.0.1, **always**, next to its
own WiFi connection, and the display uses it as plan B: only when plan A does
not reach the proxy, retrying plan A every hour. The display side is in the
Core Ink firmware's README ("Plan B: the Pi's hotspot"); its fallback slot
(slot 2) holds this hotspot's name and password.

The radio makes this possible but narrow. The Pi 4's brcmfmac allows one
station and one access point at once, on **one channel** (`iw list`:
`#{ managed } <= 1, #{ AP } <= 1, #channels <= 1`), and the display is
2.4 GHz only. So `carelink-travel-ap.service` — started at boot as soon as
the setup hotspot has decided it is not needed (measured 2026-11-15: the Pi's
WiFi is up 17 s after boot), then by its timer every minute, and at once
whenever the Pi's WiFi goes down or comes up (a NetworkManager dispatcher
hook, `/etc/NetworkManager/dispatcher.d/90-carelink-travel-ap`). The hook is
there for routers that change channel: without it the hotspot held the old
channel for up to a minute while the Pi tried to rejoin on the new one, and
once that left the WiFi chip failing every handshake (see "WiFi watchdog"):

- moves the Pi's own WiFi to 2.4 GHz if it is on 5 GHz, by tying that
  profile to the strongest 2.4 GHz radio of the same network
  (`802-11-wireless.band bg` plus `802-11-wireless.bssid`). The band alone
  does not hold against a router that steers its clients: carelink-01 was
  moved back to 5 GHz two seconds after joining (2026-11-12). With no
  2.4 GHz radio in sight there is no hotspot, and it looks again once an
  hour;
- drops that tie whenever the Pi's WiFi has no network, so a replaced router
  or a switched-off mesh node cannot keep the Pi offline;
- runs the hotspot on the Pi's WiFi channel, or on channel 1 when the Pi is
  on Ethernet with WiFi unused;
- adds the second interface, `uap0`, which is gone after every reboot;
- stands aside while the setup hotspot runs (one access point only) and
  while the Pi's WiFi has no network or is looking for one.

Measured 2026-11-02 at a holiday house offering the same network on 5 GHz
channel 44 and 2.4 GHz channel 1: pinned to 2.4 GHz the Pi kept its
internet, both ran on channel 1, and the display joined the hotspot in 5 s at
-41 dBm and fetched in 0.1 s.

Its clients reach DHCP, mDNS (the display looks up `<host>.local`) and the
proxy on 8081, and nothing else: no SSH, no DNS, nothing forwarded (nftables
table `carelink_travel_ap`). DNS is dropped because the setup hotspot's
captive-portal rule in `dnsmasq-shared.d` applies to every NetworkManager
"shared" connection and would answer every name with 10.42.0.1 here too.

The password is made once per Pi by `provision.sh`, kept in
`/etc/carelink/travel-ap.psk` (root, 0600) and never changed by a re-run.

**Nobody has to give it to the display.** The proxy serves the hotspot's
name and password at `GET /carelink/fallback`, read from that file on every
request (404 when there is no file, as on a Pi set up with `STAY_HOME=1`). The display asks over
the household network after a cold boot and then once a day, and stores the
answer in its fallback slot. So setting up a new display is: home WiFi and
proxy address on its setup page, and plan B arrives with the first good
fetch. A re-provisioned Pi's new password reaches the display the same way,
at home, rather than failing on a trip. The household LAN is already the
trust boundary for everything on 8081, and the hotspot reaches only 8081
itself, so this exposes nothing new. A profile made
by hand before this existed keeps its password. `TRAVEL_AP=0 ./provision.sh`
leaves the whole thing out. `STAY_HOME=1 ./provision.sh` goes further, for a Pi
that never leaves the house (say, one that is also the house DNS server): it
installs the same proxy and renewal path but none of the three radio features
- no setup hotspot, no WiFi watchdog, no display fallback hotspot. It skips
them; it does not remove ones an earlier run installed. Such a Pi usually
also wants `REBOOT_TIME=02:00`: security updates that need a reboot happen
at 14:00 by default, because overnight is when the monitor matters most,
but on the house DNS server a reboot by day takes the household's internet
with it. Give it on every run, or the next run sets 14:00 again.
`journalctl -u carelink-travel-ap` shows every change it made.

## History store (optional)

`HISTORY=1 HISTORY_AGE_RECIPIENT=age1... ./provision.sh` makes the proxy keep
every CareLink answer in two SQLite files under `/var/lib/carelink/history`
(root only), for later analysis, and writes an `age`-encrypted copy every
night to `/var/lib/carelink-backup` for a backup machine to fetch. Off by
default; meant for the home Pi that never travels. The public key is
required on the first run (the private key stays on the family's computer),
so there is never a history without its encrypted backup. A re-run without
`HISTORY=1` leaves an existing store running. Nothing of it is served on the
network. Setup, reading a backup and turning it off:
[docs/data-store.md](../docs/data-store.md).

## Renewing a token

First make sure one is needed: the proxy's status page (`http://<pi>:8081/`)
says which case it is, with the time the data stopped on the line below.

- *Logged in, but no data from CareLink*: the Pi cannot reach CareLink, for
  example after a power cut that took the router down too. No renewal; the
  proxy retries every minute and picks up as soon as the network is back.
- *Valid token required*: CareLink answered and refused. The proxy still
  retries the stored token by itself, after 1 minute, then doubling up to
  every 30 minutes, but if the line below says *refused the token refresh*
  the session is over and only a renewal brings it back. Most often the
  same account was signed in on another device (see "One account carries
  one live session" below).

```bash
/opt/carelink-renewal/renew.sh
```

It prints the URL to hand to whoever is doing the login, waits up to 15
minutes (`DEADLINE_S`), validates the result, installs it and restarts the
proxy. Tell them three things, because all three look like faults and are not:

- a red **"Running without HTTPS"** banner is expected here (see below)
- the screen is **grey** until the browser appears
- the browser window **vanishes** when the login succeeds

That last one is the redirect: CareLink sends the browser to
`com.medtronic.carepartner:/sso?code=…`, the login script lifts the code out
of it and closes the browser immediately.

This is a rare path. The proxy refreshes the token on every poll and rotates
it as it goes, so a browser login is only needed once that chain breaks — the
Pi offline for more than about a week, or a server-side invalidation.

## Things that are not obvious

**The HTTPS warning does not apply.** noVNC prints it whenever the page is not
a secure context, without checking whether anything you use needs one. What
needs one is `ra2.js`/`aes.js`/`rsa.js` — the RSA-AES security types, which
call `crypto.subtle`. `x11vnc -rfbauth` offers **only** security type 2
(VncAuth/DES), noVNC's DES is pure JavaScript, and the only crypto on that
path is `crypto.getRandomValues`, which is *not* restricted to secure
contexts. noVNC also never calls `navigator.clipboard`. Serving this over a
self-signed certificate would replace a banner inside the page with a
full-page certificate interstitial shown to a non-technical person — strictly
worse. Explain it instead of hiding it.

**`selenium-wire` cannot simply be dropped.** The EU OAuth config sets
`redirect_uri = com.medtronic.carepartner:/sso`, a custom Android app scheme.
Firefox cannot navigate there, so the authorization code exists only inside a
302 the browser never follows, and no amount of `driver.current_url` polling
will find it. It has to be intercepted *below* the browser. That matters
because selenium-wire has been unmaintained since 2023 and is the main
dependability risk here; replacing it means replacing the interception (e.g.
Selenium BiDi network events), not just the driver.

**Three version pins are load-bearing**, each failing somewhere different on
Python 3.13: `setuptools<81` (newer drops `pkg_resources`, which
selenium-wire's bundled mitmproxy imports), `pyOpenSSL==24.0.0` (26 removed
`X509.get_extension()`, called when it mints its CA), `selenium==4.35.0`.

**Selenium Manager has no `linux/aarch64` build.** It raises
`Unsupported platform/architecture combination` before it even looks at PATH,
so geckodriver is installed by hand and `renew_login.py` names both binaries
explicitly. Pre-installing is right for an appliance anyway — no download at
the moment someone is waiting to log in.

**The login script does not exit when it succeeds.** selenium-wire's proxy
thread is non-daemon, so the process lingers holding a mitm proxy open.
`renew.sh` therefore waits on the *token file*, not on the process, and reaps
it either way.

**A stale `logindata.json` in the working directory makes it do nothing.** It
prints "token data file already exists" and exits — no renewal, no error, no
clue. `renew.sh` uses a fresh `mktemp` directory so that cannot happen.

**One account carries one live session.** A fresh browser login with a
care-partner account invalidates every other machine holding a session for
that account, so never renew on a spare while a live set is running. Move
the token instead. (The patient's own account has been seen to work in the
proxy alongside the patient's phone app; a dedicated care-partner account
is still the rule, for security - see the runbook, staging step 5.)

The trap is that it does not look that way. Checked minutes after a login,
the old machine still serves data and the sessions appear to coexist - it is
simply running on an access token that has not expired yet. Hours later its
first `_do_refresh()` fails with `ERROR: failed to refresh token` and every
display goes blank at once. Observed exactly that, ten hours apart, on
2026-09-27. The proof that a move worked is the first successful REFRESH in
the journal, not the first successful fetch.

## Files

| | |
|---|---|
| `provision.sh` | idempotent installer |
| `renew.sh` | one renewal, start to finish, with teardown on every exit path |
| `renew_login.py` | runs the project login script on a board where Selenium cannot find its own binaries |
| `systemd/*.service` | the four display units, templated |

## Not done yet

`renew.sh` is triggered over SSH. The natural next step is the proxy's own
status page: it already detects the dead token (`STATUS_NEED_TKN`), already
serves a recovery form, and already waits on a flag that `save_params()`
clears — so a "renew now" button there is a small change, not a feature.
That page is also the right place to tell the household what to expect,
rather than suppressing the HTTPS banner.
