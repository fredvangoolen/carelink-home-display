# Core Ink firmware (POWER_MARKERS), 2026-12-13T20:16:45, 3.70 V

Captured for the planned time: yes. Repo commit 020bc57. PPK2 /dev/serial/by-id/usb-Nordic_Semiconductor_PPK2_D4E74A676BE9-if01.

Figures are means over the repeats; the range (max - min) in brackets where n > 1.
Charge in µC (1 mAh = 3.6 C); energy = charge x 3.70 V.

| id | step | n | duration | average | median | peak (1 ms) | charge | energy |
|---|---|---|---|---|---|---|---|---|
| 22 | fw: boot, to M5.begin() | 12 | 0.060 s | 88.675 mA | 88.165 mA | 121.5 mA | 5293 µC (±253) | 19.58 mJ |
| 23 | fw: M5.begin() with panel clear | 12 | 1.468 s | 11.947 mA | 3.472 mA | 72.7 mA | 17543 µC (±146) | 64.91 mJ |
| 24 | fw: WiFi join | 12 | 1.323 s | 101.113 mA | 67.191 mA | 318.1 mA | 141205 µC (±109221) | 522.46 mJ |
| 25 | fw: fetch (nohistory, trend12h), radio off | 12 | 0.595 s | 179.401 mA | 143.868 mA | 353.1 mA | 74244 µC (±35934) | 274.70 mJ |
| 26 | fw: scheduled draw, to the end of the refresh | 12 | 1.020 s | 25.299 mA | 39.692 mA | 90.4 mA | 25815 µC (±325) | 95.52 mJ |
| 27 | fw: arm wake sources, panel power save | 12 | 0.007 s | 71.004 mA | 79.302 mA | 79.3 mA | 462 µC (±22) | 1.71 mJ |
| 28 | fw: deep sleep (+ next ROM boot) | 11 | 295.740 s | 1.419 mA | 1.414 mA | 53.7 mA | 419601 µC (±644) | - |
| 40 | fw: whole wake (sleep end to sleep start) | 10 | 4.782 s | 58.162 mA | - | - | 281755 µC (±132050) | 1042.50 mJ |
| 41 | fw: whole cycle (sleep start to sleep start) | 10 | 300.541 s | 2.333 mA | - | - | 701376 µC (±131799) | 2595.09 mJ |

**Per day** from 10 whole cycles (301 s each on average): 56.0 mAh, 7.0 days on 390 mAh. Toggle sessions not included.

Raw: segments.csv (every repeat), events.csv (marker edges), trace_1khz.csv.gz (10 ms means).
