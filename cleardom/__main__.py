"""ClearDOM CLI: serve the SaaS app, run CI/CD accessibility scans, or build agency prospect audits."""

from __future__ import annotations

import argparse
import csv
import json
import os
from pathlib import Path
import sys
from typing import List

from . import __version__
from .patcher import generate_unified_diff
from .report import generate_outreach_draft, render_whitelabel_report, to_sarif_json
from .scanner import ScanResult, scan_html, scan_url
from .web import create_server

SEV_ORDER = {"critical": 4, "serious": 3, "moderate": 2, "minor": 1}


def _scan_target(target: str) -> ScanResult:
    p = Path(target)
    if p.exists() and p.is_file():
        return scan_html(p.read_text(encoding="utf-8", errors="ignore"), target=str(p))
    return scan_url(target)


def _cmd_serve(args: argparse.Namespace) -> int:
    port = int(args.port or os.environ.get("PORT", "8000"))
    host = args.host
    server = create_server(host=host, port=port, db_path=args.db)
    print(f"ClearDOM v{__version__} listening on http://{host}:{port}")
    try:
        server.serve_forever()
    except KeyboardInterrupt:
        print("\nShutting down ClearDOM.")
        server.server_close()
    return 0


def _cmd_scan(args: argparse.Namespace) -> int:
    result = _scan_target(args.target)
    fmt = args.format

    if fmt == "json":
        output = json.dumps(result.to_dict(), indent=2)
    elif fmt == "sarif":
        output = to_sarif_json(result)
    elif fmt == "patch":
        output = generate_unified_diff(result, filename=Path(args.target).name or "index.html")
    elif fmt == "html":
        output = render_whitelabel_report(
            result, agency_name=args.agency, brand_color=args.color
        )
    else:
        lines = [
            f"ClearDOM v{__version__} Audit — {result.target}",
            f"Score: {result.score}/100 | Grade: {result.grade} | Legal Risk: {result.legal_risk}",
            f"Issues: {result.total_issues} (critical={result.severity_counts['critical']}, "
            f"serious={result.severity_counts['serious']}, moderate={result.severity_counts['moderate']}, "
            f"minor={result.severity_counts['minor']})",
            f"Overlays: {', '.join(result.overlays_detected) if result.overlays_detected else 'None'}",
            f"Est. Remediation: {result.estimated_remediation_hours} hrs (Suggested Agency Quote: ${result.suggested_agency_quote_usd:,})",
            "",
        ]
        for idx, f in enumerate(result.findings, start=1):
            lines.append(f"[{idx}] {f.severity.upper()} | {f.rule_id} ({f.wcag}) @ {f.selector}")
            lines.append(f"    {f.message}")
            lines.append(f"    Fix: {f.recommendation}")
        output = "\n".join(lines)

    if args.out:
        out_path = Path(args.out)
        out_path.parent.mkdir(parents=True, exist_ok=True)
        out_path.write_text(output, encoding="utf-8")
        print(f"Wrote {fmt} output to {out_path}")
    else:
        print(output)

    if args.fail_on:
        min_rank = SEV_ORDER[args.fail_on]
        if any(SEV_ORDER.get(f.severity, 0) >= min_rank for f in result.findings):
            return 2
    return 0


def _cmd_prospect(args: argparse.Namespace) -> int:
    url_file = Path(args.urls_file)
    if not url_file.exists():
        print(f"Error: URLs file not found: {url_file}", file=sys.stderr)
        return 1

    urls = [
        line.strip()
        for line in url_file.read_text(encoding="utf-8").splitlines()
        if line.strip() and not line.strip().startswith("#")
    ]
    out_dir = Path(args.out_dir)
    out_dir.mkdir(parents=True, exist_ok=True)

    rows = []
    for idx, target in enumerate(urls, start=1):
        try:
            res = _scan_target(target)
        except Exception as exc:
            print(f"[{idx}/{len(urls)}] SKIP {target}: {exc}")
            continue

        slug = "".join(c if c.isalnum() else "_" for c in target)[:45].strip("_")
        report_path = out_dir / f"{idx:03d}_{slug}_report.html"
        email_path = out_dir / f"{idx:03d}_{slug}_outreach.txt"
        report_path.write_text(
            render_whitelabel_report(res, agency_name=args.agency), encoding="utf-8"
        )
        email_path.write_text(
            generate_outreach_draft(res, sender_name=args.sender), encoding="utf-8"
        )
        rows.append(
            {
                "target": res.target,
                "score": res.score,
                "grade": res.grade,
                "legal_risk": res.legal_risk,
                "overlays": "|".join(res.overlays_detected),
                "total_issues": res.total_issues,
                "critical": res.severity_counts["critical"],
                "suggested_quote_usd": res.suggested_agency_quote_usd,
                "report_file": report_path.name,
                "outreach_draft": email_path.name,
            }
        )
        print(
            f"[{idx}/{len(urls)}] {res.target} -> Score {res.score}/100 ({res.grade}) | "
            f"Overlays: {res.overlays_detected or 'None'}"
        )

    rows.sort(key=lambda r: (0 if r["overlays"] else 1, r["score"]))
    csv_path = out_dir / "prospects.csv"
    with csv_path.open("w", newline="", encoding="utf-8") as fh:
        writer = csv.DictWriter(
            fh,
            fieldnames=[
                "target",
                "score",
                "grade",
                "legal_risk",
                "overlays",
                "total_issues",
                "critical",
                "suggested_quote_usd",
                "report_file",
                "outreach_draft",
            ],
        )
        writer.writeheader()
        writer.writerows(rows)
    print(f"Saved {len(rows)} ranked prospect audits to {csv_path}")
    return 0


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        prog="cleardom",
        description="ClearDOM — Deterministic WCAG 2.2 AA, ADA & EAA Code-Level Accessibility Platform",
    )
    parser.add_argument("--version", action="version", version=f"cleardom {__version__}")
    sub = parser.add_subparsers(dest="command", required=True)

    p_serve = sub.add_parser("serve", help="Run the ClearDOM SaaS web server")
    p_serve.add_argument("--host", default="0.0.0.0", help="Bind host (default: 0.0.0.0)")
    p_serve.add_argument("--port", type=int, default=0, help="Port (defaults to $PORT or 8000)")
    p_serve.add_argument("--db", default=None, help="Path to SQLite DB file")
    p_serve.set_defaults(func=_cmd_serve)

    p_scan = sub.add_parser("scan", help="Scan a URL or local HTML file")
    p_scan.add_argument("target", help="URL (https://...) or path to HTML file")
    p_scan.add_argument(
        "--format",
        choices=["text", "json", "sarif", "patch", "html"],
        default="text",
        help="Output format",
    )
    p_scan.add_argument(
        "--fail-on",
        choices=["critical", "serious", "moderate", "minor"],
        default=None,
        help="Exit with code 2 if any finding meets or exceeds severity",
    )
    p_scan.add_argument("--out", default=None, help="Write output to file")
    p_scan.add_argument("--agency", default="ClearDOM Accessibility Lab", help="White-label agency name")
    p_scan.add_argument("--color", default="#2563eb", help="White-label brand hex color")
    p_scan.set_defaults(func=_cmd_scan)

    p_pros = sub.add_parser("prospect", help="Batch-audit public URLs and prepare white-label reports & outreach drafts")
    p_pros.add_argument("urls_file", help="Text file containing one URL or HTML path per line")
    p_pros.add_argument("--out-dir", default="prospect_audits", help="Output directory")
    p_pros.add_argument("--agency", default="ClearDOM Accessibility Lab", help="White-label agency name")
    p_pros.add_argument("--sender", default="Founder", help="Sender name in outreach drafts")
    p_pros.set_defaults(func=_cmd_prospect)

    return parser


def main(argv: List[str] | None = None) -> int:
    parser = build_parser()
    args = parser.parse_args(argv)
    return int(args.func(args))


if __name__ == "__main__":
    raise SystemExit(main())
