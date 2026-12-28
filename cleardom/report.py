"""White-label agency audit HTML/PDF report, SARIF 2.1.0, and outreach draft generators."""

from __future__ import annotations

import html
import json
import re
from typing import Any, Dict

from . import __version__
from .patcher import generate_unified_diff
from .scanner import ScanResult

_SAFE_COLOR_RE = re.compile(r"^#[0-9a-fA-F]{3,6}$")


def _safe_hex(color: str, default: str = "#2563eb") -> str:
    return color if _SAFE_COLOR_RE.match((color or "").strip()) else default


def render_whitelabel_report(
    result: ScanResult,
    agency_name: str = "ClearDOM Accessibility Lab",
    brand_color: str = "#2563eb",
    prepared_for: str = "",
) -> str:
    """Render a print-ready white-label executive + developer WCAG 2.2 audit report."""
    accent = _safe_hex(brand_color)
    agency_esc = html.escape(agency_name.strip() or "ClearDOM")
    target_esc = html.escape(result.target)
    client_esc = html.escape(prepared_for.strip() or result.target)

    grade_colors = {
        "A": "#16a34a",
        "B": "#2563eb",
        "C": "#d97706",
        "D": "#ea580c",
        "F": "#dc2626",
    }
    grade_bg = grade_colors.get(result.grade, "#dc2626")

    overlay_banner = ""
    if result.overlays_detected:
        vendors = html.escape(", ".join(result.overlays_detected))
        overlay_banner = f"""
        <div class="alert-box">
          <strong>CRITICAL LEGAL RISK — Overlay Widget Detected ({vendors}):</strong>
          Runtime JavaScript overlays do not fix underlying source code defects. Following the FTC's $1M
          enforcement order against accessiBe and ongoing ADA Title III / European Accessibility Act (EAA)
          enforcement, overlay scripts leave businesses exposed to demand letters while failing true WCAG 2.2 AA compliance.
        </div>
        """

    finding_cards = []
    for idx, f in enumerate(result.findings, start=1):
        sev_cls = f"sev-{f.severity}"
        finding_cards.append(
            f"""
            <article class="finding">
              <div class="finding-head">
                <div>
                  <span class="badge {sev_cls}">{html.escape(f.severity.upper())}</span>
                  <span class="wcag-tag">{html.escape(f.wcag)}</span>
                </div>
                <span class="effort">Est. {f.effort_minutes} min fix</span>
              </div>
              <h3>{idx}. {html.escape(f.title)}</h3>
              <p class="msg">{html.escape(f.message)}</p>
              <p class="impact"><strong>Legal / User Impact:</strong> {html.escape(f.eaa_ada_impact)}</p>
              <div class="diff-grid">
                <div>
                  <div class="code-label bad">Current Code ({html.escape(f.selector)})</div>
                  <pre><code>{html.escape(f.snippet)}</code></pre>
                </div>
                <div>
                  <div class="code-label good">Recommended Source Fix</div>
                  <pre><code>{html.escape(f.fixed_snippet)}</code></pre>
                </div>
              </div>
            </article>
            """
        )

    findings_html = (
        "\n".join(finding_cards)
        if finding_cards
        else '<div class="pass-box">Zero automated WCAG 2.2 AA defects detected on this document.</div>'
    )

    unified_diff = generate_unified_diff(result)
    diff_section = ""
    if unified_diff and not unified_diff.startswith("# No automated"):
        diff_section = f"""
        <section class="card page-break">
          <h2>Auto-Generated Unified Git Patch</h2>
          <p class="muted">Engineering teams can review and apply deterministic structural fixes directly in source control.</p>
          <pre class="diff-block"><code>{html.escape(unified_diff[:12000])}</code></pre>
        </section>
        """

    return f"""<!DOCTYPE html>
<html lang="en">
<head>
  <meta charset="utf-8">
  <meta name="viewport" content="width=device-width, initial-scale=1">
  <title>WCAG 2.2 Accessibility &amp; Legal Risk Audit — {client_esc}</title>
  <style>
    :root {{
      --accent: {accent};
      --ink: #0f172a;
      --muted: #475569;
      --border: #e2e8f0;
      --bg: #f8fafc;
    }}
    * {{ box-sizing: border-box; }}
    body {{
      margin: 0;
      font-family: -apple-system, BlinkMacSystemFont, "Segoe UI", Roboto, Inter, sans-serif;
      color: var(--ink);
      background: var(--bg);
      line-height: 1.55;
    }}
    .topbar {{
      background: #0f172a;
      color: #fff;
      padding: 12px 24px;
      display: flex;
      justify-content: space-between;
      align-items: center;
    }}
    .print-btn {{
      background: var(--accent);
      color: #fff;
      border: none;
      border-radius: 8px;
      padding: 9px 16px;
      font-weight: 600;
      cursor: pointer;
    }}
    .container {{
      max-width: 980px;
      margin: 28px auto;
      padding: 0 20px 60px;
    }}
    .hero {{
      background: #fff;
      border: 1px solid var(--border);
      border-top: 6px solid var(--accent);
      border-radius: 14px;
      padding: 28px;
      display: flex;
      justify-content: space-between;
      gap: 24px;
      flex-wrap: wrap;
    }}
    .agency {{ font-size: 13px; text-transform: uppercase; letter-spacing: 0.08em; color: var(--accent); font-weight: 700; }}
    h1 {{ margin: 6px 0 8px; font-size: 28px; line-height: 1.2; }}
    .meta {{ color: var(--muted); font-size: 14px; }}
    .score-pill {{
      min-width: 150px;
      text-align: center;
      background: {grade_bg};
      color: #fff;
      border-radius: 14px;
      padding: 18px 22px;
      align-self: center;
    }}
    .score-pill .num {{ font-size: 42px; font-weight: 800; line-height: 1; }}
    .score-pill .sub {{ font-size: 13px; opacity: 0.92; margin-top: 6px; font-weight: 600; }}
    .kpi-grid {{
      display: grid;
      grid-template-columns: repeat(auto-fit, minmax(180px, 1fr));
      gap: 14px;
      margin: 20px 0;
    }}
    .kpi {{
      background: #fff;
      border: 1px solid var(--border);
      border-radius: 12px;
      padding: 16px;
    }}
    .kpi .label {{ font-size: 12px; color: var(--muted); text-transform: uppercase; letter-spacing: 0.05em; }}
    .kpi .val {{ font-size: 26px; font-weight: 800; margin-top: 4px; }}
    .alert-box {{
      background: #fef2f2;
      border: 1px solid #fecaca;
      border-left: 5px solid #dc2626;
      color: #7f1d1d;
      padding: 16px 18px;
      border-radius: 10px;
      margin: 18px 0;
      font-size: 14px;
    }}
    .card {{
      background: #fff;
      border: 1px solid var(--border);
      border-radius: 14px;
      padding: 24px;
      margin-top: 20px;
    }}
    .finding {{
      border: 1px solid var(--border);
      border-radius: 12px;
      padding: 18px;
      margin-bottom: 16px;
      background: #fff;
      break-inside: avoid;
    }}
    .finding-head {{ display: flex; justify-content: space-between; align-items: center; gap: 10px; flex-wrap: wrap; }}
    .badge {{
      display: inline-block;
      padding: 3px 9px;
      border-radius: 999px;
      font-size: 11px;
      font-weight: 700;
      color: #fff;
    }}
    .sev-critical {{ background: #dc2626; }}
    .sev-serious {{ background: #ea580c; }}
    .sev-moderate {{ background: #ca8a04; }}
    .sev-minor {{ background: #2563eb; }}
    .wcag-tag {{ font-size: 12px; color: var(--muted); margin-left: 8px; font-weight: 600; }}
    .effort {{ font-size: 12px; color: var(--muted); }}
    .finding h3 {{ margin: 10px 0 6px; font-size: 17px; }}
    .msg {{ margin: 0 0 6px; font-size: 14px; }}
    .impact {{ margin: 0 0 12px; font-size: 13px; color: var(--muted); }}
    .diff-grid {{ display: grid; grid-template-columns: 1fr 1fr; gap: 12px; }}
    @media (max-width: 720px) {{ .diff-grid {{ grid-template-columns: 1fr; }} }}
    .code-label {{ font-size: 11px; font-weight: 700; text-transform: uppercase; margin-bottom: 4px; }}
    .code-label.bad {{ color: #b91c1c; }}
    .code-label.good {{ color: #15803d; }}
    pre {{
      margin: 0;
      background: #0f172a;
      color: #e2e8f0;
      padding: 12px;
      border-radius: 8px;
      font-size: 12px;
      overflow-x: auto;
      white-space: pre-wrap;
      word-break: break-word;
    }}
    .pass-box {{ background: #f0fdf4; border: 1px solid #bbf7d0; color: #166534; padding: 18px; border-radius: 10px; font-weight: 600; }}
    .muted {{ color: var(--muted); font-size: 14px; }}
    .footer {{ text-align: center; color: var(--muted); font-size: 12px; margin-top: 32px; }}
    @media print {{
      .topbar {{ display: none; }}
      body {{ background: #fff; }}
      .container {{ margin: 0; max-width: none; padding: 0; }}
      .page-break {{ page-break-before: always; }}
    }}
  </style>
</head>
<body>
  <div class="topbar">
    <div><strong>{agency_esc}</strong> · White-Label WCAG 2.2 AA Audit Report</div>
    <button class="print-btn" onclick="window.print()">Export / Print PDF</button>
  </div>
  <main class="container">
    <section class="hero">
      <div>
        <div class="agency">Prepared by {agency_esc}</div>
        <h1>WCAG 2.2 AA, ADA &amp; EAA Technical Audit</h1>
        <div class="meta">
          <strong>Target:</strong> {target_esc}<br>
          <strong>Prepared For:</strong> {client_esc}<br>
          <strong>Scanned:</strong> {html.escape(result.scanned_at)} · <strong>Standard:</strong> WCAG 2.2 Level AA / ADA Title III / EU EAA
        </div>
      </div>
      <div class="score-pill">
        <div class="num">{result.score}/100</div>
        <div class="sub">Grade {html.escape(result.grade)} · {html.escape(result.legal_risk)} Risk</div>
      </div>
    </section>

    {overlay_banner}

    <section class="kpi-grid">
      <div class="kpi"><div class="label">Critical / Serious</div><div class="val">{result.severity_counts['critical']} / {result.severity_counts['serious']}</div></div>
      <div class="kpi"><div class="label">Total Findings</div><div class="val">{result.total_issues}</div></div>
      <div class="kpi"><div class="label">Est. Remediation</div><div class="val">{result.estimated_remediation_hours} hrs</div></div>
      <div class="kpi"><div class="label">Suggested Sprint Quote</div><div class="val">${result.suggested_agency_quote_usd:,}</div></div>
    </section>

    <section class="card">
      <h2>Source-Code Defects &amp; Exact Remediation Patches</h2>
      <p class="muted">Every issue below maps directly to native DOM/CSS code changes—no fragile JavaScript overlays.</p>
      {findings_html}
    </section>

    {diff_section}

    <footer class="footer">
      Generated by {agency_esc} · Automated static &amp; DOM WCAG 2.2 AA technical audit (automated checks complement manual screen-reader QA).
    </footer>
  </main>
</body>
</html>
"""


def to_sarif(result: ScanResult) -> Dict[str, Any]:
    """Export findings as SARIF 2.1.0 for native GitHub Code Scanning / Security tab alerts."""
    level_map = {
        "critical": "error",
        "serious": "error",
        "moderate": "warning",
        "minor": "note",
    }
    rules_seen: Dict[str, Dict[str, Any]] = {}
    sarif_results = []
    for f in result.findings:
        if f.rule_id not in rules_seen:
            rules_seen[f.rule_id] = {
                "id": f.rule_id,
                "name": f.title,
                "shortDescription": {"text": f.title},
                "fullDescription": {"text": f.eaa_ada_impact},
                "help": {"text": f.recommendation},
                "properties": {"tags": ["accessibility", "wcag2.2", f.wcag]},
            }
        sarif_results.append(
            {
                "ruleId": f.rule_id,
                "level": level_map.get(f.severity, "warning"),
                "message": {"text": f"{f.message} Fix: {f.recommendation}"},
                "locations": [
                    {
                        "physicalLocation": {
                            "artifactLocation": {"uri": result.target},
                            "region": {"startLine": 1},
                        }
                    }
                ],
            }
        )

    return {
        "$schema": "https://json.schemastore.org/sarif-2.1.0.json",
        "version": "2.1.0",
        "runs": [
            {
                "tool": {
                    "driver": {
                        "name": "ClearDOM",
                        "version": __version__,
                        "informationUri": "https://cleardom.dev",
                        "rules": list(rules_seen.values()),
                    }
                },
                "results": sarif_results,
            }
        ],
    }


def to_sarif_json(result: ScanResult) -> str:
    return json.dumps(to_sarif(result), indent=2)


def generate_outreach_draft(result: ScanResult, sender_name: str = "Founder") -> str:
    """Draft a concise, value-first B2B outreach email grounded in real audit findings."""
    top_issues = result.findings[:3]
    bullets = "\n".join(
        f"- {f.title} ({f.wcag}) on `{f.selector}`" for f in top_issues
    )
    overlay_line = ""
    if result.overlays_detected:
        vendors = ", ".join(result.overlays_detected)
        overlay_line = (
            f"\nI also noticed {result.target} is loading {vendors}. After the FTC's $1M order "
            f"against overlay compliance claims, agencies are replacing overlays with native code fixes.\n"
        )
    return (
        f"Subject: Quick WCAG 2.2 / ADA code audit for {result.target} (Score: {result.score}/100)\n\n"
        f"Hi there,\n\n"
        f"I ran a quick deterministic WCAG 2.2 AA source-code scan on {result.target} and spotted "
        f"{result.total_issues} concrete DOM/CSS defects (Grade {result.grade}, {result.legal_risk} legal risk):\n"
        f"{bullets}\n"
        f"{overlay_line}\n"
        f"I already generated the exact before/after HTML & CSS patches (~{result.estimated_remediation_hours} hrs to remediate) "
        f"plus a white-label PDF report. Want me to send over the patch diff—no strings attached?\n\n"
        f"Best,\n{sender_name}\n"
    )
