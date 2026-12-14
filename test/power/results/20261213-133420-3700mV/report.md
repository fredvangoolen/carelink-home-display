# Core Ink firmware (POWER_MARKERS), 2026-12-13T13:34:20, 3.70 V

Captured for the planned time: yes. Repo commit 020bc57. PPK2 /dev/serial/by-id/usb-Nordic_Semiconductor_PPK2_D4E74A676BE9-if01.

Figures are means over the repeats; the range (max - min) in brackets where n > 1.
Charge in µC (1 mAh = 3.6 C); energy = charge x 3.70 V.

| id | step | n | duration | average | median | peak (1 ms) | charge | energy |
|---|---|---|---|---|---|---|---|---|
| 21 | board off, RTC alarm on | 1 | 0.050 s | 100.175 mA | 112.813 mA | 120.4 mA | 5028 µC | - |
| 22 | fw: boot, to M5.begin() | 11 | 0.060 s | 87.830 mA | 88.950 mA | 122.3 mA | 5285 µC (±70) | 19.56 mJ |
| 23 | fw: M5.begin() with panel clear | 12 | 1.469 s | 11.918 mA | 3.349 mA | 66.8 mA | 17506 µC (±89) | 64.77 mJ |
| 24 | fw: WiFi join | 12 | 1.153 s | 94.158 mA | 41.402 mA | 318.0 mA | 108806 µC (±18511) | 402.58 mJ |
| 25 | fw: fetch (nohistory, trend12h), radio off | 12 | 1.074 s | 141.709 mA | 109.984 mA | 350.5 mA | 105136 µC (±62974) | 389.00 mJ |
| 26 | fw: scheduled draw, to the end of the refresh | 12 | 1.021 s | 25.473 mA | 40.003 mA | 91.1 mA | 26009 µC (±333) | 96.23 mJ |
| 27 | fw: arm wake sources, panel power save | 12 | 0.007 s | 71.496 mA | 79.101 mA | 79.1 mA | 465 µC (±21) | 1.72 mJ |
| 28 | fw: deep sleep (+ next ROM boot) | 11 | 295.731 s | 1.354 mA | 1.349 mA | 50.7 mA | 400387 µC (±371) | - |
| 40 | fw: whole wake (sleep end to sleep start) | 10 | 5.432 s | 56.831 mA | - | - | 308443 µC (±53850) | 1141.24 mJ |
| 41 | fw: whole cycle (sleep start to sleep start) | 10 | 301.142 s | 2.353 mA | - | - | 708813 µC (±53826) | 2622.61 mJ |

**Per day** from 10 whole cycles (301 s each on average): 56.5 mAh, 6.9 days on 390 mAh. Toggle sessions not included.

Raw: segments.csv (every repeat), events.csv (marker edges), trace_1khz.csv.gz (10 ms means).
