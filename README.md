<div align="center">

# MSI RGB Control

**A modern native GTK 4 + Libadwaita studio app for SteelSeries per-key RGB keyboards on Linux.**

[![License: MIT](https://img.shields.io/badge/License-MIT-blue.svg)](LICENSE)
[![Python 3.10+](https://img.shields.io/badge/Python-3.10%2B-3776AB?logo=python&logoColor=white)](https://www.python.org/)
[![GTK 4 + Libadwaita](https://img.shields.io/badge/UI-GTK4%20%2B%20Libadwaita-4A86CF?logo=gnome&logoColor=white)](https://gnome.pages.gitlab.gnome.org/libadwaita/)
[![CI](https://github.com/fhrrrzy/msi-rgb-control/actions/workflows/ci.yml/badge.svg)](https://github.com/fhrrrzy/msi-rgb-control/actions/workflows/ci.yml)
[![Platform: Linux](https://img.shields.io/badge/Platform-Linux-FCC624?logo=linux&logoColor=black)](#requirements)

</div>

---

MSI laptops equipped with internal SteelSeries per-key RGB controllers (`1038:1122`) rely on the Windows-only SteelSeries GG software, leaving Linux users with uninitialized backlights or CLI-only workflows.

**MSI RGB Control** provides a fast, zero-bloat native GNOME desktop studio built around **Jakob's Law** — adopting the familiar two-pane lighting workflow of SteelSeries GG, Logitech G HUB, and Razer Synapse.

## Screenshots

### Static Color Studio
![Static Color Studio](docs/screenshots/studio-color.png)

### Hardware Animation Presets
![Hardware Animation Presets](docs/screenshots/studio-presets.png)

## Features

- **Two-Pane Studio Layout:** Left lighting inspector paired with a live top-down **virtual MSI keyboard canvas** featuring under-key glow, brightness dimming, and 30fps animated preset previews.
- **Inline 2D Color Spectrum & Hue Bar:** Drag-to-pick Saturation/Value pad and rainbow Hue bar with live `HEX` and `R, G, B` readouts, brightness slider, and quick color swatches — no modal color dialogs required.
- **Hardware Animation Presets:** One-click access to built-in SteelSeries controller effects (`default`, `aqua`, `chakra`, `disco`, `drain`, `freeway`, `rainbow-split`, `roulette`).
- **LED White-Balance & Channel Calibration:** Dedicated calibration dialog with per-channel **Red / Green / Blue gain sliders** to eliminate hardware LED color casts (such as purple-tinted white), plus a channel-order selector and raw channel diagnostic tests.
- **One-Click Boot, Login & Sleep Persistence:** Click **Save Default** in the header bar to automatically persist your calibrated lighting across cold boots (`systemd`), desktop logins (XDG autostart), and suspend/resume (`systemd/system-sleep`).
- **Native Wayland & HiDPI Support:** Built with GTK 4, Libadwaita, and Cairo — zero Electron overhead, crisp scaling, native dark mode.

## Hardware Compatibility

Targets MSI laptops with the internal **SteelSeries KLC** USB HID controller (`1038:1122`), verified on:

| Laptop Model | USB VID:PID | Static Color | Presets | Boot / Wake Restore |
| :--- | :--- | :---: | :---: | :---: |
| MSI Stealth 16 Mercedes-AMG (`A1VGG`) | `1038:1122` | Yes | Yes | Yes |
| MSI GS65 / GS75 / GE63 / GE75 / GL63 | `1038:1122` | Yes | Yes | Yes |

> Have another MSI laptop with `1038:1122`? Please open a [Hardware Support report](.github/ISSUE_TEMPLATE/hardware_support.md) so we can add it to the compatibility table!

## Requirements

### System Dependencies (Ubuntu / Debian)

```bash
sudo apt install python3-gi python3-gi-cairo gir1.2-gtk-4.0 gir1.2-adw-1 libhidapi-hidraw0
```

### Backend (`msi-perkeyrgb`)

MSI RGB Control communicates with the SteelSeries HID interface through [`msi-perkeyrgb`](https://github.com/Askannz/msi-perkeyrgb):

```bash
git clone https://github.com/Askannz/msi-perkeyrgb.git
cd msi-perkeyrgb
sudo pip install --break-system-packages .
sudo cp 99-msi-rgb.rules /etc/udev/rules.d/
sudo udevadm control --reload-rules && sudo udevadm trigger
```

## Installation

```bash
git clone https://github.com/fhrrrzy/msi-rgb-control.git
cd msi-rgb-control
./install.sh
```

This installs:
- `/usr/local/bin/keyboard-backlight-gui` (CLI launcher)
- `/usr/share/applications/keyboard-backlight.desktop` (GNOME application menu entry)

Launch **Keyboard Backlight** from your desktop application launcher, or run:

```bash
keyboard-backlight-gui &
```

### Run Without Installing

```bash
python3 -m msi_rgb_control.app
```

## Calibrating LED White Balance

Many laptop RGB LEDs have stronger Red/Blue diodes than Green, causing `#FFFFFF` or icy whites to appear purplish. To calibrate:

1. Click the **Settings / Gear** icon in the top bar to open **LED Calibration**.
2. Click **Preview White** to send `#FFFFFF` to the keyboard.
3. Lower **Red Gain** (e.g., to `55%–70%`) until your physical keys look neutral white.
4. Close the dialog and click **Save Default** to apply the calibrated color to boot, login, and wake hooks.

## Project Architecture

```text
msi-rgb-control/
├── msi_rgb_control/
│   ├── app.py          # GTK 4 + Libadwaita two-pane studio window & calibration dialog
│   ├── widgets.py      # Cairo-rendered 2D color spectrum & virtual keyboard canvas
│   └── controller.py   # Calibration math, state persistence, HID & systemd/autostart sync
├── tests/
│   └── test_controller.py
├── docs/screenshots/   # Application screenshots
├── install.sh          # Desktop entry & launcher installer
└── pyproject.toml
```

## Contributing

Contributions, bug reports, hardware compatibility tests, and PRs are welcome! Please read [CONTRIBUTING.md](CONTRIBUTING.md) and our [Code of Conduct](CODE_OF_CONDUCT.md) before getting started.

## Credits

- Built on top of [`Askannz/msi-perkeyrgb`](https://github.com/Askannz/msi-perkeyrgb) for SteelSeries HID packet communication.
- UI/UX inspired by SteelSeries GG, Logitech G HUB, Razer Synapse, and GNOME HIG.

## License

Licensed under the [MIT License](LICENSE).
