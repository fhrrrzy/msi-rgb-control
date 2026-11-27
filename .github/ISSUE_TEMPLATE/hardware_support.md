---
name: Hardware Support Report
about: Report compatibility results for an MSI laptop model
title: "[Hardware]: "
labels: hardware
---

## Hardware Details
- **Laptop Model:** (`cat /sys/class/dmi/id/product_name`)
- **SteelSeries USB ID:** (`lsusb | grep -i steelseries`)
- **`msi-perkeyrgb` Model Flag Used:** (e.g. `GS75`, `GS65`, `GE63`)

## Test Results
- [ ] Static Color works
- [ ] Hardware Presets work
- [ ] Brightness scaling works
- [ ] White-balance calibration works
- [ ] Auto-restore on boot / sleep-wake works

## Notes
Any quirks (e.g. channel order, white balance bias, keymap differences).
