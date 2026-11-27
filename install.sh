#!/usr/bin/env bash
set -euo pipefail

REPO_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"

sudo tee /usr/local/bin/keyboard-backlight-gui > /dev/null << EOF
#!/usr/bin/env bash
exec python3 "$REPO_DIR/msi_rgb_control/app.py" "\$@"
EOF
sudo chmod +x /usr/local/bin/keyboard-backlight-gui

sudo tee /usr/share/applications/keyboard-backlight.desktop > /dev/null << 'EOF'
[Desktop Entry]
Name=Keyboard Backlight
Comment=Control MSI SteelSeries RGB Keyboard Backlight
Exec=/usr/local/bin/keyboard-backlight-gui
Icon=preferences-desktop-keyboard
Terminal=false
Type=Application
Categories=Settings;HardwareSettings;Utility;
Keywords=rgb;keyboard;backlight;msi;steelseries;lighting;
StartupWMClass=id.my.waterflai.MsiRgbControl
EOF

sudo update-desktop-database /usr/share/applications
echo "Installed keyboard-backlight-gui -> $REPO_DIR/msi_rgb_control/app.py"
