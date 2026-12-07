# Results

One folder per run, `<date>-<time>-<mV>mV/`, written by `host/ppk2_capture.py`:

| File | Committed | What |
|---|---|---|
| `report.md` | yes | one row per step: duration, average, median, peak, charge, energy |
| `segments.csv` | yes | every measured segment, repeats included |
| `events.csv` | yes | the marker edges with exact sample positions |
| `meta.json` | yes | start time, voltage, repository commit, PPK2 port, note (no host name: the repository is public) |
| `trace_1khz.csv.gz` | no (ignored) | the whole run as 1 ms means, for plots; stays on the lab machine |

Do not edit a run by hand; `ppk2_capture.py --analyse <folder>` rebuilds its
report from `events.csv` and the trace.
