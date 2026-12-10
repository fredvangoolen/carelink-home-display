#!/usr/bin/env python3
"""Capture one coreink-power-probe run with a Nordic PPK2 and report per step.

The PPK2 powers the Core Ink (source mode) through BAT/GND, records current at
100 kHz together with its logic inputs D0 (MARK_SEG, G25) and D1 (MARK_ID,
G26), and this script cuts the trace into the probe's steps by those markers.
See ../SETUP.md for the wiring and ../TESTPLAN.md for the steps.

    python3 ppk2_capture.py --voltage 3700            # one run at 3.7 V
    python3 ppk2_capture.py --voltage 3700 --repeat 3 # three runs, back to back
    python3 ppk2_capture.py --voltage 4100 --voltage 3700 --voltage 3400
    python3 ppk2_capture.py --analyse results/<run>   # redo the report
    python3 ppk2_capture.py --firmware --duration-s 3600 --note "plain"
                                                      # the real firmware, an hour

--firmware measures the display firmware built with -DPOWER_MARKERS=1
(firmware/minimed-coreink, TESTPLAN.md section 8) instead of the probe: its
phase ids 22-28 below, no end marker, the capture stops after --duration-s,
and the saved trace is binned at 10 ms instead of 1 ms (an hour of 1 ms
bins does not fit in memory comfortably). The report adds the whole cycle
(sleep start to sleep start) and the daily charge it implies.

The supply alone does not start a Core Ink: press its power button once the
script asks. The probe then runs, switches itself off for 20 s and starts the
next run on its RTC alarm, so one press covers the whole series; the script
waits for it as long as it takes (--wait-s to limit that).

Writes results/<date>-<time>-<mV>mV/: report.md, segments.csv, events.csv,
trace_1khz.csv.gz (1 ms means, for plots) and meta.json.

Needs: pip install ppk2-api numpy. The ppk2-api calls used here follow that
package's README (IRNAS/ppk2-api-python); check them against the installed
version on the first run (see ../CLAUDE.md).

GPL-3.0, like the firmware it measures.
"""

import argparse
import csv
import datetime
import gzip
import json
import os
import platform
import subprocess
import sys
import time

import numpy as np

RATE = 100_000          # PPK2 samples per second
BIN = RATE // 1000      # samples per 1 ms bin of the saved trace
END_ID = 30             # must match END_ID in the probe

# Step names and kinds, mirroring STEPS[] in coreink-power-probe.ino. The
# probe is the source; keep this table in step with it.
STEPS = {
    1: ("deep sleep, timer only", "sleep"),
    2: ("deep sleep, + ext1 (down)", "sleep"),
    3: ("deep sleep, + ULP 50 ms (production)", "sleep"),
    4: ("deep sleep, + ULP 100 ms", "sleep"),
    5: ("deep sleep, + ULP 20 ms", "sleep"),
    6: ("wake from deep sleep (2 s sleeps)", "wake"),
    7: ("CPU idle (delay) 240 MHz", "steady"),
    8: ("CPU busy 240 MHz", "steady"),
    9: ("CPU idle (delay) 80 MHz", "steady"),
    10: ("CPU busy 80 MHz", "steady"),
    11: ("light sleep, timer", "steady"),
    12: ("M5.begin + panel clear", "event"),
    13: ("panel draw, quality", "event"),
    14: ("panel draw, fast", "event"),
    15: ("WiFi join, scan + DHCP", "event"),
    16: ("WiFi join, cached channel/BSSID + DHCP", "event"),
    17: ("WiFi joined, idle, modem sleep (default)", "steady"),
    18: ("WiFi joined, idle, no power save", "steady"),
    19: ("GET /carelink/nohistory", "event"),
    20: ("GET /carelink/trend12h", "event"),
    21: ("board off, RTC alarm on", "off"),
}

# The firmware's phase ids (-DPOWER_MARKERS=1, PM_* in minimed-coreink.ino):
# 22-28, which the probe does not use, so one table reads both. Ids 40 and
# 41 are not markers: analyse() derives them from the sleep segments.
FW_STEPS = {
    22: ("fw: boot, to M5.begin()", "event"),
    23: ("fw: M5.begin() with panel clear", "event"),
    24: ("fw: WiFi join", "event"),
    25: ("fw: fetch (nohistory, trend12h), radio off", "event"),
    26: ("fw: scheduled draw, to the end of the refresh", "event"),
    27: ("fw: arm wake sources, panel power save", "event"),
    28: ("fw: deep sleep (+ next ROM boot)", "sleep"),
}
DERIVED = {
    40: ("fw: whole wake (sleep end to sleep start)", "event"),
    41: ("fw: whole cycle (sleep start to sleep start)", "event"),
}
ALL_STEPS = {**STEPS, **FW_STEPS, **DERIVED}
FW_SLEEP_ID = 28


# ---------------------------------------------------------------- capture

def open_ppk2(port):
    from ppk2_api.ppk2_api import PPK2_API
    if not port:
        found = PPK2_API.list_devices()
        if not found:
            sys.exit("no PPK2 found (is it plugged in, and is the user in group dialout?)")
        if len(found) > 1:
            sys.exit("several PPK2s found, pick one with --port: %s" % found)
        port = found[0][0] if isinstance(found[0], (tuple, list)) else found[0]
    ppk2 = PPK2_API(port, timeout=1, write_timeout=1, exclusive=True)
    ppk2.get_modifiers()
    return ppk2, port


PRE_START_MS = 5000      # trace kept from before a run's first pulse
PROMPT_EVERY_S = 600
GLITCH = 20             # samples (0.2 ms): a marker level shorter than this is noise;
                        # the probe's shortest level is 1 ms


def deglitch(x, prev, upto):
    """x with every run of one level shorter than GLITCH samples replaced by
    the level before it (prev at the start). Runs that start at or past upto
    are only looked at, not counted: the caller holds them for the next
    read. Returns the filtered levels and the number of glitches removed."""
    edges = np.flatnonzero(np.diff(x)) + 1
    if not len(edges) and (not len(x) or x[0] == prev):
        return x, 0
    y, level, n = x.copy(), prev, 0
    for s, e in zip(np.concatenate(([0], edges)), np.concatenate((edges, [len(x)]))):
        if x[s] == level:
            continue
        if e - s >= GLITCH:
            level = x[s]
        elif s < upto:
            n += 1
        y[s:e] = level
    return y, n


def capture(ppk2, max_s, wait_s, first, firmware=False, tbin=BIN):
    """Measure one probe run, from its first pulse to its END_ID. The board
    is already supplied; the run starts when it powers up (the power button
    for the first run of a series, the probe's RTC alarm for the ones after
    it). Waits for that up to wait_s (0: no limit), then up to max_s for the
    end. Returns the edge events (sample positions from the start of the
    kept trace, with the cumulative current there), the 1 ms trace, whether
    the run completed, and when its first pulse came (None: it never
    started). firmware: no END_ID, the run is complete after max_s; tbin:
    samples per saved trace bin."""
    # A fresh stream: what is left of the last one would cost the alignment.
    time.sleep(0.1)
    ppk2.ser.reset_input_buffer()
    ppk2.remainder = {"sequence": b"", "len": 0}
    ppk2.start_measuring()

    events = []            # (sample index, kind, cumulative uA*samples)
    trace = []             # (mean uA, seg, id) per 1 ms
    base = 0               # samples dropped from the front while waiting
    n_total = 0
    cum = 0.0
    prev_d0 = prev_d1 = None
    rest_cur = np.empty(0)
    rest_d0 = np.empty(0, dtype=np.uint8)
    rest_d1 = np.empty(0, dtype=np.uint8)
    ids_since_seg = 0
    end_at = None
    pending = b""
    hold_cur = np.empty(0)                       # samples held back to see if
    hold_d0 = np.empty(0, dtype=np.uint8)        # a short marker level is a
    hold_d1 = np.empty(0, dtype=np.uint8)        # glitch (deglitch())
    glitches = 0
    started = None
    t_wait = t_prompt = time.time()
    if first:
        print("  press the Core Ink's power button (the supply alone does not start it)")
    try:
        while True:
            now = time.time()
            if started is None:
                if wait_s and now - t_wait > wait_s:
                    break
                if now - t_prompt > PROMPT_EVERY_S:
                    print("  %s: still waiting for the board; press its power button" %
                          datetime.datetime.now().strftime("%H:%M"))
                    t_prompt = now
            elif now - started.timestamp() > max_s:
                if firmware:
                    end_at = now    # the planned end: complete
                break
            # Whole 4-byte samples only: get_samples() (ppk2-api 0.9.2) loses
            # the word alignment when a read is shorter than the sample it has
            # to finish, and every sample after that decodes as garbage,
            # marker bits included. Keep the tail for the next read instead.
            raw = pending + ppk2.get_data()
            whole = len(raw) // 4 * 4
            raw, pending = raw[:whole], raw[whole:]
            if not raw:
                time.sleep(0.01)
                continue
            samples, raw_digital = ppk2.get_samples(raw)
            if not samples:
                continue
            cur = np.asarray(samples, dtype=float)          # microamps
            bits = np.asarray(raw_digital, dtype=np.uint8)
            # The logic inputs take their reference from the board's 3V3.
            # Before the PPK2 powers the board every input reads high; D2-D7
            # are unconnected and read low on a powered board, so all six
            # high means no reference, and the markers count as low. (While
            # the board is switched off in step 21 only D0/D1 read high:
            # analyse() handles that case.)
            powered = (bits & 0xFC) != 0xFC
            d0 = (bits & 1) * powered
            d1 = ((bits >> 1) & 1) * powered
            # Run 3 of the first series had dropouts of a few samples on the
            # markers, every ~5 ms in two windows near its end (cause not
            # known; the current was fine). Filter levels shorter than
            # GLITCH; hold back a short level at the end of a read until the
            # next one shows how long it lasts.
            cur = np.concatenate((hold_cur, cur))
            d0 = np.concatenate((hold_d0, d0)).astype(np.uint8)
            d1 = np.concatenate((hold_d1, d1)).astype(np.uint8)
            keep = len(cur)
            for x in (d0, d1):
                e = np.flatnonzero(np.diff(x))
                if len(e) and len(x) - (e[-1] + 1) < GLITCH:
                    keep = min(keep, int(e[-1]) + 1)
            hold_cur, hold_d0, hold_d1 = cur[keep:], d0[keep:], d1[keep:]   # raw levels
            if prev_d0 is not None:
                d0, g0 = deglitch(d0, prev_d0, keep)
                d1, g1 = deglitch(d1, prev_d1, keep)
                glitches += g0 + g1
            cur, d0, d1 = cur[:keep], d0[:keep], d1[:keep]
            if not len(cur):
                continue
            if prev_d0 is None:
                # No edge at the first sample: a board switched off between
                # runs reads D0/D1 high, and that is not a marker.
                prev_d0, prev_d1 = int(d0[0]), int(d1[0])

            csum = np.cumsum(cur) + cum                      # cumulative at each sample (inclusive)
            def at(i):                                       # cumulative BEFORE sample i
                return cum if i == 0 else csum[i - 1]
            p0 = np.concatenate(([prev_d0], d0))
            p1 = np.concatenate(([prev_d1], d1))
            up0 = np.flatnonzero((p0[1:] == 1) & (p0[:-1] == 0))
            dn0 = np.flatnonzero((p0[1:] == 0) & (p0[:-1] == 1))
            up1 = np.flatnonzero((p1[1:] == 1) & (p1[:-1] == 0))
            for i in sorted([(i, "seg_up") for i in up0] + [(i, "seg_down") for i in dn0] +
                            [(i, "id") for i in up1]):
                idx, kind = i
                if started is None:
                    if kind != "id":
                        continue        # power-up edges before the first pulse
                    if d0[min(idx + BIN, len(d0) - 1)]:
                        continue        # D0 and D1 rising together: the board
                                        # of the last run switching off
                    started = datetime.datetime.now()
                    print("  board up at %s" % started.strftime("%H:%M:%S"))
                events.append((n_total + idx - base, kind, at(idx)))
                if kind == "id":
                    ids_since_seg += 1
                elif kind == "seg_up":
                    ids_since_seg = 0
            prev_d0, prev_d1 = int(d0[-1]), int(d1[-1])
            cum = float(csum[-1])
            n_total += len(cur)

            # trace bins (1 ms, or 10 ms for the firmware) for the saved trace
            rest_cur = np.concatenate((rest_cur, cur))
            rest_d0 = np.concatenate((rest_d0, d0))
            rest_d1 = np.concatenate((rest_d1, d1))
            nb = len(rest_cur) // tbin
            if nb:
                c = rest_cur[:nb * tbin].reshape(nb, tbin).mean(axis=1)
                s0 = rest_d0[:nb * tbin].reshape(nb, tbin).max(axis=1)
                s1 = rest_d1[:nb * tbin].reshape(nb, tbin).max(axis=1)
                trace.extend(zip(c.tolist(), s0.tolist(), s1.tolist()))
                rest_cur, rest_d0, rest_d1 = rest_cur[nb * tbin:], rest_d0[nb * tbin:], rest_d1[nb * tbin:]
            pre_bins = PRE_START_MS * BIN // tbin
            if started is None and len(trace) > 2 * pre_bins:
                # Waiting may take hours: keep only the last seconds before
                # the run. Events are indexed from the start of the kept trace.
                drop = len(trace) - pre_bins
                del trace[:drop]
                base += drop * tbin

            # The end: END_ID pulses with no segment after them for a second.
            if not firmware and ids_since_seg >= END_ID and end_at is None:
                end_at = time.time()
            if end_at and time.time() - end_at > 1.5:
                break
    finally:
        ppk2.stop_measuring()
    return events, trace, end_at is not None, started, glitches


# --------------------------------------------------------------- analysis

def analyse(events, trace, tbin=BIN, firmware=False):
    """Segments from the marker events: one row per measured segment.
    tbin: samples per trace bin. firmware: the ids are FW_STEPS, and the
    whole wake and the whole cycle are derived from the sleep segments."""
    tr = np.asarray([t[0] for t in trace]) if trace else np.empty(0)
    rows = []
    count, open_seg = 0, None
    pulses = []            # sample index of each id pulse since the last segment
    last_down = None
    off_from = None
    for n, (idx, kind, cum) in enumerate(events):
        # Step 21 switched the board off: as the rail drops, D0/D1 lose their
        # reference and read high (a seg_up within 10 ms of step 21's
        # seg_down) until the RTC powers the board on and
        # it drives them low again. Nothing in between is a marker.
        if off_from is not None:
            if kind == "seg_down":
                rows.append(off_gap(tr, off_from, idx))
                off_from, count, open_seg, last_down = None, 0, None, None
                pulses = []
            continue
        # (D1 may rise on the same sample as D0, so its edge can come first:
        # pulses count only from 10 ms after a segment, and none follow 21.)
        if (kind == "seg_up" and last_down is not None and last_down[1] == 21
                and idx - last_down[0] < RATE // 100):
            off_from = last_down[0]
            continue
        if kind == "seg_down" and not open_seg:
            # The board powering up drives D0 low with no segment open:
            # whatever was counted before it (the edges of the last run's
            # board switching off) is not a step id.
            count, pulses = 0, []
            continue
        if kind == "id":
            # The probe's pulses come every 2 ms; a pulse long after the last
            # one with no segment between starts a new id (an edge as the
            # board powers up came 3.4 s before step 1's id once).
            if pulses and idx - pulses[-1] > RATE // 10:
                count, pulses = 0, []
            count += 1
            pulses.append(idx)
        elif kind == "seg_up":
            # Every gap 2 ms (+-0.5: one late edge, 2.33 + 1.68 ms, is common
            # and harmless), or the count is not to be trusted: once 16
            # pulses arrived as 20, with two 3.1 ms gaps (cause not known).
            gaps = np.diff(pulses) if len(pulses) > 1 else np.empty(0)
            if len(gaps) and np.abs(gaps - 2 * BIN).max() > 0.5 * BIN:
                count = -count          # unreadable: reported, never summed
            open_seg = (idx, cum, count)
            count, pulses = 0, []
        elif kind == "seg_down" and open_seg:
            start, c0, sid = open_seg
            dur = (idx - start) / RATE
            charge_uc = (cum - c0) / RATE                    # uA*s = uC
            b0, b1 = start // tbin, max(start // tbin + 1, idx // tbin)
            seg = tr[b0:b1] if len(tr) else np.empty(0)
            name, skind = ALL_STEPS.get(sid, ("?", "?"))
            if sid < 0:
                sid, name = 0, "unreadable id (%d pulses, not every 2 ms)" % -sid
            row = {
                "id": sid, "name": name, "kind": skind,
                "start_s": start / RATE, "duration_s": dur,
                "charge_uC": charge_uc, "avg_uA": charge_uc / dur if dur else 0.0,
                "median_uA": float(np.median(seg)) if len(seg) else float("nan"),
                "peak_1ms_uA": float(seg.max()) if len(seg) else float("nan"),
            }
            if row["kind"] == "wake":
                # The sleep floor is the median; what is above it is the wake.
                row["wake_cost_uC"] = charge_uc - row["median_uA"] * dur
            row["_i"], row["_c0"], row["_i1"], row["_c1"] = start, c0, idx, cum
            rows.append(row)
            open_seg = None
            last_down = (idx, sid)
    if firmware:
        rows += derive_cycles(rows)
    # an id followed directly by another id (or the end) was a skipped step
    seen = {r["id"] for r in rows}
    skipped = [i for i in (FW_STEPS if firmware else STEPS) if i not in seen]
    return rows, skipped


def derive_cycles(rows):
    """Firmware runs: from each sleep segment to the next one, the whole
    wake (sleep end to sleep start: every phase, marked or not, and the
    markers themselves) and the whole cycle (sleep start to sleep start)."""
    sl = sorted((r for r in rows if r["id"] == FW_SLEEP_ID), key=lambda r: r["_i"])
    out = []
    for a, b in zip(sl, sl[1:]):
        for sid, i0, c0 in ((40, a["_i1"], a["_c1"]), (41, a["_i"], a["_c0"])):
            dur = (b["_i"] - i0) / RATE
            ch = (b["_c0"] - c0) / RATE
            name, kind = DERIVED[sid]
            out.append({"id": sid, "name": name, "kind": kind, "start_s": i0 / RATE,
                        "duration_s": dur, "charge_uC": ch, "avg_uA": ch / dur if dur else 0.0,
                        "median_uA": float("nan"), "peak_1ms_uA": float("nan")})
    return out


def off_gap(tr, down_idx, on_idx):
    """Step 21: from the rail dropping to the RTC powering the board on (the
    board driving its marker pins low again)."""
    b0, b1 = down_idx // BIN + 200, on_idx // BIN - 5   # skip the fall
    seg = tr[b0:b1] if b1 > b0 else np.empty(0)
    dur = (on_idx - down_idx) / RATE
    return {"id": 21, "name": "board off (between rail drop and RTC power-on)", "kind": "off",
            "start_s": down_idx / RATE, "duration_s": dur, "charge_uC": float("nan"),
            "avg_uA": float(seg.mean()) if len(seg) else float("nan"),
            "median_uA": float(np.median(seg)) if len(seg) else float("nan"),
            "peak_1ms_uA": float(seg.max()) if len(seg) else float("nan")}


def summarise(rows):
    """Per step: repeats, and the mean of each figure over them."""
    by = {}
    for r in rows:
        by.setdefault((r["id"], r["name"], r["kind"]), []).append(r)
    out = []
    for (sid, name, kind), rs in sorted(by.items(), key=lambda kv: (kv[0][0], kv[0][1])):
        def m(k):
            v = [x[k] for x in rs if k in x and x[k] == x[k]]
            return (sum(v) / len(v), (max(v) - min(v)) if len(v) > 1 else 0.0) if v else (float("nan"), 0.0)
        out.append({"id": sid, "name": name, "kind": kind, "n": len(rs),
                    "duration_s": m("duration_s"), "avg_uA": m("avg_uA"),
                    "median_uA": m("median_uA"), "peak_1ms_uA": m("peak_1ms_uA"),
                    "charge_uC": m("charge_uC"), "wake_cost_uC": m("wake_cost_uC")})
    return out


def fmt(v, unit, scale=1.0, nd=1):
    if v != v:
        return "-"
    return ("%." + str(nd) + "f %s") % (v * scale, unit)


def write_report(outdir, meta, rows, skipped):
    s = summarise(rows)
    v = meta["voltage_mV"] / 1000.0
    fw = meta.get("firmware", False)
    steps = FW_STEPS if fw else STEPS
    lines = ["# Core Ink %s, %s, %.2f V" % ("firmware (POWER_MARKERS)" if fw else "power probe",
                                           meta["started"], v), "",
             "%s: %s. Repo commit %s. PPK2 %s." %
             ("Captured for the planned time" if fw else "Probe sequence complete",
              "yes" if meta["complete"] else "**no** (timed out)", meta.get("git", "?"), meta.get("port", "?")),
             "", "Figures are means over the repeats; the range (max - min) in brackets where n > 1.",
             "Charge in µC (1 mAh = 3.6 C); energy = charge x %.2f V." % v, "",
             "| id | step | n | duration | average | median | peak (1 ms) | charge | energy |",
             "|---|---|---|---|---|---|---|---|---|"]
    for r in s:
        cu, rng = r["charge_uC"]
        energy = fmt(cu * v, "mJ", 1e-3, 2) if r["kind"] in ("event", "wake") else "-"
        charge = fmt(cu, "µC", 1, 0) + (" (±%.0f)" % (rng / 2) if r["n"] > 1 and rng else "")
        if r["kind"] == "wake":
            wc, wr = r["wake_cost_uC"]
            charge = "wake: " + fmt(wc, "µC", 1, 0) + (" (±%.0f)" % (wr / 2) if wr else "")
            energy = fmt(wc * v, "mJ", 1e-3, 2)
        lines.append("| %d | %s | %d | %s | %s | %s | %s | %s | %s |" % (
            r["id"], r["name"], r["n"], fmt(r["duration_s"][0], "s", 1, 3),
            fmt(r["avg_uA"][0], "mA", 1e-3, 3), fmt(r["median_uA"][0], "mA", 1e-3, 3),
            fmt(r["peak_1ms_uA"][0], "mA", 1e-3, 1), charge, energy))
    if skipped:
        lines += ["", "Skipped or not seen: " + ", ".join("%d (%s)" % (i, steps[i][0]) for i in skipped) +
                  ". WiFi and HTTP steps are skipped when the board has no settings in NVS "
                  "(set it up with the real firmware first) or cannot reach the network or proxy."]
    cyc = [r for r in rows if r["id"] == 41]
    if cyc:
        ch = sum(r["charge_uC"] for r in cyc)
        dur = sum(r["duration_s"] for r in cyc)
        per_day = ch / dur * 86400 / 3.6e6 if dur else float("nan")       # mAh
        lines += ["", "**Per day** from %d whole cycles (%.0f s each on average): %.1f mAh, "
                  "%.1f days on 390 mAh. Toggle sessions not included." %
                  (len(cyc), dur / len(cyc), per_day, 390 / per_day if per_day else float("nan"))]
    lines += ["", "Raw: segments.csv (every repeat), events.csv (marker edges), trace_1khz.csv.gz "
              "(%d ms means)." % meta.get("trace_bin_ms", 1)]
    open(os.path.join(outdir, "report.md"), "w").write("\n".join(lines) + "\n")
    with open(os.path.join(outdir, "segments.csv"), "w", newline="") as f:
        keys = ["id", "name", "kind", "start_s", "duration_s", "charge_uC", "avg_uA", "median_uA",
                "peak_1ms_uA", "wake_cost_uC"]
        w = csv.DictWriter(f, fieldnames=keys, extrasaction="ignore")
        w.writeheader()
        for r in rows:
            w.writerow(r)


def save_raw(outdir, events, trace, bin_ms=1):
    with open(os.path.join(outdir, "events.csv"), "w", newline="") as f:
        w = csv.writer(f)
        w.writerow(["sample", "kind", "cum_uA_samples"])
        w.writerows(events)
    with gzip.open(os.path.join(outdir, "trace_1khz.csv.gz"), "wt") as f:
        f.write("ms,mean_uA,seg,id\n")
        for i, (c, s0, s1) in enumerate(trace):
            f.write("%d,%.1f,%d,%d\n" % (i * bin_ms, c, s0, s1))


def load_raw(outdir):
    events = []
    with open(os.path.join(outdir, "events.csv")) as f:
        for r in csv.DictReader(f):
            events.append((int(r["sample"]), r["kind"], float(r["cum_uA_samples"])))
    trace = []
    with gzip.open(os.path.join(outdir, "trace_1khz.csv.gz"), "rt") as f:
        for r in csv.DictReader(f):
            trace.append((float(r["mean_uA"]), int(r["seg"]), int(r["id"])))
    return events, trace


def git_rev():
    try:
        here = os.path.dirname(os.path.abspath(__file__))
        rev = subprocess.run(["git", "-C", here, "rev-parse", "--short", "HEAD"],
                             capture_output=True, text=True).stdout.strip()
        dirty = subprocess.run(["git", "-C", here, "status", "--porcelain",
                                "--untracked-files=no"],
                               capture_output=True, text=True).stdout.strip()
        return rev + ("-dirty" if dirty else "")
    except OSError:
        return "?"


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--voltage", type=int, action="append",
                    help="source voltage in mV; repeat for a series (default 3700)")
    ap.add_argument("--port", help="PPK2 serial port (default: the only one found)")
    ap.add_argument("--repeat", type=int, default=1, help="runs per voltage, back to back (default 1)")
    ap.add_argument("--max-s", type=int, default=900, help="give up on a run this many seconds after its first pulse")
    ap.add_argument("--wait-s", type=int, default=0,
                    help="give up if a run has not started after this many seconds (default 0: wait as long as it takes)")
    ap.add_argument("--results", default=os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "results"))
    ap.add_argument("--note", default="", help="free text for meta.json (board, battery, room temperature)")
    ap.add_argument("--analyse", metavar="RUNDIR", help="redo the report of a saved run, no capture")
    ap.add_argument("--firmware", action="store_true",
                    help="measure the display firmware built with -DPOWER_MARKERS=1, not the probe")
    ap.add_argument("--duration-s", type=int, default=3600,
                    help="--firmware: seconds to record from the first marker (default 3600)")
    a = ap.parse_args()

    if a.analyse:
        meta = json.load(open(os.path.join(a.analyse, "meta.json")))
        events, trace = load_raw(a.analyse)
        fw = meta.get("firmware", False)
        rows, skipped = analyse(events, trace, meta.get("trace_bin_ms", 1) * BIN, fw)
        write_report(a.analyse, meta, rows, skipped)
        print(open(os.path.join(a.analyse, "report.md")).read())
        return

    series = [mv for mv in (a.voltage or [3700]) for _ in range(a.repeat)]
    tbin = 10 * BIN if a.firmware else BIN
    if a.firmware:
        # The firmware never ends a run and never switches itself off: one
        # run per press of the power button.
        if len(series) > 1:
            sys.exit("--firmware takes one voltage and no --repeat: the firmware does not restart itself")
        a.max_s = a.duration_s
    for mv in series:
        if not 3000 <= mv <= 4400:
            sys.exit("%d mV is outside 3000-4400, the range of a LiPo cell" % mv)
    ppk2, port = open_ppk2(a.port)
    # Power the board once for the whole series: the probe switches itself
    # off between runs and its RTC alarm starts the next one, so only the
    # first run needs a press of the power button.
    ppk2.use_source_meter()
    ppk2.set_source_voltage(series[0])
    ppk2.toggle_DUT_power("OFF")
    time.sleep(2.0)
    ppk2.toggle_DUT_power("ON")
    try:
        for n, mv in enumerate(series):
            # Between runs the board is off (RESTART_GAP_S in the probe): a
            # new voltage is set before the next run powers up.
            ppk2.set_source_voltage(mv)
            print("run %d of %d at %d mV" % (n + 1, len(series), mv))
            events, trace, complete, started, glitches = capture(ppk2, a.max_s, a.wait_s, first=(n == 0),
                                                                 firmware=a.firmware, tbin=tbin)
            if started is None:
                sys.exit("  the board did not start within %d s; series stopped" % a.wait_s)
            outdir = os.path.join(a.results, started.strftime("%Y%m%d-%H%M%S") + "-%dmV" % mv)
            os.makedirs(outdir, exist_ok=True)
            meta = {"started": started.isoformat(timespec="seconds"), "voltage_mV": mv, "complete": complete,
                    "git": git_rev(), "port": port, "python": platform.python_version(),
                    "rate_hz": RATE, "note": a.note, "samples": len(trace) * BIN,
                    "marker_glitches": glitches, "firmware": a.firmware,
                    "trace_bin_ms": tbin // BIN}
            if glitches:
                print("  %d marker glitches filtered (levels under %.1f ms)" % (glitches, GLITCH / RATE * 1000))
            json.dump(meta, open(os.path.join(outdir, "meta.json"), "w"), indent=1)
            save_raw(outdir, events, trace, tbin // BIN)
            rows, skipped = analyse(events, trace, tbin, a.firmware)
            write_report(outdir, meta, rows, skipped)
            print(open(os.path.join(outdir, "report.md")).read())
            print("saved in", os.path.abspath(outdir))
    finally:
        ppk2.toggle_DUT_power("OFF")


if __name__ == "__main__":
    main()
