# Contributing to MSI RGB Control

Thank you for your interest in contributing to **MSI RGB Control**! Contributions of all kinds — bug fixes, new keyboard layouts, hardware test reports, UI polish, and documentation improvements — are welcome.

## Development Setup

1. Fork and clone the repository:
   ```bash
   git clone https://github.com/fhrrrzy/msi-rgb-control.git
   cd msi-rgb-control
   ```
2. Install system dependencies (Ubuntu/Debian):
   ```bash
   sudo apt install python3-gi python3-gi-cairo gir1.2-gtk-4.0 gir1.2-adw-1 libhidapi-hidraw0
   ```
3. Run the app directly from source:
   ```bash
   python3 -m msi_rgb_control.app
   ```
4. Run the test suite:
   ```bash
   python3 -m unittest discover -s tests -v
   ```

## Guidelines

- **Keep dependencies minimal:** Prefer Python standard library + GTK 4 / Libadwaita / Cairo so the app stays lightweight and easy to package across Linux distributions.
- **No GTK/Pango warnings:** Test launching the app from a terminal and verify there are no console warnings or tracebacks.
- **Escape Pango markup:** In `Adw.ActionRow` / `Adw.PreferencesGroup` titles and subtitles, escape `&` as `&amp;`.
- **Add tests for logic changes:** Any changes to `msi_rgb_control/controller.py` (calibration math, hex formatting, CLI argument building, state persistence) should include unit tests in `tests/test_controller.py`.

## Reporting Hardware Compatibility

If you test MSI RGB Control on a laptop model not listed in `README.md`, please open a **Hardware Support** issue with:
- Laptop model (`cat /sys/class/dmi/id/product_name`)
- SteelSeries USB ID (`lsusb | grep -i steelseries`)
- Whether static color, presets, and sleep/wake restore work

## Pull Request Process

1. Create a feature branch from `main` (`git checkout -b feat/my-feature`).
2. Make focused, clean commits.
3. Verify tests pass (`python3 -m unittest discover -s tests -v`).
4. Open a Pull Request describing the change and include a screenshot if modifying the UI.
