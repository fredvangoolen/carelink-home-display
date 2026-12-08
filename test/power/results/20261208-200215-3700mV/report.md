# Core Ink power probe, 2026-12-08T20:02:15, 3.70 V

Probe sequence complete: yes. Repo commit 30f124f-dirty. PPK2 /dev/ttyACM0.

Figures are means over the repeats; the range (max - min) in brackets where n > 1.
Charge in µC (1 mAh = 3.6 C); energy = charge x 3.70 V.

| id | step | n | duration | average | median | peak (1 ms) | charge | energy |
|---|---|---|---|---|---|---|---|---|
| 1 | deep sleep, timer only | 1 | 29.790 s | 2.023 mA | 1.986 mA | 62.9 mA | 60276 µC | - |
| 2 | deep sleep, + ext1 (down) | 1 | 29.799 s | 2.010 mA | 1.972 mA | 66.5 mA | 59908 µC | - |
| 3 | deep sleep, + ULP 50 ms (production) | 1 | 29.824 s | 2.013 mA | 1.976 mA | 55.7 mA | 60034 µC | - |
| 4 | deep sleep, + ULP 100 ms | 1 | 29.804 s | 2.012 mA | 1.974 mA | 64.7 mA | 59957 µC | - |
| 5 | deep sleep, + ULP 20 ms | 1 | 29.819 s | 2.017 mA | 1.981 mA | 66.3 mA | 60154 µC | - |
| 6 | wake from deep sleep (2 s sleeps) | 10 | 2.036 s | 2.637 mA | 1.991 mA | 62.3 mA | wake: 1315 µC (±15) | 4.87 mJ |
| 7 | CPU idle (delay) 240 MHz | 1 | 5.000 s | 40.344 mA | 40.340 mA | 44.2 mA | 201730 µC | - |
| 8 | CPU busy 240 MHz | 1 | 5.000 s | 46.677 mA | 46.633 mA | 55.6 mA | 233388 µC | - |
| 9 | CPU idle (delay) 80 MHz | 1 | 5.000 s | 31.336 mA | 31.361 mA | 36.4 mA | 156695 µC | - |
| 10 | CPU busy 80 MHz | 1 | 5.000 s | 36.645 mA | 36.709 mA | 39.5 mA | 183229 µC | - |
| 11 | light sleep, timer | 1 | 4.969 s | 3.495 mA | 3.585 mA | 48.8 mA | 17368 µC | - |
| 12 | M5.begin + panel clear | 1 | 7.059 s | 43.245 mA | 42.312 mA | 82.9 mA | 305250 µC | 1129.42 mJ |
| 13 | panel draw, quality | 3 | 2.906 s | 43.098 mA | 42.242 mA | 70.8 mA | 125263 µC (±44311) | 463.47 mJ |
| 14 | panel draw, fast | 3 | 0.404 s | 41.270 mA | 40.638 mA | 68.8 mA | 16710 µC (±8840) | 61.83 mJ |
| 15 | WiFi join, scan + DHCP | 3 | 1.077 s | 65.662 mA | 40.928 mA | 273.4 mA | 70715 µC (±371) | 261.64 mJ |
| 16 | WiFi join, cached channel/BSSID + DHCP | 3 | 1.078 s | 66.050 mA | 40.903 mA | 287.8 mA | 71176 µC (±2577) | 263.35 mJ |
| 17 | WiFi joined, idle, modem sleep (default) | 1 | 5.000 s | 48.504 mA | 40.498 mA | 169.4 mA | 242522 µC | - |
| 18 | WiFi joined, idle, no power save | 1 | 5.000 s | 129.341 mA | 129.211 mA | 162.6 mA | 646710 µC | - |
| 19 | GET /carelink/nohistory | 3 | 0.085 s | 153.077 mA | 151.613 mA | 206.5 mA | 13023 µC (±301) | 48.19 mJ |
| 20 | GET /carelink/trend12h | 3 | 0.058 s | 140.724 mA | 134.863 mA | 218.0 mA | 8185 µC (±649) | 30.28 mJ |
| 21 | board off (between rail drop and RTC power-on) | 1 | 27.290 s | 0.001 mA | 0.001 mA | 0.0 mA | - | - |
| 21 | board off, RTC alarm on | 1 | 2.148 s | 43.265 mA | 42.727 mA | 63.9 mA | 92915 µC | - |

Raw: segments.csv (every repeat), events.csv (marker edges), trace_1khz.csv.gz (1 ms means).
