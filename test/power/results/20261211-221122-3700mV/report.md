# Core Ink firmware (POWER_MARKERS), 2026-12-11T22:11:22, 3.70 V

Captured for the planned time: yes. Repo commit 2b03ad3. PPK2 /dev/serial/by-id/usb-Nordic_Semiconductor_PPK2_D4E74A676BE9-if01.

Figures are means over the repeats; the range (max - min) in brackets where n > 1.
Charge in µC (1 mAh = 3.6 C); energy = charge x 3.70 V.

| id | step | n | duration | average | median | peak (1 ms) | charge | energy |
|---|---|---|---|---|---|---|---|---|
| 22 | fw: boot, to M5.begin() | 12 | 0.060 s | 65.576 mA | 64.335 mA | 83.5 mA | 3924 µC (±272) | 14.52 mJ |
| 23 | fw: M5.begin() with panel clear | 12 | 1.337 s | 46.362 mA | 44.675 mA | 59.6 mA | 61998 µC (±1578) | 229.39 mJ |
| 24 | fw: WiFi join | 12 | 1.182 s | 74.810 mA | 49.211 mA | 183.4 mA | 88374 µC (±32244) | 326.98 mJ |
| 25 | fw: fetch (nohistory, trend12h), radio off | 12 | 0.985 s | 107.002 mA | 87.626 mA | 217.4 mA | 83342 µC (±53944) | 308.36 mJ |
| 26 | fw: scheduled draw, to the end of the refresh | 12 | 0.551 s | 43.146 mA | 41.705 mA | 65.0 mA | 23772 µC (±538) | 87.96 mJ |
| 27 | fw: arm wake sources, panel power save | 12 | 0.003 s | 53.464 mA | 58.606 mA | 58.6 mA | 162 µC (±7) | 0.60 mJ |
| 28 | fw: deep sleep (+ next ROM boot) | 11 | 296.419 s | 1.381 mA | 1.377 mA | 45.8 mA | 409416 µC (±616) | - |
| 40 | fw: whole wake (sleep end to sleep start) | 10 | 4.731 s | 63.237 mA | - | - | 298341 µC (±80963) | 1103.86 mJ |
| 41 | fw: whole cycle (sleep start to sleep start) | 10 | 301.165 s | 2.350 mA | - | - | 707789 µC (±81026) | 2618.82 mJ |

**Per day** from 10 whole cycles (301 s each on average): 56.4 mAh, 6.9 days on 390 mAh. Toggle sessions not included.

Raw: segments.csv (every repeat), events.csv (marker edges), trace_1khz.csv.gz (10 ms means).
