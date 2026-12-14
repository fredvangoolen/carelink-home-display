# Core Ink firmware (POWER_MARKERS), 2026-12-11T20:51:01, 3.70 V

Captured for the planned time: yes. Repo commit 2b03ad3. PPK2 /dev/ttyACM1.

Figures are means over the repeats; the range (max - min) in brackets where n > 1.
Charge in µC (1 mAh = 3.6 C); energy = charge x 3.70 V.

| id | step | n | duration | average | median | peak (1 ms) | charge | energy |
|---|---|---|---|---|---|---|---|---|
| 22 | fw: boot, to M5.begin() | 12 | 0.060 s | 63.294 mA | 62.682 mA | 84.5 mA | 3804 µC (±2566) | 14.08 mJ |
| 23 | fw: M5.begin() with panel clear | 12 | 1.338 s | 39.776 mA | 37.780 mA | 59.4 mA | 53229 µC (±35635) | 196.95 mJ |
| 24 | fw: WiFi join | 12 | 1.139 s | 63.109 mA | 32.996 mA | 187.1 mA | 71326 µC (±52251) | 263.91 mJ |
| 25 | fw: fetch (nohistory, trend12h), radio off | 12 | 0.790 s | 103.639 mA | 88.088 mA | 170.4 mA | 47347 µC (±45787) | 175.19 mJ |
| 26 | fw: scheduled draw, to the end of the refresh | 12 | 0.551 s | 34.544 mA | 32.501 mA | 63.3 mA | 19033 µC (±12715) | 70.42 mJ |
| 27 | fw: arm wake sources, panel power save | 12 | 0.003 s | 51.480 mA | 58.491 mA | 58.5 mA | 156 µC (±106) | 0.58 mJ |
| 28 | fw: deep sleep (+ next ROM boot) | 11 | 296.548 s | 1.139 mA | 1.136 mA | 41.6 mA | 337826 µC (±201753) | - |
| 40 | fw: whole wake (sleep end to sleep start) | 10 | 4.322 s | 57.056 mA | - | - | 235813 µC (±163100) | 872.51 mJ |
| 41 | fw: whole cycle (sleep start to sleep start) | 10 | 300.849 s | 1.883 mA | - | - | 566289 µC (±364853) | 2095.27 mJ |

**Per day** from 10 whole cycles (301 s each on average): 45.2 mAh, 8.6 days on 390 mAh. Toggle sessions not included.

Raw: segments.csv (every repeat), events.csv (marker edges), trace_1khz.csv.gz (10 ms means).
