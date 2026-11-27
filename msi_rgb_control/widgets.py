"""Custom Cairo widgets following SteelSeries GG / G HUB / Synapse conventions:
1. Inline 2D Saturation/Value + Hue Spectrum color picker
2. Live top-down virtual MSI Stealth 16 keyboard preview canvas
"""

from __future__ import annotations

import colorsys
import math
import time
from typing import Callable

import cairo
import gi

gi.require_version("Gtk", "4.0")
gi.require_version("Gdk", "4.0")

from gi.repository import GLib, Gtk  # noqa: E402


def hex_to_rgb01(hex_color: str) -> tuple[float, float, float]:
    clean = hex_color.lstrip("#")
    if len(clean) != 6:
        return (1.0, 1.0, 1.0)
    return (
        int(clean[0:2], 16) / 255.0,
        int(clean[2:4], 16) / 255.0,
        int(clean[4:6], 16) / 255.0,
    )


def rgb01_to_hex(r: float, g: float, b: float) -> str:
    ri = max(0, min(255, int(round(r * 255))))
    gi_ = max(0, min(255, int(round(g * 255))))
    bi = max(0, min(255, int(round(b * 255))))
    return f"#{ri:02x}{gi_:02x}{bi:02x}"


def _rounded_rect(
    cr: cairo.Context, x: float, y: float, w: float, h: float, r: float
) -> None:
    r = min(r, w / 2.0, h / 2.0)
    cr.new_sub_path()
    cr.arc(x + w - r, y + r, r, -math.pi / 2, 0)
    cr.arc(x + w - r, y + h - r, r, 0, math.pi / 2)
    cr.arc(x + r, y + h - r, r, math.pi / 2, math.pi)
    cr.arc(x + r, y + r, r, math.pi, 3 * math.pi / 2)
    cr.close_path()


class ColorSpectrumWidget(Gtk.Box):
    """Inline 2D Saturation-Value square + rainbow Hue bar (like G HUB / SteelSeries GG)."""

    def __init__(self, on_change: Callable[[str], None]):
        super().__init__(orientation=Gtk.Orientation.VERTICAL, spacing=10)
        self._on_change = on_change
        self._h = 0.53
        self._s = 0.22
        self._v = 1.0

        # 2D SV Pad
        self._sv_area = Gtk.DrawingArea()
        self._sv_area.set_content_height(155)
        self._sv_area.set_hexpand(True)
        self._sv_area.set_draw_func(self._draw_sv)
        self._sv_area.set_cursor_from_name("crosshair")

        sv_drag = Gtk.GestureDrag()
        sv_drag.connect("drag-begin", self._on_sv_drag_begin)
        sv_drag.connect("drag-update", self._on_sv_drag_update)
        self._sv_area.add_controller(sv_drag)
        self._sv_start = (0.0, 0.0)
        self.append(self._sv_area)

        # Horizontal Hue Bar
        self._hue_area = Gtk.DrawingArea()
        self._hue_area.set_content_height(18)
        self._hue_area.set_hexpand(True)
        self._hue_area.set_draw_func(self._draw_hue)
        self._hue_area.set_cursor_from_name("ew-resize")

        hue_drag = Gtk.GestureDrag()
        hue_drag.connect("drag-begin", self._on_hue_drag_begin)
        hue_drag.connect("drag-update", self._on_hue_drag_update)
        self._hue_area.add_controller(hue_drag)
        self._hue_start = 0.0
        self.append(self._hue_area)

    def set_hex(self, hex_color: str) -> None:
        r, g, b = hex_to_rgb01(hex_color)
        h, s, v = colorsys.rgb_to_hsv(r, g, b)
        if s > 0.01:
            self._h = h
        self._s = s
        self._v = v
        self._sv_area.queue_draw()
        self._hue_area.queue_draw()

    def _emit(self) -> None:
        r, g, b = colorsys.hsv_to_rgb(self._h, self._s, self._v)
        self._on_change(rgb01_to_hex(r, g, b))

    def _update_sv(self, x: float, y: float) -> None:
        w = max(1, self._sv_area.get_width())
        h = max(1, self._sv_area.get_height())
        self._s = max(0.0, min(1.0, x / w))
        self._v = max(0.0, min(1.0, 1.0 - (y / h)))
        self._sv_area.queue_draw()
        self._emit()

    def _on_sv_drag_begin(self, _g, x: float, y: float) -> None:
        self._sv_start = (x, y)
        self._update_sv(x, y)

    def _on_sv_drag_update(self, _g, dx: float, dy: float) -> None:
        self._update_sv(self._sv_start[0] + dx, self._sv_start[1] + dy)

    def _update_hue(self, x: float) -> None:
        w = max(1, self._hue_area.get_width())
        self._h = max(0.0, min(1.0, x / w))
        self._sv_area.queue_draw()
        self._hue_area.queue_draw()
        self._emit()

    def _on_hue_drag_begin(self, _g, x: float, _y: float) -> None:
        self._hue_start = x
        self._update_hue(x)

    def _on_hue_drag_update(self, _g, dx: float, _dy: float) -> None:
        self._update_hue(self._hue_start + dx)

    def _draw_sv(self, _area, cr: cairo.Context, w: int, h: int) -> None:
        _rounded_rect(cr, 0, 0, w, h, 10)
        cr.clip()

        # Base pure hue
        hr, hg, hb = colorsys.hsv_to_rgb(self._h, 1.0, 1.0)
        cr.set_source_rgb(hr, hg, hb)
        cr.rectangle(0, 0, w, h)
        cr.fill()

        # White -> transparent horizontal gradient (saturation)
        sat_grad = cairo.LinearGradient(0, 0, w, 0)
        sat_grad.add_color_stop_rgba(0, 1, 1, 1, 1)
        sat_grad.add_color_stop_rgba(1, 1, 1, 1, 0)
        cr.set_source(sat_grad)
        cr.rectangle(0, 0, w, h)
        cr.fill()

        # Transparent -> black vertical gradient (value)
        val_grad = cairo.LinearGradient(0, 0, 0, h)
        val_grad.add_color_stop_rgba(0, 0, 0, 0, 0)
        val_grad.add_color_stop_rgba(1, 0, 0, 0, 1)
        cr.set_source(val_grad)
        cr.rectangle(0, 0, w, h)
        cr.fill()

        # Subtle border
        cr.reset_clip()
        _rounded_rect(cr, 0.5, 0.5, w - 1, h - 1, 10)
        cr.set_source_rgba(1, 1, 1, 0.14)
        cr.set_line_width(1)
        cr.stroke()

        # Selection ring thumb
        cx = self._s * w
        cy = (1.0 - self._v) * h
        cx = max(7, min(w - 7, cx))
        cy = max(7, min(h - 7, cy))

        cr.arc(cx, cy, 7.5, 0, 2 * math.pi)
        cr.set_source_rgba(0, 0, 0, 0.6)
        cr.set_line_width(3)
        cr.stroke()

        cr.arc(cx, cy, 6.5, 0, 2 * math.pi)
        cr.set_source_rgb(1, 1, 1)
        cr.set_line_width(2)
        cr.stroke()

    def _draw_hue(self, _area, cr: cairo.Context, w: int, h: int) -> None:
        _rounded_rect(cr, 0, 2, w, h - 4, (h - 4) / 2.0)
        cr.clip()

        grad = cairo.LinearGradient(0, 0, w, 0)
        stops = [
            (0.0, (1, 0, 0)),
            (1 / 6, (1, 1, 0)),
            (2 / 6, (0, 1, 0)),
            (3 / 6, (0, 1, 1)),
            (4 / 6, (0, 0, 1)),
            (5 / 6, (1, 0, 1)),
            (1.0, (1, 0, 0)),
        ]
        for pos, (r, g, b) in stops:
            grad.add_color_stop_rgb(pos, r, g, b)
        cr.set_source(grad)
        cr.rectangle(0, 0, w, h)
        cr.fill()

        cr.reset_clip()
        tx = max(8, min(w - 8, self._h * w))
        ty = h / 2.0
        hr, hg, hb = colorsys.hsv_to_rgb(self._h, 1.0, 1.0)

        cr.arc(tx, ty, 8, 0, 2 * math.pi)
        cr.set_source_rgb(hr, hg, hb)
        cr.fill()

        cr.arc(tx, ty, 8, 0, 2 * math.pi)
        cr.set_source_rgb(1, 1, 1)
        cr.set_line_width(2.2)
        cr.stroke()


# MSI Stealth 16 compact 96% layout (label, width_units)
KEYBOARD_ROWS: list[list[tuple[str, float]]] = [
    [
        ("Esc", 1.0), ("F1", 1.0), ("F2", 1.0), ("F3", 1.0), ("F4", 1.0),
        ("F5", 1.0), ("F6", 1.0), ("F7", 1.0), ("F8", 1.0), ("F9", 1.0),
        ("F10", 1.0), ("F11", 1.0), ("F12", 1.0), ("Prt", 1.0), ("Del", 1.0),
        ("Home", 1.0), ("PgUp", 1.0), ("PgDn", 1.0), ("End", 1.0),
    ],
    [
        ("`", 1.0), ("1", 1.0), ("2", 1.0), ("3", 1.0), ("4", 1.0),
        ("5", 1.0), ("6", 1.0), ("7", 1.0), ("8", 1.0), ("9", 1.0),
        ("0", 1.0), ("-", 1.0), ("=", 1.0), ("Bksp", 2.0),
        ("Num", 1.0), ("/", 1.0), ("*", 1.0), ("-", 1.0),
    ],
    [
        ("Tab", 1.5), ("Q", 1.0), ("W", 1.0), ("E", 1.0), ("R", 1.0),
        ("T", 1.0), ("Y", 1.0), ("U", 1.0), ("I", 1.0), ("O", 1.0),
        ("P", 1.0), ("[", 1.0), ("]", 1.0), ("\\", 1.5),
        ("7", 1.0), ("8", 1.0), ("9", 1.0), ("+", 1.0),
    ],
    [
        ("Caps", 1.8), ("A", 1.0), ("S", 1.0), ("D", 1.0), ("F", 1.0),
        ("G", 1.0), ("H", 1.0), ("J", 1.0), ("K", 1.0), ("L", 1.0),
        (";", 1.0), ("'", 1.0), ("Enter", 2.2),
        ("4", 1.0), ("5", 1.0), ("6", 1.0), ("+", 1.0),
    ],
    [
        ("Shift", 2.3), ("Z", 1.0), ("X", 1.0), ("C", 1.0), ("V", 1.0),
        ("B", 1.0), ("N", 1.0), ("M", 1.0), (",", 1.0), (".", 1.0),
        ("/", 1.0), ("Shift", 1.7), ("Up", 1.0),
        ("1", 1.0), ("2", 1.0), ("3", 1.0), ("Ent", 1.0),
    ],
    [
        ("Ctrl", 1.3), ("Fn", 1.0), ("Win", 1.0), ("Alt", 1.2),
        ("", 5.5), ("Alt", 1.0), ("Ctrl", 1.0),
        ("<", 1.0), ("v", 1.0), (">", 1.0),
        ("0", 2.0), (".", 1.0), ("Ent", 1.0),
    ],
]


class VirtualKeyboardWidget(Gtk.DrawingArea):
    """Live top-down MSI Stealth 16 keyboard canvas with backlit glow and preset animations."""

    def __init__(self):
        super().__init__()
        self.set_hexpand(True)
        self.set_vexpand(True)
        self.set_content_width(560)
        self.set_content_height(240)
        self.set_draw_func(self._draw)

        self._enabled = True
        self._mode = "color"
        self._hex_color = "#c8f5ff"
        self._brightness = 100
        self._preset = "default"
        self._anim_timer_id: int | None = None
        self._t0 = time.monotonic()

    def update_visual(
        self,
        enabled: bool,
        mode: str,
        hex_color: str,
        brightness: int,
        preset: str,
    ) -> None:
        self._enabled = enabled
        self._mode = mode
        self._hex_color = hex_color
        self._brightness = brightness
        self._preset = preset

        should_animate = enabled and mode == "preset"
        if should_animate and self._anim_timer_id is None:
            self._anim_timer_id = GLib.timeout_add(33, self._on_tick)
        elif not should_animate and self._anim_timer_id is not None:
            GLib.source_remove(self._anim_timer_id)
            self._anim_timer_id = None

        self.queue_draw()

    def _on_tick(self) -> bool:
        self.queue_draw()
        return True

    def _key_rgb(self, nx: float, ny: float, t: float) -> tuple[float, float, float]:
        if not self._enabled:
            return (0.0, 0.0, 0.0)

        if self._mode == "color":
            r, g, b = hex_to_rgb01(self._hex_color)
            scale = max(0.0, min(1.0, self._brightness / 100.0))
            return (r * scale, g * scale, b * scale)

        # Animated hardware preset visual approximation
        p = self._preset
        if p == "aqua":
            wave = 0.5 + 0.5 * math.sin(nx * 5.0 - t * 2.2 + ny * 1.2)
            return colorsys.hsv_to_rgb(0.50 + 0.10 * wave, 0.85, 0.95)
        if p == "chakra":
            h = (0.02 + 0.14 * (0.5 + 0.5 * math.sin(nx * 4.0 + t * 2.0))) % 1.0
            return colorsys.hsv_to_rgb(h, 0.92, 1.0)
        if p == "disco":
            cell = int(nx * 14) * 7 + int(ny * 6) * 13 + int(t * 4.5)
            h = ((cell * 0.173) % 1.0)
            return colorsys.hsv_to_rgb(h, 0.95, 1.0)
        if p == "drain":
            dist = abs(nx - 0.5) * 2.0
            h = (0.55 + dist * 0.25 - t * 0.4) % 1.0
            return colorsys.hsv_to_rgb(h, 0.88, 0.95)
        if p == "freeway":
            stripe = 0.5 + 0.5 * math.sin(nx * 10.0 - t * 5.0)
            return (0.15 + 0.85 * stripe, 0.1 + 0.35 * stripe, 1.0)
        if p == "rainbow-split":
            dist = abs(nx - 0.5)
            h = (dist * 1.4 - t * 0.35) % 1.0
            return colorsys.hsv_to_rgb(h, 0.9, 1.0)
        if p == "roulette":
            angle = math.atan2(ny - 0.5, nx - 0.5) / (2 * math.pi)
            h = (angle - t * 0.45) % 1.0
            return colorsys.hsv_to_rgb(h, 0.92, 1.0)

        # "default" smooth SteelSeries rainbow wave
        h = (nx * 0.75 - t * 0.22) % 1.0
        return colorsys.hsv_to_rgb(h, 0.88, 1.0)

    def _draw(self, _area, cr: cairo.Context, w: int, h: int) -> None:
        t = time.monotonic() - self._t0

        # Aspect-fit keyboard deck inside available area
        total_units = 19.0
        num_rows = len(KEYBOARD_ROWS)
        pad_x = 18.0
        pad_y = 18.0
        inner_pad = 12.0
        gap = 4.0

        avail_w = max(200.0, w - pad_x * 2)
        avail_h = max(120.0, h - pad_y * 2)

        unit_w = (avail_w - inner_pad * 2 - gap * 18) / total_units
        unit_h = (avail_h - inner_pad * 2 - gap * (num_rows - 1)) / num_rows
        unit = min(unit_w, unit_h * 1.05)

        deck_w = total_units * unit + gap * 18 + inner_pad * 2
        deck_h = num_rows * (unit * 0.95) + gap * (num_rows - 1) + inner_pad * 2

        ox = (w - deck_w) / 2.0
        oy = (h - deck_h) / 2.0

        # Ambient under-chassis glow matching active color
        if self._enabled:
            gr, gg, gb = self._key_rgb(0.5, 0.5, t)
            glow = cairo.RadialGradient(
                w / 2, h / 2, deck_h * 0.1, w / 2, h / 2, deck_w * 0.55
            )
            glow.add_color_stop_rgba(0, gr, gg, gb, 0.22)
            glow.add_color_stop_rgba(1, gr, gg, gb, 0.0)
            cr.set_source(glow)
            cr.rectangle(0, 0, w, h)
            cr.fill()

        # Laptop aluminum keyboard tray
        _rounded_rect(cr, ox, oy, deck_w, deck_h, 14)
        tray_grad = cairo.LinearGradient(ox, oy, ox, oy + deck_h)
        tray_grad.add_color_stop_rgb(0, 0.13, 0.14, 0.16)
        tray_grad.add_color_stop_rgb(1, 0.09, 0.10, 0.12)
        cr.set_source(tray_grad)
        cr.fill_preserve()
        cr.set_source_rgba(1, 1, 1, 0.10)
        cr.set_line_width(1.2)
        cr.stroke()

        # Draw keys
        key_h = unit * 0.95
        cr.select_font_face("Sans", cairo.FONT_SLANT_NORMAL, cairo.FONT_WEIGHT_BOLD)
        font_size = max(7.0, min(10.5, unit * 0.30))
        cr.set_font_size(font_size)

        for r_idx, row in enumerate(KEYBOARD_ROWS):
            row_units = sum(u for _, u in row)
            row_gaps = gap * (len(row) - 1)
            row_scale = (deck_w - inner_pad * 2 - row_gaps) / row_units

            kx = ox + inner_pad
            ky = oy + inner_pad + r_idx * (key_h + gap)
            ny = r_idx / max(1, num_rows - 1)

            for label, width_u in row:
                kw = width_u * row_scale
                nx = ((kx - ox) + kw / 2.0) / deck_w
                kr, kg, kb = self._key_rgb(nx, ny, t)

                # Soft LED back-plate bleed behind keycap
                if self._enabled and (kr + kg + kb) > 0.02:
                    _rounded_rect(cr, kx - 1.2, ky - 1.2, kw + 2.4, key_h + 2.4, 6)
                    cr.set_source_rgba(kr, kg, kb, 0.42)
                    cr.fill()

                # Keycap body
                _rounded_rect(cr, kx, ky, kw, key_h, 5)
                cr.set_source_rgb(0.15, 0.16, 0.19)
                cr.fill_preserve()

                # Subtle lit edge
                if self._enabled and (kr + kg + kb) > 0.02:
                    cr.set_source_rgba(kr, kg, kb, 0.72)
                    cr.set_line_width(1.0)
                else:
                    cr.set_source_rgba(1, 1, 1, 0.08)
                    cr.set_line_width(0.8)
                cr.stroke()

                # Keycap legend (illuminated by LED color)
                if label:
                    ext = cr.text_extents(label)
                    tx = kx + (kw - ext.width) / 2.0 - ext.x_bearing
                    ty = ky + (key_h - ext.height) / 2.0 - ext.y_bearing
                    if self._enabled and (kr + kg + kb) > 0.05:
                        # Lift legend slightly toward white for readability
                        lr = min(1.0, kr * 0.85 + 0.18)
                        lg = min(1.0, kg * 0.85 + 0.18)
                        lb = min(1.0, kb * 0.85 + 0.18)
                        cr.set_source_rgba(lr, lg, lb, 0.96)
                    else:
                        cr.set_source_rgba(1, 1, 1, 0.32)
                    cr.move_to(tx, ty)
                    cr.show_text(label)

                kx += kw + gap
