# Core Ink firmware (POWER_MARKERS), 2026-12-09T21:50:37, 3.70 V

Captured for the planned time: yes. Repo commit e7adea7. PPK2 /dev/ttyACM0.

Figures are means over the repeats; the range (max - min) in brackets where n > 1.
Charge in µC (1 mAh = 3.6 C); energy = charge x 3.70 V.

| id | step | n | duration | average | median | peak (1 ms) | charge | energy |
|---|---|---|---|---|---|---|---|---|
| 22 | fw: boot, to M5.begin() | 12 | 0.059 s | 68.439 mA | 68.406 mA | 85.2 mA | 4023 µC (±284) | 14.89 mJ |
| 23 | fw: M5.begin() with panel clear | 12 | 7.058 s | 49.558 mA | 48.750 mA | 66.5 mA | 349777 µC (±4299) | 1294.17 mJ |
| 24 | fw: WiFi join | 12 | 1.136 s | 68.583 mA | 41.937 mA | 184.0 mA | 77966 µC (±7162) | 288.47 mJ |
| 25 | fw: fetch (nohistory, trend12h), radio off | 12 | 0.169 s | 149.683 mA | 154.581 mA | 170.1 mA | 25227 µC (±2260) | 93.34 mJ |
| 26 | fw: scheduled draw, to the end of the refresh | 12 | 2.750 s | 50.335 mA | 49.766 mA | 71.2 mA | 138407 µC (±2549) | 512.11 mJ |
| 27 | fw: arm wake sources, panel power save | 12 | 0.148 s | 55.786 mA | 56.002 mA | 61.4 mA | 8268 µC (±316) | 30.59 mJ |
| 28 | fw: deep sleep (+ next ROM boot) | 11 | 294.081 s | 1.385 mA | 1.381 mA | 46.8 mA | 407324 µC (±802) | - |
| 40 | fw: whole wake (sleep end to sleep start) | 10 | 11.789 s | 53.680 mA | - | - | 632860 µC (±6923) | 2341.58 mJ |
| 41 | fw: whole cycle (sleep start to sleep start) | 10 | 305.835 s | 3.401 mA | - | - | 1040114 µC (±7348) | 3848.42 mJ |

**Per day** from 10 whole cycles (306 s each on average): 81.6 mAh, 4.8 days on 390 mAh. Toggle sessions not included.

Raw: segments.csv (every repeat), events.csv (marker edges), trace_1khz.csv.gz (10 ms means).
