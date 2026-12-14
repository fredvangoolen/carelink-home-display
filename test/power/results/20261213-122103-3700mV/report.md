# Core Ink firmware (POWER_MARKERS), 2026-12-13T12:21:03, 3.70 V

Captured for the planned time: yes. Repo commit 020bc57. PPK2 /dev/serial/by-id/usb-Nordic_Semiconductor_PPK2_D4E74A676BE9-if01.

Figures are means over the repeats; the range (max - min) in brackets where n > 1.
Charge in µC (1 mAh = 3.6 C); energy = charge x 3.70 V.

| id | step | n | duration | average | median | peak (1 ms) | charge | energy |
|---|---|---|---|---|---|---|---|---|
| 22 | fw: boot, to M5.begin() | 12 | 0.060 s | 66.072 mA | 66.252 mA | 84.5 mA | 3956 µC (±267) | 14.64 mJ |
| 23 | fw: M5.begin() with panel clear | 12 | 1.468 s | 12.099 mA | 3.442 mA | 54.9 mA | 17764 µC (±198) | 65.73 mJ |
| 24 | fw: WiFi join | 12 | 1.145 s | 79.590 mA | 57.475 mA | 185.3 mA | 91646 µC (±40506) | 339.09 mJ |
| 25 | fw: fetch (nohistory, trend12h), radio off | 12 | 1.167 s | 98.490 mA | 84.527 mA | 231.6 mA | 104471 µC (±107977) | 386.54 mJ |
| 26 | fw: scheduled draw, to the end of the refresh | 12 | 1.021 s | 25.169 mA | 41.090 mA | 66.2 mA | 25690 µC (±561) | 95.05 mJ |
| 27 | fw: arm wake sources, panel power save | 12 | 0.007 s | 55.340 mA | 59.322 mA | 59.3 mA | 360 µC (±8) | 1.33 mJ |
| 28 | fw: deep sleep (+ next ROM boot) | 11 | 295.699 s | 1.382 mA | 1.377 mA | 44.7 mA | 408589 µC (±420) | - |
| 40 | fw: whole wake (sleep end to sleep start) | 10 | 5.448 s | 49.949 mA | - | - | 275006 µC (±137546) | 1017.52 mJ |
| 41 | fw: whole cycle (sleep start to sleep start) | 10 | 301.138 s | 2.270 mA | - | - | 683585 µC (±137504) | 2529.26 mJ |

**Per day** from 10 whole cycles (301 s each on average): 54.5 mAh, 7.2 days on 390 mAh. Toggle sessions not included.

Raw: segments.csv (every repeat), events.csv (marker edges), trace_1khz.csv.gz (10 ms means).
