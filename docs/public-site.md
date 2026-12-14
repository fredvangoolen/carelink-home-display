# Several patients on one Pi, on a public network (design, not built)

Designed 2026-11-29; build it when a school or another public place asks.
Nothing here exists in the code.

## Why the home setup does not belong there

The home setup trusts the network. On a school network, even with the
displays on plan B (whose radio link is safe: WPA2 under the Pi's key),
everything listening on the Pi listens to the whole school:

| Exposure | Consequence | Severity |
|---|---|---|
| 8081: no login, plain HTTP | anyone reads the full record of a minor | high |
| `/carelink/fallback` | hands out the hotspot password, undoing plan B | high |
| token upload while a token is wanted | someone else's token: the displays show another person's glucose, silently | high, while open |
| no `Host` check | DNS rebinding through any browser on the network | medium |
| noVNC during a renewal | 15 minutes behind an 8-character password | medium |
| setup hotspot after a boot without network | whoever reads the label moves the Pi to their WiFi | medium |
| mDNS | the Pi announces itself | low |

Also: school WiFi is often 802.1X or behind a captive portal (the setup
page handles neither), and school IT may rightly block an unknown server.

**Minimum if a home set must go there anyway**: an nftables rule dropping
8081, 6080 and 5353 on every interface but the hotspot, a cable uplink, the
label out of sight, renewals over the hotspot.

TLS from the displays was set aside: a handshake costs the ESP32 1-2 s and
40-50 KB of heap per wake, browsers would warn about a self-signed
certificate, and 802.1X is not supported. Revisit only if the displays
must use the school WiFi itself.

## The design: `SITE=public`

```
school network ── (cable) ── Pi ── WPA2 hotspot carelink-travel ── displays
   outbound HTTPS to CareLink only      a key per Pi; proxies only
```

```bash
SITE=public PATIENTS="sam alex" REBOOT_TIME=02:00 ./provision.sh
```

- **Hardware**: Pi 4, 2 GB. Measured: ~245 MB in use, ~36 MB per proxy, a
  renewal peaks at ~880 MB more; renewals run one at a time.
- **One proxy per patient**, `carelink2-proxy@<name>.service`, its token in
  `/var/lib/carelink/<name>/`, on a stable port from `/etc/carelink/patients`
  (new patients get the next port from 8081; removing one shifts nobody).
- **Displays use `carelink-travel` only**, proxy `10.43.0.1`.
- **Uplink firewall closed** (table `carelink_public`: established traffic
  only, on every interface but `lo` and `uap0`); mDNS on the hotspot only.
- **Proxy `--public`**: no `/carelink`, `/carelink/fallback`, `/display` or
  token POST; `Host` must be an IP address, `localhost` or the Pi's name.
- No setup hotspot; WiFi watchdog only on a WiFi uplink.
- **Firmware: no change.**

Changes: `proxy/carelink_client2_proxy.py` (`--port`, `--public`), a
template unit, `travel-ap` (accept the patients' ports, 6080 during a
renewal), the `carelink_public` table, `renew.sh <name>` (sets
`TOKEN_FILE` and `PROXY_SERVICE`, both already read from the environment),
`provision.sh` (`SITE`, `PATIENTS`). `SITE=home` stays today's setup, and a
Pi can be re-provisioned either way.

**A display** cannot learn the hotspot password (no `/fallback`). The
administrator reads `/etc/carelink/travel-ap.psk` on the Pi and pastes it on
the display's setup page: WiFi 1 = `carelink-travel`, proxy `10.43.0.1`, the
patient's port, no patient name. That password opens every patient's data:
for the administrator only, never on a label. A lost display means a new
password on the Pi and every display set up again (no flash encryption on
these boards).

**Each patient needs their own care-partner account** (one live session per
account).

## Choices to confirm when building

1. SSH on the school side closed; remote access through Raspberry Pi
   Connect only.
2. Renewals over the hotspot only (a laptop joins `carelink-travel`).
3. Connect kept, on an account only the administrator controls.

## Range

The Pi 4 has a printed antenna; the displays' small antennas are the weak
side. First placement: a plastic case, high, the WiFi country set; walk
round reading *Signal* (-67 dBm good, -75 the odd slow fetch, below -80
trouble). Then a USB adapter with an external antenna as the hotspot radio:
a MediaTek mt76 chipset (MT7612U, MT7610U; many Realtek fail as an access
point), on a USB 2 port (USB 3 radiates at 2.4 GHz), 2-5 dBi. Needs
`carelink-travel-ap.sh` changes; not designed.

## Beyond the network

- The panel shows glucose to anyone passing: leave the patient name empty,
  mind where each display stands.
- The token is root-only on an unencrypted card: put the Pi out of reach.
- For the school's data protection officer: a minor's health data, the
  parents' consent, who holds the accounts, renews tokens and keeps the
  hotspot password, and the handover when a patient leaves.
- School IT's story: one cabled device, outbound HTTPS only, nothing
  listening.

Untested: several accounts polling from one address, WPA3 on the Pi's
access point, how many displays one hotspot carries.

## Test plan when built

On a spare Pi: two patients provisioned and renewed; a display each on the
hotspot; from the uplink side nothing answers (`nmap`); from the hotspot
`/carelink`, `/fallback`, `/display`, a token POST and a foreign `Host`
refused; add and remove a patient, ports unchanged; reboot, all back, the
firewall loaded before the proxies answer; re-provision as `SITE=home`.
