# Core Ink firmware (POWER_MARKERS), 2026-12-13T10:18:58, 3.70 V

Captured for the planned time: yes. Repo commit 2b03ad3. PPK2 /dev/serial/by-id/usb-Nordic_Semiconductor_PPK2_D4E74A676BE9-if01.

Figures are means over the repeats; the range (max - min) in brackets where n > 1.
Charge in µC (1 mAh = 3.6 C); energy = charge x 3.70 V.

| id | step | n | duration | average | median | peak (1 ms) | charge | energy |
|---|---|---|---|---|---|---|---|---|
| 22 | fw: boot, to M5.begin() | 12 | 0.059 s | 66.480 mA | 65.572 mA | 84.6 mA | 3937 µC (±250) | 14.57 mJ |
| 23 | fw: M5.begin() with panel clear | 12 | 1.469 s | 12.247 mA | 3.462 mA | 55.0 mA | 17989 µC (±123) | 66.56 mJ |
| 24 | fw: WiFi join | 12 | 1.135 s | 78.354 mA | 53.215 mA | 186.7 mA | 88992 µC (±36318) | 329.27 mJ |
| 25 | fw: fetch (nohistory, trend12h), radio off | 12 | 0.661 s | 118.662 mA | 105.570 mA | 201.5 mA | 57946 µC (±47943) | 214.40 mJ |
| 26 | fw: scheduled draw, to the end of the refresh | 12 | 1.021 s | 25.488 mA | 41.743 mA | 66.4 mA | 26011 µC (±334) | 96.24 mJ |
| 27 | fw: arm wake sources, panel power save | 12 | 0.007 s | 55.857 mA | 59.787 mA | 59.8 mA | 363 µC (±14) | 1.34 mJ |
| 28 | fw: deep sleep (+ next ROM boot) | 11 | 295.824 s | 1.381 mA | 1.376 mA | 47.5 mA | 408539 µC (±694) | - |
| 40 | fw: whole wake (sleep end to sleep start) | 10 | 4.743 s | 46.840 mA | - | - | 221925 µC (±39713) | 821.12 mJ |
| 41 | fw: whole cycle (sleep start to sleep start) | 10 | 300.575 s | 2.098 mA | - | - | 630471 µC (±39154) | 2332.74 mJ |

**Per day** from 10 whole cycles (301 s each on average): 50.3 mAh, 7.7 days on 390 mAh. Toggle sessions not included.

Raw: segments.csv (every repeat), events.csv (marker edges), trace_1khz.csv.gz (10 ms means).
