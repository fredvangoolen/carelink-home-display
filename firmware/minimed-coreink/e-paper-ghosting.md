# E-paper ghosting: background

Notes on why the Core Ink's panel ghosts, gathered on 2026-12-02 after
the no-clear test failed ([README](README.md), "The panel needs a clear on
every wake"). Most of this is general e-paper knowledge, not measured on
this board. What was checked in this project's code or on hardware is
marked as such.

Ghosting is what is left of the previous image. Some pigment particles
do not fully reach their new position, so a faint copy of the old content
stays visible. Whether that happens depends on how the controller drives
each pixel, and on the panel's history and temperature.

## Which panel

M5Stack changed the Core Ink's panel in a revision dated 2024-10-25:

| Panel | Controller | M5GFX driver |
|---|---|---|
| GDEW0154M09 (older) | UC8151-style (probably a JD79653A) | `Panel_GDEW0154M09` |
| GDEY0154D67 (newer) | SSD1681 | `Panel_GDEW0154D67` |

M5GFX (0.2.28, checked) reads the panel ID at `M5.begin()` and picks the
driver itself. Which panel the boards in this project have is **not known
yet**. The ideas below apply to both, but the register names and LUT
formats differ.

## How a pixel switches

Each microcapsule holds charged black and white particles in a liquid. The
controller applies a waveform: a series of frames, each driving the pixel
at +V, -V or 0 V (around +/-15 V). The waveforms are stored in a lookup
table (LUT), and the one used depends on the pixel's old and new state.
Ghosting appears whenever the charge in that waveform does not move the
particles all the way to their target.

## What affects ghosting

1. **Full versus partial refresh** (the biggest factor).
   - A full refresh flashes each pixel through black and white several
     times before its final state. That wipes out the pixel's history and
     leaves almost no ghost.
   - A partial (fast) refresh drives only the changed pixels, straight
     from old to new (about 0.24 s against 0.82 s for a full one). Some of
     the old image stays, and it builds up with each partial update.
   - The usual fix is a full refresh every 5-20 partials, plus one at boot
     and after a long idle period.
2. **LUT and waveform design.**
   - More frames, so more drive time, means less ghosting but a slower,
     more visible update.
   - "Shake" phases (quick back-and-forth pulses) free particles that have
     settled. Fast custom LUTs often skip them, which is why they ghost.
   - Lower drive voltages (VSH/VSL, VGH/VGL) leave more of the old image.
3. **DC balance.**
   - Over a full transition, voltage x time on a pixel should add up to
     about zero. If it does not, charge builds up in the material.
   - That ghosting does not clear with a single full refresh, and over
     time it can damage the panel for good.
   - Partial LUTs are often not DC-balanced, which is the main reason to
     limit how many run in a row. It is probably also why M5Stack advises
     against long-term frequent refreshes and recommends 15 s between
     them.
4. **Temperature.**
   - The liquid thickens in the cold, so the particles move more slowly.
   - The controller picks a LUT for the temperature band from its OTP
     memory, using an internal or external sensor. On the SSD1681, 0x18
     selects the sensor and 0x1A lets the host write the value.
   - Ghosting gets worse below the temperature the waveform was designed
     for (custom LUTs: about 20-25 °C), with a wrong reading (a sensor
     warmed by the ESP32, a hard-coded value), and below about 0 °C, which
     is out of spec.
5. **VCOM**, the offset on the front electrode.
   - Set wrong, it puts a DC bias on every pixel. The ghosting is then
     one-sided (white to black clears, black to white does not, or the
     reverse), and the image drifts slowly.
   - It is factory-set in OTP. Override it only with the panel's known
     value.
6. **Old-image buffer.**
   - For a partial update the controller compares an "old" and a "new"
     image buffer: DTM1/0x10 and DTM2/0x13 on the UC8151-style controller,
     RAM 0x26 and 0x24 on the SSD1681.
   - If "old" does not match what is really on the glass, the controller
     applies the wrong transition, and those pixels ghost or stick.
   - This happens after a deep sleep or power-off that lost the
     controller's RAM, after a reset without a redraw, or with a driver
     that writes only the "new" buffer.
   - After a wake, either do a full refresh or first rewrite "old" with
     what the screen shows.
7. **How long an image has stood.**
   - An image left for hours or days leaves a stronger imprint than one
     shown for a minute, because the particles settle against the capsule
     walls. A few black, white, black full cycles clear it better than one
     refresh.
   - Bistability is not perfect either: pixels that are not driven drift
     slowly (black fades toward grey).
8. **Power sequencing.**
   - Cutting power in the middle of an update, or skipping the
     controller's power-off (which discharges the charge pumps), can leave
     voltage on the pixels and burn in an image.
   - Wait for BUSY to go low, then send power-off or deep sleep before the
     ESP32 cuts power.
9. **Border waveform** (VBD on the SSD1681, CDI on UC8151-style
   controllers). Set badly, it leaves a ghosted or greyish frame around
   the edge.
10. **Fake greyscale.** The panel is 1-bit. Grey made with partial drive
    pulses stops the particles halfway, which is exactly what ghosts. Expect
    clearly more ghosting than in pure black and white.

The usual practice for the Core Ink:

- Do a full refresh at boot and after each wake from deep sleep. Use partial
  updates for small changes after that.
- Force a full refresh every ~10 partials, and at least every 15-30
  minutes.
- Keep the panel's temperature compensation and the factory LUTs.
- After a long static image, clear it with 2-3 black and white cycles first.
- Send power-off or deep sleep to the controller after each update.

With M5GFX or GxEPD2, items 6 and 8 are the library's business. In a
driver of one's own they cause most of the trouble.

## What this means here

- **This firmware already follows the usual practice.**
  - Every wake clears the panel (`clear_display = true`, ~1.9 s).
  - Redraws within a switch session are partial.
  - The panel is cleared at least every 5 minutes, at each poll.
- **What we saw.** Tens of redraws in a session barely ghost. One wake
  without the clear ghosted very visibly. Both fit items 6 and 7.
- **Item 6 is the likely cause, read from M5GFX 0.2.28's
  `Panel_GDEW0154M09.cpp`** (not tested on hardware).
  - `init()` sends the ESP32's fresh frame buffer as "new" (0x13), and the
    first transfer after that sends the same buffer as "old" (0x10).
  - So after a wake the controller takes the screen to be blank, whatever
    image the glass still holds from before the sleep.
  - Drawing over that image without the clear gives exactly the wrong
    transitions of item 6.
  - Within a session the buffers stay right, which is why redraws there
    are clean.
- **Untried idea, if the clear on a switch wake ever needs to go.**
  - After the wake, first draw the screen that is on the glass into the
    frame buffer and send it to the controller as "old", without a
    refresh. The firmware still has that screen: `rtc.snap` and the screen
    state are in RTC memory.
  - Only then draw the new screen.
  - That deals with item 6 but not item 7. After minutes of standing, the
    image may still need a full refresh now and then.
  - It needs a change to how M5GFX handles the panel, or a call
    underneath it. Try it only with the panel type known, and judge it by
    eye on hardware.
