// Types for coreink-power-probe.ino. In a header on purpose: arduino-cli
// inserts function prototypes above everything defined in the sketch, so a
// type used in a prototype must come from an #include (as in the firmware's
// types.h).
#pragma once
#include <Arduino.h>

struct Settings {
  String ssid, pass, proxy;
  uint16_t port = 8081;
  bool ok = false;
};
