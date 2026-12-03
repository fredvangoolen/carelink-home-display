###############################################################################
#
#  CareLink history store - docs/data-store.md
#
#  Keeps what the proxy fetches, because CareLink's care-partner feed holds
#  only 24 hours. Two SQLite files in one directory (the token's, root only):
#
#    history.db  the tables for analysis: no names, device serials only as
#                HMAC hashes (the key lives in raw.db, never in this file)
#    raw.db      every distinct answer, gzipped: the safety net from which
#                history.db can be rebuilt with a better parser
#
#  Nothing here is served on the network. The proxy uses HistoryWriter (a
#  thread behind a queue, so the poll loop never waits on the SD card and
#  a failure here never stops polling or serving). The command line:
#
#    python3 carelink_history.py rebuild DIR
#    python3 carelink_history.py backup  DIR OUTBOX RECIPIENTS [--day YYYY-MM-DD]
#    python3 carelink_history.py summary DIR
#
#  Timestamps: CareLink's are local wall clock without an offset
#  (docs/carelink-api.md). They are stored exactly as sent; t_utc is derived
#  from this machine's time zone and left NULL, with dst_ambiguous = 1, in
#  the hour that repeats or is skipped at a DST change, rather than guessed.
#
#  Copyright 2026, Frederik. AGPL-3.0, like the rest of proxy/.
#
###############################################################################

import argparse
import datetime
import gzip
import hashlib
import hmac
import json
import logging as log
import os
import queue
import secrets
import sqlite3
import subprocess
import sys
import tempfile
import threading
import time

try:
   from zoneinfo import ZoneInfo
except ImportError:          # Python < 3.9: no derived UTC, the rest works
   ZoneInfo = None

SCHEMA_VERSION = 1
HISTORY_DB = "history.db"
RAW_DB = "raw.db"
OUTBOX_KEEP_DAYS = 30        # encrypted nightly files kept for the backup machine to fetch

HISTORY_SCHEMA = """
CREATE TABLE IF NOT EXISTS meta (key TEXT PRIMARY KEY, value TEXT);
CREATE TABLE IF NOT EXISTS upload (
  id INTEGER PRIMARY KEY,
  fetched_utc INTEGER NOT NULL,
  server_utc INTEGER,
  conduit_utc INTEGER,
  raw_sha256 TEXT NOT NULL UNIQUE
);
CREATE TABLE IF NOT EXISTS sg (
  t_local TEXT PRIMARY KEY, t_utc INTEGER, dst_ambiguous INTEGER NOT NULL DEFAULT 0,
  sg INTEGER NOT NULL, sensor_state TEXT, is_backfill INTEGER,
  first_seen INTEGER NOT NULL REFERENCES upload(id),
  last_seen INTEGER NOT NULL REFERENCES upload(id)
);
CREATE TABLE IF NOT EXISTS bolus (
  t_local TEXT NOT NULL, t_utc INTEGER, dst_ambiguous INTEGER NOT NULL DEFAULT 0,
  activation_type TEXT NOT NULL, bolus_type TEXT,
  programmed_fast REAL, delivered_fast REAL, programmed_ext REAL, delivered_ext REAL,
  completed INTEGER, insulin_type TEXT,
  first_seen INTEGER NOT NULL, last_seen INTEGER NOT NULL,
  PRIMARY KEY (t_local, activation_type)
);
CREATE TABLE IF NOT EXISTS auto_basal (
  t_local TEXT PRIMARY KEY, t_utc INTEGER, dst_ambiguous INTEGER NOT NULL DEFAULT 0,
  amount REAL NOT NULL, max_auto_basal_rate REAL,
  first_seen INTEGER NOT NULL, last_seen INTEGER NOT NULL
);
CREATE TABLE IF NOT EXISTS meal (
  t_local TEXT PRIMARY KEY, t_utc INTEGER, dst_ambiguous INTEGER NOT NULL DEFAULT 0,
  carbs_g REAL NOT NULL,
  first_seen INTEGER NOT NULL, last_seen INTEGER NOT NULL
);
CREATE TABLE IF NOT EXISTS marker_other (
  t_local TEXT NOT NULL, t_utc INTEGER, dst_ambiguous INTEGER NOT NULL DEFAULT 0,
  type TEXT NOT NULL, data TEXT NOT NULL,
  first_seen INTEGER NOT NULL, last_seen INTEGER NOT NULL,
  PRIMARY KEY (t_local, type)
);
CREATE TABLE IF NOT EXISTS notification (
  key TEXT PRIMARY KEY, fault_id TEXT NOT NULL, type TEXT,
  triggered_local TEXT, cleared_local TEXT, cleared_by TEXT,
  sg INTEGER, info TEXT,
  first_seen INTEGER NOT NULL, last_seen INTEGER NOT NULL
);
CREATE TABLE IF NOT EXISTS limits (
  t_local TEXT PRIMARY KEY, low_mgdl INTEGER, high_mgdl INTEGER
);
CREATE TABLE IF NOT EXISTS status (
  upload_id INTEGER PRIMARY KEY REFERENCES upload(id),
  conduit_local TEXT,
  active_insulin REAL, active_insulin_local TEXT,
  reservoir_units REAL, pump_battery_pct INTEGER,
  auto_mode_state TEXT, safe_basal_minutes INTEGER, pump_suspended INTEGER,
  pump_in_range INTEGER, sensor_in_range INTEGER, phone_in_range INTEGER,
  sensor_state TEXT, system_status TEXT, sensor_hours_left INTEGER, calibration_status TEXT,
  banners TEXT, max_auto_basal_rate REAL, max_bolus REAL,
  tir_pct INTEGER, above_pct INTEGER, below_pct INTEGER, average_sg INTEGER
);
CREATE TABLE IF NOT EXISTS device (
  kind TEXT NOT NULL, serial_hash TEXT NOT NULL,
  model TEXT, firmware TEXT, software TEXT,
  first_seen INTEGER NOT NULL, last_seen INTEGER NOT NULL,
  PRIMARY KEY (kind, serial_hash)
);
"""

RAW_SCHEMA = """
CREATE TABLE IF NOT EXISTS meta (key TEXT PRIMARY KEY, value TEXT);
CREATE TABLE IF NOT EXISTS answer (
  sha256 TEXT PRIMARY KEY,
  fetched_utc INTEGER NOT NULL,
  body_gz BLOB NOT NULL
);
CREATE INDEX IF NOT EXISTS answer_fetched ON answer(fetched_utc);
"""


# ------------------------------------------------------------------ helpers

def local_zone():
   """This machine's IANA zone name ('Europe/Brussels'), or None."""
   tz = os.environ.get("TZ")
   if tz and not tz.startswith(":") and "/" in tz:
      return tz
   try:
      target = os.path.realpath("/etc/localtime")
      marker = "/zoneinfo/"
      if marker in target:
         return target.split(marker, 1)[1]
   except OSError:
      pass
   try:
      with open("/etc/timezone") as f:
         return f.read().strip() or None
   except OSError:
      return None


class Clock:
   """Local wall-clock strings to UTC, refusing the DST hours it cannot place."""

   def __init__(self, zone_name):
      self.name = zone_name
      self.zone = None
      if zone_name and ZoneInfo is not None:
         try:
            self.zone = ZoneInfo(zone_name)
         except Exception:
            self.zone = None

   def to_utc(self, stamp):
      """(t_utc or None, dst_ambiguous 0/1) for '2026-12-02T21:05:00...'."""
      if not isinstance(stamp, str) or self.zone is None:
         return None, 0
      try:
         naive = datetime.datetime.strptime(stamp[:19], "%Y-%m-%dT%H:%M:%S")
      except ValueError:
         return None, 0
      a = naive.replace(tzinfo=self.zone, fold=0)
      b = naive.replace(tzinfo=self.zone, fold=1)
      if a.utcoffset() != b.utcoffset():
         # The hour that repeats in autumn, or the one skipped in spring:
         # two answers, or none. Not guessed (CLAUDE.md: timestamps and
         # DST have produced silent wrong answers before).
         return None, 1
      return int(a.timestamp()), 0


def local_stamp(v):
   """The first 19 characters of a CareLink timestamp, or None."""
   if isinstance(v, str) and len(v) >= 19 and v[4] == "-" and v[10] == "T":
      return v[:19]
   return None


def num(v):
   """CareLink sends some numbers as strings ('0.075'); None when not a number."""
   if isinstance(v, bool):
      return None
   if isinstance(v, (int, float)):
      return v
   try:
      return float(v)
   except (TypeError, ValueError):
      return None


def as_int(v):
   n = num(v)
   return int(n) if n is not None else None


def flag(v):
   return None if v is None else (1 if v else 0)


def pad_fault(fid):
   """'84' -> '084', as the frontends do before the fault-table lookup."""
   s = str(fid) if fid is not None else ""
   return s.zfill(3) if s.isdigit() else s


def answer_sha(data):
   """The answer's identity: patientData without the fields that change on
   every request although nothing new was uploaded."""
   pd = data.get("patientData") if isinstance(data, dict) else None
   if isinstance(pd, dict):
      pd = {k: v for k, v in pd.items() if k not in ("currentServerTime", "medicalDeviceTime")}
   return hashlib.sha256(json.dumps(pd, sort_keys=True, separators=(",", ":")).encode()).hexdigest()


def connect(path):
   con = sqlite3.connect(path, timeout=30)
   con.execute("PRAGMA journal_mode=WAL")
   con.execute("PRAGMA synchronous=NORMAL")
   con.execute("PRAGMA foreign_keys=ON")
   return con


def private_file(path):
   """Create path (if missing) readable by its owner only."""
   if not os.path.exists(path):
      os.close(os.open(path, os.O_CREAT | os.O_WRONLY, 0o600))
   os.chmod(path, 0o600)


# ------------------------------------------------------------------ the store

class Store:
   """Both databases. One thread only: sqlite connections are not shared."""

   def __init__(self, directory):
      self.dir = directory
      os.makedirs(directory, mode=0o700, exist_ok=True)
      for name in (HISTORY_DB, RAW_DB):
         private_file(os.path.join(directory, name))
      self.raw = connect(os.path.join(directory, RAW_DB))
      self.raw.executescript(RAW_SCHEMA)
      self.db = connect(os.path.join(directory, HISTORY_DB))
      self.db.executescript(HISTORY_SCHEMA)
      zone = local_zone()
      self.clock = Clock(zone)
      with self.db:
         self.db.execute("INSERT OR IGNORE INTO meta VALUES ('schema_version', ?)", (str(SCHEMA_VERSION),))
         self.db.execute("INSERT OR IGNORE INTO meta VALUES ('created_utc', ?)", (str(int(time.time())),))
         self.db.execute("INSERT OR IGNORE INTO meta VALUES ('time_zone', ?)", (zone or "unknown",))
         stored = self.db.execute("SELECT value FROM meta WHERE key='time_zone'").fetchone()[0]
      if stored != (zone or "unknown"):
         log.warning("history: this Pi's time zone is %s, the store's %s; t_utc follows the Pi's"
                     % (zone, stored))
      with self.raw:
         self.raw.execute("INSERT OR IGNORE INTO meta VALUES ('device_salt', ?)", (secrets.token_hex(32),))
      self.salt = bytes.fromhex(self.raw.execute(
         "SELECT value FROM meta WHERE key='device_salt'").fetchone()[0])

   def close(self):
      self.db.close()
      self.raw.close()

   # -- one answer

   def save(self, data, fetched_utc=None, keep_raw=True):
      """Store one CareLink answer. Returns False when it was already stored
      (the same upload fetched again), True when stored."""
      if not (isinstance(data, dict) and isinstance(data.get("patientData"), dict)):
         return False
      fetched_utc = int(fetched_utc if fetched_utc is not None else time.time())
      sha = answer_sha(data)
      if self.db.execute("SELECT 1 FROM upload WHERE raw_sha256=?", (sha,)).fetchone():
         return False
      if keep_raw:
         body = gzip.compress(json.dumps(data, separators=(",", ":")).encode(), 6)
         with self.raw:
            self.raw.execute("INSERT OR IGNORE INTO answer VALUES (?,?,?)", (sha, fetched_utc, body))
      pd = data["patientData"]
      with self.db:
         cur = self.db.execute(
            "INSERT INTO upload (fetched_utc, server_utc, conduit_utc, raw_sha256) VALUES (?,?,?,?)",
            (fetched_utc, ms_to_s(pd.get("currentServerTime")),
             ms_to_s(pd.get("lastConduitUpdateServerDateTime")), sha))
         self._parse(pd, cur.lastrowid)
      return True

   def _parse(self, pd, uid):
      db, clock = self.db, self.clock

      def when(stamp):
         t_utc, amb = clock.to_utc(stamp)
         return stamp, t_utc, amb

      for e in pd.get("sgs") or []:
         if not isinstance(e, dict) or not local_stamp(e.get("timestamp")):
            continue
         t, t_utc, amb = when(local_stamp(e["timestamp"]))
         db.execute("""INSERT INTO sg VALUES (?,?,?,?,?,?,?,?)
            ON CONFLICT(t_local) DO UPDATE SET sg=excluded.sg, sensor_state=excluded.sensor_state,
              is_backfill=excluded.is_backfill, t_utc=excluded.t_utc,
              dst_ambiguous=excluded.dst_ambiguous, last_seen=excluded.last_seen""",
            (t, t_utc, amb, as_int(e.get("sg")) or 0, e.get("sensorState"),
             flag(e.get("isBackfill")), uid, uid))

      for m in pd.get("markers") or []:
         if not isinstance(m, dict) or not local_stamp(m.get("timestamp")):
            continue
         t, t_utc, amb = when(local_stamp(m["timestamp"]))
         dv = (m.get("data") or {}).get("dataValues") if isinstance(m.get("data"), dict) else None
         dv = dv if isinstance(dv, dict) else {}
         kind = m.get("type")
         if kind == "INSULIN":
            db.execute("""INSERT INTO bolus VALUES (?,?,?,?,?,?,?,?,?,?,?,?,?)
               ON CONFLICT(t_local, activation_type) DO UPDATE SET bolus_type=excluded.bolus_type,
                 programmed_fast=excluded.programmed_fast, delivered_fast=excluded.delivered_fast,
                 programmed_ext=excluded.programmed_ext, delivered_ext=excluded.delivered_ext,
                 completed=excluded.completed, insulin_type=excluded.insulin_type,
                 last_seen=excluded.last_seen""",
               (t, t_utc, amb, str(dv.get("activationType") or "UNKNOWN"), dv.get("bolusType"),
                num(dv.get("programmedFastAmount")), num(dv.get("deliveredFastAmount")),
                num(dv.get("programmedExtendedAmount")), num(dv.get("deliveredExtendedAmount")),
                flag(dv.get("completed")), dv.get("insulinType"), uid, uid))
         elif kind == "AUTO_BASAL_DELIVERY" and num(dv.get("bolusAmount")) is not None:
            db.execute("""INSERT INTO auto_basal VALUES (?,?,?,?,?,?,?)
               ON CONFLICT(t_local) DO UPDATE SET amount=excluded.amount,
                 max_auto_basal_rate=excluded.max_auto_basal_rate, last_seen=excluded.last_seen""",
               (t, t_utc, amb, round(num(dv["bolusAmount"]), 4),
                num(dv.get("maxAutoBasalRate")), uid, uid))
         elif kind == "MEAL" and num(dv.get("amount")) is not None:
            db.execute("""INSERT INTO meal VALUES (?,?,?,?,?,?)
               ON CONFLICT(t_local) DO UPDATE SET carbs_g=excluded.carbs_g, last_seen=excluded.last_seen""",
               (t, t_utc, amb, num(dv["amount"]), uid, uid))
         else:
            # Anything else, or a known type missing its value: kept whole.
            db.execute("""INSERT INTO marker_other VALUES (?,?,?,?,?,?,?)
               ON CONFLICT(t_local, type) DO UPDATE SET data=excluded.data, last_seen=excluded.last_seen""",
               (t, t_utc, amb, str(kind), json.dumps(dv, sort_keys=True), uid, uid))

      nh = pd.get("notificationHistory") if isinstance(pd.get("notificationHistory"), dict) else {}
      notes = list(nh.get("activeNotifications") or []) + list(nh.get("clearedNotifications") or [])
      if isinstance(pd.get("lastAlarm"), dict):
         notes.append(pd["lastAlarm"])
      for n in notes:
         if not isinstance(n, dict) or n.get("faultId") is None:
            continue
         trig = local_stamp(n.get("triggeredDateTime")) or local_stamp(n.get("dateTime"))
         key = n.get("referenceGUID") or n.get("GUID") or "%s@%s" % (pad_fault(n["faultId"]), trig)
         cleared = n.get("cleared") if isinstance(n.get("cleared"), dict) else {}
         info = n.get("additionalInfo") if isinstance(n.get("additionalInfo"), dict) else {}
         db.execute("""INSERT INTO notification VALUES (?,?,?,?,?,?,?,?,?,?)
            ON CONFLICT(key) DO UPDATE SET
              type=COALESCE(excluded.type, type),
              triggered_local=COALESCE(triggered_local, excluded.triggered_local),
              cleared_local=COALESCE(excluded.cleared_local, cleared_local),
              cleared_by=COALESCE(excluded.cleared_by, cleared_by),
              sg=COALESCE(excluded.sg, sg), info=COALESCE(excluded.info, info),
              last_seen=excluded.last_seen""",
            (str(key), pad_fault(n["faultId"]), n.get("type"),
             # lastAlarm.dateTime is the clearing time once cleared, so only a
             # triggeredDateTime, or an uncleared entry's dateTime, is the start.
             local_stamp(n.get("triggeredDateTime")) or (None if cleared else trig),
             local_stamp(cleared.get("time")), cleared.get("by"),
             as_int(info.get("sg")), json.dumps(info, sort_keys=True) if info else None, uid, uid))

      for lim in pd.get("limits") or []:
         if isinstance(lim, dict) and local_stamp(lim.get("timestamp")):
            db.execute("INSERT OR REPLACE INTO limits VALUES (?,?,?)",
                       (local_stamp(lim["timestamp"]), as_int(lim.get("lowLimit")),
                        as_int(lim.get("highLimit"))))

      ai = pd.get("activeInsulin") if isinstance(pd.get("activeInsulin"), dict) else {}
      tas = pd.get("therapyAlgorithmState") if isinstance(pd.get("therapyAlgorithmState"), dict) else {}
      shours = as_int(pd.get("sensorDurationHours"))
      db.execute("INSERT OR REPLACE INTO status VALUES (?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?)", (
         uid, local_stamp(pd.get("lastConduitDateTime")),
         num(ai.get("amount")), local_stamp(ai.get("datetime")),
         num(pd.get("reservoirRemainingUnits")), as_int(pd.get("pumpBatteryLevelPercent")),
         tas.get("autoModeShieldState"), as_int(tas.get("safeBasalDuration")), flag(pd.get("pumpSuspended")),
         flag(pd.get("conduitMedicalDeviceInRange")), flag(pd.get("conduitSensorInRange")),
         flag(pd.get("conduitInRange")),
         pd.get("sensorState"), pd.get("systemStatusMessage"),
         None if shours in (None, 255) else shours, pd.get("calibStatus"),
         json.dumps(pd.get("pumpBannerState")) if pd.get("pumpBannerState") is not None else None,
         num(pd.get("maxAutoBasalRate")), num(pd.get("maxBolusAmount")),
         as_int(pd.get("timeInRange")), as_int(pd.get("aboveHyperLimit")),
         as_int(pd.get("belowHypoLimit")), as_int(pd.get("averageSG"))))

      mdi = pd.get("medicalDeviceInformation") if isinstance(pd.get("medicalDeviceInformation"), dict) else {}
      cgm = pd.get("cgmInfo") if isinstance(pd.get("cgmInfo"), dict) else {}
      for kind, serial, model, fw, sw in (
            ("PUMP", mdi.get("deviceSerialNumber"), mdi.get("modelNumber"),
             mdi.get("firmwareRevision"), mdi.get("softwareRevision")),
            ("SENSOR", cgm.get("sensorSerialNumber"), cgm.get("sensorProductModel"),
             cgm.get("sensorFirmwareRevision"), cgm.get("sensorSoftwareRevision")),
            ("APP", pd.get("conduitSerialNumber"), pd.get("appModelType"), None, None)):
         if not serial:
            continue
         h = hmac.new(self.salt, str(serial).encode(), hashlib.sha256).hexdigest()
         db.execute("""INSERT INTO device VALUES (?,?,?,?,?,?,?)
            ON CONFLICT(kind, serial_hash) DO UPDATE SET model=excluded.model,
              firmware=excluded.firmware, software=excluded.software, last_seen=excluded.last_seen""",
            (kind, h, str(model).strip() if model else None, fw, sw, uid, uid))

   # -- reports

   def summary(self):
      q = lambda sql: self.db.execute(sql).fetchone()
      first, last, n = q("SELECT MIN(fetched_utc), MAX(fetched_utc), COUNT(*) FROM upload")
      counts = {t: q("SELECT COUNT(*) FROM %s" % t)[0]
                for t in ("sg", "bolus", "auto_basal", "meal", "marker_other", "notification", "status", "device")}
      raw_n, raw_bytes = self.raw.execute("SELECT COUNT(*), COALESCE(SUM(LENGTH(body_gz)),0) FROM answer").fetchone()
      return {"first_utc": first, "last_utc": last, "uploads": n, "rows": counts,
              "raw_answers": raw_n, "raw_bytes": raw_bytes}


def ms_to_s(v):
   n = num(v)
   return int(n / 1000) if n else None


# ------------------------------------------------------------------ the proxy's writer

class HistoryWriter:
   """A thread that stores answers handed to it. submit() never blocks and
   never raises: the live displays must not depend on the history."""

   QUEUE_MAX = 20

   def __init__(self, directory):
      self.dir = directory
      self.q = queue.Queue(maxsize=self.QUEUE_MAX)
      self.last_stored = None      # epoch of the last answer stored
      self.first_utc = None
      self.stored = 0
      self.errors = 0
      self.dropped = 0
      self.last_error = ""
      self.ready = threading.Event()
      threading.Thread(target=self._run, name="history", daemon=True).start()

   def submit(self, data):
      try:
         self.q.put_nowait((data, time.time()))
      except queue.Full:
         self.dropped += 1
         log.warning("history: queue full, an answer was not stored (%d so far)" % self.dropped)

   def _run(self):
      try:
         store = Store(self.dir)
         s = store.summary()
         self.first_utc, self.last_stored = s["first_utc"], s["last_utc"]
         log.info("history: %s, %d uploads stored" % (self.dir, s["uploads"]))
      except Exception as e:
         self.errors += 1
         self.last_error = "cannot open the store: %s" % e
         log.error("history: %s" % self.last_error)
         return
      finally:
         self.ready.set()
      while True:
         data, at = self.q.get()
         try:
            if store.save(data, at):
               self.stored += 1
               self.last_stored = int(at)
               if self.first_utc is None:
                  self.first_utc = int(at)
         except Exception as e:
            self.errors += 1
            self.last_error = str(e)
            log.error("history: storing an answer failed: %r" % e)

   def status_text(self):
      """One line for the proxy's status page."""
      if self.last_error and self.last_stored is None:
         return "History: not stored (%s)" % self.last_error
      if self.last_stored is None:
         return "History: on, nothing stored yet"
      days = max(0, (time.time() - (self.first_utc or time.time())) / 86400)
      text = "History: last stored %s, %.0f days kept" % (
         time.strftime("%Y-%m-%d %H:%M", time.localtime(self.last_stored)), days)
      if self.errors or self.dropped:
         text += "; %d errors, %d dropped (see the journal)" % (self.errors, self.dropped)
      return text


# ------------------------------------------------------------------ command line

def rebuild(directory):
   """A fresh history.db from raw.db, the old one kept beside it."""
   path = os.path.join(directory, HISTORY_DB)
   if os.path.exists(path):
      for suffix in ("-wal", "-shm"):
         if os.path.exists(path + suffix):
            sys.exit("%s%s exists: stop the proxy first (systemctl stop carelink2-proxy)" % (path, suffix))
      old = path + ".before-rebuild-" + time.strftime("%Y%m%d-%H%M%S")
      os.rename(path, old)
      print("old history kept as", old)
   store = Store(directory)
   n = 0
   for body, fetched in store.raw.execute("SELECT body_gz, fetched_utc FROM answer ORDER BY fetched_utc"):
      if store.save(json.loads(gzip.decompress(body)), fetched, keep_raw=False):
         n += 1
   print("rebuilt from %d answers:" % n, json.dumps(store.summary()["rows"]))
   store.close()


def backup(directory, outbox, recipients, day=None):
   """The nightly encrypted files: a snapshot of history.db, and the raw
   answers fetched on `day` (local date, default yesterday). Plain copies are
   made beside the databases (root only) and removed; only age-encrypted
   files reach the outbox, which is owned by the user the backup machine
   fetches as."""
   if not os.path.isfile(recipients):
      sys.exit("no age recipients file: %s" % recipients)
   day = day or (datetime.date.today() - datetime.timedelta(days=1)).isoformat()
   start = int(time.mktime(time.strptime(day, "%Y-%m-%d")))
   end = start + 86400 + 3600      # a 25-hour day in autumn
   st = os.stat(outbox)
   made = []
   with tempfile.TemporaryDirectory(dir=directory) as tmp:
      os.chmod(tmp, 0o700)
      hist = os.path.join(tmp, "history-%s.db" % day)
      src = sqlite3.connect(os.path.join(directory, HISTORY_DB))
      dst = sqlite3.connect(hist)
      src.backup(dst)             # consistent even while the proxy writes
      dst.close(); src.close()
      raw = os.path.join(tmp, "raw-%s.db" % day)
      src = sqlite3.connect(os.path.join(directory, RAW_DB))
      dst = sqlite3.connect(raw)
      dst.executescript(RAW_SCHEMA)
      rows = src.execute("SELECT sha256, fetched_utc, body_gz FROM answer WHERE fetched_utc >= ? AND fetched_utc < ?",
                         (start, end)).fetchall()
      with dst:
         dst.executemany("INSERT OR IGNORE INTO answer VALUES (?,?,?)", rows)
         # The serial-hash key, so the backup alone can rebuild history.db.
         dst.executemany("INSERT OR IGNORE INTO meta VALUES (?,?)",
                         src.execute("SELECT key, value FROM meta").fetchall())
      dst.close(); src.close()
      for plain in (hist, raw):
         out = os.path.join(outbox, os.path.basename(plain) + ".age")
         part = out + ".part"
         subprocess.run(["age", "--encrypt", "-R", recipients, "-o", part, plain], check=True)
         os.chown(part, st.st_uid, st.st_gid)
         os.chmod(part, 0o600)
         os.replace(part, out)
         made.append(out)
   cutoff = time.time() - OUTBOX_KEEP_DAYS * 86400
   for name in os.listdir(outbox):
      p = os.path.join(outbox, name)
      if name.endswith(".age") and os.path.getmtime(p) < cutoff:
         os.remove(p)
   print("backup %s: %d raw answers; %s" % (day, len(rows), ", ".join(made)))


def main():
   p = argparse.ArgumentParser(description="CareLink history store (docs/data-store.md)")
   sub = p.add_subparsers(dest="cmd", required=True)
   sub.add_parser("summary").add_argument("dir")
   sub.add_parser("rebuild").add_argument("dir")
   b = sub.add_parser("backup")
   b.add_argument("dir"); b.add_argument("outbox"); b.add_argument("recipients")
   b.add_argument("--day", help="local date YYYY-MM-DD (default: yesterday)")
   a = p.parse_args()
   if a.cmd == "summary":
      s = Store(a.dir)
      print(json.dumps(s.summary(), indent=1))
   elif a.cmd == "rebuild":
      rebuild(a.dir)
   else:
      backup(a.dir, a.outbox, a.recipients, a.day)


if __name__ == "__main__":
   main()
