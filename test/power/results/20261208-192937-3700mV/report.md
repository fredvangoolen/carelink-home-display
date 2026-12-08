# Core Ink power probe, 2026-12-08T19:29:37, 3.70 V

Probe sequence complete: yes. Repo commit 30f124f-dirty. PPK2 /dev/ttyACM0.

Figures are means over the repeats; the range (max - min) in brackets where n > 1.
Charge in µC (1 mAh = 3.6 C); energy = charge x 3.70 V.

| id | step | n | duration | average | median | peak (1 ms) | charge | energy |
|---|---|---|---|---|---|---|---|---|
| 1 | deep sleep, timer only | 1 | 29.738 s | 2.019 mA | 1.979 mA | 65.0 mA | 60051 µC | - |
| 2 | deep sleep, + ext1 (down) | 1 | 29.839 s | 2.010 mA | 1.973 mA | 61.2 mA | 59971 µC | - |
| 3 | deep sleep, + ULP 50 ms (production) | 1 | 29.825 s | 2.013 mA | 1.974 mA | 60.2 mA | 60037 µC | - |
| 4 | deep sleep, + ULP 100 ms | 1 | 29.837 s | 2.011 mA | 1.974 mA | 69.3 mA | 60012 µC | - |
| 5 | deep sleep, + ULP 20 ms | 1 | 29.853 s | 2.015 mA | 1.976 mA | 64.0 mA | 60159 µC | - |
| 6 | wake from deep sleep (2 s sleeps) | 10 | 2.037 s | 2.636 mA | 1.990 mA | 64.2 mA | wake: 1316 µC (±17) | 4.87 mJ |
| 7 | CPU idle (delay) 240 MHz | 1 | 5.000 s | 40.014 mA | 40.011 mA | 43.1 mA | 200076 µC | - |
| 8 | CPU busy 240 MHz | 1 | 5.000 s | 46.641 mA | 46.601 mA | 54.3 mA | 233208 µC | - |
| 9 | CPU idle (delay) 80 MHz | 1 | 5.000 s | 31.341 mA | 31.361 mA | 34.5 mA | 156720 µC | - |
| 10 | CPU busy 80 MHz | 1 | 5.000 s | 36.575 mA | 36.629 mA | 39.2 mA | 182878 µC | - |
| 11 | light sleep, timer | 1 | 4.977 s | 3.499 mA | 3.586 mA | 55.5 mA | 17413 µC | - |
| 12 | M5.begin + panel clear | 1 | 7.059 s | 43.121 mA | 42.171 mA | 77.6 mA | 304369 µC | 1126.16 mJ |
| 13 | panel draw, quality | 3 | 2.906 s | 42.923 mA | 42.022 mA | 71.6 mA | 124780 µC (±44176) | 461.69 mJ |
| 14 | panel draw, fast | 3 | 0.405 s | 40.965 mA | 40.347 mA | 69.0 mA | 16602 µC (±8796) | 61.43 mJ |
| 15 | WiFi join, scan + DHCP | 3 | 1.078 s | 66.242 mA | 40.594 mA | 308.0 mA | 71424 µC (±1240) | 264.27 mJ |
| 16 | WiFi join, cached channel/BSSID + DHCP | 3 | 1.076 s | 64.737 mA | 40.522 mA | 333.5 mA | 69642 µC (±1503) | 257.67 mJ |
| 17 | WiFi joined, idle, modem sleep (default) | 1 | 5.000 s | 49.335 mA | 40.195 mA | 167.1 mA | 246675 µC | - |
| 18 | WiFi joined, idle, no power save | 1 | 5.000 s | 129.401 mA | 129.250 mA | 161.0 mA | 647009 µC | - |
| 19 | GET /carelink/nohistory | 3 | 0.085 s | 152.081 mA | 151.273 mA | 224.1 mA | 12986 µC (±396) | 48.05 mJ |
| 20 | GET /carelink/trend12h | 3 | 0.052 s | 141.553 mA | 138.712 mA | 232.0 mA | 7427 µC (±342) | 27.48 mJ |
| 21 | board off (between rail drop and RTC power-on) | 1 | 27.267 s | 0.001 mA | 0.001 mA | 0.0 mA | - | - |
| 21 | board off, RTC alarm on | 1 | 2.148 s | 42.310 mA | 41.829 mA | 63.0 mA | 90870 µC | - |

Raw: segments.csv (every repeat), events.csv (marker edges), trace_1khz.csv.gz (1 ms means).
