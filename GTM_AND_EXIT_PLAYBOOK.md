# ClearDOM — 24-Hour Launch & $1M+ Exit Playbook ($0 Budget)

## 1. The Exit Math (Grounded in 2026 Acquire.com Benchmarks)
In the 2026 private SaaS M&A market, bootstrapped B2B micro-SaaS exits close at **3.5x–4.5x annual profit (SDE)** when the product is NOT a thin LLM wrapper, has low churn, and has clean self-serve operations.

- **Target Exit:** **$1,100,000 – $1,400,000**
- **Required Annual Profit (SDE):** **~$300,000 – $320,000/yr**
- **ClearDOM Gross Margin:** **~90%+** (deterministic HTML/CSS/WCAG engine = $0 mandatory LLM API COGS)
- **Required MRR:** **$29,900 MRR ($358,800 ARR)**
- **How to hit $29,900 MRR without 10,000 users:**
  - **100 Web / Shopify / WordPress Agencies** on **Agency Pro ($299/mo)** = **$29,900 MRR**
  - *Or* 65 Agencies ($299/mo) + 15 Scale ($699/mo) = **$29,920 MRR**

### Why Agencies Pay $299/mo Without Hesitation
An agency scans a client's storefront with ClearDOM, catches an accessiBe/UserWay overlay + 15 WCAG 2.2 defects, exports a **White-Label PDF Audit Report**, and pitches a **$2,500–$5,000 remediation sprint + $200/mo ongoing monitoring retainer**. ClearDOM pays for itself **10x over on a single client**.

---

## 2. The 5-Minute Human Handoff (Only Things Requiring Legal Identity)
Because an AI cannot legally pass KYC, open bank accounts, or hold funds in your name, you own 100% of the revenue rails:

1. **Create 3 Payment Links ($0, 2 minutes)** on [Stripe](https://stripe.com) or [Lemon Squeezy](https://lemonsqueezy.com) (Merchant of Record—handles global VAT/sales tax automatically):
   - Starter — `$49/mo`
   - Agency Pro — `$299/mo`
   - Scale — `$699/mo`
2. **Deploy Live ($0, 2 minutes):**
   - Push this folder to a GitHub repo (`gh repo create cleardom --public --source=. --push`).
   - Connect the repo to [Render](https://render.com) (uses `render.yaml` automatically on the Free Docker tier).
   - Paste your 3 payment link URLs into Render Environment Variables:
     - `PAYMENT_LINK_STARTER`
     - `PAYMENT_LINK_AGENCY`
     - `PAYMENT_LINK_SCALE`
3. **Optional Custom Domain ($10 later, $0 today):** Start on `cleardom-saas.onrender.com` today; buy `cleardom.dev` / `getcleardom.com` after your first paying customer ($49–$299 covers 10 years of domains).

---

## 3. First 24 Hours — $0 Distribution Sprint

### Hours 0–2: Ship Live & Dogfood
- Deploy on Render and verify `/health` and `/` live.
- Run `python -m cleardom scan` against 5 well-known e-commerce stores to confirm live URL scanning speed.

### Hours 2–8: Launch in 4 Free High-Intent Developer & Agency Channels
1. **GitHub + Show HN (`news.ycombinator.com`):**
   - Title: `Show HN: ClearDOM – Deterministic WCAG 2.2 AA & accessiBe overlay scanner that outputs Git patches`
   - Angle: Post-FTC $1M accessiBe fine; open-core CLI + SARIF GitHub Action + zero LLM wrapper.
2. **Reddit (`r/webdev`, `r/shopify`, `r/WordPress`, `r/agency`, `r/SideProject`):**
   - Share a real technical teardown of why JS accessibility overlays fail WCAG 2.2 + link the free scanner (no hard pitch).
3. **Product Hunt / Indie Hackers:**
   - Lead with the free instant URL grader + "Load Broken Demo Site" button.

### Hours 8–24: Automated Value-First Agency Prospecting (Highest-ROI B2B Channel)
1. Collect 50 public boutique Shopify / WordPress / Webflow agency client URLs (or sites running `acsbapp.com` / `userway.org`) into `urls.txt`.
2. Run ClearDOM's built-in prospect engine:
   ```bash
   python -m cleardom prospect urls.txt --out-dir ./audits --agency "ClearDOM" --sender "Your Name"
   ```
3. Open `audits/prospects.csv` (automatically sorted with **overlay-using & lowest-scoring sites at the top**).
4. Review the pre-written `*_outreach.txt` drafts and send 20–30 personalized emails offering the free white-label PDF audit + exact code diff—zero spam, pure verifiable engineering value.

---

## 4. Months 1–18: Compounding to a $1M+ Exit
1. **Programmatic SEO ($0):** Publish static landing pages for every rule (`how-to-fix-wcag-2-5-8-target-size`, `accessibe-alternative-code-fixes`, `eaa-compliance-checklist-shopify`) funneling directly into the free URL scanner.
2. **GitHub Marketplace Listing ($0):** Publish `.github/workflows/cleardom.yml` as a free public GitHub Action with paid dashboard/white-label tiers.
3. **Add Playwright Rendered-DOM Mode (v1.1):** Once revenue hits $2k MRR, add headless Chromium rendering on a $20/mo worker to audit React/Next.js SPAs and computed CSS contrast across stylesheets.
4. **Exit Prep (at ~$25k–$30k MRR):**
   - Clean Stripe metrics + P&L (90%+ margin, <3% monthly churn).
   - Documented ops + zero founder-only manual fulfillment.
   - List on **Acquire.com**, **Quiet Light**, or **FE International**, or approach strategic acquirers (accessibility consultancies, Shopify agency rollups, QA/CI platforms like BrowserStack/Deque/Stark).
