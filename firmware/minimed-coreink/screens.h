// Screen composition for the Core Ink Arduino port.
//
// Ported from draw_screen() and friends in the MicroPython build, with the
// same layout decisions; geometry comes from the font metrics at runtime.

#pragma once

#include <M5Unified.h>
#include "types.h"

// Which panel M5GFX found: "M09", "D67" or "?". Set in setup() right after
// M5.begin() (panel_setup() in the sketch), read by Device & Network.
extern const char *panel_type;
// Pushes a composed screen to the panel in the EPD mode already set; on the
// D67 the first refresh of a wake is a fast one (see panel_setup()).
void push_screen(M5Canvas &canvas);

// Shown on the info screen; kept here so both the screen and the sketch
// agree on one string.
#define VERSION_STR "0.21"
// What the board shows and reports: VERSION_STR, plus "-beta" in any test
// build (docs/testing.md), so one left on a board is seen on Device &
// Network and in the proxy's log. VERSION_STR itself stays a plain literal:
// the release workflow reads it from this file.
#if BATTERY_LOG || BROWNOUT_TEST || PORTAL_AP_TEST || PORTAL_TEST || LAYOUT_TEST || \
    DEBUG_LAYOUT || DEBUG_ASCII || DEBUG_STALE_PROXY || defined(WATCHDOG_TEST_S) || \
    defined(PLAN_A_RETRY_CYCLES) || defined(LOW_POWER_RESUME_MV) || defined(LOW_BATT_MV) || \
    POWER_MARKERS || LIGHT_SLEEP_REFRESH || defined(CPU_MHZ) || BATT_EMPTY_TEST
#define VERSION_SHOWN VERSION_STR "-beta"
#else
#define VERSION_SHOWN VERSION_STR
#endif

static const int PANEL_W = 200;
static const int PANEL_H = 200;
static const int MARGIN  = 4;

// The panel is 1bpp but M5GFX wants a greyscale sprite; 4bpp is the sweet
// spot measured on this board - 1bpp needs a format conversion on the way
// out and pushes in ~340ms, while 4bpp and 8bpp both push in ~25ms and 4bpp
// costs half the RAM (20KB against 40KB) on a board with no PSRAM.
static const int CANVAS_BPP = 4;

// RGB888, as the MicroPython build passes them; LovyanGFX converts to the
// sprite's format.
static const uint32_t COLOR_BLACK = 0x000000u;
static const uint32_t COLOR_WHITE = 0xFFFFFFu;

// Fixed local thresholds - the proxy carries no per-reading threshold to
// read instead. Used to invert the glucose band, this panel having no red
// ink to colour it with.
//
// 70 is deliberately ABOVE the hypo threshold (65, the usual pump low limit
// in Belgium): the black band warns before a hypo, not at it. Do not
// "correct" it to 65. It also decides when a low-glucose alarm is dropped
// as recovered (resolve_alarm), so an alarm only clears above the warning
// band; that hides a real alarm only on a pump whose low limit is set above
// 70. CareLink's sgBelowLimit (50) is not this: it is the floor below which
// the sensor value cannot be trusted. desktop/ and proxy/display/ use the
// same two values.
static const int HYPER_THRESHOLD_MGDL = 180;
static const int HYPO_THRESHOLD_MGDL  = 70;
// The glucose target the pump steers to (the 780G's own default, 100). Only
// drawn, as a reference line on the trend screen; no rule depends on it.
static const int TARGET_MGDL          = 100;

// Fill steps for the battery symbol on the main screen. Three states, not a
// proportional bar: at a glance you want "fine / getting on / do something",
// and this panel is read in passing rather than studied.
//
// MILLIVOLTS, not the percentage. M5Unified computes that percentage as
//     (mv - 3300) * 100 / (4150 - 3350)       Power_Class.cpp:2341
// which subtracts 3300 but divides by 800 - the two ends disagree - and it
// saturates at 100% from 4100mV up, so a full battery and a charging one are
// indistinguishable. It is also a straight line across a Li-ion curve that is
// nearly flat from 3.9V to 3.6V. Keyed to it, "50%" meant 3700mV, which is
// already at the knee: that is why this board appeared to die quickly just
// below half.
//
// Datasheet-nominal until a real discharge curve exists for this cell. The
// voltage is logged every cycle so one can be gathered; see the measurement
// notes in main_m5coreink.py's draw_info_screen().
static const int BATTERY_FULL_MV    = 3900;   // >= this: solid
static const int BATTERY_HALF_MV    = 3700;   // >= this: half; below: empty,
                                              // with a "!" beside it.
// 3.7 V from the 2026-12-10 run-down: 5.4 and 22.5 h before the switch-off
// at 3.4 V on the two boards; 3.6 V would have left only 2.3 and 4.1 h.
// Hysteresis. A step UP needs this much more than the bare threshold, so a
// pack resting near a boundary does not flip the symbol on alternate wakes.
// Not theoretical: the first real reading came in at 3897mV against a 3900mV
// boundary, with the ADC repeatable to about +-15mV.
static const int BATTERY_HYST_MV    = 40;

enum { BATT_EMPTY = 0, BATT_HALF = 1, BATT_FULL = 2 };

// 1 = print computed layout geometry (arrow sizing, banner wrapping) to
// serial. There is no REPL on this board and no screenshots, so these
// numbers are how a layout gets checked without asking a human to look at
// the panel.
#define DEBUG_LAYOUT 0

// Everything draws through LovyanGFX, the common base of both M5GFX (the
// panel) and M5Canvas (the off-screen sprite), so the composed and direct
// paths cannot diverge - the same reason the MicroPython build funnels
// everything through gfx().
// Screen order, cycled endlessly by the toggle in either direction. Pump
// sits between the glucose stats and the technical screen, as in the
// MicroPython build.
// There was a fifth, Communication (pump -> phone -> CareLink -> proxy, one
// hop per row). Removed in November 2026: not useful enough for the person
// holding the display, and confusing to them; the same chain is in the
// serial log's "comms" line.
// The trend comes straight after the main screen: it is the one a caregiver
// wants next ("is it going up or down, and since when"), one flick away.
enum { SCREEN_MAIN = 0, SCREEN_TREND = 1, SCREEN_STATS = 2, SCREEN_PUMP = 3,
       SCREEN_INFO = 4, SCREEN_COUNT = 5 };

// Which way a flick moves through that list. Down walks forward in the order
// above; up walks back the way you came, which is the only reason the second
// direction exists.
// Not in the rotation: a short press on SCREEN_INFO shows it in place of
// that screen, a second one SCREEN_HISTORY, a third the info screen again;
// any flick leaves them.
static const int SCREEN_DEBUG = 99;
// The debug screen's second page: the last polls (a second short press).
static const int SCREEN_HISTORY = 97;
// The last alarms: a short press on SCREEN_MAIN shows it in its place, a
// flick turns a page (down: older), another short press leaves it.
static const int SCREEN_ALARMS = 96;
// Not in the rotation either: "Please charge", drawn after a brownout and
// left on the panel while the board waits for a charger (see setup()).
static const int SCREEN_CHARGE = 98;

static const int SCREEN_FORWARD = +1;
static const int SCREEN_BACK    = -1;

// Multi-line status text, used by the setup portal. Wraps rather than
// clipping: these strings are longer than this narrow panel fits, and
// M5GFX clips silently.
void draw_status_screen(LovyanGFX &g, const char *msg);

// Confirmation for wiping the stored configuration, reached by holding the
// toggle pressed on the info screen. Two options stacked vertically so the
// up/down flick maps onto them directly: No on top, Yes below.
void draw_wipe_dialog(LovyanGFX &g, bool yes_selected);

// Setup portal's first screen: a WiFi QR code for the access point, and its
// name and password as text for anyone who cannot scan.
void draw_join_screen(LovyanGFX &g, const char *ssid, const char *pass);

int  battery_mv();   // median of several ADC reads, millivolts
int  battery_state(int mv, int prev);   // BATT_*, with hysteresis
void draw_main_screen(LovyanGFX &g, const State &s, const Config &c);
// trend12h: the trend screen's 12-hour view instead of its 3-hour one.
// dbg: the counters for SCREEN_DEBUG; that screen shows "--" without them.
// alarm_top: the first alarm SCREEN_ALARMS shows (0 = the newest).
void draw_current_screen(LovyanGFX &g, int screen, const State &s,
                         const Config &c, time_t session_start,
                         bool trend12h = false, const DebugStats *dbg = nullptr,
                         int alarm_top = 0);
// The alarm list's first shown alarm, kept within the n there are.
inline int alarms_clamp_top(int top, int n) {
  if (top > n - 1) top = n - 1;
  return top < 0 ? 0 : top;
}
// The alarm list's next page (dir > 0, older) or previous one: the first
// alarm it shows. g only measures text.
int alarms_page_step(LovyanGFX &g, const State &s, int top, int dir);
