# Lessons

Things that cost a day to find out, because each looked like something else.

**A mistyped WiFi name looks like a router that isolates its clients.** A
display set up as `Seaview12` for `seaview 12` never joined, and that read
as client isolation. The setup page now lists the networks in range, warns
on a near match and tests before saving. Check the name letter by letter
before blaming the network.

**Phones capitalise form fields**, and WiFi names and passwords are
case-sensitive: switch auto-capitalisation and autocorrect off (the
display's page does; the Pi's setup page does not yet). mDNS names ignore
case.

**A Pi 4 has one radio and one channel** (one client and one access point,
`#channels <= 1`), and the display is 2.4 GHz only: to serve the hotspot
the Pi must move to 2.4 GHz. Asking for the band is not enough against a
router that steers clients; tying the profile to the 2.4 GHz radio's BSSID
holds.

**A Pi on cable and WiFi answers ARP for both addresses on both ports.**
Traffic for the WiFi address came in over the cable, until the cable was
pulled. `provision.sh` makes each port answer for its own address only.

**An off Core Ink looks exactly like a hung one.** E-paper keeps its image
without power. On battery the back button is a bare reset and switches the
board *off*; the power button or USB brings it back.

**A blank panel is a wake that never finished**: every wake wipes the panel
first and draws last. Seen once at -88 dBm. Since then a watchdog bounds
every poll, the next boot redraws the last reading, and the debug screen
counts watchdog and brownout resets.

**Two Core Inks that look the same have different panels** (GDEW0154M09,
GDEW0154D67). A new board showed nothing with firmware written for the
older panel; the *Board* row now says which one it is. When a board from a
new batch misbehaves, check its panel before the code.

**Most of a battery board's energy can be out of the firmware's reach.**
Half the Core Ink's 1.37 mA deep-sleep floor is board resistors. What did
matter was found by measuring each step of a wake: the panel clear cost
more than WiFi, 80 MHz saved 3%. Measure the sleep floor of a new board
first ([test/power](../test/power/coreink-power.md)), and check every run's
sleep current: with USB connected it reads almost nothing.

**A weak USB port passes every test except WiFi.** The radio's inrush
resets the board in a loop on the splash screen, looking like a software
hang. Repeated `POWERON_RESET` on the console is the supply.

**NetworkManager gives up on a network after one bad handshake** on a
headless Pi: it takes a disconnect during the key exchange for a wrong
password and asks nobody. One router hiccup kept a Pi offline 10 hours.
Hence `appliance/wifi-watchdog/`.

**A router's channel change can wedge the Pi's WiFi chip**: once it failed
every handshake, with the right password, for 45 minutes, until the radio
was switched off and on. The watchdog now does that from its second failed
run; fixing the router's 2.4 GHz channel removes the trigger.

**avahi can lose the Pi's name for good**: after a reconnect it may see a
name conflict (likely its own echo) and become `carelink-01-2.local`.
`appliance/mdns-name/` restarts avahi when the name is wrong.
