# Core Ink firmware (POWER_MARKERS), 2026-12-10T19:50:14, 3.70 V

Captured for the planned time: yes. Repo commit e7adea7-dirty. PPK2 /dev/ttyACM0.

Figures are means over the repeats; the range (max - min) in brackets where n > 1.
Charge in µC (1 mAh = 3.6 C); energy = charge x 3.70 V.

| id | step | n | duration | average | median | peak (1 ms) | charge | energy |
|---|---|---|---|---|---|---|---|---|
| 22 | fw: boot, to M5.begin() | 12 | 0.059 s | 68.485 mA | 67.770 mA | 85.1 mA | 4027 µC (±194) | 14.90 mJ |
| 23 | fw: M5.begin() with panel clear | 12 | 7.059 s | 48.993 mA | 48.177 mA | 67.2 mA | 345846 µC (±4796) | 1279.63 mJ |
| 24 | fw: WiFi join | 12 | 1.144 s | 71.230 mA | 41.215 mA | 185.4 mA | 81584 µC (±10936) | 301.86 mJ |
| 25 | fw: fetch (nohistory, trend12h), radio off | 12 | 1.896 s | 143.272 mA | 146.290 mA | 169.9 mA | 151917 µC (±761312) | 562.09 mJ |
| 26 | fw: scheduled draw, to the end of the refresh | 12 | 2.691 s | 49.790 mA | 49.144 mA | 71.2 mA | 134040 µC (±19222) | 495.95 mJ |
| 27 | fw: arm wake sources, panel power save | 12 | 0.149 s | 55.782 mA | 55.899 mA | 62.8 mA | 8291 µC (±350) | 30.68 mJ |
| 28 | fw: deep sleep (+ next ROM boot) | 11 | 294.103 s | 1.386 mA | 1.382 mA | 52.0 mA | 407630 µC (±847) | - |
| 40 | fw: whole wake (sleep end to sleep start) | 10 | 13.801 s | 54.775 mA | - | - | 779922 µC (±751021) | 2885.71 mJ |
| 41 | fw: whole cycle (sleep start to sleep start) | 10 | 307.871 s | 3.831 mA | - | - | 1187483 µC (±751027) | 4393.69 mJ |

**Per day** from 10 whole cycles (308 s each on average): 92.6 mAh, 4.2 days on 390 mAh. Toggle sessions not included.

Raw: segments.csv (every repeat), events.csv (marker edges), trace_1khz.csv.gz (10 ms means).
