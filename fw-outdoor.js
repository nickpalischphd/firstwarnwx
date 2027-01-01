/* First Warn outdoor data: road outlook, UV index and air quality from U.S. government sources only.
   Forecast: National Weather Service grid. UV: worked out from the sun's height and the Weather Service cloud forecast.
   Air: AirNow (EPA and state agencies), saved to the live branch every 10 minutes. Needs astronomy.min.js for UV. */
window.FWOut = (() => {
  const API = 'https://api.weather.gov', H1 = 36e5, TZ = 'America/Chicago';
  const geo = async (u, ms = 15000) => { for (let i = 0; i < 3; i++) { try { const r = await fetch(u.startsWith('http') ? u : API + u, {headers: {Accept: 'application/geo+json'}, signal: AbortSignal.timeout(ms)}); if (r.ok) return await r.json(); if (r.status === 404) break; } catch (e) {} await new Promise(f => setTimeout(f, 500 * (i + 1))); } throw new Error('weather.gov'); };
  /* a town is [name, lat, lon, office, x, y]; without the last three the grid is looked up and remembered */
  const TOWNS = [['St. Louis', 38.627, -90.199, 'LSX', 95, 74], ['St. Charles', 38.788, -90.497, 'LSX', 84, 81], ['Columbia', 38.951, -92.334, 'LSX', 20, 87], ['Jefferson City', 38.577, -92.173, 'LSX', 26, 70], ['Rolla', 37.951, -91.771, 'SGF', 121, 69], ['Farmington', 37.781, -90.422, 'LSX', 89, 36], ['Cape Girardeau', 37.306, -89.518, 'PAH', 99, 64], ['Poplar Bluff', 36.757, -90.393, 'PAH', 68, 38], ['Carbondale', 37.727, -89.217, 'PAH', 108, 83], ['Mt. Vernon', 38.317, -88.903, 'PAH', 118, 110]];
  const hold = {};
  const at = (la, lo) => TOWNS.find(t => Math.abs(t[1] - la) < 0.01 && Math.abs(t[2] - lo) < 0.01) || ['', +la, +lo];
  function grid(t) {
    const k = t[1] + ',' + t[2]; if (hold[k] && Date.now() - hold[k].t < 10 * 6e4) return hold[k].p;
    const p = (async () => { let u; if (t.length > 5) u = `/gridpoints/${t[3]}/${t[4]},${t[5]}`; else { const q = (await geo(`/points/${t[1]},${t[2]}`)).properties; u = q.forecastGridData; } return (await geo(u)).properties; })();
    hold[k] = {t: Date.now(), p}; p.catch(() => { delete hold[k]; }); return p;
  }
  /* turn one grid field into {start, end, value, hours} */
  const DUR = /P(?:(\d+)D)?(?:T(?:(\d+)H)?)?/;
  const spans = f => ((f && f.values) || []).map(v => { const [a, d] = v.validTime.split('/'), m = DUR.exec(d) || [], h = (+m[1] || 0) * 24 + (+m[2] || 0) || 1, s = Date.parse(a); return {s, e: s + h * H1, h, v: v.value}; });
  const val = (sp, t) => { const x = sp.find(q => q.s <= t && t < q.e); return x ? x.v : null; };
  const rate = (sp, t) => { const x = sp.find(q => q.s <= t && t < q.e); return x && x.v != null ? x.v / x.h : 0; };   /* totals over several hours become an amount per hour */
  const hour = t => +new Date(t).toLocaleString('en-US', {timeZone: TZ, hour: 'numeric', hourCycle: 'h23'}) % 24;
  const hr = t => { const h = hour(t); return (h % 12 || 12) + (h < 12 ? ' AM' : ' PM'); };
  const day = t => new Date(t).toLocaleDateString('en-CA', {timeZone: TZ});

  // ---------- roads ----------
  const LEVELS = [
    ['Dry', '#2f9e44', '#fff', 'No weather trouble expected on the roads.'],
    ['Wet', '#2f7fd6', '#fff', 'Roads will be wet. Leave extra room to stop.'],
    ['Foggy', '#7b8794', '#fff', 'Thick fog could make it hard to see. Use low beams and slow down.'],
    ['High water', '#1c4fa0', '#fff', 'Water could cover the road. Never drive through a flooded road.'],
    ['Slick spots', '#f2c200', '#0b2547', 'Bridges and overpasses could be slick. Slow down.'],
    ['Snow on roads', '#ef7d1a', '#fff', 'Snow could cover the roads. Allow extra time.'],
    ['Icy', '#9b3fd1', '#fff', 'Ice is possible. Stay home if you can.']];
  const LINKS = [['Missouri road conditions', 'MoDOT Traveler Map', 'https://traveler.modot.org/map/'], ['Illinois road conditions', 'IDOT Getting Around Illinois', 'https://www.gettingaroundillinois.com/'], ['Arkansas road conditions', 'IDrive Arkansas', 'https://www.idrivearkansas.com/']];
  const ALERT = [[/ice storm|freezing (rain|drizzle|fog)|sleet/i, 6], [/winter|snow|blizzard/i, 5], [/flash flood warning|flood warning|flood advisory|flash flood emergency/i, 3], [/dense fog|dense smoke|dust storm|blowing dust/i, 2]];
  async function alertsAt(t) {
    try {
      const r = await fetch(API + '/alerts/active?point=' + t[1] + ',' + t[2], {headers: {Accept: 'application/geo+json'}, signal: AbortSignal.timeout(4500)}); if (!r.ok) return [];
      return ((await r.json()).features || []).map(f => f.properties).filter(a => a.status === 'Actual' && !/watch/i.test(a.event)).map(a => { const m = ALERT.find(x => x[0].test(a.event)); return m && {name: a.event, lv: m[1], from: Date.parse(a.onset || a.effective), to: Date.parse(a.ends || a.expires)}; }).filter(Boolean);
    } catch (e) { return []; }
  }
  function roadLevel(G, t) {
    const c = val(G.T, t); if (c == null) return 0;
    const F = c * 9 / 5 + 32, rain = rate(G.P, t), snow = rate(G.S, t), ice = rate(G.I, t), pop = val(G.C, t), vis = val(G.V, t), wx = val(G.W, t) || [];
    const likely = pop == null || pop >= 30, kind = w => wx.some(x => x && w.test(x.weather || '') && !/^(slight_chance|isolated|patchy)$/.test(x.coverage || ''));
    if (likely && (ice > 0.02 || (kind(/freezing|sleet|ice/) && F <= 33))) return 6;
    if (likely && snow >= 2 && F <= 34) return 5;                              /* about 0.1 inch an hour */
    if (likely && snow >= 0.3 && F <= 35) return 4;
    let past = 0; for (let i = 1; i <= 6; i++) { const q = val(G.C, t - i * H1); if (q == null || q >= 50) past += rate(G.P, t - i * H1); }
    if (F <= 31 && past >= 0.5) return 4;                                     /* wet roads that freeze */
    if (likely && rain >= 7.6) return 3;
    if ((vis != null && vis <= 430) || wx.some(x => x && /fog/.test(x.weather || '') && (x.attributes || []).includes('dense'))) return 2;
    if (pop != null && pop < 40) return 0;
    return rain >= 0.2 || past >= 1.2 ? 1 : 0;
  }
  async function roads(list) {
    return Promise.all(list.map(async t => {
      const [g, al] = await Promise.all([grid(t), alertsAt(t)]);
      const G = {T: spans(g.temperature), P: spans(g.quantitativePrecipitation), S: spans(g.snowfallAmount), I: spans(g.iceAccumulation), C: spans(g.probabilityOfPrecipitation), V: spans(g.visibility), W: spans(g.weather)};
      const now = Date.now(), base = Math.floor(now / H1) * H1;
      const parts = [[0, 1], [1, 7], [7, 13], [13, 25]].map(([a, b], i) => { let w = 0; for (let k = a; k < b; k++) w = Math.max(w, roadLevel(G, base + k * H1)); al.forEach(x => { if (x.from < now + (i ? b : 0.02) * H1 && x.to > now + (i ? a : 0) * H1) w = Math.max(w, x.lv); }); return {when: i ? hr(base + a * H1) + '–' + hr(base + b * H1) : 'Now', lv: w}; });
      const c = val(G.T, now); let lo = null; for (let k = 0; k < 25; k++) { const v = val(G.T, base + k * H1); if (v != null) lo = lo == null ? v : Math.min(lo, v); }
      const F = v => v == null ? null : Math.round(v * 9 / 5 + 32);
      return {town: t[0], alerts: [...new Set(al.map(x => x.name))], parts, worst: Math.max(...parts.map(p => p.lv)), air: F(c), low: F(lo)};
    }));
  }

  // ---------- UV index ----------
  /* Clear-sky UV from the sun's height and the usual ozone for the month (Madronich 2007), a little less for haze and a little more for height,
     then cut for clouds the way the EPA and Weather Service UV forecast does: clear 1.0, scattered .89, broken .73, overcast .31. */
  const OZONE = [325, 340, 348, 350, 342, 330, 316, 306, 296, 288, 290, 306];
  const CLOUD = [[0, 1], [25, 0.96], [45, 0.89], [75, 0.73], [90, 0.5], [100, 0.31]];
  function clear(la, lo, t) { const A = window.Astronomy, d = new Date(t), o = new A.Observer(la, lo, 150), q = A.Equator('Sun', d, o, true, true), alt = A.Horizon(d, o, q.ra, q.dec, null).altitude; if (alt <= 0) return 0; return 12.5 * Math.pow(Math.sin(alt * Math.PI / 180), 2.42) * Math.pow(OZONE[d.getUTCMonth()] / 300, -1.23) * 0.96; }
  const cloud = s => { if (s == null) return 1; for (let i = 1; i < CLOUD.length; i++) if (s <= CLOUD[i][0]) { const [a, x] = CLOUD[i - 1], [b, y] = CLOUD[i]; return x + (y - x) * (s - a) / (b - a); } return 0.31; };
  async function uv(list, days = 4) {
    return Promise.all(list.map(async t => {
      const sky = spans((await grid(t)).skyCover), by = {}, base = Math.floor(Date.now() / H1) * H1, h0 = hour(base);
      for (let k = -h0; k < days * 24 - h0; k++) { const s = base + k * H1, u = clear(t[1], t[2], s + H1 / 2); if (!u) continue; (by[day(s)] = by[day(s)] || []).push([s, u * cloud(val(sky, s + H1 / 2))]); }
      const D = Object.keys(by).sort().slice(0, days).map(d => { const h = by[d], pk = h.reduce((a, b) => b[1] > a[1] ? b : a), hi = h.filter(x => Math.round(x[1]) >= 3); return {d, max: pk[1], peak: hr(pk[0]), from: hi.length ? hr(hi[0][0]) : null, to: hi.length ? hr(hi[hi.length - 1][0] + H1) : null}; });
      return {town: t[0], days: D};
    }));
  }

  // ---------- air quality ----------
  let airP = null, airT = 0;
  const miles = (a, b, c, d) => { const r = Math.PI / 180, x = (d - b) * r * Math.cos((a + c) / 2 * r), y = (c - a) * r; return Math.sqrt(x * x + y * y) * 3959; };
  function airData() { if (!airP || Date.now() - airT > 10 * 6e4) { airT = Date.now(); airP = fetch('https://raw.githubusercontent.com/nickpalischphd/firstwarnwx/live/air.json?v=' + Math.floor(airT / 6e5), {signal: AbortSignal.timeout(15000)}).then(r => { if (!r.ok) throw new Error('air'); return r.json(); }); airP.catch(() => { airP = null; }); } return airP; }
  const CATN = {Good: 1, Moderate: 2, 'Unhealthy for Sensitive Groups': 3, Unhealthy: 4, 'Very Unhealthy': 5, Hazardous: 6};
  /* the nearest monitor within 75 miles (never one more than 4 hours old), and the nearest official forecast within 75 miles */
  async function air(list) {
    const j = await airData(), old = !j.time || Date.now() - Date.parse(j.time) > 4.5 * H1, today = day(Date.now());
    return list.map(t => {
      const near = (arr, la, lo) => arr.map(x => ({x, m: miles(t[1], t[2], la(x), lo(x))})).filter(q => q.m <= 75).sort((a, b) => a.m - b.m);
      const s = old ? null : near(j.sites || [], x => x[1], x => x[2])[0], a = near(Object.entries(j.areas || {}), x => x[1].la, x => x[1].lo)[0];
      const close = s ? near(j.sites, x => x[1], x => x[2]).filter(q => q.m <= s.m + 8 && q.m <= 75) : [], top = close.sort((p, q) => q.x[3] - p.x[3])[0];
      return {town: t[0], now: top ? {aqi: top.x[3], what: top.x[4], site: top.x[0], miles: Math.round(top.m)} : null, area: a ? a.x[0] : null, days: a ? Object.entries(a.x[1].days).filter(([d]) => d >= today).sort().slice(0, 4).map(([d, v]) => ({d, aqi: v[0], cat: v[1], n: CATN[v[1]] || 0})) : []};
    });
  }
  return {TOWNS, LEVELS, LINKS, at, roads, uv, air, _: {spans, roadLevel, clear, cloud, hr}};
})();
