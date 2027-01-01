/* =====================================================================
   FIRST WARN WEATHER — SPONSORS AND ADS
   ---------------------------------------------------------------------
   TO ADD A SPONSOR: copy one of the example lines below, fill it in,
   and remove the // at the start. Dates are YEAR-MONTH-DAY. A sponsor
   shows only between its start and end dates. Two sponsors on the same
   spot take turns (one per page visit).

   Spots:  home      = homepage, under Today's Forecast
           forecast  = top of the Forecast Center
           desk      = The Weather Desk
           models    = Model Lab
           all       = every spot above

   logo: put the image in the "sponsors" folder of the website and
         write its name, like 'sponsors/smith-roofing.png'.
   ===================================================================== */
const FW_SPONSORS = [
  // {spot: 'home', name: 'Smith Roofing', tagline: 'Storm damage? Free roof inspections.', logo: 'sponsors/smith-roofing.png', link: 'https://example.com', start: '2027-01-01', end: '2027-03-31'},
];

/* GOOGLE ADSENSE: once Google approves the site, put your publisher ID
   here (it looks like 'ca-pub-1234567890123456'). Leave it '' for no ads. */
const FW_ADSENSE_ID = '';

/* Pages that never show Google ads: people use these during dangerous weather. */
const FW_NO_ADS = ['/alerts.html', '/fw-alerts.html', '/radar.html', '/satellite.html', '/email-alerts.html', '/newsletter.html', '/storm-report.html', '/app.html', '/advertise.html', '/privacy.html', '/approve-report.html', '/forecast-manager.html', '/offline.html', '/survey.html'];

/* ---------- nothing below needs changing ---------- */
(function () {
  const today = new Date().toLocaleDateString('en-CA', {timeZone: 'America/Chicago'});
  const live = FW_SPONSORS.filter(s => s && s.name && (!s.start || s.start <= today) && (!s.end || s.end >= today));
  const esc = t => String(t || '').replace(/[&<>"']/g, c => ({'&': '&amp;', '<': '&lt;', '>': '&gt;', '"': '&quot;', "'": '&#39;'}[c]));
  const css = `.fw-sp{max-width:1100px;margin:1.2rem auto;padding:0 1rem;font-family:'Barlow Condensed','Archivo',Arial,sans-serif}
.fw-sp a{display:flex;align-items:center;gap:1rem;flex-wrap:wrap;justify-content:center;text-decoration:none;background:rgba(255,255,255,0.06);border:1px solid rgba(255,255,255,0.14);border-radius:10px;padding:0.7rem 1.1rem;color:#e8eaf0}
.fw-sp a:hover{background:rgba(255,255,255,0.1)}
.fw-sp .k{font-size:0.7rem;font-weight:700;letter-spacing:0.16em;text-transform:uppercase;color:#f39a1e}
.fw-sp img{height:44px;max-width:180px;object-fit:contain;background:#fff;border-radius:6px;padding:4px 8px}
.fw-sp .n{font-size:1.15rem;font-weight:700;color:#fff}
.fw-sp .t{font-size:0.95rem;color:#a8b4cc;font-family:Arial,sans-serif}
.fw-sp.house a{border-style:dashed;background:transparent}
.fw-sp.house .n{font-size:1rem}`;
  function render() {
    const slots = document.querySelectorAll('[data-fw-sponsor]'); if (!slots.length) return;
    const st = document.createElement('style'); st.textContent = css; document.head.appendChild(st);
    slots.forEach(el => {
      const spot = el.dataset.fwSponsor, pick = live.filter(s => s.spot === spot || s.spot === 'all');
      el.className = 'fw-sp';
      if (pick.length) {
        const s = pick[Math.floor(Math.random() * pick.length)];
        el.innerHTML = `<a href="${esc(s.link)}" target="_blank" rel="sponsored noopener"><span class="k">Presented by</span>${s.logo ? `<img src="/${esc(s.logo).replace(/^\//, '')}" alt="${esc(s.name)}" loading="lazy">` : ''}<span class="n">${esc(s.name)}</span>${s.tagline ? `<span class="t">${esc(s.tagline)}</span>` : ''}</a>`;
        try { if (window.gtag) gtag('event', 'sponsor_view', {sponsor: s.name, spot}); el.querySelector('a').addEventListener('click', () => { if (window.gtag) gtag('event', 'sponsor_click', {sponsor: s.name, spot}); }); } catch (e) {}
      } else {
        el.classList.add('house');
        el.innerHTML = `<a href="/advertise.html"><span class="k">Your business here</span><span class="n">Sponsor the First Warn forecast</span><span class="t">Reach Missouri and Illinois neighbors who check the weather every day.</span></a>`;
      }
    });
  }
  if (document.readyState === 'loading') document.addEventListener('DOMContentLoaded', render); else render();
  // Google AdSense (automatic ads) on everyday pages only
  const path = location.pathname === '/' ? '/index.html' : location.pathname;
  if (FW_ADSENSE_ID && !/FirstWarnApp/.test(navigator.userAgent) && !FW_NO_ADS.includes(path)) {
    const a = document.createElement('script'); a.async = true; a.crossOrigin = 'anonymous';
    a.src = 'https://pagead2.googlesyndication.com/pagead/js/adsbygoogle.js?client=' + encodeURIComponent(FW_ADSENSE_ID);
    document.head.appendChild(a);
  }
})();
