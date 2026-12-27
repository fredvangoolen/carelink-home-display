// The live display page served by the proxy at /display.
//
// Same rules as the Core Ink firmware and desktop/minimed_desktop.py: reading
// age from epochs, a stale banner after 20 minutes, link faults named rather
// than shown as "---", alarms only while recent and still current. Change
// them in all three places or none.
//
// SECURITY: every value from CareLink is inserted with textContent, never as
// HTML. Script on this origin could post a token to the proxy; see
// DISPLAY_HEADERS in carelink_client2_proxy.py.
//
// Copyright 2026, Frederik. AGPL-3.0, like the rest of proxy/.
"use strict";

const POLL_S = 60;
const FETCH_TIMEOUT_MS = 10000;
const FAIL_STREAK_SHOWN = 3;
const STALE_READING_S = 20 * 60;
const ALARM_RECENCY_S = 15 * 60;
const ALARM_REPEAT_S = 5 * 60;
const LAST_READING_BIG_S = 20 * 60;   // how long the last reading stands in, big and in brackets
const SG_FLOOR_MGDL = 40, SG_CEIL_MGDL = 400;   // the sensor's scale; beyond it, "<40" and ">400"
const HYPO_MGDL = 70;
const HYPER_MGDL = 180;
const TARGET_MGDL = 100;   // the pump's glucose target: a reference line on the trend, no rule uses it
const NEED_LOGIN_MARKER = "Valid token required";
// The trend: /carelink/trend, 36 readings 5 minutes apart. The display's
// window and scale: it ends NOW, so a line that stops short means no
// readings since; the scale follows the readings but always keeps 70 and
// 180 in view (trendScale).
const TREND_SLOTS = 36;
const TREND_SLOTS_12H = 144;   // /carelink/trend12h, the 12-hour view; its last 36 are the 3 hours
const TREND_STEP_S = 300;
const TREND_LABEL_EVERY_12H = 3;   // hour labels over 12 hours: every third hour, ticks every hour
const TREND_Y_FLOOR = 40, TREND_Y_CEIL = 400;   // what the sensor can read
const TREND_Y_PAD = 10, TREND_Y_STEP = 20;
const TREND_Y_TOP_PLAIN = 200;   // the narrowest scale's top: not labelled, it would sit on 180
// Meals and boluses from /carelink/events, in a lane over the chart
// (insulin: a thin bar per auto correction, and under that row a vial per
// bolus, apart so neither hides the other) and one under it (meals). Not
// on the display. The lanes only while the proxy has the URL; the amounts
// written out in the 3-hour view, on hover in both.
const EVENT_LANE = 26;
const CORR_ROW = 18;   // the corrections' row, over the vials
const BASAL_ROW = 18;  // auto mode's basal, a step bar per 5 minutes, just over the corrections
const BASAL_MIN_SCALE = 0.05;   // U per 5 minutes at the row's full height, at least

// [ymin, ymax] for readings lo..hi (0 = none), the display's rule: the lower
// of 70 and lo to the higher of 180 and hi, widened by 10, rounded out to 20,
// within 40-400. At least 60-200, so a quiet line stays quiet.
function trendScale(lo, hi) {
  const a = lo > 0 ? Math.min(HYPO_MGDL, lo) : HYPO_MGDL;
  const b = Math.max(HYPER_MGDL, hi);
  return [Math.max(TREND_Y_FLOOR, Math.floor((a - TREND_Y_PAD) / TREND_Y_STEP) * TREND_Y_STEP),
          Math.min(TREND_Y_CEIL, Math.ceil((b + TREND_Y_PAD) / TREND_Y_STEP) * TREND_Y_STEP)];
}

const LINK = { OK: 0, NO_SENSOR: 1, PROXY_NO_DATA: 2, PROXY_LOGIN: 3, NO_PROXY: 4 };
const LINK_TEXT = ["", "No sensor data", "Proxy has no data", "CareLink login needed", "No link to proxy"];
const LINK_NAME = ["ok", "no sensor data", "proxy has no data", "proxy needs login", "no proxy"];
const ARROWS = {
  UP_TRIPLE: "↑↑↑", UP_DOUBLE: "↑↑", UP: "↑", NONE: "→",
  DOWN: "↓", DOWN_DOUBLE: "↓↓", DOWN_TRIPLE: "↓↓↓",
};

const $ = (id) => document.getElementById(id);

const model = {
  state: null, link: LINK.OK, failStreak: 0, skew: 0, lastGoodSg: 0, lastGoodAt: 0,
  lastPoll: null, answer: "-", raw: "", trend: null, lastGoodStats: null,
  gateway: "",      // X-Gateway-Version of the last answer; "" = none yet
  events: null,     // [{t: epoch, type, amount}] from /carelink/events; null = proxy without it
  alarmSeen: null,  // notificationKey() of the lastAlarm an earlier poll carried
  trendHours: 12,   // the chart's window, 3 or 12; every page load starts at 12 (the display at 3)
};
let audio = null, alarmKey = null, alarmSounded = 0, pollTimer = null, polling = false, rawShown = null;

// ------------------------------------------------------------ helpers

const now = () => Date.now() / 1000 + model.skew;   // the proxy's clock

function isNum(v) { return typeof v === "number" && isFinite(v); }
function get(o, ...keys) {
  for (const k of keys) {
    if (o === null || typeof o !== "object" || !(k in o)) return undefined;
    o = o[k];
  }
  return o === null ? undefined : o;
}

function ageText(s) {
  const m = Math.floor(s / 60);
  if (m < 1) return "now";
  if (m < 60) return m + " min";
  if (m < 1440) return Math.floor(m / 60) + " h " + (m % 60) + " min";
  if (m < 2880) return "1 day";
  return Math.floor(m / 1440) + " days";
}

function hhmm(epochS) {
  const d = new Date(epochS * 1000);
  return String(d.getHours()).padStart(2, "0") + ":" + String(d.getMinutes()).padStart(2, "0");
}

// "84" -> "084". CareLink sends faultId as a plain number, the tables keep
// three digits; every code below 100 was "Unknown error code" until this
// (seen 2026-11-29, a pump battery change). Same rule as the firmware's
// pad_id() and the desktop's norm_fault_id().
function normFaultId(id) {
  const s = String(id);
  return /^\d{1,2}$/.test(s) ? s.padStart(3, "0") : s;
}

function faultText(id) {
  id = normFaultId(id);
  const canon = FAULT_MAP[id] || id;
  return FAULT_TEXT[canon] || "Unknown error code " + id;
}

// lastAlarm.dateTime's digits are the pump's LOCAL wall-clock time, whatever
// its suffix says, so read them as this browser's local time. Right while the
// browser is in the patient's time zone. 0 on failure: never a recent alarm.
function parseLocal(dt) {
  const m = /^(\d{4})-(\d{2})-(\d{2})T(\d{2}):(\d{2}):(\d{2})/.exec(dt || "");
  if (!m) return 0;
  const d = new Date(+m[1], m[2] - 1, +m[3], +m[4], +m[5], +m[6]);
  return isNaN(d) ? 0 : d.getTime() / 1000;
}

// What tells one notification from another: its GUID, else id and time.
function notificationKey(a) {
  if (!a || typeof a !== "object") return null;
  return a.GUID || normFaultId(a.faultId || "") + "@" + a.dateTime;
}

// seenBefore: an earlier poll already carried this same notification. One
// the pump has cleared (the proxy's "cleared": true) shows on the first poll
// that carries it, and not after: CareLink's dateTime is then the moment it
// was cleared, so the 15-minute window alone kept a finished alert up for 15
// more minutes (2026-12-01).
function resolveAlarm(a, sg, t, seenBefore) {
  if (!a || typeof a !== "object") return null;
  if (a.cleared === true && seenBefore) return null;
  const at = parseLocal(a.dateTime);
  if (!at || at <= t - ALARM_RECENCY_S) return null;
  const id = normFaultId(a.faultId || "");
  if (!id) return null;
  const canon = FAULT_MAP[id] || id;
  // A low/high notification is stale the moment the reading recovers.
  if (sg > 0) {
    if (LOW_GLUCOSE_IDS.includes(canon) && sg > HYPO_MGDL) return null;
    if (HIGH_GLUCOSE_IDS.includes(canon) && sg < HYPER_MGDL) return null;
  }
  return { text: faultText(id), at, isAlarm: a.type === "ALARM", key: notificationKey(a) };
}

// A reading's own time, never later than the upload that carried it: with a
// pump clock that runs ahead the upload is the honest limit. A stamp that is
// too old is left alone. The display and the desktop do the same.
function readingTime(stamp, lastUpdate) {
  if (!stamp) return 0;
  return lastUpdate ? Math.min(stamp, lastUpdate) : stamp;
}

function glucoseText(sg) {
  if (sg < SG_FLOOR_MGDL) return "<" + SG_FLOOR_MGDL;
  if (sg > SG_CEIL_MGDL) return ">" + SG_CEIL_MGDL;
  return String(sg);
}

function parse(doc) {
  const have = get(doc, "conduitInRange") === true && get(doc, "conduitMedicalDeviceInRange") === true;
  const sg = get(doc, "lastSG", "sg");
  const ms = get(doc, "lastConduitUpdateServerDateTime");
  const s = {
    haveData: have,
    sg: isNum(sg) && sg > 0 ? Math.round(sg) : 0,
    lastUpdate: isNum(ms) && ms > 0 ? Math.floor(ms / 1000) : 0,
    trend: "NONE", insulin: null, battery: null, reservoir: null, sageHours: 255, sensorState: "",
    lastAlarm: get(doc, "lastAlarm"),
    // The last alarms CareLink holds, newest first (the proxy's alarmHistory);
    // null = an older proxy that does not send them.
    alarmHistory: Array.isArray(get(doc, "alarmHistory"))
      ? get(doc, "alarmHistory").filter((a) => a && typeof a === "object") : null,
    pumpInRange: get(doc, "conduitMedicalDeviceInRange"),
    phoneInRange: get(doc, "conduitInRange"),
    stats: ["timeInRange", "aboveHyperLimit", "belowHypoLimit", "averageSG"].map((k) => {
      const v = get(doc, k); return isNum(v) ? v : -1;
    }),
  };
  // Off the sensor's scale CareLink sends no number, only a state. Kept as
  // 39 or 401, so every rule sees a low or a high; written "<40", ">400".
  const sgState = get(doc, "lastSG", "sensorState");
  if (!s.sg && sgState === "SG_BELOW_40_MGDL") s.sg = SG_FLOOR_MGDL - 1;
  if (!s.sg && sgState === "SG_ABOVE_400_MGDL") s.sg = SG_CEIL_MGDL + 1;
  s.warmUp = sgState === "WARM_UP";
  s.readingAt = readingTime(parseLocal(get(doc, "lastSG", "timestamp")), s.lastUpdate);
  if (have) {
    const num = (v) => (isNum(v) ? v : null);
    s.insulin = num(get(doc, "activeInsulin", "amount"));
    s.battery = num(get(doc, "pumpBatteryLevelPercent"));
    s.reservoir = num(get(doc, "reservoirRemainingUnits"));
    s.sageHours = isNum(get(doc, "sensorDurationHours")) ? get(doc, "sensorDurationHours") : 255;
    s.sensorState = String(get(doc, "sensorState") || "");
    if ((get(doc, "therapyAlgorithmState", "autoModeShieldState") || "FEATURE_OFF") !== "FEATURE_OFF")
      s.trend = String(get(doc, "lastSGTrend") || "NONE");
  }
  let banner = "";
  const sys = get(doc, "systemStatusMessage");
  if (typeof sys === "string" && sys && sys !== "NO_ERROR_MESSAGE") banner = sys;
  const pb = get(doc, "pumpBannerState");
  if (Array.isArray(pb) && pb[0] && pb[0].type) banner = String(pb[0].type);
  // Plain words for the one banner that reads like a fault code; the display
  // and the desktop monitor do the same.
  if (banner === "DELIVERY_SUSPEND") banner = "Pump suspended";
  s.banner = banner.replace(/_/g, " ");
  return s;
}

function sensorText(s) {
  if (s.sensorState === "CHANGE_SENSOR") return "change";
  const h = s.sageHours;
  if (!isNum(h) || h === 255) return "";
  return h > 9 ? Math.round(h / 24) + " d" : h + " h";
}

// ------------------------------------------------------------ polling

async function fetchWithTimeout(url) {
  const ctl = new AbortController();
  const timer = setTimeout(() => ctl.abort(), FETCH_TIMEOUT_MS);
  try {
    return await fetch(url, { cache: "no-store", signal: ctl.signal });
  } finally {
    clearTimeout(timer);
  }
}

async function proxyWantsLogin() {
  try {
    const r = await fetchWithTimeout("/");
    return r.ok && (await r.text()).includes(NEED_LOGIN_MARKER);
  } catch (e) {
    return false;
  }
}

// A trend answer -> {end: epoch, sg: [144], long} or null. Always 144
// slots, right-aligned: a 3-hour answer (an older proxy) fills the newest
// 36 and long is false. "end" is local wall clock like lastAlarm.dateTime,
// read the same way (parseLocal).
async function fetchTrendFrom(path, nslots) {
  const r = await fetchWithTimeout(path);
  if (!r.ok) return { status: r.status, trend: null };
  const doc = await r.json();
  const end = parseLocal(doc && doc.end);
  if (!doc || doc.step !== TREND_STEP_S || !Array.isArray(doc.sg) || doc.sg.length !== nslots || !end)
    return { status: r.status, trend: null };
  const sg = new Array(TREND_SLOTS_12H - nslots).fill(0)
    .concat(doc.sg.map((v) => (isNum(v) && v > 0 ? Math.round(v) : 0)));
  return { status: r.status, trend: { end, sg, long: nslots === TREND_SLOTS_12H } };
}

// 12 hours; the 3-hour URL only after a 404, which is what a proxy without
// /carelink/trend12h answers, as on the display.
async function fetchTrend() {
  try {
    const a = await fetchTrendFrom("/carelink/trend12h", TREND_SLOTS_12H);
    if (a.trend || a.status !== 404) return a.trend;
    return (await fetchTrendFrom("/carelink/trend", TREND_SLOTS)).trend;
  } catch (e) {
    return null;
  }
}

// [{t, type, amount}], null on a 404 (an older proxy: no lanes), or
// undefined on any other failure, which keeps the previous list.
async function fetchEvents() {
  try {
    const r = await fetchWithTimeout("/carelink/events");
    if (r.status === 404) return null;
    if (!r.ok) return undefined;
    const doc = await r.json();
    if (!doc || !Array.isArray(doc.events)) return undefined;
    return doc.events
      .map((e) => ({ t: parseLocal(e && e.t), type: e && e.type, amount: e && e.amount }))
      .filter((e) => e.t && isNum(e.amount) && ["MEAL", "BOLUS", "CORRECTION", "BASAL"].includes(e.type));
  } catch (e) {
    return undefined;
  }
}

async function poll() {
  if (polling) return;          // a tab returning mid-poll must not start a second chain
  polling = true;
  clearTimeout(pollTimer);
  try {
    await pollOnce();
  } finally {
    polling = false;
    pollTimer = setTimeout(poll, POLL_S * 1000);
  }
}

async function pollOnce() {
  model.lastPoll = Date.now();
  let r, raw;
  try {
    r = await fetchWithTimeout("/carelink/nohistory");
    raw = await r.text();
  } catch (e) {
    r = null;
    model.answer = "no answer: " + (e.name === "AbortError" ? "timed out" : e.message);
  }
  if (r) {
    const date = Date.parse(r.headers.get("Date") || "");
    if (!isNaN(date)) model.skew = date / 1000 - Date.now() / 1000;
    model.answer = "HTTP " + r.status + ", " + raw.length + " bytes";
    model.gateway = r.headers.get("X-Gateway-Version") || "older than 1.1";
  }
  if (!r || !r.ok) {
    // One missed poll is a hiccup; the age of the last reading keeps counting.
    model.failStreak++;
    if (model.failStreak >= FAIL_STREAK_SHOWN) model.link = LINK.NO_PROXY;
  } else {
    model.failStreak = 0;
    model.raw = raw;
    let doc = null;
    try { doc = JSON.parse(raw); } catch (e) { doc = null; }
    // A proxy holding nothing answers with the JSON string "". That replaces
    // the old reading: the page may not keep showing one the proxy no longer
    // stands behind.
    if (!doc || typeof doc !== "object" || Array.isArray(doc)) {
      model.state = null;
      model.link = (await proxyWantsLogin()) ? LINK.PROXY_LOGIN : LINK.PROXY_NO_DATA;
    } else {
      model.state = parse(doc);
      const key = notificationKey(model.state.lastAlarm);
      model.state.alarmSeenBefore = key !== null && key === model.alarmSeen;
      if (key !== null) model.alarmSeen = key;
      model.link = model.state.sg > 0 ? LINK.OK : LINK.NO_SENSOR;
      if (model.state.sg > 0) {
        model.lastGoodSg = model.state.sg;
        model.lastGoodAt = model.state.readingAt || model.state.lastUpdate;
      }
      // The 24-hour shares must add up to 100; while the phone is offline
      // CareLink sends timeInRange 0 with the others unchanged. Such a set is
      // ignored and the last good one shown, as on the display; 100 - above
      // - below is not worked out, CareLink did not say it.
      const st = model.state.stats;
      if (Math.min(...st) >= 0 && Math.abs(st[0] + st[1] + st[2] - 100) <= 2) model.lastGoodStats = st;
      // Kept across a failed fetch, like the display: one miss must not
      // blank the chart, and the window's own end keeps it honest.
      const t = await fetchTrend();
      if (t) model.trend = t;
      // No reading now: the trend's newest may be one no poll here ever saw
      // (it reached CareLink late, or this page just opened).
      const tr = model.trend;
      if (!model.state.sg && tr && tr.sg[tr.sg.length - 1]) {
        const at = readingTime(tr.end, model.state.lastUpdate);
        if (at > model.lastGoodAt) {
          model.lastGoodSg = tr.sg[tr.sg.length - 1];
          model.lastGoodAt = at;
        }
      }
      const ev = await fetchEvents();
      if (ev !== undefined) model.events = ev;
    }
  }
  draw();
}

// ------------------------------------------------------------ view

function age() {
  const s = model.state;
  return s && s.lastUpdate ? Math.max(0, now() - s.lastUpdate) : null;
}

// {text, value, old} of the big figure. With no current reading the last one
// stands in for up to 20 minutes, in brackets; after that, or while a new
// sensor warms up, "---" with value 0.
function shown() {
  const s = model.state;
  if (s && model.link !== LINK.NO_PROXY && s.sg) return { text: glucoseText(s.sg), value: s.sg, old: false };
  const gap = now() - model.lastGoodAt;
  if (model.lastGoodSg && model.lastGoodAt && !(s && s.warmUp) && gap > -300 && gap < LAST_READING_BIG_S)
    return { text: "[" + glucoseText(model.lastGoodSg) + "]", value: model.lastGoodSg, old: true };
  return { text: "---", value: 0, old: false };
}

// Beside the unit: when the reading was taken, after its value in small
// brackets once the figure is "---".
function readingLabel() {
  if (!model.lastGoodSg) return "";
  const parts = shown().value ? [] : ["[" + glucoseText(model.lastGoodSg) + "]"];
  if (model.lastGoodAt && now() - model.lastGoodAt < 24 * 3600) parts.push(hhmm(model.lastGoodAt));
  return parts.join(" ");
}

function alarm() {
  if (!model.state || model.link === LINK.NO_PROXY) return null;
  return resolveAlarm(model.state.lastAlarm, model.state.sg, now(), model.state.alarmSeenBefore);
}

function banner() {
  const a = alarm();
  if (a) return [a.text + " (" + hhmm(a.at) + ")", "alarm"];
  const ag = age();
  // With no reading but the pump in touch with the phone, the pump's own
  // banner (DELIVERY SUSPEND when it is disconnected) says why; it outranks
  // "No sensor data", which only restates it.
  const s = model.state;
  if (model.link === LINK.NO_SENSOR && s && s.banner && s.pumpInRange === true) return [s.banner, "pump"];
  // Since when there has been no glucose value, from the last reading, not
  // the last upload: the phone keeps uploading without one through a sensor
  // gap, so that age stayed under 5 minutes however long the gap lasted.
  // Past a day a clock time is ambiguous, so it says how long instead.
  // Not while the bracketed figure and its time already say it.
  if (model.link === LINK.NO_SENSOR && shown().old) return ["", null];
  if (model.link === LINK.NO_SENSOR && model.lastGoodAt) {
    const gap = Math.max(0, now() - model.lastGoodAt);
    return [LINK_TEXT[model.link] + (gap < 24 * 3600 ? " since " + hhmm(model.lastGoodAt) : " for " + ageText(gap)), "link"];
  }
  if (model.link !== LINK.OK) return [LINK_TEXT[model.link], "link"];
  if (ag !== null && ag >= STALE_READING_S) return ["No new reading for " + ageText(ag), "stale"];
  if (model.state && model.state.banner) return [model.state.banner, "pump"];
  return ["", null];
}

function setText(id, text) { $(id).textContent = text; }

// The alarm log, built with textContent like everything else on this page.
// Rows as the display's LAST ALARMS screen and the desktop show them: the
// date and time from dateTime's digits (the pump's wall clock), alarm or
// alert, and the text.
function drawAlarms() {
  const box = $("alarms");
  if (box.hidden) return;
  const s = model.state;
  const table = $("alarms-table");
  table.replaceChildren();
  const hist = s ? s.alarmHistory : null;
  const row = (cells) => {
    const tr = document.createElement("tr");
    for (const [cls, text] of cells) {
      const td = document.createElement("td");
      if (cls) td.className = cls;
      td.textContent = text;
      tr.appendChild(td);
    }
    table.appendChild(tr);
  };
  if (!s) row([["", "No data yet."]]);
  else if (hist === null) row([["", "The proxy sends no alarm history. Update the proxy."]]);
  else if (!hist.length) row([["", "No alarms"]]);
  else for (const a of hist) {
    const dt = String(a.dateTime || "");
    const when = dt.length >= 16 ? dt.slice(8, 10) + "/" + dt.slice(5, 7) + " " + dt.slice(11, 16) : "--";
    const kind = a.type === "ALARM" ? "alarm" : "alert";
    row([["when", when], [kind, kind], ["", faultText(a.faultId || "")]]);
  }
}

function draw() {
  const s = model.state;
  const current = s !== null && model.link !== LINK.NO_PROXY;
  const sg = current ? s.sg : 0;

  // An old value keeps its colour: a signal lost during a low is when it
  // matters most. The arrow only beside a current number on the scale:
  // elsewhere there is no direction, and the flat one would read as steady.
  const big = shown();
  const reading = $("reading");
  reading.classList.toggle("low", big.value > 0 && big.value < HYPO_MGDL);
  reading.classList.toggle("high", big.value > HYPER_MGDL);
  setText("sg", big.text);
  setText("trend", sg >= SG_FLOOR_MGDL && sg <= SG_CEIL_MGDL ? ARROWS[s.trend] || ARROWS.NONE : "");
  setText("prev", readingLabel());

  const [text, kind] = banner();
  const b = $("banner");
  b.hidden = !text;
  b.className = kind || "";
  b.textContent = text;
  document.title = (big.value ? big.text + " " : "") + (text ? "⚠ " : "") + "CareLink display";

  const show = (v, f) => (current && v !== null && v !== undefined ? f(v) : "--");
  setText("insulin", show(s && s.insulin, (v) => v.toFixed(1) + " U"));
  setText("battery", show(s && s.battery, (v) => v + " %"));
  setText("reservoir", show(s && s.reservoir, (v) => v.toFixed(0) + " U"));
  setText("sensor", current ? sensorText(s) || "--" : "--");
  const st = model.lastGoodStats;
  setText("stats", current && st
    ? "24 h: " + st[0] + "% in range, " + st[1] + "% above, " + st[2] + "% below, average " + st[3] : "");

  setText("clock", hhmm(now()));

  // Debug panel.
  setText("d-poll", model.lastPoll ? new Date(model.lastPoll).toLocaleTimeString() + " (every " + POLL_S + " s)" : "-");
  setText("d-answer", model.answer + (model.failStreak ? ", " + model.failStreak + " failed in a row" : ""));
  setText("d-skew", (model.skew >= 0 ? "+" : "") + model.skew.toFixed(1) + " s from this computer");
  setText("d-pump", s ? String(s.pumpInRange) : "-");
  setText("d-phone", s ? String(s.phoneInRange) : "-");
  setText("d-reading", s && s.lastUpdate ? new Date(s.lastUpdate * 1000).toLocaleString() : "-");
  const la = s && s.lastAlarm;
  setText("d-alarm", la ? (la.faultId + " " + faultText(String(la.faultId)) + ", " + la.type + ", " + la.dateTime) : "-");
  setText("d-link", LINK_NAME[model.link]);
  setText("gateway", model.gateway ? "Gateway " + model.gateway : "");
  const tr = model.trend;
  setText("d-trend", tr ? tr.sg.filter((v) => v).length + " readings in " + (tr.long ? 12 : 3) +
          " h, newest " + hhmm(tr.end) : "none");
  if ($("debug").open && rawShown !== model.raw) {   // only on change: keeps the scroll position
    rawShown = model.raw;
    let pretty = model.raw;
    try { pretty = JSON.stringify(JSON.parse(model.raw), null, 1); } catch (e) { /* show as is */ }
    setText("raw", pretty);
  }

  drawTrend();
  drawAlarms();
  maybeSound();
}

// The chart is SVG built with createElementNS and textContent: no markup
// from a string, as the CSP and the rest of this page require.
const SVG_NS = "http://www.w3.org/2000/svg";
function svg(parent, name, attrs, text) {
  const e = document.createElementNS(SVG_NS, name);
  for (const k in attrs) e.setAttribute(k, attrs[k]);
  if (text !== undefined) e.textContent = text;
  parent.appendChild(e);
  return e;
}

function drawTrend() {
  const c = $("chart");
  c.replaceChildren();
  // With events, a lane over the plot and one under it; the plot keeps
  // its height, the picture grows.
  const ev = model.events, laneTop = ev ? BASAL_ROW + CORR_ROW + EVENT_LANE : 0, laneBot = ev ? EVENT_LANE : 0;
  const W = 600, H = 240 + laneTop + laneBot, x0 = 0, x1 = W - 44, y0 = 10 + laneTop, y1 = H - 28,
        yb = y1 - laneBot;
  c.setAttribute("viewBox", "0 0 " + W + " " + H);
  const hours = model.trendHours;
  const wend = now(), wstart = wend - hours * 3600;
  const t = model.trend;
  // An older proxy sends 3 hours only: say so rather than draw them as if
  // the 9 hours before had no readings.
  const have = !!t && (t.long || hours === 3);
  const points = [];   // [time, value] of every slot in the window, 0 = none
  if (have) t.sg.forEach((v, i) => {
    const at = t.end - (TREND_SLOTS_12H - 1 - i) * TREND_STEP_S;
    if (at >= wstart && at <= wend) points.push([at, v]);
  });
  const vals = points.map((p) => p[1]).filter((v) => v);
  const [ymin, ymax] = trendScale(vals.length ? Math.min(...vals) : 0, vals.length ? Math.max(...vals) : 0);
  const ym = (v) => yb - (Math.min(Math.max(v, ymin), ymax) - ymin) * (yb - y0) / (ymax - ymin);
  svg(c, "rect", { class: "band", x: x0, y: ym(HYPER_MGDL), width: x1 - x0, height: ym(HYPO_MGDL) - ym(HYPER_MGDL) });
  for (const [v, cls] of [[HYPO_MGDL, "lo"], [HYPER_MGDL, "hi"]]) {
    svg(c, "line", { class: cls, x1: x0, x2: x1, y1: ym(v), y2: ym(v) });
    svg(c, "text", { x: x1 + 6, y: ym(v) + 5 }, String(v));
  }
  // The target, always, finer than the thresholds; its label only where it
  // does not run into the 70's.
  svg(c, "line", { class: "target", x1: x0, x2: x1, y1: ym(TARGET_MGDL), y2: ym(TARGET_MGDL) });
  if (ym(HYPO_MGDL) - ym(TARGET_MGDL) >= 18)
    svg(c, "text", { x: x1 + 6, y: ym(TARGET_MGDL) + 5 }, String(TARGET_MGDL));
  if (ymax > TREND_Y_TOP_PLAIN && ym(HYPER_MGDL) - y0 >= 20) {
    // The top of the scale, what a high peak is read against.
    svg(c, "line", { class: "top", x1: x0, x2: x1, y1: y0, y2: y0 });
    svg(c, "text", { x: x1 + 6, y: y0 + 5 }, String(ymax));
  }
  svg(c, "line", { class: "axis", x1: x0, x2: x1, y1: y1, y2: y1 });

  const xm = (t) => x0 + (t - wstart) * (x1 - x0) / (wend - wstart);
  for (let h = (Math.floor(wstart / 3600) + 1) * 3600; h <= wend; h += 3600) {
    svg(c, "line", { class: "axis", x1: xm(h), x2: xm(h), y1: y1, y2: y1 + 5 });
    const hr = new Date(h * 1000).getHours();
    if (hours === 3 || hr % TREND_LABEL_EVERY_12H === 0)
      svg(c, "text", { x: xm(h), y: y1 + 22, "text-anchor": "middle" }, String(hr).padStart(2, "0"));
  }

  if (ev) drawEvents(c, ev, wstart, wend, xm, BASAL_ROW + 11, BASAL_ROW + CORR_ROW + EVENT_LANE / 2 + 2,
                     BASAL_ROW, yb + EVENT_LANE / 2, hours === 3, x1);

  // Broken wherever a slot has no reading; a lone reading is a dot. The big
  // dot marks the newest slot only when it has a reading, as on the display.
  let seg = [], last = null, drawn = 0;
  const flush = () => {
    if (seg.length > 1) svg(c, "polyline", { class: "line", points: seg.join(" ") });
    else if (seg.length === 1) { const [x, y] = seg[0].split(","); svg(c, "circle", { class: "pt", cx: x, cy: y, r: 2.5 }); }
    seg = [];
  };
  for (const [at, v] of points) {
    if (!v) { flush(); last = null; continue; }
    last = [xm(at), ym(v)];
    seg.push(last[0].toFixed(1) + "," + last[1].toFixed(1));
    drawn++;
  }
  flush();
  if (last) svg(c, "circle", { class: "dot", cx: last[0], cy: last[1], r: 6 });
  if (!drawn)
    svg(c, "text", { x: (x0 + x1) / 2, y: (y0 + y1) / 2, "text-anchor": "middle" },
        !t ? "No trend from proxy" : !have ? "Proxy sends 3 h only" : "No readings in " + hours + " h");
}

// The pump's amounts as it shows them: units to 0.025, grams whole.
function eventText(e) {
  return hhmm(e.t) + "  " + (e.type === "MEAL" ? "meal, " + Math.round(e.amount) + " g carbs"
    : (e.type === "BOLUS" ? "bolus, " : "auto correction, ") + +e.amount.toFixed(3) + " U");
}

// The corrections' row centred on yc, the vials' on yi, the basal row's
// bottom at ybasal, the meals' row centred on ymeal; x1 the plot's right end.
function drawEvents(c, events, wstart, wend, xm, yc, yi, ybasal, ymeal, labels, x1) {
  // Basal: one bar per 5 minutes from its time, its height the amount
  // against the largest in view (at least BASAL_MIN_SCALE). A slot CareLink
  // left out stays empty.
  const basal = events.filter((e) => e.type === "BASAL" && e.t + TREND_STEP_S > wstart && e.t <= wend);
  if (basal.length) {
    const top = Math.max(BASAL_MIN_SCALE, ...basal.map((e) => e.amount));
    const hgt = BASAL_ROW - 4;
    for (const e of basal) {
      const a = Math.max(xm(e.t), xm(wstart)), b = Math.min(xm(e.t + TREND_STEP_S), xm(wend));
      const h = Math.max(1, hgt * e.amount / top);
      const r = svg(c, "rect", { class: "basal", x: a, y: ybasal - h, width: Math.max(0.5, b - a - 0.4), height: h });
      svg(r, "title", {}, hhmm(e.t) + "  basal, " + +e.amount.toFixed(3) + " U in 5 min");
    }
    svg(c, "text", { class: "evlabel", x: x1 + 6, y: ybasal - 2 }, "basal");
  }
  const order = { CORRECTION: 0, BOLUS: 1, MEAL: 2 };
  const shown = events.filter((e) => e.t >= wstart && e.t <= wend && e.type in order)
    .sort((a, b) => order[a.type] - order[b.type] || a.t - b.t);
  // A thin dashed line from lane to lane at every meal and bolus (not the
  // corrections, one every 5 minutes at times), so a meal and its bolus,
  // which share a timestamp, read as one; under the glucose line, drawn
  // after this. One line per minute.
  const lined = new Set();
  for (const e of shown) {
    const minute = Math.round(e.t / 60);
    if (e.type === "CORRECTION" || lined.has(minute)) continue;
    lined.add(minute);
    svg(c, "line", { class: "evline", x1: xm(e.t), x2: xm(e.t), y1: yi + 12, y2: ymeal - 11 });
  }
  for (const e of shown) {
    const x = xm(e.t);
    const g = svg(c, "g", { class: "ev" });
    svg(g, "title", {}, eventText(e));
    if (e.type === "CORRECTION") {
      svg(g, "rect", { class: "corr", x: x - 1.5, y: yc - 7, width: 3, height: 14 });
    } else if (e.type === "BOLUS") {
      // A vial: cap, neck, body.
      svg(g, "rect", { class: "vial", x: x - 3.5, y: yi - 11, width: 7, height: 3 });
      svg(g, "rect", { class: "vial", x: x - 2.5, y: yi - 8, width: 5, height: 3 });
      svg(g, "rect", { class: "vial", x: x - 6, y: yi - 5, width: 12, height: 15, rx: 2 });
      if (labels) svg(g, "text", { class: "evlabel", x: x + 9, y: yi + 5 }, +e.amount.toFixed(3) + " U");
    } else {
      // A fork and a knife.
      svg(g, "path", { class: "meal", d: `M${x - 7} ${ymeal - 9}v5M${x - 4.5} ${ymeal - 9}v5M${x - 2} ${ymeal - 9}v5` +
        `M${x - 7} ${ymeal - 4}q2.5 3 5 0M${x - 4.5} ${ymeal - 2.5}V${ymeal + 9}` });
      svg(g, "path", { class: "meal", d: `M${x + 4} ${ymeal + 9}V${ymeal - 9}q4 3 3.5 10h-3.5` });
      if (labels) svg(g, "text", { class: "evlabel", x: x + 11, y: ymeal + 5 }, Math.round(e.amount) + " g");
    }
  }
}

// The window: the two buttons over the chart, or a click on the chart.
function setTrendHours(h) {
  model.trendHours = h;
  setText("chart-title", "Last " + h + " hours");
  $("chart").setAttribute("aria-label", "Glucose, last " + h + " hours");
  for (const n of [3, 12]) {
    $("range-" + n).classList.toggle("on", n === h);
    $("range-" + n).setAttribute("aria-pressed", String(n === h));
  }
  drawTrend();
}

// ------------------------------------------------------------ sound

function beep(isAlarm) {
  if (!audio) return;
  const notes = isAlarm ? [[1800, 0.25], [0, 0.1], [1800, 0.25], [0, 0.1], [1800, 0.25], [0, 0.1], [1800, 0.4]]
                        : [[1200, 0.35], [0, 0.1], [1500, 0.35]];
  let t = audio.currentTime + 0.05;
  for (const [f, d] of notes) {
    if (f) {
      const o = audio.createOscillator(), g = audio.createGain();
      o.frequency.value = f;
      g.gain.setValueAtTime(0, t);
      g.gain.linearRampToValueAtTime(0.4, t + 0.005);
      g.gain.setValueAtTime(0.4, t + d - 0.005);
      g.gain.linearRampToValueAtTime(0, t + d);
      o.connect(g).connect(audio.destination);
      o.start(t);
      o.stop(t + d);
    }
    t += d;
  }
}

function maybeSound() {
  const a = alarm();
  if (!a) { alarmKey = null; return; }
  const t = Date.now() / 1000;
  if (a.key !== alarmKey || t - alarmSounded >= ALARM_REPEAT_S) {
    alarmKey = a.key;
    alarmSounded = t;
    beep(a.isAlarm);
  }
}

// ------------------------------------------------------------ start

$("sound").addEventListener("click", () => {
  // Browsers allow audio only after a click on the page.
  if (!audio) audio = new (window.AudioContext || window.webkitAudioContext)();
  audio.resume();
  $("sound").textContent = "Alarm sound on (click to test)";
  $("sound").classList.add("on");
  beep(true);
});
$("refresh").addEventListener("click", poll);
// The alarm log takes the pump values' place; a second click puts them back,
// as a press of the display's switch does on its main screen.
$("alarms-btn").addEventListener("click", () => {
  const box = $("alarms");
  box.hidden = !box.hidden;
  document.querySelector(".kv").hidden = !box.hidden;
  $("alarms-btn").setAttribute("aria-expanded", String(!box.hidden));
  drawAlarms();
});
$("range-3").addEventListener("click", () => setTrendHours(3));
$("range-12").addEventListener("click", () => setTrendHours(12));
$("chart").addEventListener("click", () => setTrendHours(15 - model.trendHours));
$("debug").addEventListener("toggle", draw);
// A tab in the background may be throttled or frozen; catch up on return.
document.addEventListener("visibilitychange", () => { if (!document.hidden) poll(); });
setInterval(draw, 1000);
poll();
