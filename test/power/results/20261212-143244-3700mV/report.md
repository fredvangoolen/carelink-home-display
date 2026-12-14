# Core Ink firmware (POWER_MARKERS), 2026-12-12T14:32:44, 3.70 V

Captured for the planned time: yes. Repo commit 2b03ad3. PPK2 /dev/serial/by-id/usb-Nordic_Semiconductor_PPK2_D4E74A676BE9-if01.

Figures are means over the repeats; the range (max - min) in brackets where n > 1.
Charge in µC (1 mAh = 3.6 C); energy = charge x 3.70 V.

| id | step | n | duration | average | median | peak (1 ms) | charge | energy |
|---|---|---|---|---|---|---|---|---|
| 22 | fw: boot, to M5.begin() | 12 | 0.062 s | 65.300 mA | 66.584 mA | 86.8 mA | 4030 µC (±30) | 14.91 mJ |
| 23 | fw: M5.begin() with panel clear | 12 | 1.343 s | 34.867 mA | 34.699 mA | 39.0 mA | 46818 µC (±109) | 173.23 mJ |
| 24 | fw: WiFi join | 12 | 1.199 s | 67.753 mA | 44.275 mA | 160.7 mA | 81449 µC (±34847) | 301.36 mJ |
| 25 | fw: fetch (nohistory, trend12h), radio off | 12 | 1.032 s | 93.752 mA | 90.561 mA | 210.3 mA | 86850 µC (±68270) | 321.34 mJ |
| 26 | fw: scheduled draw, to the end of the refresh | 12 | 0.625 s | 34.590 mA | 33.957 mA | 38.4 mA | 21619 µC (±58) | 79.99 mJ |
| 27 | fw: arm wake sources, panel power save | 12 | 0.003 s | 37.133 mA | 37.156 mA | 37.2 mA | 118 µC (±2) | 0.44 mJ |
| 28 | fw: deep sleep (+ next ROM boot) | 11 | 296.949 s | 1.414 mA | 1.410 mA | 44.4 mA | 419913 µC (±470) | - |
| 40 | fw: whole wake (sleep end to sleep start) | 10 | 4.859 s | 55.429 mA | - | - | 269282 µC (±76660) | 996.34 mJ |
| 41 | fw: whole cycle (sleep start to sleep start) | 10 | 301.827 s | 2.283 mA | - | - | 689204 µC (±76576) | 2550.06 mJ |

**Per day** from 10 whole cycles (302 s each on average): 54.8 mAh, 7.1 days on 390 mAh. Toggle sessions not included.

Raw: segments.csv (every repeat), events.csv (marker edges), trace_1khz.csv.gz (10 ms means).
