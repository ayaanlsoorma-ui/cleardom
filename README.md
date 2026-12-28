# ClearDOM — Fix the DOM, Not the Pixels

Deterministic **WCAG 2.2 AA, ADA Title III, and EU EAA** accessibility auditing, overlay-risk detection, source-code Git patch generation, and white-label agency reporting SaaS.

## Why ClearDOM?
- **Post-FTC Overlay Crackdown:** Detects accessiBe, UserWay, AudioEye, EqualWeb, and similar JS overlays that leave businesses legally exposed.
- **20 Deterministic WCAG 2.2 AA Checks:** Zero mandatory LLM API spend (~90% SaaS gross margins), including real sRGB WCAG contrast math + nearest compliant hex calculation and WCAG 2.2 target size checks.
- **Built for B2B Web Agencies & Dev Teams:**
  - Instant live URL & raw HTML scanner
  - Unified `.patch` git diff exports & SARIF 2.1.0 GitHub Code Scanning integration
  - One-click **White-Label Client PDF Audit Reports** with remediation hour & sprint quote calculators
  - Multi-site agency portfolio monitoring with score regression tracking
  - Stripe Checkout & Payment Link billing ready out of the box

## Quick Start (Local — $0)

```bash
# Run tests
python -m unittest discover -s tests -v

# Start the full web app & API
python -m cleardom serve --port 8000
```

Open `http://127.0.0.1:8000` in your browser and click **Load Broken Demo Site (w/ accessiBe)** to test every feature immediately.

## CLI Usage

```bash
# Scan a live URL or local HTML file (with CI/CD exit gate)
python -m cleardom scan https://example.com --fail-on critical

# Export a unified git patch
python -m cleardom scan ./index.html --format patch --out fix-a11y.patch

# Export SARIF 2.1.0 for GitHub Security tab
python -m cleardom scan ./index.html --format sarif --out cleardom.sarif

# Export a white-label client PDF-ready HTML report
python -m cleardom scan https://client.com --format html --agency "Acme Digital" --out report.html

# Batch-audit prospects and generate ranked CSV + outreach drafts
python -m cleardom prospect urls.txt --out-dir ./audits --agency "ClearDOM"
```

## Connecting Payments (100% Payouts to Your Bank)

Set either **Stripe / Lemon Squeezy Payment Links** (fastest — 2 minutes):
```bash
PAYMENT_LINK_STARTER=https://buy.stripe.com/...
PAYMENT_LINK_AGENCY=https://buy.stripe.com/...
PAYMENT_LINK_SCALE=https://buy.stripe.com/...
```
Or full **Stripe API Checkout + Webhooks**:
```bash
STRIPE_SECRET_KEY=sk_live_...
STRIPE_PRICE_STARTER=price_...
STRIPE_PRICE_AGENCY=price_...
STRIPE_PRICE_SCALE=price_...
STRIPE_WEBHOOK_SECRET=whsec_...
```

## Deploy Live for $0
Push this repository to GitHub and deploy directly via [render.yaml](render.yaml) on Render's free Docker tier (or Fly.io / Railway / any VPS).

See [GTM_AND_EXIT_PLAYBOOK.md](GTM_AND_EXIT_PLAYBOOK.md) for the complete 24-hour launch checklist and $1M+ exit math.
