"""End-to-end unit and integration test suite for ClearDOM."""

from __future__ import annotations

import hashlib
import hmac
import json
import os
from pathlib import Path
import tempfile
import threading
import time
import unittest

import requests

from cleardom.__main__ import main as cli_main
from cleardom.billing import verify_stripe_webhook
from cleardom.contrast import contrast_ratio, parse_css_color, suggest_compliant_foreground
from cleardom.patcher import generate_patched_html, generate_unified_diff
from cleardom.report import generate_outreach_draft, render_whitelabel_report, to_sarif
from cleardom.scanner import scan_html
from cleardom.storage import Store
from cleardom.templates.app_ui import DEMO_BROKEN_HTML, render_app_html
from cleardom.web import ClearDOMApp, create_server


class TestContrastMath(unittest.TestCase):
    def test_black_white_contrast(self) -> None:
        self.assertAlmostEqual(contrast_ratio((0, 0, 0), (255, 255, 255)), 21.0, places=2)

    def test_auto_fix_reaches_wcag_aa(self) -> None:
        fg = parse_css_color("#9ca3af")
        bg = parse_css_color("#ffffff")
        self.assertIsNotNone(fg)
        self.assertIsNotNone(bg)
        self.assertLess(contrast_ratio(fg, bg), 4.5)
        fixed_hex, fixed_ratio = suggest_compliant_foreground(fg, bg, 4.5)
        self.assertGreaterEqual(fixed_ratio, 4.5)
        self.assertTrue(fixed_hex.startswith("#"))


class TestScannerAndPatcher(unittest.TestCase):
    def test_demo_broken_html_detects_overlay_and_wcag_issues(self) -> None:
        res = scan_html(DEMO_BROKEN_HTML, target="https://demo.example")
        rule_ids = {f.rule_id for f in res.findings}
        self.assertIn("accessiBe", res.overlays_detected)
        for expected in (
            "overlay-widget-detected",
            "html-has-lang",
            "document-title",
            "meta-viewport-zoom",
            "image-alt",
            "svg-accessible-name",
            "link-name",
            "button-name",
            "form-label",
            "color-contrast",
            "focus-outline-removed",
            "heading-order",
            "landmark-main",
            "skip-link",
            "positive-tabindex",
            "clickable-non-interactive",
            "iframe-title",
            "table-headers",
            "duplicate-ids",
            "target-size-minimum",
        ):
            self.assertIn(expected, rule_ids, f"Missing expected rule: {expected}")
        self.assertEqual(res.grade, "F")
        self.assertEqual(res.legal_risk, "Critical")
        self.assertGreaterEqual(res.suggested_agency_quote_usd, 750)

    def test_patcher_improves_score_and_produces_unified_diff(self) -> None:
        before = scan_html(DEMO_BROKEN_HTML, target="demo.html")
        patched_html, fixes = generate_patched_html(DEMO_BROKEN_HTML)
        self.assertGreater(fixes, 5)
        after = scan_html(patched_html, target="demo.html")
        self.assertEqual(after.overlays_detected, [])
        self.assertGreater(after.score, before.score)
        diff = generate_unified_diff(before, filename="index.html")
        self.assertIn("--- a/index.html", diff)
        self.assertIn("+++ b/index.html", diff)

    def test_cleardom_dogfoods_own_landing_page(self) -> None:
        """ClearDOM's own SaaS landing page must score 100/100 Grade A with zero defects."""
        res = scan_html(render_app_html(), target="https://cleardom.dev")
        self.assertEqual(
            res.findings,
            [],
            f"ClearDOM landing page had self-audit issues: {[f.rule_id + ': ' + f.message for f in res.findings]}",
        )
        self.assertEqual(res.score, 100)
        self.assertEqual(res.grade, "A")


class TestReportsAndBilling(unittest.TestCase):
    def test_whitelabel_sarif_and_outreach(self) -> None:
        res = scan_html(DEMO_BROKEN_HTML, target="https://client-shop.example")
        report_html = render_whitelabel_report(
            res, agency_name="Apex Digital", brand_color="#10b981", prepared_for="Client Shop"
        )
        self.assertIn("Apex Digital", report_html)
        self.assertIn("Client Shop", report_html)
        self.assertIn("accessiBe", report_html)

        sarif = to_sarif(res)
        self.assertEqual(sarif["version"], "2.1.0")
        self.assertGreater(len(sarif["runs"][0]["results"]), 10)

        draft = generate_outreach_draft(res, sender_name="Alex")
        self.assertIn("https://client-shop.example", draft)
        self.assertIn("accessiBe", draft)

    def test_stripe_webhook_hmac_verification(self) -> None:
        old = os.environ.get("STRIPE_WEBHOOK_SECRET")
        os.environ["STRIPE_WEBHOOK_SECRET"] = "whsec_test_secret_123"
        try:
            body = json.dumps({"type": "checkout.session.completed", "data": {"object": {"id": "cs_1"}}}).encode()
            ts = str(int(time.time()))
            sig = hmac.new(b"whsec_test_secret_123", f"{ts}.".encode() + body, hashlib.sha256).hexdigest()
            ok, event = verify_stripe_webhook(body, f"t={ts},v1={sig}")
            self.assertTrue(ok)
            self.assertEqual(event["type"], "checkout.session.completed")

            bad_ok, _ = verify_stripe_webhook(body, f"t={ts},v1=deadbeef")
            self.assertFalse(bad_ok)
        finally:
            if old is None:
                os.environ.pop("STRIPE_WEBHOOK_SECRET", None)
            else:
                os.environ["STRIPE_WEBHOOK_SECRET"] = old


class TestWebAPIAndCLI(unittest.TestCase):
    def test_live_http_server_end_to_end(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            db_path = str(Path(tmp) / "test.db")
            server = create_server(host="127.0.0.1", port=0, db_path=db_path)
            port = server.server_address[1]
            os.environ["CLEARDOM_QUIET"] = "1"
            thread = threading.Thread(target=server.serve_forever, daemon=True)
            thread.start()
            base = f"http://127.0.0.1:{port}"
            try:
                # 1. Health + Landing
                r_health = requests.get(f"{base}/health", timeout=5)
                self.assertEqual(r_health.status_code, 200)
                self.assertEqual(r_health.json()["status"], "ok")

                r_home = requests.get(f"{base}/", timeout=5)
                self.assertEqual(r_home.status_code, 200)
                self.assertIn("ClearDOM", r_home.text)

                # 2. Scan HTML
                r_scan = requests.post(
                    f"{base}/api/scan",
                    json={"html": DEMO_BROKEN_HTML, "target": "https://demo.test"},
                    timeout=5,
                )
                self.assertEqual(r_scan.status_code, 200)
                scan_data = r_scan.json()
                scan_id = scan_data["scan_id"]
                self.assertEqual(scan_data["result"]["grade"], "F")

                # 3. White-label report, Patch, and SARIF endpoints
                r_rep = requests.get(f"{base}/reports/{scan_id}?agency=TestAgency", timeout=5)
                self.assertEqual(r_rep.status_code, 200)
                self.assertIn("TestAgency", r_rep.text)

                r_patch = requests.get(f"{base}/api/scans/{scan_id}/patch", timeout=5)
                self.assertEqual(r_patch.status_code, 200)
                self.assertIn("+++ b/index.html", r_patch.text)

                r_sarif = requests.get(f"{base}/api/scans/{scan_id}/sarif", timeout=5)
                self.assertEqual(r_sarif.status_code, 200)
                self.assertEqual(r_sarif.json()["version"], "2.1.0")

                # 4. Agency site monitoring + rescan delta
                r_site = requests.post(
                    f"{base}/api/sites",
                    json={"url": "https://demo.test", "client_name": "Demo Corp", "html": DEMO_BROKEN_HTML},
                    timeout=5,
                )
                self.assertEqual(r_site.status_code, 201)
                site_id = r_site.json()["site"]["id"]
                patched_html, _ = generate_patched_html(DEMO_BROKEN_HTML)
                r_rescan = requests.post(
                    f"{base}/api/sites/{site_id}/rescan",
                    json={"html": patched_html},
                    timeout=5,
                )
                self.assertEqual(r_rescan.status_code, 200)
                self.assertGreater(
                    r_rescan.json()["site"]["last_score"],
                    r_rescan.json()["site"]["prev_score"],
                )

                # 5. Checkout setup guidance (unconfigured mode)
                r_chk = requests.post(f"{base}/api/checkout", json={"plan": "agency"}, timeout=5)
                self.assertEqual(r_chk.status_code, 200)
                self.assertEqual(r_chk.json()["mode"], "setup_required")

                # 6. Legal, SEO, and Lead Capture endpoints
                for legal_path in ("/terms", "/privacy", "/refunds", "/robots.txt", "/sitemap.xml"):
                    rl = requests.get(f"{base}{legal_path}", timeout=5)
                    self.assertEqual(rl.status_code, 200, f"Failed GET {legal_path}")

                r_lead = requests.post(
                    f"{base}/api/leads",
                    json={"email": "founder@agency.example", "target_url": "https://demo.test", "scan_id": scan_id},
                    timeout=5,
                )
                self.assertEqual(r_lead.status_code, 201)
                self.assertEqual(len(requests.get(f"{base}/api/leads", timeout=5).json()["leads"]), 1)
            finally:
                server.shutdown()
                server.server_close()

    def test_cli_scan_and_prospect(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            html_file = Path(tmp) / "broken.html"
            html_file.write_text(DEMO_BROKEN_HTML, encoding="utf-8")
            out_sarif = Path(tmp) / "out.sarif"
            rc = cli_main(["scan", str(html_file), "--format", "sarif", "--out", str(out_sarif), "--fail-on", "critical"])
            self.assertEqual(rc, 2)
            self.assertTrue(out_sarif.exists())

            urls_file = Path(tmp) / "urls.txt"
            urls_file.write_text(str(html_file) + "\n", encoding="utf-8")
            out_dir = Path(tmp) / "prospects"
            rc2 = cli_main(["prospect", str(urls_file), "--out-dir", str(out_dir)])
            self.assertEqual(rc2, 0)
            self.assertTrue((out_dir / "prospects.csv").exists())


if __name__ == "__main__":
    unittest.main()
