"""WCAG 2.1/2.2 color parsing, relative luminance, contrast ratio, and auto-remediation."""

from __future__ import annotations

import re
from typing import Optional, Tuple

RGB = Tuple[int, int, int]

NAMED_COLORS: dict[str, RGB] = {
    "black": (0, 0, 0),
    "white": (255, 255, 255),
    "red": (255, 0, 0),
    "green": (0, 128, 0),
    "blue": (0, 0, 255),
    "yellow": (255, 255, 0),
    "gray": (128, 128, 128),
    "grey": (128, 128, 128),
    "lightgray": (211, 211, 211),
    "lightgrey": (211, 211, 211),
    "darkgray": (169, 169, 169),
    "darkgrey": (169, 169, 169),
    "silver": (192, 192, 192),
    "navy": (0, 0, 128),
    "teal": (0, 128, 128),
    "orange": (255, 165, 0),
    "purple": (128, 0, 128),
    "pink": (255, 192, 203),
    "cyan": (0, 255, 255),
    "magenta": (255, 0, 255),
    "maroon": (128, 0, 0),
    "olive": (128, 128, 0),
    "lime": (0, 255, 0),
    "aqua": (0, 255, 255),
    "fuchsia": (255, 0, 255),
}

_HEX_RE = re.compile(r"^#([0-9a-fA-F]{3}|[0-9a-fA-F]{6})$")
_RGB_RE = re.compile(
    r"^rgba?\(\s*(\d{1,3})\s*,\s*(\d{1,3})\s*,\s*(\d{1,3})(?:\s*,\s*([\d.]+))?\s*\)$",
    re.IGNORECASE,
)


def parse_css_color(value: str) -> Optional[RGB]:
    """Parse a hex, opaque rgb/rgba, or common named CSS color into an (R, G, B) tuple."""
    if not value:
        return None
    cleaned = value.strip().lower().split("!")[0].strip()
    if cleaned in ("transparent", "inherit", "initial", "currentcolor", "unset"):
        return None
    if cleaned in NAMED_COLORS:
        return NAMED_COLORS[cleaned]

    m_hex = _HEX_RE.match(cleaned)
    if m_hex:
        h = m_hex.group(1)
        if len(h) == 3:
            h = "".join(c * 2 for c in h)
        return (int(h[0:2], 16), int(h[2:4], 16), int(h[4:6], 16))

    m_rgb = _RGB_RE.match(cleaned)
    if m_rgb:
        alpha_str = m_rgb.group(4)
        if alpha_str is not None and float(alpha_str) < 0.85:
            return None
        r, g, b = (int(m_rgb.group(i)) for i in (1, 2, 3))
        if all(0 <= c <= 255 for c in (r, g, b)):
            return (r, g, b)

    return None


def rgb_to_hex(rgb: RGB) -> str:
    return f"#{rgb[0]:02x}{rgb[1]:02x}{rgb[2]:02x}"


def relative_luminance(rgb: RGB) -> float:
    """Compute WCAG 2.x relative luminance for an sRGB color."""
    def _channel(c: int) -> float:
        s = c / 255.0
        return s / 12.92 if s <= 0.03928 else ((s + 0.055) / 1.055) ** 2.4

    r, g, b = (_channel(v) for v in rgb)
    return 0.2126 * r + 0.7152 * g + 0.0722 * b


def contrast_ratio(fg: RGB, bg: RGB) -> float:
    """Compute WCAG contrast ratio between 1.0 and 21.0."""
    l1 = relative_luminance(fg)
    l2 = relative_luminance(bg)
    lighter, darker = (l1, l2) if l1 >= l2 else (l2, l1)
    return (lighter + 0.05) / (darker + 0.05)


def suggest_compliant_foreground(
    fg: RGB, bg: RGB, target_ratio: float = 4.5
) -> Tuple[str, float]:
    """Find the closest darkened or lightened foreground hex achieving target_ratio."""
    bg_lum = relative_luminance(bg)
    fg_lum = relative_luminance(fg)

    prefer_darken = bg_lum >= 0.35 if abs(bg_lum - fg_lum) < 0.1 else fg_lum <= bg_lum
    directions = [0.0, 255.0] if prefer_darken else [255.0, 0.0]

    for target_val in directions:
        best: Optional[Tuple[RGB, float]] = None
        low, high = 0.0, 1.0
        for _ in range(18):
            mid = (low + high) / 2.0
            cand = (
                int(round(fg[0] + (target_val - fg[0]) * mid)),
                int(round(fg[1] + (target_val - fg[1]) * mid)),
                int(round(fg[2] + (target_val - fg[2]) * mid)),
            )
            ratio = contrast_ratio(cand, bg)
            if ratio >= target_ratio:
                best = (cand, ratio)
                high = mid
            else:
                low = mid
        if best is not None:
            return rgb_to_hex(best[0]), round(best[1], 2)

    fallback = (0, 0, 0) if bg_lum > 0.179 else (255, 255, 255)
    return rgb_to_hex(fallback), round(contrast_ratio(fallback, bg), 2)
