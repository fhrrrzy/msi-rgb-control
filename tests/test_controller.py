"""Unit tests for msi_rgb_control.controller."""

import unittest

from msi_rgb_control.controller import (
    AppState,
    Calibration,
    build_cli_args,
    compute_hardware_hex,
)


class TestController(unittest.TestCase):
    def test_identity_rgb_100_percent(self):
        cal = Calibration(channel_order="RGB", red_gain=1.0, green_gain=1.0, blue_gain=1.0)
        self.assertEqual(compute_hardware_hex("#4db8ff", 100, cal), "4db8ff")

    def test_brightness_scaling(self):
        cal = Calibration(channel_order="RGB", red_gain=1.0, green_gain=1.0, blue_gain=1.0)
        self.assertEqual(compute_hardware_hex("#ffffff", 50, cal), "808080")
        self.assertEqual(compute_hardware_hex("#ffffff", 0, cal), "000000")

    def test_white_balance_red_gain(self):
        cal = Calibration(channel_order="RGB", red_gain=0.5, green_gain=1.0, blue_gain=1.0)
        self.assertEqual(compute_hardware_hex("#ffffff", 100, cal), "80ffff")

    def test_channel_order_grb(self):
        cal = Calibration(channel_order="GRB", red_gain=1.0, green_gain=1.0, blue_gain=1.0)
        self.assertEqual(compute_hardware_hex("#ff0080", 100, cal), "00ff80")

    def test_channel_order_bgr(self):
        cal = Calibration(channel_order="BGR", red_gain=1.0, green_gain=1.0, blue_gain=1.0)
        self.assertEqual(compute_hardware_hex("#112233", 100, cal), "332211")

    def test_build_cli_args_modes(self):
        cal = Calibration("RGB", 1.0, 1.0, 1.0)
        s_off = AppState(enabled=False, calibration=cal)
        self.assertEqual(build_cli_args(s_off), "-d")

        s_preset = AppState(enabled=True, mode="preset", preset="aqua", model="GS75", calibration=cal)
        self.assertEqual(build_cli_args(s_preset), "-m GS75 -p aqua")

        s_color = AppState(enabled=True, mode="color", color="#00ffcc", brightness=100, model="GS75", calibration=cal)
        self.assertEqual(build_cli_args(s_color), "-m GS75 -s 00ffcc")


if __name__ == "__main__":
    unittest.main()
