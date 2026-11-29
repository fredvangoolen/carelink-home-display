# Child mode (idea, not built)

Status: **an idea for a future feature, noted 2026-11-29.** Nothing of it is
in the firmware yet.

For a young child who cannot read a glucose value yet, the main screen could
show a figure whose mood says where the value stands: happy in range, angry
when high, sad when low. The figure is Carrot, the cat from the webcomic
Pepper&Carrot, as simplified 1-bit line art in three moods:

| File | Mood | When |
|---|---|---|
| [`img/carrot_happy_in_range.svg`](img/carrot_happy_in_range.svg) (`.png`) | happy | in range |
| [`img/carrot_angry_high.svg`](img/carrot_angry_high.svg) (`.png`) | angry | high glucose |
| [`img/carrot_sad_low.svg`](img/carrot_sad_low.svg) (`.png`) | sad | low glucose |
| [`img/carrot_preview.png`](img/carrot_preview.png) | the three side by side | |

![The three moods: happy, angry, sad](img/carrot_preview.png)

The drawings are 400 x 400, black on white; the PNGs are 1-bit, as the
Core Ink's panel is. Licence and credit: see "The drawings" below.

## Points to settle before building it

- **Thresholds.** The display's own bands are the obvious start: below 70
  sad, above 180 angry, in between happy (the white-on-black reading uses the
  same 70 and 180; see [display-messages.md](display-messages.md)). Whether a
  child's set wants
  other limits is for the parents and their care team.
- **Never a happy cat on old or missing data.** A cheerful figure over a
  reading that is 30 minutes old, or with no reading at all, says "all is
  well" when nobody knows. The figure should only show over a current
  reading; with a stale reading, no sensor data, a link fault or an alarm,
  the main screen should fall back to its normal messages (or a fourth,
  neutral picture). This is the main safety question of the feature.
- **Number or not.** Keep the value small beside the figure, for the adults
  in the room, or leave it out. A trend arrow probably stays.
- **Alarms.** The pump's alarm banner and the beep must keep their place.
- **Where it is switched on.** A setting on the setup page (per display), off
  by default, so a household chooses it.
- **Room on the panel.** 200 x 200 pixels: the figure at about 120 px plus a
  status line fits; the drawings scale down from 400 px, and should be
  checked by eye on the panel, as thin lines may break up at that size.
- **Storage.** Three 1-bit bitmaps at 120 x 120 are about 1.8 KB each in
  flash; no file system needed.
- **The desktop app and the live page** could show the same figure; the
  shared rules in CLAUDE.md would then cover it.

## The drawings

Derived from Carrot in [Pepper&Carrot](https://www.peppercarrot.com) by
David Revoy, licensed
[CC BY 4.0](https://creativecommons.org/licenses/by/4.0/); redrawn as
simplified 1-bit line art in three moods. Each SVG carries this notice in a
comment. CC BY asks for credit wherever the drawings are shown: in the docs,
and once the feature exists, on the display or in its documentation
(for example on the *Device & Network* screen or the handout).
