"""Deterministic HTML/CSS auto-patcher and unified git diff generator."""

from __future__ import annotations

import difflib
import re
from typing import Tuple

from bs4 import BeautifulSoup

from .contrast import contrast_ratio, parse_css_color, suggest_compliant_foreground
from .scanner import OVERLAY_VENDORS, ScanResult, _accessible_name, _parse_style


def generate_patched_html(html: str) -> Tuple[str, int]:
    """Apply safe, deterministic WCAG 2.2 source fixes and return (patched_html, fix_count)."""
    if not html or not html.strip():
        return html, 0

    soup = BeautifulSoup(html, "lxml")
    fixes = 0

    # 1. Remove known runtime overlay scripts
    all_markers = [m for _, _, markers in OVERLAY_VENDORS for m in markers]
    for script in list(soup.find_all("script")):
        src = (script.get("src") or "").lower()
        body = (script.string or "").lower()
        if any(m in src or m in body for m in all_markers):
            script.decompose()
            fixes += 1

    # 2. Ensure <html lang="en">
    html_tag = soup.find("html")
    if html_tag and not (html_tag.get("lang") or "").strip():
        html_tag["lang"] = "en"
        fixes += 1

    # 3. Fix viewport zoom lock
    for meta in soup.find_all("meta", attrs={"name": re.compile(r"^viewport$", re.I)}):
        content = (meta.get("content") or "").lower()
        if "user-scalable=no" in content or "user-scalable=0" in content or "maximum-scale=1" in content:
            meta["content"] = "width=device-width, initial-scale=1"
            fixes += 1

    # 4. Add missing alt attributes on <img>
    for img in soup.find_all("img"):
        if (img.get("aria-hidden") or "").lower() == "true":
            continue
        if not img.has_attr("alt"):
            img["alt"] = "TODO: describe image"
            fixes += 1

    # 5. Add aria-label on empty <button> and <a href>
    for btn in soup.find_all("button"):
        if (btn.get("aria-hidden") or "").lower() == "true":
            continue
        if not _accessible_name(btn, soup):
            btn["aria-label"] = "TODO: describe button action"
            if not btn.get("type"):
                btn["type"] = "button"
            fixes += 1

    for a in soup.find_all("a", href=True):
        if (a.get("aria-hidden") or "").lower() == "true":
            continue
        if not _accessible_name(a, soup):
            a["aria-label"] = "TODO: describe link destination"
            fixes += 1

    # 6. Normalize positive tabindex -> 0
    for el in soup.find_all(attrs={"tabindex": True}):
        raw = str(el.get("tabindex")).strip()
        if raw.isdigit() and int(raw) > 0:
            el["tabindex"] = "0"
            fixes += 1

    # 7. Add title to untitled <iframe>
    for iframe in soup.find_all("iframe"):
        if (iframe.get("aria-hidden") or "").lower() == "true":
            continue
        if not (iframe.get("title") or "").strip():
            iframe["title"] = "TODO: describe embedded content"
            fixes += 1

    # 8. Fix inline low-contrast text colors to nearest WCAG AA hex
    for el in soup.find_all(style=True):
        style_str = el.get("style") or ""
        props = _parse_style(style_str)
        fg = parse_css_color(props.get("color", ""))
        bg = parse_css_color(props.get("background-color", "") or props.get("background", ""))
        if fg and bg and contrast_ratio(fg, bg) < 4.5:
            fixed_hex, _ = suggest_compliant_foreground(fg, bg, 4.5)
            new_style = re.sub(
                r"(color\s*:\s*)([^;]+)",
                rf"\g<1>{fixed_hex}",
                style_str,
                count=1,
                flags=re.IGNORECASE,
            )
            if new_style != style_str:
                el["style"] = new_style
                fixes += 1

    return soup.prettify(), fixes


def generate_unified_diff(result: ScanResult, filename: str = "index.html") -> str:
    """Produce a real unified git diff from the scanned HTML and deterministic fixes."""
    if not result.source_html:
        return ""
    before_pretty = BeautifulSoup(result.source_html, "lxml").prettify()
    after_pretty, fix_count = generate_patched_html(result.source_html)
    if fix_count == 0 or before_pretty == after_pretty:
        return "# No automated HTML structural patches needed.\n"

    diff_lines = list(
        difflib.unified_diff(
            before_pretty.splitlines(keepends=True),
            after_pretty.splitlines(keepends=True),
            fromfile=f"a/{filename}",
            tofile=f"b/{filename}",
            n=2,
        )
    )
    return "".join(diff_lines)
