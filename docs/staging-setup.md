# What your own computer needs to stage a set

No development environment: a terminal, used carefully.

## For the Pi

Everything is installed *on the Pi* by `provision.sh`
([runbook](runbook.md)). Your computer needs:

- **Raspberry Pi Imager** (raspberrypi.com/software);
- **an SSH key**: `ssh-keygen -t ed25519` (PowerShell, Terminal or a
  shell); Imager asks for the `.pub` file, the other never leaves your
  computer;
- **a Raspberry Pi ID** with two-factor on (connect.raspberrypi.com);
- for the setup hotspot's label, `appliance/make-label.sh`: bash with
  `qrencode` or [`uv`](https://docs.astral.sh/uv/) (on Windows: Git Bash).

## Flashing a display

The [browser flasher](https://fredvangoolen.github.io/carelink-home-display/)
(Chrome or Edge, a USB-C data cable): choose *do not erase* to update a
display in use with its settings kept. A fork's releases get their own page
at `https://<owner>.github.io/carelink-home-display/`.

Without it, the four `.bin` files of a
[release](https://github.com/fredvangoolen/carelink-home-display/releases/latest):

```bash
esptool.py --chip esp32 --baud 921600 write_flash \
  0x1000 bootloader.bin 0x8000 partitions.bin 0xe000 boot_app0.bin 0x10000 firmware.bin
```

(`erase_flash` first to wipe the settings too.) Check the version on
*Device & Network*. For the bench cycle, the flasher's "Logs & Console" or
any serial terminal at 115200 baud.

## Building the firmware

Only to change it or for a test build ([testing.md](testing.md)). With
[`arduino-cli`](https://arduino.github.io/arduino-cli/) and exactly these
versions (the CI's, `.github/workflows/firmware.yml`):

```bash
arduino-cli core update-index
arduino-cli core install esp32:esp32@3.3.11
arduino-cli lib install --no-deps M5GFX@0.2.28 M5Unified@0.2.21 ArduinoJson@7.4.3

FQBN=esp32:esp32:m5stack_coreink:PartitionScheme=huge_app
arduino-cli compile --fqbn "$FQBN" --upload -p <port> firmware/minimed-coreink
arduino-cli monitor -p <port> --config baudrate=115200
```

## Making a release

1. Set `VERSION_STR` in `firmware/minimed-coreink/screens.h`; flash and
   verify that build.
2. Commit, tag `v<VERSION_STR>`, push the tag. The workflow refuses a
   mismatch, else builds the release and updates the flasher (needs
   *Settings → Pages → Source: GitHub Actions*).
