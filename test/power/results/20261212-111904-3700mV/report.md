# Core Ink firmware (POWER_MARKERS), 2026-12-12T11:19:04, 3.70 V

Captured for the planned time: yes. Repo commit 2b03ad3. PPK2 /dev/serial/by-id/usb-Nordic_Semiconductor_PPK2_D4E74A676BE9-if01.

Figures are means over the repeats; the range (max - min) in brackets where n > 1.
Charge in µC (1 mAh = 3.6 C); energy = charge x 3.70 V.

| id | step | n | duration | average | median | peak (1 ms) | charge | energy |
|---|---|---|---|---|---|---|---|---|
| 22 | fw: boot, to M5.begin() | 12 | 0.059 s | 66.112 mA | 65.156 mA | 83.8 mA | 3907 µC (±271) | 14.46 mJ |
| 23 | fw: M5.begin() with panel clear | 12 | 2.535 s | 47.932 mA | 47.174 mA | 61.6 mA | 121492 µC (±2554) | 449.52 mJ |
| 24 | fw: WiFi join | 12 | 1.220 s | 72.550 mA | 49.401 mA | 190.4 mA | 90574 µC (±66148) | 335.12 mJ |
| 25 | fw: fetch (nohistory, trend12h), radio off | 12 | 1.474 s | 81.245 mA | 61.708 mA | 236.7 mA | 103080 µC (±46269) | 381.40 mJ |
| 26 | fw: scheduled draw, to the end of the refresh | 12 | 0.625 s | 43.670 mA | 41.879 mA | 66.2 mA | 27479 µC (±14714) | 101.67 mJ |
| 27 | fw: arm wake sources, panel power save | 12 | 0.003 s | 53.494 mA | 58.569 mA | 58.6 mA | 162 µC (±8) | 0.60 mJ |
| 28 | fw: deep sleep (+ next ROM boot) | 11 | 296.216 s | 1.376 mA | 1.372 mA | 44.2 mA | 407532 µC (±947) | - |
| 40 | fw: whole wake (sleep end to sleep start) | 10 | 6.419 s | 59.019 mA | - | - | 378935 µC (±67908) | 1402.06 mJ |
| 41 | fw: whole cycle (sleep start to sleep start) | 10 | 302.628 s | 2.599 mA | - | - | 786469 µC (±67786) | 2909.93 mJ |

**Per day** from 10 whole cycles (303 s each on average): 62.4 mAh, 6.3 days on 390 mAh. Toggle sessions not included.

Raw: segments.csv (every repeat), events.csv (marker edges), trace_1khz.csv.gz (10 ms means).
