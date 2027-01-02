"""Makes First Warn graphics by itself: opens each builder in a browser with nobody at it, has it pull its live data, and saves the picture.
Writes auto/<id>.jpg (or .mp4) and auto/latest.json. A graphic that fails keeps its last good picture.
Usage: python3 render.py OUTDIR [id id ...]"""
import base64, datetime as dt, io, json, os, subprocess, sys, tempfile, time, traceback, urllib.parse
from PIL import Image
from playwright.sync_api import sync_playwright

HERE = os.path.dirname(os.path.abspath(__file__)); ROOT = sys.argv[1] if len(sys.argv) > 1 else 'out'; OUT = os.path.join(ROOT, 'auto'); ONLY = sys.argv[2:]
LOG = []
def log(*a): s = ' '.join(str(x) for x in a); LOG.append(s); print(s, flush=True)

def click(g, sel, wait=6): g.locator(sel).first.evaluate('e => e.click()'); settle(g, wait)
def pick(g, sel, val, wait=1.5): g.locator(sel).first.evaluate('(e, v) => { e.value = v; e.dispatchEvent(new Event("input", {bubbles: true})); e.dispatchEvent(new Event("change", {bubbles: true})); }', val); settle(g, wait)
def status(g): return g.evaluate("(document.getElementById('status') || {}).textContent || ''").strip()
def settle(g, wait, most=60):
    g.wait_for_timeout(int(wait * 1000)); end = time.time() + most
    while time.time() < end and any(w in status(g).lower() for w in ('loading', 'getting', 'pulling', 'asking', 'reading', 'please wait', 'building', 'checking')): g.wait_for_timeout(1000)
def snap(g, w=1920):
    d = g.evaluate("async w => { const b = await window.__fwMakePng(), m = await createImageBitmap(b, {resizeWidth: w, resizeHeight: Math.round(w * 9 / 16), resizeQuality: 'high'}), c = document.createElement('canvas'); c.width = m.width; c.height = m.height; c.getContext('2d').drawImage(m, 0, 0); return c.toDataURL('image/png').split(',')[1]; }", w)
    return Image.open(io.BytesIO(base64.b64decode(d))).convert('RGB')

# ---- what to do in each builder. Each returns {id: picture} ----
def natl(g):
    o = {}
    for n in '123':
        pick(g, '#day', n, 1); click(g, '#pull', 8); s = status(g); log('   map', n, s[:140])
        if '⚠' in s or 'could not' in s.lower(): continue
        o['map' + n] = snap(g)
    return o
def severe(g):
    o = {}; far = []
    for n in '1234567':
        click(g, '[data-spc="%s"]' % n, 6); s = g.evaluate("(document.getElementById('spcstatus') || {}).textContent || ''"); log('   severe', n, s[:160])
        if '⚠' in s or 'could not' in s.lower() or "couldn't" in s.lower(): continue
        risk = g.evaluate("(document.getElementById('risk') || {}).value || ''")
        note = ('No severe storms are|expected in our two states.' if n in '123' else 'No severe area is outlined yet.|This far out, that can change.') if not risk else 'See the map for the areas|where storms could turn severe.'
        g.evaluate("t => { for (const e of document.querySelectorAll('svg text')) if (/^Set a threat level/.test(e.textContent.trim())) { const L = t.split('|'), x = e.getAttribute('x'); e.setAttribute('font-size', 32); e.setAttribute('font-weight', 700); e.setAttribute('fill', '#0b2547'); e.innerHTML = L.map((l, i) => `<tspan x=\"${x}\" dy=\"${i ? 42 : 0}\">${l}</tspan>`).join(''); } }", note)
        im = snap(g)
        if n in '123': o['spc' + n] = im
        else: far.append((int(n), risk, im))
    if len(far) == 4: o['spc47'] = four(g, far)
    return o
RISK = {'': ('NO AREA YET', '#5f6b7d', '#ffffff'), '1': ('MARGINAL', '#66a366', '#07152f'), '2': ('SLIGHT', '#ffe066', '#07152f'), '3': ('ENHANCED', '#ffa366', '#07152f'), '4': ('MODERATE', '#e06666', '#07152f'), '5': ('HIGH', '#ee99ee', '#07152f')}
def four(g, far):
    """days 4 to 7 side by side, cut from the four single-day graphics"""
    days = []
    for n, risk, im in far:
        b = io.BytesIO(); im.save(b, 'PNG'); d = dt.datetime.now(dt.timezone(dt.timedelta(hours=-6))) + dt.timedelta(days=n - 1); t, bg, fg = RISK.get(risk, RISK[''])
        days.append({'u': 'data:image/png;base64,' + base64.b64encode(b.getvalue()).decode(), 'day': d.strftime('%A').upper(), 'date': d.strftime('%B ').upper() + str(d.day), 'risk': t, 'bg': bg, 'fg': fg, 'n': n})
    d = g.evaluate("""async D => { const load = u => new Promise((r, j) => { const i = new Image(); i.onload = () => r(i); i.onerror = j; i.src = u; }), I = await Promise.all(D.map(d => load(d.u))), c = document.createElement('canvas'); c.width = 1920; c.height = 1080; const x = c.getContext('2d'); x.drawImage(I[0], 0, 0);
      const F = (w, s, it) => { x.font = (it ? 'italic ' : '') + w + ' ' + s + 'px FWArchivo, Archivo, Arial, sans-serif'; }; await Promise.all(['900', '800'].map(w => document.fonts.load(w + ' 40px FWArchivo').catch(() => {})));
      const g = x.createLinearGradient(0, 209, 0, 1080); g.addColorStop(0, '#1f74d6'); g.addColorStop(1, '#a9cdf2'); x.fillStyle = g; x.fillRect(0, 209, 1920, 871); x.fillStyle = '#fff'; x.fillRect(560, 72, 1050, 124); x.fillStyle = '#0b4a8f'; F(900, 60); x.textAlign = 'left'; x.fillText('SEVERE WEATHER: DAYS 4 TO 7', 602, 138); x.fillStyle = '#1565c8'; F(800, 30); x.fillText(D[0].day + ' THROUGH ' + D[3].day, 602, 184);
      D.forEach((d, i) => { const X = 30 + (i % 2) * 940, Y = 232 + (i >> 1) * 418, W = 920, H = 402; x.fillStyle = '#0a1c44'; x.beginPath(); x.roundRect(X, Y, W, H, 16); x.fill(); const mh = H - 24, mw = mh * 1076 / 806; x.save(); x.beginPath(); x.roundRect(X + 12, Y + 12, mw, mh, 10); x.clip(); x.drawImage(I[i], 52, 240, 1076, 806, X + 12, Y + 12, mw, mh); x.restore(); const m = X + 12 + mw + (W - mw - 12) / 2, w = W - mw - 48, fit = (t, s, wt, it) => { F(wt, s, it); while (x.measureText(t).width > w && s > 14) F(wt, --s, it); }; x.textAlign = 'center'; x.fillStyle = '#ffd08a'; fit('DAY ' + d.n, 34, 900, 1); x.fillText('DAY ' + d.n, m, Y + 74); x.fillStyle = '#fff'; fit(d.day, 60, 900, 1); x.fillText(d.day, m, Y + 148); x.fillStyle = '#c6d7f5'; fit(d.date, 36, 800); x.fillText(d.date, m, Y + 198); x.fillStyle = d.bg; x.beginPath(); x.roundRect(m - w / 2, Y + 236, w, 84, 12); x.fill(); x.fillStyle = d.fg; fit(d.risk, 42, 900); x.fillText(d.risk, m, Y + 293); }); return c.toDataURL('image/png').split(',')[1]; }""", days)
    return Image.open(io.BytesIO(base64.b64decode(d))).convert('RGB')
def future(g):
    settle(g, 10); fr = []; last = None
    for i in range(40):
        im = snap(g, 1280); b = im.resize((64, 36)).tobytes()
        if b == last: break
        fr.append(im); last = b; click(g, '#tnext', 0.6)
    return {'futurecast': fr}
def view(id, v, w=8):
    def f(g): click(g, '[data-v="%s"]' % v, w); return {id: snap(g)}
    return f
def views(m, w=8):
    def f(g):
        o = {}
        for id, v in m.items():
            try: click(g, '[data-v="%s"]' % v, w); log('  ', id, status(g)[:120]); o[id] = snap(g)
            except Exception as e: log('   ', id, 'failed', repr(e)[:120])
        return o
    return f
def drought(g):
    click(g, '#dmload', 4); say = "(document.getElementById('dmstatus') || {}).textContent || ''"
    for _ in range(170):
        s = g.evaluate(say)
        if 'Getting' not in s: break
        g.wait_for_timeout(1000)
    log('  ', s[:160])
    if '✅' not in s: raise RuntimeError('no drought map')   # never publish an empty map
    return {'drought': snap(g)}
def climate(g):
    o = {}
    for id, p in (('climate610', 'd610'), ('climate814', 'd814'), ('climate30', 'd30'), ('climate90', 'd90')): pick(g, '#period', p, 1.5); pick(g, '#show', 'b', 1); click(g, '#cpcload', 7); log('  ', id, status(g)[:120]); o[id] = snap(g)
    return o
def almanac(g): click(g, '#cligo', 6); return {'almanac': snap(g)}
def looks(m):
    def f(g):
        settle(g, 10); o = {}
        for id, l in m.items(): pick(g, '#look', l, 1.5); o[id] = snap(g)
        return o
    return f
def life(g):
    o = {}; settle(g, 4)
    for id, k in (('carwash', 'carwash'), ('fishing', 'fishing')):
        pick(g, '#kind', k, 1.5); click(g, '#cwgo', 3); say = "(document.getElementById('cwnote') || {}).textContent || ''"
        for _ in range(60):
            s = g.evaluate(say)
            if s and 'Getting' not in s: break
            g.wait_for_timeout(1000)
        log('  ', id, s[:120])
        if '✅' in s: g.wait_for_timeout(1200); o[id] = snap(g)   # never publish the sample numbers
    if not o: raise RuntimeError('no lifestyle forecast')
    return o
def corgi(g):
    settle(g, 6); s = status(g); log('   corgi', s[:120])
    if '✅' not in s: raise RuntimeError('no corgi forecast')
    return looks({'corgi': 'days', 'corgicare': 'care'})(g)
def polar(g):
    settle(g, 8); o = {}
    for id, v in (('vortex', 'vortex'), ('pattern', 'pattern'), ('ussnow', 'ussnow')):
        click(g, '[data-v="%s"]' % v, 9); s = status(g); log('  ', id, s[:120])
        if '⚠' not in s: o[id] = snap(g)
    if not o: raise RuntimeError('no polar data yet')
    return o
def plain(id): return lambda g: (settle(g, 10), {id: snap(g)})[1]

LOOK = 3  # add one when the builders change how a graphic looks
JOBS = [  # name, builder file, #page, what to do, hours between updates
    ('natl', 'National Weather Map', '', natl, 3), ('severe', 'Severe Weather Outlook', '', severe, 1.4), ('future', 'Futurecast Map', '', future, 2.9),
    ('space', 'Sky Weather', '', views({'aurora': 'aurora', 'tonight': 'tonight', 'moon': 'moon', 'planets': 'planets'}), 3), ('dm', 'Drought Monitor', '', drought, 3), ('climate', 'Climate Outlook', '', climate, 12),
    ('stats', 'Weather History', '', views({'stats': 'stats', 'statdays': 'days', 'stattrend': 'trend', 'statmap': 'statmap', 'records': 'records', 'history': 'today'}, 10), 6), ('almanac', 'Daily Almanac', '', almanac, 6),
    ('fire', 'Fire Weather Outlook', '', looks({'fire': 'map', 'fireweek': 'table'}), 3), ('golf', 'Golf Forecast', '', looks({'golf': 'cards', 'golfweek': 'week'}), 3), ('polar', 'Polar Vortex and Pattern', '', polar, 6),
    ('corgi', 'Corgi Cast Forecast', '', corgi, 3), ('life', 'Lifestyle Forecast', '', life, 3)]

def ff():
    import shutil
    if shutil.which('ffmpeg'): return 'ffmpeg'
    import imageio_ffmpeg; return imageio_ffmpeg.get_ffmpeg_exe()

def save(id, im):
    os.makedirs(OUT, exist_ok=True)
    if not isinstance(im, list): im.save(os.path.join(OUT, id + '.jpg'), quality=86, optimize=True, progressive=True); return {'file': id + '.jpg'}
    if len(im) < 4: raise RuntimeError('only %d frames' % len(im))
    with tempfile.TemporaryDirectory() as t:
        seq = im + [im[-1]] * 3
        for i, f in enumerate(seq): f.save(os.path.join(t, '%03d.jpg' % i), quality=93)
        subprocess.run([ff(), '-y', '-loglevel', 'error', '-framerate', '2', '-i', os.path.join(t, '%03d.jpg'), '-vf', 'format=yuv420p', '-r', '30', '-c:v', 'libx264', '-preset', 'slow', '-crf', '24', '-movflags', '+faststart', os.path.join(OUT, id + '.mp4')], check=True)
    im[0].save(os.path.join(OUT, id + '.jpg'), quality=86, optimize=True, progressive=True); return {'file': id + '.mp4', 'poster': id + '.jpg', 'n': len(im)}

def main():
    now = dt.datetime.now(dt.timezone.utc); lp = os.path.join(OUT, 'latest.json'); man = {'items': {}, 'ran': {}}; did = False
    try: man = json.load(open(lp))
    except Exception: pass
    if man.get('look') != LOOK: man['ran'] = {}; man['look'] = LOOK   # the look changed: make every graphic again
    todo = [j for j in JOBS if (j[0] in ONLY if ONLY else now.timestamp() - man['ran'].get(j[0], 0) > j[4] * 3600)]
    if todo:
        with sync_playwright() as p:
            b = p.chromium.launch(args=['--allow-file-access-from-files'])
            for name, file, page, do, _ in todo:
                t0 = time.time(); c = b.new_context(viewport={'width': 1400, 'height': 1000}, timezone_id='America/Chicago', locale='en-US'); g = c.new_page(); g.on('dialog', lambda d: d.accept())
                try:
                    g.goto('file://' + urllib.parse.quote(os.path.join(HERE, 'builders', file + ' Builder.html')) + page, wait_until='load', timeout=60000); settle(g, 4); got = do(g)
                    for id, im in got.items(): man['items'][id] = dict(save(id, im), at=dt.datetime.now(dt.timezone.utc).strftime('%Y-%m-%dT%H:%M:%SZ')); did = True
                    man['ran'][name] = now.timestamp(); log(name, 'ok', len(got), 'in', round(time.time() - t0), 's |', status(g)[:140])
                except Exception as e: log(name, 'FAILED', repr(e)[:300], '|', status(g)[:140])
                c.close()
            b.close()
    if did: json.dump(man, open(lp, 'w'), separators=(',', ':'))
    else: os.makedirs(ROOT, exist_ok=True); open(os.path.join(ROOT, 'SKIP'), 'w').close()
if __name__ == '__main__':
    try: main()
    finally: os.makedirs(ROOT, exist_ok=True); open(os.path.join(ROOT, 'log.txt'), 'w').write('\n'.join(LOG) + '\n')
