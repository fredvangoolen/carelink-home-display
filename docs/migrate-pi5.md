# Moving a gateway to a Raspberry Pi 5

How to move a running gateway (proxy, token, history store, and whatever
else shares the Pi) from a Pi 4 to a Pi 5 with an NVMe drive, with minutes
of downtime, no new CareLink sign-in, and the old Pi kept as a way back.
Staging a new set from scratch is in the [runbook](runbook.md); this page
is only the move.

Written for the reference Pi, which also serves the house's DNS and DHCP
(Pi-hole) and runs an energy meter (openZmeter); skip those sections on a
Pi without them. Names below: `carelink-01` is the gateway's name,
`carelink-new` the Pi 5's name while it is staged, `<ip>` the old Pi's
address.

## What moves, and what does not

| | Where | How |
|---|---|---|
| CareLink token | `/var/lib/carelink/logindata.json` | copied, **after the old proxy is stopped** |
| Alarm log | `/var/lib/carelink/alarmlog.json` | copied with the token |
| History store | `/var/lib/carelink/history/` | copied with the token |
| Backup outbox | `/var/lib/carelink-backup/` | copied (encrypted files only) |
| Backup public key | `/etc/carelink/history-backup.recipients` | given to `provision.sh` |
| US account flag | `/etc/carelink/signin.env`, if present | copied |
| SSH host keys | `/etc/ssh/ssh_host_*` | copied, so laptops and the backup machine keep trusting the name |
| Name and address | hostname, NetworkManager profile | set by hand at the switch |
| Pi-hole | its settings | Teleporter export and import |
| openZmeter | PostgreSQL database, USB adapter | `pg_dump` and restore, adapter moved |
| VNC password | `~/.vnc/passwd` | **set anew**, not copied |
| Raspberry Pi Connect | per install | signed in anew, old device removed |
| Everything `provision.sh` installs | | installed fresh by `provision.sh` |

The display needs nothing: it finds the proxy by name
(`carelink-01.local`), and the name moves.

**One account, one session.** The token must never be live on two Pis.
Stop and disable the old proxy before copying it; a refresh on the old Pi
after the copy kills the copy ([runbook](runbook.md), "The CareLink
account").

## 1. Hardware, on the bench

Pi 5 (8 GB), official 27 W supply, Active Cooler, Pimoroni NVMe Base and
its case, a 2280 NVMe drive. Seat the ribbon cable carefully: a loose cable
is the usual reason a drive is not seen.

Install Raspberry Pi OS **Lite** 64-bit (the current release, Debian 13;
openZmeter's build needs it) on a spare SD card with Imager: hostname
`carelink-new`, your admin user, SSH public key only, the same locale and
time zone as the old Pi. Boot from it, then:

```bash
sudo apt update && sudo apt full-upgrade -y
sudo rpi-eeprom-update -a                 # current bootloader
echo 'dtparam=pciex1' | sudo tee -a /boot/firmware/config.txt
sudo rpi-eeprom-config --edit             # set PCIE_PROBE=1 and BOOT_ORDER=0xf416 (NVMe first)
sudo reboot
lsblk                                     # nvme0n1 is listed
```

The NVMe Base is not a HAT+ board, hence `dtparam=pciex1` and
`PCIE_PROBE=1`; check Pimoroni's own setup page for anything newer. Leave
PCIe at its default, Gen 2: Gen 3 is not certified and gains nothing here.

Copy the SD card's system to the drive (`rpi-clone nvme0n1`, or Imager
writing to `/dev/nvme0n1` with the same settings), power off, remove the
SD card, and boot from NVMe. Then a soak test:

```bash
findmnt /                                 # /dev/nvme0n1p2
sudo dmesg -w | grep -iE 'nvme|pcie'      # leave it a day: no resets, no I/O errors
```

## 2. Stage the Pi 5 beside the old one

Everything here happens with the old Pi still serving. The Pi 5 keeps the
name `carelink-new` until the switch: two Pis answering to one mDNS name
fight over it.

```bash
git clone <this repository> && cd carelink-home-display
STAY_HOME=1 REBOOT_TIME=02:00 HISTORY=1 \
HISTORY_AGE_RECIPIENT="$(ssh carelink-01.local cat /etc/carelink/history-backup.recipients)" \
  ./appliance/provision.sh
x11vnc -storepasswd ~/.vnc/passwd         # new VNC password, recorded against the name
```

**Do not enable the proxy yet, and do not sign in.** `/var/lib/carelink/`
stays empty until the switch.

**Pi-hole**: install it now, with **DHCP off**. Point one test machine's
DNS at the Pi 5 to check that it answers.

**openZmeter**: build and install now, at a quiet moment:

```bash
sudo Service/Packaging/raspberrypi/install.sh --http-port 8080
sudo systemctl disable --now openzmeter-watchdog openzmeter   # the watchdog would restart it; both wait for the data
```

**Remote access**: `rpi-connect signin` as in the [runbook](runbook.md),
step 6.

## 3. The switch

About 15 minutes. The house has no DNS between the old Pi going down and
the new one coming up; clients that cache names hardly notice. Pick a quiet
moment and have the old Pi's settings at hand:

```bash
ssh carelink-01.local 'hostname; ip -4 -br addr; nmcli -f NAME,DEVICE con show --active'
ssh carelink-01.local 'nmcli -f ipv4 con show "<profile>"'    # address, gateway, DNS
```

1. **Export the Pi-hole settings** on the old Pi: web interface,
   *Settings > Teleporter > Export*. Keep the file on your laptop.
2. **Stop and disable everything that holds state** on the old Pi.
   Disabled too, so a reboot cannot bring the old proxy back with the
   token:
   ```bash
   ssh carelink-01.local 'sudo systemctl disable --now carelink2-proxy carelink-history-backup.timer openzmeter-watchdog openzmeter'
   ssh carelink-01.local 'systemctl is-active carelink2-proxy'   # inactive
   ```
3. **Copy the state**, from your laptop, Pi to Pi. Nothing lands on the
   laptop's disk:
   ```bash
   ssh carelink-01.local 'sudo tar -C / -cpf - var/lib/carelink var/lib/carelink-backup etc/ssh/ssh_host_* $(test -e /etc/carelink/signin.env && echo etc/carelink/signin.env)' \
     | ssh carelink-new.local 'sudo tar -C / -xpf -'
   ```
   The outbox belongs to the backup user: if the admin user's name
   differs on the new Pi, run
   `sudo chown -R <user>: /var/lib/carelink-backup`.
4. **openZmeter's database**:
   ```bash
   ssh carelink-01.local 'sudo -u postgres pg_dump -Fc openzmeter' \
     | ssh carelink-new.local 'sudo -u postgres pg_restore --clean --if-exists -d openzmeter'
   ```
   (`openzmeter` is the name the installer gives the database and its
   owner on both Pis.)
5. **Shut the old Pi down** (`sudo poweroff`) and move the RS-422 adapter to
   a USB 2 port on the Pi 5.
6. **Give the Pi 5 the old name and address**, then reboot:
   ```bash
   sudo raspi-config nonint do_hostname carelink-01
   sudo nmcli con mod "<profile>" ipv4.method manual ipv4.addresses <ip>/24 \
        ipv4.gateway <router> ipv4.dns 127.0.0.1
   sudo reboot
   ```
7. **Pi-hole**: *Settings > Teleporter > Import* the file from step 1,
   then switch DHCP on, if the old Pi served DHCP.
8. **Start the proxy and openZmeter**:
   ```bash
   sudo systemctl enable --now carelink2-proxy
   sudo systemctl enable --now carelink-history-backup.timer
   Service/Utils/S1Monitor/s1monitor /dev/ttyUSB0      # frames arrive, then Ctrl-C
   sudo systemctl enable --now openzmeter openzmeter-watchdog
   ```

## 4. Checks

- [ ] `http://carelink-01.local:8081/` reads *Login successful*, and
  `curl -s http://carelink-01.local:8081/carelink/nohistory | head -c 200`
  shows data.
- [ ] The display's next cycle fetches (its *Debug* screen, or the serial
  console). It needs no change.
- [ ] **The first token refresh succeeds**: `journalctl -u carelink2-proxy -f`
  within about 3 hours. This is the proof that the token moved, not the
  first fetch.
- [ ] Pi-hole answers (`dig @<ip> example.com`), and a machine that renews
  its lease gets an address and this DNS server.
- [ ] `sudo python3 /usr/local/carelink/carelink_history.py summary /var/lib/carelink/history`
  shows the old rows and new ones arriving. The minutes of the switch are
  covered by the next answer's 24 hours.
- [ ] After 03:30: a new encrypted file in `/var/lib/carelink-backup`, and
  the backup machine fetches it (update its SSH user if it changed).
- [ ] openZmeter's page on port 8080 shows live values and its history.
- [ ] `ss -tlnp`: 22, 53, 80 and 443 (Pi-hole), 8080, 8081; **no 5900 or
  6080**.
- [ ] `systemctl is-enabled xvfb openbox-session x11vnc novnc`: `disabled`
  four times.
- [ ] `systemctl --failed` is empty; after one reboot, everything above
  still holds.
- [ ] Raspberry Pi Connect shows the new Pi; remove the old device there.

## Going back

If something fails and cannot wait, the old Pi still holds everything as it
was at the switch:

1. On the Pi 5: `sudo systemctl disable --now carelink2-proxy`, then
   `sudo poweroff`.
2. Boot the old Pi. **Copy the token back from the Pi 5 first** (step 3 in
   reverse, `var/lib/carelink` only): the Pi 5 may have refreshed it, and
   then the old Pi's copy is dead. That avoids a new sign-in.
3. On the old Pi: `sudo systemctl enable --now carelink2-proxy
   carelink-history-backup.timer openzmeter openzmeter-watchdog` (stop both
   openZmeter units on the Pi 5 first, and move the adapter back).

## Afterwards

- Keep the old Pi switched off for a week or two, as the way back.
- Then decommission it ([runbook](runbook.md), "Decommissioning"). Its SD
  card holds the token, the history store and the household's network
  settings: **shred it**. A Pi that goes to another household gets a new
  card and is staged from scratch.
- Nightscout on the Pi 5 is a separate step, after the move has run
  cleanly for a while. Check first that MongoDB starts on the Pi 5's
  default 16 KB-page kernel; if not, `kernel=kernel8.img` in
  `/boot/firmware/config.txt` boots the 4 KB one.
