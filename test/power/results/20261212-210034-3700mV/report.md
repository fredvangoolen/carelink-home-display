# Core Ink firmware (POWER_MARKERS), 2026-12-12T21:00:34, 3.70 V

Captured for the planned time: yes. Repo commit 2b03ad3. PPK2 /dev/serial/by-id/usb-Nordic_Semiconductor_PPK2_D4E74A676BE9-if01.

Figures are means over the repeats; the range (max - min) in brackets where n > 1.
Charge in µC (1 mAh = 3.6 C); energy = charge x 3.70 V.

| id | step | n | duration | average | median | peak (1 ms) | charge | energy |
|---|---|---|---|---|---|---|---|---|
| 21 | board off, RTC alarm on | 1 | 0.051 s | 68.290 mA | 72.569 mA | 83.6 mA | 3473 µC | - |
| 22 | fw: boot, to M5.begin() | 11 | 0.062 s | 62.447 mA | 62.968 mA | 83.7 mA | 3893 µC (±31) | 14.40 mJ |
| 23 | fw: M5.begin() with panel clear | 12 | 1.343 s | 33.811 mA | 33.612 mA | 37.6 mA | 45398 µC (±429) | 167.97 mJ |
| 24 | fw: WiFi join | 12 | 1.284 s | 66.784 mA | 48.515 mA | 165.0 mA | 87373 µC (±60847) | 323.28 mJ |
| 25 | fw: fetch (nohistory, trend12h), radio off | 12 | 1.855 s | 71.276 mA | 49.984 mA | 201.3 mA | 130580 µC (±158742) | 483.15 mJ |
| 26 | fw: scheduled draw, to the end of the refresh | 12 | 0.625 s | 33.478 mA | 32.733 mA | 37.7 mA | 20916 µC (±62) | 77.39 mJ |
| 27 | fw: arm wake sources, panel power save | 12 | 0.003 s | 36.999 mA | 36.905 mA | 36.9 mA | 117 µC (±5) | 0.43 mJ |
| 28 | fw: deep sleep (+ next ROM boot) | 11 | 296.897 s | 1.381 mA | 1.376 mA | 41.8 mA | 409955 µC (±661) | - |
| 40 | fw: whole wake (sleep end to sleep start) | 10 | 5.705 s | 54.311 mA | - | - | 313357 µC (±160117) | 1159.42 mJ |
| 41 | fw: whole cycle (sleep start to sleep start) | 10 | 302.613 s | 2.390 mA | - | - | 723322 µC (±160209) | 2676.29 mJ |

**Per day** from 10 whole cycles (303 s each on average): 57.4 mAh, 6.8 days on 390 mAh. Toggle sessions not included.

Raw: segments.csv (every repeat), events.csv (marker edges), trace_1khz.csv.gz (10 ms means).
