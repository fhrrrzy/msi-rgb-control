# MSI RGB Control

A modern native **GTK 4 + Libadwaita** desktop studio app for controlling per-key SteelSeries RGB keyboards (`1038:1122`) on MSI laptops running Linux (built on top of [`msi-perkeyrgb`](https://github.com/Askannz/msi-perkeyrgb)).

Designed around **Jakob's Law** using the familiar two-pane studio workflow of SteelSeries GG, Logitech G HUB, and Razer Synapse.

## Features

- **Two-Pane Studio Layout:** Left control inspector + right live top-down virtual MSI Stealth 16 keyboard canvas with backlit keycap glow and 30fps animated preset previews
- **Inline 2D Color Spectrum + Hue Bar:** Drag-to-pick Saturation/Value pad and rainbow Hue bar with live `HEX` and `R, G, B` readout, brightness slider, and quick swatches
- **Hardware Presets:** One-click access to built-in SteelSeries animations (`default`, `aqua`, `chakra`, `disco`, `drain`, `freeway`, `rainbow-split`, `roulette`)
- **LED Calibration Dialog:** Per-channel white-balance gain sliders (Red / Green / Blue) to correct hardware LED color casts (e.g. purple-tinted white), plus channel-order selector and raw channel diagnostic buttons
- **One-Click Persistence:** **Save Default** writes your calibrated lighting state to systemd boot service, suspend/resume sleep hook, and GNOME session autostart

## Requirements

- Linux desktop with GTK 4, Libadwaita, and Cairo (`python3-gi`, `python3-gi-cairo`, `gir1.2-gtk-4.0`, `gir1.2-adw-1`)
- [`msi-perkeyrgb`](https://github.com/Askannz/msi-perkeyrgb) installed at `/usr/local/bin/msi-perkeyrgb` with udev rules for `1038:1122`

## Quick Start

```bash
# Run directly
python3 -m msi_rgb_control.app

# Install launcher (/usr/local/bin/keyboard-backlight-gui) + GNOME app menu entry
./install.sh
```

## License

MIT
