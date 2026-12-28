"""Deterministic WCAG 2.2 AA, ADA Title III, EAA, and Accessibility Overlay scanner."""

from __future__ import annotations

from dataclasses import asdict, dataclass, field
from datetime import datetime, timezone
import math
import re
from typing import Any, Dict, List, Optional, Tuple
from urllib.parse import urlparse

from bs4 import BeautifulSoup, Tag
import requests

from .contrast import contrast_ratio, parse_css_color, rgb_to_hex, suggest_compliant_foreground

SEVERITY_WEIGHTS = {
    "critical": 14,
    "serious": 8,
    "moderate": 4,
    "minor": 2,
}

EFFORT_MINUTES = {
    "critical": 18,
    "serious": 12,
    "moderate": 8,
    "minor": 5,
}

OVERLAY_VENDORS: List[Tuple[str, str, List[str]]] = [
    (
        "accessiBe",
        "FTC fined accessiBe $1M for deceptive compliance claims; overlays do not remediate underlying DOM defects.",
        ["acsbapp.com", "acsbscript", "accessibe", "acsb-trigger"],
    ),
    (
        "UserWay",
        "Runtime accessibility overlays leave source DOM defects intact and are frequently cited in ADA Title III demand letters.",
        ["cdn.userway.org", "userway.org/widget", "userway_widget"],
    ),
    (
        "AudioEye",
        "Client-side overlay scripts do not replace native semantic HTML/ARIA fixes required for WCAG 2.2 AA & EAA.",
        ["wsmcdn.audioeye.com", "audioeye.com/ae.js", "audioeye-toolbar"],
    ),
    (
        "EqualWeb",
        "JavaScript accessibility toolbars do not fix underlying markup, keyboard traps, or automated CI regressions.",
        ["cdn.equalweb.com", "equalweb.com/assets"],
    ),
    (
        "MaxAccess / ReciteMe",
        "Third-party widget overlays do not cure source-code WCAG 2.2 failures.",
        ["maxaccess.io", "reciteme.com", "oneclickaccessibility"],
    ),
]

GENERIC_LINK_TEXTS = {
    "click here",
    "here",
    "read more",
    "more",
    "learn more",
    "details",
    "link",
    "this link",
    "go",
}

FILENAME_ALT_RE = re.compile(
    r"^(img[_-]?\d+|dsc[_-]?\d+|image\d*|photo\d*|screenshot.*|untitled.*|banner\d*|\S+\.(png|jpe?g|gif|webp|svg|avif))$",
    re.IGNORECASE,
)

STYLE_DECL_RE = re.compile(r"([a-zA-Z-]+)\s*:\s*([^;]+)")
CSS_RULE_RE = re.compile(r"([^{}@]+)\{([^{}]+)\}")
PX_RE = re.compile(r"([\d.]+)\s*px", re.IGNORECASE)


@dataclass
class Finding:
    rule_id: str
    title: str
    severity: str  # critical | serious | moderate | minor
    wcag: str
    eaa_ada_impact: str
    selector: str
    message: str
    snippet: str
    fixed_snippet: str
    recommendation: str
    effort_minutes: int = 10

    def to_dict(self) -> Dict[str, Any]:
        return asdict(self)


@dataclass
class ScanResult:
    target: str
    scanned_at: str
    score: int
    grade: str
    legal_risk: str
    overlays_detected: List[str]
    total_issues: int
    severity_counts: Dict[str, int]
    estimated_remediation_hours: float
    suggested_agency_quote_usd: int
    page_title: str
    html_bytes: int
    findings: List[Finding] = field(default_factory=list)
    source_html: str = ""

    def to_dict(self, include_html: bool = False) -> Dict[str, Any]:
        data = {
            "target": self.target,
            "scanned_at": self.scanned_at,
            "score": self.score,
            "grade": self.grade,
            "legal_risk": self.legal_risk,
            "overlays_detected": self.overlays_detected,
            "total_issues": self.total_issues,
            "severity_counts": self.severity_counts,
            "estimated_remediation_hours": self.estimated_remediation_hours,
            "suggested_agency_quote_usd": self.suggested_agency_quote_usd,
            "page_title": self.page_title,
            "html_bytes": self.html_bytes,
            "findings": [f.to_dict() for f in self.findings],
        }
        if include_html:
            data["source_html"] = self.source_html
        return data


def _parse_style(style_str: str) -> Dict[str, str]:
    props: Dict[str, str] = {}
    for match in STYLE_DECL_RE.finditer(style_str or ""):
        props[match.group(1).strip().lower()] = match.group(2).strip()
    return props


def _short_snippet(tag: Tag, limit: int = 240) -> str:
    raw = str(tag).strip()
    raw = re.sub(r"\s+", " ", raw)
    if len(raw) > limit:
        return raw[: limit - 3] + "..."
    return raw


def _selector_for(tag: Tag) -> str:
    name = tag.name or "element"
    tag_id = tag.get("id")
    if tag_id:
        return f"{name}#{tag_id}"
    classes = tag.get("class")
    if classes:
        if isinstance(classes, list):
            cls_part = ".".join(str(c) for c in classes[:2] if c)
        else:
            cls_part = str(classes).strip().replace(" ", ".")
        if cls_part:
            return f"{name}.{cls_part}"
    return name


def _accessible_name(tag: Tag, soup: BeautifulSoup) -> str:
    aria_label = (tag.get("aria-label") or "").strip()
    if aria_label:
        return aria_label
    labelled_by = (tag.get("aria-labelledby") or "").strip()
    if labelled_by:
        parts = []
        for ref_id in labelled_by.split():
            ref = soup.find(id=ref_id)
            if ref:
                parts.append(ref.get_text(" ", strip=True))
        if any(parts):
            return " ".join(p for p in parts if p)
    text = tag.get_text(" ", strip=True)
    if text:
        return text
    for img in tag.find_all("img"):
        alt = (img.get("alt") or "").strip()
        if alt:
            return alt
    for svg in tag.find_all("svg"):
        s_label = (svg.get("aria-label") or "").strip()
        if s_label:
            return s_label
        title_el = svg.find("title")
        if title_el and title_el.get_text(strip=True):
            return title_el.get_text(strip=True)
    title_attr = (tag.get("title") or "").strip()
    return title_attr


def _extract_px(val: Optional[str]) -> Optional[float]:
    if not val:
        return None
    m = PX_RE.search(val)
    return float(m.group(1)) if m else None


def fetch_url_html(url: str, timeout: int = 12) -> Tuple[str, str]:
    """Fetch HTML from a public http/https URL safely."""
    parsed = urlparse(url.strip())
    if not parsed.scheme:
        url = "https://" + url.strip()
        parsed = urlparse(url)
    if parsed.scheme not in ("http", "https") or not parsed.netloc:
        raise ValueError("Please provide a valid http:// or https:// URL.")

    headers = {
        "User-Agent": (
            "Mozilla/5.0 (compatible; ClearDOM-AuditBot/1.0; +https://cleardom.dev/bot)"
        ),
        "Accept": "text/html,application/xhtml+xml;q=0.9,*/*;q=0.8",
    }
    resp = requests.get(url, headers=headers, timeout=timeout, allow_redirects=True)
    resp.raise_for_status()
    return resp.url, resp.text


def scan_html(html: str, target: str = "inline-html") -> ScanResult:
    """Run all 20 deterministic WCAG 2.2 AA / ADA / EAA & overlay checks on HTML."""
    soup = BeautifulSoup(html or "", "lxml")
    findings: List[Finding] = []
    overlays_detected: List[str] = []
    html_lower = (html or "").lower()

    # 1. Accessibility Overlay Widget Detector (Inspect <script>, <link>, and widget DOM attrs only)
    script_blobs = " ".join(
        f"{(s.get('src') or '')} {(s.string or '')}" for s in soup.find_all("script")
    ).lower()
    link_blobs = " ".join((l.get("href") or "") for l in soup.find_all("link")).lower()
    widget_attrs = " ".join(
        f"{el.get('id') or ''} {' '.join(el.get('class') or []) if isinstance(el.get('class'), list) else (el.get('class') or '')}"
        for el in soup.find_all(True)
        if el.get("id") or el.get("class")
    ).lower()
    inspect_surface = f"{script_blobs} {link_blobs} {widget_attrs}"

    for vendor, reason, markers in OVERLAY_VENDORS:
        matched_marker = next((m for m in markers if m in inspect_surface), None)
        if matched_marker:
            overlays_detected.append(vendor)
            script_tag = soup.find(
                "script",
                src=lambda s: bool(s and matched_marker in s.lower()),
            )
            snippet = _short_snippet(script_tag) if script_tag else f"<!-- Detected {vendor} marker: {matched_marker} -->"
            findings.append(
                Finding(
                    rule_id="overlay-widget-detected",
                    title=f"Third-Party Accessibility Overlay Detected ({vendor})",
                    severity="critical",
                    wcag="WCAG 2.2 AA / FTC Enforcement / ADA Title III",
                    eaa_ada_impact="High legal exposure — overlays are actively targeted in ADA demand letters and do not satisfy EAA compliance.",
                    selector="script[src]",
                    message=f"Detected {vendor} runtime overlay ({matched_marker}). {reason}",
                    snippet=snippet,
                    fixed_snippet=f"<!-- Removed {vendor} overlay script; apply native source-code WCAG 2.2 patches below -->",
                    recommendation=f"Remove the {vendor} script tag and remediate the underlying DOM/CSS defects directly in source code.",
                    effort_minutes=20,
                )
            )

    # 2. <html lang="...">
    html_tag = soup.find("html")
    lang_val = (html_tag.get("lang") or "").strip() if html_tag else ""
    if not lang_val or not re.match(r"^[a-zA-Z]{2,3}(-[a-zA-Z0-9]{2,8})*$", lang_val):
        findings.append(
            Finding(
                rule_id="html-has-lang",
                title="Missing or Invalid Document Language",
                severity="serious",
                wcag="WCAG 3.1.1 (Level A)",
                eaa_ada_impact="Screen readers mispronounce page content when document language is missing.",
                selector="html",
                message="The <html> element is missing a valid BCP 47 lang attribute.",
                snippet="<html>" if not html_tag else f'<html lang="{lang_val}">',
                fixed_snippet='<html lang="en">',
                recommendation='Add a valid lang attribute (e.g. lang="en") to the root <html> element.',
                effort_minutes=5,
            )
        )

    # 3. <title>
    title_tag = soup.find("title")
    page_title = title_tag.get_text(" ", strip=True) if title_tag else ""
    if not page_title:
        findings.append(
            Finding(
                rule_id="document-title",
                title="Missing or Empty Page <title>",
                severity="serious",
                wcag="WCAG 2.4.2 (Level A)",
                eaa_ada_impact="Screen reader users rely on <title> to identify the current view immediately on navigation.",
                selector="head > title",
                message="Document has no non-empty <title> element.",
                snippet="<head></head>",
                fixed_snippet="<head>\n  <title>Descriptive Page Name | Brand</title>\n</head>",
                recommendation="Add a concise, unique <title> inside <head> describing the page purpose.",
                effort_minutes=5,
            )
        )

    # 4. Meta viewport pinch-to-zoom lock
    for meta in soup.find_all("meta", attrs={"name": re.compile(r"^viewport$", re.I)}):
        content = (meta.get("content") or "").lower()
        blocks_zoom = "user-scalable=no" in content or "user-scalable=0" in content
        max_scale_match = re.search(r"maximum-scale\s*=\s*([\d.]+)", content)
        low_max_scale = bool(max_scale_match and float(max_scale_match.group(1)) < 2.0)
        if blocks_zoom or low_max_scale:
            findings.append(
                Finding(
                    rule_id="meta-viewport-zoom",
                    title="Viewport Disables Pinch-to-Zoom",
                    severity="critical",
                    wcag="WCAG 1.4.4 (Level AA)",
                    eaa_ada_impact="Low-vision mobile users cannot zoom text to 200%, a primary EAA & ADA mobile violation.",
                    selector='meta[name="viewport"]',
                    message="Viewport meta tag disables user scaling or caps maximum-scale below 2.0.",
                    snippet=_short_snippet(meta),
                    fixed_snippet='<meta name="viewport" content="width=device-width, initial-scale=1">',
                    recommendation="Remove user-scalable=no and any maximum-scale < 2.0 from the viewport meta tag.",
                    effort_minutes=5,
                )
            )

    # 5. Images missing alt or using raw filename alt
    for img in soup.find_all("img"):
        if (img.get("aria-hidden") or "").lower() == "true" or (img.get("role") or "").lower() in ("presentation", "none"):
            continue
        if not img.has_attr("alt"):
            src = img.get("src") or "image.png"
            snip = _short_snippet(img)
            fixed = re.sub(r"/?>\s*$", ' alt="Describe image purpose here">', snip)
            findings.append(
                Finding(
                    rule_id="image-alt",
                    title="Image Missing alt Attribute",
                    severity="critical",
                    wcag="WCAG 1.1.1 (Level A)",
                    eaa_ada_impact="Top #1 automated violation cited in >70% of US ADA web accessibility lawsuits.",
                    selector=_selector_for(img),
                    message=f"<img> ({src[:60]}) is missing an alt attribute.",
                    snippet=snip,
                    fixed_snippet=fixed,
                    recommendation='Add concise descriptive alt="..." text, or alt="" if the image is purely decorative.',
                    effort_minutes=10,
                )
            )
        else:
            alt_val = (img.get("alt") or "").strip()
            if alt_val and FILENAME_ALT_RE.match(alt_val):
                snip = _short_snippet(img)
                fixed = snip.replace(f'alt="{alt_val}"', 'alt="Concise description of visual content"')
                findings.append(
                    Finding(
                        rule_id="image-alt",
                        title="Image Uses Raw Filename as Alt Text",
                        severity="serious",
                        wcag="WCAG 1.1.1 (Level A)",
                        eaa_ada_impact="Screen readers announce meaningless filenames instead of visual context.",
                        selector=_selector_for(img),
                        message=f'Image alt text "{alt_val}" appears to be an unprocessed filename.',
                        snippet=snip,
                        fixed_snippet=fixed,
                        recommendation="Replace the filename with human-readable alternative text.",
                        effort_minutes=8,
                    )
                )

    # 6. Non-decorative <svg> without accessible name
    for svg in soup.find_all("svg"):
        if (svg.get("aria-hidden") or "").lower() == "true" or (svg.get("role") or "").lower() in ("presentation", "none"):
            continue
        if not _accessible_name(svg, soup):
            snip = _short_snippet(svg, limit=160)
            fixed = re.sub(r"<svg\b", '<svg aria-hidden="true" focusable="false"', snip, count=1)
            findings.append(
                Finding(
                    rule_id="svg-accessible-name",
                    title="Inline SVG Missing Accessible Name or aria-hidden",
                    severity="serious",
                    wcag="WCAG 1.1.1 (Level A)",
                    eaa_ada_impact="Unlabeled inline SVG icons confuse assistive technology navigation.",
                    selector=_selector_for(svg),
                    message="<svg> has neither aria-hidden='true' (if decorative) nor aria-label / <title>.",
                    snippet=snip,
                    fixed_snippet=fixed,
                    recommendation='Add aria-hidden="true" focusable="false" for decorative icons, or role="img" + aria-label="..." for meaningful graphics.',
                    effort_minutes=8,
                )
            )

    # 7. Links without accessible name or vague generic link text
    for a in soup.find_all("a"):
        if not a.has_attr("href"):
            continue
        if (a.get("aria-hidden") or "").lower() == "true":
            continue
        name = _accessible_name(a, soup)
        if not name:
            snip = _short_snippet(a)
            fixed = re.sub(r"<a\b", '<a aria-label="Describe link destination"', snip, count=1)
            findings.append(
                Finding(
                    rule_id="link-name",
                    title="Empty Link Without Accessible Name",
                    severity="critical",
                    wcag="WCAG 2.4.4 / 4.1.2 (Level A)",
                    eaa_ada_impact="Screen reader users hear 'link' with no destination context (common with icon-only social/nav links).",
                    selector=_selector_for(a),
                    message=f'Link to "{str(a.get("href"))[:60]}" has no discernible text or aria-label.',
                    snippet=snip,
                    fixed_snippet=fixed,
                    recommendation="Provide visible text or an aria-label describing where the link navigates.",
                    effort_minutes=10,
                )
            )
        elif name.strip().lower() in GENERIC_LINK_TEXTS:
            snip = _short_snippet(a)
            fixed = snip.replace(name, f"{name} about [specific topic]", 1)
            findings.append(
                Finding(
                    rule_id="link-name",
                    title="Ambiguous Generic Link Text",
                    severity="moderate",
                    wcag="WCAG 2.4.4 (Level A)",
                    eaa_ada_impact="Users navigating by link list cannot distinguish multiple 'Click here' / 'Read more' links.",
                    selector=_selector_for(a),
                    message=f'Link text "{name}" is generic and lacks standalone context.',
                    snippet=snip,
                    fixed_snippet=fixed,
                    recommendation="Use specific, self-describing link text (e.g., 'Read the WCAG 2.2 audit checklist').",
                    effort_minutes=6,
                )
            )

    # 8. Buttons without accessible name
    for btn in soup.find_all("button"):
        if (btn.get("aria-hidden") or "").lower() == "true":
            continue
        if not _accessible_name(btn, soup):
            snip = _short_snippet(btn)
            fixed = re.sub(r"<button\b", '<button type="button" aria-label="Describe button action"', snip, count=1)
            findings.append(
                Finding(
                    rule_id="button-name",
                    title="Button Missing Accessible Name",
                    severity="critical",
                    wcag="WCAG 4.1.2 (Level A)",
                    eaa_ada_impact="Icon-only menu/close/search buttons without aria-label completely block screen reader interaction.",
                    selector=_selector_for(btn),
                    message="<button> has no visible text, aria-label, or labelled child graphic.",
                    snippet=snip,
                    fixed_snippet=fixed,
                    recommendation='Add visible button text or aria-label="Close dialog" / "Open menu".',
                    effort_minutes=10,
                )
            )

    # 9. Form inputs missing programmatic labels
    labels_by_for = {
        (lbl.get("for") or "").strip(): lbl.get_text(" ", strip=True)
        for lbl in soup.find_all("label")
        if (lbl.get("for") or "").strip()
    }
    for ctrl in soup.find_all(["input", "select", "textarea"]):
        if ctrl.name == "input":
            itype = (ctrl.get("type") or "text").strip().lower()
            if itype in ("hidden", "submit", "reset", "button", "image"):
                if itype == "image" and not (ctrl.get("alt") or "").strip():
                    snip = _short_snippet(ctrl)
                    findings.append(
                        Finding(
                            rule_id="button-name",
                            title="Image Input Button Missing alt Attribute",
                            severity="critical",
                            wcag="WCAG 1.1.1 / 4.1.2 (Level A)",
                            eaa_ada_impact="Graphical submit buttons without alt text are unusable by screen readers.",
                            selector=_selector_for(ctrl),
                            message='<input type="image"> is missing alt text.',
                            snippet=snip,
                            fixed_snippet=re.sub(r"/?>\s*$", ' alt="Submit form">', snip),
                            recommendation="Add an action-oriented alt attribute.",
                            effort_minutes=8,
                        )
                    )
                continue
        if (ctrl.get("aria-hidden") or "").lower() == "true":
            continue
        cid = (ctrl.get("id") or "").strip()
        has_for_label = bool(cid and labels_by_for.get(cid))
        wrapped_in_label = ctrl.find_parent("label") is not None and bool(
            ctrl.find_parent("label").get_text(" ", strip=True)
        )
        has_aria = bool((ctrl.get("aria-label") or "").strip() or (ctrl.get("aria-labelledby") or "").strip())
        if not (has_for_label or wrapped_in_label or has_aria):
            placeholder = (ctrl.get("placeholder") or "").strip()
            field_id = cid or (ctrl.get("name") or f"{ctrl.name}-field")
            label_text = placeholder or field_id.replace("_", " ").replace("-", " ").title()
            snip = _short_snippet(ctrl)
            fixed_ctrl = snip if cid else re.sub(rf"<{ctrl.name}\b", f'<{ctrl.name} id="{field_id}"', snip, count=1)
            fixed = f'<label for="{field_id}">{label_text}</label>\n{fixed_ctrl}'
            extra = " (placeholder alone is NOT a compliant label)" if placeholder else ""
            findings.append(
                Finding(
                    rule_id="form-label",
                    title="Form Control Missing Programmatic Label",
                    severity="critical",
                    wcag="WCAG 1.3.1 / 3.3.2 (Level A)",
                    eaa_ada_impact="Checkout, lead-capture, and login inputs without <label> cause immediate EAA/ADA failures.",
                    selector=_selector_for(ctrl),
                    message=f"<{ctrl.name}> has no associated <label>, aria-label, or aria-labelledby{extra}.",
                    snippet=snip,
                    fixed_snippet=fixed,
                    recommendation=f'Associate a visible <label for="{field_id}"> with this input.',
                    effort_minutes=12,
                )
            )

    # 10. Color Contrast (Inline styles + <style> rules) with Auto-Fix Hex
    contrast_findings_count = 0
    for el in soup.find_all(style=True):
        if contrast_findings_count >= 15:
            break
        props = _parse_style(el.get("style") or "")
        fg = parse_css_color(props.get("color", ""))
        bg = parse_css_color(props.get("background-color", "") or props.get("background", ""))
        if fg and bg:
            font_px = _extract_px(props.get("font-size"))
            is_bold = props.get("font-weight", "").lower() in ("bold", "700", "800", "900")
            is_large = bool(font_px and (font_px >= 24.0 or (font_px >= 18.66 and is_bold)))
            threshold = 3.0 if is_large else 4.5
            ratio = contrast_ratio(fg, bg)
            if ratio < threshold:
                contrast_findings_count += 1
                fixed_hex, fixed_ratio = suggest_compliant_foreground(fg, bg, threshold)
                snip = _short_snippet(el)
                fixed = re.sub(
                    r"(color\s*:\s*)([^;\"']+)",
                    rf"\g<1>{fixed_hex}",
                    snip,
                    count=1,
                    flags=re.IGNORECASE,
                )
                findings.append(
                    Finding(
                        rule_id="color-contrast",
                        title=f"Insufficient Text Color Contrast ({ratio:.2f}:1)",
                        severity="serious",
                        wcag="WCAG 1.4.3 (Level AA)",
                        eaa_ada_impact="Low-contrast text fails WCAG AA readability for low-vision and mobile sunlight users.",
                        selector=_selector_for(el),
                        message=(
                            f"Foreground {rgb_to_hex(fg)} on background {rgb_to_hex(bg)} has contrast "
                            f"{ratio:.2f}:1 (minimum required: {threshold:.1f}:1)."
                        ),
                        snippet=snip,
                        fixed_snippet=fixed,
                        recommendation=f"Change text color to {fixed_hex} to achieve {fixed_ratio:.2f}:1 contrast.",
                        effort_minutes=10,
                    )
                )

    for style_tag in soup.find_all("style"):
        css_text = style_tag.get_text() or ""
        # 10b. CSS rule contrast checks
        for match in CSS_RULE_RE.finditer(css_text):
            selector_txt = match.group(1).strip()
            body_txt = match.group(2)
            props = _parse_style(body_txt)
            fg = parse_css_color(props.get("color", ""))
            bg = parse_css_color(props.get("background-color", "") or props.get("background", ""))
            if fg and bg and contrast_findings_count < 20:
                ratio = contrast_ratio(fg, bg)
                if ratio < 4.5:
                    contrast_findings_count += 1
                    fixed_hex, fixed_ratio = suggest_compliant_foreground(fg, bg, 4.5)
                    raw_rule = f"{selector_txt} {{ color: {rgb_to_hex(fg)}; background-color: {rgb_to_hex(bg)}; }}"
                    fixed_rule = f"{selector_txt} {{ color: {fixed_hex}; background-color: {rgb_to_hex(bg)}; /* {fixed_ratio:.2f}:1 AA */ }}"
                    findings.append(
                        Finding(
                            rule_id="color-contrast",
                            title=f"CSS Rule Fails Color Contrast ({ratio:.2f}:1)",
                            severity="serious",
                            wcag="WCAG 1.4.3 (Level AA)",
                            eaa_ada_impact="Stylesheet color pair fails WCAG 2.2 AA contrast ratio.",
                            selector=selector_txt[:80],
                            message=f"CSS rule '{selector_txt[:60]}' pairs {rgb_to_hex(fg)} on {rgb_to_hex(bg)} ({ratio:.2f}:1 < 4.5:1).",
                            snippet=raw_rule,
                            fixed_snippet=fixed_rule,
                            recommendation=f"Update color to {fixed_hex} ({fixed_ratio:.2f}:1).",
                            effort_minutes=10,
                        )
                    )

            # 11. Focus outline stripped without replacement
            outline_val = props.get("outline", "").lower().strip()
            if (":focus" in selector_txt.lower() or "*" == selector_txt.strip()) and outline_val in ("none", "0", "0px"):
                if "box-shadow" not in props and "border" not in props:
                    findings.append(
                        Finding(
                            rule_id="focus-outline-removed",
                            title="Keyboard Focus Indicator Removed (outline: none)",
                            severity="serious",
                            wcag="WCAG 2.4.7 / 2.4.11 (Level AA)",
                            eaa_ada_impact="Keyboard-only users cannot see which control is focused.",
                            selector=selector_txt[:80],
                            message=f"CSS rule '{selector_txt[:60]}' removes focus outline without providing an alternative focus ring.",
                            snippet=f"{selector_txt} {{ outline: {outline_val}; }}",
                            fixed_snippet=f"{selector_txt}:focus-visible {{ outline: 2px solid #2563eb; outline-offset: 2px; }}",
                            recommendation="Replace outline: none with a high-contrast :focus-visible outline.",
                            effort_minutes=10,
                        )
                    )

    # 12. Heading Hierarchy
    headings = soup.find_all(["h1", "h2", "h3", "h4", "h5", "h6"])
    h1s = [h for h in headings if h.name == "h1"]
    if len(h1s) == 0 and soup.find("body"):
        findings.append(
            Finding(
                rule_id="heading-order",
                title="Page Missing Primary <h1> Heading",
                severity="moderate",
                wcag="WCAG 1.3.1 / 2.4.6 (Level AA)",
                eaa_ada_impact="Screen reader users jump directly to <h1> to orient themselves on the page.",
                selector="body",
                message="No <h1> heading element was found on the page.",
                snippet="<body><!-- No <h1> found --></body>",
                fixed_snippet="<h1>Primary Page Heading</h1>",
                recommendation="Add one descriptive <h1> heading representing the main content of the page.",
                effort_minutes=8,
            )
        )
    elif len(h1s) > 1:
        findings.append(
            Finding(
                rule_id="heading-order",
                title=f"Multiple <h1> Elements Detected ({len(h1s)})",
                severity="minor",
                wcag="WCAG 1.3.1 (Best Practice)",
                eaa_ada_impact="Multiple top-level headings dilute document outline clarity.",
                selector="h1",
                message=f"Found {len(h1s)} <h1> elements; best practice is a single primary <h1>.",
                snippet=_short_snippet(h1s[1]),
                fixed_snippet=_short_snippet(h1s[1]).replace("<h1", "<h2").replace("</h1>", "</h2>"),
                recommendation="Demote secondary <h1> elements to <h2>.",
                effort_minutes=6,
            )
        )

    prev_level: Optional[int] = None
    for h in headings:
        level = int(h.name[1])
        if prev_level is not None and level > prev_level + 1:
            expected = prev_level + 1
            snip = _short_snippet(h)
            fixed = snip.replace(f"<h{level}", f"<h{expected}").replace(f"</h{level}>", f"</h{expected}>")
            findings.append(
                Finding(
                    rule_id="heading-order",
                    title=f"Skipped Heading Level (h{prev_level} → h{level})",
                    severity="moderate",
                    wcag="WCAG 1.3.1 / 2.4.6 (Level AA)",
                    eaa_ada_impact="Broken heading hierarchy disrupts screen-reader outline navigation.",
                    selector=_selector_for(h),
                    message=f"Heading jumps from <h{prev_level}> directly to <h{level}>.",
                    snippet=snip,
                    fixed_snippet=fixed,
                    recommendation=f"Change <h{level}> to <h{expected}> and adjust styling with CSS.",
                    effort_minutes=6,
                )
            )
            break
        prev_level = level

    # 13. Missing <main> landmark
    has_main = bool(soup.find("main") or soup.find(attrs={"role": "main"}))
    if not has_main and soup.find("body"):
        findings.append(
            Finding(
                rule_id="landmark-main",
                title="Missing <main> Landmark Region",
                severity="moderate",
                wcag="WCAG 1.3.1 / 2.4.1 (Level A)",
                eaa_ada_impact="Assistive technology users cannot jump directly to primary content.",
                selector="body",
                message="Document has no <main> element or role='main' landmark.",
                snippet='<div class="content">...</div>',
                fixed_snippet='<main id="main-content">...</main>',
                recommendation='Wrap primary page content in <main id="main-content">.',
                effort_minutes=10,
            )
        )

    # 14. Missing Skip-to-Content link when navigation exists
    if soup.find("nav"):
        first_links = soup.find_all("a", limit=4)
        has_skip = any(
            (a.get("href") or "").startswith("#")
            and "skip" in (a.get_text(" ", strip=True) + " " + (a.get("aria-label") or "")).lower()
            for a in first_links
        )
        if not has_skip:
            findings.append(
                Finding(
                    rule_id="skip-link",
                    title="Missing Skip-to-Main-Content Link",
                    severity="moderate",
                    wcag="WCAG 2.4.1 (Level A)",
                    eaa_ada_impact="Keyboard users must tab through every navigation item on every page load.",
                    selector="body > nav",
                    message="Page contains <nav> blocks without an early skip-to-content link.",
                    snippet="<body>\n  <header><nav>...</nav></header>",
                    fixed_snippet='<body>\n  <a href="#main-content" class="sr-only focus:not-sr-only">Skip to main content</a>\n  <header><nav>...</nav></header>',
                    recommendation='Add a visually hidden focusable <a href="#main-content">Skip to main content</a> as the first focusable element.',
                    effort_minutes=10,
                )
            )

    # 15. Positive tabindex (> 0)
    for el in soup.find_all(attrs={"tabindex": True}):
        raw_ti = str(el.get("tabindex")).strip()
        if raw_ti.isdigit() and int(raw_ti) > 0:
            snip = _short_snippet(el)
            fixed = re.sub(r'tabindex\s*=\s*["\']?\d+["\']?', 'tabindex="0"', snip, flags=re.I)
            findings.append(
                Finding(
                    rule_id="positive-tabindex",
                    title=f"Positive tabindex={raw_ti} Disrupts Keyboard Order",
                    severity="serious",
                    wcag="WCAG 2.4.3 (Level A)",
                    eaa_ada_impact="Positive tabindex overrides natural DOM reading order and traps keyboard users.",
                    selector=_selector_for(el),
                    message=f'Element uses tabindex="{raw_ti}". Only tabindex="0" or "-1" should be used.',
                    snippet=snip,
                    fixed_snippet=fixed,
                    recommendation='Use natural DOM order with tabindex="0" or native interactive elements.',
                    effort_minutes=8,
                )
            )

    # 16. Clickable <div> / <span> without button semantics
    for el in soup.find_all(["div", "span"], attrs={"onclick": True}):
        role = (el.get("role") or "").lower()
        has_ti = el.has_attr("tabindex")
        if role not in ("button", "link") or not has_ti:
            snip = _short_snippet(el)
            inner = el.get_text(" ", strip=True) or "Action"
            onclick_val = el.get("onclick") or ""
            fixed = f'<button type="button" onclick="{onclick_val}">{inner}</button>'
            findings.append(
                Finding(
                    rule_id="clickable-non-interactive",
                    title=f"Clickable <{el.name}> Is Not Keyboard Accessible",
                    severity="serious",
                    wcag="WCAG 2.1.1 / 4.1.2 (Level A)",
                    eaa_ada_impact="Keyboard and switch-device users cannot focus or activate clickable <div>/<span> controls.",
                    selector=_selector_for(el),
                    message=f"<{el.name} onclick=...> lacks native <button> semantics or keyboard tabindex.",
                    snippet=snip,
                    fixed_snippet=fixed,
                    recommendation="Replace clickable <div>/<span> elements with a native <button type='button'>.",
                    effort_minutes=12,
                )
            )

    # 17. <iframe> missing title
    for iframe in soup.find_all("iframe"):
        if (iframe.get("aria-hidden") or "").lower() == "true":
            continue
        if not (iframe.get("title") or "").strip():
            snip = _short_snippet(iframe)
            fixed = re.sub(r"<iframe\b", '<iframe title="Embedded content description"', snip, count=1)
            findings.append(
                Finding(
                    rule_id="iframe-title",
                    title="Embedded <iframe> Missing title Attribute",
                    severity="serious",
                    wcag="WCAG 4.1.2 (Level A)",
                    eaa_ada_impact="Screen readers cannot identify embedded videos, calendars, or checkout iframes.",
                    selector=_selector_for(iframe),
                    message="<iframe> element is missing a descriptive title attribute.",
                    snippet=snip,
                    fixed_snippet=fixed,
                    recommendation='Add title="..." describing the embedded widget (e.g. title="Product walkthrough video").',
                    effort_minutes=6,
                )
            )

    # 18. Data <table> missing <th> headers
    for table in soup.find_all("table"):
        if (table.get("role") or "").lower() in ("presentation", "none"):
            continue
        if table.find("td") and not table.find("th"):
            snip = _short_snippet(table, limit=180)
            findings.append(
                Finding(
                    rule_id="table-headers",
                    title="Data Table Missing <th> Column/Row Headers",
                    severity="moderate",
                    wcag="WCAG 1.3.1 (Level A)",
                    eaa_ada_impact="Screen readers cannot associate pricing/spec cells with their column headers.",
                    selector=_selector_for(table),
                    message="<table> contains data cells (<td>) without any <th> header cells.",
                    snippet=snip,
                    fixed_snippet='<table>\n  <thead><tr><th scope="col">Column 1</th><th scope="col">Column 2</th></tr></thead>\n  <tbody>...</tbody>\n</table>',
                    recommendation='Wrap header cells in <thead> with <th scope="col">.',
                    effort_minutes=12,
                )
            )

    # 19. Duplicate IDs
    seen_ids: Dict[str, int] = {}
    for el in soup.find_all(id=True):
        val = str(el.get("id")).strip()
        if val:
            seen_ids[val] = seen_ids.get(val, 0) + 1
    for dup_id, count in seen_ids.items():
        if count > 1:
            findings.append(
                Finding(
                    rule_id="duplicate-ids",
                    title=f'Duplicate DOM id="{dup_id}" ({count} occurrences)',
                    severity="serious",
                    wcag="WCAG 4.1.2 (Level A)",
                    eaa_ada_impact="Duplicate IDs break <label for>, aria-labelledby, and aria-describedby bindings.",
                    selector=f"#{dup_id}",
                    message=f'id="{dup_id}" is reused {count} times in the document.',
                    snippet=f'<div id="{dup_id}">...</div> <!-- repeated {count}x -->',
                    fixed_snippet=f'<div id="{dup_id}-1">...</div>\n<div id="{dup_id}-2">...</div>',
                    recommendation="Ensure every id attribute in the DOM is globally unique.",
                    effort_minutes=10,
                )
            )

    # 20. WCAG 2.2 Target Size Minimum (24x24 CSS px) on inline-sized buttons/links
    for el in soup.find_all(["a", "button"], style=True):
        props = _parse_style(el.get("style") or "")
        w = _extract_px(props.get("width"))
        h = _extract_px(props.get("height"))
        if (w is not None and w < 24.0) or (h is not None and h < 24.0):
            snip = _short_snippet(el)
            fixed = re.sub(
                r'style="([^"]*)"',
                r'style="\1; min-width: 24px; min-height: 24px;"',
                snip,
                count=1,
            )
            findings.append(
                Finding(
                    rule_id="target-size-minimum",
                    title="Interactive Target Smaller Than WCAG 2.2 Minimum (24x24px)",
                    severity="moderate",
                    wcag="WCAG 2.5.8 (Level AA — New in WCAG 2.2)",
                    eaa_ada_impact="Tiny tap/click targets fail WCAG 2.2 AA for motor-impaired and touch users.",
                    selector=_selector_for(el),
                    message=f"Control has explicit inline dimensions ({w or '?'}px × {h or '?'}px), below 24×24 CSS px.",
                    snippet=snip,
                    fixed_snippet=fixed,
                    recommendation="Ensure interactive targets are at least 24×24 CSS pixels (44×44px recommended).",
                    effort_minutes=8,
                )
            )

    # Compute deterministic compliance score, grade, legal risk, and agency quote
    severity_counts = {"critical": 0, "serious": 0, "moderate": 0, "minor": 0}
    penalty = 0
    total_minutes = 0
    for f in findings:
        sev = f.severity if f.severity in severity_counts else "minor"
        severity_counts[sev] += 1
        penalty += SEVERITY_WEIGHTS[sev]
        total_minutes += f.effort_minutes or EFFORT_MINUTES[sev]

    # Smooth exponential compliance score so every incremental fix visibly improves the score
    if not findings:
        score = 100
    else:
        score = max(1, min(99, int(round(100.0 * math.exp(-penalty / 85.0)))))
    if overlays_detected:
        score = min(score, 44)

    if score >= 92 and severity_counts["critical"] == 0:
        grade, legal_risk = "A", "Low"
    elif score >= 80 and severity_counts["critical"] == 0:
        grade, legal_risk = "B", "Low-Moderate"
    elif score >= 65:
        grade, legal_risk = "C", "Moderate"
    elif score >= 45:
        grade, legal_risk = "D", "High"
    else:
        grade, legal_risk = "F", "Critical"

    # Base QA + audit + remediation estimate for agencies quoting client sprints
    est_hours = round(max(1.5, (total_minutes / 60.0) * 1.6 + (2.0 if overlays_detected else 0.0)), 1) if findings else 0.0
    suggested_quote = int(round((est_hours * 175.0) / 50.0) * 50) if findings else 0
    if findings and suggested_quote < 750:
        suggested_quote = 750

    return ScanResult(
        target=target,
        scanned_at=datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ"),
        score=score,
        grade=grade,
        legal_risk=legal_risk,
        overlays_detected=overlays_detected,
        total_issues=len(findings),
        severity_counts=severity_counts,
        estimated_remediation_hours=est_hours,
        suggested_agency_quote_usd=suggested_quote,
        page_title=page_title or "(Untitled Page)",
        html_bytes=len((html or "").encode("utf-8")),
        findings=findings,
        source_html=html or "",
    )


def scan_url(url: str, timeout: int = 12) -> ScanResult:
    final_url, html = fetch_url_html(url, timeout=timeout)
    return scan_html(html, target=final_url)
