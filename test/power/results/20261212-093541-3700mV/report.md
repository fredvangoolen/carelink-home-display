# Core Ink firmware (POWER_MARKERS), 2026-12-12T09:35:41, 3.70 V

Captured for the planned time: yes. Repo commit 2b03ad3. PPK2 /dev/serial/by-id/usb-Nordic_Semiconductor_PPK2_D4E74A676BE9-if01.

Figures are means over the repeats; the range (max - min) in brackets where n > 1.
Charge in µC (1 mAh = 3.6 C); energy = charge x 3.70 V.

| id | step | n | duration | average | median | peak (1 ms) | charge | energy |
|---|---|---|---|---|---|---|---|---|
| 21 | board off, RTC alarm on | 1 | 0.049 s | 71.060 mA | 77.497 mA | 83.8 mA | 3510 µC | - |
| 22 | fw: boot, to M5.begin() | 11 | 0.061 s | 66.740 mA | 65.961 mA | 84.5 mA | 4047 µC (±31) | 14.97 mJ |
| 23 | fw: M5.begin() with panel clear | 12 | 2.535 s | 48.771 mA | 48.154 mA | 63.1 mA | 123631 µC (±1114) | 457.43 mJ |
| 24 | fw: WiFi join | 12 | 1.307 s | 77.927 mA | 57.458 mA | 183.2 mA | 105563 µC (±70911) | 390.58 mJ |
| 25 | fw: fetch (nohistory, trend12h), radio off | 12 | 0.800 s | 121.954 mA | 108.324 mA | 221.0 mA | 65527 µC (±51051) | 242.45 mJ |
| 26 | fw: scheduled draw, to the end of the refresh | 12 | 0.838 s | 45.464 mA | 43.404 mA | 67.6 mA | 38590 µC (±16265) | 142.78 mJ |
| 27 | fw: arm wake sources, panel power save | 12 | 0.003 s | 55.268 mA | 60.772 mA | 60.8 mA | 168 µC (±9) | 0.62 mJ |
| 28 | fw: deep sleep (+ next ROM boot) | 11 | 295.893 s | 1.381 mA | 1.377 mA | 45.8 mA | 408730 µC (±1195) | - |
| 40 | fw: whole wake (sleep end to sleep start) | 10 | 6.091 s | 61.036 mA | - | - | 372042 µC (±76217) | 1376.55 mJ |
| 41 | fw: whole cycle (sleep start to sleep start) | 10 | 301.962 s | 2.586 mA | - | - | 780804 µC (±75914) | 2888.97 mJ |

**Per day** from 10 whole cycles (302 s each on average): 62.1 mAh, 6.3 days on 390 mAh. Toggle sessions not included.

Raw: segments.csv (every repeat), events.csv (marker edges), trace_1khz.csv.gz (10 ms means).
