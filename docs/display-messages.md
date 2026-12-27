# What the display says, and why

Every message the main screen can show in its bottom strip, which one wins
when several apply, what triggers each and when it clears. It describes the
Core Ink firmware; `desktop/minimed_desktop.py` and the proxy's `/display`
page apply the same rules (CLAUDE.md, "The contract between the two
halves"), with the differences listed at the end.

For households, [manual.md](manual.md) lists the messages and what to do.
For support at a distance, [runbook.md](runbook.md), "Reading a fault",
maps each message to the link in the chain that broke.

## One strip, one message

The strip at the bottom of the *Glucose* screen shows one message. The
firmware takes the first rule that matches, in this order
(`draw_main_screen()` in `screens.cpp`):

| # | Shows | When | Clears |
|---|---|---|---|
| 1 | **Pump alarm**, e.g. *Low Sensor Glucose (14:05)* | `lastAlarm` less than 15 minutes old, with a `faultId`. Text from the fault table; the time in brackets is when it happened | 15 minutes after the alarm; a low alarm once the reading is above 70, a high alarm once it is below 180; one cleared on the pump at the next poll; or a confirmed link fault |
| 2 | **The pump's own banner**, e.g. *Pump suspended* | No reading confirmed, the pump in range of the phone, and CareLink sends a pump banner: that banner is the reason, so it wins over *No sensor data* | When the banner goes or a reading returns |
| 3 | ***No sensor data since 13:40*** | No reading confirmed (3 polls), the last one known and 20 minutes old or more. Before that the big *[132]* and its time say it, and no message shrinks them | On the first poll with a reading |
| 4 | **Link fault**: *No WiFi*, *Weak WiFi*, *Update failed - see Network*, *No link to proxy*, *CareLink login needed*, *Proxy has no data*, or plain *No sensor data* | The fault confirmed (3 polls) | On the first poll that gets data again |
| 5 | ***No new reading for 25 min*** | Everything answers, but the reading is 20 minutes old or more | When a newer reading arrives |
| 6 | **Pump banner or system status**, e.g. *BG REQUIRED* | Nothing above applies and CareLink sends one | When CareLink stops sending it |
| — | nothing | Default | |

Rule 5 outranks rule 6: when the reading is stale, the pump banner is
exactly as old. The display's own low battery is not a message (0.14-0.20
had *Battery low - charge soon* here: it stood most of a day where pump
alarms appear and read as one); it is the battery icon's empty step with a
*!* to its right.

## The texts the display writes itself

Everything except the alarm texts (from `faults.cpp`) and the pump banners
(from CareLink) is the display's own wording:

| Text | Means | Shown when |
|---|---|---|
| *No sensor data since HH:MM* | The proxy works, CareLink has no current reading: sensor warm-up or lost signal, pump out of range of the phone, phone offline. Routine, clears itself. The time is that of the last reading | 3 polls in a row with an answer but no glucose value |
| *No sensor data for N days* | The same, past a day, where a clock time would be ambiguous | As above |
| *No sensor data* | The same, with no reading known, from a poll or the trend (or no valid clock), so no time to name | As above |
| *CareLink login needed* | The proxy answered with no data and its status page says *Valid token required*. Someone has to sign in again | 3 polls in a row |
| *Proxy has no data* | The proxy answered with an empty body and no reason: its own internet, a CareLink outage or error, a token refresh failing unnoticed. Not worded as one cause: it has several | 3 polls in a row |
| *No WiFi* | No WiFi network joined at all, plan A nor plan B. *Device & Network* shows WiFi *none* | 3 counted failures. The quick looks at 60/60/60/120 s after a failed join do not count |
| *Weak WiFi* | *No link to proxy* or *Update failed* (below) at a signal under -67 dBm, where *Device & Network* stops calling it *good*: the signal is the likely cause, moving the display the fix | As the fault it stands for |
| *Update failed - see Network* | The poll never finished: the display's watchdog cut it off after 3 minutes, or it crashed. At a good signal; under -67 dBm it reads *Weak WiFi* (the signal of the last poll that joined) | 3 in a row (each one counts) |
| *No link to proxy* | Joined the WiFi at a good signal, but no HTTP answer from the proxy; under -67 dBm it reads *Weak WiFi* | 3 polls in a row |
| *No new reading for …* | Everything answers but the reading does not move: the phone app, or a proxy stuck on one fetch | Reading 20 minutes old or more |
| *Pump suspended* | Plain words for the pump banner `DELIVERY_SUSPEND`, the only pump banner reworded. Others show as CareLink names them, underscores turned into spaces | Wherever a pump banner shows |
| *Unknown error code nnn* | A `faultId` missing from the fault table. Still an alarm, still beeps | Rule 1 |

### When CareLink says "no data" but has readings

CareLink sometimes sends `lastSG` as `sg 0`, `NO_DATA_FROM_PUMP` while real
readings keep arriving; the proxy then serves the newest of them if at most
10 minutes old ([carelink-api.md](carelink-api.md)). A real outage still
shows after 10 minutes.

### Why "since", not an age

The time is the last reading's own time stamp, never later than the upload
that carried it, kept from poll to poll (`lastGoodAt`, through deep sleep).
When the trend holds a newer reading than any poll brought (it reached
CareLink late, polls were missed, the board just started), that one is
taken. Not the age of
`lastConduitUpdateServerDateTime`: the phone keeps uploading without a
glucose value through a sensor gap, so that age stays under 5 minutes
however long the gap lasts.

### When a poll does not finish

A watchdog bounds every scheduled poll to 3 minutes (a switch session,
with a person at it, is not watched). When it fires, the board resets,
redraws the last reading at once without the network, and sleeps: a minute
after the first such poll, 5 minutes after more in a row. The last reading
survives the reset (`RTC_NOINIT_ATTR`), with the time it was taken.

### Please charge

On every scheduled wake and at power-on the display reads its battery
before the radio starts. Below 3.4 V it draws *Please charge* (an empty
battery with a plug, and *Last reading HH:MM*, no glucose value, so an old
number can never pass for a current one) and switches itself off. A
charger or the power button starts it again. A flick at a low battery
still shows the screens.

After a brownout reset (the battery could not carry the radio's start-up)
it draws the same screen, stops polling and checks the battery every 10 s
with the radio off, until 3.8 V: plugging in is answered within seconds.

*Device & Network* shows how the last poll went in its *Last poll* row:
*09:22 ok*, *no WiFi*, *no proxy*, *proxy empty*, *login*, or *cut off* for
an aborted one. Unlike the strip, it shows from the first poll that has the
problem, and together with *WiFi* and *Signal* it is where *see Network*
sends whoever reads the strip. *WiFi*, *Signal* and *IP* are those of the
last poll too, failed ones included (*none* when it joined nothing). The
debug screen's *LAST POLLS* has the last 8 polls.

## Three polls before a fault shows

Polls are 5 minutes apart. A fault is shown only on the third poll in a row
that has one (`LINK_FAULT_STREAK`), so one bad poll never raises a message
that is gone again before anyone reads it. A sensor gap builds up like this:

| Poll | Panel |
|---|---|
| 13:40 | *132 →*, the last reading |
| 13:45 | big *[132]*, with *13:40* right of *mg/dL*: streak 1 |
| 13:50, 13:55 | the same; the fault is confirmed at 13:55, without a message |
| 14:00 | 20 minutes: *---*, small *[132] 13:40*, and *No sensor data since 13:40* |
| later | the time stays, so a long gap reads as long; past a day, *for N days* |

When the proxy is the problem, the old number stays up for the first 10
minutes, without brackets or a message; only its time says it is old. That is the price of the rule, and it is deliberate.

## Alarms

- An alarm shows for 15 minutes from `lastAlarm.dateTime`. That field is
  **local wall-clock time**, not UTC; it is shifted back by the time zone
  for the age check and shown as it is.
- A low alarm drops once the reading is back above 70, a high alarm once it
  is below 180. With no reading (a gap) it stays for its full 15 minutes:
  the cautious side.
- An alarm the pump has cleared (the proxy marks it `"cleared": true`;
  CareLink dates it at the clearing, [carelink-api.md](carelink-api.md))
  shows on the first poll that carries it and is gone from the next, keyed
  by its `GUID`: one beep on the display, one sound on the desktop and the
  page. After a restart a cleared alarm in its window shows once more.
- When polls fail, the panel redraws from the last snapshot. Before every
  such redraw the alarm is checked again (`expire_alarm()`): dropped once a
  link fault is confirmed, or once past its 15 minutes, so an old alarm
  never hides *CareLink login needed*. Without a valid clock it stays.
- The buzzer gives one 400 ms beep at 2 kHz per poll while an alarm shows,
  before the panel redraws: about three beeps in a 15-minute window. Link
  faults and stale readings never beep.

## Outside the strip

| What | Rule |
|---|---|
| Big *[132]* | No current reading, from the first poll without one: the last one stands in, in brackets and without an arrow, until it is 20 minutes old (`LAST_READING_BIG_S`). Not while a new sensor warms up |
| *---* in place of the number | No current reading, and the last one is older than that or not known |
| *<40*, *>400* | Off the sensor's scale: CareLink sends no number then, only `SG_BELOW_40_MGDL` or `SG_ABOVE_400_MGDL` as `lastSG.sensorState`. A current reading, without an arrow |
| *13:40* right of *mg/dL* | When the reading shown was taken. *[132] 13:40* while the number is *---*; without the time past a day |
| The glucose band inverted | Reading above 180 or below 70, one in brackets too: a signal lost during a low is when it matters most. There is no red ink, so the whole band turns black |
| Big or small number | Any message in the strip shrinks the number to make room for two lines |
| Battery icon | Full from 3.9 V, half from 3.7 V. Hidden whenever the strip has a message: no room. Below 3.7 V empty, with a bold *!* to its right: hours, not days, left before *Please charge* (5-22 h in the run-downs). Silent |
| *Screen updated 09:55* | The time of this redraw. A time that stops moving means the display itself stopped |
| Trend screen: *No readings in 3 h* (or *12 h*) | A trend was fetched but holds no reading in the window shown |
| Trend screen: *No trend from proxy* | No trend fetched since the board started |
| Trend screen: *Proxy sends 3 h only* | The 12-hour view, with a proxy too old for `/carelink/trend12h`; the 3-hour view still works |

The strip holds two lines of DejaVu 18 when the text fits, else DejaVu 12;
anything longer is cut at the end of line two.

## Where the desktop and the page differ

- They have no WiFi join and no sleep cycle of their own, so never show
  *No WiFi*, *Weak WiFi* or *Update failed - see Network*; their own
  failed fetch is *No link to proxy*.
- They poll every minute, not every 5. *No link to proxy* waits for 3
  missed polls (3 minutes); the other messages show from the first poll
  that has them.
- The bottom row is *Now* and a running clock, not *Screen updated*.
- With *No link to proxy* confirmed they show the last reading in brackets
  (*---* after 20 minutes); the display keeps its last screen.
- They play a different sound for an alarm (`lastAlarm.type == "ALARM"`)
  than for an alert; the display has one beep for both.
