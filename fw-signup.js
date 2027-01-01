/* First Warn Weather: the "sign up for alerts and the weekly newsletter" pop-up.
   Shows once, a few seconds after someone arrives. If they close it, it stays away for WAIT_DAYS.
   People who tap a sign-up button, or already get email alerts, don't see it again.
   To turn it off everywhere, change ON to false. */
(function () {
  var ON = true, AFTER_SECONDS = 8, WAIT_DAYS = 30;
  if (!ON || window.top !== window.self) return;
  if (matchMedia('(display-mode: standalone)').matches || navigator.standalone) return;
  if (/FirstWarnApp/.test(navigator.userAgent) || /[?&]app=1/.test(location.search) || /\/app\.html/.test(document.referrer)) return; // never inside the app
  var get = function (k) { try { return localStorage.getItem(k); } catch (e) { return null; } }, put = function (k, v) { try { localStorage.setItem(k, v); } catch (e) {} };
  if (get('fw-signup-done') || Date.now() - (+get('fw-signup-closed') || 0) < WAIT_DAYS * 864e5) return;

  function show() {
    // wait while someone is typing, or has another window open on the page
    var a = document.activeElement;
    if (document.hidden || (a && /^(INPUT|TEXTAREA|SELECT|IFRAME|VIDEO)$/.test(a.tagName)) || document.fullscreenElement || document.body.style.overflow === 'hidden' || document.querySelector('dialog[open]') || [].some.call(document.querySelectorAll('video'), function (v) { return !v.paused && !v.muted; })) { setTimeout(show, 5000); return; }
    var st = document.createElement('style');
    st.textContent = '#fwsu{border:0;padding:0;margin:auto;width:min(460px,calc(100vw - 24px));max-width:none;background:#062a5c;color:#f2f6fc;border-radius:14px;border-top:6px solid #f39a1e;font-family:Barlow,Arial,sans-serif;box-shadow:0 24px 70px rgba(0,0,0,.55);overflow:hidden}' +
      '#fwsu::backdrop{background:rgba(4,20,46,.72)}#fwsu .in{padding:26px 26px 20px;text-align:left}#fwsu h2{font:italic 800 2rem/1.05 "Barlow Condensed",Arial,sans-serif;color:#fff;margin:0 40px 10px 0;text-transform:none;letter-spacing:0}' +
      '#fwsu p{margin:0 0 18px;font-size:1.05rem;line-height:1.5;color:#dbe7f7}#fwsu a.b{display:flex;align-items:center;justify-content:center;min-height:52px;border-radius:10px;font-weight:700;font-size:1.08rem;text-decoration:none;margin-bottom:10px;padding:6px 14px}' +
      '#fwsu a.one{background:#f39a1e;color:#062a5c}#fwsu a.one:hover{background:#ffb84d}#fwsu a.two{background:#0a3a78;color:#fff;border:1px solid rgba(255,255,255,.35)}#fwsu a.two:hover,#fwsu a.three:hover{background:#1257ab}#fwsu a.three{background:#0a3a78;color:#fff;border:1px solid #ffb84d}' +
      '#fwsu .ft{display:flex;flex-wrap:wrap;justify-content:space-between;align-items:center;gap:4px 14px}#fwsu .ft a{color:#ffb84d;font-size:1rem;padding:11px 0}#fwsu button{font:600 1rem Barlow,Arial,sans-serif;background:none;border:0;color:#dbe7f7;cursor:pointer;min-height:44px;padding:0 4px;text-decoration:underline}' +
      '#fwsu .x{position:absolute;top:10px;right:10px;width:44px;height:44px;font-size:1.7rem;line-height:1;text-decoration:none}#fwsu :focus-visible{outline:3px solid #ffb84d;outline-offset:2px}' +
      '@media(max-width:600px){#fwsu{margin:auto auto 12px}}@media(prefers-reduced-motion:no-preference){#fwsu[open]{animation:fwsu .28s ease-out}@keyframes fwsu{from{opacity:0;transform:translateY(18px)}}}';
    document.head.appendChild(st);
    var d = document.createElement('dialog'); d.id = 'fwsu'; d.setAttribute('aria-labelledby', 'fwsuh');
    d.innerHTML = '<div class="in"><button type="button" class="x" aria-label="Close">×</button><h2 id="fwsuh" tabindex="-1">Know before the storm hits</h2>' +
      '<p>Get free weather alerts for your county the moment they are issued, and the week ahead from Dr. Nick in your inbox.</p>' +
      '<a class="b one" href="/email-alerts.html">Email me alerts</a><a class="b two" href="/app.html#alerts">Send alerts to my phone</a>' +
      '<a class="b three" href="/newsletter.html">Send me the weekly newsletter</a>' +
      '<div class="ft"><span></span><button type="button" class="no">No thanks</button></div></div>';
    document.body.appendChild(d);
    if (!d.showModal) { d.remove(); return; }
    d.addEventListener('close', function () { put('fw-signup-closed', Date.now()); d.remove(); });
    d.addEventListener('click', function (e) {
      if (e.target === d || e.target.closest('button')) d.close();
      else if (e.target.closest('a.b')) put('fw-signup-done', '1');
      else if (e.target.closest('a')) put('fw-signup-closed', Date.now());
    });
    d.showModal(); d.querySelector('h2').focus(); d.querySelector('h2').style.outline = 'none';
  }
  setTimeout(show, AFTER_SECONDS * 1000);
})();
