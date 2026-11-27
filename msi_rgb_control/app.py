#!/usr/bin/env python3
"""Modern GTK4 + Libadwaita GUI for MSI SteelSeries per-key RGB keyboards."""

from __future__ import annotations

import sys
from pathlib import Path

import gi

gi.require_version("Gtk", "4.0")
gi.require_version("Gdk", "4.0")
gi.require_version("Adw", "1")

from gi.repository import Adw, Gdk, GLib, Gtk  # noqa: E402

# Support direct execution as a script as well as module import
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

APP_ID = "id.my.waterflai.MsiRgbControl"

BASE_CSS = """
.hero-card {
    border-radius: 16px;
    padding: 16px 18px;
    background-color: alpha(@card_bg_color, 0.95);
    border: 1px solid alpha(@borders, 0.7);
}
.hero-swatch {
    min-width: 56px;
    min-height: 56px;
    border-radius: 14px;
    border: 2px solid alpha(white, 0.22);
    box-shadow: 0 2px 10px alpha(black, 0.35);
}
.swatch-btn {
    min-width: 42px;
    min-height: 42px;
    padding: 0;
    border-radius: 12px;
    border: 2px solid alpha(white, 0.16);
    transition: transform 120ms ease, border-color 120ms ease;
}
.swatch-btn:hover {
    border-color: alpha(white, 0.65);
}
.swatch-btn.active-swatch {
    border: 3px solid @accent_bg_color;
}
.swatch-caption {
    font-size: 11px;
    opacity: 0.82;
}
.mono-badge {
    font-family: monospace;
    font-size: 12px;
    padding: 2px 8px;
    border-radius: 6px;
    background-color: alpha(@window_fg_color, 0.08);
}
.dim-caption {
    font-size: 12px;
    opacity: 0.7;
}
"""


def rgba_from_hex(hex_color: str) -> Gdk.RGBA:
    rgba = Gdk.RGBA()
    if not rgba.parse(hex_color):
        rgba.parse("#ffffff")
    return rgba


def hex_from_rgba(rgba: Gdk.RGBA) -> str:
    r = max(0, min(255, int(round(rgba.red * 255))))
    g = max(0, min(255, int(round(rgba.green * 255))))
    b = max(0, min(255, int(round(rgba.blue * 255))))
    return f"#{r:02x}{g:02x}{b:02x}"


class MsiRgbWindow(Adw.ApplicationWindow):
    def __init__(self, app: Adw.Application):
        super().__init__(application=app, title="MSI Keyboard RGB")
        self.set_default_size(520, 680)
        self.set_size_request(460, 560)

        self.state = AppState.load()
        self._apply_timer_id: int | None = None
        self._updating_ui = False
        self._swatch_buttons: dict[str, Gtk.Button] = {}
        self._preset_check_icons: dict[str, Gtk.Image] = {}

        # Dynamic CSS provider for the hero color swatch
        self._hero_css = Gtk.CssProvider()
        Gtk.StyleContext.add_provider_for_display(
            Gdk.Display.get_default(),
            self._hero_css,
            Gtk.STYLE_PROVIDER_PRIORITY_APPLICATION + 1,
        )

        self._build_ui()
        self._sync_ui_from_state()

    def _build_ui(self) -> None:
        toolbar_view = Adw.ToolbarView()
        self.set_content(toolbar_view)

        # HeaderBar with ViewSwitcher + Save Default button
        header = Adw.HeaderBar()
        self.view_stack = Adw.ViewStack()

        switcher = Adw.ViewSwitcher()
        switcher.set_stack(self.view_stack)
        switcher.set_policy(Adw.ViewSwitcherPolicy.WIDE)
        header.set_title_widget(switcher)

        save_btn = Gtk.Button(label="Save Default")
        save_btn.add_css_class("suggested-action")
        save_btn.set_tooltip_text(
            "Save current color/preset for boot, login, and sleep resume"
        )
        save_btn.connect("clicked", self._on_save_boot_clicked)
        header.pack_end(save_btn)

        toolbar_view.add_top_bar(header)

        # Toast overlay for feedback
        self.toast_overlay = Adw.ToastOverlay()
        self.toast_overlay.set_child(self.view_stack)
        toolbar_view.set_content(self.toast_overlay)

        # Pages
        self.view_stack.add_titled_with_icon(
            self._build_color_page(), "color", "Color", "preferences-color-symbolic"
        )
        self.view_stack.add_titled_with_icon(
            self._build_presets_page(),
            "presets",
            "Presets",
            "starred-symbolic",
        )
        self.view_stack.add_titled_with_icon(
            self._build_calibrate_page(),
            "calibrate",
            "Calibrate",
            "preferences-system-symbolic",
        )

    def _wrap_scroll(self, child: Gtk.Widget) -> Gtk.ScrolledWindow:
        clamp = Adw.Clamp()
        clamp.set_maximum_size(560)
        clamp.set_margin_top(16)
        clamp.set_margin_bottom(20)
        clamp.set_margin_start(16)
        clamp.set_margin_end(16)
        clamp.set_child(child)

        scroll = Gtk.ScrolledWindow()
        scroll.set_policy(Gtk.PolicyType.NEVER, Gtk.PolicyType.AUTOMATIC)
        scroll.set_child(clamp)
        return scroll

    def _build_color_page(self) -> Gtk.Widget:
        box = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=18)

        # 1. Hero status & power card
        hero = Gtk.Box(orientation=Gtk.Orientation.HORIZONTAL, spacing=14)
        hero.add_css_class("hero-card")

        self.hero_swatch = Gtk.Box()
        self.hero_swatch.add_css_class("hero-swatch")
        self.hero_swatch.set_valign(Gtk.Align.CENTER)
        hero.append(self.hero_swatch)

        info = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=4)
        info.set_hexpand(True)
        info.set_valign(Gtk.Align.CENTER)

        self.hero_title = Gtk.Label(xalign=0)
        self.hero_title.add_css_class("title-3")
        info.append(self.hero_title)

        badges = Gtk.Box(orientation=Gtk.Orientation.HORIZONTAL, spacing=6)
        self.hex_badge = Gtk.Label()
        self.hex_badge.add_css_class("mono-badge")
        badges.append(self.hex_badge)

        self.hw_badge = Gtk.Label()
        self.hw_badge.add_css_class("mono-badge")
        self.hw_badge.set_tooltip_text("Calibrated RGB bytes sent to SteelSeries HID")
        badges.append(self.hw_badge)
        info.append(badges)
        hero.append(info)

        self.power_switch = Gtk.Switch()
        self.power_switch.set_valign(Gtk.Align.CENTER)
        self.power_switch.set_tooltip_text("Toggle keyboard backlight on/off")
        self.power_switch.connect("state-set", self._on_power_toggled)
        hero.append(self.power_switch)

        box.append(hero)

        # 2. Brightness & Custom Picker group
        controls_group = Adw.PreferencesGroup(title="Lighting")

        # Brightness row
        bright_row = Adw.ActionRow(title="Brightness")
        self.bright_value_lbl = Gtk.Label(label="100%")
        self.bright_value_lbl.add_css_class("mono-badge")
        self.bright_value_lbl.set_valign(Gtk.Align.CENTER)

        self.bright_scale = Gtk.Scale.new_with_range(
            Gtk.Orientation.HORIZONTAL, 0, 100, 1
        )
        self.bright_scale.set_draw_value(False)
        self.bright_scale.set_size_request(180, -1)
        self.bright_scale.set_valign(Gtk.Align.CENTER)
        self.bright_scale.connect("value-changed", self._on_brightness_changed)

        bright_box = Gtk.Box(orientation=Gtk.Orientation.HORIZONTAL, spacing=8)
        bright_box.append(self.bright_scale)
        bright_box.append(self.bright_value_lbl)
        bright_row.add_suffix(bright_box)
        controls_group.add(bright_row)

        # Custom color picker row (native GTK4 ColorDialog)
        picker_row = Adw.ActionRow(
            title="Custom Color",
            subtitle="Choose any color using the native GNOME picker",
        )
        color_dialog = Gtk.ColorDialog(title="Choose Keyboard Color", with_alpha=False)
        self.color_btn = Gtk.ColorDialogButton(dialog=color_dialog)
        self.color_btn.set_valign(Gtk.Align.CENTER)
        self.color_btn.connect("notify::rgba", self._on_color_dialog_changed)
        picker_row.add_suffix(self.color_btn)
        controls_group.add(picker_row)

        # Direct hex input row
        self.hex_entry_row = Adw.EntryRow(title="Hex Color (e.g. #c8f5ff)")
        self.hex_entry_row.set_show_apply_button(True)
        self.hex_entry_row.connect("apply", self._on_hex_entry_apply)
        controls_group.add(self.hex_entry_row)

        box.append(controls_group)

        # 3. Quick Swatches
        palette_group = Adw.PreferencesGroup(title="Quick Colors")
        grid = Gtk.Grid(column_spacing=10, row_spacing=12)
        grid.set_column_homogeneous(True)
        grid.set_margin_top(6)

        swatch_css_parts: list[str] = []
        for idx, (name, hex_val) in enumerate(PALETTE):
            cls_name = f"swatch-color-{idx}"
            swatch_css_parts.append(
                f".{cls_name} {{ background-color: {hex_val}; background-image: none; }}"
            )

            cell = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=4)
            cell.set_halign(Gtk.Align.CENTER)

            btn = Gtk.Button()
            btn.add_css_class("swatch-btn")
            btn.add_css_class(cls_name)
            btn.set_tooltip_text(f"{name} ({hex_val.upper()})")
            btn.connect("clicked", self._on_swatch_clicked, hex_val)
            self._swatch_buttons[hex_val.lower()] = btn

            lbl = Gtk.Label(label=name)
            lbl.add_css_class("swatch-caption")
            lbl.set_ellipsize(0)

            cell.append(btn)
            cell.append(lbl)
            grid.attach(cell, idx % 5, idx // 5, 1, 1)

        swatch_provider = Gtk.CssProvider()
        swatch_provider.load_from_string("\n".join(swatch_css_parts))
        Gtk.StyleContext.add_provider_for_display(
            Gdk.Display.get_default(),
            swatch_provider,
            Gtk.STYLE_PROVIDER_PRIORITY_APPLICATION,
        )

        palette_card = Gtk.Box(orientation=Gtk.Orientation.VERTICAL)
        palette_card.add_css_class("card")
        palette_card.set_margin_top(4)
        grid.set_margin_top(14)
        grid.set_margin_bottom(14)
        grid.set_margin_start(12)
        grid.set_margin_end(12)
        palette_card.append(grid)
        palette_group.add(palette_card)

        box.append(palette_group)

        return self._wrap_scroll(box)

    def _build_presets_page(self) -> Gtk.Widget:
        box = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=16)

        group = Adw.PreferencesGroup(
            title="Hardware Animations",
            description="Built-in SteelSeries lighting profiles stored on the keyboard controller.",
        )

        for label, preset_id, desc in PRESETS:
            row = Adw.ActionRow(title=label, subtitle=desc)
            row.set_activatable(True)

            check = Gtk.Image.new_from_icon_name("object-select-symbolic")
            check.set_visible(False)
            self._preset_check_icons[preset_id] = check

            apply_btn = Gtk.Button(label="Apply")
            apply_btn.set_valign(Gtk.Align.CENTER)
            apply_btn.add_css_class("pill")
            apply_btn.connect("clicked", self._on_preset_clicked, preset_id, label)

            row.add_suffix(check)
            row.add_suffix(apply_btn)
            row.connect("activated", self._on_preset_clicked, preset_id, label)
            group.add(row)

        box.append(group)
        return self._wrap_scroll(box)

    def _build_calibrate_page(self) -> Gtk.Widget:
        box = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=18)

        # White-balance sliders
        wb_group = Adw.PreferencesGroup(
            title="LED White Balance",
            description=(
                "Laptop RGB LEDs often have stronger Red/Blue diodes than Green, "
                "causing white to look purple. Lower Red (or Blue) until Pure White looks neutral."
            ),
        )

        self.red_scale, self.red_lbl = self._make_gain_row(
            wb_group, "Red Gain", self._on_calibration_changed
        )
        self.green_scale, self.green_lbl = self._make_gain_row(
            wb_group, "Green Gain", self._on_calibration_changed
        )
        self.blue_scale, self.blue_lbl = self._make_gain_row(
            wb_group, "Blue Gain", self._on_calibration_changed
        )

        # Quick white test + reset row
        wb_actions = Adw.ActionRow(title="Quick Calibration Actions")
        btn_box = Gtk.Box(orientation=Gtk.Orientation.HORIZONTAL, spacing=8)
        btn_box.set_valign(Gtk.Align.CENTER)

        test_white = Gtk.Button(label="Preview White")
        test_white.add_css_class("pill")
        test_white.connect("clicked", self._on_preview_white_clicked)
        btn_box.append(test_white)

        reset_btn = Gtk.Button(label="Reset")
        reset_btn.add_css_class("pill")
        reset_btn.connect("clicked", self._on_reset_calibration_clicked)
        btn_box.append(reset_btn)

        wb_actions.add_suffix(btn_box)
        wb_group.add(wb_actions)
        box.append(wb_group)

        # Channel order & diagnostic tests
        ch_group = Adw.PreferencesGroup(
            title="Channel Order &amp; Diagnostics",
            description="Test raw LED channels if Red, Green, and Blue appear swapped.",
        )

        self.order_row = Adw.ComboRow(title="Hardware Channel Order")
        self.order_row.set_model(Gtk.StringList.new(CHANNEL_ORDERS))
        self.order_row.connect("notify::selected", self._on_channel_order_changed)
        ch_group.add(self.order_row)

        test_row = Adw.ActionRow(
            title="Raw Channel Test",
            subtitle="Sends uncalibrated max signal to one channel at a time",
        )
        raw_box = Gtk.Box(orientation=Gtk.Orientation.HORIZONTAL, spacing=6)
        raw_box.set_valign(Gtk.Align.CENTER)
        for lbl, raw_hex in [("Ch 1", "ff0000"), ("Ch 2", "00ff00"), ("Ch 3", "0000ff")]:
            b = Gtk.Button(label=lbl)
            b.add_css_class("pill")
            b.connect("clicked", self._on_raw_test_clicked, raw_hex, lbl)
            raw_box.append(b)
        test_row.add_suffix(raw_box)
        ch_group.add(test_row)

        box.append(ch_group)
        return self._wrap_scroll(box)

    def _make_gain_row(
        self, group: Adw.PreferencesGroup, title: str, callback
    ) -> tuple[Gtk.Scale, Gtk.Label]:
        row = Adw.ActionRow(title=title)
        lbl = Gtk.Label(label="100%")
        lbl.add_css_class("mono-badge")
        lbl.set_valign(Gtk.Align.CENTER)

        scale = Gtk.Scale.new_with_range(Gtk.Orientation.HORIZONTAL, 0, 100, 1)
        scale.set_draw_value(False)
        scale.set_size_request(180, -1)
        scale.set_valign(Gtk.Align.CENTER)
        scale.connect("value-changed", callback)

        box = Gtk.Box(orientation=Gtk.Orientation.HORIZONTAL, spacing=8)
        box.append(scale)
        box.append(lbl)
        row.add_suffix(box)
        group.add(row)
        return scale, lbl

    def _sync_ui_from_state(self) -> None:
        self._updating_ui = True
        try:
            self.power_switch.set_active(self.state.enabled)
            self.bright_scale.set_value(self.state.brightness)
            self.bright_value_lbl.set_label(f"{self.state.brightness}%")
            self.color_btn.set_rgba(rgba_from_hex(self.state.color))
            self.hex_entry_row.set_text(self.state.color.upper())

            cal = self.state.calibration
            self.red_scale.set_value(round(cal.red_gain * 100))
            self.green_scale.set_value(round(cal.green_gain * 100))
            self.blue_scale.set_value(round(cal.blue_gain * 100))
            self.red_lbl.set_label(f"{round(cal.red_gain * 100)}%")
            self.green_lbl.set_label(f"{round(cal.green_gain * 100)}%")
            self.blue_lbl.set_label(f"{round(cal.blue_gain * 100)}%")

            if cal.channel_order in CHANNEL_ORDERS:
                self.order_row.set_selected(CHANNEL_ORDERS.index(cal.channel_order))

            self._refresh_hero()
        finally:
            self._updating_ui = False

    def _refresh_hero(self) -> None:
        if not self.state.enabled:
            bg = "#1c1c20"
            self.hero_title.set_label("Backlight Off")
            self.hex_badge.set_label("OFF")
            self.hw_badge.set_label("HID: disabled")
        elif self.state.mode == "preset":
            bg = "linear-gradient(135deg, #38bdf8, #818cf8, #f472b6)"
            self.hero_title.set_label(f"Preset: {self.state.preset.title()}")
            self.hex_badge.set_label("ANIMATION")
            self.hw_badge.set_label(f"-p {self.state.preset}")
        else:
            bg = self.state.color
            hw_hex = compute_hardware_hex(
                self.state.color, self.state.brightness, self.state.calibration
            )
            self.hero_title.set_label(f"Static · {self.state.brightness}%")
            self.hex_badge.set_label(self.state.color.upper())
            self.hw_badge.set_label(f"HID: #{hw_hex.upper()}")

        if bg.startswith("linear-gradient"):
            css = f".hero-swatch {{ background-image: {bg}; }}"
        else:
            css = f".hero-swatch {{ background-color: {bg}; background-image: none; }}"
        self._hero_css.load_from_string(css)

        # Active swatch highlight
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

        # Active preset check
        for pid, icon in self._preset_check_icons.items():
            icon.set_visible(
                self.state.enabled
                and self.state.mode == "preset"
                and self.state.preset == pid
            )

    def _schedule_apply(self, immediate: bool = False) -> None:
        if self._apply_timer_id is not None:
            GLib.source_remove(self._apply_timer_id)
            self._apply_timer_id = None

        if immediate:
            self._do_apply()
        else:
            self._apply_timer_id = GLib.timeout_add(45, self._do_apply)

    def _do_apply(self) -> bool:
        self._apply_timer_id = None
        self.state.save()
        apply_state(self.state)
        return False

    def _toast(self, message: str) -> None:
        toast = Adw.Toast.new(message)
        toast.set_timeout(2)
        self.toast_overlay.add_toast(toast)

    # --- Event Handlers ---

    def _on_power_toggled(self, switch: Gtk.Switch, state: bool) -> bool:
        if self._updating_ui:
            return False
        self.state.enabled = state
        self._refresh_hero()
        self._schedule_apply(immediate=True)
        return False

    def _on_brightness_changed(self, scale: Gtk.Scale) -> None:
        if self._updating_ui:
            return
        pct = int(round(scale.get_value()))
        self.state.brightness = pct
        self.state.enabled = pct > 0
        self.state.mode = "color"
        self.bright_value_lbl.set_label(f"{pct}%")
        self._updating_ui = True
        self.power_switch.set_active(self.state.enabled)
        self._updating_ui = False
        self._refresh_hero()
        self._schedule_apply(immediate=False)

    def _on_swatch_clicked(self, _btn: Gtk.Button, hex_val: str) -> None:
        self.state.enabled = True
        self.state.mode = "color"
        self.state.color = hex_val
        if self.state.brightness == 0:
            self.state.brightness = 100
        self._sync_ui_from_state()
        self._schedule_apply(immediate=True)

    def _on_color_dialog_changed(self, btn: Gtk.ColorDialogButton, _pspec) -> None:
        if self._updating_ui:
            return
        self.state.enabled = True
        self.state.mode = "color"
        self.state.color = hex_from_rgba(btn.get_rgba())
        if self.state.brightness == 0:
            self.state.brightness = 100
        self._sync_ui_from_state()
        self._schedule_apply(immediate=True)

    def _on_hex_entry_apply(self, entry: Adw.EntryRow) -> None:
        raw = entry.get_text().strip().lstrip("#")
        if len(raw) == 6 and all(c in "0123456789abcdefABCDEF" for c in raw):
            self.state.enabled = True
            self.state.mode = "color"
            self.state.color = f"#{raw.lower()}"
            self._sync_ui_from_state()
            self._schedule_apply(immediate=True)
        else:
            self._toast("Invalid hex color (use 6 digits, e.g. #c8f5ff)")

    def _on_preset_clicked(self, _widget, preset_id: str, label: str) -> None:
        self.state.enabled = True
        self.state.mode = "preset"
        self.state.preset = preset_id
        self._sync_ui_from_state()
        self._schedule_apply(immediate=True)
        self._toast(f"Applied preset: {label}")

    def _on_calibration_changed(self, _scale: Gtk.Scale) -> None:
        if self._updating_ui:
            return
        r = int(round(self.red_scale.get_value()))
        g = int(round(self.green_scale.get_value()))
        b = int(round(self.blue_scale.get_value()))
        self.state.calibration.red_gain = r / 100.0
        self.state.calibration.green_gain = g / 100.0
        self.state.calibration.blue_gain = b / 100.0
        self.red_lbl.set_label(f"{r}%")
        self.green_lbl.set_label(f"{g}%")
        self.blue_lbl.set_label(f"{b}%")
        if self.state.mode == "color" and self.state.enabled:
            self._refresh_hero()
            self._schedule_apply(immediate=False)
        else:
            self.state.save()

    def _on_channel_order_changed(self, row: Adw.ComboRow, _pspec) -> None:
        if self._updating_ui:
            return
        idx = row.get_selected()
        if 0 <= idx < len(CHANNEL_ORDERS):
            self.state.calibration.channel_order = CHANNEL_ORDERS[idx]
            self._refresh_hero()
            self._schedule_apply(immediate=True)

    def _on_preview_white_clicked(self, _btn: Gtk.Button) -> None:
        self.state.enabled = True
        self.state.mode = "color"
        self.state.color = "#ffffff"
        self.state.brightness = 100
        self._sync_ui_from_state()
        self._schedule_apply(immediate=True)
        self._toast("Showing calibrated Pure White (#FFFFFF)")

    def _on_reset_calibration_clicked(self, _btn: Gtk.Button) -> None:
        self.state.calibration = Calibration(
            channel_order="RGB", red_gain=1.0, green_gain=1.0, blue_gain=1.0
        )
        self._sync_ui_from_state()
        self._schedule_apply(immediate=True)
        self._toast("Calibration reset to 100% RGB")

    def _on_raw_test_clicked(
        self, _btn: Gtk.Button, raw_hex: str, label: str
    ) -> None:
        apply_raw_hex(raw_hex, self.state.model)
        self._toast(f"Sent raw {label} (#{raw_hex.upper()})")

    def _on_save_boot_clicked(self, _btn: Gtk.Button) -> None:
        self.state.save()
        ok, detail = save_boot_defaults(self.state)
        if ok:
            self._toast("Saved as boot, login & wake default!")
        else:
            self._toast(detail)


class MsiRgbApp(Adw.Application):
    def __init__(self):
        super().__init__(application_id=APP_ID)

    def do_activate(self) -> None:
        Adw.StyleManager.get_default().set_color_scheme(
            Adw.ColorScheme.PREFER_DARK
        )
        css = Gtk.CssProvider()
        css.load_from_string(BASE_CSS)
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
