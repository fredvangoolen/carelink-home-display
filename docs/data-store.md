# History store

CareLink's care-partner feed holds only the last 24 hours; whatever the
proxy does not keep is gone, gaps included. With `HISTORY=1` the proxy keeps
every answer, for later analysis. Off by default, and only for a home Pi
that never travels. Code: `proxy/carelink_history.py`.

## What is kept

One answer is ~150 KB of JSON (6.8 KB gzipped), a new one every 5 minutes.

| Kept | From the answer |
|---|---|
| glucose every 5 min, with sensor state and backfill flag | `sgs` |
| boluses (wizard, auto correction, manual), auto-mode micro-basal, meals, other events | `markers` |
| alarms and alerts, with trigger and clearing times | `notificationHistory` |
| alert limits | `limits` |
| per upload: active insulin, reservoir, pump battery, auto-mode state, in-range flags, sensor state and hours left, banners, 24-h statistics | the current-state fields |
| pump and sensor model and firmware; serials **hashed** (HMAC, per-store salt) | devices |
| **not**: the patient's name; the app's icons and strings | |

CareLink does not send the pump settings (carb ratios, sensitivity,
target, active insulin time), the bolus wizard's inputs, or manual-mode
basal rates.

## Design

- **Two SQLite files** in `/var/lib/carelink/history` (`0700`, files `0600`):
  `history.db`, the tables, no name, hashed serials; `raw.db`, every
  distinct answer gzipped, the safety net (`rebuild` re-parses it into a
  fresh `history.db`). About 2 MB a day, 0.7 GB a year; kept forever.
- **Overlapping windows**: each answer repeats 24 hours. Rows are keyed by
  their natural identity (time and kind) with `first_seen`/`last_seen`, so
  a backfilled reading or a completed bolus updates the row.
- **Time**: CareLink's local wall-clock stamp is stored as sent, plus UTC
  from the Pi's time zone. In the repeated autumn hour UTC is `NULL` and
  flagged, never guessed.
- **Never in the way**: the poll loop hands answers to a writer thread
  through a queue; a store error is logged and counted and never stops
  polling or serving. Without `--history` the module is not imported.
- **Nothing is served**: no URL reads the store; reading it takes SSH.
  The status page shows one *History:* line.
- **Encryption**: plain (root only) on the Pi, `age`-encrypted before
  anything leaves it. A key that lets the Pi read its data would sit on the
  same card, so only public-key encryption protects the backups: the
  private key never touches the Pi.
- Shared for research one day: `history.db` only. It is pseudonymous, not
  anonymous: health data under the GDPR, only with consent.

## Setting it up

1. **Key pair, on the family's computer**: `age-keygen -o carelink-history.key`.
   It prints the public key, `age1...`. Keep the key file safe, with a
   paper copy: without it nobody can read the backups.
2. **Provision the home Pi**:
   ```bash
   STAY_HOME=1 HISTORY=1 HISTORY_AGE_RECIPIENT=age1... ./appliance/provision.sh
   sudo systemctl restart carelink2-proxy.service
   ```
   Later runs need only `HISTORY=1`; a run without it leaves the store
   running.
3. **Fetch the backups**: each night (~03:30) the Pi writes
   `history-YYYY-MM-DD.db.age` and `raw-YYYY-MM-DD.db.age` to
   `/var/lib/carelink-backup/`, kept 30 days. Pull them, with an SSH key
   restricted by `rrsync`:
   `rsync -a <user>@carelink-01.local:/var/lib/carelink-backup/ ~/carelink-backup/`.
4. **Read one**:
   ```bash
   age -d -i carelink-history.key history-2026-12-03.db.age > history.db
   sqlite3 history.db "SELECT t_local, sg FROM sg ORDER BY t_local DESC LIMIT 5"
   ```
   The raw files of all days rebuild everything: merge them into one
   `raw.db` (`INSERT OR IGNORE INTO answer SELECT * FROM day.answer`) and
   run `carelink_history.py rebuild` on its folder.

On the Pi: `sudo python3 /usr/local/carelink/carelink_history.py summary /var/lib/carelink/history`.
The schema is at the top of `carelink_history.py`.

**Turning it off**: remove
`/etc/systemd/system/carelink2-proxy.service.d/history.conf`,
`sudo systemctl disable --now carelink-history-backup.timer`,
`daemon-reload`, restart the proxy. The store stays until deleted by hand.

## Using the data

Nothing open-source advises on a 780G in auto mode; anything derived goes
to the diabetes team before it changes a setting. Tools that fit the data:
[iglu](https://github.com/irinagain/iglu) and
[cgmquantify](https://pmc.ncbi.nlm.nih.gov/articles/PMC8901031/) (standard
glucose metrics), [GluPredKit](https://pypi.org/project/glupredkit)
(prediction models), [simglucose](https://github.com/jxx123/simglucose)
(simulator), and Autotune's carb-ratio estimate (the only part relevant in
auto mode). Most read Nightscout's format: an offline export from
`history.db` would open them all. Not built.
