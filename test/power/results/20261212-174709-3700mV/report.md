# Core Ink firmware (POWER_MARKERS), 2026-12-12T17:47:09, 3.70 V

Captured for the planned time: yes. Repo commit 2b03ad3. PPK2 /dev/serial/by-id/usb-Nordic_Semiconductor_PPK2_D4E74A676BE9-if01.

Figures are means over the repeats; the range (max - min) in brackets where n > 1.
Charge in µC (1 mAh = 3.6 C); energy = charge x 3.70 V.

| id | step | n | duration | average | median | peak (1 ms) | charge | energy |
|---|---|---|---|---|---|---|---|---|
| 21 | board off, RTC alarm on | 1 | 0.051 s | 68.581 mA | 68.334 mA | 83.2 mA | 3511 µC | - |
| 22 | fw: boot, to M5.begin() | 11 | 0.062 s | 62.627 mA | 65.079 mA | 84.0 mA | 3905 µC (±24) | 14.45 mJ |
| 23 | fw: M5.begin() with panel clear | 12 | 1.343 s | 33.780 mA | 33.574 mA | 37.5 mA | 45355 µC (±612) | 167.81 mJ |
| 24 | fw: WiFi join | 12 | 1.191 s | 59.934 mA | 33.885 mA | 168.4 mA | 71460 µC (±12247) | 264.40 mJ |
| 25 | fw: fetch (nohistory, trend12h), radio off | 12 | 1.377 s | 75.396 mA | 57.561 mA | 211.6 mA | 95257 µC (±42049) | 352.45 mJ |
| 26 | fw: scheduled draw, to the end of the refresh | 12 | 0.625 s | 33.532 mA | 32.737 mA | 38.1 mA | 20966 µC (±104) | 77.57 mJ |
| 27 | fw: arm wake sources, panel power save | 12 | 0.003 s | 37.033 mA | 36.632 mA | 36.6 mA | 118 µC (±3) | 0.44 mJ |
| 28 | fw: deep sleep (+ next ROM boot) | 11 | 296.998 s | 1.381 mA | 1.377 mA | 41.2 mA | 410253 µC (±419) | - |
| 40 | fw: whole wake (sleep end to sleep start) | 10 | 5.018 s | 50.132 mA | - | - | 250989 µC (±38899) | 928.66 mJ |
| 41 | fw: whole cycle (sleep start to sleep start) | 10 | 302.035 s | 2.189 mA | - | - | 661258 µC (±38847) | 2446.65 mJ |

**Per day** from 10 whole cycles (302 s each on average): 52.5 mAh, 7.4 days on 390 mAh. Toggle sessions not included.

Raw: segments.csv (every repeat), events.csv (marker edges), trace_1khz.csv.gz (10 ms means).
