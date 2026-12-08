# Core Ink power probe, 2026-12-08T21:34:40, 3.70 V

Probe sequence complete: yes. Repo commit 30f124f-dirty. PPK2 /dev/ttyACM0.

Figures are means over the repeats; the range (max - min) in brackets where n > 1.
Charge in µC (1 mAh = 3.6 C); energy = charge x 3.70 V.

| id | step | n | duration | average | median | peak (1 ms) | charge | energy |
|---|---|---|---|---|---|---|---|---|
| 1 | deep sleep, timer only | 1 | 29.784 s | 1.370 mA | 1.296 mA | 56.9 mA | 40809 µC | - |
| 2 | deep sleep, + ext1 (down) | 1 | 29.811 s | 1.358 mA | 1.278 mA | 63.4 mA | 40489 µC | - |
| 3 | deep sleep, + ULP 50 ms (production) | 1 | 29.828 s | 1.361 mA | 1.280 mA | 55.7 mA | 40583 µC | - |
| 4 | deep sleep, + ULP 100 ms | 1 | 29.871 s | 1.359 mA | 1.281 mA | 59.0 mA | 40594 µC | - |
| 5 | deep sleep, + ULP 20 ms | 1 | 29.816 s | 1.364 mA | 1.286 mA | 63.8 mA | 40664 µC | - |
| 6 | wake from deep sleep (2 s sleeps) | 10 | 2.037 s | 1.986 mA | 1.301 mA | 60.7 mA | wake: 1394 µC (±19) | 5.16 mJ |
| 7 | CPU idle (delay) 240 MHz | 1 | 5.000 s | 40.394 mA | 40.378 mA | 56.0 mA | 201977 µC | - |
| 8 | CPU busy 240 MHz | 1 | 5.000 s | 46.081 mA | 45.943 mA | 82.4 mA | 230410 µC | - |
| 9 | CPU idle (delay) 80 MHz | 1 | 5.000 s | 30.633 mA | 30.655 mA | 34.0 mA | 153178 µC | - |
| 10 | CPU busy 80 MHz | 1 | 5.000 s | 36.241 mA | 36.257 mA | 39.3 mA | 181208 µC | - |
| 11 | light sleep, timer | 1 | 4.974 s | 2.825 mA | 2.833 mA | 30.3 mA | 14055 µC | - |
| 12 | M5.begin + panel clear | 1 | 7.058 s | 42.964 mA | 42.123 mA | 80.1 mA | 303225 µC | 1121.93 mJ |
| 13 | panel draw, quality | 3 | 2.906 s | 42.997 mA | 42.189 mA | 72.1 mA | 124996 µC (±44303) | 462.48 mJ |
| 14 | panel draw, fast | 3 | 0.405 s | 41.243 mA | 40.652 mA | 67.5 mA | 16722 µC (±8790) | 61.87 mJ |
| 15 | WiFi join, scan + DHCP | 3 | 1.079 s | 65.449 mA | 41.071 mA | 292.5 mA | 70593 µC (±534) | 261.19 mJ |
| 16 | WiFi join, cached channel/BSSID + DHCP | 3 | 1.075 s | 69.421 mA | 41.234 mA | 291.7 mA | 74653 µC (±4309) | 276.22 mJ |
| 17 | WiFi joined, idle, modem sleep (default) | 1 | 5.000 s | 50.651 mA | 40.753 mA | 159.4 mA | 253257 µC | - |
| 18 | WiFi joined, idle, no power save | 1 | 5.000 s | 129.530 mA | 129.387 mA | 164.2 mA | 647656 µC | - |
| 19 | GET /carelink/nohistory | 3 | 0.110 s | 147.631 mA | 151.426 mA | 230.5 mA | 16242 µC (±576) | 60.10 mJ |
| 20 | GET /carelink/trend12h | 3 | 0.057 s | 140.558 mA | 135.471 mA | 229.2 mA | 8077 µC (±391) | 29.89 mJ |
| 21 | board off (between rail drop and RTC power-on) | 1 | 26.719 s | 0.001 mA | 0.001 mA | 0.0 mA | - | - |
| 21 | board off, RTC alarm on | 1 | 2.149 s | 43.449 mA | 43.103 mA | 63.3 mA | 93356 µC | - |

Raw: segments.csv (every repeat), events.csv (marker edges), trace_1khz.csv.gz (1 ms means).
