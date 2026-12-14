# Home installation checklist

For a set staged per the [runbook](runbook.md): the Pi provisioned with
**no token**, the display wiped. Plan 45 minutes.

## Before the visit

- [ ] Household WiFi name and password; a 2.4 GHz network (most routers
  have one, often under the same name).
- [ ] A free router port with a socket next to it (else the Pi goes on
  WiFi, step 1).
- [ ] The care-partner account: invited from the patient's account,
  accepted, two-factor on, **never signed in anywhere**.
- [ ] Whoever holds its password and two-factor device is there.

**Bring**: the Pi with its adapter and a cable; the display and a USB
adapter (not a laptop port); a laptop for the sign-in and a phone; the
hostname and VNC password.

## 1. Connect the Pi

1. Cable to the router, then power.
2. After ~2 minutes the Pi is online at connect.raspberrypi.com: open its
   shell. Note `hostname -I`.

**No port?** Power the Pi without the cable. After ~1.5 minutes it raises
`carelink-<name>-setup` for 5 minutes: scan the label, pick the household
WiFi, enter its password, Connect (or browse to `http://10.42.0.1`). Missed
it: power-cycle.

## 2. Activate the proxy

1. Shell: `/opt/carelink-renewal/renew.sh` (waits 15 minutes).
2. Laptop on the household WiFi: `http://carelink-<name>.local:6080/vnc.html`.
   Only the address works? The network blocks mDNS: give the Pi a DHCP
   reservation and use the address from here on.
3. VNC password; the account holder signs in with the **care-partner
   account**. A red HTTPS banner and a grey screen are normal; the browser
   **vanishing** is success.
4. Shell: *renewal complete*. Then
   `sudo systemctl enable --now carelink2-proxy`.
5. `curl -s localhost:8081/carelink/nohistory | head -c 300` shows the
   **patient's first name**. Another name: wrong link, stop.
6. That evening, remotely, the first refresh (~3 h on) is the proof:
   `sudo journalctl -u carelink2-proxy | grep -A1 _do_refresh`.

## 3. Set up the display

1. Power it: the panel shows a QR code. Scan it; the setup page opens (or
   `http://192.168.4.1`).
2. Fill in (the household types their WiFi password):

| Field | Enter |
|---|---|
| WiFi | pick it from the list, do not type the name |
| 2nd network, Fallback, Patient | empty |
| Proxy / Port | `carelink-<name>.local` (or the reserved address) / `8081` |
| Time zone | `1` (summer time is automatic) |

3. **Test and save** (up to a minute; the phone may drop off). Read any
   warning: wrong password, "Did you mean …?", proxy not found. Save.
4. A reading appears within a minute.

## 4. Place and prove

- [ ] A spot people pass. *Device & Network*: **Signal** *fair* or *good*
  after the next refresh.
- [ ] The display shows the patient's name, a current reading and the
  right time; no message at the bottom. The proxy page
  (`http://carelink-<name>.local:8081/`) reads *Login successful*.
- [ ] **Power cut, in front of them**: unplug both, 10 s, replug: a current
  reading within 10 minutes.
- [ ] Shell: `systemctl is-active carelink2-proxy` is `active`;
  `ss -tlnp | grep -E ':6080|:5900'` prints nothing.

## 5. Hand over

- [ ] The runbook's four points: what it shows, what normal looks like,
  how to tell it is stuck (the time), the renewal call.
- [ ] Leave the renewal link and the VNC password written down.
- [ ] Show which plug is which; note the router model.

## If something goes wrong

| You see | Do |
|---|---|
| *No WiFi* / *No link to proxy* after 15 minutes | 2.4 GHz? WiFi and proxy name spelled exactly? Redo setup: *Device & Network*, hold 5 s, *Yes* |
| *Weak WiFi* | move the display closer, or add an access point |
| Stuck on the version splash | the adapter is too weak: replace it |
| *CareLink login needed* right after a power cut | `sudo systemctl restart carelink2-proxy`, wait 5 min; still there: renew (step 2) |

More: the runbook, [Reading a fault](runbook.md#reading-a-fault).
