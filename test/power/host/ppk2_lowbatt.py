#!/usr/bin/env python3
"""T-LB: the display firmware's low-battery switch-off, on the PPK2.

The PPK2 is the battery (source mode, BAT/GND, USB unplugged from the Core
Ink). The script steps the supply across the firmware's threshold (3.4 V
since 0.14) and checks each step from the current alone:

  WiFi peak   a 1 ms mean above WIFI_PEAK_UA: the radio started (a poll).
              The T-F0 runs (2026-12-09/10): WiFi join 160-305 mA over 1 ms,
              every other step 74 mA at most. Single 10 us samples are no
              use: T-LB run 1 had ~1 A ones through a scheduled wake. Not
              counted in the INRUSH_S seconds after the board was off,
              where switching on peaks at over a A (the boost's capacitors;
              1301 mA in T-LB run 1, 2026-12-11), while WiFi starts 8 s later
  off         ten seconds at under OFF_UA: the board switched itself off

A step that needs the power button waits for it, however long: its time
counts from the press (the first second over AWAKE_UA). So nobody has to be
at the bench at a set minute; the script prints when a press is due.

See ../TESTPLAN.md, section 8, "The low-battery path (T-LB)". Run the
display firmware (the release build, or with -DPOWER_MARKERS=1), set up with
the lab's WiFi and a proxy that answers.

    python3 ppk2_lowbatt.py                     # the standard sequence
    python3 ppk2_lowbatt.py --above 3500 --below 3300

The board's own reading can sit some tens of mV from the PPK2's voltage
(its ADC and divider), so the steps keep 100 mV from the threshold.

Writes results/<date>-<time>-lowbatt/: seconds.csv (per second: mean, peak
sample and peak 1 ms mean), report.md (per step: what was expected, what happened).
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

WIFI_PEAK_UA = 120_000   # over 1 ms: WiFi join 160-305 mA, the rest <= 74 mA
OFF_UA = 20              # switched off: ~1 uA; deep sleep is 1370
OFF_HOLD_S = 10
AWAKE_UA = 10_000        # a second averaging over 10 mA: the board is running
INRUSH_S = 3             # peaks this soon after an off second are the switch-on
WAIT_REMIND_S = 600      # repeat the prompt while waiting for the button
PPK2_MAX_UA = 1_000_000  # the PPK2 measures up to 1 A: a second above is no measurement
VERDICT = {True: "pass", False: "**FAIL**", None: "*invalid*"}
SETTLE_MAX_S = 60        # a step ending mid-wake runs on until the board rests
SHORT_PRESS_S = 4        # off again this soon after a press: the button let go
                         # before the firmware held the power (T-LB run 1, 2026-12-11:
                         # 1.5 s); M5.begin() alone takes 7 s, so no real wake is this short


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


class AlignedReader:
    """The PPK2's byte stream in whole, aligned 4-byte samples, across steps.

    Each sample carries a 6-bit counter (bits 18-23) that goes up by one.
    Bytes kept back between reads stay here from step to step (the first
    T-LB runs, 2026-12-11, dropped them at every step change and decoded the
    rest a byte or two off: 580 uA from a board that was off, or 7 A, until
    the next step change). If the stream slips anyway (bytes lost on the
    serial line), the counter shows it: half or more of CHECK_RUN samples
    off the sequence (a 2-byte slip still steps by one every fourth sample;
    a lost whole sample breaks it once). The reader then finds the byte offset where it runs again,
    drops the bytes in between and counts it (realigned, dropped)."""
    CHECK_RUN = 16

    def __init__(self, ppk2):
        self.ppk2 = ppk2
        self.pending = b""
        self.last = None
        self.realigned = 0
        self.dropped = 0

    @staticmethod
    def _counters(b):
        a = np.frombuffer(b[:len(b) // 4 * 4], dtype="<u4")
        return (a >> 18) & 0x3F

    def read(self):
        raw = self.pending + self.ppk2.get_data()
        out = bytearray()
        while len(raw) >= 4:
            c = self._counters(raw).astype(int)
            first = (c[0] - 1) % 64 if self.last is None else self.last
            bad = (np.diff(np.concatenate(([first], c))) % 64) != 1
            run = np.convolve(bad, np.ones(self.CHECK_RUN, dtype=int), "valid") >= self.CHECK_RUN // 2
            if not run.any():
                # hold back a doubtful tail until the next read settles it
                tail = np.flatnonzero(bad[-self.CHECK_RUN:])
                k = len(c) - min(self.CHECK_RUN, len(c)) + tail[0] if len(tail) else len(c)
                if k == 0 and len(c) < self.CHECK_RUN:
                    break                       # too little to judge: wait for more
                k = max(k, 1)
                out += raw[:4 * k]
                self.last = int(c[k - 1])
                raw = raw[4 * k:]
                continue
            w = int(np.flatnonzero(run)[0])
            j = w + int(np.flatnonzero(bad[w:w + self.CHECK_RUN])[0])   # the slip itself
            out += raw[:4 * j]
            if j:
                self.last = int(c[j - 1])
            rest = raw[4 * j:]
            if len(rest) < 4 * (2 * self.CHECK_RUN) + 3:
                raw = rest
                break                           # resync on more data
            for off in (1, 2, 3, 0):
                cc = self._counters(rest[off:off + 4 * 2 * self.CHECK_RUN]).astype(int)
                if np.mean((np.diff(cc) % 64) == 1) > 0.9:
                    break
            else:
                off = 4 * self.CHECK_RUN        # nothing fits yet: skip ahead
            self.realigned += 1
            self.dropped += off
            self.last = None
            raw = rest[off:]
        self.pending = raw
        return bytes(out)


def run_step(ppk2, reader, mv, hold_s, prompt, writer, t0, prev_off):
    """Hold mv for hold_s (from the press, for a step with a prompt). prev_off:
    the step before ended with the board off (for the switch-on peak)."""
    ppk2.set_source_voltage(mv)
    if prompt:
        print("  %s (waiting for it)" % prompt)
    buf = np.empty(0)
    sec = []
    waiting = bool(prompt)
    asked = time.time()
    end = time.time() + hold_s
    # The supply changes only while the board rests (deep sleep or off): a
    # wake caught by a change would read its battery on one side of it and
    # do the rest on the other. So a step ending mid-wake runs on.
    while waiting or time.time() < end or (
            sec and sec[-1][2] > AWAKE_UA and time.time() < end + SETTLE_MAX_S):
        if waiting and time.time() - asked > WAIT_REMIND_S:
            print("  %s: still waiting; %s" % (time.strftime("%H:%M"), prompt))
            asked = time.time()
        raw = reader.read()                     # whole, aligned samples only (see CLAUDE.md)
        if not raw:
            time.sleep(0.01)
            continue
        samples, _ = ppk2.get_samples(raw)
        buf = np.concatenate((buf, np.asarray(samples, dtype=float)))
        while len(buf) >= 100_000:
            one, buf = buf[:100_000], buf[100_000:]
            row = (round(time.time() - t0, 1), mv, float(one.mean()), float(one.max()),
                   float(one.reshape(-1, 100).mean(axis=1).max()))
            if waiting:
                if row[2] <= AWAKE_UA:
                    writer.writerow(row)
                    prev_off = row[2] < OFF_UA
                    continue
                waiting = False
                end = time.time() + hold_s
                print("    %6.0f s  board up (%s)" % (row[0], time.strftime("%H:%M:%S")))
            sec.append(row)
            writer.writerow(row)
            if prompt and len(sec) <= SHORT_PRESS_S and row[2] < OFF_UA:
                print("    %6.0f s  off again after %d s: a short press? Press and hold "
                      "for 2 s (waiting for it)" % (row[0], len(sec) - 1))
                sec, waiting, asked, prev_off = [], True, time.time(), True
                continue
            if is_wifi_peak(sec, len(sec) - 1, prev_off):
                print("    %6.0f s  WiFi peak %.0f mA (1 ms)" % (row[0], row[4] / 1000))
            elif row[4] > WIFI_PEAK_UA:
                print("    %6.0f s  switch-on peak %.0f mA (1 ms, not WiFi)" % (row[0], row[4] / 1000))
    return sec, prev_off


class FlushingWriter:
    """csv.writer that flushes each row, so seconds.csv can be read during a run."""
    def __init__(self, f):
        self.f, self.w = f, csv.writer(f)

    def writerow(self, row):
        self.w.writerow(row)
        self.f.flush()


def is_wifi_peak(sec, i, prev_off):
    """A 1 ms peak over WIFI_PEAK_UA, not within INRUSH_S seconds after an off one
    (prev_off: the second before this step's first was off)."""
    if sec[i][4] <= WIFI_PEAK_UA:
        return False
    for k in range(i - INRUSH_S, i):
        off = prev_off if k < 0 else sec[k][2] < OFF_UA
        if off and k >= i - INRUSH_S:
            return False
    return True


def judge(sec, expect, prev_off):
    peaks = sum(1 for i in range(len(sec)) if is_wifi_peak(sec, i, prev_off))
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
    else:   # stays_off: the first INRUSH_S s left out (raising the supply
        # charges the input capacitors), far shorter than any start
        ok = peaks == 0 and all(r[2] < OFF_UA for r in sec[INRUSH_S:])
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
    reader = AlignedReader(ppk2)
    realigned = 0
    results = []
    t0 = time.time()
    try:
        with open(os.path.join(outdir, "seconds.csv"), "w", newline="") as f:
            w = FlushingWriter(f)
            w.writerow(["t_s", "supply_mV", "mean_uA", "peak_uA", "peak_1ms_uA"])
            prev_off = True     # switched on just now, not yet started
            for n, (mv, hold, prompt, expect) in enumerate(seq, 1):
                print("step %d of %d: %d mV for %d s%s, expect %s" % (
                    n, len(seq), mv, hold, " from the press" if prompt else "", expect))
                first_off = prev_off
                sec, prev_off = run_step(ppk2, reader, mv, hold, prompt, w, t0, prev_off)
                if reader.realigned != realigned:
                    print("    PPK2 stream realigned %d times (%d bytes dropped) so far"
                          % (reader.realigned, reader.dropped))
                    realigned = reader.realigned
                if prompt:
                    first_off = True    # the board was off until the press
                ok, peaks, off_at, end_ua = judge(sec, expect, first_off)
                bogus = sum(1 for r in sec if r[2] > PPK2_MAX_UA)
                if bogus:
                    ok = None       # not a measurement: no verdict
                prev_off = bool(sec) and sec[-1][2] < OFF_UA
                results.append((n, mv, hold, expect, ok, peaks, off_at, end_ua))
                print("  -> %s: %d WiFi peaks, %s, last 10 s %.1f uA" % (
                    VERDICT[ok].upper(), peaks,
                    "off after %d s" % off_at if off_at is not None else "not off", end_ua))
    finally:
        ppk2.stop_measuring()
        ppk2.toggle_DUT_power("OFF")

    lines = ["# T-LB, low-battery switch-off, %s" % started.isoformat(timespec="seconds"), "",
             "Repo commit %s. PPK2 %s. %s" % (git_rev(), port, a.note), "",
"WiFi peak: a second with a 1 ms mean over %d mA, not within %d s after an off "
             "second (the switch-on). Off: %d s under %d uA. Steps with a press: "
             "held from the press." % (WIFI_PEAK_UA // 1000, INRUSH_S, OFF_HOLD_S, OFF_UA), "",
             "PPK2 stream realigned %d times (%d bytes dropped). A step with a second "
             "over %d A is *invalid* (not a measurement)." % (
                 reader.realigned, reader.dropped, PPK2_MAX_UA // 1_000_000), "",
             "| step | supply | held | expected | result | WiFi peaks | off after | last 10 s |",
             "|---|---|---|---|---|---|---|---|"]
    for n, mv, hold, expect, ok, peaks, off_at, end_ua in results:
        lines.append("| %d | %d mV | %d s | %s | %s | %d | %s | %.1f uA |" % (
            n, mv, hold, expect, VERDICT[ok], peaks,
            "%d s" % off_at if off_at is not None else "-", end_ua))
    lines += ["", "Also by eye: *Please charge* on the panel after every `no_wifi_off` step."]
    open(os.path.join(outdir, "report.md"), "w").write("\n".join(lines) + "\n")
    json.dump({"started": started.isoformat(timespec="seconds"), "git": git_rev(), "port": port,
               "realigned": reader.realigned, "dropped_bytes": reader.dropped,
               "note": a.note, "above": a.above, "below": a.below, "high": a.high},
              open(os.path.join(outdir, "meta.json"), "w"), indent=1)
    print("\n".join(lines))
    print("saved in", os.path.abspath(outdir))


if __name__ == "__main__":
    main()
