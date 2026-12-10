#!/usr/bin/env python3
"""T-LB: the display firmware's low-battery switch-off, on the PPK2.

The PPK2 is the battery (source mode, BAT/GND, USB unplugged from the Core
Ink). The script steps the supply across the firmware's threshold (3.4 V
since 0.14) and checks each step from the current alone:

  WiFi peak   a current above WIFI_PEAK_UA: the radio started (a poll)
  off         ten seconds at under OFF_UA: the board switched itself off

See ../TESTPLAN.md, section 8, "The low-battery path (T-LB)". Run the
display firmware (the release build, or with -DPOWER_MARKERS=1), set up with
the lab's WiFi and a proxy that answers.

    python3 ppk2_lowbatt.py                     # the standard sequence
    python3 ppk2_lowbatt.py --above 3500 --below 3300

The board's own reading can sit some tens of mV from the PPK2's voltage
(its ADC and divider), so the steps keep 100 mV from the threshold.

Writes results/<date>-<time>-lowbatt/: seconds.csv (per second: mean and
peak current), report.md (per step: what was expected, what happened).
Needs: pip install ppk2-api numpy. GPL-3.0.
"""

import argparse
import csv
import datetime
import json
import os
import sys
import time

import numpy as np

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from ppk2_capture import open_ppk2, git_rev   # noqa: E402

WIFI_PEAK_UA = 200_000   # WiFi starts at 265-340 mA; the panel peaks at ~80
OFF_UA = 20              # switched off: ~1 uA; deep sleep is 1370
OFF_HOLD_S = 10
AWAKE_UA = 10_000        # a second averaging over 10 mA: the board is running


def steps(above, below, high):
    """(supply mV, seconds, prompt for the user or None, expectation)."""
    return [
        (3700, 420, "press the Core Ink's power button", "poll"),
        (above, 420, None, "poll"),
        (below, 420, None, "no_wifi_off"),
        (high, 120, None, "stays_off"),
        (high, 120, "press the power button (charged: an ordinary start)", "poll"),
        (below, 420, None, "no_wifi_off"),
        (below, 60, "press the power button (still low: message, off again)", "no_wifi_off"),
    ]


def run_step(ppk2, mv, hold_s, prompt, writer, t0):
    ppk2.set_source_voltage(mv)
    if prompt:
        print("  %s" % prompt)
    pending = b""
    buf = np.empty(0)
    sec = []
    end = time.time() + hold_s
    while time.time() < end:
        raw = pending + ppk2.get_data()
        whole = len(raw) // 4 * 4               # whole samples only (see CLAUDE.md)
        raw, pending = raw[:whole], raw[whole:]
        if not raw:
            time.sleep(0.01)
            continue
        samples, _ = ppk2.get_samples(raw)
        buf = np.concatenate((buf, np.asarray(samples, dtype=float)))
        while len(buf) >= 100_000:
            one, buf = buf[:100_000], buf[100_000:]
            row = (round(time.time() - t0, 1), mv, float(one.mean()), float(one.max()))
            sec.append(row)
            writer.writerow(row)
            if row[3] > WIFI_PEAK_UA:
                print("    %6.0f s  WiFi peak %.0f mA" % (row[0], row[3] / 1000))
    return sec


def judge(sec, expect):
    peaks = sum(1 for r in sec if r[3] > WIFI_PEAK_UA)
    off_at = None
    run = 0
    for i, r in enumerate(sec):
        run = run + 1 if r[2] < OFF_UA else 0
        if run >= OFF_HOLD_S and off_at is None:
            off_at = i - OFF_HOLD_S + 1
    ends_off = run >= OFF_HOLD_S
    tail = [r[2] for r in sec[-OFF_HOLD_S:]]
    end_ua = float(np.median(tail)) if tail else float("nan")
    if expect == "poll":
        ok = peaks > 0
    elif expect == "no_wifi_off":
        # a wake (the board running, over AWAKE_UA) must come first: a board
        # that was already off would pass on silence alone
        woke = any(r[2] > AWAKE_UA for r in sec[:off_at] if off_at is not None) if off_at else False
        ok = peaks == 0 and ends_off and woke
    else:   # stays_off
        ok = peaks == 0 and all(r[2] < OFF_UA for r in sec)
    return ok, peaks, off_at, end_ua


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--port", help="PPK2 serial port (default: the only one found)")
    ap.add_argument("--above", type=int, default=3500, help="a step above the threshold, mV (default 3500)")
    ap.add_argument("--below", type=int, default=3300, help="a step below the threshold, mV (default 3300)")
    ap.add_argument("--high", type=int, default=4100, help="'charged' step, mV (default 4100)")
    ap.add_argument("--results", default=os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "results"))
    ap.add_argument("--note", default="", help="free text for the report (build, board)")
    a = ap.parse_args()
    seq = steps(a.above, a.below, a.high)
    for mv, *_ in seq:
        if not 3000 <= mv <= 4400:
            sys.exit("%d mV is outside 3000-4400, the range of a LiPo cell" % mv)

    started = datetime.datetime.now()
    outdir = os.path.join(a.results, started.strftime("%Y%m%d-%H%M%S") + "-lowbatt")
    os.makedirs(outdir, exist_ok=True)
    ppk2, port = open_ppk2(a.port)
    ppk2.use_source_meter()
    ppk2.set_source_voltage(seq[0][0])
    ppk2.toggle_DUT_power("OFF")
    time.sleep(2.0)
    ppk2.toggle_DUT_power("ON")
    time.sleep(0.1)
    ppk2.ser.reset_input_buffer()
    ppk2.remainder = {"sequence": b"", "len": 0}
    ppk2.start_measuring()
    results = []
    t0 = time.time()
    try:
        with open(os.path.join(outdir, "seconds.csv"), "w", newline="") as f:
            w = csv.writer(f)
            w.writerow(["t_s", "supply_mV", "mean_uA", "peak_uA"])
            for n, (mv, hold, prompt, expect) in enumerate(seq, 1):
                print("step %d of %d: %d mV for %d s, expect %s" % (n, len(seq), mv, hold, expect))
                sec = run_step(ppk2, mv, hold, prompt, w, t0)
                ok, peaks, off_at, end_ua = judge(sec, expect)
                results.append((n, mv, hold, expect, ok, peaks, off_at, end_ua))
                print("  -> %s: %d WiFi peaks, %s, last 10 s %.1f uA" % (
                    "PASS" if ok else "FAIL", peaks,
                    "off after %d s" % off_at if off_at is not None else "not off", end_ua))
    finally:
        ppk2.stop_measuring()
        ppk2.toggle_DUT_power("OFF")

    lines = ["# T-LB, low-battery switch-off, %s" % started.isoformat(timespec="seconds"), "",
             "Repo commit %s. PPK2 %s. %s" % (git_rev(), port, a.note), "",
             "WiFi peak: a second with a sample over %d mA. Off: %d s under %d uA." %
             (WIFI_PEAK_UA // 1000, OFF_HOLD_S, OFF_UA), "",
             "| step | supply | held | expected | result | WiFi peaks | off after | last 10 s |",
             "|---|---|---|---|---|---|---|---|"]
    for n, mv, hold, expect, ok, peaks, off_at, end_ua in results:
        lines.append("| %d | %d mV | %d s | %s | %s | %d | %s | %.1f uA |" % (
            n, mv, hold, expect, "pass" if ok else "**FAIL**", peaks,
            "%d s" % off_at if off_at is not None else "-", end_ua))
    lines += ["", "Also by eye: *Please charge* on the panel after every `no_wifi_off` step."]
    open(os.path.join(outdir, "report.md"), "w").write("\n".join(lines) + "\n")
    json.dump({"started": started.isoformat(timespec="seconds"), "git": git_rev(), "port": port,
               "note": a.note, "above": a.above, "below": a.below, "high": a.high},
              open(os.path.join(outdir, "meta.json"), "w"), indent=1)
    print("\n".join(lines))
    print("saved in", os.path.abspath(outdir))


if __name__ == "__main__":
    main()
