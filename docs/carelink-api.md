# Carelink Connect API

## Random notes from Github



### Discussion

https://github.com/nightscout/minimed-connect-to-nightscout/issues/11



### API endpoints

1. `https://carelink.minimed.com/patient/users/me/profile` provides profile information, critically a field called `username` (presumably the same as what was used to log in?)
2. `https://carelink.minimed.com/patient/countries/settings?countryCode=us&language=en` fetching this url provides an object with property `blePereodicDataEndpoint`, in this case: `blePereodicDataEndpoint: "https://clcloud.minimed.com/connect/v2/display/message" `
3. `https://carelink.minimed.com/patient/users/me` fetching this URL after authorized provides a `role` == `CARE_PARTNER` in the case I'm looking at.
4. `POST` to `https://clcloud.minimed.com/connect/v2/display/message` with a payload of eg `{ username: "loginuser", role: "carepartner" }` finally gives us all the data we expect
5. In the US, role can be `PATIENT`, and in EU, it may be `PATIENT_OUS` when fetching from `/me`.

 

### User roles

I see: there are patient roles and then "Care Partner" roles.  Care  partner roles must post their authorized role and username to the `blePereodicDataEndpoint` to get data, otherwise patients can poll their own `/patient/connect/data?cpSerialNumber=NONE&msgType=last24hours&requestTime=`?  That's my current theory, anyway. I still don't quite understand the Careportal Partner vs Connect Patient concepts fully.  https://www.youtube.com/watch?v=whTzTItL_i0

in addition there seem to be a whole host of rules attached to these roles.  I can see at least `PATIENT`, `PATIENT_OUS`, and `CARE_PARTNER` and that the behavior is different.  It looks like patients cannot  access real-time web carelink display unless the mobile app is enabled  and installed and linked to the account.
 However, the carelink patient credentials cannot be used in the app.   Rather, in order to activate the mobile app, you must sign up for a new  carepartner credentials in the mobile app, and only in the mobile app.   From what I can see, it's not possible to create a carepartner in  carelink web portal?

This is part of what confuses me, there is a way to link different  accounts together for the purposes of sharing.  It looks like the  minimum path in order to "share with yourself" is to create both  carepartner credentials as well as patient carelink credentials.  It's  important to note that these credentials require different behaviors.  mmconnnect only works with "patient carelink credentials", and doesn't  yet know how to use carepartner credentials.  It looks like the  self-patient carelink credential access is mediated by installation of  the mobile and linking the new carepartner account to an existing  careportal patient account.  According to the youtube video, a similar  flow is required for each carepartner.

There are other rules as well, it looks like the countrycode matters  quite a bit: the patient careportal and carepartner accounts must share  the same countrycode.  Medtronic only supports Followers inside the same country.

Finally, the new Carelink interfaces include mock or stub responses  on some endpoints, it looks like specifically aimed at preventing things depending on the results from crashing while yielding no data.  We'll  need continued analysis to really gather the full requirements.

Right now it looks like the most reliable mechanism is going to be:

- use credentials in 5 step process to establish initial cookie/token

- lookup 

  ```
  /patient/users/me
  ```

   to find the  

  ```
  role
  ```

   is set to 

  ```
  CARE_PARTNER
  ```

  .

  - if `role == 'CARE_PARTNER` then `GET` `/patient/countries/settings?countryCode=us&language=en` with correct parameters and set the json url to the result of the property `blePereodicDataEndpoint` in the response.
  - else set the json url to `/patient/connect/data` ( role should be `PATIENT` or `PATIENT_OUS`)
  - fetch data using json url
  - refresh token using token url

It looks like an approach like this should work more consistently  without worrying as much about which credentials are used, so long as  the countrycode matches.  Unfortunately, attempting all country codes  could result in locking accounts or worse, so users will need to know  and correctly indicate the countrycode of the original patient account  at multiple points in the workflow.



### Summary

CareLink uses OAuth since June 2020, which was implemented in minimed-connect-to-nightscout: [#2](https://github.com/nightscout/minimed-connect-to-nightscout/pull/2)

I have also used the same method in the CareLink Follower xDrip+  datasource although I still haven't implemented the refresh token (I  always do a new login, when the old token is not working anymore): [NightscoutFoundation/xDrip#1649](https://github.com/NightscoutFoundation/xDrip/pull/1649)

The difference with the new devices is that the data of the last 24 hours is not provided anymore by the `/patient/connect/data` endpoint of CareLink MiniMed servers, but by the `blePereodicDataEndpoint` in the country settings response of the `/patient/countries/settings` CareLink MiniMed endpoint.
 The information for pulling the US data was already provided by Ben in his previous comments:
 [#11 (comment)](https://github.com/nightscout/minimed-connect-to-nightscout/issues/11#issuecomment-774228928)
 [#11 (comment)](https://github.com/nightscout/minimed-connect-to-nightscout/issues/11#issuecomment-774511043)
 This pull logic is based on the US version of the online CareLink Connect webapp, which works with 770G pumps.

The last open question was just how it works outside the US, because  the online CareLink Connect webapp doesn't support the new pumps, it  still uses the old `/patient/connect/data` endpoint. It turned out, that `blePereodicDataEndpoint` information is also provided by the `/patient/countries/settings` endpoint outside the US too and it also works: the endpoint provides the data of the last 24 hours of the new 7xxG pump models.



### Implementation

#### Java

https://github.com/benceszasz/CareLinkJavaClient



### Data fields

| Field                                     | Value                                                        |
| ----------------------------------------- | ------------------------------------------------------------ |
| timeToNextCalibHours                      | 0,1,...,12                                                   |
| timeToNextCalibrationMinutes              | 0,1,2,...                                                    |
| sensorState                               | "CALIBRATION_REQUIRED", "SG_BELOW_40_MGDL","DO_NOT_CALIBRATE","CHANGE_SENSOR",WARM_UP","NO_ERROR_MESSAGE" |
| calibStatus                               | "DUENOW", "LESS_THAN_TWELVE_HRS"                             |
| lastSGTrend                               | "NONE","UP","DOUBLE_UP",...                                  |
| bgUnits                                   | "MGDL", "MMOL"?                                              |
| therapyAlgorithmState/autoModeShieldState | "FEATURE_OFF","AUTO_BASAL","SAFE_BASAL" (when waiting for calibration) |
| therapyAlgorithmState/safeBasalDuration   | minutes to exit from auto                                    |

### `lastSG` can be a "no data" entry while readings keep coming

Seen 2026-11-21 (an hour) and 2026-11-22 (35 minutes, and for a single
upload about once an hour in between), on two proxies with the same patient:
`sgs` kept getting real readings every 5 minutes (`NO_ERROR_MESSAGE`,
`isBackfill: false`), but ended with an extra entry off the 5-minute grid,
about three minutes after the newest reading:

```
{"sg": 0, "sensorState": "NO_DATA_FROM_PUMP", "timestamp": "2026-11-22T12:41:01"}
```

and `lastSG` was that entry. Pump and phone both reported in range;
`lastSGTrend` was `NONE`. Anything that reads `lastSG` alone shows no reading
while the glucose is known. The proxy therefore serves, in `nohistory` only,
the newest real `sgs` reading as `lastSG` (with `"filledFrom": "sgs"`) when
`lastSG` has this `sensorState` and that reading is at most 10 minutes older
than it (`last_sg_from_history()`). `/carelink` stays as CareLink sent it.
Cause on the pump or phone side unknown.

### `lastAlarm.faultId` is a plain number

CareLink sends `faultId` without leading zeros: `"84"`, not `"084"`. The
fault tables (`firmware/minimed-coreink/faults.cpp`, copied to the desktop and
the page) keep three digits, so until 2026-11-29 every code below 100 showed
as *Unknown error code NN*. Seen during a pump battery change:

```json
"lastAlarm": {"faultId": "84", "type": "ALARM", "dateTime": "2026-11-29T12:12:41", ...}
```

`084` is *Pump Battery Removed. Replace Battery*. All three frontends now pad
a one- or two-digit id to three digits before the lookup (`pad_id()`,
`norm_fault_id()`, `normFaultId()`); the tables stay as they are.

### `notificationHistory` and the proxy's `alarmHistory`

The full record carries `notificationHistory` with `activeNotifications` and
`clearedNotifications`; on 2026-11-29 the cleared list held the last 5, each
with `faultId`, `dateTime` (local wall clock), `type` (`ALARM` or `ALERT`),
`triggeredDateTime` and a `cleared` block. `nohistory` drops the whole
object but serves `alarmHistory` instead, newest first, as `{"faultId",
"dateTime", "type"}`. CareLink holds only the last few (5 that day, 4 on
2026-12-02), so since 2026-12-02 the proxy keeps its own log
(`alarmlog.json` beside the token file, up to 50) and serves the newest 10
from it. One notification is one entry, keyed by `faultId` and
`triggeredDateTime` (its `dateTime` moves to the clearing time once it is
cleared); the cleared version replaces the active one. The display's *LAST ALARMS* screen reads
it. Seen that day after a battery change: 84, 58, 84 (12:12), 104 (11:36),
802 (the evening before).

### A cleared alarm stays in `lastAlarm`, dated when it was cleared

`lastAlarm` does not go away when the pump's notification is cleared. Its
`dateTime` is then the moment of clearing, not when it was raised. Seen on
2026-12-01: *BG Required* raised at 23:05:00 (`triggeredDateTime`), cleared
at 23:15:41, served as

```json
"lastAlarm": {"faultId": "831", "GUID": "B2090000-...", "dateTime": "2026-12-01T23:15:41", "type": "ALERT", ...}
```

and in `clearedNotifications` as `{"faultId": "831", "referenceGUID":
"B2090000-...", "dateTime": "2026-12-01T23:15:41", "triggeredDateTime":
"2026-12-01T23:05:00", "cleared": {"by": "UNKNOWN", "time":
"2026-12-01T23:15:41"}, ...}`, with `activeNotifications` empty. A low alarm
(802) that evening was the same: raised 17:39:33, cleared 28 s later, dated
17:40:01. The frontends' 15-minute window counted from the clearing, so a
finished alert stayed up 15 more minutes.

The proxy therefore adds `"cleared": true` to `lastAlarm` in `nohistory`
when `clearedNotifications` holds an entry whose `referenceGUID` (or `GUID`,
or `faultId` and `dateTime`) is that alarm's, and `activeNotifications`
does not (`alarm_cleared()`). `/carelink` stays as CareLink sent it. The
frontends show a cleared alarm on the first poll that carries it and drop
it from the next (docs/display-messages.md, *Alarms*). Not yet seen: what
`lastAlarm` looks like while the notification is still active.

### Insulin

Seen on 2026-11-29 on a 780G in auto mode (care-partner account, EU). The
values are examples from that day.

**Current values, in `patientData` (and so in `nohistory`):**

| Field | Example | Meaning | Used |
|---|---|---|---|
| `activeInsulin` | `{"amount": 1.6, "datetime": "2026-11-29T20:59:38", "kind": "INSULIN", "precision": "THOUSANDS"}` | insulin still acting (insulin on board), with the pump's local time | *Act. insulin* on all three frontends |
| `reservoirRemainingUnits` | `273.4` | units left in the reservoir | *Reservoir* on the desktop and the page; the display's Pump screen |
| `reservoirAmount` | `300` | the reservoir's size, units | no |
| `reservoirLevelPercent` | `91` | how full it is, % | the display's Pump screen |
| `maxAutoBasalRate` | `0.3592` | the highest basal rate auto mode may give, U/h | no |
| `maxBolusAmount` | `15.0` | the pump's bolus limit, U | no |
| `basal` | `null` | empty in auto mode (no fixed basal profile running) | no |
| `therapyAlgorithmState` | `{"autoModeShieldState": "AUTO_BASAL", "safeBasalDuration": 0, ...}` | auto mode on (`AUTO_BASAL`), safe basal (`SAFE_BASAL`, with minutes left) or off (`FEATURE_OFF`) | only to decide whether the trend arrow means anything |
| `pumpSuspended` | `false` | delivery stopped | through the pump banner (*Pump suspended*) |

**The last 24 hours, in `markers` (only in the full `/carelink`; `nohistory`
drops it).** One entry per event, `timestamp` in the pump's local time, the
numbers in `data.dataValues`, several of them as strings. That day: 178
entries from 20:59 one evening to 20:59 the next.

| `type` | Count that day | `data.dataValues` |
|---|---|---|
| `INSULIN` | 29 | one bolus: `programmedFastAmount`, `deliveredFastAmount` (strings, units), `completed`, `bolusType` (all `FAST` that day), `insulinType` (`UNKNOWN`), and `activationType`: `AUTOCORRECTION` (22, the pump's own correction boluses, e.g. 0.1 U) or `RECOMMENDED` (7, given through the bolus wizard, e.g. 4 U with a meal) |
| `AUTO_BASAL_DELIVERY` | 140 | auto mode's micro-basal, about every 5 minutes: `bolusAmount` (e.g. 0.025 U) and `maxAutoBasalRate`; 4.13 U in total that day |
| `MEAL` | 7 | carbohydrates entered: `amount` in grams (e.g. 84) |
| `LOW_GLUCOSE_SUSPENDED` | 1 | `deliverySuspended` (true/false) |
| `AUTO_MODE_STATUS` | 1 | no values that day |

Totals that day: 12.38 U in boluses plus 4.13 U auto basal. Extended or
dual-wave boluses (`deliveredExtendedAmount`) did not occur, so their shape
is not known. The proxy serves `MEAL`, `INSULIN` and `AUTO_BASAL_DELIVERY` at `/carelink/events`
(`get_events()`), for the meal and bolus lanes of the desktop's and the
page's charts: `RECOMMENDED` (and any other activation type, a manual
bolus included) as `BOLUS`, `AUTOCORRECTION` as `CORRECTION`, the amount
delivered (fast plus extended), entries with nothing delivered left out.
`AUTO_BASAL_DELIVERY` as `BASAL` (`bolusAmount`, for the 5 minutes from
its time). CareLink leaves 5-minute slots out: on 2026-12-02 there were 134
in 24 hours of 288, one gap of nearly two hours (19:54-21:44) among them,
so an empty slot on the chart is no proof that nothing was delivered.
Outside auto mode there are no such markers, and `basal` (empty in auto
mode) has not been seen filled yet; nothing is drawn then.
A wizard bolus and its meal carry the same timestamp, to the second; that
day 2026-12-02 matched the CareLink app's own chart, event for event. The
other markers are not used.

