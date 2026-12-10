# Core Ink firmware (POWER_MARKERS), 2026-12-09T22:59:21, 3.70 V

Captured for the planned time: yes. Repo commit e7adea7-dirty. PPK2 /dev/ttyACM0.

Figures are means over the repeats; the range (max - min) in brackets where n > 1.
Charge in µC (1 mAh = 3.6 C); energy = charge x 3.70 V.

| id | step | n | duration | average | median | peak (1 ms) | charge | energy |
|---|---|---|---|---|---|---|---|---|
| 22 | fw: boot, to M5.begin() | 12 | 0.060 s | 68.833 mA | 69.654 mA | 85.0 mA | 4098 µC (±319) | 15.16 mJ |
| 23 | fw: M5.begin() with panel clear | 12 | 7.059 s | 49.736 mA | 48.948 mA | 67.4 mA | 351091 µC (±4391) | 1299.04 mJ |
| 24 | fw: WiFi join | 12 | 1.141 s | 66.552 mA | 41.702 mA | 182.6 mA | 76001 µC (±11077) | 281.20 mJ |
| 25 | fw: fetch (nohistory, trend12h), radio off | 12 | 0.265 s | 144.716 mA | 146.708 mA | 167.6 mA | 33327 µC (±42986) | 123.31 mJ |
| 26 | fw: scheduled draw, to the end of the refresh | 12 | 2.693 s | 50.403 mA | 49.586 mA | 71.1 mA | 135758 µC (±17908) | 502.31 mJ |
| 27 | fw: arm wake sources, panel power save | 12 | 0.149 s | 56.169 mA | 56.139 mA | 61.1 mA | 8348 µC (±339) | 30.89 mJ |
| 28 | fw: deep sleep (+ next ROM boot) | 11 | 294.120 s | 1.385 mA | 1.381 mA | 46.4 mA | 407497 µC (±428) | - |
| 40 | fw: whole wake (sleep end to sleep start) | 10 | 11.792 s | 53.662 mA | - | - | 632788 µC (±3150) | 2341.31 mJ |
| 41 | fw: whole cycle (sleep start to sleep start) | 10 | 305.910 s | 3.401 mA | - | - | 1040287 µC (±3269) | 3849.06 mJ |

**Per day** from 10 whole cycles (306 s each on average): 81.6 mAh, 4.8 days on 390 mAh. Toggle sessions not included.

Raw: segments.csv (every repeat), events.csv (marker edges), trace_1khz.csv.gz (10 ms means).
