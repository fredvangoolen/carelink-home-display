# CLAUDE.md — power measurements (test/power)

For a session on the lab machine; the root CLAUDE.md applies too. Method,
wiring and the series run: README.md. Findings: coreink-power.md (rebuild
its PDF after a change: `uv run --no-project --with markdown --with
weasyprint python host/md2pdf.py coreink-power.md coreink-power.pdf`).
The power work was closed on 2026-12-14: do not start new runs unasked.

## Rules

- **Never measure with USB on the Core Ink**: it powers the board. Flash,
  ask the user to unplug, then capture.
- **A series needs one press of the power button**; the script waits for
  it. The probe restarts itself between runs: do not cut the supply.
- **Supply 3.0-4.4 V only.**
- **The marker protocol is a contract**: step ids, END_ID (30), pulse
  timing and MARK_SEG live in the probe and in `STEPS` in
  `ppk2_capture.py`. Change both or neither.
- **Test builds and the probe never stay on a display in service.**
- **Results**: commit `report.md`, `segments.csv`, `events.csv`,
  `meta.json`; never `trace_1khz.csv.gz`. Never edit results by hand:
  `ppk2_capture.py --analyse <run>`.
- **Conclusions** need three runs per configuration and a difference larger
  than their spread, plus a control run of the plain build.
- Log captures to a file (`python3 -u ... > log 2>&1`), not through a pipe;
  use the PPK2's `/dev/serial/by-id/` port; record the room temperature.
