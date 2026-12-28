"""Single-page ClearDOM SaaS UI: Landing + Live Scanner + Patch Viewer + Agency Dashboard + Pricing."""

DEMO_BROKEN_HTML = """<!DOCTYPE html>
<html>
<head>
  <meta name="viewport" content="width=device-width, initial-scale=1, user-scalable=no">
  <script src="https://acsbapp.com/apps/app/dist/js/app.js"></script>
  <style>
    .promo-banner { color: #9ca3af; background-color: #ffffff; }
    *:focus { outline: none; }
  </style>
</head>
<body>
  <header>
    <nav>
      <a href="/home"><svg viewBox="0 0 24 24"><path d="M3 12h18"/></svg></a>
      <a href="/pricing">Click here</a>
      <button class="menu-btn"><svg viewBox="0 0 24 24"><circle cx="12" cy="12" r="10"/></svg></button>
    </nav>
  </header>
  <div class="hero">
    <img src="/hero-banner.png">
    <img src="/team.jpg" alt="IMG_4821.jpg">
    <h4>Upgrade Your Storefront Today</h4>
    <p class="promo-banner" style="color: #a3a3a3; background-color: #ffffff;">Limited time enterprise offer</p>
    <div id="cta" onclick="openModal()" tabindex="3">Start Free Trial</div>
    <button style="width: 18px; height: 18px;">X</button>
    <form>
      <input type="email" placeholder="Work email">
      <input id="cta" type="text" placeholder="Company name">
    </form>
    <iframe src="https://player.vimeo.com/video/123456"></iframe>
    <table><tr><td>Starter</td><td>$49</td></tr></table>
  </div>
</body>
</html>"""


def render_app_html() -> str:
    return """<!DOCTYPE html>
<html lang="en">
<head>
  <meta charset="utf-8">
  <meta name="viewport" content="width=device-width, initial-scale=1">
  <meta name="description" content="Deterministic WCAG 2.2 AA, ADA Title III, and EU EAA accessibility auditor. Detect risky overlays, generate Git code patches, and export white-label agency PDF reports.">
  <meta property="og:title" content="ClearDOM — Fix the DOM, Not the Pixels">
  <meta property="og:description" content="Audit 20 WCAG 2.2 AA criteria, detect accessiBe/UserWay overlay exposure, export unified Git patches & white-label client PDF audit reports.">
  <meta property="og:type" content="website">
  <title>ClearDOM — Fix the DOM, Not the Pixels | WCAG 2.2 AA &amp; EAA Code-Level Platform</title>
  <style>
    :root {
      --bg: #070b14;
      --panel: #0f172a;
      --panel-2: #162036;
      --border: #24324d;
      --text: #f1f5f9;
      --muted: #94a3b8;
      --accent: #10b981;
      --accent-2: #3b82f6;
      --danger: #ef4444;
      --warn: #f59e0b;
    }
    * { box-sizing: border-box; }
    body {
      margin: 0;
      font-family: -apple-system, BlinkMacSystemFont, "Segoe UI", Roboto, Inter, sans-serif;
      background: radial-gradient(circle at 20% 0%, #10203d 0%, var(--bg) 55%);
      color: var(--text);
      line-height: 1.55;
    }
    a { color: #60a5fa; text-decoration: none; }
    a:focus-visible, button:focus-visible, input:focus-visible, textarea:focus-visible {
      outline: 2px solid var(--accent);
      outline-offset: 2px;
    }
    .skip-link {
      position: absolute; left: -9999px; top: 8px;
      background: var(--accent); color: #052e16; padding: 8px 14px; border-radius: 8px; font-weight: 700;
    }
    .skip-link:focus { left: 16px; z-index: 999; }
    header {
      border-bottom: 1px solid var(--border);
      background: rgba(7, 11, 20, 0.85);
      backdrop-filter: blur(10px);
      position: sticky; top: 0; z-index: 50;
    }
    .nav-wrap {
      max-width: 1160px; margin: 0 auto; padding: 14px 20px;
      display: flex; align-items: center; justify-content: space-between; gap: 16px;
    }
    .brand { font-weight: 800; font-size: 20px; letter-spacing: -0.02em; display: flex; align-items: center; gap: 8px; }
    .dot { width: 10px; height: 10px; border-radius: 50%; background: var(--accent); display: inline-block; }
    nav { display: flex; gap: 20px; align-items: center; font-size: 14px; }
    nav a { color: var(--muted); font-weight: 500; }
    nav a:hover { color: #fff; }
    .btn {
      background: var(--accent); color: #042f1e; border: none; border-radius: 9px;
      padding: 10px 18px; font-weight: 700; font-size: 14px; cursor: pointer;
    }
    .btn:hover { filter: brightness(1.08); }
    .btn-secondary {
      background: var(--panel-2); color: var(--text); border: 1px solid var(--border);
      border-radius: 9px; padding: 10px 16px; font-weight: 600; font-size: 14px; cursor: pointer;
    }
    .btn-secondary:hover { border-color: #475569; }
    .container { max-width: 1160px; margin: 0 auto; padding: 36px 20px 80px; }
    .hero { text-align: center; max-width: 820px; margin: 0 auto 32px; }
    .pill {
      display: inline-block; padding: 5px 12px; border-radius: 999px;
      background: rgba(16, 185, 129, 0.14); border: 1px solid rgba(16, 185, 129, 0.35);
      color: #6ee7b7; font-size: 12px; font-weight: 700; margin-bottom: 14px;
    }
    h1 { font-size: clamp(32px, 5vw, 52px); line-height: 1.08; margin: 0 0 14px; letter-spacing: -0.03em; }
    .subtitle { color: var(--muted); font-size: 18px; margin: 0 0 24px; }
    .card {
      background: var(--panel); border: 1px solid var(--border); border-radius: 16px;
      padding: 24px; margin-bottom: 24px;
    }
    .tabs { display: flex; gap: 8px; margin-bottom: 16px; flex-wrap: wrap; }
    .tab {
      background: transparent; color: var(--muted); border: 1px solid var(--border);
      border-radius: 8px; padding: 8px 14px; cursor: pointer; font-weight: 600; font-size: 13px;
    }
    .tab.active { background: var(--accent-2); border-color: var(--accent-2); color: #fff; }
    .input-row { display: flex; gap: 10px; flex-wrap: wrap; }
    input[type="text"], input[type="url"], input[type="email"], input[type="color"], textarea {
      background: #090f1d; color: var(--text); border: 1px solid var(--border);
      border-radius: 10px; padding: 12px 14px; font-size: 14px; font-family: inherit;
    }
    .grow { flex: 1; min-width: 240px; }
    textarea { width: 100%; min-height: 150px; font-family: ui-monospace, SFMono-Regular, Menlo, monospace; font-size: 12.5px; }
    .hidden { display: none !important; }
    .kpi-grid { display: grid; grid-template-columns: repeat(auto-fit, minmax(170px, 1fr)); gap: 12px; margin: 18px 0; }
    .kpi { background: var(--panel-2); border: 1px solid var(--border); border-radius: 12px; padding: 14px; }
    .kpi .k { font-size: 11px; text-transform: uppercase; letter-spacing: 0.06em; color: var(--muted); }
    .kpi .v { font-size: 26px; font-weight: 800; margin-top: 4px; }
    .alert-danger {
      background: rgba(239, 68, 68, 0.14); border: 1px solid rgba(239, 68, 68, 0.5);
      color: #fecaca; padding: 14px 16px; border-radius: 12px; margin: 14px 0; font-size: 14px;
    }
    .finding-item {
      background: #0b1222; border: 1px solid var(--border); border-radius: 12px;
      padding: 16px; margin-bottom: 12px;
    }
    .badge {
      display: inline-block; padding: 2px 8px; border-radius: 999px; font-size: 11px; font-weight: 700; color: #fff;
    }
    .sev-critical { background: #dc2626; }
    .sev-serious { background: #ea580c; }
    .sev-moderate { background: #b45309; }
    .sev-minor { background: #2563eb; }
    .code-grid { display: grid; grid-template-columns: 1fr 1fr; gap: 10px; margin-top: 10px; }
    @media (max-width: 760px) { .code-grid { grid-template-columns: 1fr; } }
    pre {
      margin: 4px 0 0; background: #04070e; border: 1px solid #1e293b; border-radius: 8px;
      padding: 10px; font-size: 12px; overflow-x: auto; white-space: pre-wrap; word-break: break-word;
      color: #cbd5e1;
    }
    .pricing-grid { display: grid; grid-template-columns: repeat(auto-fit, minmax(280px, 1fr)); gap: 18px; }
    .price-card {
      background: var(--panel); border: 1px solid var(--border); border-radius: 16px; padding: 24px;
      display: flex; flex-direction: column; justify-content: space-between;
    }
    .price-card.featured { border-color: var(--accent); box-shadow: 0 0 0 1px var(--accent); }
    .price-num { font-size: 38px; font-weight: 800; margin: 10px 0; }
    .price-num span { font-size: 15px; color: var(--muted); font-weight: 500; }
    ul.checks { padding-left: 18px; color: #cbd5e1; font-size: 14px; }
    ul.checks li { margin-bottom: 8px; }
    table { width: 100%; border-collapse: collapse; font-size: 14px; }
    th, td { text-align: left; padding: 10px 12px; border-bottom: 1px solid var(--border); }
    th { color: var(--muted); font-size: 12px; text-transform: uppercase; }
    .status-msg { font-size: 13px; color: #6ee7b7; margin-top: 10px; }
    .err-msg { font-size: 13px; color: #fca5a5; margin-top: 10px; }
  </style>
</head>
<body>
  <a href="#main-content" class="skip-link">Skip to main content</a>
  <header>
    <div class="nav-wrap">
      <div class="brand"><span class="dot" aria-hidden="true"></span> ClearDOM</div>
      <nav aria-label="Primary navigation">
        <a href="#scanner">Live Scanner</a>
        <a href="#agency-dashboard">Agency Monitor</a>
        <a href="#pricing">Pricing</a>
        <button class="btn" onclick="document.getElementById('url-input').focus()">Scan Free</button>
      </nav>
    </div>
  </header>

  <main id="main-content" class="container">
    <section class="hero">
      <div class="pill">WCAG 2.2 AA · ADA Title III · EU EAA · Zero-Overlay Source Fixes</div>
      <h1>Fix the DOM, not the pixels.</h1>
      <p class="subtitle">
        Detect risky accessiBe/UserWay overlays, audit 20 deterministic WCAG 2.2 AA criteria in seconds,
        generate unified Git code patches, and export white-label client PDF audit reports.
      </p>
    </section>

    <section id="scanner" class="card" aria-labelledby="scanner-heading">
      <h2 id="scanner-heading" style="margin-top:0;">Instant WCAG 2.2 &amp; Overlay Risk Scanner</h2>
      <div class="tabs" role="tablist">
        <button class="tab active" id="tab-url" onclick="switchMode('url')">Scan Live URL</button>
        <button class="tab" id="tab-html" onclick="switchMode('html')">Scan Raw HTML</button>
        <button class="btn-secondary" onclick="runDemoScan()" style="margin-left:auto;">Load Broken Demo Site (w/ accessiBe)</button>
      </div>

      <div id="mode-url" class="input-row">
        <label for="url-input" class="skip-link">Website URL to audit</label>
        <input id="url-input" class="grow" type="url" placeholder="https://example-client-site.com" />
        <button class="btn" id="scan-url-btn" onclick="runScan('url')">Run Audit</button>
      </div>

      <div id="mode-html" class="hidden">
        <label for="html-input" class="skip-link">HTML source to audit</label>
        <textarea id="html-input" placeholder="Paste raw HTML here..."></textarea>
        <div style="margin-top:10px; display:flex; gap:10px;">
          <button class="btn" onclick="runScan('html')">Audit HTML &amp; Generate Patch</button>
        </div>
      </div>

      <div id="scan-status" class="status-msg" role="status"></div>
      <div id="scan-error" class="err-msg" role="alert"></div>

      <div id="results-panel" class="hidden" style="margin-top:22px;">
        <div class="kpi-grid">
          <div class="kpi"><div class="k">Compliance Score</div><div class="v" id="res-score">--</div></div>
          <div class="kpi"><div class="k">Legal Risk Grade</div><div class="v" id="res-grade">--</div></div>
          <div class="kpi"><div class="k">Issues Detected</div><div class="v" id="res-issues">--</div></div>
          <div class="kpi"><div class="k">Agency Sprint Quote</div><div class="v" id="res-quote">--</div></div>
        </div>

        <div id="overlay-alert" class="alert-danger hidden"></div>

        <div class="card" style="background:#0b1325; margin:16px 0;">
          <h3 style="margin:0 0 10px; font-size:15px;">White-Label Agency Report &amp; Dev Exports</h3>
          <div class="input-row">
            <label for="wl-agency" class="skip-link">Agency Name</label>
            <input id="wl-agency" type="text" value="Apex Digital Studio" placeholder="Your Agency Name" />
            <label for="wl-client" class="skip-link">Client Name</label>
            <input id="wl-client" type="text" placeholder="Client Name (optional)" />
            <label for="wl-color" class="skip-link">Brand Color</label>
            <input id="wl-color" type="color" value="#2563eb" style="width:56px; padding:4px;" />
            <button class="btn" onclick="openWhiteLabelReport()">Open White-Label PDF Report</button>
            <a id="dl-patch" class="btn-secondary" href="#" target="_blank">Download .patch Diff</a>
            <a id="dl-sarif" class="btn-secondary" href="#" target="_blank">Download SARIF 2.1.0</a>
          </div>
        </div>

        <div class="tabs">
          <button class="tab active" id="view-findings-btn" onclick="switchResultTab('findings')">Code-Level Findings</button>
          <button class="tab" id="view-diff-btn" onclick="switchResultTab('diff')">Unified Git Patch</button>
          <button class="tab" id="view-outreach-btn" onclick="switchResultTab('outreach')">Client Outreach Draft</button>
        </div>

        <div id="res-findings"></div>
        <div id="res-diff" class="hidden"><pre id="diff-code"></pre></div>
        <div id="res-outreach" class="hidden"><pre id="outreach-code"></pre></div>

        <div class="card" style="background:#0b1325; margin-top:16px; border-color:var(--accent);">
          <h3 style="margin:0 0 6px; font-size:16px;">Get Weekly Regression Alerts &amp; Full Remediation Checklist</h3>
          <p style="margin:0 0 12px; color:var(--muted); font-size:13.5px;">Drop your work email to unlock weekly monitoring alerts for this domain and priority Agency Pro onboarding.</p>
          <div class="input-row">
            <label for="lead-email" class="skip-link">Work email address</label>
            <input id="lead-email" class="grow" type="email" placeholder="founder@youragency.com" />
            <button class="btn" onclick="captureLead()">Save Lead &amp; Unlock Monitoring</button>
          </div>
          <div id="lead-msg" class="status-msg"></div>
        </div>
      </div>
    </section>

    <section id="agency-dashboard" class="card" aria-labelledby="dash-heading">
      <h2 id="dash-heading" style="margin-top:0;">Agency Portfolio Monitor</h2>
      <p style="color:var(--muted); margin-top:0; font-size:14px;">
        Track client domains continuously, catch WCAG regressions before demand letters happen, and open branded PDF audits in one click.
      </p>
      <div class="input-row" style="margin-bottom:16px;">
        <label for="site-url" class="skip-link">Client site URL</label>
        <input id="site-url" class="grow" type="url" placeholder="https://client-store.com" />
        <label for="site-client" class="skip-link">Client Name</label>
        <input id="site-client" type="text" placeholder="Client Name" />
        <label for="site-agency" class="skip-link">Agency Brand</label>
        <input id="site-agency" type="text" value="Apex Digital Studio" placeholder="Agency Brand" />
        <button class="btn" onclick="addMonitoredSite()">Add &amp; Scan Site</button>
      </div>
      <div id="site-msg" class="status-msg"></div>
      <div style="overflow-x:auto;">
        <table>
          <thead>
            <tr>
              <th scope="col">Client</th>
              <th scope="col">URL</th>
              <th scope="col">Score</th>
              <th scope="col">Delta</th>
              <th scope="col">Actions</th>
            </tr>
          </thead>
          <tbody id="sites-tbody">
            <tr><td colspan="5" style="color:var(--muted);">No monitored client sites yet. Add a domain above.</td></tr>
          </tbody>
        </table>
      </div>
    </section>

    <section id="pricing" aria-labelledby="pricing-heading">
      <h2 id="pricing-heading" style="text-align:center; font-size:32px; margin-bottom:8px;">Transparent B2B Pricing</h2>
      <p style="text-align:center; color:var(--muted); margin-top:0; margin-bottom:24px;">
        No "Talk to Sales" traps. No per-pageview overlay tax. Built for engineering teams &amp; web agencies.
      </p>
      <div class="pricing-grid">
        <article class="price-card">
          <div>
            <h3>Starter</h3>
            <div class="price-num">$49 <span>/mo</span></div>
            <ul class="checks">
              <li>3 monitored production domains</li>
              <li>Deterministic WCAG 2.2 AA &amp; EAA scans</li>
              <li>Auto-generated Git patch diffs &amp; SARIF CI</li>
              <li>Weekly regression monitoring</li>
            </ul>
          </div>
          <button class="btn-secondary" onclick="startCheckout('starter')">Start Starter Plan</button>
        </article>

        <article class="price-card featured">
          <div>
            <div class="pill" style="margin-bottom:8px;">Most Popular · Built for Agencies</div>
            <h3 style="margin-top:0;">Agency Pro</h3>
            <div class="price-num">$299 <span>/mo</span></div>
            <ul class="checks">
              <li>25 client domains + regression delta tracking</li>
              <li>Unlimited White-Label PDF Audit Reports</li>
              <li>Overlay-Risk Detector (accessiBe / UserWay)</li>
              <li>Client Remediation Quote Estimator &amp; Outreach Drafts</li>
            </ul>
          </div>
          <button class="btn" onclick="startCheckout('agency')">Start Agency Pro</button>
        </article>

        <article class="price-card">
          <div>
            <h3>Scale</h3>
            <div class="price-num">$699 <span>/mo</span></div>
            <ul class="checks">
              <li>Unlimited client domains &amp; GitHub repos</li>
              <li>Full REST API &amp; custom CI/CD webhooks</li>
              <li>Multi-brand agency white-labeling</li>
              <li>Priority compliance engineering support</li>
            </ul>
          </div>
          <button class="btn-secondary" onclick="startCheckout('scale')">Start Scale Plan</button>
        </article>
      </div>
      <div id="checkout-feedback" class="card hidden" style="margin-top:18px; border-color:var(--accent-2);"></div>
    </section>
  </main>

  <footer style="border-top:1px solid var(--border); padding:26px 20px; text-align:center; color:var(--muted); font-size:13px;">
    <div style="max-width:1160px; margin:0 auto; display:flex; justify-content:space-between; flex-wrap:wrap; gap:12px;">
      <span>&copy; 2026 ClearDOM · Deterministic WCAG 2.2 AA &amp; EAA Accessibility Platform</span>
      <span style="display:flex; gap:16px;">
        <a href="/terms">Terms of Service</a>
        <a href="/privacy">Privacy Policy</a>
        <a href="/refunds">Refund Policy</a>
      </span>
    </div>
  </footer>

  <script>
    let currentScanId = null;

    function switchMode(mode) {
      document.getElementById('mode-url').classList.toggle('hidden', mode !== 'url');
      document.getElementById('mode-html').classList.toggle('hidden', mode !== 'html');
      document.getElementById('tab-url').classList.toggle('active', mode === 'url');
      document.getElementById('tab-html').classList.toggle('active', mode === 'html');
    }

    function switchResultTab(tab) {
      ['findings', 'diff', 'outreach'].forEach(t => {
        document.getElementById('res-' + t).classList.toggle('hidden', t !== tab);
        document.getElementById('view-' + t + '-btn').classList.toggle('active', t === tab);
      });
    }

    async function runDemoScan() {
      switchMode('html');
      const res = await fetch('/api/demo-html');
      const data = await res.json();
      document.getElementById('html-input').value = data.html;
      await runScan('html', 'https://demo-storefront.example');
    }

    async function runScan(mode, targetLabel) {
      const status = document.getElementById('scan-status');
      const err = document.getElementById('scan-error');
      status.textContent = 'Running 20 WCAG 2.2 AA & overlay checks...';
      err.textContent = '';
      const payload = mode === 'url'
        ? { url: document.getElementById('url-input').value.trim() }
        : { html: document.getElementById('html-input').value, target: targetLabel || 'pasted-html' };
      try {
        const resp = await fetch('/api/scan', {
          method: 'POST',
          headers: { 'Content-Type': 'application/json' },
          body: JSON.stringify(payload)
        });
        const data = await resp.json();
        if (!resp.ok) throw new Error(data.error || 'Scan failed');
        renderScanResult(data);
        status.textContent = 'Scan complete in deterministic engine — ' + data.result.total_issues + ' findings generated.';
      } catch (e) {
        status.textContent = '';
        err.textContent = e.message;
      }
    }

    function esc(s) {
      return String(s || '').replace(/[&<>"']/g, c => ({'&':'&amp;','<':'&lt;','>':'&gt;','"':'&quot;',"'":'&#39;'}[c]));
    }

    function renderScanResult(data) {
      const r = data.result;
      currentScanId = data.scan_id;
      document.getElementById('results-panel').classList.remove('hidden');
      document.getElementById('res-score').textContent = r.score + '/100';
      document.getElementById('res-grade').textContent = 'Grade ' + r.grade + ' (' + r.legal_risk + ')';
      document.getElementById('res-issues').textContent = r.total_issues + ' (' + r.severity_counts.critical + ' crit)';
      document.getElementById('res-quote').textContent = '$' + r.suggested_agency_quote_usd.toLocaleString();
      document.getElementById('dl-patch').href = data.patch_url;
      document.getElementById('dl-sarif').href = data.sarif_url;

      const oa = document.getElementById('overlay-alert');
      if (r.overlays_detected && r.overlays_detected.length) {
        oa.classList.remove('hidden');
        oa.innerHTML = '<strong>HIGH LEGAL RISK — Runtime Overlay Detected (' + esc(r.overlays_detected.join(', ')) + '):</strong> Overlays do not fix underlying DOM defects and are actively cited in ADA demand letters &amp; post-FTC enforcement actions.';
      } else {
        oa.classList.add('hidden');
      }

      const container = document.getElementById('res-findings');
      if (!r.findings.length) {
        container.innerHTML = '<div class="finding-item" style="border-color:#16a34a;">Zero automated WCAG 2.2 AA violations detected!</div>';
      } else {
        container.innerHTML = r.findings.map((f, i) => `
          <div class="finding-item">
            <div style="display:flex; justify-content:space-between; gap:8px; flex-wrap:wrap;">
              <div>
                <span class="badge sev-${esc(f.severity)}">${esc(f.severity.toUpperCase())}</span>
                <span style="color:#94a3b8; font-size:12px; margin-left:8px;">${esc(f.wcag)}</span>
              </div>
              <span style="color:#94a3b8; font-size:12px;">~${f.effort_minutes} min fix</span>
            </div>
            <h3 style="margin:8px 0 4px; font-size:16px;">${i + 1}. ${esc(f.title)}</h3>
            <p style="margin:0 0 6px; font-size:13.5px;">${esc(f.message)}</p>
            <p style="margin:0 0 8px; font-size:12.5px; color:#94a3b8;">${esc(f.eaa_ada_impact)}</p>
            <div class="code-grid">
              <div><div style="font-size:11px; color:#f87171; font-weight:700;">BEFORE (${esc(f.selector)})</div><pre><code>${esc(f.snippet)}</code></pre></div>
              <div><div style="font-size:11px; color:#4ade80; font-weight:700;">AFTER (SOURCE FIX)</div><pre><code>${esc(f.fixed_snippet)}</code></pre></div>
            </div>
          </div>
        `).join('');
      }
      document.getElementById('diff-code').textContent = data.unified_diff || '# No automated patch generated.';
      document.getElementById('outreach-code').textContent = data.outreach_draft || '';
    }

    function openWhiteLabelReport() {
      if (!currentScanId) return;
      const agency = encodeURIComponent(document.getElementById('wl-agency').value || 'ClearDOM');
      const client = encodeURIComponent(document.getElementById('wl-client').value || '');
      const color = encodeURIComponent(document.getElementById('wl-color').value || '#2563eb');
      window.open(`/reports/${currentScanId}?agency=${agency}&client=${client}&color=${color}`, '_blank');
    }

    async function loadSites() {
      const resp = await fetch('/api/sites');
      const data = await resp.json();
      const tbody = document.getElementById('sites-tbody');
      if (!data.sites || !data.sites.length) return;
      tbody.innerHTML = data.sites.map(s => {
        const delta = (s.last_score != null && s.prev_score != null) ? (s.last_score - s.prev_score) : null;
        const deltaStr = delta == null ? '—' : (delta >= 0 ? '+' + delta : String(delta));
        const repUrl = s.last_scan_id
          ? `/reports/${s.last_scan_id}?agency=${encodeURIComponent(s.agency_name)}&client=${encodeURIComponent(s.client_name)}&color=${encodeURIComponent(s.brand_color)}`
          : '#';
        return `<tr>
          <td><strong>${esc(s.client_name)}</strong></td>
          <td>${esc(s.url)}</td>
          <td>${s.last_score != null ? s.last_score + '/100' : 'Pending'}</td>
          <td>${deltaStr}</td>
          <td>
            <button class="btn-secondary" style="padding:5px 10px; font-size:12px;" onclick="rescanSite('${s.id}')">Re-scan</button>
            ${s.last_scan_id ? `<a class="btn-secondary" style="padding:5px 10px; font-size:12px;" href="${repUrl}" target="_blank">PDF Report</a>` : ''}
          </td>
        </tr>`;
      }).join('');
    }

    async function addMonitoredSite() {
      const url = document.getElementById('site-url').value.trim();
      const client_name = document.getElementById('site-client').value.trim();
      const agency_name = document.getElementById('site-agency').value.trim();
      if (!url) return;
      document.getElementById('site-msg').textContent = 'Adding & scanning client domain...';
      const resp = await fetch('/api/sites', {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({ url, client_name, agency_name })
      });
      const data = await resp.json();
      document.getElementById('site-msg').textContent = resp.ok ? 'Added to monitored portfolio.' : (data.error || 'Error');
      await loadSites();
    }

    async function rescanSite(siteId) {
      document.getElementById('site-msg').textContent = 'Re-scanning site...';
      await fetch(`/api/sites/${siteId}/rescan`, { method: 'POST' });
      document.getElementById('site-msg').textContent = 'Re-scan updated.';
      await loadSites();
    }

    async function startCheckout(plan) {
      const email = prompt('Enter your work email for your ClearDOM account (optional):') || '';
      const resp = await fetch('/api/checkout', {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({ plan, email })
      });
      const data = await resp.json();
      if (data.checkout_url) {
        window.location.href = data.checkout_url;
        return;
      }
      const box = document.getElementById('checkout-feedback');
      box.classList.remove('hidden');
      box.innerHTML = '<strong>Billing Hook Ready:</strong> ' + esc(data.message || data.error || 'Configure Stripe env vars.');
    }

    async function captureLead() {
      const email = document.getElementById('lead-email').value.trim();
      const msg = document.getElementById('lead-msg');
      if (!email || !email.includes('@')) {
        msg.textContent = 'Please enter a valid work email.';
        return;
      }
      const resp = await fetch('/api/leads', {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({
          email,
          target_url: document.getElementById('url-input').value.trim(),
          scan_id: currentScanId || ''
        })
      });
      const data = await resp.json();
      msg.textContent = resp.ok ? 'Saved! You are registered for monitoring alerts.' : (data.error || 'Error saving email.');
    }

    loadSites();
  </script>
</body>
</html>
"""
