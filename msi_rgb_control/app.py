#!/usr/bin/env python3
"""MSI RGB Control - Modern two-pane GTK4 + Libadwaita studio UI
designed around Jakob's Law (familiar SteelSeries GG / Logitech G HUB / Razer Synapse layout).
"""

from __future__ import annotations

import sys
from pathlib import Path

import gi

gi.require_version("Gtk", "4.0")
gi.require_version("Gdk", "4.0")
gi.require_version("Adw", "1")

from gi.repository import Adw, Gdk, GLib, Gtk  # noqa: E402

if __package__ in (None, ""):
    sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from msi_rgb_control.controller import (  # noqa: E402
    CHANNEL_ORDERS,
    PALETTE,
    PRESETS,
    AppState,
    Calibration,
    apply_raw_hex,
    apply_state,
    compute_hardware_hex,
    save_boot_defaults,
)
from msi_rgb_control.widgets import (  # noqa: E402
    ColorSpectrumWidget,
    VirtualKeyboardWidget,
    hex_to_rgb01,
)

APP_ID = "id.my.waterflai.MsiRgbControl"

STUDIO_CSS = """
.device-pill {
    padding: 4px 12px;
    border-radius: 999px;
    background-color: alpha(@window_fg_color, 0.07);
    font-size: 12px;
    font-weight: 600;
}
.status-dot-on {
    color: #34d399;
    font-size: 10px;
}
.status-dot-off {
    color: #9ca3af;
    font-size: 10px;
}
.inspector-pane {
    background-color: alpha(@card_bg_color, 0.55);
    border-right: 1px solid alpha(@borders, 0.8);
}
.stage-card {
    border-radius: 18px;
    background-color: #111216;
    border: 1px solid alpha(@borders, 0.8);
}
.stage-footer {
    padding: 10px 16px;
    border-top: 1px solid alpha(white, 0.06);
    background-color: alpha(white, 0.02);
    border-bottom-left-radius: 18px;
    border-bottom-right-radius: 18px;
}
.section-label {
    font-size: 11px;
    font-weight: 700;
    letter-spacing: 0.6px;
    opacity: 0.62;
}
.swatch-dot {
    min-width: 32px;
    min-height: 32px;
    padding: 0;
    border-radius: 999px;
    border: 2px solid alpha(white, 0.18);
    transition: border-color 120ms ease;
}
.swatch-dot:hover {
    border-color: alpha(white, 0.78);
}
.swatch-dot.active-swatch {
    border: 3px solid @accent_bg_color;
}
.mono-chip {
    font-family: monospace;
    font-size: 12px;
    padding: 3px 8px;
    border-radius: 6px;
    background-color: alpha(@window_fg_color, 0.08);
}
.preset-row {
    border-radius: 10px;
    padding: 8px 10px;
}
.preset-row.active-preset {
    background-color: alpha(@accent_bg_color, 0.18);
    border: 1px solid alpha(@accent_bg_color, 0.55);
}
"""


class CalibrationDialog(Adw.PreferencesDialog):
    """Settings-style calibration modal kept out of the main lighting flow."""

    def __init__(self, parent: "MsiRgbWindow"):
        super().__init__(title="LED Calibration")
        self.set_content_width(480)
        self.set_content_height(520)
        self._parent = parent
        self._updating = True

        page = Adw.PreferencesPage()
        self.add(page)

        # Group 1: White Balance
        wb = Adw.PreferencesGroup(
            title="White Balance (Fix Color Cast)",
            description=(
                "If white looks purplish, lower Red Gain until Preview White looks neutral on your keys."
            ),
        )
        self._red_scale, self._red_lbl = self._add_gain_row(wb, "Red Gain")
        self._green_scale, self._green_lbl = self._add_gain_row(wb, "Green Gain")
        self._blue_scale, self._blue_lbl = self._add_gain_row(wb, "Blue Gain")

        act_row = Adw.ActionRow(title="Quick Actions")
        btn_box = Gtk.Box(spacing=8)
        btn_box.set_valign(Gtk.Align.CENTER)

        preview_btn = Gtk.Button(label="Preview White")
        preview_btn.add_css_class("pill")
        preview_btn.connect("clicked", self._on_preview_white)
        btn_box.append(preview_btn)

        reset_btn = Gtk.Button(label="Reset 100%")
        reset_btn.add_css_class("pill")
        reset_btn.connect("clicked", self._on_reset)
        btn_box.append(reset_btn)

        act_row.add_suffix(btn_box)
        wb.add(act_row)
        page.add(wb)

        # Group 2: Channel Order & Raw Tests
        ch = Adw.PreferencesGroup(
            title="Channel Order &amp; Diagnostics",
            description="Test raw LED channels if Red, Green, and Blue appear swapped.",
        )
        self._order_row = Adw.ComboRow(title="Hardware Channel Order")
        self._order_row.set_model(Gtk.StringList.new(CHANNEL_ORDERS))
        self._order_row.connect("notify::selected", self._on_order_changed)
        ch.add(self._order_row)

        raw_row = Adw.ActionRow(
            title="Raw Channel Test",
            subtitle="Sends uncalibrated max signal to a single channel",
        )
        raw_box = Gtk.Box(spacing=6)
        raw_box.set_valign(Gtk.Align.CENTER)
        for lbl, raw_hex in [("Ch 1", "ff0000"), ("Ch 2", "00ff00"), ("Ch 3", "0000ff")]:
            b = Gtk.Button(label=lbl)
            b.add_css_class("pill")
            b.connect("clicked", self._on_raw_test, raw_hex, lbl)
            raw_box.append(b)
        raw_row.add_suffix(raw_box)
        ch.add(raw_row)
        page.add(ch)

        self._sync_from_state()
        self._updating = False

    def _add_gain_row(
        self, group: Adw.PreferencesGroup, title: str
    ) -> tuple[Gtk.Scale, Gtk.Label]:
        row = Adw.ActionRow(title=title)
        lbl = Gtk.Label(label="100%")
        lbl.add_css_class("mono-chip")
        lbl.set_valign(Gtk.Align.CENTER)

        scale = Gtk.Scale.new_with_range(Gtk.Orientation.HORIZONTAL, 0, 100, 1)
        scale.set_draw_value(False)
        scale.set_size_request(160, -1)
        scale.set_valign(Gtk.Align.CENTER)
        scale.connect("value-changed", self._on_gain_changed)

        box = Gtk.Box(spacing=8)
        box.append(scale)
        box.append(lbl)
        row.add_suffix(box)
        group.add(row)
        return scale, lbl

    def _sync_from_state(self) -> None:
        cal = self._parent.state.calibration
        r, g, b = round(cal.red_gain * 100), round(cal.green_gain * 100), round(cal.blue_gain * 100)
        self._red_scale.set_value(r)
        self._green_scale.set_value(g)
        self._blue_scale.set_value(b)
        self._red_lbl.set_label(f"{r}%")
        self._green_lbl.set_label(f"{g}%")
        self._blue_lbl.set_label(f"{b}%")
        if cal.channel_order in CHANNEL_ORDERS:
            self._order_row.set_selected(CHANNEL_ORDERS.index(cal.channel_order))

    def _on_gain_changed(self, _scale) -> None:
        if self._updating:
            return
        r = int(round(self._red_scale.get_value()))
        g = int(round(self._green_scale.get_value()))
        b = int(round(self._blue_scale.get_value()))
        self._red_lbl.set_label(f"{r}%")
        self._green_lbl.set_label(f"{g}%")
        self._blue_lbl.set_label(f"{b}%")
        cal = self._parent.state.calibration
        cal.red_gain, cal.green_gain, cal.blue_gain = r / 100.0, g / 100.0, b / 100.0
        self._parent.on_external_state_changed(debounced=True)

    def _on_order_changed(self, row: Adw.ComboRow, _pspec) -> None:
        if self._updating:
            return
        idx = row.get_selected()
        if 0 <= idx < len(CHANNEL_ORDERS):
            self._parent.state.calibration.channel_order = CHANNEL_ORDERS[idx]
            self._parent.on_external_state_changed(debounced=False)

    def _on_preview_white(self, _btn) -> None:
        self._parent.state.enabled = True
        self._parent.state.mode = "color"
        self._parent.state.color = "#ffffff"
        self._parent.state.brightness = 100
        self._parent.on_external_state_changed(debounced=False)
        self._parent.show_toast("Previewing calibrated Pure White (#FFFFFF)")

    def _on_reset(self, _btn) -> None:
        self._updating = True
        self._parent.state.calibration = Calibration("RGB", 1.0, 1.0, 1.0)
        self._sync_from_state()
        self._updating = False
        self._parent.on_external_state_changed(debounced=False)
        self._parent.show_toast("Calibration reset to 100% RGB")

    def _on_raw_test(self, _btn, raw_hex: str, lbl: str) -> None:
        apply_raw_hex(raw_hex, self._parent.state.model)
        self._parent.show_toast(f"Sent raw {lbl} (#{raw_hex.upper()})")


class MsiRgbWindow(Adw.ApplicationWindow):
    def __init__(self, app: Adw.Application):
        super().__init__(application=app, title="MSI Keyboard RGB")
        self.set_default_size(980, 560)
        self.set_size_request(820, 480)

        self.state = AppState.load()
        self._updating_ui = False
        self._apply_timer_id: int | None = None
        self._swatch_buttons: dict[str, Gtk.Button] = {}
        self._preset_buttons: dict[str, Gtk.Button] = {}

        self._build_ui()
        self._sync_ui_from_state()

    def _build_ui(self) -> None:
        toolbar_view = Adw.ToolbarView()
        self.set_content(toolbar_view)

        # --- Top Hardware Header Bar ---
        header = Adw.HeaderBar()

        # Left: Device connection pill (SteelSeries GG / G HUB pattern)
        device_pill = Gtk.Box(spacing=6)
        device_pill.add_css_class("device-pill")
        self.status_dot = Gtk.Label(label="●")
        self.status_dot.add_css_class("status-dot-on")
        device_pill.append(self.status_dot)
        device_pill.append(Gtk.Label(label="MSI Stealth 16 · SteelSeries KLC"))
        header.pack_start(device_pill)

        # Right: Power switch + Calibrate gear + Save Default primary CTA
        save_btn = Gtk.Button(label="Save Default")
        save_btn.add_css_class("suggested-action")
        save_btn.set_tooltip_text(
            "Persist current lighting for boot, login, and sleep/wake"
        )
        save_btn.connect("clicked", self._on_save_boot_clicked)
        header.pack_end(save_btn)

        cal_btn = Gtk.Button(icon_name="preferences-system-symbolic")
        cal_btn.set_tooltip_text("LED White-Balance & Channel Calibration")
        cal_btn.connect("clicked", self._on_open_calibration)
        header.pack_end(cal_btn)

        self.power_switch = Gtk.Switch()
        self.power_switch.set_valign(Gtk.Align.CENTER)
        self.power_switch.set_tooltip_text("Master backlight power")
        self.power_switch.connect("state-set", self._on_power_toggled)
        header.pack_end(self.power_switch)

        toolbar_view.add_top_bar(header)

        # --- Toast Overlay + Two-Pane Studio Split ---
        self.toast_overlay = Adw.ToastOverlay()
        toolbar_view.set_content(self.toast_overlay)

        split = Gtk.Box(orientation=Gtk.Orientation.HORIZONTAL)
        self.toast_overlay.set_child(split)

        # Left Inspector Sidebar (305px fixed width)
        inspector_scroll = Gtk.ScrolledWindow()
        inspector_scroll.set_policy(Gtk.PolicyType.NEVER, Gtk.PolicyType.AUTOMATIC)
        inspector_scroll.set_size_request(310, -1)
        inspector_scroll.add_css_class("inspector-pane")
        inspector_scroll.set_child(self._build_inspector())
        split.append(inspector_scroll)

        # Right Virtual Keyboard Stage
        split.append(self._build_stage())

    def _build_inspector(self) -> Gtk.Widget:
        box = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=14)
        box.set_margin_top(16)
        box.set_margin_bottom(16)
        box.set_margin_start(16)
        box.set_margin_end(16)

        # Mode segmented control (Static vs Presets)
        mode_lbl = Gtk.Label(label="EFFECT MODE", xalign=0)
        mode_lbl.add_css_class("section-label")
        box.append(mode_lbl)

        seg_box = Gtk.Box(orientation=Gtk.Orientation.HORIZONTAL)
        seg_box.add_css_class("linked")
        seg_box.set_homogeneous(True)

        self.btn_mode_static = Gtk.ToggleButton(label="Static Color")
        self.btn_mode_static.connect("toggled", self._on_mode_toggled, "color")
        self.btn_mode_preset = Gtk.ToggleButton(label="Presets")
        self.btn_mode_preset.set_group(self.btn_mode_static)
        self.btn_mode_preset.connect("toggled", self._on_mode_toggled, "preset")

        seg_box.append(self.btn_mode_static)
        seg_box.append(self.btn_mode_preset)
        box.append(seg_box)

        # Stack switching between Static inspector & Presets list
        self.inspector_stack = Gtk.Stack()
        self.inspector_stack.set_transition_type(Gtk.StackTransitionType.CROSSFADE)
        self.inspector_stack.set_transition_duration(140)
        self.inspector_stack.add_named(self._build_static_controls(), "color")
        self.inspector_stack.add_named(self._build_preset_controls(), "preset")
        box.append(self.inspector_stack)

        return box

    def _build_static_controls(self) -> Gtk.Widget:
        box = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=14)

        # Inline 2D Color Spectrum + Hue Bar
        self.spectrum = ColorSpectrumWidget(self._on_spectrum_changed)
        box.append(self.spectrum)

        # Compact Hex + RGB readout row
        hex_row = Gtk.Box(orientation=Gtk.Orientation.HORIZONTAL, spacing=8)
        hex_lbl = Gtk.Label(label="HEX")
        hex_lbl.add_css_class("section-label")
        hex_row.append(hex_lbl)

        self.hex_entry = Gtk.Entry()
        self.hex_entry.set_width_chars(8)
        self.hex_entry.set_max_length(7)
        self.hex_entry.set_hexpand(True)
        self.hex_entry.connect("activate", self._on_hex_activate)
        hex_row.append(self.hex_entry)

        self.rgb_chip = Gtk.Label(label="200, 245, 255")
        self.rgb_chip.add_css_class("mono-chip")
        hex_row.append(self.rgb_chip)
        box.append(hex_row)

        # Brightness slider
        bright_header = Gtk.Box(orientation=Gtk.Orientation.HORIZONTAL)
        b_lbl = Gtk.Label(label="BRIGHTNESS", xalign=0)
        b_lbl.add_css_class("section-label")
        b_lbl.set_hexpand(True)
        bright_header.append(b_lbl)

        self.bright_lbl = Gtk.Label(label="100%")
        self.bright_lbl.add_css_class("mono-chip")
        bright_header.append(self.bright_lbl)
        box.append(bright_header)

        self.bright_scale = Gtk.Scale.new_with_range(
            Gtk.Orientation.HORIZONTAL, 0, 100, 1
        )
        self.bright_scale.set_draw_value(False)
        self.bright_scale.connect("value-changed", self._on_brightness_changed)
        box.append(self.bright_scale)

        # Quick Swatches (2x5 clean circular dots, tooltip on hover)
        sw_lbl = Gtk.Label(label="QUICK SWATCHES", xalign=0)
        sw_lbl.add_css_class("section-label")
        box.append(sw_lbl)

        grid = Gtk.Grid(column_spacing=10, row_spacing=10)
        grid.set_column_homogeneous(True)
        css_parts: list[str] = []

        for idx, (name, hex_val) in enumerate(PALETTE):
            cls_name = f"sw-dot-{idx}"
            css_parts.append(
                f".{cls_name} {{ background-color: {hex_val}; background-image: none; }}"
            )
            btn = Gtk.Button()
            btn.add_css_class("swatch-dot")
            btn.add_css_class(cls_name)
            btn.set_halign(Gtk.Align.CENTER)
            btn.set_tooltip_text(f"{name} ({hex_val.upper()})")
            btn.connect("clicked", self._on_swatch_clicked, hex_val)
            self._swatch_buttons[hex_val.lower()] = btn
            grid.attach(btn, idx % 5, idx // 5, 1, 1)

        sw_css = Gtk.CssProvider()
        sw_css.load_from_string("\n".join(css_parts))
        Gtk.StyleContext.add_provider_for_display(
            Gdk.Display.get_default(),
            sw_css,
            Gtk.STYLE_PROVIDER_PRIORITY_APPLICATION,
        )
        box.append(grid)

        return box

    def _build_preset_controls(self) -> Gtk.Widget:
        box = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=6)

        lbl = Gtk.Label(label="HARDWARE ANIMATIONS", xalign=0)
        lbl.add_css_class("section-label")
        lbl.set_margin_bottom(4)
        box.append(lbl)

        for name, preset_id, desc in PRESETS:
            row_box = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=2)
            t = Gtk.Label(label=name, xalign=0)
            t.add_css_class("heading")
            s = Gtk.Label(label=desc, xalign=0)
            s.add_css_class("caption")
            s.set_opacity(0.7)
            row_box.append(t)
            row_box.append(s)

            btn = Gtk.Button()
            btn.set_child(row_box)
            btn.add_css_class("flat")
            btn.add_css_class("preset-row")
            btn.connect("clicked", self._on_preset_clicked, preset_id, name)
            self._preset_buttons[preset_id] = btn
            box.append(btn)

        return box

    def _build_stage(self) -> Gtk.Widget:
        outer = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=12)
        outer.set_hexpand(True)
        outer.set_vexpand(True)
        outer.set_margin_top(18)
        outer.set_margin_bottom(18)
        outer.set_margin_start(18)
        outer.set_margin_end(18)

        # Stage header line
        top_row = Gtk.Box(orientation=Gtk.Orientation.HORIZONTAL)
        title = Gtk.Label(label="LIVE KEYBOARD PREVIEW", xalign=0)
        title.add_css_class("section-label")
        title.set_hexpand(True)
        top_row.append(title)

        self.stage_mode_lbl = Gtk.Label(label="Static · 100%")
        self.stage_mode_lbl.add_css_class("mono-chip")
        top_row.append(self.stage_mode_lbl)
        outer.append(top_row)

        # Dark studio canvas card containing the virtual keyboard
        card = Gtk.Box(orientation=Gtk.Orientation.VERTICAL)
        card.add_css_class("stage-card")
        card.set_hexpand(True)
        card.set_vexpand(True)

        self.keyboard_canvas = VirtualKeyboardWidget()
        card.append(self.keyboard_canvas)

        # Stage footer bar with HID telemetry & calibration readout
        footer = Gtk.Box(orientation=Gtk.Orientation.HORIZONTAL, spacing=10)
        footer.add_css_class("stage-footer")

        self.hid_chip = Gtk.Label(label="HID Output: #83F5FF")
        self.hid_chip.add_css_class("mono-chip")
        footer.append(self.hid_chip)

        self.cal_chip = Gtk.Label(label="WB: R65 G100 B100 (RGB)")
        self.cal_chip.add_css_class("mono-chip")
        footer.append(self.cal_chip)

        spacer = Gtk.Box()
        spacer.set_hexpand(True)
        footer.append(spacer)

        boot_hint = Gtk.Label(label="USB 1038:1122 · Per-Key RGB")
        boot_hint.set_opacity(0.6)
        boot_hint.add_css_class("caption")
        footer.append(boot_hint)

        card.append(footer)
        outer.append(card)
        return outer

    def _sync_ui_from_state(self) -> None:
        self._updating_ui = True
        try:
            self.power_switch.set_active(self.state.enabled)
            if self.state.enabled:
                self.status_dot.remove_css_class("status-dot-off")
                self.status_dot.add_css_class("status-dot-on")
            else:
                self.status_dot.remove_css_class("status-dot-on")
                self.status_dot.add_css_class("status-dot-off")

            if self.state.mode == "preset":
                self.btn_mode_preset.set_active(True)
                self.inspector_stack.set_visible_child_name("preset")
            else:
                self.btn_mode_static.set_active(True)
                self.inspector_stack.set_visible_child_name("color")

            self.spectrum.set_hex(self.state.color)
            self.hex_entry.set_text(self.state.color.upper())
            r, g, b = hex_to_rgb01(self.state.color)
            self.rgb_chip.set_label(f"{round(r*255)}, {round(g*255)}, {round(b*255)}")

            self.bright_scale.set_value(self.state.brightness)
            self.bright_lbl.set_label(f"{self.state.brightness}%")

            self._refresh_visuals()
        finally:
            self._updating_ui = False

    def _refresh_visuals(self) -> None:
        self.keyboard_canvas.update_visual(
            self.state.enabled,
            self.state.mode,
            self.state.color,
            self.state.brightness,
            self.state.preset,
        )

        cal = self.state.calibration
        self.cal_chip.set_label(
            f"WB: R{round(cal.red_gain*100)} G{round(cal.green_gain*100)} B{round(cal.blue_gain*100)} ({cal.channel_order})"
        )

        if not self.state.enabled:
            self.stage_mode_lbl.set_label("Off")
            self.hid_chip.set_label("HID Output: OFF")
        elif self.state.mode == "preset":
            self.stage_mode_lbl.set_label(f"Preset · {self.state.preset.title()}")
            self.hid_chip.set_label(f"HID Preset: {self.state.preset}")
        else:
            hw = compute_hardware_hex(
                self.state.color, self.state.brightness, self.state.calibration
            )
            self.stage_mode_lbl.set_label(
                f"Static · {self.state.color.upper()} · {self.state.brightness}%"
            )
            self.hid_chip.set_label(f"HID Output: #{hw.upper()}")

        # Active swatch ring
        active_hex = (
            self.state.color.lower()
            if (self.state.enabled and self.state.mode == "color")
            else ""
        )
        for h, btn in self._swatch_buttons.items():
            if h == active_hex:
                btn.add_css_class("active-swatch")
            else:
                btn.remove_css_class("active-swatch")

        # Active preset row highlight
        for pid, btn in self._preset_buttons.items():
            if (
                self.state.enabled
                and self.state.mode == "preset"
                and self.state.preset == pid
            ):
                btn.add_css_class("active-preset")
            else:
                btn.remove_css_class("active-preset")

    def _schedule_apply(self, immediate: bool = False) -> None:
        if self._apply_timer_id is not None:
            GLib.source_remove(self._apply_timer_id)
            self._apply_timer_id = None
        if immediate:
            self._do_apply()
        else:
            self._apply_timer_id = GLib.timeout_add(40, self._do_apply)

    def _do_apply(self) -> bool:
        self._apply_timer_id = None
        self.state.save()
        apply_state(self.state)
        return False

    def show_toast(self, message: str) -> None:
        toast = Adw.Toast.new(message)
        toast.set_timeout(2)
        self.toast_overlay.add_toast(toast)

    def on_external_state_changed(self, debounced: bool = False) -> None:
        self._sync_ui_from_state()
        self._schedule_apply(immediate=not debounced)

    # --- Handlers ---

    def _on_power_toggled(self, _switch, active: bool) -> bool:
        if self._updating_ui:
            return False
        self.state.enabled = active
        self._sync_ui_from_state()
        self._schedule_apply(immediate=True)
        return False

    def _on_mode_toggled(self, btn: Gtk.ToggleButton, mode: str) -> None:
        if self._updating_ui or not btn.get_active():
            return
        self.state.mode = mode
        self.state.enabled = True
        self.inspector_stack.set_visible_child_name(mode)
        self._sync_ui_from_state()
        self._schedule_apply(immediate=True)

    def _on_spectrum_changed(self, hex_color: str) -> None:
        if self._updating_ui:
            return
        self.state.enabled = True
        self.state.mode = "color"
        self.state.color = hex_color
        if self.state.brightness == 0:
            self.state.brightness = 100
        self._updating_ui = True
        self.power_switch.set_active(True)
        self.hex_entry.set_text(hex_color.upper())
        r, g, b = hex_to_rgb01(hex_color)
        self.rgb_chip.set_label(f"{round(r*255)}, {round(g*255)}, {round(b*255)}")
        self.bright_scale.set_value(self.state.brightness)
        self.bright_lbl.set_label(f"{self.state.brightness}%")
        self._updating_ui = False
        self._refresh_visuals()
        self._schedule_apply(immediate=False)

    def _on_hex_activate(self, entry: Gtk.Entry) -> None:
        raw = entry.get_text().strip().lstrip("#")
        if len(raw) == 6 and all(c in "0123456789abcdefABCDEF" for c in raw):
            self.state.enabled = True
            self.state.mode = "color"
            self.state.color = f"#{raw.lower()}"
            self._sync_ui_from_state()
            self._schedule_apply(immediate=True)
        else:
            self.show_toast("Enter a 6-digit hex color (e.g. #C8F5FF)")

    def _on_brightness_changed(self, scale: Gtk.Scale) -> None:
        if self._updating_ui:
            return
        pct = int(round(scale.get_value()))
        self.state.brightness = pct
        self.state.enabled = pct > 0
        self.state.mode = "color"
        self._updating_ui = True
        self.power_switch.set_active(self.state.enabled)
        self.bright_lbl.set_label(f"{pct}%")
        self._updating_ui = False
        self._refresh_visuals()
        self._schedule_apply(immediate=False)

    def _on_swatch_clicked(self, _btn, hex_val: str) -> None:
        self.state.enabled = True
        self.state.mode = "color"
        self.state.color = hex_val
        if self.state.brightness == 0:
            self.state.brightness = 100
        self._sync_ui_from_state()
        self._schedule_apply(immediate=True)

    def _on_preset_clicked(self, _btn, preset_id: str, name: str) -> None:
        self.state.enabled = True
        self.state.mode = "preset"
        self.state.preset = preset_id
        self._sync_ui_from_state()
        self._schedule_apply(immediate=True)
        self.show_toast(f"Applied preset: {name}")

    def _on_open_calibration(self, _btn) -> None:
        dlg = CalibrationDialog(self)
        dlg.present(self)

    def _on_save_boot_clicked(self, _btn) -> None:
        self.state.save()
        ok, detail = save_boot_defaults(self.state)
        if ok:
            self.show_toast("Saved for boot, login, and sleep/wake!")
        else:
            self.show_toast(detail)


class MsiRgbApp(Adw.Application):
    def __init__(self):
        super().__init__(application_id=APP_ID)

    def do_activate(self) -> None:
        Adw.StyleManager.get_default().set_color_scheme(
            Adw.ColorScheme.PREFER_DARK
        )
        css = Gtk.CssProvider()
        css.load_from_string(STUDIO_CSS)
        Gtk.StyleContext.add_provider_for_display(
            Gdk.Display.get_default(),
            css,
            Gtk.STYLE_PROVIDER_PRIORITY_APPLICATION,
        )

        win = self.props.active_window
        if not win:
            win = MsiRgbWindow(self)
        win.present()


def main() -> int:
    app = MsiRgbApp()
    return app.run(sys.argv)


if __name__ == "__main__":
    raise SystemExit(main())
