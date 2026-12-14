# Core Ink firmware (POWER_MARKERS), 2026-12-13T08:53:20, 3.70 V

Captured for the planned time: yes. Repo commit 2b03ad3. PPK2 /dev/serial/by-id/usb-Nordic_Semiconductor_PPK2_D4E74A676BE9-if01.

Figures are means over the repeats; the range (max - min) in brackets where n > 1.
Charge in µC (1 mAh = 3.6 C); energy = charge x 3.70 V.

| id | step | n | duration | average | median | peak (1 ms) | charge | energy |
|---|---|---|---|---|---|---|---|---|
| 22 | fw: boot, to M5.begin() | 12 | 0.060 s | 95.714 mA | 99.540 mA | 128.2 mA | 5737 µC (±319) | 21.23 mJ |
| 23 | fw: M5.begin() with panel clear | 12 | 2.664 s | 8.891 mA | 3.581 mA | 77.6 mA | 23684 µC (±177) | 87.63 mJ |
| 24 | fw: WiFi join | 12 | 1.136 s | 106.783 mA | 58.268 mA | 327.5 mA | 121315 µC (±66670) | 448.86 mJ |
| 25 | fw: fetch (nohistory, trend12h), radio off | 12 | 1.085 s | 168.082 mA | 130.527 mA | 445.7 mA | 144157 µC (±187203) | 533.38 mJ |
| 26 | fw: scheduled draw, to the end of the refresh | 12 | 1.021 s | 27.628 mA | 43.453 mA | 98.0 mA | 28214 µC (±248) | 104.39 mJ |
| 27 | fw: arm wake sources, panel power save | 12 | 0.007 s | 77.726 mA | 85.356 mA | 85.4 mA | 505 µC (±40) | 1.87 mJ |
| 28 | fw: deep sleep (+ next ROM boot) | 11 | 295.727 s | 1.514 mA | 1.509 mA | 51.7 mA | 447742 µC (±776) | - |
| 40 | fw: whole wake (sleep end to sleep start) | 10 | 6.594 s | 56.544 mA | - | - | 377897 µC (±254511) | 1398.22 mJ |
| 41 | fw: whole cycle (sleep start to sleep start) | 10 | 302.312 s | 2.730 mA | - | - | 825632 µC (±254705) | 3054.84 mJ |

**Per day** from 10 whole cycles (302 s each on average): 65.5 mAh, 6.0 days on 390 mAh. Toggle sessions not included.

Raw: segments.csv (every repeat), events.csv (marker edges), trace_1khz.csv.gz (10 ms means).
