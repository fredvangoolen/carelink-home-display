#!/usr/bin/env python3
###############################################################################
#
#  CareLink desktop monitor
#
#  The Core Ink display's screen in a window on the patient's (or a
#  caregiver's) own computer: a backup when no display is at hand, and a way
#  to see what the proxy serves without a board on the desk.
#
#  Only the Python standard library: on Windows and macOS a python.org install
#  is all it needs, on Linux also python3-tk. See desktop/README.md.
#
#    python3 minimed_desktop.py                     window, asks for the proxy once
#    python3 minimed_desktop.py --proxy carelink-01 window, this proxy (remembered)
#    python3 minimed_desktop.py --check             fetch once, print, exit
#    python3 minimed_desktop.py --file data.json    show a saved response
#    python3 minimed_desktop.py --debug             log every poll
#
#  The rules for what is shown - age, staleness, link faults, alarms - are the
#  firmware's (firmware/minimed-coreink), not those of the M5 monitor this
#  started from. Each has produced a plausible-looking wrong answer before;
#  the comments say which. Change them in both places or neither.
#
#  Based on minimed-mon-pc.py from Ondrej Wisniewski's M5 Minimed Monitor
#  (https://github.com/ondrej1024/m5-minimed-monitor), GPL-3.0. Rewritten by
#  Frederik, 2026.
#
#  This program is free software: you can redistribute it and/or modify it
#  under the terms of the GNU General Public License as published by the Free
#  Software Foundation, either version 3 of the License, or (at your option)
#  any later version. It is distributed WITHOUT ANY WARRANTY; see LICENSE.md
#  in the root of this repository.
#
###############################################################################

import argparse
import atexit
import email.utils
import json
import math
import os
import queue
import shutil
import struct
import subprocess
import sys
import tempfile
import threading
import time
import urllib.error
import urllib.request
import wave

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from faults import FAULT_MAP, FAULT_TEXT, LOW_GLUCOSE_IDS, HIGH_GLUCOSE_IDS  # noqa: E402

# The desktop app's version, in CHANGELOG.md; raise it with any change a
# user would notice. Tagged desktop-v<VERSION>.
VERSION = "1.6"

# ----------------------------------------------------------------- settings

DEFAULT_PORT = 8081
POLL_S = 60              # the pump uploads every 5 minutes; a minute keeps the lag small
TIMEOUT_S = 10           # a hung proxy must not freeze the window (the M5 version had none)
FAIL_STREAK_SHOWN = 3    # polls in a row without an answer before "No link to proxy"
STALE_READING_S = 20 * 60
ALARM_RECENCY_S = 15 * 60
ALARM_REPEAT_S = 5 * 60  # the display's cadence: one beep per 5-minute cycle
LAST_READING_BIG_S = 20 * 60   # how long the last reading stands in, big and in brackets
SG_FLOOR_MGDL, SG_CEIL_MGDL = 40, 400   # the sensor's scale; beyond it, "<40" and ">400"
HYPO_MGDL = 70
HYPER_MGDL = 180
TARGET_MGDL = 100        # the pump's glucose target: a reference line on the trend, no rule uses it
NEED_LOGIN_MARKER = "Valid token required"   # the proxy's own status string

# The trend: the proxy's /carelink/trend, 36 readings 5 minutes apart. The
# same window and scale as the display's trend screen: it ends NOW, so a line
# that stops short means no readings since. The scale follows the readings
# but always keeps 70 and 180 in view (trend_scale).
TREND_SLOTS = 36
TREND_SLOTS_12H = 144     # /carelink/trend12h, the 12-hour view; its last 36 are the 3 hours
TREND_STEP_S = 300
TREND_LABEL_EVERY_12H = 3  # hour labels over 12 hours: every third hour, ticks every hour
TREND_Y_FLOOR, TREND_Y_CEIL = 40, 400   # what the sensor can read
TREND_Y_PAD, TREND_Y_STEP = 10, 20
TREND_Y_TOP_PLAIN = 200   # the narrowest scale's top: not labelled, it would sit on 180
# Meals and boluses from /carelink/events, in a lane over the chart
# (insulin: a thin bar per auto correction, and under that row a vial per
# bolus, apart so neither hides the other) and one under it (meals), as on
# the proxy's page. Not on the display. The lanes only
# while the proxy has the URL; the amounts written out in the 3-hour view.
EVENT_LANE = 26
CORR_ROW = 18     # the corrections' row, over the vials
BASAL_ROW = 18    # auto mode's basal, a step bar per 5 minutes, just over the corrections
BASAL_MIN_SCALE = 0.05   # U per 5 minutes at the row's full height, at least
EVENT_TYPES = ("MEAL", "BOLUS", "CORRECTION", "BASAL")


def trend_scale(lo, hi):
    """(ymin, ymax) for readings lo..hi (0 = none), the display's rule: the
    lower of 70 and lo to the higher of 180 and hi, widened by 10, rounded
    out to 20, within 40-400. At least 60-200, so a quiet line stays quiet."""
    a = min(HYPO_MGDL, lo) if lo > 0 else HYPO_MGDL
    b = max(HYPER_MGDL, hi)
    a = (a - TREND_Y_PAD) // TREND_Y_STEP * TREND_Y_STEP
    b = -(-(b + TREND_Y_PAD) // TREND_Y_STEP) * TREND_Y_STEP
    return max(a, TREND_Y_FLOOR), min(b, TREND_Y_CEIL)

LINK_OK, LINK_NO_SENSOR, LINK_PROXY_NO_DATA, LINK_PROXY_LOGIN, LINK_NO_PROXY = range(5)
LINK_TEXT = {
    LINK_NO_SENSOR: "No sensor data",
    LINK_PROXY_NO_DATA: "Proxy has no data",
    LINK_PROXY_LOGIN: "CareLink login needed",
    LINK_NO_PROXY: "No link to proxy",
}

DEBUG = False


def log(msg):
    if DEBUG:
        print(time.strftime("%H:%M:%S"), msg, file=sys.stderr, flush=True)


# ------------------------------------------------------------------- config

def config_path():
    if sys.platform == "win32":
        base = os.environ.get("APPDATA") or os.path.expanduser("~")
    elif sys.platform == "darwin":
        base = os.path.expanduser("~/Library/Application Support")
    else:
        base = os.environ.get("XDG_CONFIG_HOME") or os.path.expanduser("~/.config")
    return os.path.join(base, "carelink-monitor", "config.json")


def load_config():
    try:
        with open(config_path(), encoding="utf-8") as f:
            cfg = json.load(f)
        return cfg if isinstance(cfg, dict) else {}
    except (OSError, ValueError):
        return {}


def save_config(cfg):
    path = config_path()
    os.makedirs(os.path.dirname(path), exist_ok=True)
    with open(path, "w", encoding="utf-8") as f:
        json.dump(cfg, f, indent=1)


def normalise_proxy(text):
    """'carelink-01', 'carelink-01:8081' or 'http://x:8081/' -> 'host:port'."""
    text = (text or "").strip()
    for prefix in ("http://", "https://"):
        if text.lower().startswith(prefix):
            text = text[len(prefix):]
    text = text.split("/")[0]
    if not text:
        return ""
    if ":" not in text:
        text = "%s:%d" % (text, DEFAULT_PORT)
    return text


# -------------------------------------------------------------------- fetch

class Reply:
    def __init__(self, status=0, body=b"", server_epoch=None, error="", gateway=""):
        self.gateway = gateway     # X-Gateway-Version; "" from a proxy before 1.1
        self.status = status
        self.body = body
        self.server_epoch = server_epoch
        self.error = error


def http_get(proxy, path):
    url = "http://%s/%s" % (proxy, path)
    try:
        with urllib.request.urlopen(url, timeout=TIMEOUT_S) as r:
            body = r.read()
            date = r.headers.get("Date")
            gateway = r.headers.get("X-Gateway-Version", "")
            status = r.status
    except urllib.error.HTTPError as e:
        return Reply(status=e.code, error="HTTP %d" % e.code)
    except (urllib.error.URLError, OSError, ValueError) as e:
        return Reply(error=str(getattr(e, "reason", e)))
    server_epoch = None
    if date:
        try:
            server_epoch = email.utils.parsedate_to_datetime(date).timestamp()
        except (TypeError, ValueError):
            pass
    return Reply(status=status, body=body, server_epoch=server_epoch, gateway=gateway)


def gateway_text(v):
    """The proxy's version for people: None = no answer yet."""
    if v is None:
        return "not reached yet"
    return v or "older than 1.1"


def proxy_wants_login(proxy):
    # Only asked when the data answer was empty. The two empty cases need
    # opposite responses: a proxy starting up fixes itself in a minute, an
    # expired token needs a person and a CAPTCHA, and otherwise sits dead
    # for days.
    r = http_get(proxy, "")
    return r.status == 200 and NEED_LOGIN_MARKER in r.body.decode("utf-8", "replace")


# ------------------------------------------------------------------ parsing

def norm_fault_id(fault_id):
    """'84' -> '084'. CareLink sends faultId as a plain number, the tables
    keep three digits; every code below 100 was "Unknown error code" until
    this (seen 2026-11-29, a pump battery change). Same rule as the firmware's
    pad_id() and the page's normFaultId()."""
    s = str(fault_id)
    return s.zfill(3) if s.isdigit() and len(s) < 3 else s


def fault_text(fault_id):
    fault_id = norm_fault_id(fault_id)
    canon = FAULT_MAP.get(fault_id, fault_id)
    return FAULT_TEXT.get(canon, "Unknown error code %s" % fault_id)


def parse_local(dt):
    """'yyyy-mm-ddThh:mm:ss...' -> epoch, reading the digits as LOCAL time.

    lastAlarm.dateTime carries the pump's local wall-clock time, whatever its
    suffix says (confirmed on the display: adding an offset showed it 2 hours
    ahead in CEST). Reading it as this computer's local time is right as long
    as the computer is in the patient's time zone. Returns 0 on any failure;
    0 must never pass for a recent alarm, which would also mean a false beep.
    """
    try:
        date, clock = dt.split("T")
        y, mo, d = (int(x) for x in date.split("-"))
        h, mi, s = (int(x) for x in clock[:8].split(":"))
        return time.mktime((y, mo, d, h, mi, s, 0, 0, -1))
    except (AttributeError, ValueError, OverflowError):
        return 0


def alarm_key(last_alarm):
    """What tells one notification from another: its GUID, else id and time."""
    if not isinstance(last_alarm, dict):
        return None
    return last_alarm.get("GUID") or "%s@%s" % (
        norm_fault_id(last_alarm.get("faultId") or ""), last_alarm.get("dateTime"))


def resolve_alarm(last_alarm, sg, now, seen_before=False):
    """(text, local epoch, is_alarm, key) for a recent and still-current alarm, or None.

    seen_before: an earlier poll already carried this same notification. One
    the pump has cleared (the proxy's "cleared": true) shows on the first
    poll that carries it, and not after: CareLink's dateTime is then the
    moment it was cleared, so the 15-minute window alone kept a finished
    alert up for 15 more minutes (2026-12-01).
    """
    if not isinstance(last_alarm, dict):
        return None
    if last_alarm.get("cleared") is True and seen_before:
        return None
    at = parse_local(last_alarm.get("dateTime"))
    if not at or at <= now - ALARM_RECENCY_S:
        return None
    fault_id = norm_fault_id(last_alarm.get("faultId") or "")
    if not fault_id:
        return None
    canon = FAULT_MAP.get(fault_id, fault_id)
    # A low/high notification goes stale the moment the reading recovers -
    # showing it then is worse than showing nothing.
    if sg > 0:
        if canon in LOW_GLUCOSE_IDS and sg > HYPO_MGDL:
            return None
        if canon in HIGH_GLUCOSE_IDS and sg < HYPER_MGDL:
            return None
    return fault_text(fault_id), at, last_alarm.get("type") == "ALARM", alarm_key(last_alarm)


def alarm_rows(hist):
    """alarmHistory -> [(when, kind, text)], newest first; when = 'dd/mm hh:mm' read
    from the digits of dateTime, the pump's local wall clock like lastAlarm's.
    The display's LAST ALARMS screen and the page show the same rows."""
    rows = []
    for a in hist or []:
        dt = str(a.get("dateTime") or "")
        when = "%s/%s %s" % (dt[8:10], dt[5:7], dt[11:16]) if len(dt) >= 16 else "--"
        kind = "alarm" if a.get("type") == "ALARM" else "alert"
        rows.append((when, kind, fault_text(a.get("faultId") or "")))
    return rows


def get(d, *keys, default=None):
    for k in keys:
        if not isinstance(d, dict) or k not in d:
            return default
        d = d[k]
    return default if d is None else d


def num(v, default):
    return v if isinstance(v, (int, float)) and not isinstance(v, bool) else default


def reading_time(stamp, last_update):
    """A reading's own time, never later than the upload that carried it: with
    a pump clock that runs ahead the upload is the honest limit. A stamp that
    is too old is left alone. The display and the page do the same."""
    if not stamp:
        return 0
    return min(stamp, last_update) if last_update else stamp


def glucose_text(sg):
    if sg < SG_FLOOR_MGDL:
        return "<%d" % SG_FLOOR_MGDL
    if sg > SG_CEIL_MGDL:
        return ">%d" % SG_CEIL_MGDL
    return "%d" % sg


def parse(doc):
    """The proxy's /carelink/nohistory object -> the fields the screen shows."""
    s = {}
    have = get(doc, "conduitInRange") is True and get(doc, "conduitMedicalDeviceInRange") is True
    s["haveData"] = have
    sg = num(get(doc, "lastSG", "sg"), 0)
    s["sg"] = int(sg) if sg > 0 else 0
    # Off the sensor's scale CareLink sends no number, only a state. Kept as
    # 39 or 401, so every rule sees a low or a high; written "<40", ">400".
    sg_state = get(doc, "lastSG", "sensorState")
    if not s["sg"] and sg_state == "SG_BELOW_40_MGDL":
        s["sg"] = SG_FLOOR_MGDL - 1
    if not s["sg"] and sg_state == "SG_ABOVE_400_MGDL":
        s["sg"] = SG_CEIL_MGDL + 1
    s["warmUp"] = sg_state == "WARM_UP"

    # Integer division: the value is Unix ms. The MicroPython builds divided
    # in float32 and were off by up to a minute.
    ms = num(get(doc, "lastConduitUpdateServerDateTime"), 0)
    s["lastUpdate"] = int(ms) // 1000 if ms > 0 else 0
    s["readingAt"] = reading_time(parse_local(get(doc, "lastSG", "timestamp")), s["lastUpdate"])

    s["trend"] = "NONE"
    s["insulin"] = s["battery"] = s["reservoir"] = None
    s["sageHours"] = 255
    s["sensorState"] = ""
    if have:
        s["insulin"] = num(get(doc, "activeInsulin", "amount"), None)
        s["battery"] = num(get(doc, "pumpBatteryLevelPercent"), None)
        s["reservoir"] = num(get(doc, "reservoirRemainingUnits"), None)
        s["sageHours"] = num(get(doc, "sensorDurationHours"), 255)
        s["sensorState"] = str(get(doc, "sensorState", default=""))
        # The trend means something only with auto mode on.
        if get(doc, "therapyAlgorithmState", "autoModeShieldState", default="FEATURE_OFF") != "FEATURE_OFF":
            s["trend"] = str(get(doc, "lastSGTrend", default="NONE"))

    # A pump banner (suspend, BG required) outranks the generic status line.
    banner = ""
    sysmsg = get(doc, "systemStatusMessage", default="")
    if isinstance(sysmsg, str) and sysmsg and sysmsg != "NO_ERROR_MESSAGE":
        banner = sysmsg
    banners = get(doc, "pumpBannerState", default=[])
    if isinstance(banners, list) and banners and isinstance(banners[0], dict) and banners[0].get("type"):
        banner = str(banners[0]["type"])
    # Plain words for the one banner that reads like a fault code; the display
    # and the page do the same.
    if banner == "DELIVERY_SUSPEND":
        banner = "Pump suspended"
    s["banner"] = banner.replace("_", " ")

    s["lastAlarm"] = get(doc, "lastAlarm")
    # The last alarms CareLink holds, newest first (the proxy's alarmHistory);
    # None = an older proxy that does not send them.
    hist = get(doc, "alarmHistory")
    s["alarmHistory"] = [a for a in hist if isinstance(a, dict)] if isinstance(hist, list) else None
    s["pumpInRange"] = get(doc, "conduitMedicalDeviceInRange")
    s["phoneInRange"] = get(doc, "conduitInRange")
    s["stats"] = tuple(num(get(doc, k), -1) for k in
                       ("timeInRange", "aboveHyperLimit", "belowHypoLimit", "averageSG"))
    # The three shares must add up to 100. While the phone is offline CareLink
    # sends timeInRange 0 with the others unchanged; such a set is dropped and
    # the last good one shown instead (Model.last_good_stats), as on the
    # display. 100 - above - below is not worked out: CareLink did not say it.
    if not stats_consistent(s["stats"]):
        s["stats"] = (-1, -1, -1, -1)
    return s


def parse_trend(body, nslots=TREND_SLOTS):
    """A trend answer -> {"end": epoch, "sg": [144 ints], "long": bool} or None.

    Always 144 slots, right-aligned: a 3-hour answer (an older proxy) fills
    the newest 36 and "long" is False. "end" is local wall clock like
    lastAlarm.dateTime, read the same way."""
    try:
        doc = json.loads(body)
    except ValueError:
        return None
    if not isinstance(doc, dict) or doc.get("step") != TREND_STEP_S:
        return None
    sgs = doc.get("sg")
    end = parse_local(doc.get("end"))
    if not isinstance(sgs, list) or len(sgs) != nslots or not end:
        return None
    sg = [0] * (TREND_SLOTS_12H - nslots) + [int(v) if num(v, 0) > 0 else 0 for v in sgs]
    return {"end": end, "sg": sg, "long": nslots == TREND_SLOTS_12H}


def fetch_trend(proxy):
    """The trend, or None when the proxy has none (404: none yet, or too old).

    12 hours; the 3-hour URL only after a 404, which is what a proxy without
    /carelink/trend12h answers, as on the display."""
    r = http_get(proxy, "carelink/trend12h")
    if r.status == 200:
        return parse_trend(r.body, TREND_SLOTS_12H)
    if r.status != 404:
        return None
    r = http_get(proxy, "carelink/trend")
    return parse_trend(r.body) if r.status == 200 else None


def parse_events(body):
    """An events answer -> [{"t": epoch, "type": ..., "amount": ...}] or None."""
    try:
        doc = json.loads(body)
    except ValueError:
        return None
    if not isinstance(doc, dict) or not isinstance(doc.get("events"), list):
        return None
    out = []
    for e in doc["events"]:
        if not isinstance(e, dict):
            continue
        t, kind, amount = parse_local(e.get("t")), e.get("type"), e.get("amount")
        if t and kind in EVENT_TYPES and isinstance(amount, (int, float)) and not isinstance(amount, bool):
            out.append({"t": t, "type": kind, "amount": float(amount)})
    return out


# What fetch_events() answers for an older proxy (a 404): no lanes, as
# opposed to None, a failed fetch that keeps the previous list.
NO_EVENTS_URL = "no events URL"


def fetch_events(proxy):
    r = http_get(proxy, "carelink/events")
    if r.status == 404:
        return NO_EVENTS_URL
    return parse_events(r.body) if r.status == 200 else None


def event_text(e):
    """The pump's amounts as it shows them: units to 0.025, grams whole."""
    if e["type"] == "MEAL":
        return "meal, %d g carbs" % round(e["amount"])
    return "%s, %s U" % ("bolus" if e["type"] == "BOLUS" else "auto correction",
                         ("%.3f" % e["amount"]).rstrip("0").rstrip("."))


STATS_SUM_TOLERANCE = 2


def stats_consistent(st):
    shares = st[:3]
    return min(shares) >= 0 and abs(sum(shares) - 100) <= STATS_SUM_TOLERANCE


def poll(proxy, source_file=None):
    """One fetch. Returns (link, state-or-None, reply, raw text, trend-or-None,
    events: a list, NO_EVENTS_URL, or None)."""
    if source_file:
        with open(source_file, "rb") as f:
            reply = Reply(status=200, body=f.read())
    else:
        reply = http_get(proxy, "carelink/nohistory")
    if reply.status != 200:
        return LINK_NO_PROXY, None, reply, "", None, None
    raw = reply.body.decode("utf-8", "replace")
    try:
        doc = json.loads(raw)
    except ValueError:
        doc = None
    # A proxy holding nothing sends the JSON string "" (200, 2 bytes). An
    # answer, so not a link failure - but not a reading either, and it must
    # replace the old one: the screen may not keep showing a reading the
    # proxy can no longer stand behind.
    if not isinstance(doc, dict):
        link = LINK_PROXY_LOGIN if (not source_file and proxy_wants_login(proxy)) else LINK_PROXY_NO_DATA
        return link, None, reply, raw, None, None
    s = parse(doc)
    trend = None if source_file else fetch_trend(proxy)
    events = None if source_file else fetch_events(proxy)
    return (LINK_OK if s["sg"] > 0 else LINK_NO_SENSOR), s, reply, raw, trend, events


# ----------------------------------------------------------------- the view

def age_text(age_s):
    m = int(age_s // 60)
    if m < 1:
        return "now"
    if m < 60:
        return "%d min" % m
    if m < 24 * 60:
        return "%d h %d min" % (m // 60, m % 60)
    if m < 48 * 60:
        return "1 day"
    return "%d days" % (m // (24 * 60))


TREND_ARROWS = {
    "UP_TRIPLE": "↑↑↑", "UP_DOUBLE": "↑↑", "UP": "↑",
    "NONE": "→",
    "DOWN": "↓", "DOWN_DOUBLE": "↓↓", "DOWN_TRIPLE": "↓↓↓",
}


class Model:
    """Everything the screen needs, updated by polls and read by the clock tick."""

    def __init__(self):
        self.state = None          # last parsed answer, None = none (or no longer valid)
        self.link = LINK_OK        # the link state SHOWN (after smoothing)
        self.fail_streak = 0
        self.skew = 0.0            # proxy clock minus this computer's clock
        self.last_good_sg = 0
        self.last_good_at = 0      # when last_good_sg was taken, epoch; 0 = not known
        self.last_poll = None     # local time of the last poll, for the status line
        self.raw = ""
        self.reply = None
        self.gateway = None        # the proxy's version, from its last answer; "" = before 1.1
        self.trend = None          # last good /carelink/trend, kept across a failed fetch
        self.events = None         # /carelink/events as parse_events(); None = proxy without it
        self.last_good_stats = None  # last 24-h stats that added up to 100
        self.alarm_seen = None     # alarm_key() of the lastAlarm an earlier poll carried

    def now(self):
        # The proxy's clock, not this computer's: a PC that is minutes off
        # would otherwise misjudge the reading's age and every alarm window.
        return time.time() + self.skew

    def apply(self, link, state, reply, raw, trend=None, events=None):
        self.last_poll = time.time()
        self.reply = reply
        if reply.status:
            self.gateway = reply.gateway
        if reply.server_epoch:
            self.skew = reply.server_epoch - time.time()
        if link == LINK_NO_PROXY:
            # One missed poll is a hiccup: keep the last reading, whose age
            # keeps counting on screen. Several in a row get a banner.
            self.fail_streak += 1
            if self.fail_streak >= FAIL_STREAK_SHOWN:
                self.link = LINK_NO_PROXY
            return
        self.fail_streak = 0
        self.raw = raw
        self.link = link
        if state:
            key = alarm_key(state["lastAlarm"])
            state["alarmSeenBefore"] = key is not None and key == self.alarm_seen
            if key is not None:
                self.alarm_seen = key
        self.state = state
        if state and state["sg"] > 0:
            self.last_good_sg = state["sg"]
            self.last_good_at = state["readingAt"] or state["lastUpdate"]
        if trend:
            self.trend = trend
        # No reading now: the trend's newest may be one no poll here ever saw
        # (it reached CareLink late, or this program just started).
        if state and not state["sg"] and self.trend and self.trend["sg"][-1]:
            at = reading_time(self.trend["end"], state["lastUpdate"])
            if at > self.last_good_at:
                self.last_good_sg = self.trend["sg"][-1]
                self.last_good_at = at
        if events == NO_EVENTS_URL:
            self.events = None
        elif events is not None:
            self.events = events
        if state and min(state["stats"]) >= 0:
            self.last_good_stats = state["stats"]

    def age(self):
        if not self.state or not self.state["lastUpdate"]:
            return None
        return max(0.0, self.now() - self.state["lastUpdate"])

    def shown(self):
        """(text, value, old) of the big figure. With no current reading the
        last one stands in for up to 20 minutes, in brackets; after that, or
        while a new sensor warms up, "---" with value 0."""
        s = self.state
        if s and self.link != LINK_NO_PROXY and s["sg"]:
            return glucose_text(s["sg"]), s["sg"], False
        if (self.last_good_sg and self.last_good_at and not (s and s["warmUp"])
                and -300 < self.now() - self.last_good_at < LAST_READING_BIG_S):
            return "[%s]" % glucose_text(self.last_good_sg), self.last_good_sg, True
        return "---", 0, False

    def reading_label(self):
        """Beside the unit: when the reading was taken, after its value in
        small brackets once the figure is "---"."""
        if not self.last_good_sg:
            return ""
        parts = [] if self.shown()[1] else ["[%s]" % glucose_text(self.last_good_sg)]
        if self.last_good_at and self.now() - self.last_good_at < 24 * 3600:
            parts.append(time.strftime("%H:%M", time.localtime(self.last_good_at)))
        return " ".join(parts)

    def alarm(self):
        if not self.state or self.link == LINK_NO_PROXY:
            return None
        return resolve_alarm(self.state["lastAlarm"], self.state["sg"], self.now(),
                             self.state.get("alarmSeenBefore", False))

    def banner(self):
        """(text, kind) with kind in alarm/link/stale/pump, or ('', None).

        The display's order: an alarm outranks everything; a link fault or a
        stale reading outranks the pump banner, which is exactly as old as
        the reading when the link is down.
        """
        a = self.alarm()
        if a:
            return "%s (%s)" % (a[0], time.strftime("%H:%M", time.localtime(a[1]))), "alarm"
        age = self.age()
        # With no reading but the pump in touch with the phone, the pump's own
        # banner (DELIVERY SUSPEND when it is disconnected) says why; it
        # outranks "No sensor data", which only restates it.
        if (self.link == LINK_NO_SENSOR and self.state and self.state["banner"]
                and self.state["pumpInRange"] is True):
            return self.state["banner"], "pump"
        if self.link == LINK_NO_SENSOR and self.shown()[2]:
            return "", None     # the bracketed figure and its time already say it
        if self.link == LINK_NO_SENSOR and self.last_good_at:
            # Since when there has been no glucose value, from the last
            # reading, not from the last upload: the phone keeps uploading
            # without one through a sensor gap, so that age stayed under 5
            # minutes however long the gap lasted. Past a day a clock time is
            # ambiguous, so it says how long instead.
            gap = max(0.0, self.now() - self.last_good_at)
            if gap < 24 * 3600:
                since = time.strftime("%H:%M", time.localtime(self.last_good_at))
                return "%s since %s" % (LINK_TEXT[self.link], since), "link"
            return "%s for %s" % (LINK_TEXT[self.link], age_text(gap)), "link"
        if self.link != LINK_OK:
            return LINK_TEXT[self.link], "link"
        if age is not None and age >= STALE_READING_S:
            return "No new reading for %s" % age_text(age), "stale"
        if self.state and self.state["banner"]:
            return self.state["banner"], "pump"
        return "", None

    def summary(self):
        """Plain text of what the window would show, for --check and the log."""
        lines = []
        s = self.state
        sg = s["sg"] if s and self.link != LINK_NO_PROXY else 0
        arrow = TREND_ARROWS.get(s["trend"], "") if s and SG_FLOOR_MGDL <= sg <= SG_CEIL_MGDL else ""
        lines.append("glucose   %s mg/dL %s" % (self.shown()[0], arrow))
        lines.append("reading   %s" % (self.reading_label() or "-"))
        text, kind = self.banner()
        lines.append("banner    %s%s" % (text or "-", " [%s]" % kind if kind else ""))
        age = self.age()
        lines.append("uploaded  %s" % (("now" if age < 60 else "%s ago" % age_text(age)) if age is not None else "no data"))
        if s:
            lines.append("insulin   %s U" % ("%.1f" % s["insulin"] if s["insulin"] is not None else "--"))
            lines.append("pump      battery %s %%, reservoir %s U, sensor %s"
                         % (s["battery"] if s["battery"] is not None else "--",
                            "%.0f" % s["reservoir"] if s["reservoir"] is not None else "--",
                            sensor_text(s) or "--"))
            lines.append("comms     pump-phone %s, phone-cloud %s" % (s["pumpInRange"], s["phoneInRange"]))
        t = self.trend
        lines.append("trend     %s" % ("%d readings in %d h, newest %s" % (
            sum(1 for v in t["sg"] if v), 12 if t["long"] else 3,
            time.strftime("%H:%M", time.localtime(t["end"])))
            if t else "none"))
        ev = self.events
        lines.append("events    %s" % ("proxy has no events URL" if ev is None else
                     "%d meals, %d boluses, %d auto corrections, %d basal" % tuple(
                         sum(1 for e in ev if e["type"] == k) for k in EVENT_TYPES)))
        lines.append("clock    proxy is %+.0f s from this computer" % self.skew)
        return "\n".join(lines)


def sensor_text(s):
    if s["sensorState"] == "CHANGE_SENSOR":
        return "change"
    h = s["sageHours"]
    if h == 255 or h is None:
        return ""
    return "%d d" % round(h / 24) if h > 9 else "%d h" % h


# -------------------------------------------------------------------- sound

class Sound:
    """Two tones written to WAV files once, played the way each OS allows.

    Generated rather than shipped, so the program stays one directory of
    text files. The terminal bell is the last resort: quiet, but not silent.
    """

    def __init__(self, tk_root=None):
        self.root = tk_root
        self.dir = tempfile.mkdtemp(prefix="carelink-monitor-")
        atexit.register(shutil.rmtree, self.dir, True)
        self.files = {
            "alarm": self._write("alarm.wav", [(1800, 0.25), (0, 0.1)] * 3 + [(1800, 0.4)]),
            "alert": self._write("alert.wav", [(1200, 0.35), (0, 0.1), (1500, 0.35)]),
        }
        self.player = self._find_player()

    def _write(self, name, notes, rate=22050):
        path = os.path.join(self.dir, name)
        frames = bytearray()
        for freq, dur in notes:
            n = int(rate * dur)
            for i in range(n):
                # 5 ms ramps at both ends of each note: no clicks.
                env = min(1.0, i / (rate * 0.005), (n - i) / (rate * 0.005))
                v = math.sin(2 * math.pi * freq * i / rate) * env if freq else 0.0
                frames += struct.pack("<h", int(v * 26000))
        with wave.open(path, "wb") as w:
            w.setnchannels(1)
            w.setsampwidth(2)
            w.setframerate(rate)
            w.writeframes(bytes(frames))
        return path

    def _find_player(self):
        if sys.platform == "win32":
            return "winsound"
        candidates = ["afplay"] if sys.platform == "darwin" else ["paplay", "pw-play", "aplay"]
        for c in candidates:
            if shutil.which(c):
                return c
        return None

    def play(self, kind):
        path = self.files["alarm" if kind == "alarm" else "alert"]
        log("sound: %s via %s" % (kind, self.player or "bell"))
        try:
            if self.player == "winsound":
                import winsound
                winsound.PlaySound(path, winsound.SND_FILENAME | winsound.SND_ASYNC)
                return
            if self.player:
                args = [self.player, path] if self.player != "aplay" else ["aplay", "-q", path]
                subprocess.Popen(args, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
                return
        except Exception as e:
            log("sound failed: %s" % e)
        if self.root is not None:
            self.root.bell()

    def describe(self):
        return self.player or "the system bell only (no audio player found)"


# ------------------------------------------------------------------- window

COLORS = {
    "bg": "#101418", "fg": "#ffffff", "dim": "#9aa4ad",
    "low": "#d32f2f", "high": "#f9a825", "high_fg": "#101418",
    "alarm": "#d32f2f", "link": "#ef6c00", "stale": "#ef6c00", "pump": "#37474f",
    "band": "#17301f",     # 70-180 behind the trend line
    "panel": "#1b2229",    # the alarm log button
    "alarm_btn": "#ff6b6b",  # its text: red, readable on the dark background
}


class Window:
    def __init__(self, args, cfg):
        import tkinter as tk
        from tkinter import font as tkfont
        self.tk = tk
        self.args = args
        self.cfg = cfg
        self.model = Model()
        self.results = queue.Queue()
        self.wake = threading.Event()
        self.alarm_key = None
        self.alarm_sounded = 0.0

        # The class name ties the window to its menu launcher (install-linux.sh).
        self.root = root = tk.Tk(className="carelink-monitor")
        root.title("CareLink monitor")
        root.configure(bg=COLORS["bg"])
        root.minsize(420, 500)
        root.geometry("520x600")
        self.sound = Sound(root)

        family = "Segoe UI" if sys.platform == "win32" else ("Helvetica Neue" if sys.platform == "darwin" else "DejaVu Sans")
        if family not in tkfont.families(root):
            family = "Helvetica"
        f = lambda size, weight="normal": tkfont.Font(root=root, family=family, size=size, weight=weight)
        self.font_sg = f(72, "bold")
        self.font_trend = f(40, "bold")
        self.font_banner = f(15, "bold")
        self.font_text = f(13)
        self.font_small = f(10)
        self.font_small_bold = f(10, "bold")

        self._menu()

        bg, fg, dim = COLORS["bg"], COLORS["fg"], COLORS["dim"]
        C_PANEL = COLORS["panel"]
        top = self.top = tk.Frame(root, bg=bg)
        top.pack(fill="x", padx=16, pady=(12, 0))
        self.sg = tk.Label(top, text="---", font=self.font_sg, bg=bg, fg=fg, anchor="w")
        self.sg.pack(side="left")
        self.trend = tk.Label(top, text="", font=self.font_trend, bg=bg, fg=fg, anchor="w")
        self.trend.pack(side="left", padx=(12, 0))

        unit_row = tk.Frame(root, bg=bg)
        unit_row.pack(fill="x", padx=16)
        tk.Label(unit_row, text="mg/dL", font=self.font_text, bg=bg, fg=dim).pack(side="left")
        # The alarm log, on the unit's row: a click swaps the pump values
        # below for the last alarms CareLink holds, another click swaps back,
        # as a press of the display's switch does on its main screen.
        self.alarm_btn = tk.Label(unit_row, text="\u26a0 Alarms", font=self.font_small_bold, bg=C_PANEL,
                                  fg=COLORS["alarm_btn"], padx=8, pady=1, cursor="hand2")
        self.alarm_btn.pack(side="right")
        self.alarm_btn.bind("<Button-1>", lambda e: self._toggle_alarms())
        self.show_alarms = False
        # When the reading was taken; once the figure is "---", the last value
        # in brackets before it (Model.reading_label).
        self.prev = tk.Label(unit_row, text="", font=self.font_text, bg=bg, fg=dim)
        self.prev.pack(side="right", padx=(0, 16))

        self.banner = tk.Label(root, text="", font=self.font_banner, bg=bg, fg=fg,
                               wraplength=480, justify="center", pady=6)
        self.banner.pack(fill="x", padx=16, pady=(8, 0))
        root.bind("<Configure>", lambda e: self.banner.configure(wraplength=max(200, root.winfo_width() - 40)))

        info = self.info = tk.Frame(root, bg=bg)
        info.pack(fill="x", padx=16, pady=(10, 0))
        # In the pump values' place while the alarm log is on.
        self.alarms = tk.Frame(root, bg=bg)
        self.insulin = self._kv(info, "Act. insulin", 0)
        self.battery = self._kv(info, "Pump battery", 1)
        self.reservoir = self._kv(info, "Reservoir", 2)
        self.sensor = self._kv(info, "Sensor", 3)
        for c in range(4):
            info.columnconfigure(c, weight=1)

        bottom = tk.Frame(root, bg=bg)
        bottom.pack(fill="x", side="bottom", padx=16, pady=(0, 10))
        self.stats = tk.Label(bottom, text="", font=self.font_small, bg=bg, fg=dim, anchor="w")
        self.stats.pack(side="top", fill="x")
        row = tk.Frame(bottom, bg=bg)
        row.pack(side="top", fill="x")
        self.updated = tk.Label(row, text="Now", font=self.font_text, bg=bg, fg=fg, anchor="w")
        self.updated.pack(side="left")
        self.clock = tk.Label(row, text="--:--", font=self.font_text, bg=bg, fg=fg)
        self.clock.pack(side="right")

        # The trend, between the values and the bottom rows; it takes
        # whatever height the window gives it. 3 hours, or 12: the switch in
        # its header, or a click on the chart. Starts at 12: a window on a
        # desk has the room, where the display's small panel starts at 3.
        self.trend_hours = 12
        head = tk.Frame(root, bg=bg)
        head.pack(fill="x", padx=16, pady=(12, 0))
        self.chart_title = tk.Label(head, text="", font=self.font_small, bg=bg, fg=dim, anchor="w")
        self.chart_title.pack(side="left")
        self.range_btn = {}
        for h in (12, 3):
            b = tk.Label(head, text="%d h" % h, font=self.font_small, bg=bg, fg=dim,
                         padx=6, cursor="hand2")
            b.pack(side="right")
            b.bind("<Button-1>", lambda e, h=h: self._set_trend_hours(h))
            self.range_btn[h] = b
        self.chart = tk.Canvas(root, bg=bg, highlightthickness=0, height=220, cursor="hand2")
        self.chart.pack(fill="both", expand=True, padx=16, pady=(2, 6))
        self.chart.bind("<Button-1>", lambda e: self._set_trend_hours(15 - self.trend_hours))
        self._set_trend_hours(12)

        threading.Thread(target=self._poller, daemon=True).start()
        root.after(200, self._tick)

    def _set_trend_hours(self, hours):
        self.trend_hours = hours
        self.chart_title.configure(text="Last %d hours" % hours)
        for h, b in self.range_btn.items():
            b.configure(fg=COLORS["fg"] if h == hours else COLORS["dim"],
                        font=self.font_small_bold if h == hours else self.font_small)
        self._draw_trend()

    def _kv(self, parent, label, col):
        tk = self.tk
        tk.Label(parent, text=label, font=self.font_small, bg=COLORS["bg"], fg=COLORS["dim"]).grid(row=0, column=col, sticky="w")
        v = tk.Label(parent, text="--", font=self.font_text, bg=COLORS["bg"], fg=COLORS["fg"])
        v.grid(row=1, column=col, sticky="w")
        return v

    def _menu(self):
        tk = self.tk
        bar = tk.Menu(self.root)
        m = tk.Menu(bar, tearoff=0)
        m.add_command(label="Refresh now", command=self.wake.set)
        self.on_top = tk.BooleanVar(value=bool(self.cfg.get("on_top")))
        m.add_checkbutton(label="Keep on top", variable=self.on_top, command=self._set_on_top)
        m.add_command(label="Test sound", command=lambda: self.sound.play("alarm"))
        m.add_separator()
        m.add_command(label="Proxy address…", command=self._ask_proxy)
        m.add_command(label="Show proxy answer…", command=self._show_raw)
        m.add_command(label="About…", command=self._about)
        m.add_separator()
        m.add_command(label="Quit", command=self.root.destroy)
        bar.add_cascade(label="Monitor", menu=m)
        self.root.configure(menu=bar)
        self._set_on_top()

    def _set_on_top(self):
        self.root.attributes("-topmost", self.on_top.get())
        if self.cfg.get("on_top") != self.on_top.get():
            self.cfg["on_top"] = self.on_top.get()
            self._save()

    def _save(self):
        if not self.args.file:
            try:
                save_config(self.cfg)
            except OSError as e:
                log("could not save settings: %s" % e)

    def _ask_proxy(self):
        from tkinter import simpledialog
        text = simpledialog.askstring(
            "Proxy address",
            "Name or address of the CareLink proxy (the Raspberry Pi),\n"
            "for example carelink-01 or 192.168.1.20:", parent=self.root,
            initialvalue=self.cfg.get("proxy", ""))
        proxy = normalise_proxy(text)
        if proxy:
            self.cfg["proxy"] = proxy
            self._save()
            self.wake.set()

    def _toggle_alarms(self):
        self.show_alarms = not self.show_alarms
        if self.show_alarms:
            self.info.pack_forget()
            self.alarms.pack(fill="x", padx=16, pady=(10, 0), after=self.banner)
        else:
            self.alarms.pack_forget()
            self.info.pack(fill="x", padx=16, pady=(10, 0), after=self.banner)
        self.alarm_btn.configure(text="\u26a0 Alarms \u2715" if self.show_alarms else "\u26a0 Alarms")
        self._fill_alarms()

    def _fill_alarms(self):
        """The last alarms, in the pump values' place; refreshed with each draw."""
        if not self.show_alarms:
            return
        tk, C = self.tk, COLORS
        for w in self.alarms.winfo_children():
            w.destroy()
        s = self.model.state
        hist = s.get("alarmHistory") if s else None
        if hist is None or not hist:
            msg = ("No data yet." if not s else
                   "The proxy sends no alarm history. Update the proxy." if hist is None else "No alarms")
            tk.Label(self.alarms, text=msg, font=self.font_text, bg=C["bg"], fg=C["fg"]).grid(row=0, column=0, sticky="w")
            return
        for r, (when, kind, text) in enumerate(alarm_rows(hist)):
            tk.Label(self.alarms, text=when, font=self.font_small, bg=C["bg"],
                     fg=C["dim"]).grid(row=r, column=0, sticky="w", padx=(0, 10))
            tk.Label(self.alarms, text=kind, font=self.font_small_bold, bg=C["bg"],
                     fg=C["alarm_btn"] if kind == "alarm" else C["stale"]).grid(row=r, column=1, sticky="w", padx=(0, 10))
            tk.Label(self.alarms, text=text, font=self.font_small, bg=C["bg"], fg=C["fg"],
                     anchor="w").grid(row=r, column=2, sticky="w")

    def _show_raw(self):
        tk = self.tk
        w = tk.Toplevel(self.root)
        w.title("Proxy answer")
        t = tk.Text(w, width=90, height=32, font=("Courier", 10))
        t.pack(fill="both", expand=True)
        m = self.model
        head = "proxy %s (gateway %s), last poll %s, %s\n\n" % (
            self.args.file or self.cfg.get("proxy"), gateway_text(m.gateway),
            time.strftime("%H:%M:%S", time.localtime(m.last_poll)) if m.last_poll else "-",
            ("status %d" % m.reply.status if m.reply and m.reply.status else
             "error: %s" % (m.reply.error if m.reply else "-")))
        try:
            body = json.dumps(json.loads(m.raw), indent=1, sort_keys=True)
        except ValueError:
            body = m.raw or "(nothing)"
        t.insert("1.0", head + m.summary() + "\n\n" + body)
        t.configure(state="disabled")

    def _about(self):
        from tkinter import messagebox
        messagebox.showinfo(
            "About", "CareLink desktop monitor %s\n\nProxy: %s\nGateway: %s\nSound: %s\nSettings: %s\n\n"
            "A backup for the display, not a medical device. Keep this window "
            "open and the computer awake; a sleeping computer shows nothing."
            % (VERSION, self.args.file or self.cfg.get("proxy"), gateway_text(self.model.gateway),
               self.sound.describe(), config_path()),
            parent=self.root)

    # -- polling, off the Tk thread: a slow proxy must never block the window

    def _poller(self):
        while True:
            proxy = self.cfg.get("proxy")
            if proxy or self.args.file:
                try:
                    result = poll(proxy, self.args.file)
                except Exception as e:   # never let the poller die silently
                    result = (LINK_NO_PROXY, None, Reply(error="internal: %s" % e), "", None, None)
                self.results.put(result)
            self.wake.wait(POLL_S)
            self.wake.clear()

    def _tick(self):
        try:
            while True:
                link, state, reply, raw, trend, events = self.results.get_nowait()
                self.model.apply(link, state, reply, raw, trend, events)
                log("poll: link=%d status=%s %s" % (link, reply.status, reply.error))
                if DEBUG:
                    log(self.model.summary())
        except queue.Empty:
            pass
        try:
            self._draw()
            self._maybe_sound()
        except Exception as e:
            # Visible, not swallowed: a screen that silently stops updating
            # looks exactly like a working one.
            self.banner.configure(text="Display error: %s" % e, bg=COLORS["alarm"])
            log("draw failed: %r" % e)
        self.root.after(1000, self._tick)

    def _maybe_sound(self):
        a = self.model.alarm()
        if not a:
            self.alarm_key = None
            return
        now = time.time()
        if a[3] != self.alarm_key or now - self.alarm_sounded >= ALARM_REPEAT_S:
            self.alarm_key = a[3]
            self.alarm_sounded = now
            self.sound.play("alarm" if a[2] else "alert")

    def _draw(self):
        m, s, C = self.model, self.model.state, COLORS
        if not self.cfg.get("proxy") and not self.args.file:
            self.banner.configure(text="No proxy set: Monitor → Proxy address", bg=C["link"])
            return
        current = s is not None and m.link != LINK_NO_PROXY
        sg = s["sg"] if current else 0

        bg, fg = C["bg"], C["fg"]
        # An old value keeps its colour: a signal lost during a low is when
        # it matters most.
        text, value, _ = m.shown()
        if value and value < HYPO_MGDL:
            bg = C["low"]
        elif value > HYPER_MGDL:
            bg, fg = C["high"], C["high_fg"]
        self.top.configure(bg=bg)
        self.sg.configure(text=text, bg=bg, fg=fg)
        # Only beside a current number on the scale: elsewhere there is no
        # direction to show, and the flat arrow would read as steady.
        self.trend.configure(text=TREND_ARROWS.get(s["trend"], "→")
                             if SG_FLOOR_MGDL <= sg <= SG_CEIL_MGDL else "", bg=bg, fg=fg)
        self.prev.configure(text=m.reading_label())

        text, kind = m.banner()
        self.banner.configure(text=text, bg=C[kind] if kind else C["bg"])

        def show(v, fmt):
            return fmt % v if current and v is not None else "--"
        self.insulin.configure(text=show(s and s["insulin"], "%.1f U"))
        self.battery.configure(text=show(s and s["battery"], "%d %%"))
        self.reservoir.configure(text=show(s and s["reservoir"], "%.0f U"))
        self.sensor.configure(text=(sensor_text(s) or "--") if current else "--")

        st = m.last_good_stats
        self.stats.configure(text="24 h: %d%% in range, %d%% above, %d%% below, average %d" % st
                             if current and st else "")

        self.clock.configure(text=time.strftime("%H:%M", time.localtime(m.now())))
        self._fill_alarms()
        self._draw_trend()

    def _draw_trend(self):
        c, C, m = self.chart, COLORS, self.model
        c.delete("all")
        w, h = c.winfo_width(), c.winfo_height()
        if w < 100 or h < 60:
            return
        # With events, a lane over the plot and one under it, and room in
        # the scale's column for the basal row's name.
        ev = m.events
        lw = self.font_small.measure("basal" if ev else "180") + 6
        lh = self.font_small.metrics("linespace")
        lane_top = BASAL_ROW + CORR_ROW + EVENT_LANE if ev is not None else 0
        lane_bot = EVENT_LANE if ev is not None else 0
        x0, x1, y0, y1 = 0, w - lw - 2, 4 + lane_top, h - lh - 6
        yb = y1 - lane_bot     # the plot's bottom; y1 stays the time axis

        hours = self.trend_hours
        wend = m.now()
        wstart = wend - hours * 3600
        t = m.trend
        # An older proxy sends 3 hours only: say so rather than draw them as
        # if the 9 hours before had no readings.
        have = bool(t) and (t["long"] or hours == 3)
        points = []   # (time, value) of every slot in the window, 0 = none
        if have:
            for i, v in enumerate(t["sg"]):
                at = t["end"] - (TREND_SLOTS_12H - 1 - i) * TREND_STEP_S
                if wstart <= at <= wend:
                    points.append((at, v))
        vals = [v for _, v in points if v]
        ymin, ymax = trend_scale(min(vals, default=0), max(vals, default=0))

        def ym(v):
            v = min(max(v, ymin), ymax)
            return yb - (v - ymin) * (yb - y0) / (ymax - ymin)

        c.create_rectangle(x0, ym(HYPER_MGDL), x1, ym(HYPO_MGDL), fill=C["band"], width=0)
        for v, col in ((HYPO_MGDL, C["low"]), (HYPER_MGDL, C["high"])):
            c.create_line(x0, ym(v), x1, ym(v), fill=col, dash=(4, 3))
            c.create_text(x1 + 6, ym(v), text=str(v), anchor="w", fill=C["dim"], font=self.font_small)
        # The target, always, finer than the thresholds; its label only where
        # it does not run into the 70's.
        c.create_line(x0, ym(TARGET_MGDL), x1, ym(TARGET_MGDL), fill=C["dim"], dash=(1, 3))
        if ym(HYPO_MGDL) - ym(TARGET_MGDL) >= lh:
            c.create_text(x1 + 6, ym(TARGET_MGDL), text=str(TARGET_MGDL), anchor="w", fill=C["dim"], font=self.font_small)
        if ymax > TREND_Y_TOP_PLAIN and ym(HYPER_MGDL) - y0 >= lh + 2:
            # The top of the scale, what a high peak is read against.
            c.create_line(x0, y0, x1, y0, fill=C["dim"], dash=(1, 6))
            c.create_text(x1 + 6, y0, text=str(ymax), anchor="w", fill=C["dim"], font=self.font_small)
        c.create_line(x0, y1, x1, y1, fill=C["dim"])

        xm = lambda t: x0 + (t - wstart) * (x1 - x0) / (wend - wstart)
        hour = (int(wstart) // 3600 + 1) * 3600
        while hour <= wend:
            x = xm(hour)
            c.create_line(x, y1, x, y1 + 4, fill=C["dim"])
            if hours == 3 or time.localtime(hour).tm_hour % TREND_LABEL_EVERY_12H == 0:
                c.create_text(x, y1 + 5, text=time.strftime("%H", time.localtime(hour)),
                              anchor="n", fill=C["dim"], font=self.font_small)
            hour += 3600

        if ev:
            self._draw_events(ev, wstart, wend, xm, 4 + BASAL_ROW + 7, y0 - EVENT_LANE / 2 - 2,
                              4 + BASAL_ROW - 2, yb + EVENT_LANE / 2, hours == 3, x1)

        def flush(seg):
            # Broken wherever a slot has no reading; a lone reading is a dot.
            if len(seg) >= 4:
                c.create_line(*seg, fill=C["fg"], width=3, capstyle="round", joinstyle="round")
            elif len(seg) == 2:
                c.create_oval(seg[0] - 2, seg[1] - 2, seg[0] + 2, seg[1] + 2, fill=C["fg"], width=0)

        # The dot marks the newest slot only when it has a reading, as on the
        # display; the message only when nothing at all was drawn.
        seg, last, drawn = [], None, 0
        for at, v in points:
            if not v:
                flush(seg)
                seg, last = [], None
                continue
            last = (xm(at), ym(v))
            seg += last
            drawn += 1
        flush(seg)
        if last:
            c.create_oval(last[0] - 5, last[1] - 5, last[0] + 5, last[1] + 5,
                          fill=C["fg"], outline=C["bg"], width=2)
        if not drawn:
            c.create_text((x0 + x1) / 2, (y0 + y1) / 2, fill=C["dim"], font=self.font_small,
                          text="No trend from proxy" if not t
                          else "Proxy sends 3 h only" if not have
                          else "No readings in %d h" % hours)

    def _draw_events(self, events, wstart, wend, xm, yc, yi, ybasal, ymeal, labels, x1):
        """The corrections' row centred on yc, the vials' on yi, the basal
        row's bottom at ybasal, the meals' row centred on ymeal; x1 the plot's
        right end."""
        c = self.chart
        # Basal: one bar per 5 minutes from its time, its height the amount
        # against the largest in view (at least BASAL_MIN_SCALE). A slot
        # CareLink left out stays empty.
        basal = [e for e in events if e["type"] == "BASAL"
                 and e["t"] + TREND_STEP_S > wstart and e["t"] <= wend]
        if basal:
            top = max([BASAL_MIN_SCALE] + [e["amount"] for e in basal])
            for e in basal:
                a = max(xm(e["t"]), xm(wstart))
                b = min(xm(e["t"] + TREND_STEP_S), xm(wend))
                h = max(1, (BASAL_ROW - 4) * e["amount"] / top)
                c.create_rectangle(a, ybasal - h, max(a + 1, b - 0.4), ybasal, fill="#7986cb", width=0)
            c.create_text(x1 + 6, ybasal - 6, text="basal", anchor="w",
                          fill=COLORS["dim"], font=self.font_small)
        order = {"CORRECTION": 0, "BOLUS": 1, "MEAL": 2}
        shown = sorted((e for e in events if wstart <= e["t"] <= wend and e["type"] in order),
                       key=lambda e: (order[e["type"]], e["t"]))
        # A thin dashed line from lane to lane at every meal and bolus (not
        # the corrections, one every 5 minutes at times), so a meal and its
        # bolus, which share a timestamp, read as one; under the glucose
        # line, drawn after this. One line per minute.
        lined = set()
        for e in shown:
            minute = round(e["t"] / 60)
            if e["type"] == "CORRECTION" or minute in lined:
                continue
            lined.add(minute)
            c.create_line(xm(e["t"]), yi + 12, xm(e["t"]), ymeal - 11,
                          fill="#5d666e", dash=(3, 4))
        for e in shown:
            x = xm(e["t"])
            if e["type"] == "CORRECTION":
                c.create_rectangle(x - 1.5, yc - 7, x + 1.5, yc + 7, fill="#29b6f6", width=0)
            elif e["type"] == "BOLUS":
                # A vial: cap, neck, body.
                for x_a, y_a, x_b, y_b in ((-3.5, -11, 3.5, -8), (-2.5, -8, 2.5, -5), (-6, -5, 6, 10)):
                    c.create_rectangle(x + x_a, yi + y_a, x + x_b, yi + y_b,
                                       fill="#0b3b47", outline="#4dd0e1", width=1.5)
                if labels:
                    self._event_label(x + 9, yi, event_text(e).split(", ")[1])
            else:
                # A fork and a knife.
                k = dict(fill="#fdd835", width=1.8, capstyle="round")
                for dx in (-7, -4.5, -2):
                    c.create_line(x + dx, ymeal - 9, x + dx, ymeal - 4, **k)
                c.create_line(x - 7, ymeal - 4, x - 4.5, ymeal - 1.5, x - 2, ymeal - 4, smooth=True, **k)
                c.create_line(x - 4.5, ymeal - 2.5, x - 4.5, ymeal + 9, **k)
                c.create_line(x + 4, ymeal + 9, x + 4, ymeal - 9, x + 7.5, ymeal - 5,
                              x + 7.5, ymeal + 1, x + 4, ymeal + 1, **k)
                if labels:
                    self._event_label(x + 11, ymeal, "%d g" % round(e["amount"]))

    def _event_label(self, x, y, text):
        # On a patch of background, so a correction bar next to it does not
        # run through the digits.
        c = self.chart
        item = c.create_text(x, y, text=text, anchor="w", fill=COLORS["dim"], font=self.font_small)
        c.tag_lower(c.create_rectangle(*c.bbox(item), fill=COLORS["bg"], width=0), item)

    def run(self):
        if not self.cfg.get("proxy") and not self.args.file:
            self.root.after(300, self._ask_proxy)
        self.root.mainloop()


# --------------------------------------------------------------------- main

def main():
    global DEBUG
    p = argparse.ArgumentParser(description="CareLink desktop monitor")
    p.add_argument("--proxy", help="proxy name or address, optionally :port (remembered)")
    p.add_argument("--check", action="store_true", help="fetch once, print what would be shown, exit")
    p.add_argument("--file", help="show a saved /carelink/nohistory answer instead of polling")
    p.add_argument("--debug", action="store_true", help="log every poll to the terminal")
    args = p.parse_args()
    DEBUG = args.debug

    cfg = load_config()
    if args.proxy:
        cfg["proxy"] = normalise_proxy(args.proxy)
        if not args.check:
            save_config(cfg)

    if args.check:
        if not cfg.get("proxy") and not args.file:
            sys.exit("no proxy known: pass --proxy")
        link, state, reply, raw, trend, events = poll(cfg.get("proxy"), args.file)
        m = Model()
        m.fail_streak = FAIL_STREAK_SHOWN - 1   # one try is all --check gets
        m.apply(link, state, reply, raw, trend, events)
        print("proxy     %s (%s)" % (args.file or cfg["proxy"],
                                     "status %d" % reply.status if reply.status else reply.error))
        print(m.summary())
        a = m.alarm()
        print("alarm     %s" % ("%s -> %s" % (a[0], "alarm sound" if a[2] else "alert sound") if a else "-"))
        sys.exit(0 if link in (LINK_OK, LINK_NO_SENSOR) else 2)

    Window(args, cfg).run()


if __name__ == "__main__":
    main()
