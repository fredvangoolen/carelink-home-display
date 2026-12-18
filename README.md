<p align="center"><sub><b>OPEN SOURCE · MINIMED 770G / 780G</b></sub></p>

<h1 align="center">CareLink home display</h1>

<h3 align="center">Tired of grabbing your phone to keep track of your diabetes?<br>
Reading your glucose should be as easy as glancing at the clock!</h3>

<p align="center">
  <a href="https://fredvangoolen.github.io/carelink-home-display/"><b>Flash a display from your browser</b></a> ·
  <a href="docs/manual.md">User guide</a> ·
  <a href="docs/handleiding.md">Handleiding</a> ·
  <a href="docs/handout/carelink-handout-en.pdf">One-page handout</a>
  (<a href="docs/handout/carelink-handout-nl.pdf">NL</a>)
</p>

<img src="docs/img/handout-display.svg" alt="The display: an M5Stack Core Ink showing 117 mg/dL with a trend arrow, 1.2 U active insulin, updated 3 minutes ago; the side switch on its right edge" width="210" align="right">

People with diabetes look at their glucose more often than at the clock.
Imagine that to see the time you first had to unlock your phone, open an
app, wait for it to connect and then often tap something else as well.

This small box with an e-paper screen is always on, goes anywhere in the
house and shows at a glance, without having to touch it, what matters:
your **sensor glucose (SG)**, the **trend**, **active insulin** and any
**pump alarm** (with a beep).

**One look and you know where you stand, without a smartphone.**

<br clear="right">

## How the data gets there

<p align="center">
  <img src="docs/img/handout-data-flow.svg" alt="With the patient, wherever they are: the insulin pump sends its readings by Bluetooth to the patient's phone, which sends them to Medtronic's CareLink cloud. In your home: every 5 minutes the gateway, a Raspberry Pi on your home network, fetches them, and the display gets them over your WiFi" width="820">
</p>

The **gateway** is a small computer (a Raspberry Pi) that is connected to
your home network and always on. It connects securely to Medtronic's
CareLink cloud (through a separate CareLink care-partner account) and makes
the data available to the display. The display never talks to Medtronic
itself.

## Five screens, one button

<p align="center">
  <img src="docs/img/handout-screens.svg" alt="The display's five screens in a row: Glucose, Trend over the last hours, Statistics for 24 hours, Pump (reservoir, battery, sensor), and Device & Network" width="820">
</p>

The main screen of the **display** shows the essentials at a glance:
glucose, trend arrow, active insulin and any alarm. The **side switch** on
the right edge takes you to the extra screens for more detail: flick it
down for the next screen, up for the previous one. On the main screen,
press it in briefly to see the last alarms; press again to go back.

<img src="docs/img/coreink-please-charge.jpg" alt="An M5Stack Core Ink with an empty battery and a plug on its screen: Please charge, Last reading 02:23" width="190" align="right">

The **buzzer** beeps when the pump raises an alarm, and again every five
minutes while the alarm shows. The battery lasts **5 to 7 days** on a
charge, depending on the version of the Core Ink (older or newer), and
charges over USB-C. When it runs low it says so on the screen
and switches itself off until it is plugged in.

<br clear="right">

## On the move

The gateway and the display can come along on holiday or to camp. The
gateway joins the building's WiFi or a phone hotspot and runs its own small
hotspot, which the display connects to by itself
([docs/travel.md](docs/travel.md)).

## What it is not

- **Not a medical device.** The pump and the patient's phone stay the
  alarms anyone acts on.
- **Read-only**: nothing in the home can change anything on the pump.
- The display never talks to Medtronic; **one gateway holds the one
  CareLink login**.
- **For a private network you trust**, such as a household's: the gateway
  has no login and no encryption on the home network. For a school or
  another public network, see [docs/public-site.md](docs/public-site.md).

## Build your own

<img src="docs/img/coreink-default.jpg" alt="The real thing: an M5Stack Core Ink showing 96 mg/dL, a steady trend arrow, the battery symbol and 2.1 U active insulin" width="190" align="right">

An **M5Stack Core Ink** display and a **Raspberry Pi 4**. Estimated cost
**120 euro**. Designed to be easy to build yourself, and with cybersecurity
in mind. Fully open source.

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

<br clear="right">

## For developers

Three programs, one project:

| Part | Runs on | Directory | Licence |
|---|---|---|---|
| **Display** firmware | M5Stack Core Ink (ESP32, 1.54" e-paper, buzzer); both versions of the board, see [its README](firmware/minimed-coreink/README.md#supported-boards-two-versions-of-the-core-ink) | [`firmware/`](firmware/) | GPL-3.0 |
| **Proxy** (the gateway): holds the CareLink login, re-serves the data on port 8081 | Raspberry Pi | [`proxy/`](proxy/) | AGPL-3.0 |
| **Appliance**: turns a stock Pi into the gateway, with browser-based token renewal and the travel hotspots | Raspberry Pi | [`appliance/`](appliance/) | AGPL-3.0 |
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
- [CHANGELOG.md](CHANGELOG.md) — what each display release changed, to
  decide whether an upgrade is worth it.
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
  with a Nordic PPK2, and the stand-alone write-up
  [where the power goes](test/power/coreink-power.md).
- [docs/lessons.md](docs/lessons.md) — things that cost a day to find out.
- [docs/testing.md](docs/testing.md) — test builds, what is verified on
  hardware, and what is still untested.
- [docs/carelink-api.md](docs/carelink-api.md) — notes on the undocumented
  CareLink Cloud API; `docs/carelink-data.ods` describes the JSON the proxy
  serves.
- [`firmware/minimed-coreink/architecture.md`](firmware/minimed-coreink/architecture.md)
  — how the firmware is put together.
- The drawings on this page come from the handout
  (`docs/handout/carelink-handout-en.html`), copied out as
  `docs/img/handout-*.svg`: change them there and copy them again.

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
