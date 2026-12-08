# Core Ink power probe, 2026-12-08T19:24:59, 3.70 V

Probe sequence complete: yes. Repo commit 30f124f-dirty. PPK2 /dev/ttyACM0.

Figures are means over the repeats; the range (max - min) in brackets where n > 1.
Charge in µC (1 mAh = 3.6 C); energy = charge x 3.70 V.

| id | step | n | duration | average | median | peak (1 ms) | charge | energy |
|---|---|---|---|---|---|---|---|---|
| 1 | deep sleep, timer only | 1 | 29.771 s | 1.370 mA | 1.304 mA | 65.4 mA | 40790 µC | - |
| 2 | deep sleep, + ext1 (down) | 1 | 29.837 s | 1.360 mA | 1.292 mA | 67.2 mA | 40590 µC | - |
| 3 | deep sleep, + ULP 50 ms (production) | 1 | 29.816 s | 1.364 mA | 1.299 mA | 66.0 mA | 40658 µC | - |
| 4 | deep sleep, + ULP 100 ms | 1 | 29.842 s | 1.362 mA | 1.297 mA | 58.7 mA | 40640 µC | - |
| 5 | deep sleep, + ULP 20 ms | 1 | 29.828 s | 1.366 mA | 1.301 mA | 58.8 mA | 40743 µC | - |
| 6 | wake from deep sleep (2 s sleeps) | 10 | 2.036 s | 1.993 mA | 1.313 mA | 64.2 mA | wake: 1384 µC (±24) | 5.12 mJ |
| 7 | CPU idle (delay) 240 MHz | 1 | 5.000 s | 39.802 mA | 39.803 mA | 43.8 mA | 199019 µC | - |
| 8 | CPU busy 240 MHz | 1 | 5.000 s | 46.492 mA | 46.408 mA | 62.7 mA | 232461 µC | - |
| 9 | CPU idle (delay) 80 MHz | 1 | 5.000 s | 30.827 mA | 30.845 mA | 32.6 mA | 154149 µC | - |
| 10 | CPU busy 80 MHz | 1 | 5.000 s | 36.613 mA | 36.613 mA | 39.1 mA | 183068 µC | - |
| 11 | light sleep, timer | 1 | 4.977 s | 2.895 mA | 2.901 mA | 66.6 mA | 14411 µC | - |
| 12 | M5.begin + panel clear | 1 | 7.060 s | 43.014 mA | 42.028 mA | 81.3 mA | 303662 µC | 1123.55 mJ |
| 13 | panel draw, quality | 3 | 2.906 s | 43.127 mA | 42.213 mA | 73.7 mA | 125388 µC (±44451) | 463.94 mJ |
| 14 | panel draw, fast | 3 | 0.405 s | 41.018 mA | 40.381 mA | 68.9 mA | 16650 µC (±8809) | 61.61 mJ |
| 15 | WiFi join, scan + DHCP | 3 | 1.080 s | 65.543 mA | 40.627 mA | 283.9 mA | 70811 µC (±2965) | 262.00 mJ |
| 16 | WiFi join, cached channel/BSSID + DHCP | 3 | 1.084 s | 67.443 mA | 40.696 mA | 294.1 mA | 73115 µC (±3236) | 270.53 mJ |
| 17 | WiFi joined, idle, modem sleep (default) | 1 | 5.000 s | 50.518 mA | 40.196 mA | 162.9 mA | 252591 µC | - |
| 18 | WiFi joined, idle, no power save | 1 | 5.000 s | 130.240 mA | 130.086 mA | 170.5 mA | 651204 µC | - |
| 19 | GET /carelink/nohistory | 3 | 0.086 s | 153.519 mA | 152.450 mA | 224.0 mA | 13140 µC (±331) | 48.62 mJ |
| 20 | GET /carelink/trend12h | 3 | 0.058 s | 142.132 mA | 134.072 mA | 232.9 mA | 8236 µC (±390) | 30.47 mJ |
| 21 | board off (between rail drop and RTC power-on) | 1 | 27.068 s | 0.001 mA | 0.001 mA | 0.0 mA | - | - |
| 21 | board off, RTC alarm on | 1 | 2.148 s | 42.234 mA | 41.782 mA | 65.3 mA | 90706 µC | - |

Raw: segments.csv (every repeat), events.csv (marker edges), trace_1khz.csv.gz (1 ms means).
