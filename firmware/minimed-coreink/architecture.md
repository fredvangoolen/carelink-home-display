# Architecture

How the firmware is put together. Build, hardware facts and measurements:
[README.md](README.md).

## The entry point

```
reset
  └─ ROM + second-stage bootloader                 ~145 ms
      ├─ early_power_hold()      <- __attribute__((constructor))
      │      takes GPIO12, the power latch
      └─ app_main (Arduino core)
          └─ setup()             <- the whole application: one cycle
              └─ esp_deep_sleep()   never returns
loop()                           <- never runs
```

`early_power_hold()` is a global constructor, the earliest hook a sketch
has: any later and a reset on battery switches the board off. `setup()` is
one poll cycle and ends in deep sleep, so the next wake starts it again
from the top. Nothing survives a wake but `RtcState` in RTC memory.

## The files

| file | contents |
|---|---|
| `minimed-coreink.ino` | power, config, network, parsing, alarms, the switch, sleep, the watchdog |
| `screens.cpp` / `.h` | every screen and the drawing helpers; `VERSION_STR` |
| `faults.cpp` / `.h` | pump fault code tables, **generated data**: extend, do not restructure; then `python3 desktop/gen_faults.py` |
| `portal.cpp` / `.h` | the setup portal: network list, test before save |
| `types.h` | `Config`, `State`, `state_init()` |

`minimed-coreink.ino` is sectioned by banner comments in the order a cycle
uses them: hardware, timing, config, http/time (`http_get()`, the `Date`
header sets the clock), alarms (`resolve_alarm()`, local wall-clock
timestamps), buzzer, polling (`fetch_pump_data()`), display (`compose()`),
toggle (`arm_toggle_wake()`, `arm_ulp_wake()`, `run_toggle_session()`, the
sub-views and the wipe dialog), rtc state, fail-safe (`watchdog_arm()`,
`watchdog_off()`, `cycle_aborted()`), main (`sleep_until()`, `setup()`).

`State` is a plain struct with **no default member initialisers**: it lives
in RTC memory, and an initialiser makes the compiler emit a constructor that
runs on every boot, deep-sleep wakes included, wiping it. That shipped once.

Every drawing function takes a `LovyanGFX&`, the base of both the panel and
the off-screen canvas. Which message the main screen shows, and why:
[docs/display-messages.md](../../docs/display-messages.md).

The portal is reached only when the config is incomplete, so someone is
standing at the board: it blocks without a timeout, and is silent (the
buzzer is for pump alarms only).

## One cycle

```
setup()
 |- release pad hold, read RtcState -> cold boot? wake cause?
 |- BROWNOUT --> Please charge, check every 10 s, before M5.begin(),
 |               until 3.8 V
 |- watchdog_arm(180 s)
 |- M5.begin(); panel_setup()         <- clear on an M09 only
 |- config_read() -> empty? watchdog_off(), portal, never returns
 |
 |- SWITCH WAKE --> watchdog_off(), redraw from rtc.snap (no network),
 |                  run_toggle_session() -> sleep_until(next_poll)
 |- low battery (< 3.4 V at rest)? -> Please charge, switch off
 |- ABORTED (watchdog, panic) --> redraw from rtc.snap, sleep 60 / 300 s
 |
 `- SCHEDULED POLL
     |- WiFi (cached slot, else one scan; plan B if the proxy is silent)
     |- fetch nohistory and trend12h; radio off
     |- beep() if an alarm is live
     |- rtc.snap = state; next_poll = now + 300
     |- draw the main screen
     `- sleep_until(next_poll)
```

## Invariants

- **The two paths draw from different sources.** A poll draws fresh state,
  a switch wake draws `rtc.snap`. Testing one proves nothing about the
  other; the first two bugs found on the panel were on the switch side
  while every log line looked right.
- **`sleep_until()` sleeps only until the next poll is due** (5-300 s), so
  flicking through screens cannot push a reading out. The cadence anchors
  on the fetch, not the wake.
- **Never arm a wake pin that is already low** (README, hardware facts).
- **Every wake is bounded and ends drawn.** The watchdog cuts off a
  scheduled wake after 3 minutes; `RtcState` is `RTC_NOINIT_ATTR` so it
  survives that reset, and the next boot redraws the snapshot before
  anything else. Anything new that blocks for long calls `watchdog_off()`.
- **A WiFi failure never opens the portal.**
- **The beep waits out its own note**: `tone()` returns at once, and deep
  sleep would cut it off.
