# What the display says, and why

Every message the main screen can show in its bottom strip, which one wins
when several apply, what triggers each and when it clears. It describes the
Core Ink firmware; `desktop/minimed_desktop.py` and the proxy's `/display`
page apply the same rules (CLAUDE.md, "The contract between the two
halves"), with the differences listed at the end.

For households, [manual.md](manual.md) lists the messages and what to do.
For support at a distance, [runbook.md](runbook.md), "Reading a fault from a
distance", maps each message to the link in the chain that broke.

## One strip, one message

The strip at the bottom of the *Glucose* screen shows one message. The
firmware takes the first rule that matches, in this order
(`draw_main_screen()` in `screens.cpp`):

| # | Shows | When | Clears |
|---|---|---|---|
| 1 | **Pump alarm**, e.g. *Low Sensor Glucose (14:05)* | `lastAlarm` less than 15 minutes old, with a `faultId`. Text from the fault table; the time in brackets is when it happened | 15 minutes after the alarm; a low alarm once the reading is above 70, a high alarm once it is below 180; one cleared on the pump at the next poll; or a confirmed link fault |
| 2 | **The pump's own banner**, e.g. *Pump suspended* | No reading confirmed, the pump in range of the phone, and CareLink sends a pump banner: that banner is the reason, so it wins over *No sensor data* | When the banner goes or a reading returns |
| 3 | ***No sensor data since 13:40*** | No reading confirmed (3 polls), a reading seen since the board started | On the first poll with a reading |
| 4 | **Link fault**: *No WiFi*, *Weak WiFi*, *Update failed - see Network*, *No link to proxy*, *CareLink login needed*, *Proxy has no data*, or plain *No sensor data* | The fault confirmed (3 polls) | On the first poll that gets data again |
| 5 | ***No new reading for 25 min*** | Everything answers, but the reading is 20 minutes old or more | When a newer reading arrives |
| 6 | ***Battery low - charge soon*** | The display's battery under 3.7 V at rest: the battery icon's empty step, same threshold and hysteresis. Display only, silent | Charged to 3.74 V (the icon's step up) |
| 7 | **Pump banner or system status**, e.g. *BG REQUIRED* | Nothing above applies and CareLink sends one | When CareLink stops sending it |
| — | nothing | Default | |

Rule 5 outranks rule 7 on purpose: when the reading is stale, the pump
banner is exactly as old. Rule 6 sits under everything that says the number
on screen cannot be trusted and over the pump's banner: in the 2026-12-10
run-down it would have shown 22.5 h and 5.4 h before *Please charge* at
3.4 V (3.6 V would have given 4.1 h and 2.3 h).

## The texts the display writes itself

Everything except the alarm texts (from `faults.cpp`) and the pump banners
(from CareLink) is the display's own wording:

| Text | Means | Shown when |
|---|---|---|
| *No sensor data since HH:MM* | The proxy works, CareLink has no current reading: sensor warm-up or lost signal, pump out of range of the phone, phone offline. Routine, clears itself. The time is that of the last reading | 3 polls in a row with an answer but no glucose value |
| *No sensor data for N days* | The same, past a day, where a clock time would be ambiguous | As above |
| *No sensor data* | The same, with no reading seen since the board started (or no valid clock), so no time to name | As above |
| *CareLink login needed* | The proxy answered with no data and its status page says *Valid token required*. Someone has to sign in again | 3 polls in a row |
| *Proxy has no data* | The proxy answered with an empty body and gave no reason: its own internet, a CareLink outage or failed request, a token refresh failing unnoticed, or (reported, not yet logged) the pump out of range of the phone for a long time. Deliberately not worded as one cause: it has several | 3 polls in a row |
| *No WiFi* | No WiFi network joined at all, plan A nor plan B. *Device & Network* shows WiFi *none* | 3 counted failures. The quick looks at 60/60/60/120 s after a failed join do not count |
| *Weak WiFi* | *No link to proxy* or *Update failed* (below), at a signal under -67 dBm, where *Device & Network* stops calling it *good*: then the signal is the likely cause, and moving the display closer to the router the fix. 2026-12-11: at -72 dBm a board joined, got an address and lost the replies for 20 minutes while the proxy answered everyone else | As the fault it stands for |
| *Update failed - see Network* | The poll never finished: the display's watchdog cut it off after 3 minutes, or it crashed. At a good signal; under -67 dBm it reads *Weak WiFi* (the signal of the last poll that joined) | 3 in a row (each one counts) |
| *No link to proxy* | Joined the WiFi at a good signal, but no HTTP answer from the proxy; under -67 dBm it reads *Weak WiFi* | 3 polls in a row |
| *Battery low - charge soon* | The display's own battery is under 3.7 V at rest: hours, not days, left before *Please charge*. Never beeps | Rule 6 |
| *No new reading for …* | Everything answers but the reading does not move: the phone app, or a proxy stuck on one fetch | Reading 20 minutes old or more |
| *Pump suspended* | Plain words for the pump banner `DELIVERY_SUSPEND`, the only pump banner reworded. Others show as CareLink names them, underscores turned into spaces | Wherever a pump banner shows |
| *Unknown error code nnn* | A `faultId` missing from the fault table. Still an alarm, still beeps | Rule 1 |

### When CareLink says "no data" but has readings

CareLink sometimes sends `lastSG` as an entry with `sg 0` and
`NO_DATA_FROM_PUMP` while real readings keep arriving in its history. The
proxy then serves the newest of those readings, if it is at most 10 minutes
old, so the displays show it and not *No sensor data*
([carelink-api.md](carelink-api.md), at the end). A real outage still shows:
once no new reading has come for 10 minutes, the entry passes through.

### Why "since", not an age

The time comes from the last upload that carried a glucose value, kept from
poll to poll (`lastGoodAt`, kept through deep sleep like the bracketed last
value). It is deliberately not the age of `lastConduitUpdateServerDateTime`:
the phone keeps uploading without a glucose value through a sensor gap, so
that age stays under 5 minutes however long the gap lasts. Until 0.7 the
display showed it, and read *No sensor data (1 min)* fifteen minutes into a
gap.

### When a poll does not finish

Every wake starts by wiping the panel white and draws only at the end. A
wake that stopped half-way used to leave a blank panel and a board that
never slept again; it happened once, on 2026-11-27, at a spot with a WiFi
signal of -88 dBm. Now a watchdog bounds every scheduled poll to 3 minutes
(a toggle session, with a person at the switch, is not watched). When it fires, the board resets, finds the reason,
redraws the last reading at once, without the network, and sleeps: a minute
after the first such poll, the ordinary 5 minutes after more in a row. The
last reading survives the reset (`RTC_NOINIT_ATTR`); its *Updated … ago*
row keeps counting.

### Please charge

Before the battery gives out: on every scheduled wake (and at power-on) the
display reads its battery before the radio starts. Below 3.4 V it draws the
screen described below and switches itself off, without polling. Two
boards run down on purpose (2026-12-10) gave their last poll at 3.05 and
3.14 V, and reached 3.4 V one to two hours before that. Off, the board
draws next to nothing and the panel keeps the message; a charger (or the
power button) starts it as from power-on, and above 3.4 V it polls as
usual. A flick at a low battery still shows the screens; the next poll
catches it.

A brownout reset (the fallback, should a battery sag faster than the
5-minute check) is different: the battery could not carry the WiFi
radio's start-up, and trying again would only repeat it. The display then
draws a screen of its own in place of the main screen: an empty battery
with a plug, *Please charge*, and *Last reading HH:MM* (no glucose value,
so an old number can never pass for a current one). It stops polling and
checks the battery every 10 s, with the radio off and without touching the
panel. At 3.8 V or more it polls again; the board cannot sense USB, but a
charger lifts the voltage at once, so plugging in is answered within
seconds. If the battery runs out first, the panel keeps the message (e-paper
needs no power to hold it), and plugging in starts the board as from
power-on.

*Device & Network* shows how the last poll went in its *Last poll* row:
*09:22 ok*, *no WiFi*, *no proxy*, *proxy empty*, *login*, or *cut off* for
an aborted one. Unlike the strip, it shows from the first poll that has the
problem, and together with *WiFi* and *Signal* it is where *see Network*
sends whoever reads the strip. *WiFi*, *Signal* and *IP* are those of the
last poll too, failed ones included (*none* when it joined nothing); before
0.10 only a poll that brought data updated them. The debug screen's second
page, *LAST POLLS*, has the last 8 polls.

## Three polls before a fault shows

Polls are 5 minutes apart. A fault is shown only on the third poll in a row
that has one (`LINK_FAULT_STREAK`), so one bad poll never raises a message
that is gone again before anyone reads it. A sensor gap builds up like this:

| Poll | Panel |
|---|---|
| 13:40 | *132 →*, the last reading |
| 13:45 | *---* with *[132]*, no message: streak 1 |
| 13:50 | the same: streak 2 |
| 13:55 | *No sensor data since 13:40*: confirmed |
| later | the time stays, so a long gap reads as long; past a day, *for N days* |

For those first 10 minutes only the *Updated … ago* row says anything is
wrong; when the proxy is the problem, the old number stays up with no
message at all. That is the price of the rule, and it is deliberate.

## Alarms

- An alarm shows for 15 minutes from `lastAlarm.dateTime`. That field is
  **local wall-clock time**, not UTC; it is shifted back by the time zone
  for the age check and shown as it is.
- A low alarm drops once the reading is back above 70, a high alarm once it
  is below 180. With no reading (a gap) it stays for its full 15 minutes:
  the cautious side.
- An alarm the pump has cleared shows on the first poll that carries it
  and is gone from the next (one beep on the display, one sound on the
  desktop and the page). CareLink keeps such an alarm as `lastAlarm`, with
  `dateTime` set to the moment it was **cleared**, so the 15-minute window
  alone kept a finished *BG Required* up until 15 minutes after the patient
  had dealt with it (2026-12-01). The proxy marks it `"cleared": true`
  (docs/carelink-api.md); a frontend drops it once an earlier poll carried
  the same notification (its `GUID`). An alarm seen while still active is
  therefore dropped at the first poll after it was cleared. After a restart
  a cleared alarm in its window shows once more.
- When polls fail, the panel redraws from the last snapshot. Before every
  such redraw the alarm is checked again (`expire_alarm()`): dropped once a
  link fault is confirmed, or once past its 15 minutes. Without that, an
  alarm raised just before the token expired hid *CareLink login needed*
  until a fetch worked again (fixed in 0.7). Without a valid clock the alarm
  stays.
- The buzzer gives one 400 ms beep at 2 kHz per poll while an alarm shows,
  before the panel redraws: about three beeps in a 15-minute window. Link
  faults and stale readings never beep.

## Outside the strip

| What | Rule |
|---|---|
| *---* in place of the number | No current reading. From the first poll without one, without waiting for the streak |
| *[132]* right of *mg/dL* | The last real reading, in brackets so it never passes for a current one. Only while the number is *---* |
| The glucose band inverted | Reading above 180 or below 70. There is no red ink, so the whole band turns black |
| Big or small number | Any message in the strip shrinks the number to make room for two lines |
| Battery icon | Full from 3.9 V, half from 3.7 V. Hidden whenever the strip has a message: no room. Below 3.7 V the strip says *Battery low - charge soon*, so the empty step is said in words |
| *Updated 4 min ago \| 09:55* | The age of the reading, then the time of this redraw. A clock that stops moving means the display itself stopped |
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
- They learn the time of the last reading only from a reading they fetched
  themselves. Started during a gap, they show plain *No sensor data* until
  the first reading.
- They play a different sound for an alarm (`lastAlarm.type == "ALARM"`)
  than for an alert; the display has one beep for both.
