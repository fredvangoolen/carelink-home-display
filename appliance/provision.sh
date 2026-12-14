#!/usr/bin/env bash
#
# Turn a stock Raspberry Pi OS Lite install into a CareLink proxy appliance
# with a browser-based token renewal path.
#
# Idempotent: safe to re-run, and re-running is how you upgrade. It never
# generates or handles the VNC password, and it never enables the display
# chain at boot - both are deliberate, see README.md.
set -euo pipefail

RENEW_USER="${RENEW_USER:-$(id -un)}"
INSTALL_DIR="${INSTALL_DIR:-/opt/carelink-renewal}"
PROXY_DIR="${PROXY_DIR:-/usr/local/carelink}"
TOKEN_DIR="${TOKEN_DIR:-/var/lib/carelink}"
DISPLAY_NUM="${DISPLAY_NUM:-:1}"
GEOMETRY="${GEOMETRY:-1280x800x24}"
NOVNC_PORT="${NOVNC_PORT:-6080}"
NOVNC_WEB="${NOVNC_WEB:-/usr/share/novnc}"
GECKODRIVER_VERSION="${GECKODRIVER_VERSION:-v0.37.1}"

SRC="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
PROXY_SRC="$SRC/proxy"   # the proxy lives next to appliance/ in the repo
VNCPASSWD="/home/${RENEW_USER}/.vnc/passwd"
WIFI_COUNTRY="${WIFI_COUNTRY:-BE}"   # regulatory domain; the radio stays off without one
AP_DIR="/opt/carelink-setup-ap"
AP_PSK_FILE="/etc/carelink/setup-ap.psk"
# STAY_HOME=1 is for a Pi that never leaves the house (the reference Pi that
# is also the house DNS server): same proxy and renewal path as every other
# Pi, but nothing that touches the radio - no setup hotspot, no WiFi
# watchdog, no display fallback hotspot. It skips them; it does not remove
# ones installed by an earlier run.
STAY_HOME="${STAY_HOME:-0}"
# The display's fallback hotspot alone can be left out with TRAVEL_AP=0.
TRAVEL_AP="${TRAVEL_AP:-1}"
[[ "$STAY_HOME" == 1 ]] && TRAVEL_AP=0
TRAVEL_PSK_FILE="/etc/carelink/travel-ap.psk"
# When an update that needs one may reboot the Pi. By day on an appliance:
# overnight is when the monitor matters most. The reference Pi that is also
# the house DNS server reboots at night instead (REBOOT_TIME=02:00), when a
# minute without DNS bothers nobody.
REBOOT_TIME="${REBOOT_TIME:-14:00}"
[[ "$REBOOT_TIME" =~ ^[0-2][0-9]:[0-5][0-9]$ ]] || { echo "REBOOT_TIME must be HH:MM, not '$REBOOT_TIME'"; exit 1; }

# HISTORY=1 keeps every CareLink answer in a store on this Pi, for later
# analysis (docs/data-store.md): off by default, and meant for the home Pi
# that never travels. It needs the public key that encrypts the nightly
# backup, HISTORY_AGE_RECIPIENT=age1... (made with age-keygen on the
# family's own computer; the private key never comes near this Pi). A
# re-run without HISTORY=1 leaves an existing store alone; to stop it,
# see docs/data-store.md, "Turning it off".
HISTORY="${HISTORY:-0}"
HISTORY_AGE_RECIPIENT="${HISTORY_AGE_RECIPIENT:-}"
HISTORY_DIR="${HISTORY_DIR:-/var/lib/carelink/history}"
HISTORY_OUTBOX="${HISTORY_OUTBOX:-/var/lib/carelink-backup}"
HISTORY_RECIPIENTS="/etc/carelink/history-backup.recipients"
if [[ "$HISTORY" == 1 ]]; then
  if [[ -n "$HISTORY_AGE_RECIPIENT" ]]; then
    [[ "$HISTORY_AGE_RECIPIENT" =~ ^age1[0-9a-z]{58}$ ]] \
      || { echo "HISTORY_AGE_RECIPIENT must be an age public key (age1..., 62 characters)"; exit 1; }
  elif [[ ! -s "$HISTORY_RECIPIENTS" ]]; then
    echo "HISTORY=1 needs HISTORY_AGE_RECIPIENT=age1... (the backup's public key) on the first run."
    echo "Make the key pair on your own computer:  age-keygen -o carelink-history.key"
    exit 1
  fi
fi

say() { printf '\n== %s\n' "$*"; }

[[ $EUID -ne 0 ]] || { echo "Run as the ordinary user (it calls sudo itself), not as root."; exit 1; }
id "$RENEW_USER" >/dev/null || { echo "No such user: $RENEW_USER"; exit 1; }

say "packages"
sudo apt-get update -qq
sudo DEBIAN_FRONTEND=noninteractive apt-get install -y --no-install-recommends \
    xvfb openbox x11vnc firefox-esr novnc websockify python3-venv python3-pip

[[ -d "$NOVNC_WEB" ]] || { echo "noVNC web root $NOVNC_WEB missing - check the novnc package"; exit 1; }

say "geckodriver"
# Selenium Manager has no linux/aarch64 build, so the driver cannot be
# fetched on demand. Pre-installing it also means no download at the moment
# someone is waiting to log in.
if ! command -v geckodriver >/dev/null || ! geckodriver --version | grep -q "${GECKODRIVER_VERSION#v}"; then
  case "$(uname -m)" in
    aarch64) GD_ARCH=linux-aarch64 ;;
    armv7l)  GD_ARCH=linux32 ;;
    x86_64)  GD_ARCH=linux64 ;;
    *) echo "unsupported architecture $(uname -m)"; exit 1 ;;
  esac
  TMP="$(mktemp -d)"
  curl -sfL -o "$TMP/gd.tar.gz" \
    "https://github.com/mozilla/geckodriver/releases/download/${GECKODRIVER_VERSION}/geckodriver-${GECKODRIVER_VERSION}-${GD_ARCH}.tar.gz"
  tar xzf "$TMP/gd.tar.gz" -C "$TMP"
  sudo install -m 0755 "$TMP/geckodriver" /usr/local/bin/geckodriver
  rm -rf "$TMP"
fi
geckodriver --version | head -1

say "python environment"
sudo install -d -o "$RENEW_USER" -g "$RENEW_USER" "$INSTALL_DIR"
[[ -d "$INSTALL_DIR/venv" ]] || python3 -m venv "$INSTALL_DIR/venv"
# These three pins are not cosmetic. selenium-wire has been unmaintained
# since 2023 and breaks in a different place without each one:
#   setuptools<81   - newer setuptools drops pkg_resources, which
#                     selenium-wire's bundled mitmproxy imports
#   pyOpenSSL 24    - 26 removed X509.get_extension(), called when it mints
#                     the CA it needs to see inside TLS
#   selenium 4.35   - upstream's tested pairing
"$INSTALL_DIR/venv/bin/pip" install -q --upgrade pip wheel
"$INSTALL_DIR/venv/bin/pip" install -q \
    "setuptools<81" "selenium==4.35.0" "selenium-wire==5.1.0" \
    "pyOpenSSL==24.0.0" "cryptography==42.0.8" "blinker==1.7" \
    "curlify==2.2.1" requests
"$INSTALL_DIR/venv/bin/python" -c "from seleniumwire import webdriver" 2>/dev/null \
  && echo "selenium-wire imports cleanly" \
  || { echo "ERROR: selenium-wire will not import - the pins above need revisiting"; exit 1; }

say "application files"
install -m 0644 "$PROXY_SRC/carelink_carepartner_api_login.py" "$INSTALL_DIR/"
install -m 0644 "$SRC/appliance/renew_login.py"          "$INSTALL_DIR/"
install -m 0755 "$SRC/appliance/renew.sh"                "$INSTALL_DIR/"
sudo install -d -m 0755 "$PROXY_DIR"
sudo install -m 0644 "$PROXY_SRC/carelink_client2.py"       "$PROXY_DIR/"
sudo install -m 0644 "$PROXY_SRC/carelink_client2_proxy.py" "$PROXY_DIR/"
# Always installed, used only with HISTORY=1 (the proxy's --history).
sudo install -m 0644 "$PROXY_SRC/carelink_history.py"       "$PROXY_DIR/"
# The live display page (/display). Next to the proxy, which finds it there.
sudo install -d -m 0755 "$PROXY_DIR/display"
sudo install -m 0644 "$PROXY_SRC"/display/*.html "$PROXY_SRC"/display/*.js \
                     "$PROXY_SRC"/display/*.css "$PROXY_DIR/display/"
sudo install -d -m 0700 "$TOKEN_DIR"
# Where the VNC password goes. x11vnc -storepasswd will not create the
# directory, and fails with "No such file or directory" on a fresh install.
sudo install -d -m 0700 -o "$RENEW_USER" -g "$RENEW_USER" "$(dirname "$VNCPASSWD")"

say "systemd units"
for unit in xvfb openbox-session x11vnc novnc; do
  sed -e "s|__USER__|${RENEW_USER}|g" \
      -e "s|__DISPLAY__|${DISPLAY_NUM}|g" \
      -e "s|__GEOMETRY__|${GEOMETRY}|g" \
      -e "s|__VNCPASSWD__|${VNCPASSWD}|g" \
      -e "s|__NOVNC_WEB__|${NOVNC_WEB}|g" \
      -e "s|__NOVNC_PORT__|${NOVNC_PORT}|g" \
      "$SRC/appliance/systemd/${unit}.service" | sudo tee "/etc/systemd/system/${unit}.service" >/dev/null
done
sudo install -m 0644 "$PROXY_SRC/systemd/carelink2-proxy.service" /etc/systemd/system/
sudo systemctl daemon-reload
# On demand only. Nothing listens during the ~99.9% of the time when no
# renewal is happening, which is the entire security argument for this
# design; enabling them at boot throws it away.
sudo systemctl disable xvfb.service openbox-session.service x11vnc.service novnc.service >/dev/null 2>&1 || true

say "sudo rights for renewal"
# Narrow and explicit: bring the chain up, take it down, restart the proxy.
# Nothing else, and no password prompt, so a future proxy-triggered renewal
# needs no root daemon.
#
# Note what is NOT here: installing the token itself. That would need a rule
# with a wildcard source path running `install` as root, and a root-write
# rule whose source someone else can influence is exactly the kind of
# footgun this appliance exists to avoid. renew.sh uses ordinary sudo for
# that one step, which the operator running it already has.
sudo tee /etc/sudoers.d/carelink-renewal >/dev/null <<EOF
${RENEW_USER} ALL=(root) NOPASSWD: /usr/bin/systemctl start novnc.service
${RENEW_USER} ALL=(root) NOPASSWD: /usr/bin/systemctl stop xvfb.service
${RENEW_USER} ALL=(root) NOPASSWD: /usr/bin/systemctl restart carelink2-proxy.service
EOF
sudo chmod 0440 /etc/sudoers.d/carelink-renewal
sudo visudo -c -f /etc/sudoers.d/carelink-renewal

say "security updates"
# An appliance nobody logs into must patch itself. Without this package the
# apt timers only refresh lists: a box staged in September was found 149
# updates behind in October. Debian-Security is in the package defaults; the
# Raspberry Pi archive (kernel, firmware, rpi-connect) is not, so it is added.
sudo DEBIAN_FRONTEND=noninteractive apt-get install -y --no-install-recommends unattended-upgrades
sudo tee /etc/apt/apt.conf.d/20auto-upgrades >/dev/null <<'EOF'
APT::Periodic::Update-Package-Lists "1";
APT::Periodic::Unattended-Upgrade "1";
EOF
sudo tee /etc/apt/apt.conf.d/52carelink-unattended >/dev/null <<EOF
// CareLink appliance: security updates daily, unattended.
// Debian-Security comes from 50unattended-upgrades; the Raspberry Pi archive
// (kernel, firmware, rpi-connect) is not in Debian's defaults, so add it.
Unattended-Upgrade::Origins-Pattern {
        "origin=Raspberry Pi Foundation,codename=\${distro_codename},label=Raspberry Pi Foundation";
};
// Reboot only when an update needs it, and then at REBOOT_TIME from
// provision.sh (by day by default: overnight is when the monitor matters most).
Unattended-Upgrade::Automatic-Reboot "true";
Unattended-Upgrade::Automatic-Reboot-Time "${REBOOT_TIME}";
EOF

say "persistent journal"
# Raspberry Pi OS keeps the journal in RAM (40-rpi-volatile-storage.conf, to
# spare the SD card), so everything before a reboot is lost - including WHY
# it rebooted. carelink-01 restarted once with no trace of the cause. Keep
# it on disk, capped, so a mystery restart can be explained afterwards.
sudo install -d -m 0755 /etc/systemd/journald.conf.d
sudo tee /etc/systemd/journald.conf.d/50-carelink-persistent.conf >/dev/null <<'EOF'
[Journal]
Storage=persistent
SystemMaxUse=50M
EOF
sudo systemctl restart systemd-journald
sudo journalctl --flush

say "one address per network port"
# Linux by default answers an ARP request for ANY of its addresses on
# whichever port the request arrives. A Pi on a cable and on WiFi in the same
# network therefore announced its WiFi address with the cable port's hardware
# address: captured on carelink-01 on 2026-11-12, 11 such answers to the
# router and 7 to the display in 36 minutes, and the display's fetches to the
# WiFi address arrived over the cable. Whoever remembers that pairing sends
# into a dead port once the cable is pulled. With these two, each port
# answers only for its own address and announces only its own.
sudo tee /etc/sysctl.d/50-carelink-arp.conf >/dev/null <<'EOF'
net.ipv4.conf.all.arp_ignore = 1
net.ipv4.conf.all.arp_announce = 2
EOF
sudo sysctl -q -p /etc/sysctl.d/50-carelink-arp.conf

say "own name on the network"
# The display finds the proxy by name (carelink-01.local). After a WiFi
# reconnect avahi can decide the name is taken, move to carelink-01-2.local
# and stay there, which strands the display. This puts the name back every
# 2 minutes; it never touches the radio, so a STAY_HOME Pi gets it too.
# See the script.
sudo install -d -m 0755 /opt/carelink-mdns-name
sudo install -m 0755 "$SRC/appliance/mdns-name/carelink-mdns-name.sh" /opt/carelink-mdns-name/
sudo install -m 0644 "$SRC/appliance/systemd/carelink-mdns-name.service" /etc/systemd/system/
sudo install -m 0644 "$SRC/appliance/systemd/carelink-mdns-name.timer"   /etc/systemd/system/
sudo systemctl daemon-reload
sudo systemctl enable --now carelink-mdns-name.timer >/dev/null 2>&1

if [[ "$STAY_HOME" != 1 ]]; then
say "fallback setup hotspot"
# When the Pi boots with no network at all - taken somewhere with WiFi only -
# it raises a WPA2 hotspot for 5 minutes so a phone can give it one. Never
# while it has a network. See appliance/setup-ap/carelink-setup-ap.sh.
sudo DEBIAN_FRONTEND=noninteractive apt-get install -y --no-install-recommends \
    dnsmasq-base nftables
command -v raspi-config >/dev/null && sudo raspi-config nonint do_wifi_country "$WIFI_COUNTRY" || true
sudo install -d -m 0755 "$AP_DIR"
sudo install -m 0755 "$SRC/appliance/setup-ap/carelink-setup-ap.sh" "$AP_DIR/"
sudo install -m 0644 "$SRC/appliance/setup-ap/setup_ap_server.py"   "$AP_DIR/"
sudo install -m 0644 "$SRC/appliance/systemd/carelink-setup-ap.service" /etc/systemd/system/
# Captive portal: on the hotspot every name resolves to the Pi, so a phone
# opens the setup page by itself. Applies to every NetworkManager "shared"
# connection - the display's carelink-travel hotspot too, whose firewall
# therefore drops DNS (the display needs only mDNS there).
sudo install -d -m 0755 /etc/NetworkManager/dnsmasq-shared.d
echo "address=/#/10.42.0.1" | sudo tee /etc/NetworkManager/dnsmasq-shared.d/carelink-setup-ap.conf >/dev/null
# One password per Pi, made once and kept across re-runs: it is on the
# label, and a re-run must not invalidate the label.
AP_SSID="$(hostname)-setup"
if ! sudo test -s "$AP_PSK_FILE"; then
  sudo install -d -m 0700 "$(dirname "$AP_PSK_FILE")"
  python3 -c 'import secrets; a="abcdefghjkmnpqrstuvwxyz23456789"; print("".join(secrets.choice(a) for _ in range(12)))' \
    | sudo tee "$AP_PSK_FILE" >/dev/null
  sudo chmod 0600 "$AP_PSK_FILE"
fi
AP_PSK="$(sudo cat "$AP_PSK_FILE")"
sudo nmcli con delete carelink-setup-ap >/dev/null 2>&1 || true
sudo nmcli con add type wifi ifname wlan0 con-name carelink-setup-ap autoconnect no \
    ssid "$AP_SSID" mode ap 802-11-wireless.band bg ipv4.method shared ipv6.method disabled \
    wifi-sec.key-mgmt wpa-psk wifi-sec.proto rsn wifi-sec.pairwise ccmp wifi-sec.group ccmp \
    wifi-sec.psk "$AP_PSK" >/dev/null
sudo systemctl daemon-reload
sudo systemctl enable carelink-setup-ap.service >/dev/null 2>&1
unset AP_PSK
# The label is made on the staging laptop, not here: the Pi needs no QR
# tool, and no image of the password is left lying in a home directory.
echo "Setup hotspot: ${AP_SSID}. Make its label from your laptop:"
echo "    appliance/make-label.sh $(hostname).local"

say "wifi watchdog"
# NetworkManager on a headless Pi stops reconnecting to a network after one
# failure that looks like a wrong password. This puts it back every 2
# minutes; it does nothing on Ethernet. See the script.
sudo install -d -m 0755 /opt/carelink-wifi-watchdog
sudo install -m 0755 "$SRC/appliance/wifi-watchdog/carelink-wifi-watchdog.sh" /opt/carelink-wifi-watchdog/
sudo install -m 0644 "$SRC/appliance/systemd/carelink-wifi-watchdog.service" /etc/systemd/system/
sudo install -m 0644 "$SRC/appliance/systemd/carelink-wifi-watchdog.timer"   /etc/systemd/system/
sudo systemctl daemon-reload
sudo systemctl enable --now carelink-wifi-watchdog.timer >/dev/null 2>&1

fi   # STAY_HOME

if [[ "$TRAVEL_AP" == 1 ]]; then
say "display fallback hotspot (carelink-travel)"
# Plan B for the display: a private hotspot next to the Pi's own WiFi, which
# the display uses when the household network does not get it to the proxy.
# Always up once the Pi has a network. See appliance/travel-ap/.
sudo DEBIAN_FRONTEND=noninteractive apt-get install -y --no-install-recommends iw
sudo install -d -m 0755 /opt/carelink-travel-ap
sudo install -m 0755 "$SRC/appliance/travel-ap/carelink-travel-ap.sh" /opt/carelink-travel-ap/
sudo install -m 0644 "$SRC/appliance/systemd/carelink-travel-ap.service" /etc/systemd/system/
sudo install -m 0644 "$SRC/appliance/systemd/carelink-travel-ap.timer"   /etc/systemd/system/
# The timer checks once a minute; this hook re-decides at once when the Pi's
# WiFi goes down or up (a router's channel change). See the hook's header.
sudo install -m 0755 -o root -g root "$SRC/appliance/travel-ap/90-carelink-travel-ap" \
    /etc/NetworkManager/dispatcher.d/90-carelink-travel-ap
# One password per Pi, made once and kept: the display has it in its NVS,
# and a re-run must not cut the display off. A profile made by hand before
# this existed keeps its password too.
if ! sudo test -s "$TRAVEL_PSK_FILE"; then
  sudo install -d -m 0700 "$(dirname "$TRAVEL_PSK_FILE")"
  if sudo nmcli con show carelink-travel >/dev/null 2>&1; then
    sudo nmcli -s -g 802-11-wireless-security.psk con show carelink-travel | sudo tee "$TRAVEL_PSK_FILE" >/dev/null
  else
    python3 -c 'import secrets,string; a=string.ascii_letters+string.digits; print("".join(secrets.choice(a) for _ in range(24)))' \
      | sudo tee "$TRAVEL_PSK_FILE" >/dev/null
  fi
  sudo chmod 0600 "$TRAVEL_PSK_FILE"
fi
TRAVEL_PSK="$(sudo cat "$TRAVEL_PSK_FILE")"
sudo nmcli con delete carelink-travel >/dev/null 2>&1 || true
sudo nmcli con add type wifi ifname uap0 con-name carelink-travel autoconnect no \
    ssid carelink-travel mode ap 802-11-wireless.band bg 802-11-wireless.channel 1 \
    ipv4.method shared ipv4.addresses 10.43.0.1/24 ipv6.method disabled \
    wifi-sec.key-mgmt wpa-psk wifi-sec.proto rsn wifi-sec.pairwise ccmp wifi-sec.group ccmp \
    wifi-sec.psk "$TRAVEL_PSK" >/dev/null
unset TRAVEL_PSK
sudo systemctl daemon-reload
sudo systemctl enable --now carelink-travel-ap.timer >/dev/null 2>&1
echo "Display fallback hotspot: carelink-travel. Its password, for the display's"
echo "fallback slot:  sudo cat $TRAVEL_PSK_FILE"
fi

if [[ "$HISTORY" == 1 ]]; then
say "history store (docs/data-store.md)"
sudo DEBIAN_FRONTEND=noninteractive apt-get install -y --no-install-recommends age
sudo install -d -m 0700 "$HISTORY_DIR"
# The outbox holds only encrypted files; the backup machine fetches them as
# this user over SSH, so it is theirs.
sudo install -d -m 0700 -o "$RENEW_USER" -g "$RENEW_USER" "$HISTORY_OUTBOX"
sudo install -d -m 0755 /etc/carelink
if [[ -n "$HISTORY_AGE_RECIPIENT" ]]; then
  echo "$HISTORY_AGE_RECIPIENT" | sudo tee "$HISTORY_RECIPIENTS" >/dev/null
  sudo chmod 0644 "$HISTORY_RECIPIENTS"
fi
sudo install -d -m 0755 /etc/systemd/system/carelink2-proxy.service.d
printf '%s\n' \
  "# Written by provision.sh with HISTORY=1: the proxy keeps every answer." \
  "[Service]" \
  "ExecStart=" \
  "ExecStart=python3 ${PROXY_DIR}/carelink_client2_proxy.py -t ${TOKEN_DIR}/logindata.json --history ${HISTORY_DIR}" \
  | sudo tee /etc/systemd/system/carelink2-proxy.service.d/history.conf >/dev/null
sed -e "s|__PROXY_DIR__|${PROXY_DIR}|g" \
    -e "s|__HISTORY_DIR__|${HISTORY_DIR}|g" \
    -e "s|__OUTBOX__|${HISTORY_OUTBOX}|g" \
    -e "s|__RECIPIENTS__|${HISTORY_RECIPIENTS}|g" \
    "$SRC/appliance/systemd/carelink-history-backup.service" \
  | sudo tee /etc/systemd/system/carelink-history-backup.service >/dev/null
sudo install -m 0644 "$SRC/appliance/systemd/carelink-history-backup.timer" /etc/systemd/system/
sudo systemctl daemon-reload
sudo systemctl enable --now carelink-history-backup.timer >/dev/null 2>&1
echo "History store: ${HISTORY_DIR} (root only). Encrypted nightly backups appear in"
echo "${HISTORY_OUTBOX} for your backup machine to fetch as '${RENEW_USER}' over SSH."
echo "A proxy that is already running starts storing after:"
echo "    sudo systemctl restart carelink2-proxy.service"
fi

say "done"
GATEWAY_VERSION=$(sed -n 's/^VERSION = "\(.*\)"$/\1/p' "$PROXY_SRC/carelink_client2_proxy.py")
cat <<EOF

Provisioned for user '${RENEW_USER}': gateway ${GATEWAY_VERSION}.

Two steps are deliberately left to you:

 1. Set the VNC password. It must be unique per household and it must not
    pass through any automation or log:

        x11vnc -storepasswd ${VNCPASSWD}

    (VNC auth truncates to 8 characters - more is decoration.)

 2. Install a CareLink token, either by copying one in or by running:

        ${INSTALL_DIR}/renew.sh

Then enable the proxy itself:

        sudo systemctl enable --now carelink2-proxy.service

Check what is exposed at any time with:

        ss -tlnp | grep -E ':${NOVNC_PORT}|:5900'

    Idle, that prints nothing. During a renewal it must show 5900 on
    127.0.0.1 ONLY, and ${NOVNC_PORT} on 0.0.0.0.
EOF
