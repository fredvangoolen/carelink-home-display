# Core Ink power probe, 2026-12-08T21:29:42, 3.70 V

Probe sequence complete: yes. Repo commit 30f124f-dirty. PPK2 /dev/ttyACM0.

Figures are means over the repeats; the range (max - min) in brackets where n > 1.
Charge in µC (1 mAh = 3.6 C); energy = charge x 3.70 V.

| id | step | n | duration | average | median | peak (1 ms) | charge | energy |
|---|---|---|---|---|---|---|---|---|
| 1 | deep sleep, timer only | 1 | 29.742 s | 1.369 mA | 1.292 mA | 55.9 mA | 40717 µC | - |
| 2 | deep sleep, + ext1 (down) | 1 | 29.816 s | 1.357 mA | 1.276 mA | 62.1 mA | 40456 µC | - |
| 3 | deep sleep, + ULP 50 ms (production) | 1 | 29.830 s | 1.359 mA | 1.278 mA | 62.1 mA | 40544 µC | - |
| 4 | deep sleep, + ULP 100 ms | 1 | 29.842 s | 1.359 mA | 1.277 mA | 58.4 mA | 40557 µC | - |
| 5 | deep sleep, + ULP 20 ms | 1 | 29.813 s | 1.364 mA | 1.283 mA | 58.9 mA | 40672 µC | - |
| 6 | wake from deep sleep (2 s sleeps) | 10 | 2.037 s | 1.987 mA | 1.300 mA | 61.9 mA | wake: 1399 µC (±23) | 5.18 mJ |
| 7 | CPU idle (delay) 240 MHz | 1 | 5.000 s | 40.260 mA | 40.257 mA | 58.1 mA | 201306 µC | - |
| 8 | CPU busy 240 MHz | 1 | 5.000 s | 46.301 mA | 46.097 mA | 74.7 mA | 231510 µC | - |
| 9 | CPU idle (delay) 80 MHz | 1 | 5.000 s | 30.608 mA | 30.640 mA | 32.0 mA | 153057 µC | - |
| 10 | CPU busy 80 MHz | 1 | 5.000 s | 36.333 mA | 36.358 mA | 38.8 mA | 181668 µC | - |
| 11 | light sleep, timer | 1 | 4.976 s | 2.829 mA | 2.835 mA | 56.9 mA | 14075 µC | - |
| 12 | M5.begin + panel clear | 1 | 7.060 s | 42.911 mA | 41.995 mA | 78.4 mA | 302935 µC | 1120.86 mJ |
| 13 | panel draw, quality | 3 | 2.906 s | 42.969 mA | 42.141 mA | 72.2 mA | 124905 µC (±44223) | 462.15 mJ |
| 14 | panel draw, fast | 3 | 0.405 s | 41.105 mA | 40.540 mA | 67.3 mA | 16647 µC (±8724) | 61.60 mJ |
| 15 | WiFi join, scan + DHCP | 3 | 1.082 s | 67.054 mA | 41.069 mA | 316.5 mA | 72573 µC (±2923) | 268.52 mJ |
| 16 | WiFi join, cached channel/BSSID + DHCP | 3 | 1.076 s | 65.629 mA | 40.919 mA | 299.3 mA | 70620 µC (±1293) | 261.29 mJ |
| 17 | WiFi joined, idle, modem sleep (default) | 1 | 5.000 s | 53.989 mA | 40.649 mA | 169.7 mA | 269948 µC | - |
| 18 | WiFi joined, idle, no power save | 1 | 5.000 s | 129.618 mA | 129.487 mA | 165.0 mA | 648093 µC | - |
| 19 | GET /carelink/nohistory | 3 | 0.085 s | 152.084 mA | 151.794 mA | 231.7 mA | 12862 µC (±101) | 47.59 mJ |
| 20 | GET /carelink/trend12h | 3 | 0.057 s | 141.705 mA | 132.153 mA | 211.3 mA | 8143 µC (±172) | 30.13 mJ |
| 21 | board off (between rail drop and RTC power-on) | 1 | 27.250 s | 0.001 mA | 0.001 mA | 0.0 mA | - | - |
| 21 | board off, RTC alarm on | 1 | 2.149 s | 43.379 mA | 43.023 mA | 62.1 mA | 93207 µC | - |

Raw: segments.csv (every repeat), events.csv (marker edges), trace_1khz.csv.gz (1 ms means).
