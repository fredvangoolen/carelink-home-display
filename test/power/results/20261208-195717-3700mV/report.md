# Core Ink power probe, 2026-12-08T19:57:17, 3.70 V

Probe sequence complete: yes. Repo commit 30f124f-dirty. PPK2 /dev/ttyACM0.

Figures are means over the repeats; the range (max - min) in brackets where n > 1.
Charge in µC (1 mAh = 3.6 C); energy = charge x 3.70 V.

| id | step | n | duration | average | median | peak (1 ms) | charge | energy |
|---|---|---|---|---|---|---|---|---|
| 1 | deep sleep, timer only | 1 | 29.777 s | 2.020 mA | 1.981 mA | 66.2 mA | 60136 µC | - |
| 2 | deep sleep, + ext1 (down) | 1 | 29.841 s | 2.010 mA | 1.973 mA | 64.0 mA | 59989 µC | - |
| 3 | deep sleep, + ULP 50 ms (production) | 1 | 29.850 s | 2.012 mA | 1.975 mA | 54.4 mA | 60060 µC | - |
| 4 | deep sleep, + ULP 100 ms | 1 | 29.847 s | 2.011 mA | 1.974 mA | 56.7 mA | 60032 µC | - |
| 5 | deep sleep, + ULP 20 ms | 1 | 29.853 s | 2.015 mA | 1.978 mA | 61.9 mA | 60162 µC | - |
| 6 | wake from deep sleep (2 s sleeps) | 10 | 2.036 s | 2.638 mA | 1.990 mA | 63.9 mA | wake: 1318 µC (±30) | 4.88 mJ |
| 7 | CPU idle (delay) 240 MHz | 1 | 5.000 s | 40.200 mA | 40.165 mA | 57.9 mA | 201010 µC | - |
| 8 | CPU busy 240 MHz | 1 | 5.000 s | 46.806 mA | 46.660 mA | 76.9 mA | 234033 µC | - |
| 9 | CPU idle (delay) 80 MHz | 1 | 5.000 s | 31.347 mA | 31.371 mA | 35.9 mA | 156750 µC | - |
| 10 | CPU busy 80 MHz | 1 | 5.000 s | 36.665 mA | 36.710 mA | 39.3 mA | 183329 µC | - |
| 11 | light sleep, timer | 1 | 4.976 s | 3.500 mA | 3.582 mA | 59.7 mA | 17418 µC | - |
| 12 | M5.begin + panel clear | 1 | 7.060 s | 43.185 mA | 42.220 mA | 81.4 mA | 304865 µC | 1128.00 mJ |
| 13 | panel draw, quality | 3 | 2.907 s | 43.061 mA | 42.204 mA | 72.7 mA | 125231 µC (±44441) | 463.36 mJ |
| 14 | panel draw, fast | 3 | 0.405 s | 41.153 mA | 40.525 mA | 69.9 mA | 16686 µC (±8818) | 61.74 mJ |
| 15 | WiFi join, scan + DHCP | 3 | 1.079 s | 65.587 mA | 40.740 mA | 302.2 mA | 70736 µC (±288) | 261.72 mJ |
| 16 | WiFi join, cached channel/BSSID + DHCP | 3 | 1.079 s | 65.517 mA | 40.759 mA | 282.5 mA | 70712 µC (±421) | 261.63 mJ |
| 17 | WiFi joined, idle, modem sleep (default) | 1 | 5.000 s | 48.127 mA | 40.359 mA | 169.7 mA | 240636 µC | - |
| 18 | WiFi joined, idle, no power save | 1 | 5.000 s | 129.427 mA | 129.303 mA | 161.0 mA | 647142 µC | - |
| 19 | GET /carelink/nohistory | 3 | 0.086 s | 152.176 mA | 151.544 mA | 215.0 mA | 13110 µC (±134) | 48.51 mJ |
| 20 | GET /carelink/trend12h | 3 | 0.057 s | 140.646 mA | 137.470 mA | 224.8 mA | 8027 µC (±882) | 29.70 mJ |
| 21 | board off (between rail drop and RTC power-on) | 1 | 27.151 s | 0.001 mA | 0.001 mA | 0.0 mA | - | - |
| 21 | board off, RTC alarm on | 1 | 2.148 s | 42.992 mA | 42.414 mA | 65.0 mA | 92330 µC | - |

Raw: segments.csv (every repeat), events.csv (marker edges), trace_1khz.csv.gz (1 ms means).
