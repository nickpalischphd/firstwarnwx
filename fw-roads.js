/* First Warn road outlook: what the roads are likely to do, worked out from the hourly forecast.
   It is a forecast, not a report from a road crew. Used by the Forecast page and the app. */
window.FWRoads = (() => {
  const TOWNS = [['St. Louis', 38.627, -90.199], ['St. Charles', 38.788, -90.497], ['Columbia', 38.951, -92.334], ['Jefferson City', 38.577, -92.173], ['Rolla', 37.951, -91.771], ['Farmington', 37.781, -90.422], ['Cape Girardeau', 37.306, -89.518], ['Poplar Bluff', 36.757, -90.393], ['Carbondale', 37.727, -89.217], ['Mt. Vernon', 38.317, -88.903]];
  const LEVELS = [
    ['Dry', '#2f9e44', '#fff', 'No weather trouble expected on the roads.'],
    ['Wet', '#2f7fd6', '#fff', 'Roads will be wet. Leave extra room to stop.'],
    ['Foggy', '#7b8794', '#fff', 'Thick fog could make it hard to see. Use low beams and slow down.'],
    ['Heavy rain', '#1c4fa0', '#fff', 'Water can pond on the road. Never drive through a flooded road.'],
    ['Slick spots', '#f2c200', '#0b2547', 'Bridges and overpasses could be slick. Slow down.'],
    ['Snow on roads', '#ef7d1a', '#fff', 'Snow could cover the roads. Allow extra time.'],
    ['Icy', '#9b3fd1', '#fff', 'Ice is possible. Stay home if you can.']];
  const url = pts => 'https://api.open-meteo.com/v1/forecast?latitude=' + pts.map(p => p[0]).join(',') + '&longitude=' + pts.map(p => p[1]).join(',') + '&hourly=temperature_2m,soil_temperature_0cm,precipitation,snowfall,weather_code,visibility&temperature_unit=fahrenheit&precipitation_unit=inch&past_hours=6&forecast_hours=25&timezone=America%2FChicago';
  function level(H, k, fog = 1400) {
    const at = (n, i) => H[n] && H[n][i] != null ? H[n][i] : null;
    const air = at('temperature_2m', k), ground = at('soil_temperature_0cm', k) ?? air, rain = at('precipitation', k) || 0, snow = at('snowfall', k) || 0, code = at('weather_code', k), vis = at('visibility', k);
    let past = 0; for (let i = Math.max(0, k - 6); i < k; i++) past += at('precipitation', i) || 0;
    if ([56, 57, 66, 67].includes(code) && air <= 33) return 6;
    if (rain - snow / 10 > 0.005 && snow < 0.02 && air <= 32 && ground <= 32) return 6;
    if (snow >= 0.1 && ground <= 33) return 5;
    if (snow >= 0.02 && ground <= 34) return 4;
    if (ground <= 32 && past >= 0.02) return 4;
    if (rain >= 0.3) return 3;
    if (vis != null && vis < fog) return 2;
    if (rain >= 0.01 || past >= 0.05) return 1;
    return 0;
  }
  /* now, then three stretches covering the next 24 hours; each shows the worst hour in it */
  function read(r) {
    const H = r.hourly, fog = (r.hourly_units || {}).visibility === 'm' ? 430 : 1400, base = Math.max(0, H.time.length - 25), n = H.time.length, hr = k => { const h = +H.time[Math.min(k, n - 1)].slice(11, 13); return (h % 12 || 12) + (h < 12 ? ' AM' : ' PM'); };
    const parts = [[0, 1], [1, 7], [7, 13], [13, 25]].map(([a, b], i) => { let w = 0; for (let k = base + a; k < Math.min(base + b, n); k++) w = Math.max(w, level(H, k, fog)); return {when: i ? hr(base + a) + '–' + hr(base + b) : 'Now', lv: w}; });
    const g = H.soil_temperature_0cm && H.soil_temperature_0cm[base];
    return {parts, worst: Math.max(...parts.map(p => p.lv)), ground: g == null ? null : Math.round(g), air: H.temperature_2m[base] == null ? null : Math.round(H.temperature_2m[base])};
  }
  async function load(pts) { const r = await fetch(url(pts)); if (!r.ok) throw new Error('roads'); const d = await r.json(); return (Array.isArray(d) ? d : [d]).map(read); }
  const LINKS = [['Missouri road conditions', 'MoDOT Traveler Map', 'https://traveler.modot.org/map/'], ['Illinois road conditions', 'IDOT Getting Around Illinois', 'https://www.gettingaroundillinois.com/'], ['Arkansas road conditions', 'IDrive Arkansas', 'https://www.idrivearkansas.com/']];
  return {TOWNS, LEVELS, LINKS, level, read, load};
})();
