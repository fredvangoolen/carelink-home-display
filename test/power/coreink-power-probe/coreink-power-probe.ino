// coreink-power-probe: a fixed sequence of power test steps for the M5Stack
// Core Ink, marked on two GPIOs for a Nordic PPK2's logic inputs, so a host
// script can cut one current trace into labelled segments.
//
// See ../TESTPLAN.md for the steps and what each one measures, ../SETUP.md
// for the wiring, ../host/ppk2_capture.py for the capture and the report.
//
// Marker protocol (the contract with the host script; change both or neither):
//   MARK_SEG (G25)  high for exactly the measured part of a step. Held high
//                   through deep sleep (pad hold), released first thing on
//                   the next boot.
//   MARK_ID  (G26)  before each segment, the step's id as that many pulses
//                   (1 ms high, 1 ms low), then a 5 ms gap, then MARK_SEG rises.
//                   An id with no segment after it means the step was skipped.
//   END_ID          announced once the sequence is over; the board then
//                   switches itself off for RESTART_GAP_S and the RTC alarm
//                   starts the next run, until the PPK2 cuts the supply.
//
// Every run starts with the RTC's interrupt cleared (v3): an RTC alarm that
// has fired holds the BM8563's INT low until cleared, and its two 10 k
// pull-ups then draw ~0.64 mA, which v2 measured into every step before
// M5.begin() (whose default config disables the interrupt).
//
// The sequence starts on every power-on. Applying the supply alone does not
// power a Core Ink up: the first run of a series needs a press of the power
// button (or a pending RTC alarm); the runs after it follow by themselves.
// It reads the WiFi and proxy settings from the main firmware's NVS
// (namespace "minimed"): set the board up with the real firmware once, then
// flash this. Nothing is written to NVS except one flag around the
// power-off step.
//
// GPL-3.0, like the firmware it measures.

#include <M5Unified.h>
#include <WiFi.h>
#include <Preferences.h>
#include <Wire.h>
#include <lwip/netdb.h>
#include "esp_sleep.h"
#include "esp_wifi.h"
#include "esp_timer.h"
#include "driver/gpio.h"
#include "driver/rtc_io.h"
#include "soc/rtc_io_reg.h"
#include "soc/rtc_cntl_reg.h"
#include "esp32/ulp.h"
#include "probe_types.h"

#define PROBE_VERSION "3"

// Board off between runs: long enough for the host to stop, write a run and
// start measuring again before the next run's first pulses.
static const int RESTART_GAP_S = 20;

// ------------------------------------------------------------------ pins

static const gpio_num_t POWER_HOLD = GPIO_NUM_12;   // the board's rail latch
static const gpio_num_t MARK_SEG   = GPIO_NUM_25;   // PPK2 D0
static const gpio_num_t MARK_ID    = GPIO_NUM_26;   // PPK2 D1
static const gpio_num_t BTN_UP     = GPIO_NUM_37;   // RTC_GPIO1
static const gpio_num_t BTN_PRESS  = GPIO_NUM_38;   // RTC_GPIO2
static const gpio_num_t BTN_DOWN   = GPIO_NUM_39;

static void out_pin(gpio_num_t pin, int level) {
  gpio_config_t cfg = {};
  cfg.pin_bit_mask = 1ULL << pin;
  cfg.mode = GPIO_MODE_OUTPUT;
  gpio_config(&cfg);
  gpio_set_level(pin, level);
}

// As in the firmware: take the latch before anything else, or on battery
// (and on the PPK2's supply through BAT) the board switches itself off. And
// drop the segment marker as early as possible, so a deep-sleep segment
// ends close to the wake.
__attribute__((constructor)) static void early_pins() {
  gpio_deep_sleep_hold_dis();
  gpio_hold_dis(POWER_HOLD);
  out_pin(POWER_HOLD, 1);
  gpio_hold_dis(MARK_SEG);
  gpio_hold_dis(MARK_ID);
  out_pin(MARK_SEG, 0);
  out_pin(MARK_ID, 0);
}

// --------------------------------------------------------------- markers

static void announce(uint8_t id) {
  for (uint8_t i = 0; i < id; i++) {
    gpio_set_level(MARK_ID, 1); ets_delay_us(1000);
    gpio_set_level(MARK_ID, 0); ets_delay_us(1000);
  }
  ets_delay_us(5000);
}
static void seg_on()  { gpio_set_level(MARK_SEG, 1); }
static void seg_off() { gpio_set_level(MARK_SEG, 0); }

// ----------------------------------------------------------------- steps

enum Kind : uint8_t {
  K_DEEP_SLEEP,     // param: wake sources (W_*), ms: duration
  K_WAKE_CYCLES,    // repeat x a short timer deep sleep: the cost of a wake
  K_IDLE,           // param: CPU MHz; delay() - the RTOS idles the core
  K_BUSY,           // param: CPU MHz; spin - the core never idles
  K_LIGHT_SLEEP,    // timer light sleep
  K_EPD_BEGIN,      // M5.begin() with clear_display, as every firmware wake
  K_EPD_QUALITY,    // one full-screen draw, quality waveform
  K_EPD_FAST,       // one full-screen draw, fast waveform
  K_WIFI_SCAN,      // join without a channel hint (scan), DHCP included
  K_WIFI_CACHED,    // join with the channel and BSSID of the last join
  K_WIFI_IDLE,      // joined, idle; param: wifi_ps_type_t
  K_HTTP_GET,       // joined; one GET; param: 0 = nohistory, 1 = trend12h
  K_POWER_OFF,      // board off, the RTC alarm switches it on: ms = off time
};

enum : uint32_t { W_TIMER = 0, W_EXT1 = 1, W_ULP = 2 };

struct Step {
  uint8_t id;
  Kind kind;
  uint32_t param;
  uint32_t ms;
  uint8_t repeat;
  const char *name;
};

// The order is part of the plan (TESTPLAN.md): sleep floors first, while
// nothing has warmed up; the power-off step last, since it ends the run.
// The ULP period of a K_DEEP_SLEEP W_ULP step is in its id's table row below.
static const Step STEPS[] = {
  { 1, K_DEEP_SLEEP,  W_TIMER,               30000, 1, "deep sleep, timer only" },
  { 2, K_DEEP_SLEEP,  W_TIMER | W_EXT1,      30000, 1, "deep sleep, + ext1 (down)" },
  { 3, K_DEEP_SLEEP,  W_TIMER | W_EXT1 | W_ULP, 30000, 1, "deep sleep, + ULP 50 ms (production)" },
  { 4, K_DEEP_SLEEP,  W_TIMER | W_EXT1 | W_ULP, 30000, 1, "deep sleep, + ULP 100 ms" },
  { 5, K_DEEP_SLEEP,  W_TIMER | W_EXT1 | W_ULP, 30000, 1, "deep sleep, + ULP 20 ms" },
  { 6, K_WAKE_CYCLES, W_TIMER,                2000, 10, "wake from deep sleep (2 s sleeps)" },
  { 7, K_IDLE,        240,                    5000, 1, "CPU idle (delay) 240 MHz" },
  { 8, K_BUSY,        240,                    5000, 1, "CPU busy 240 MHz" },
  { 9, K_IDLE,        80,                     5000, 1, "CPU idle (delay) 80 MHz" },
  {10, K_BUSY,        80,                     5000, 1, "CPU busy 80 MHz" },
  {11, K_LIGHT_SLEEP, 0,                      5000, 1, "light sleep, timer" },
  {12, K_EPD_BEGIN,   0,                         0, 1, "M5.begin + panel clear" },
  {13, K_EPD_QUALITY, 0,                         0, 3, "panel draw, quality" },
  {14, K_EPD_FAST,    0,                         0, 3, "panel draw, fast" },
  {15, K_WIFI_SCAN,   0,                         0, 3, "WiFi join, scan + DHCP" },
  {16, K_WIFI_CACHED, 0,                         0, 3, "WiFi join, cached channel/BSSID + DHCP" },
  {17, K_WIFI_IDLE,   WIFI_PS_MIN_MODEM,      5000, 1, "WiFi joined, idle, modem sleep (default)" },
  {18, K_WIFI_IDLE,   WIFI_PS_NONE,           5000, 1, "WiFi joined, idle, no power save" },
  {19, K_HTTP_GET,    0,                         0, 3, "GET /carelink/nohistory" },
  {20, K_HTTP_GET,    1,                         0, 3, "GET /carelink/trend12h" },
  {21, K_POWER_OFF,   0,                     30000, 1, "board off, RTC alarm on" },
};
static const int N_STEPS = sizeof(STEPS) / sizeof(STEPS[0]);
static const uint8_t END_ID = 30;

static uint32_t ulp_period_ms(uint8_t id) {
  switch (id) { case 4: return 100; case 5: return 20; default: return 50; }
}

// ------------------------------------------------------- state over sleep

// Reloaded on every non-deep-sleep boot, which is what starts a run.
RTC_DATA_ATTR static int      st_step = 0;
RTC_DATA_ATTR static uint8_t  st_rep = 0;
RTC_DATA_ATTR static int32_t  st_channel = 0;
RTC_DATA_ATTR static uint8_t  st_bssid[6] = {0};

static Settings read_settings() {
  Settings s;
  Preferences p;
  if (p.begin("minimed", true)) {
    s.ssid = p.getString("wifissid", "");
    s.pass = p.getString("wifipass", "");
    s.proxy = p.getString("proxyaddr", "");
    s.port = p.getUShort("proxyport", 8081);
    p.end();
  }
  s.ok = s.ssid.length() && s.pass.length();
  return s;
}

// --------------------------------------------------------- deep sleep

// The firmware's ULP program (minimed-coreink.ino, arm_ulp_wake()): read the
// up pin and the press, wake if either is low. Here only its running cost
// matters; nobody presses during a run.
static void arm_ulp(uint32_t period_ms) {
  rtc_gpio_init(BTN_UP);    rtc_gpio_set_direction(BTN_UP, RTC_GPIO_MODE_INPUT_ONLY);
  rtc_gpio_init(BTN_PRESS); rtc_gpio_set_direction(BTN_PRESS, RTC_GPIO_MODE_INPUT_ONLY);
  const ulp_insn_t prog[] = {
    I_RD_REG(RTC_GPIO_IN_REG, RTC_GPIO_IN_NEXT_S + 1, RTC_GPIO_IN_NEXT_S + 2),
    M_BGE(1, 3),
    I_WAKE(),
    I_END(),
    M_LABEL(1),
    I_HALT(),
  };
  size_t size = sizeof(prog) / sizeof(prog[0]);
  ulp_process_macros_and_load(0, prog, &size);
  ulp_set_wakeup_period(0, period_ms * 1000);
  esp_sleep_enable_ulp_wakeup();
  ulp_run(0);
}

static bool m5_started = false;

// Does not return.
static void deep_sleep_now(uint32_t wakes, uint32_t ms, uint32_t ulp_ms,
                           bool seg_high) {
  if (m5_started) M5.Display.powerSaveOn();
  if (wakes & W_EXT1) esp_sleep_enable_ext1_wakeup(1ULL << BTN_DOWN, ESP_EXT1_WAKEUP_ALL_LOW);
  if (wakes & W_ULP) arm_ulp(ulp_ms);
  if (ms) esp_sleep_enable_timer_wakeup((uint64_t)ms * 1000ULL);
  gpio_set_level(MARK_SEG, seg_high ? 1 : 0);
  gpio_hold_en(MARK_SEG);
  gpio_hold_en(MARK_ID);
  gpio_hold_en(POWER_HOLD);
  gpio_deep_sleep_hold_en();
  Serial.flush();
  esp_deep_sleep_start();
}

// ------------------------------------------------------------------ WiFi

static bool wifi_join(const Settings &s, bool cached) {
  WiFi.persistent(false);
  WiFi.mode(WIFI_STA);
  if (cached && st_channel > 0) WiFi.begin(s.ssid.c_str(), s.pass.c_str(), st_channel, st_bssid);
  else                          WiFi.begin(s.ssid.c_str(), s.pass.c_str());
  uint32_t t0 = millis();
  while (WiFi.status() != WL_CONNECTED && millis() - t0 < 15000) delay(5);
  if (WiFi.status() != WL_CONNECTED) return false;
  st_channel = WiFi.channel();
  if (WiFi.BSSID()) memcpy(st_bssid, WiFi.BSSID(), 6);
  return true;
}

static void wifi_off() {
  WiFi.disconnect(true);
  WiFi.mode(WIFI_OFF);
}

static bool resolve(const String &name, IPAddress &ip) {
  if (ip.fromString(name)) return true;
  struct addrinfo hints = {};
  hints.ai_family = AF_INET;
  hints.ai_socktype = SOCK_STREAM;
  struct addrinfo *res = nullptr;
  if (lwip_getaddrinfo(name.c_str(), "0", &hints, &res) != 0 || !res) return false;
  ip = IPAddress(((struct sockaddr_in *)res->ai_addr)->sin_addr.s_addr);
  lwip_freeaddrinfo(res);
  return true;
}

static size_t http_get(const IPAddress &ip, uint16_t port, const char *path) {
  WiFiClient c;
  if (!c.connect(ip, port, 8000)) return 0;
  c.printf("GET /%s HTTP/1.1\r\nHost: %s\r\nConnection: close\r\n\r\n",
           path, ip.toString().c_str());
  size_t n = 0;
  uint32_t t0 = millis();
  while ((c.connected() || c.available()) && millis() - t0 < 15000) {
    while (c.available()) { c.read(); n++; }
    delay(1);
  }
  c.stop();
  return n;
}

// ----------------------------------------------------------------- panel

static void m5_begin(bool clear) {
  auto cfg = M5.config();
  cfg.clear_display = clear;
  M5.begin(cfg);
  M5.Display.powerSaveOff();
  m5_started = true;
}

static uint8_t draw_n = 0;
static void panel_draw(bool quality) {
  M5.Display.setEpdMode(quality ? epd_mode_t::epd_quality : epd_mode_t::epd_fast);
  M5.Display.startWrite();
  M5.Display.fillScreen(TFT_WHITE);
  M5.Display.setTextColor(TFT_BLACK);
  M5.Display.setTextSize(4);
  M5.Display.setCursor(20, 70);
  M5.Display.printf("%d", 100 + 7 * (++draw_n));   // a changing number, like a reading
  M5.Display.endWrite();
  M5.Display.display();
  M5.Display.waitDisplay();
}

// ------------------------------------------------------------------ main

static void spin_ms(uint32_t ms) {
  int64_t until = esp_timer_get_time() + (int64_t)ms * 1000;
  volatile uint32_t x = 0;
  while (esp_timer_get_time() < until) x++;
}

// The BM8563's control/status 2 register (0x01): AF (bit 3) and TF (bit 2)
// are the fired flags, AIE (bit 1) and TIE (bit 0) let them drive INT low.
// Writing 0 clears all four and releases INT. Returns what it was (0xFF: no
// answer). Plain Wire, ended again: M5.begin() later sets up its own I2C.
static uint8_t rtc_release_int() {
  const uint8_t RTC = 0x51;
  Wire.begin(21, 22);
  uint8_t was = 0xFF;
  Wire.beginTransmission(RTC);
  Wire.write(0x01);
  if (Wire.endTransmission(false) == 0 && Wire.requestFrom(RTC, (uint8_t)1) == 1)
    was = Wire.read();
  Wire.beginTransmission(RTC);
  Wire.write(0x01);
  Wire.write(0x00);
  Wire.endTransmission();
  Wire.end();
  return was;
}

// END_ID, then the board off for RESTART_GAP_S: the RTC alarm powers it on
// with no "off" flag set, which is a new run. On USB the board cannot switch
// off (M5Unified then resets the chip itself); the restart covers the rest.
static void end_of_run() {
  announce(END_ID);
  if (!m5_started) m5_begin(false);
  M5.Display.powerSaveOn();
  Serial.flush();
  M5.Power.timerSleep(RESTART_GAP_S);
  delay(RESTART_GAP_S * 1000);
  esp_restart();
}

void setup() {
  Serial.begin(115200);
  const esp_reset_reason_t why = esp_reset_reason();

  // The power-off step's RTC alarm comes back as a power-on, which would
  // start the run over; the flag says it is the end instead.
  if (why != ESP_RST_DEEPSLEEP) {
    Preferences p;
    bool after_off = false;
    if (p.begin("pwrprobe", false)) {
      after_off = p.getBool("off", false);
      if (after_off) p.remove("off");
      p.end();
    }
    if (after_off) {
      Serial.println("probe: back from power-off, end of run");
      end_of_run();
    }
    st_step = 0;
    st_rep = 0;
    Serial.printf("probe %s: new run, %d steps\n", PROBE_VERSION, N_STEPS);
    Serial.printf("RTC control/status 2 was 0x%02x, now cleared\n", rtc_release_int());
    delay(3000);   // let the supply and the PPK2 settle before the first step
  }

  const Settings s = read_settings();
  IPAddress proxy_ip;
  bool proxy_known = false;

  for (; st_step < N_STEPS; st_step++, st_rep = 0) {
    const Step &st = STEPS[st_step];
    for (; st_rep < st.repeat; st_rep++) {
      Serial.printf("step %d (%s), %u/%u\n", st.id, st.name, st_rep + 1, st.repeat);
      switch (st.kind) {
        case K_DEEP_SLEEP: {
          announce(st.id);
          seg_on();
          st_rep++;   // this repeat is done once it wakes
          deep_sleep_now(st.param, st.ms, ulp_period_ms(st.id), true);
          break;   // not reached
        }
        case K_WAKE_CYCLES: {
          // The segment is the sleep plus the wake that ends it; the host
          // takes the wake's cost from the current above the sleep floor.
          announce(st.id);
          seg_on();
          st_rep++;
          deep_sleep_now(W_TIMER, st.ms, 0, true);
          break;   // not reached
        }
        case K_IDLE:
        case K_BUSY:
          setCpuFrequencyMhz(st.param);
          announce(st.id);
          seg_on();
          if (st.kind == K_IDLE) delay(st.ms); else spin_ms(st.ms);
          seg_off();
          setCpuFrequencyMhz(240);
          break;
        case K_LIGHT_SLEEP:
          announce(st.id);
          seg_on();
          esp_sleep_enable_timer_wakeup((uint64_t)st.ms * 1000ULL);
          esp_light_sleep_start();
          seg_off();
          break;
        case K_EPD_BEGIN:
          announce(st.id);
          seg_on();
          m5_begin(true);
          seg_off();
          break;
        case K_EPD_QUALITY:
        case K_EPD_FAST:
          if (!m5_started) m5_begin(false);
          announce(st.id);
          seg_on();
          panel_draw(st.kind == K_EPD_QUALITY);
          seg_off();
          break;
        case K_WIFI_SCAN:
        case K_WIFI_CACHED: {
          announce(st.id);
          if (!s.ok) break;   // skipped: id with no segment
          if (st.kind == K_WIFI_CACHED && st_channel <= 0) break;
          seg_on();
          bool ok = wifi_join(s, st.kind == K_WIFI_CACHED);
          seg_off();
          Serial.printf("  joined: %d, ch %d, rssi %d\n", ok, (int)WiFi.channel(), WiFi.RSSI());
          wifi_off();
          delay(200);
          break;
        }
        case K_WIFI_IDLE:
          if (!s.ok || !wifi_join(s, true)) { announce(st.id); break; }
          esp_wifi_set_ps((wifi_ps_type_t)st.param);
          delay(500);
          announce(st.id);
          seg_on();
          delay(st.ms);
          seg_off();
          esp_wifi_set_ps(WIFI_PS_MIN_MODEM);
          wifi_off();
          break;
        case K_HTTP_GET: {
          if (!s.ok || !s.proxy.length() || !wifi_join(s, true)) { announce(st.id); break; }
          if (!proxy_known) proxy_known = resolve(s.proxy, proxy_ip);
          if (!proxy_known) { announce(st.id); wifi_off(); break; }
          const char *path = st.param ? "carelink/trend12h" : "carelink/nohistory";
          announce(st.id);
          seg_on();
          size_t n = http_get(proxy_ip, s.port, path);
          seg_off();
          Serial.printf("  %s: %u bytes\n", path, (unsigned)n);
          wifi_off();
          break;
        }
        case K_POWER_OFF: {
          Preferences p;
          if (p.begin("pwrprobe", false)) { p.putBool("off", true); p.end(); }
          if (!m5_started) m5_begin(false);
          M5.Display.powerSaveOn();
          announce(st.id);
          seg_on();   // falls with the rail as the board switches off
          Serial.flush();
          M5.Power.timerSleep((int)(st.ms / 1000));
          // Not reached on a board that switched off. If it did not, end the
          // segment, clear the flag (or the next run would stop at once) and
          // carry on to the end.
          seg_off();
          if (p.begin("pwrprobe", false)) { p.remove("off"); p.end(); }
          Serial.println("  board did not switch off");
          break;
        }
      }
    }
  }
  Serial.println("probe: end of run");
  end_of_run();
}

void loop() {}
