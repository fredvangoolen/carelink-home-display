# T-LB, low-battery switch-off, 2026-12-11T12:47:28

Repo commit 6376574-dirty. PPK2 /dev/ttyACM0. T-LB run 2, 0.14 release, ~14 C

WiFi peak: a second with a 1 ms mean over 120 mA, not within 3 s after an off second (the switch-on). Off: 10 s under 20 uA. Steps with a press: held from the press.

PPK2 stream realigned 0 times (0 bytes dropped). A step with a second over 1 A is *invalid* (not a measurement).

| step | supply | held | expected | result | WiFi peaks | off after | last 10 s |
|---|---|---|---|---|---|---|---|
| 1 | 3700 mV | 420 s | poll | pass | 4 | - | 1907.4 uA |
| 2 | 3500 mV | 420 s | poll | pass | 2 | - | 2006.3 uA |
| 3 | 3300 mV | 420 s | no_wifi_off | pass | 0 | 93 s | 0.8 uA |
| 4 | 4100 mV | 120 s | stays_off | pass | 0 | 0 s | 0.9 uA |
| 5 | 4100 mV | 120 s | poll | pass | 3 | - | 1724.5 uA |
| 6 | 3300 mV | 420 s | no_wifi_off | pass | 0 | 200 s | 0.8 uA |
| 7 | 3300 mV | 60 s | no_wifi_off | pass | 0 | 13 s | 0.9 uA |

Also by eye: *Please charge* on the panel after every `no_wifi_off` step.
