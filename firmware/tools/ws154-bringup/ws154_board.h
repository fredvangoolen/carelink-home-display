// Waveshare ESP32-S3-Touch-ePaper-1.54 (V2): pins and the panel driver.
//
// Pins from Waveshare's own example code (github.com/waveshareteam/
// ESP32-S3-ePaper-1.54, 02_Example/*/V2 user_config.h); the docs list none.
// Everything here is unverified on hardware until the bring-up sketch has
// run: see docs/port-waveshare-s3-154.md, "Bring-up checks".
#pragma once
#include <M5GFX.h>
#include <lgfx/v1/panel/Panel_GDEW0154D67.hpp>

// e-paper, SPI (no MISO)
static const int PIN_EPD_SCK  = 12;
static const int PIN_EPD_MOSI = 13;
static const int PIN_EPD_CS   = 11;
static const int PIN_EPD_DC   = 10;
static const int PIN_EPD_RST  = 9;
static const int PIN_EPD_BUSY = 8;

// power switches. EPD and audio are active LOW (Waveshare: POWEER_EPD_ON
// writes 0), the battery latch active HIGH (VBAT_POWER_ON writes 1).
static const gpio_num_t PIN_EPD_PWR   = GPIO_NUM_6;
static const gpio_num_t PIN_AUDIO_PWR = GPIO_NUM_42;
static const gpio_num_t PIN_VBAT_HOLD = GPIO_NUM_17;   // the Core Ink's GPIO12

// I2C: RTC PCF85063 (0x51), SHTC3 (0x70), touch FT6336 (0x38)
static const int PIN_I2C_SDA = 47;
static const int PIN_I2C_SCL = 48;
static const uint8_t I2C_RTC   = 0x51;
static const uint8_t I2C_SHTC3 = 0x70;
static const uint8_t I2C_TOUCH = 0x38;

// interrupts and buttons, all low-active and all RTC-capable on the S3
static const gpio_num_t PIN_TOUCH_INT = GPIO_NUM_21;
static const gpio_num_t PIN_TOUCH_RST = GPIO_NUM_7;
static const gpio_num_t PIN_RTC_INT   = GPIO_NUM_5;
static const gpio_num_t PIN_BTN_PWR   = GPIO_NUM_18;
static const gpio_num_t PIN_BTN_BOOT  = GPIO_NUM_0;

// battery: ADC1 channel 3 (GPIO4) behind a 1:2 divider (Waveshare's
// port_adc.cpp: calibrated mV * 2)
static const int PIN_BAT_ADC = 4;

// The panel answers the SSD1681 command set (SWRESET 0x12, 0x22/0x20
// update), the controller of the GDEW0154D67 that M5GFX already drives on
// later Core Ink lots. Reusing that driver keeps screens.cpp unchanged:
// it draws on LovyanGFX&, the base of this class too.
class LGFX_WS154 : public lgfx::LGFX_Device {
  lgfx::Panel_GDEW0154D67 _panel;
  lgfx::Bus_SPI _bus;
public:
  LGFX_WS154() {
    auto b = _bus.config();
    b.spi_host   = SPI2_HOST;
    b.spi_mode   = 0;
    b.freq_write = 20000000;
    b.freq_read  = 8000000;
    b.spi_3wire  = true;          // no MISO: reads would go over MOSI
    b.use_lock   = true;
    b.dma_channel = SPI_DMA_CH_AUTO;
    b.pin_sclk = PIN_EPD_SCK;
    b.pin_mosi = PIN_EPD_MOSI;
    b.pin_miso = -1;
    b.pin_dc   = PIN_EPD_DC;
    _bus.config(b);
    _panel.setBus(&_bus);

    auto p = _panel.config();
    p.pin_cs   = PIN_EPD_CS;
    p.pin_rst  = PIN_EPD_RST;
    p.pin_busy = PIN_EPD_BUSY;
    p.panel_width   = 200;
    p.panel_height  = 200;
    p.memory_width  = 200;
    p.memory_height = 200;
    p.offset_x = 0;
    p.offset_y = 0;
    p.offset_rotation = 0;        // check: Waveshare's data entry mode is 0x01, M5GFX's 0x03
    p.readable = false;
    p.bus_shared = false;
    _panel.config(p);
    setPanel(&_panel);
  }
  // Reset the controller (it sleeps between wakes) without the white
  // clear that init() does: the wake path when one quality refresh is
  // enough to keep ghosts away, which the bring-up checks.
  bool init_no_clear() { return init_impl(true, false); }
};
