// Bring-up for the Waveshare ESP32-S3-Touch-ePaper-1.54 (V2), before the
// display firmware is ported to it. One serial menu, each item one check
// from docs/port-waveshare-s3-154.md ("Bring-up checks"); results print on
// the USB serial port (USB CDC on boot) and survive a deep sleep in RTC
// memory, so a wake test reports after the board comes back.
//
// Build:
//   FQBN=esp32:esp32:esp32s3:CDCOnBoot=cdc,PSRAM=opi,FlashMode=qio,PartitionScheme=huge_app
//   arduino-cli compile --fqbn "$FQBN" --upload -p /dev/ttyACM0 firmware/tools/ws154-bringup
//
// Not the display firmware: nothing here reads the proxy or NVS.

#include <Wire.h>
#include <esp_sleep.h>
#include <driver/rtc_io.h>
#include <driver/gpio.h>
#include "ws154_board.h"
#include "gesture.h"

// ---------------------------------------------------------------- power hold
// Same trick as the Core Ink firmware: latch the battery rail before
// anything else runs, or a reset on battery switches the board off.
__attribute__((constructor)) static void early_power_hold() {
  gpio_hold_dis(PIN_VBAT_HOLD);
  gpio_set_direction(PIN_VBAT_HOLD, GPIO_MODE_OUTPUT);
  gpio_set_level(PIN_VBAT_HOLD, 1);
}

static LGFX_WS154 lcd;

// What a wake test left behind for the next boot to report.
struct WakeNote {
  uint32_t magic;
  uint8_t  test;          // 0 none, 1 deep sleep, 2 RTC power-off
  uint32_t slept_s;
};
RTC_NOINIT_ATTR static WakeNote note;
static const uint32_t NOTE_MAGIC = 0x57533534;   // "WS54"

// ---------------------------------------------------------------- i2c helpers
static bool i2c_write(uint8_t dev, uint8_t reg, uint8_t val) {
  Wire.beginTransmission(dev);
  Wire.write(reg);
  Wire.write(val);
  return Wire.endTransmission() == 0;
}

static bool i2c_read(uint8_t dev, uint8_t reg, uint8_t *buf, size_t n) {
  Wire.beginTransmission(dev);
  Wire.write(reg);
  if (Wire.endTransmission(false) != 0) return false;
  if (Wire.requestFrom(dev, (uint8_t)n) != n) return false;
  for (size_t i = 0; i < n; i++) buf[i] = Wire.read();
  return true;
}

static void i2c_scan() {
  Serial.print("i2c:");
  for (uint8_t a = 1; a < 127; a++) {
    Wire.beginTransmission(a);
    if (Wire.endTransmission() == 0) Serial.printf(" 0x%02x", a);
  }
  Serial.println("   (expect 0x38 touch, 0x51 RTC, 0x70 SHTC3, 0x18 ES8311)");
}

// ---------------------------------------------------------------- touch
// FT6336: 0x02 TD_STATUS (points), 0x03..0x06 P1 XH XL YH YL,
// 0xA4 G_MODE (0 = INT held low while touched, which a level wake needs),
// 0x86 CTRL (1 = drop to monitor mode when idle), 0x87 seconds to that.
static void touch_reset() {
  gpio_set_direction(PIN_TOUCH_RST, GPIO_MODE_OUTPUT);
  gpio_set_level(PIN_TOUCH_RST, 0);
  delay(10);
  gpio_set_level(PIN_TOUCH_RST, 1);
  delay(200);   // FT6336 needs ~200 ms after reset before it answers
}

static void touch_setup() {
  i2c_write(I2C_TOUCH, 0xA4, 0x00);
  i2c_write(I2C_TOUCH, 0x86, 0x01);
  i2c_write(I2C_TOUCH, 0x87, 0x02);
  uint8_t id[2] = {0, 0};
  i2c_read(I2C_TOUCH, 0xA8, id, 1);      // vendor id
  i2c_read(I2C_TOUCH, 0xA3, id + 1, 1);  // chip id
  Serial.printf("touch: vendor 0x%02x chip 0x%02x\n", id[0], id[1]);
}

static TouchPoint touch_read() {
  uint8_t b[5];
  TouchPoint t = {false, 0, 0};
  if (!i2c_read(I2C_TOUCH, 0x02, b, 5)) return t;
  if ((b[0] & 0x0F) == 0) return t;
  t.down = true;
  t.x = ((b[1] & 0x0F) << 8) | b[2];
  t.y = ((b[3] & 0x0F) << 8) | b[4];
  return t;
}

// ---------------------------------------------------------------- battery, RTC
static int battery_mv() {
  uint32_t sum = 0;
  for (int i = 0; i < 16; i++) sum += analogReadMilliVolts(PIN_BAT_ADC);
  return (int)(sum / 16) * 2;
}

// PCF85063 countdown timer: 0x10 value, 0x11 mode (1 Hz, enable, interrupt,
// INT follows the flag), 0x01 Control_2 (TF bit 3; COF 111 = CLKOUT off).
static bool rtc_timer(uint8_t seconds) {
  bool ok = i2c_write(I2C_RTC, 0x11, 0x00);   // stop the timer first
  ok &= i2c_write(I2C_RTC, 0x01, 0x07);       // clear AF/TF, CLKOUT off
  ok &= i2c_write(I2C_RTC, 0x10, seconds);
  ok &= i2c_write(I2C_RTC, 0x11, (2 << 3) | 0x04 | 0x02);
  return ok;
}

static void rtc_timer_clear() {
  i2c_write(I2C_RTC, 0x11, 0x00);
  i2c_write(I2C_RTC, 0x01, 0x07);
}

// ---------------------------------------------------------------- panel
static void draw_pattern(const char *title) {
  lcd.startWrite();
  lcd.fillScreen(TFT_WHITE);
  lcd.setTextColor(TFT_BLACK, TFT_WHITE);
  lcd.setFont(&fonts::DejaVu12);
  lcd.drawString("TL", 2, 2);
  lcd.drawRightString("TR", 197, 2);
  lcd.drawString("BL", 2, 184);
  lcd.drawRightString("BR", 197, 184);
  lcd.drawRect(0, 0, 200, 200, TFT_BLACK);
  lcd.drawFastVLine(100, 20, 160, TFT_BLACK);
  lcd.setFont(&fonts::DejaVu18);
  lcd.drawCenterString(title, 100, 24);
  lcd.setFont(&fonts::DejaVu72);
  lcd.drawCenterString("123", 100, 70);
  lcd.endWrite();
}

static uint32_t timed_display() {
  uint32_t t = millis();
  lcd.display();
  lcd.waitDisplay();
  return millis() - t;
}

static void test_panel() {
  lcd.setEpdMode(epd_mode_t::epd_quality);
  draw_pattern("quality");
  Serial.printf("panel: quality refresh %lu ms. Check: TL top left, text the right way round, no mirror\n",
                (unsigned long)timed_display());
}

// Ten alternating fast redraws, as a toggle session would do, then one
// quality refresh: is the quality refresh alone enough to clear the ghosts?
static void test_ghosting() {
  lcd.setEpdMode(epd_mode_t::epd_fastest);
  for (int i = 0; i < 10; i++) {
    lcd.startWrite();
    lcd.fillScreen(TFT_WHITE);
    lcd.setFont(&fonts::DejaVu72);
    lcd.drawCenterString(i % 2 ? "88" : "41", 100, 60);
    lcd.endWrite();
    Serial.printf("panel: fast %d: %lu ms\n", i, (unsigned long)timed_display());
  }
  Serial.println("panel: look at the ghosts now; quality refresh in 5 s");
  delay(5000);
  lcd.setEpdMode(epd_mode_t::epd_quality);
  draw_pattern("after ghosts");
  Serial.printf("panel: quality %lu ms. Ghosts left? Then the port keeps a clear per wake\n",
                (unsigned long)timed_display());
}

// ---------------------------------------------------------------- touch test
static void test_touch(uint32_t seconds) {
  Serial.printf("touch: %lu s. Tap left, tap right, hold; tap the TL corner once to check orientation\n",
                (unsigned long)seconds);
  GestureState g = {};
  uint32_t end = millis() + seconds * 1000;
  bool last_down = false;
  while ((int32_t)(end - millis()) > 0) {
    TouchPoint t = touch_read();
    if (t.down && !last_down) Serial.printf("touch: down at x %d y %d (INT %d)\n", t.x, t.y, gpio_get_level(PIN_TOUCH_INT));
    last_down = t.down;
    Gesture e = gesture_step(g, t, millis());
    if (e != G_NONE) Serial.printf("touch: %s\n", gesture_name(e));
    delay(20);
  }
  Serial.println("touch: done");
}

// ---------------------------------------------------------------- sleep tests
static void hold_latch_in_sleep() {
  rtc_gpio_hold_en(PIN_VBAT_HOLD);   // as Waveshare's 12_RTC_Sleep_Test
}

// Deep sleep with the wake sources the port wants: touch INT, the RTC INT,
// PWR and BOOT, all low-active via ext1. The panel and audio rails are
// switched off for the sleep, as the port would; touch stays up (monitor
// mode), or a tap could not wake the board.
static void test_deep_sleep(uint32_t seconds, bool rtc_wake) {
  lcd.sleep();
  gpio_set_level(PIN_EPD_PWR, 1);
  gpio_set_level(PIN_AUDIO_PWR, 1);
  uint64_t mask = (1ULL << PIN_TOUCH_INT) | (1ULL << PIN_BTN_PWR) | (1ULL << PIN_BTN_BOOT);
  if (rtc_wake) {
    rtc_timer(seconds);
    mask |= 1ULL << PIN_RTC_INT;
  } else {
    esp_sleep_enable_timer_wakeup((uint64_t)seconds * 1000000ULL);
  }
  for (gpio_num_t p : {PIN_TOUCH_INT, PIN_BTN_PWR, PIN_BTN_BOOT, PIN_RTC_INT}) {
    if (gpio_get_level(p) == 0) Serial.printf("sleep: GPIO%d is LOW already, the board would wake at once\n", p);
    rtc_gpio_pullup_en(p);
    rtc_gpio_pulldown_dis(p);
  }
  esp_sleep_pd_config(ESP_PD_DOMAIN_RTC_PERIPH, ESP_PD_OPTION_ON);   // keeps the pull-ups
  esp_sleep_enable_ext1_wakeup_io(mask, ESP_EXT1_WAKEUP_ANY_LOW);
  note = {NOTE_MAGIC, 1, seconds};
  Serial.printf("sleep: deep sleep %lu s (%s), measure the current now; tap or press to wake early\n",
                (unsigned long)seconds, rtc_wake ? "RTC INT" : "ESP timer");
  Serial.flush();
  hold_latch_in_sleep();
  esp_deep_sleep_start();
}

// The Core Ink's low-battery path and its "off between polls" option need
// this: switch the board off, have the RTC switch it back on. Waveshare
// does not say whether RTC INT reaches the power circuit; this finds out.
// On USB the board stays powered and nothing seems to happen.
static void test_rtc_power_on(uint8_t seconds) {
  if (!rtc_timer(seconds)) { Serial.println("rtc: no answer at 0x51"); return; }
  note = {NOTE_MAGIC, 2, seconds};
  Serial.printf("rtc: timer %u s armed, switching off now (battery only!)\n", seconds);
  Serial.flush();
  gpio_hold_dis(PIN_VBAT_HOLD);
  rtc_gpio_hold_dis(PIN_VBAT_HOLD);
  gpio_set_level(PIN_VBAT_HOLD, 0);
  delay(3000);
  Serial.println("rtc: still powered (USB?). Unplug USB and repeat on battery");
  rtc_timer_clear();
}

static void power_off() {
  Serial.println("power: latch low, the board should go dark (battery only); measure the off current");
  Serial.flush();
  gpio_hold_dis(PIN_VBAT_HOLD);
  rtc_gpio_hold_dis(PIN_VBAT_HOLD);
  gpio_set_level(PIN_VBAT_HOLD, 0);
  delay(3000);
  Serial.println("power: still on: USB power keeps it up");
}

// ---------------------------------------------------------------- report
static void report_wake(uint32_t boot_ms) {
  // Read the touch first: does the finger that woke the board still show?
  TouchPoint t = touch_read();
  uint32_t touch_ms = millis();
  esp_sleep_wakeup_cause_t cause = esp_sleep_get_wakeup_cause();
  Serial.printf("\nboot: reset reason %d, wake cause %d, at %lu ms\n",
                (int)esp_reset_reason(), (int)cause, (unsigned long)boot_ms);
  if (cause == ESP_SLEEP_WAKEUP_EXT1) {
    uint64_t st = esp_sleep_get_ext1_wakeup_status();
    Serial.printf("wake: ext1 pins 0x%llx:%s%s%s%s\n", st,
                  st & (1ULL << PIN_TOUCH_INT) ? " touch" : "",
                  st & (1ULL << PIN_RTC_INT) ? " RTC" : "",
                  st & (1ULL << PIN_BTN_PWR) ? " PWR" : "",
                  st & (1ULL << PIN_BTN_BOOT) ? " BOOT" : "");
    Serial.printf("wake: touch read at %lu ms: %s x %d y %d\n", (unsigned long)touch_ms,
                  t.down ? "finger still down" : "no touch any more", t.x, t.y);
  }
  if (note.magic == NOTE_MAGIC && note.test == 2)
    Serial.printf("rtc: back after the power-off test (%lu s): RTC INT can power the board on\n",
                  (unsigned long)note.slept_s);
  note.magic = 0;
  rtc_timer_clear();
}

static void menu() {
  Serial.println(
      "\nws154 bring-up\n"
      "  p  panel: quality refresh, orientation, timing\n"
      "  g  panel: 10 fast redraws, then quality (ghosting)\n"
      "  t  touch: 20 s of taps and long presses\n"
      "  b  battery voltage\n"
      "  i  i2c scan\n"
      "  s  deep sleep 20 s, ESP timer (wake on touch/PWR/BOOT too)\n"
      "  r  deep sleep 20 s, woken by the RTC INT\n"
      "  o  power off, RTC switches it on after 20 s (battery only)\n"
      "  x  power off (battery only)\n");
}

void setup() {
  uint32_t boot_ms = millis();
  rtc_gpio_hold_dis(PIN_VBAT_HOLD);
  gpio_set_level(PIN_VBAT_HOLD, 1);
  Wire.begin(PIN_I2C_SDA, PIN_I2C_SCL, 400000);
  Serial.begin(115200);
  uint32_t wait = millis();
  while (!Serial && millis() - wait < 3000) delay(10);   // USB CDC enumerates after a wake

  for (gpio_num_t p : {PIN_EPD_PWR, PIN_AUDIO_PWR}) {
    gpio_set_direction(p, GPIO_MODE_OUTPUT);
  }
  gpio_set_level(PIN_EPD_PWR, 0);     // panel rail on
  gpio_set_level(PIN_AUDIO_PWR, 1);   // audio off: no speaker test yet
  for (gpio_num_t p : {PIN_TOUCH_INT, PIN_RTC_INT, PIN_BTN_PWR, PIN_BTN_BOOT}) {
    rtc_gpio_deinit(p);
    pinMode(p, INPUT_PULLUP);
  }

  report_wake(boot_ms);
  touch_reset();
  touch_setup();

  uint32_t t = millis();
  bool ok = lcd.init_no_clear();
  Serial.printf("panel: init %s in %lu ms\n", ok ? "ok" : "FAILED", (unsigned long)(millis() - t));
  Serial.printf("battery: %d mV\n", battery_mv());
  menu();
}

void loop() {
  if (!Serial.available()) { delay(20); return; }
  switch (Serial.read()) {
    case 'p': test_panel(); break;
    case 'g': test_ghosting(); break;
    case 't': test_touch(20); break;
    case 'b': Serial.printf("battery: %d mV\n", battery_mv()); break;
    case 'i': i2c_scan(); break;
    case 's': test_deep_sleep(20, false); break;
    case 'r': test_deep_sleep(20, true); break;
    case 'o': test_rtc_power_on(20); break;
    case 'x': power_off(); break;
    case '\n': case '\r': break;
    default: menu();
  }
}
