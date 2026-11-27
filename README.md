# MSI RGB Control

A modern native **GTK 4 + Libadwaita** desktop application for controlling per-key SteelSeries RGB keyboards (`1038:1122`) on MSI laptops running Linux (built on top of `msi-perkeyrgb`).

## Features

- **Native GNOME / Libadwaita UI** with HiDPI Wayland support and dark theme
- **Color Control:** Native GNOME color picker, hex entry, quick color swatches, power switch, and live debounced brightness slider
- **Hardware Presets:** One-click access to built-in SteelSeries animations (`default`, `aqua`, `chakra`, `disco`, `drain`, `freeway`, `rainbow-split`, `roulette`)
- **LED Calibration:** Per-channel white-balance gain sliders (Red / Green / Blue) to correct hardware LED color casts (e.g. purple-tinted white), plus channel-order selector and raw channel diagnostic buttons
- **One-Click Persistence:** "Save Default" updates systemd boot service, suspend/resume hook, and GNOME session autostart in one click

## Requirements

- `msi-perkeyrgb` installed at `/usr/local/bin/msi-perkeyrgb` with udev rules for `1038:1122`
- Python 3 + `python3-gi`, `gir1.2-gtk-4.0`, `gir1.2-adw-1`

## Run & Install

```bash
# Run directly
python3 -m msi_rgb_control.app

# Install system launcher + desktop entry
./install.sh
```
