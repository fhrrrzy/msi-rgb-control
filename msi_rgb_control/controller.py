"""Backend controller for MSI SteelSeries per-key RGB keyboards."""

from __future__ import annotations

import json
import subprocess
from dataclasses import asdict, dataclass, field
from pathlib import Path

CONFIG_DIR = Path.home() / ".config" / "msi-rgb-control"
CONFIG_FILE = CONFIG_DIR / "config.json"
AUTOSTART_FILE = Path.home() / ".config" / "autostart" / "keyboard-backlight.desktop"
SYSTEMD_SERVICE = Path("/etc/systemd/system/keyboard-backlight.service")
SLEEP_HOOK = Path("/lib/systemd/system-sleep/keyboard-backlight")
MSI_BIN = "/usr/local/bin/msi-perkeyrgb"

CHANNEL_ORDERS = ["RGB", "GRB", "BGR", "RBG", "GBR", "BRG"]

PRESETS = [
    ("Default", "default", "Factory SteelSeries dynamic wave"),
    ("Aqua", "aqua", "Flowing ocean blue and teal tones"),
    ("Chakra", "chakra", "Warm energetic spectrum shift"),
    ("Disco", "disco", "Vibrant multi-color party strobe"),
    ("Drain", "drain", "Cascading color drain effect"),
    ("Freeway", "freeway", "Fast-moving neon light trails"),
    ("Rainbow Split", "rainbow-split", "Mirrored rainbow across keys"),
    ("Roulette", "roulette", "Spinning color wheel animation"),
]

PALETTE = [
    ("Ice White", "#c8f5ff"),
    ("Pure White", "#ffffff"),
    ("Warm White", "#ffecd2"),
    ("Sky Blue", "#4db8ff"),
    ("Ocean Blue", "#0088ff"),
    ("Cyan", "#00f0ff"),
    ("Mint", "#00ff99"),
    ("Amber", "#ff9d00"),
    ("Coral Red", "#ff3b30"),
    ("Violet", "#a855f7"),
]


@dataclass
class Calibration:
    channel_order: str = "RGB"
    red_gain: float = 0.65
    green_gain: float = 1.0
    blue_gain: float = 1.0


@dataclass
class AppState:
    model: str = "GS75"
    enabled: bool = True
    mode: str = "color"  # "color" | "preset"
    color: str = "#c8f5ff"
    brightness: int = 100
    preset: str = "default"
    calibration: Calibration = field(default_factory=Calibration)

    @classmethod
    def load(cls) -> "AppState":
        if not CONFIG_FILE.exists():
            return cls()
        try:
            raw = json.loads(CONFIG_FILE.read_text(encoding="utf-8"))
            cal_raw = raw.get("calibration", {})
            cal = Calibration(
                channel_order=cal_raw.get("channel_order", "RGB"),
                red_gain=float(cal_raw.get("red_gain", 0.65)),
                green_gain=float(cal_raw.get("green_gain", 1.0)),
                blue_gain=float(cal_raw.get("blue_gain", 1.0)),
            )
            return cls(
                model=raw.get("model", "GS75"),
                enabled=bool(raw.get("enabled", True)),
                mode=raw.get("mode", "color"),
                color=raw.get("color", "#c8f5ff"),
                brightness=int(raw.get("brightness", 100)),
                preset=raw.get("preset", "default"),
                calibration=cal,
            )
        except Exception:
            return cls()

    def save(self) -> None:
        CONFIG_DIR.mkdir(parents=True, exist_ok=True)
        CONFIG_FILE.write_text(
            json.dumps(asdict(self), indent=2), encoding="utf-8"
        )


def compute_hardware_hex(
    hex_color: str, brightness_pct: int, cal: Calibration
) -> str:
    """Apply brightness scaling, white-balance gains, and channel order."""
    clean = hex_color.lstrip("#")
    if len(clean) != 6:
        clean = "ffffff"

    r = int(clean[0:2], 16)
    g = int(clean[2:4], 16)
    b = int(clean[4:6], 16)

    scale = max(0.0, min(1.0, brightness_pct / 100.0))
    channels = {
        "R": min(255, max(0, int(round(r * scale * cal.red_gain)))),
        "G": min(255, max(0, int(round(g * scale * cal.green_gain)))),
        "B": min(255, max(0, int(round(b * scale * cal.blue_gain)))),
    }

    order = cal.channel_order if cal.channel_order in CHANNEL_ORDERS else "RGB"
    c0, c1, c2 = channels[order[0]], channels[order[1]], channels[order[2]]
    return f"{c0:02x}{c1:02x}{c2:02x}"


def run_msi_cmd(args: list[str]) -> bool:
    try:
        res = subprocess.run(
            [MSI_BIN, *args],
            capture_output=True,
            text=True,
            timeout=5,
        )
        return res.returncode == 0
    except Exception:
        return False


def apply_raw_hex(hex_6: str, model: str = "GS75") -> bool:
    return run_msi_cmd(["-m", model, "-s", hex_6.lstrip("#").lower()])


def apply_state(state: AppState) -> tuple[bool, str]:
    """Apply current AppState to the keyboard. Returns (ok, hardware_hex_or_preset)."""
    if not state.enabled:
        ok = run_msi_cmd(["-d"])
        return ok, "off"

    if state.mode == "preset":
        ok = run_msi_cmd(["-m", state.model, "-p", state.preset])
        return ok, state.preset

    hw_hex = compute_hardware_hex(state.color, state.brightness, state.calibration)
    ok = apply_raw_hex(hw_hex, state.model)
    return ok, hw_hex


def build_cli_args(state: AppState) -> str:
    if not state.enabled:
        return "-d"
    if state.mode == "preset":
        return f"-m {state.model} -p {state.preset}"
    hw_hex = compute_hardware_hex(state.color, state.brightness, state.calibration)
    return f"-m {state.model} -s {hw_hex}"


def save_boot_defaults(state: AppState) -> tuple[bool, str]:
    """Persist current lighting state to systemd boot service, sleep hook, and GNOME autostart."""
    cli_args = build_cli_args(state)
    full_cmd = f"{MSI_BIN} {cli_args}"

    # 1. User GNOME autostart (no root needed)
    try:
        AUTOSTART_FILE.parent.mkdir(parents=True, exist_ok=True)
        AUTOSTART_FILE.write_text(
            "[Desktop Entry]\n"
            "Type=Application\n"
            f"Exec={full_cmd}\n"
            "Hidden=false\n"
            "NoDisplay=false\n"
            "X-GNOME-Autostart-enabled=true\n"
            "Name=Keyboard Backlight\n"
            "Comment=Enable MSI keyboard backlight on session start\n",
            encoding="utf-8",
        )
    except Exception as exc:
        return False, f"Failed writing autostart: {exc}"

    # 2. Systemd boot service + suspend/resume hook
    service_body = (
        "[Unit]\n"
        "Description=MSI SteelSeries Keyboard Backlight\n"
        "After=multi-user.target\n\n"
        "[Service]\n"
        "Type=oneshot\n"
        "ExecStartPre=/bin/sleep 1\n"
        f"ExecStart={full_cmd}\n"
        "RemainAfterExit=yes\n\n"
        "[Install]\n"
        "WantedBy=multi-user.target\n"
    )
    sleep_body = (
        "#!/bin/sh\n"
        'case "$1" in\n'
        "    post)\n"
        f"        (sleep 2 && {full_cmd}) &\n"
        "        ;;\n"
        "esac\n"
    )

    try:
        subprocess.run(
            ["sudo", "-n", "tee", str(SYSTEMD_SERVICE)],
            input=service_body,
            text=True,
            capture_output=True,
            check=True,
        )
        subprocess.run(
            ["sudo", "-n", "tee", str(SLEEP_HOOK)],
            input=sleep_body,
            text=True,
            capture_output=True,
            check=True,
        )
        subprocess.run(
            ["sudo", "-n", "chmod", "+x", str(SLEEP_HOOK)],
            capture_output=True,
            check=True,
        )
        subprocess.run(
            ["sudo", "-n", "systemctl", "daemon-reload"],
            capture_output=True,
            check=True,
        )
        subprocess.run(
            ["sudo", "-n", "systemctl", "enable", "keyboard-backlight.service"],
            capture_output=True,
            check=True,
        )
    except Exception as exc:
        return False, f"Saved session autostart, but systemd update failed: {exc}"

    return True, cli_args
