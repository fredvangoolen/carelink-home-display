// Touch gestures for the Waveshare port, kept out of the .ino so the
// Arduino prototype generator sees the types before the functions.
#pragma once
#include <Arduino.h>

struct TouchPoint { bool down; int x, y; };

// The gesture rules the port will use (docs/port-waveshare-s3-154.md,
// "Controls"): a tap on the left or right half, a long press anywhere.
enum Gesture { G_NONE, G_TAP_LEFT, G_TAP_RIGHT, G_LONG };
static const uint32_t LONG_PRESS_MS = 700;
static const int      MOVE_LIMIT_PX = 25;

struct GestureState { bool down, fired; uint32_t t0; int x0, y0, x, y; };

inline Gesture gesture_step(GestureState &g, const TouchPoint &t, uint32_t now) {
  if (t.down) {
    if (!g.down) { g = {true, false, now, t.x, t.y, t.x, t.y}; return G_NONE; }
    g.x = t.x; g.y = t.y;
    bool still = abs(g.x - g.x0) < MOVE_LIMIT_PX && abs(g.y - g.y0) < MOVE_LIMIT_PX;
    if (!g.fired && still && now - g.t0 >= LONG_PRESS_MS) { g.fired = true; return G_LONG; }
    return G_NONE;
  }
  if (!g.down) return G_NONE;
  g.down = false;
  if (g.fired) return G_NONE;
  return g.x0 < 100 ? G_TAP_LEFT : G_TAP_RIGHT;
}

inline const char *gesture_name(Gesture g) {
  switch (g) {
    case G_TAP_LEFT:  return "tap left  -> previous screen";
    case G_TAP_RIGHT: return "tap right -> next screen";
    case G_LONG:      return "long press -> enter/leave detail";
    default:          return "";
  }
}

