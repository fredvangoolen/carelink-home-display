# A history store on the proxy (proposal)

**Status: decided and built 2026-12-03** (see *Decisions*): the
recommendations, with the whole store an option when a Pi is provisioned
(`HISTORY=1`), off by default. Code: `proxy/carelink_history.py`; setup:
*Setting it up*, below. Not yet run on a Pi (docs/testing.md).

## Why

CareLink's care-partner feed, the one the proxy reads, holds only the last
24 hours. Whatever is not kept is gone. That includes every gap: a dead
token, a power cut or a proxy restart loses those hours for good. To build
up a record that could one day train or tune an algorithm (dosing patterns,
meal responses, hypo prediction), the proxy has to keep what it fetches.

This proposal covers what to keep, where and how to keep it safely, and what
it costs. It does not cover analysis, serving the history to anyone, or
uploading it anywhere.

## What CareLink gives

Measured on 2026-12-03 from one live answer of the full `/carelink` (a 780G
in auto mode, care-partner account, EU). One answer is 150 KB of JSON (6.8 KB
gzipped). A new one arrives every 5 minutes, at each upload from the phone.

| Part | Per answer | What it is | Keep? |
|---|---|---|---|
| `sgs` | 288 entries | sensor glucose every 5 min for 24 h: `sg`, `sensorState` (e.g. `SG_BELOW_40_MGDL`), `isBackfill`, local `timestamp` | **yes**, the core |
| `markers` | ~180 | events of 24 h, see below | **yes**, the core |
| `notificationHistory` | ~6 | active and cleared alarms and alerts: `faultId`, `type`, `triggeredDateTime`, `cleared.time`, `additionalInfo.sg`, GUIDs | yes |
| `lastAlarm` | 1 | the newest notification | yes (via the above) |
| `limits` | ~2 | the alert limits in force (low 65, high 250) and when | yes |
| current state | ~60 fields | active insulin, reservoir, pump battery, auto-mode state (`therapyAlgorithmState`), safe-basal minutes, suspended, in-range flags, sensor and calibration state, sensor hours left, pump banners, `maxAutoBasalRate`, `maxBolusAmount`, 24-h statistics | yes, one row per upload |
| devices | 3 | pump model, firmware and serial; sensor model, firmware and serial; phone app id | model and firmware yes, serials only hashed |
| identity | 2 | the patient's first and last name | **no** |
| `views`, `resourceValues`, `metadata` | half the bytes | the app's icons and display strings | no (only in the raw archive) |

The `markers` that day:

| `type` | Per day | Values |
|---|---|---|
| `AUTO_BASAL_DELIVERY` | 115-140 | auto mode's micro-basal for the next 5 minutes (`bolusAmount`, `maxAutoBasalRate`) |
| `INSULIN` | 40-55 | a bolus: `activationType` (`RECOMMENDED` wizard, `AUTOCORRECTION`, presumably `MANUAL`), `bolusType`, programmed and delivered amounts, `completed` |
| `MEAL` | ~10 | carbohydrates entered, grams |
| `LOW_GLUCOSE_SUSPENDED`, `AUTO_MODE_STATUS`, `CALIBRATION` | rare | state changes |

**What it does not give**, and an algorithm would want:

- The pump settings: carb ratios, insulin sensitivity, target, active
  insulin time. These are also not available when they change.
- The bolus wizard's inputs (BG used, active insulin subtracted, carb ratio
  applied). Only the result is sent.
- Basal rates in manual mode (`basal` is empty in auto mode, and a filled
  one has not been seen yet).
- Exercise, temporary targets, illness, sensor raw signal.

Some of this is in CareLink's own report export (CareLink Personal, the
patient's account). Not checked yet; see *Decisions*, 4.

## Properties of the data that the design must respect

1. **Overlapping windows.** Each answer repeats 24 h, so the same reading
   comes in 288 times. Rows are keyed by their natural identity (time and
   kind), and a later copy updates the stored one.
2. **Values change after first sight.** A reading can arrive later as
   backfill (`isBackfill`). A bolus can be `completed: false` and then
   `true`. Keep `first_seen` and `last_seen` per row, plus the raw answers,
   so that any change can be traced.
3. **Local wall-clock time without an offset** (docs/carelink-api.md). Store
   the timestamp exactly as sent, plus a derived UTC time from the Pi's
   time zone. In the autumn's repeated hour the UTC is ambiguous: store
   `NULL` and set a flag rather than guess. This is the part of the project
   that has produced silent wrong answers before.
4. **The fields drift.** CareLink changes shapes without notice (the
   `lastSG` marker, `cleared`). The raw answers are kept, so the tables can
   be rebuilt from them with a better parser later.

## Database: SQLite

| Option | For | Against |
|---|---|---|
| **SQLite** (recommended) | in Python's standard library, as the rest of the proxy; one file; no server, no port, no password to manage; WAL mode survives a power cut; 3.46 on the Pi | one writer (the proxy is the only one) |
| PostgreSQL / TimescaleDB | rich time-series queries | a server and a network port on a 2 GB Pi, more to secure and upgrade, for a few hundred rows a day |
| InfluxDB | made for time series | events with structure fit badly, not in Debian's stable set, another service |
| JSON files per day | simplest | no deduplication, no queries |

**Two files**, both in `/var/lib/carelink/` (root only, as the token):

- `history.db`: the tables below, without names and with hashed serials.
  This is the file analysis works on, and the one that could be shared one
  day after review.
- `raw.db`: every distinct CareLink answer, gzipped. The safety net, from
  which `history.db` can be rebuilt. It contains the name, so it is never
  shared.

**Size.** 288 answers a day at 6.8 KB is 2 MB a day, 0.7 GB a year raw. The
tables add about 500 rows a day, a few tens of MB a year. The SD card has
21 GB free. Writes are about one per 5 minutes, which adds little wear.

## Schema

```sql
-- history.db  (PRAGMA journal_mode=WAL; PRAGMA foreign_keys=ON)

CREATE TABLE meta (key TEXT PRIMARY KEY, value TEXT);
-- schema_version, time_zone ('Europe/Brussels'), created, device_salt (for the hashes)

-- One row per CareLink upload stored (not per poll: repeats are skipped).
CREATE TABLE upload (
  id              INTEGER PRIMARY KEY,
  fetched_utc     INTEGER NOT NULL,          -- the Pi's clock, epoch s
  server_utc      INTEGER,                   -- currentServerTime / 1000
  conduit_utc     INTEGER UNIQUE,            -- lastConduitUpdateServerDateTime / 1000
  raw_sha256      TEXT NOT NULL              -- the answer in raw.db
);

CREATE TABLE sg (
  t_local      TEXT PRIMARY KEY,             -- '2026-12-02T21:05:00', as sent
  t_utc        INTEGER,                      -- NULL when ambiguous (DST)
  dst_ambiguous INTEGER NOT NULL DEFAULT 0,
  sg           INTEGER NOT NULL,             -- mg/dL; 0 = no value (see state)
  sensor_state TEXT,
  is_backfill  INTEGER,
  first_seen   INTEGER NOT NULL REFERENCES upload(id),
  last_seen    INTEGER NOT NULL REFERENCES upload(id)
);

CREATE TABLE bolus (
  t_local          TEXT NOT NULL,
  t_utc            INTEGER,
  activation_type  TEXT NOT NULL,            -- RECOMMENDED, AUTOCORRECTION, MANUAL, ...
  bolus_type       TEXT,                     -- FAST, (SQUARE, DUAL: not yet seen)
  programmed_fast  REAL, delivered_fast REAL,
  programmed_ext   REAL, delivered_ext  REAL,
  completed        INTEGER,
  insulin_type     TEXT,
  first_seen INTEGER NOT NULL, last_seen INTEGER NOT NULL,
  PRIMARY KEY (t_local, activation_type)
);

CREATE TABLE auto_basal (
  t_local    TEXT PRIMARY KEY,               -- start of its 5 minutes
  t_utc      INTEGER,
  amount     REAL NOT NULL,                  -- units
  max_auto_basal_rate REAL,
  first_seen INTEGER NOT NULL, last_seen INTEGER NOT NULL
);

CREATE TABLE meal (
  t_local TEXT PRIMARY KEY, t_utc INTEGER,
  carbs_g REAL NOT NULL,
  first_seen INTEGER NOT NULL, last_seen INTEGER NOT NULL
);

-- Every other marker type, kept whole: nothing is dropped because it is new.
CREATE TABLE marker_other (
  t_local TEXT NOT NULL, t_utc INTEGER,
  type    TEXT NOT NULL,                     -- LOW_GLUCOSE_SUSPENDED, AUTO_MODE_STATUS, ...
  data    TEXT NOT NULL,                     -- dataValues as JSON
  first_seen INTEGER NOT NULL, last_seen INTEGER NOT NULL,
  PRIMARY KEY (t_local, type)
);

CREATE TABLE notification (
  key             TEXT PRIMARY KEY,          -- referenceGUID / GUID, else faultId@triggered
  fault_id        TEXT NOT NULL,             -- padded to three digits, as the frontends do
  type            TEXT,                      -- ALARM, ALERT
  triggered_local TEXT, cleared_local TEXT, cleared_by TEXT,
  sg              INTEGER,                   -- additionalInfo.sg
  info            TEXT,                      -- additionalInfo as JSON
  first_seen INTEGER NOT NULL, last_seen INTEGER NOT NULL
);

CREATE TABLE limits (
  t_local TEXT PRIMARY KEY, low_mgdl INTEGER, high_mgdl INTEGER
);

-- The current-state fields, once per upload.
CREATE TABLE status (
  upload_id           INTEGER PRIMARY KEY REFERENCES upload(id),
  conduit_local       TEXT,                  -- lastConduitDateTime
  active_insulin      REAL, active_insulin_local TEXT,
  reservoir_units     REAL, pump_battery_pct INTEGER,
  auto_mode_state     TEXT,                  -- therapyAlgorithmState.autoModeShieldState
  safe_basal_minutes  INTEGER,
  pump_suspended      INTEGER,
  pump_in_range       INTEGER, sensor_in_range INTEGER, phone_in_range INTEGER,
  sensor_state        TEXT, system_status TEXT,
  sensor_hours_left   INTEGER, calibration_status TEXT,
  banners             TEXT,                  -- pumpBannerState as JSON
  max_auto_basal_rate REAL, max_bolus REAL,
  tir_pct INTEGER, above_pct INTEGER, below_pct INTEGER, average_sg INTEGER
);

-- Which pump and sensor, and from when to when: a new sensor_hash starts a
-- new sensor session, which matters for sensor age.
CREATE TABLE device (
  kind TEXT NOT NULL,                        -- PUMP, SENSOR, APP
  serial_hash TEXT NOT NULL,                 -- HMAC-SHA256(device_salt, serial)
  model TEXT, firmware TEXT, software TEXT,
  first_seen INTEGER NOT NULL, last_seen INTEGER NOT NULL,
  PRIMARY KEY (kind, serial_hash)
);
```

```sql
-- raw.db
CREATE TABLE answer (
  sha256      TEXT PRIMARY KEY,
  fetched_utc INTEGER NOT NULL,
  body_gz     BLOB NOT NULL                  -- the answer exactly as received, gzipped
);
```

The fetches themselves (gaps included) are visible from `upload`. Hours with
no rows in `sg` while uploads went on are real sensor gaps. Hours without
uploads are the proxy's or the phone's.

## Security

The household network is the trust boundary for the live data (CLAUDE.md).
A long history is a bigger thing to lose than 24 hours, so the store adds
these protections:

| Risk | Measure |
|---|---|
| Someone on the LAN | **Nothing is served.** No URL on port 8081 or anywhere else reads the store; the port has no login. Reading it means SSH to the Pi. |
| The process | The writer is a part of the proxy that only inserts; no code path deletes or exports. The files are root-only (`0600`, in a `0700` directory inside the one that already holds the token). Not yet done: systemd hardening of the proxy unit (`ProtectSystem=strict`, `ReadWritePaths=/var/lib/carelink`, `NoNewPrivileges`, `PrivateTmp`); worth doing for the proxy anyway, as a change of its own, tested on the reference Pi first. |
| The Pi or its SD card is stolen, or swapped and thrown away | See *Encryption*. |
| The SD card dies (they do, docs/lessons.md) | A nightly backup off the Pi, encrypted before it leaves. Without one, the history is only as safe as one SD card. |
| Sharing for research one day | Only `history.db`, which holds no name and only hashed serials. Times stay exact, so it is pseudonymous, not anonymous: still health data under the GDPR, to be shared only with the consent of the patient (and parents, for a minor) and under an agreement. |
| A travelling Pi | Store on the home Pi only. A Pi that goes on holiday or to a school does not keep history (a provision switch, off by default). |

### Encryption

The Pi has no secure element, and it has to write unattended. Any key it
uses to *read* its data therefore sits on the same SD card as the data.
That rules out SQLCipher or LUKS with a key on the Pi: they only make a
stolen card slower to read. Public-key encryption does not have this
problem. The Pi encrypts with a public key, and only the family's private
key (kept off the Pi, with a paper copy) can decrypt. `age` (Debian
package `age` 1.2) does this with one command.

Two models:

- **A. Plain on the Pi, encrypted off it** (recommended for the home Pi).
  `history.db` and `raw.db` stay readable on the Pi, root only. Each night
  the day's data goes out `age`-encrypted to the backup. A stolen home Pi
  exposes the history, much as the token on the same card already exposes
  the live account.
- **B. Encrypted on the Pi too.** The Pi keeps only the last 30 days in
  plain form (for future local features). Every night it moves the older
  data into `age`-encrypted daily files that it cannot read itself. A
  stolen card exposes 30 days. The cost: nothing on the Pi can query the
  long history, and losing the private key loses the history.

### Backup

Pull, not push: the backup machine (a NAS or the family computer) fetches
the encrypted nightly files over SSH, with a key restricted to that one
directory. The Pi then holds no credentials for anything else. Restore
should be tested once a year.

## How it fits the proxy

- After a successful fetch, the poll loop hands the answer to a small writer
  thread through a queue. The loop never waits on the SD card, and an error
  in the store is logged and counted but never stops polling or serving.
  The live displays must not depend on the history.
- An answer is stored only once: its identity is the sha256 of
  `patientData` without the two clock fields that change on every request.
- `/` (the status page) gains one line: *History: last stored ..., N days
  kept*, with errors and dropped answers counted when there are any.
- The proxy takes `--history DIR`; without it the module is not even
  imported, and the proxy runs exactly as before.
- `provision.sh` with `HISTORY=1` installs `age`, the public key, a systemd
  drop-in that adds `--history` to the proxy, and the nightly backup timer.
  It never generates or sees the private key.
- `carelink_history.py rebuild DIR` re-parses `raw.db` into a fresh
  `history.db` (the old one kept beside it), for when the parser improves.
- About 500 lines of Python, standard library only. `age` is called as a
  subprocess, as the appliance's scripts call other system tools.

## Setting it up

**1. The key pair, on the family's computer** (not on the Pi). Install
`age` (Linux: `apt install age`; Windows and macOS: the release from
age-encryption.org), then:

    age-keygen -o carelink-history.key

It prints the public key, `age1...`. Keep `carelink-history.key` safe, with
a paper copy: without it the backups cannot be read, by anyone.

**2. Provision the home Pi** with the public key:

    STAY_HOME=1 REBOOT_TIME=02:00 HISTORY=1 HISTORY_AGE_RECIPIENT=age1... ./appliance/provision.sh
    sudo systemctl restart carelink2-proxy.service

The key is saved in `/etc/carelink/history-backup.recipients`; later runs
need only `HISTORY=1`. The status page shows the *History:* line from the
first answer on.

**3. Fetch the backups.** Each night at about 03:30 the Pi writes
`history-YYYY-MM-DD.db.age` (the whole `history.db`) and
`raw-YYYY-MM-DD.db.age` (that day's raw answers) to
`/var/lib/carelink-backup/`, owned by the Pi's ordinary user, and removes
them after 30 days. The backup machine fetches them, for example daily:

    rsync -a pi@carelink-01.local:/var/lib/carelink-backup/ ~/carelink-backup/

To restrict that SSH key to this one folder, use rsync's `rrsync` in the
key's `command=` option on the Pi.

**4. Read a backup** on the family's computer:

    age -d -i carelink-history.key history-2026-12-03.db.age > history.db
    sqlite3 history.db "SELECT t_local, sg FROM sg ORDER BY t_local DESC LIMIT 5"

The raw files of all days together rebuild everything: merge them into one
`raw.db` (`INSERT OR IGNORE INTO answer SELECT * FROM day.answer`, the `meta`
row once) and run `carelink_history.py rebuild` on its folder.

**Look at it on the Pi:** `sudo python3 /usr/local/carelink/carelink_history.py summary /var/lib/carelink/history`.

**Turning it off:** `sudo rm /etc/systemd/system/carelink2-proxy.service.d/history.conf`,
`sudo systemctl disable --now carelink-history-backup.timer`,
`sudo systemctl daemon-reload`, `sudo systemctl restart carelink2-proxy`. The
store stays where it is until it is deleted by hand
(`/var/lib/carelink/history`).

## What the data could be used with

A survey of open-source work, 2026-12-03 (web search; versions and licences
not checked in every case). In short: there are good tools for analysis and
research, and a common data format (Nightscout's) that most of them read,
but nothing open-source that advises on the settings of a 780G in auto
mode. Anything that comes out of these tools goes to the diabetes team
before it changes a setting.

**Advice on settings.** [Autotune](https://openaps.readthedocs.io/en/latest/docs/Customize-Iterate/autotune.html)
(OpenAPS) reads Nightscout data and suggests basal rates, insulin
sensitivity and carb ratio. Its users found the basal suggestions good and
the carb-ratio ones less sure, and it needs every meal entered. On a 780G
in auto mode only part of that applies: SmartGuard does not use the basal
profile or the sensitivity setting; what can be set is the target, the carb
ratios and the active insulin time. So only Autotune's carb-ratio estimate
is relevant here, and it is the weakest part.

**Glucose metrics.** [iglu](https://github.com/irinagain/iglu) (R, with a
Python port) and [cgmquantify](https://pmc.ncbi.nlm.nih.gov/articles/PMC8901031/)
(Python and R, MIT) compute the standard measures (time in range, GMI,
variability, risk indices). Both could run on the `sg` table as it is.

**Prediction research.**
- [GluPredKit](https://pypi.org/project/glupredkit): trains, tests and
  compares glucose prediction models; imports Nightscout, Tidepool, Apple
  Health and OhioT1DM data. The most direct fit for this store.
- [GlucoBench](https://www.github.com/IrinaStatsLab/GlucoBench) (ICLR 2024):
  public CGM datasets with standard prediction tasks and baselines.
- [MetaboNet](https://arxiv.org/html/2601.11505) (2026): 21 type-1 datasets
  in one format, about 3,100 people and 1,200 patient-years of CGM and
  insulin at 5-minute steps; licence to check (non-commercial terms are
  mentioned).
- [simglucose](https://github.com/jxx123/simglucose) (MIT): a Python
  version of the UVA/Padova simulator, 30 virtual patients, for trying
  dosing strategies without a person.

**Collecting and donating.**
- [Nightscout](https://nightscout.github.io/) is the community's data
  platform. CareLink data reaches it through nightscout-connect or the
  [xDrip+ CareLink follower](https://nightscout.github.io/uploader/xdripcarelink);
  both do what the proxy does, and would need a care-partner account of
  their own (docs/carelink-api.md: one session per account).
- [OpenAPS Data Commons](https://openaps.readthedocs.io/en/latest/docs/Give%20Back-Pay%20It%20Forward/data-commons-data-donation.html)
  (via Open Humans) and Tidepool's
  [Big Data Donation Project](https://tidepool.org/bigdata) take donated
  data for research, opt-in. Whether Tidepool takes 780G data was not
  confirmed.

**For this store, that means:** the 5-minute glucose, insulin and carbs it
keeps are what this research works with; what most models also want is the
pump settings (decision 4, CareLink's report export). An offline export
from `history.db` into Nightscout's format, a file and not a service, would
open GluPredKit, Autotune's carb-ratio estimate, Nightscout's reports and
the donation route. Not built.

## Decisions

Taken 2026-12-03:

1. **Which Pi keeps history?** Only the home Pi that never travels (and so
   only one CareLink account's data, without duplicates). The store is a
   provisioning option, `HISTORY=1`, off by default: a new Pi has none
   unless it is asked for.
2. **Encryption: model A.** Plain (root only) on the Pi, encrypted with
   `age` before anything leaves it. `HISTORY=1` needs the public key at
   provisioning (`HISTORY_AGE_RECIPIENT`), so there is never history
   without the encrypted backup.
3. **Where does the backup go?** Left open: the Pi writes the encrypted
   nightly files to an outbox that a NAS or the family computer fetches
   over SSH. Choosing the machine does not change the Pi.
4. **CareLink's report export:** later. First check what the patient's
   account can export, and in which format.
5. **Keep raw answers forever:** yes, 0.7 GB a year. They are the only way
   to recover a field the parser does not know yet.
