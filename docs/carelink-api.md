# CareLink Cloud API: notes

The API is undocumented. These notes are what the proxy depends on; read
them before changing auth or request logic.

## Access

`proxy/carelink_client2.py` uses the CareLink care-partner app's API (the
Nightscout community's work, e.g.
[CareLinkJavaClient](https://github.com/benceszasz/CareLinkJavaClient)):

0. A browser login (`carelink_carepartner_api_login.py`) gives
   `access_token`, `refresh_token` and `mag-identifier`; the region's base
   URLs come from `GET https://clcloud.minimed.eu/connect/carepartner/v11/discover/android/3.3`.
1. `GET /api/carepartner/v2/users/me`: the account's **role**.
2. For `CARE_PARTNER` / `CARE_PARTNER_OUS` only:
   `GET /api/carepartner/v2/links/patients`, the linked patient (the first
   one is used).
3. `POST /connect/carepartner/v11/display/message` with
   `{"username", "role": "carepartner", "patientId"}`, or `"role":
   "patient"` without a patient id for `PATIENT` / `PATIENT_OUS`: the last
   24 hours. **Get the role wrong and you get no data, not an error.**
4. Refresh at the token endpoint of the SSO config; the refresh token
   rotates and expires if unused for about a week.

- The patient's and the care partner's accounts must share a country.
- **One live session per care-partner account**: a new login invalidates
  the others, visibly only at their next refresh.
- The login redirects to `com.medtronic.carepartner:/sso?code=…`, which
  only an intercepting proxy below the browser can catch (selenium-wire).

## Fields

| Field | Values |
|---|---|
| `sensorState` | `NO_ERROR_MESSAGE`, `WARM_UP`, `CALIBRATION_REQUIRED`, `SG_BELOW_40_MGDL`, `CHANGE_SENSOR`, `NO_DATA_FROM_PUMP`, ... |
| `lastSGTrend` | `NONE`, `UP`, `DOUBLE_UP`, ... |
| `therapyAlgorithmState.autoModeShieldState` | `AUTO_BASAL`, `SAFE_BASAL` (with `safeBasalDuration`, minutes), `FEATURE_OFF` |
| `activeInsulin` | `{"amount": 1.6, "datetime": "<local>", ...}` |
| `reservoirRemainingUnits`, `reservoirLevelPercent`, `reservoirAmount` | units left, %, size |
| `maxAutoBasalRate`, `maxBolusAmount` | U/h, U |
| `basal` | `null` in auto mode |
| `pumpSuspended`, `pumpBannerState` | delivery stopped; banners such as `DELIVERY_SUSPEND` |

**Timestamps are local wall-clock time without an offset** (`lastAlarm.dateTime`,
`sgs[].timestamp`, `markers[].timestamp`); epochs
(`lastConduitUpdateServerDateTime`, ms) are UTC. Age is computed from
epochs.

`docs/carelink-data.ods` describes the JSON the proxy serves.

## Findings the proxy corrects

**`lastSG` can be a "no data" entry while readings keep coming.** Now and
then `sgs` gets real readings every 5 minutes but ends with an off-grid
`{"sg": 0, "sensorState": "NO_DATA_FROM_PUMP", ...}`, and `lastSG` is that
entry (once for 35 minutes, hiding a rise to 214). In `nohistory` the proxy
serves the newest real reading as `lastSG` (`"filledFrom": "sgs"`) if it is
at most 10 minutes older (`last_sg_from_history()`). An off-scale entry
(below) counts as a reading there, or the value before a severe low would be
served as the current one.

**Off the sensor's scale there is no number**: `sg` is 0 and `sensorState`
`SG_BELOW_40_MGDL` or `SG_ABOVE_400_MGDL`. The frontends show *<40* and
*>400*; the trend has a gap there.

**`faultId` has no leading zeros**: `"84"`, while the fault tables have
`084` (*Pump Battery Removed*). All three frontends pad to three digits
before the lookup.

**A cleared alarm stays in `lastAlarm`, dated when it was cleared**, so a
15-minute window counted from the clearing kept a dealt-with alert up. The
proxy adds `"cleared": true` when `clearedNotifications` holds the same
notification (`referenceGUID`, or `GUID`, or `faultId` and `dateTime`) and
`activeNotifications` does not (`alarm_cleared()`).

**CareLink keeps only the last few notifications** (4-5) in
`notificationHistory`. The proxy logs its own (`alarmlog.json` beside the
token, up to 50; one entry per `faultId` and `triggeredDateTime`, the
cleared version replacing the active one) and serves the newest 10 as
`alarmHistory`.

`/carelink` always stays as CareLink sent it; the corrections are in
`nohistory` only.

## Markers (meals, boluses, basal)

The last 24 hours of events, in the full `/carelink` only; `timestamp`
local, values in `data.dataValues`, several as strings:

| `type` | Per day | Values |
|---|---|---|
| `INSULIN` | 30-55 | `programmedFastAmount`, `deliveredFastAmount`, `completed`, `bolusType` (`FAST`; extended and dual-wave not yet seen), `activationType`: `RECOMMENDED` (bolus wizard) or `AUTOCORRECTION` |
| `AUTO_BASAL_DELIVERY` | 115-140 | auto mode's micro-basal for 5 minutes: `bolusAmount`, `maxAutoBasalRate` |
| `MEAL` | ~10 | `amount`, grams; same timestamp as its wizard bolus |
| `LOW_GLUCOSE_SUSPENDED`, `AUTO_MODE_STATUS`, `CALIBRATION` | rare | |

`/carelink/events` maps them: `RECOMMENDED` and any other activation type
to `BOLUS`, `AUTOCORRECTION` to `CORRECTION`, `AUTO_BASAL_DELIVERY` to
`BASAL`; amounts delivered (fast plus extended), nothing-delivered entries
left out (`get_events()`). CareLink leaves basal slots out (134 of 288 one
day, one gap of nearly two hours), so an empty slot proves nothing. No such
markers outside auto mode.
