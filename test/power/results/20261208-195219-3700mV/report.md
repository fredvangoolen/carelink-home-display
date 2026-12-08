# Core Ink power probe, 2026-12-08T19:52:19, 3.70 V

Probe sequence complete: yes. Repo commit 30f124f-dirty. PPK2 /dev/ttyACM0.

Figures are means over the repeats; the range (max - min) in brackets where n > 1.
Charge in µC (1 mAh = 3.6 C); energy = charge x 3.70 V.

| id | step | n | duration | average | median | peak (1 ms) | charge | energy |
|---|---|---|---|---|---|---|---|---|
| 1 | deep sleep, timer only | 1 | 29.785 s | 1.366 mA | 1.295 mA | 60.1 mA | 40686 µC | - |
| 2 | deep sleep, + ext1 (down) | 1 | 29.830 s | 1.373 mA | 1.306 mA | 60.2 mA | 40951 µC | - |
| 3 | deep sleep, + ULP 50 ms (production) | 1 | 29.832 s | 1.364 mA | 1.293 mA | 62.7 mA | 40681 µC | - |
| 4 | deep sleep, + ULP 100 ms | 1 | 29.830 s | 1.363 mA | 1.295 mA | 62.0 mA | 40657 µC | - |
| 5 | deep sleep, + ULP 20 ms | 1 | 29.858 s | 1.367 mA | 1.298 mA | 63.0 mA | 40809 µC | - |
| 6 | wake from deep sleep (2 s sleeps) | 10 | 2.037 s | 1.994 mA | 1.315 mA | 63.3 mA | wake: 1383 µC (±27) | 5.12 mJ |
| 7 | CPU idle (delay) 240 MHz | 1 | 5.000 s | 39.963 mA | 39.952 mA | 64.1 mA | 199825 µC | - |
| 8 | CPU busy 240 MHz | 1 | 5.000 s | 47.050 mA | 46.901 mA | 75.0 mA | 235252 µC | - |
| 9 | CPU idle (delay) 80 MHz | 1 | 5.000 s | 30.820 mA | 30.829 mA | 33.9 mA | 154111 µC | - |
| 10 | CPU busy 80 MHz | 1 | 5.000 s | 36.568 mA | 36.575 mA | 45.2 mA | 182845 µC | - |
| 11 | light sleep, timer | 1 | 4.973 s | 2.899 mA | 2.888 mA | 29.6 mA | 14420 µC | - |
| 12 | M5.begin + panel clear | 1 | 7.062 s | 43.180 mA | 42.215 mA | 84.5 mA | 304920 µC | 1128.20 mJ |
| 13 | panel draw, quality | 3 | 2.906 s | 43.207 mA | 42.250 mA | 76.0 mA | 125638 µC (±44577) | 464.86 mJ |
| 14 | panel draw, fast | 3 | 0.405 s | 41.220 mA | 40.526 mA | 70.4 mA | 16710 µC (±8817) | 61.83 mJ |
| 15 | WiFi join, scan + DHCP | 3 | 1.079 s | 65.925 mA | 40.800 mA | 338.0 mA | 71106 µC (±1465) | 263.09 mJ |
| 16 | WiFi join, cached channel/BSSID + DHCP | 3 | 1.082 s | 68.847 mA | 40.879 mA | 307.2 mA | 74507 µC (±989) | 275.68 mJ |
| 17 | WiFi joined, idle, modem sleep (default) | 1 | 5.000 s | 51.796 mA | 40.406 mA | 161.1 mA | 258981 µC | - |
| 18 | WiFi joined, idle, no power save | 1 | 5.000 s | 130.373 mA | 130.245 mA | 166.4 mA | 651872 µC | - |
| 19 | GET /carelink/nohistory | 3 | 0.085 s | 153.754 mA | 152.497 mA | 230.7 mA | 13026 µC (±311) | 48.20 mJ |
| 20 | GET /carelink/trend12h | 3 | 0.039 s | 146.344 mA | 151.640 mA | 233.4 mA | 5658 µC (±84) | 20.94 mJ |
| 21 | board off (between rail drop and RTC power-on) | 1 | 27.059 s | 0.001 mA | 0.001 mA | 0.0 mA | - | - |
| 21 | board off, RTC alarm on | 1 | 2.148 s | 42.604 mA | 42.114 mA | 63.5 mA | 91498 µC | - |

Raw: segments.csv (every repeat), events.csv (marker edges), trace_1khz.csv.gz (1 ms means).
