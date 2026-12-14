# Core Ink firmware (POWER_MARKERS), 2026-12-13T22:49:29, 3.70 V

Captured for the planned time: yes. Repo commit 020bc57. PPK2 /dev/serial/by-id/usb-Nordic_Semiconductor_PPK2_D4E74A676BE9-if01.

Figures are means over the repeats; the range (max - min) in brackets where n > 1.
Charge in µC (1 mAh = 3.6 C); energy = charge x 3.70 V.

| id | step | n | duration | average | median | peak (1 ms) | charge | energy |
|---|---|---|---|---|---|---|---|---|
| 22 | fw: boot, to M5.begin() | 12 | 0.060 s | 65.255 mA | 65.270 mA | 83.7 mA | 3893 µC (±267) | 14.40 mJ |
| 23 | fw: M5.begin() with panel clear | 12 | 1.338 s | 45.901 mA | 44.187 mA | 59.6 mA | 61434 µC (±759) | 227.30 mJ |
| 24 | fw: WiFi join | 12 | 1.145 s | 68.391 mA | 41.511 mA | 183.7 mA | 78412 µC (±13330) | 290.12 mJ |
| 25 | fw: fetch (nohistory, trend12h), radio off | 12 | 0.337 s | 138.055 mA | 134.030 mA | 182.4 mA | 37266 µC (±37308) | 137.88 mJ |
| 26 | fw: scheduled draw, to the end of the refresh | 12 | 0.551 s | 42.350 mA | 40.813 mA | 65.6 mA | 23334 µC (±159) | 86.34 mJ |
| 27 | fw: arm wake sources, panel power save | 12 | 0.003 s | 52.202 mA | 59.643 mA | 59.6 mA | 158 µC (±5) | 0.59 mJ |
| 28 | fw: deep sleep (+ next ROM boot) | 11 | 296.463 s | 1.380 mA | 1.375 mA | 46.5 mA | 409032 µC (±622) | - |
| 40 | fw: whole wake (sleep end to sleep start) | 10 | 3.753 s | 59.100 mA | - | - | 221836 µC (±7830) | 820.79 mJ |
| 41 | fw: whole cycle (sleep start to sleep start) | 10 | 300.194 s | 2.101 mA | - | - | 630834 µC (±8158) | 2334.09 mJ |

**Per day** from 10 whole cycles (300 s each on average): 50.4 mAh, 7.7 days on 390 mAh. Toggle sessions not included.

Raw: segments.csv (every repeat), events.csv (marker edges), trace_1khz.csv.gz (10 ms means).
