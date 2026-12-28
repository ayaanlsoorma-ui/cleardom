"""Zero-dependency WSGI + ThreadingHTTPServer SaaS web server and REST API."""

from __future__ import annotations

from http import HTTPStatus
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
import json
import os
from typing import Any, Callable, Dict, List, Optional, Tuple
from urllib.parse import parse_qs, urlparse

from . import __version__
from .billing import PLANS, create_checkout, verify_stripe_webhook
from .patcher import generate_unified_diff
from .report import generate_outreach_draft, render_whitelabel_report, to_sarif_json
from .scanner import scan_html, scan_url
from .storage import Store
from .templates.app_ui import DEMO_BROKEN_HTML, render_app_html

Response = Tuple[int, str, bytes]


def _render_legal_page(title: str, body_html: str) -> str:
    support = os.environ.get("SUPPORT_EMAIL", "support@cleardom.dev")
    return f"""<!DOCTYPE html>
<html lang="en">
<head>
  <meta charset="utf-8">
  <meta name="viewport" content="width=device-width, initial-scale=1">
  <title>{title} — ClearDOM</title>
  <style>
    body {{ margin:0; font-family:-apple-system,BlinkMacSystemFont,"Segoe UI",Roboto,sans-serif; background:#070b14; color:#e2e8f0; line-height:1.65; }}
    main {{ max-width:780px; margin:48px auto; padding:0 20px 64px; }}
    a {{ color:#60a5fa; }}
    h1 {{ color:#fff; margin-bottom:8px; }}
    h2 {{ color:#f8fafc; margin-top:28px; font-size:19px; }}
    .muted {{ color:#94a3b8; font-size:14px; }}
  </style>
</head>
<body>
  <main>
    <p><a href="/">&larr; Back to ClearDOM</a></p>
    <h1>{title}</h1>
    <p class="muted">Effective Date: December 28, 2026 · Contact: {support}</p>
    {body_html}
  </main>
</body>
</html>"""


class ClearDOMApp:
    """Framework-free WSGI-compatible web application for ClearDOM."""

    def __init__(self, store: Optional[Store] = None) -> None:
        self.store = store or Store()

    def _json(self, data: Any, status: int = 200) -> Response:
        return status, "application/json; charset=utf-8", json.dumps(data).encode("utf-8")

    def _html(self, body: str, status: int = 200) -> Response:
        return status, "text/html; charset=utf-8", body.encode("utf-8")

    def _text(self, body: str, content_type: str = "text/plain; charset=utf-8", status: int = 200) -> Response:
        return status, content_type, body.encode("utf-8")

    def handle_request(
        self,
        method: str,
        raw_path: str,
        body: bytes = b"",
        headers: Optional[Dict[str, str]] = None,
        origin: str = "http://localhost:8000",
    ) -> Response:
        headers = {k.lower(): v for k, v in (headers or {}).items()}
        parsed = urlparse(raw_path)
        path = parsed.path.rstrip("/") or "/"
        qs = parse_qs(parsed.query)

        # GET /
        if method == "GET" and path == "/":
            return self._html(render_app_html())

        # Legal & Payment-Processor Compliance Pages
        if method == "GET" and path == "/terms":
            return self._html(
                _render_legal_page(
                    "Terms of Service",
                    """
                    <h2>1. Service Description</h2>
                    <p>ClearDOM provides automated static and DOM-level WCAG 2.2 AA accessibility scanning,
                    code patch suggestions, SARIF exports, and white-label reporting software.</p>
                    <h2>2. Not Legal Advice</h2>
                    <p>Automated accessibility audits identify deterministic HTML, CSS, and ARIA defects and
                    complement—but do not replace—manual assistive-technology QA or qualified legal counsel.
                    ClearDOM does not guarantee immunity from ADA Title III or EU EAA claims.</p>
                    <h2>3. Subscriptions &amp; Cancellation</h2>
                    <p>Paid plans renew monthly and may be canceled at any time prior to the next billing cycle.</p>
                    <h2>4. Acceptable Use</h2>
                    <p>You agree only to scan websites you own, maintain for clients, or are authorized to audit.</p>
                    """,
                )
            )

        if method == "GET" and path == "/privacy":
            return self._html(
                _render_legal_page(
                    "Privacy Policy",
                    """
                    <h2>1. Data Collected</h2>
                    <p>We store submitted scan URLs, automated accessibility findings, monitored portfolio domains,
                    and work email addresses voluntarily submitted via checkout or alert signup.</p>
                    <h2>2. Payment Security</h2>
                    <p>Payment card details are processed exclusively by our PCI-DSS compliant payment processor
                    (Stripe / Lemon Squeezy). ClearDOM never stores raw card numbers.</p>
                    <h2>3. Data Deletion</h2>
                    <p>Email our support address at any time to request immediate deletion of your scan records or email.</p>
                    """,
                )
            )

        if method == "GET" and path == "/refunds":
            return self._html(
                _render_legal_page(
                    "Refund Policy",
                    """
                    <h2>14-Day Satisfaction Guarantee</h2>
                    <p>If ClearDOM does not deliver actionable source-code WCAG 2.2 audit findings for your team
                    or agency within 14 days of your first subscription charge, email support for a full refund.</p>
                    """,
                )
            )

        if method == "GET" and path == "/robots.txt":
            return self._text(f"User-agent: *\nAllow: /\nSitemap: {origin}/sitemap.xml\n")

        if method == "GET" and path == "/sitemap.xml":
            xml = (
                '<?xml version="1.0" encoding="UTF-8"?>\n'
                '<urlset xmlns="http://www.sitemaps.org/schemas/sitemap/0.9">\n'
                f"  <url><loc>{origin}/</loc><priority>1.0</priority></url>\n"
                f"  <url><loc>{origin}/terms</loc><priority>0.3</priority></url>\n"
                f"  <url><loc>{origin}/privacy</loc><priority>0.3</priority></url>\n"
                f"  <url><loc>{origin}/refunds</loc><priority>0.3</priority></url>\n"
                "</urlset>\n"
            )
            return self._text(xml, "application/xml; charset=utf-8")

        # POST /api/leads
        if method == "POST" and path == "/api/leads":
            try:
                payload = json.loads(body.decode("utf-8") or "{}")
            except json.JSONDecodeError:
                return self._json({"error": "Invalid JSON body."}, 400)
            email = (payload.get("email") or "").strip()
            if "@" not in email or "." not in email.split("@")[-1]:
                return self._json({"error": "Valid email address required."}, 400)
            lead_id = self.store.save_lead(
                email=email,
                target_url=(payload.get("target_url") or "").strip(),
                scan_id=(payload.get("scan_id") or "").strip(),
                source=(payload.get("source") or "scanner").strip(),
            )
            return self._json({"lead_id": lead_id, "status": "saved"}, 201)

        # GET /api/leads
        if method == "GET" and path == "/api/leads":
            return self._json({"leads": self.store.list_leads()})

        # GET /health
        if method == "GET" and path == "/health":
            return self._json({"status": "ok", "service": "cleardom", "version": __version__})

        # GET /api/plans
        if method == "GET" and path == "/api/plans":
            return self._json({"plans": PLANS})

        # GET /api/demo-html
        if method == "GET" and path == "/api/demo-html":
            return self._json({"html": DEMO_BROKEN_HTML})

        # POST /api/scan
        if method == "POST" and path == "/api/scan":
            try:
                payload = json.loads(body.decode("utf-8") or "{}")
            except json.JSONDecodeError:
                return self._json({"error": "Invalid JSON body."}, 400)

            url = (payload.get("url") or "").strip()
            raw_html = payload.get("html")
            target_label = (payload.get("target") or "pasted-html").strip()

            try:
                if url:
                    result = scan_url(url)
                elif raw_html is not None and str(raw_html).strip():
                    result = scan_html(str(raw_html), target=target_label)
                else:
                    return self._json({"error": "Provide either 'url' or 'html' to scan."}, 400)
            except Exception as exc:
                return self._json({"error": f"Unable to scan target: {exc}"}, 400)

            scan_id = self.store.save_scan(result)
            return self._json(
                {
                    "scan_id": scan_id,
                    "result": result.to_dict(),
                    "report_url": f"/reports/{scan_id}",
                    "patch_url": f"/api/scans/{scan_id}/patch",
                    "sarif_url": f"/api/scans/{scan_id}/sarif",
                    "unified_diff": generate_unified_diff(result),
                    "outreach_draft": generate_outreach_draft(result),
                },
                200,
            )

        # GET /api/scans
        if method == "GET" and path == "/api/scans":
            return self._json({"scans": self.store.list_scans()})

        # GET /api/scans/<id>[/patch|/sarif]
        if method == "GET" and path.startswith("/api/scans/"):
            parts = path.split("/")
            if len(parts) == 4:
                scan = self.store.get_scan(parts[3])
                if not scan:
                    return self._json({"error": "Scan not found."}, 404)
                return self._json({"scan_id": parts[3], "result": scan.to_dict()})
            if len(parts) == 5 and parts[4] == "patch":
                scan = self.store.get_scan(parts[3])
                if not scan:
                    return self._json({"error": "Scan not found."}, 404)
                return self._text(generate_unified_diff(scan), "text/x-diff; charset=utf-8")
            if len(parts) == 5 and parts[4] == "sarif":
                scan = self.store.get_scan(parts[3])
                if not scan:
                    return self._json({"error": "Scan not found."}, 404)
                return self._text(to_sarif_json(scan), "application/sarif+json; charset=utf-8")

        # GET /reports/<id>
        if method == "GET" and path.startswith("/reports/"):
            scan_id = path.split("/", 2)[2]
            scan = self.store.get_scan(scan_id)
            if not scan:
                return self._html("<h1>Report not found</h1>", 404)
            agency = (qs.get("agency", ["ClearDOM Accessibility Lab"])[0]).strip()
            color = (qs.get("color", ["#2563eb"])[0]).strip()
            client = (qs.get("client", [""])[0]).strip()
            return self._html(
                render_whitelabel_report(
                    scan, agency_name=agency, brand_color=color, prepared_for=client
                )
            )

        # GET /api/sites
        if method == "GET" and path == "/api/sites":
            return self._json({"sites": self.store.list_sites()})

        # POST /api/sites
        if method == "POST" and path == "/api/sites":
            try:
                payload = json.loads(body.decode("utf-8") or "{}")
            except json.JSONDecodeError:
                return self._json({"error": "Invalid JSON body."}, 400)

            url = (payload.get("url") or "").strip()
            if not url:
                return self._json({"error": "Site URL is required."}, 400)
            client_name = (payload.get("client_name") or url).strip()
            agency_name = (payload.get("agency_name") or "ClearDOM Agency").strip()
            brand_color = (payload.get("brand_color") or "#2563eb").strip()

            scan_id = None
            score = None
            if payload.get("html"):
                res = scan_html(str(payload["html"]), target=url)
                scan_id = self.store.save_scan(res)
                score = res.score
            elif not payload.get("skip_scan"):
                try:
                    res = scan_url(url)
                    scan_id = self.store.save_scan(res)
                    score = res.score
                except Exception:
                    pass

            site = self.store.add_monitored_site(
                url=url,
                client_name=client_name,
                agency_name=agency_name,
                brand_color=brand_color,
                initial_scan_id=scan_id,
                initial_score=score,
            )
            return self._json({"site": site}, 201)

        # POST /api/sites/<id>/rescan
        if method == "POST" and path.startswith("/api/sites/") and path.endswith("/rescan"):
            parts = path.split("/")
            if len(parts) == 5:
                site = self.store.get_site(parts[3])
                if not site:
                    return self._json({"error": "Site not found."}, 404)
                try:
                    payload = json.loads(body.decode("utf-8") or "{}") if body else {}
                except json.JSONDecodeError:
                    payload = {}
                try:
                    if payload.get("html"):
                        res = scan_html(str(payload["html"]), target=site["url"])
                    else:
                        res = scan_url(site["url"])
                except Exception as exc:
                    return self._json({"error": f"Re-scan failed: {exc}"}, 400)
                scan_id = self.store.save_scan(res)
                updated = self.store.update_site_scan(site["id"], scan_id, res.score)
                return self._json({"site": updated, "scan_id": scan_id, "score": res.score})

        # POST /api/checkout
        if method == "POST" and path == "/api/checkout":
            try:
                payload = json.loads(body.decode("utf-8") or "{}")
            except json.JSONDecodeError:
                return self._json({"error": "Invalid JSON body."}, 400)
            try:
                result = create_checkout(
                    plan_key=payload.get("plan", ""),
                    customer_email=payload.get("email", ""),
                    origin_url=origin,
                )
                return self._json(result, 200)
            except Exception as exc:
                return self._json({"error": str(exc)}, 400)

        # POST /api/webhooks/stripe
        if method == "POST" and path == "/api/webhooks/stripe":
            ok, event = verify_stripe_webhook(body, headers.get("stripe-signature", ""))
            if not ok:
                return self._json(event, 400)
            etype = event.get("type", "")
            if etype == "checkout.session.completed":
                obj = event.get("data", {}).get("object", {})
                email = (obj.get("customer_details") or {}).get("email") or obj.get("customer_email") or "unknown"
                plan = (obj.get("metadata") or {}).get("plan") or "agency"
                self.store.record_subscription(
                    email=email, plan=plan, status="active", provider_id=str(obj.get("id", ""))
                )
            return self._json({"received": True, "type": etype}, 200)

        return self._json({"error": "Not found"}, 404)

    def __call__(self, environ: Dict[str, Any], start_response: Callable[..., Any]) -> List[bytes]:
        """Standard WSGI interface (compatible with gunicorn / waitress / Render / Fly)."""
        method = environ.get("REQUEST_METHOD", "GET").upper()
        path = environ.get("PATH_INFO", "/")
        qs = environ.get("QUERY_STRING", "")
        raw_path = f"{path}?{qs}" if qs else path

        try:
            content_length = int(environ.get("CONTENT_LENGTH") or 0)
        except ValueError:
            content_length = 0
        body = environ["wsgi.input"].read(content_length) if content_length > 0 else b""

        headers: Dict[str, str] = {}
        for k, v in environ.items():
            if k.startswith("HTTP_"):
                headers[k[5:].replace("_", "-").lower()] = str(v)

        scheme = environ.get("wsgi.url_scheme", "http")
        host = environ.get("HTTP_HOST", "localhost:8000")
        origin = f"{scheme}://{host}"

        status_code, content_type, payload = self.handle_request(
            method=method, raw_path=raw_path, body=body, headers=headers, origin=origin
        )
        reason = HTTPStatus(status_code).phrase
        start_response(
            f"{status_code} {reason}",
            [
                ("Content-Type", content_type),
                ("Content-Length", str(len(payload))),
                ("X-Content-Type-Options", "nosniff"),
            ],
        )
        return [payload]


def create_server(host: str = "127.0.0.1", port: int = 8000, db_path: Optional[str] = None) -> ThreadingHTTPServer:
    app = ClearDOMApp(Store(db_path=db_path))

    class Handler(BaseHTTPRequestHandler):
        def _dispatch(self, method: str) -> None:
            length = int(self.headers.get("Content-Length") or 0)
            body = self.rfile.read(length) if length > 0 else b""
            hdrs = {k.lower(): v for k, v in self.headers.items()}
            host_hdr = self.headers.get("Host") or f"{host}:{port}"
            origin = f"http://{host_hdr}"
            status, ctype, data = app.handle_request(method, self.path, body, hdrs, origin)
            self.send_response(status)
            self.send_header("Content-Type", ctype)
            self.send_header("Content-Length", str(len(data)))
            self.send_header("X-Content-Type-Options", "nosniff")
            self.end_headers()
            self.wfile.write(data)

        def do_GET(self) -> None:
            self._dispatch("GET")

        def do_POST(self) -> None:
            self._dispatch("POST")

        def log_message(self, format: str, *args: Any) -> None:
            if os.environ.get("CLEARDOM_QUIET") != "1":
                super().log_message(format, *args)

    return ThreadingHTTPServer((host, port), Handler)


wsgi_app = ClearDOMApp()
