# Core Ink power probe, 2026-12-08T21:24:41, 3.70 V

Probe sequence complete: yes. Repo commit 30f124f-dirty. PPK2 /dev/ttyACM0.

Figures are means over the repeats; the range (max - min) in brackets where n > 1.
Charge in µC (1 mAh = 3.6 C); energy = charge x 3.70 V.

| id | step | n | duration | average | median | peak (1 ms) | charge | energy |
|---|---|---|---|---|---|---|---|---|
| 0 | unreadable id (20 pulses, not every 2 ms) | 1 | 1.089 s | 65.247 mA | 40.764 mA | 321.6 mA | 71079 µC | - |
| 1 | deep sleep, timer only | 1 | 29.732 s | 1.371 mA | 1.302 mA | 61.5 mA | 40764 µC | - |
| 2 | deep sleep, + ext1 (down) | 1 | 29.801 s | 1.362 mA | 1.292 mA | 58.6 mA | 40602 µC | - |
| 3 | deep sleep, + ULP 50 ms (production) | 1 | 29.812 s | 1.376 mA | 1.309 mA | 64.0 mA | 41007 µC | - |
| 4 | deep sleep, + ULP 100 ms | 1 | 29.823 s | 1.364 mA | 1.298 mA | 67.0 mA | 40669 µC | - |
| 5 | deep sleep, + ULP 20 ms | 1 | 29.851 s | 1.368 mA | 1.300 mA | 60.2 mA | 40842 µC | - |
| 6 | wake from deep sleep (2 s sleeps) | 10 | 2.037 s | 1.995 mA | 1.313 mA | 61.4 mA | wake: 1390 µC (±27) | 5.14 mJ |
| 7 | CPU idle (delay) 240 MHz | 1 | 5.000 s | 40.287 mA | 40.279 mA | 50.5 mA | 201443 µC | - |
| 8 | CPU busy 240 MHz | 1 | 5.000 s | 46.438 mA | 46.404 mA | 59.0 mA | 232192 µC | - |
| 9 | CPU idle (delay) 80 MHz | 1 | 5.000 s | 30.824 mA | 30.860 mA | 31.7 mA | 154134 µC | - |
| 10 | CPU busy 80 MHz | 1 | 5.000 s | 36.447 mA | 36.466 mA | 38.9 mA | 182237 µC | - |
| 11 | light sleep, timer | 1 | 4.979 s | 2.878 mA | 2.889 mA | 69.4 mA | 14327 µC | - |
| 12 | M5.begin + panel clear | 1 | 7.060 s | 43.030 mA | 42.142 mA | 82.9 mA | 303772 µC | 1123.96 mJ |
| 13 | panel draw, quality | 3 | 2.906 s | 43.046 mA | 42.160 mA | 75.2 mA | 125141 µC (±44319) | 463.02 mJ |
| 14 | panel draw, fast | 3 | 0.405 s | 41.261 mA | 40.596 mA | 72.5 mA | 16716 µC (±8755) | 61.85 mJ |
| 15 | WiFi join, scan + DHCP | 3 | 1.086 s | 67.442 mA | 40.963 mA | 272.6 mA | 73264 µC (±1785) | 271.08 mJ |
| 16 | WiFi join, cached channel/BSSID + DHCP | 2 | 1.082 s | 66.448 mA | 40.814 mA | 264.6 mA | 71873 µC (±537) | 265.93 mJ |
| 17 | WiFi joined, idle, modem sleep (default) | 1 | 5.000 s | 48.700 mA | 40.431 mA | 161.7 mA | 243502 µC | - |
| 18 | WiFi joined, idle, no power save | 1 | 5.000 s | 130.303 mA | 130.200 mA | 164.2 mA | 651522 µC | - |
| 19 | GET /carelink/nohistory | 3 | 0.085 s | 153.129 mA | 152.591 mA | 212.8 mA | 13069 µC (±341) | 48.36 mJ |
| 20 | GET /carelink/trend12h | 3 | 0.055 s | 142.470 mA | 138.906 mA | 230.7 mA | 7873 µC (±213) | 29.13 mJ |
| 21 | board off (between rail drop and RTC power-on) | 1 | 26.460 s | 0.001 mA | 0.001 mA | 0.0 mA | - | - |
| 21 | board off, RTC alarm on | 1 | 2.149 s | 42.881 mA | 42.408 mA | 73.1 mA | 92136 µC | - |

Raw: segments.csv (every repeat), events.csv (marker edges), trace_1khz.csv.gz (1 ms means).
