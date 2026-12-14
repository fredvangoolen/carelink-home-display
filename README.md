<h1 align="center">CareLink home display</h1>

<p align="center">
  <b>Your glucose at a glance, as easy as reading the clock.</b><br>
  An always-on e-paper display for the MiniMed 770G / 780G insulin pump.
  Open source.
</p>

<p align="center">
  <img src="docs/img/coreink-default.jpg" alt="M5Stack Core Ink showing a glucose reading of 96 mg/dL, a steady trend arrow, the battery symbol and 2.1 U active insulin" width="340">
</p>

<p align="center">
  <a href="https://fredvangoolen.github.io/carelink-home-display/"><b>Flash a display from your browser</b></a> ·
  <a href="docs/manual.md">User guide</a> ·
  <a href="docs/handleiding.md">Handleiding</a> ·
  <a href="docs/handout/carelink-handout-en.pdf">One-page handout</a>
  (<a href="docs/handout/carelink-handout-nl.pdf">NL</a>)
</p>

---

## Tired of grabbing your phone to check your glucose?

People with diabetes look at their glucose more often than at the clock.
Imagine having to unlock your phone, open an app and wait for it to connect
every time you wanted to know the time.

This small box with an e-paper screen is always on, goes anywhere in the
house and shows at a glance, without touching it, what matters:

- **the sensor glucose** and its **trend**,
- **active insulin**,
- **any pump alarm**, with a beep, repeated every five minutes while it shows.

One look and you know where you stand. It is made for the person wearing
the pump and for everyone who cares for them: parents, a partner,
grandparents.

## How it works

```
 pump ──► phone ──► CareLink cloud ◄── gateway ◄── display
                                    (Raspberry Pi)  (Core Ink, every 5 minutes)
```

The **gateway**, a Raspberry Pi on your home network, connects securely to
Medtronic's CareLink cloud through a separate care-partner account and passes
the data on. The **display** wakes every five minutes, fetches the latest
reading from the gateway, redraws and goes back to sleep. It never talks to
Medtronic itself.

**Five screens, one switch.** The main screen shows the essentials. Flick the
side switch for the trend over 3 or 12 hours, the day's statistics, the
pump's reservoir, battery and sensor, and the display's own WiFi and battery.
A short press on the main screen lists the last alarms.

**On the move.** Gateway and display come along on holiday or to camp: the
gateway joins the building's WiFi or a phone hotspot and runs its own small
hotspot, which the display finds by itself ([docs/travel.md](docs/travel.md)).

## What you need

| Item | Notes |
|---|---|
| **M5Stack Core Ink**, the display | both versions are supported (below) |
| **Raspberry Pi 4**, the gateway | with a microSD card of 16 GB or more and the official power adapter |
| A network cable and a USB-C charger | the charger for the display: a good one, not a computer's USB port |
| A CareLink care-partner account | one per gateway |

About **120 euro** in all. Everything is open source and designed to be
built at home.

### Two versions of the Core Ink

The M5Stack Core Ink is sold with one of two e-paper panels. They look the
same from the outside; both are supported since firmware 0.16.

| | Older boards | Newer boards |
|---|---|---|
| Panel | GDEW0154M09 | GDEW0154D67 |
| Battery, off the charger | about 4-5 days | **about a week** |
| Each wake | the screen is wiped clean first (a flash, then the reading) | one flicker |

Recently bought boards have had the newer panel. To see which one a display has,
flick to its *Device & Network* screen: the *Board* row ends in `M09` or
`D67`. Both say *Battery low - charge soon* well before they run out.

## Get started

1. **The display**: open the
   **[flasher page](https://fredvangoolen.github.io/carelink-home-display/)**
   in Chrome or Edge, connect the Core Ink with a USB-C cable and press
   *Install*. No Arduino, no compiler, no command line: about a minute. The
   same page updates a display already in use (choose *do not erase*) and
   always carries the
   [latest release](https://github.com/fredvangoolen/carelink-home-display/releases/latest).
   Then give it your home WiFi and the gateway's name on its setup page.
2. **The gateway**: one script turns a stock Raspberry Pi into it, then a
   CareLink login in a browser: [appliance/README.md](appliance/README.md).

Not technical? Start with the **[user guide](docs/manual.md)**
([Nederlands](docs/handleiding.md)): what the set does, what a household
needs, and every screen and message.

## What it is not

- **Not a medical device.** The pump and the patient's phone stay the alarms
  anyone acts on.
- **Read-only**: nothing in the home can change anything on the pump.
- **For a private network you trust**, such as a household's: the gateway has
  no login and no encryption on the home network. For a school or another
  public network, see [docs/public-site.md](docs/public-site.md).

## For developers

Three programs, one project:

| Part | Runs on | Directory | Licence |
|---|---|---|---|
| **Display** firmware | M5Stack Core Ink (ESP32, 1.54" e-paper, buzzer) | [`firmware/`](firmware/) | GPL-3.0 |
| **Proxy**: holds the CareLink login, re-serves the data on port 8081 | Raspberry Pi | [`proxy/`](proxy/) | AGPL-3.0 |
| **Appliance**: turns a stock Pi into the proxy, with browser-based token renewal and the travel hotspots | Raspberry Pi | [`appliance/`](appliance/) | AGPL-3.0 |
| **Desktop**: the main screen in a window, for a caregiver's computer | Windows, macOS, Linux | [`desktop/`](desktop/) | GPL-3.0 |

The display and the proxy share no code, only a few URLs on the proxy:
`/carelink/nohistory` (the current data), `/carelink/trend` and
`/carelink/trend12h` (3 and 12 hours of readings), `/carelink/events` (meals
and boluses, for the desktop and the proxy's live page) and
`/carelink/fallback` (the travel hotspot). Building the firmware yourself is
only needed to change it:
[firmware/minimed-coreink/README.md](firmware/minimed-coreink/README.md).

<details>
<summary><b>All documentation</b></summary>

- [docs/manual.md](docs/manual.md) — **the user guide**: what the set does
  and what a household needs, what preparing it takes, and the display's
  screens and messages. In Dutch: [docs/handleiding.md](docs/handleiding.md).
- One-page handout for an event or a first conversation, as an A4 PDF:
  [English](docs/handout/carelink-handout-en.pdf),
  [Dutch](docs/handout/carelink-handout-nl.pdf).
- [docs/runbook.md](docs/runbook.md) — staging, delivering and supporting a
  set, with the security model and its known gaps; and
  [docs/home-installation-checklist.md](docs/home-installation-checklist.md),
  the step-by-step for the visit itself.
- [docs/staging-setup.md](docs/staging-setup.md) — what you need on your own
  computer to stage a set, including flashing a released firmware from the
  browser with no build environment.
- [docs/travel.md](docs/travel.md) — taking the set somewhere else: plan A,
  plan B and the hotspots, across both halves.
- [docs/display-messages.md](docs/display-messages.md) — every message the
  display can show, which one wins, what triggers it and when it clears;
  the rules the display, the desktop app and the live page share.
- [desktop/README.md](desktop/README.md) — the display's main screen in a
  window on Windows, macOS or Linux; and the proxy's live page at
  `http://<pi>:8081/display`.
- [docs/child-mode.md](docs/child-mode.md) — an idea for young children: a
  cat on the main screen that is happy, angry or sad with the glucose value.
- [docs/public-site.md](docs/public-site.md) — public networks such as a
  school: why the home setup does not belong there, and one Pi serving
  several patients' displays over its own hotspot only.
- [test/power/](test/power/README.md) — energy measurements on the Core Ink
  with a Nordic PPK2; the stand-alone write-up
  [where the power goes](test/power/coreink-power.md) covers both panels.
- [docs/lessons.md](docs/lessons.md) — things that cost a day to find out.
- [docs/testing.md](docs/testing.md) — test builds, what is verified on
  hardware, and what is still untested.
- [docs/carelink-api.md](docs/carelink-api.md) — notes on the undocumented
  CareLink Cloud API; `docs/carelink-data.ods` describes the JSON the proxy
  serves.
- [`firmware/minimed-coreink/architecture.md`](firmware/minimed-coreink/architecture.md)
  — how the firmware is put together.

</details>

## Credits and licence

Free software: display GPL-3.0, gateway AGPL-3.0. Built on the CareLink
Python client and M5 Minimed Monitor by Ondrej Wisniewski, and on other
people's work; see [LICENSE.md](LICENSE.md) for who, and for the licence of
each directory.

## Disclaimer

This project is for educational and informational purposes only. It relies on
a series of fragile components and assumptions, any of which may break at any
time. It is not approved by any regulator and must not be used to make medical
decisions. It is neither affiliated with nor endorsed by Medtronic, and may
violate their Terms of Service. MiniMed and CareLink are Medtronic
trademarks. Use of this code is without warranty or support of any kind.
