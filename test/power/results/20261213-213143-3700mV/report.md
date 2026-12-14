# Core Ink firmware (POWER_MARKERS), 2026-12-13T21:31:43, 3.70 V

Captured for the planned time: yes. Repo commit 020bc57. PPK2 /dev/serial/by-id/usb-Nordic_Semiconductor_PPK2_D4E74A676BE9-if01.

Figures are means over the repeats; the range (max - min) in brackets where n > 1.
Charge in µC (1 mAh = 3.6 C); energy = charge x 3.70 V.

| id | step | n | duration | average | median | peak (1 ms) | charge | energy |
|---|---|---|---|---|---|---|---|---|
| 22 | fw: boot, to M5.begin() | 13 | 0.060 s | 67.355 mA | 66.454 mA | 86.7 mA | 4051 µC (±76) | 14.99 mJ |
| 23 | fw: M5.begin() with panel clear | 13 | 1.338 s | 47.198 mA | 45.160 mA | 63.5 mA | 63155 µC (±306) | 233.67 mJ |
| 24 | fw: WiFi join | 12 | 1.306 s | 79.649 mA | 64.923 mA | 182.5 mA | 107831 µC (±75552) | 398.97 mJ |
| 25 | fw: fetch (nohistory, trend12h), radio off | 12 | 0.517 s | 125.566 mA | 119.295 mA | 180.2 mA | 48945 µC (±33664) | 181.10 mJ |
| 26 | fw: scheduled draw, to the end of the refresh | 12 | 0.551 s | 42.504 mA | 40.795 mA | 67.8 mA | 23419 µC (±99) | 86.65 mJ |
| 27 | fw: arm wake sources, panel power save | 13 | 0.003 s | 55.996 mA | 63.684 mA | 63.7 mA | 170 µC (±9) | 0.63 mJ |
| 28 | fw: deep sleep (+ next ROM boot) | 12 | 291.069 s | 1.415 mA | 1.410 mA | 45.9 mA | 411757 µC (±46296) | - |
| 40 | fw: whole wake (sleep end to sleep start) | 11 | 4.300 s | 65.185 mA | - | - | 281657 µC (±89003) | 1042.13 mJ |
| 41 | fw: whole cycle (sleep start to sleep start) | 11 | 294.884 s | 2.354 mA | - | - | 692715 µC (±105259) | 2563.04 mJ |

**Per day** from 11 whole cycles (295 s each on average): 56.4 mAh, 6.9 days on 390 mAh. Toggle sessions not included.

Raw: segments.csv (every repeat), events.csv (marker edges), trace_1khz.csv.gz (10 ms means).
