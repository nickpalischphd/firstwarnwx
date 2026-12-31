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
    click(g, '#pullall', 12); o = {}
    for n in '123': pick(g, '#day', n, 3); o['map' + n] = snap(g)
    return o
def severe(g):
    o = {}
    for n in '1234567': click(g, '[data-spc="%s"]' % n, 6); log('   severe', n, status(g)[:120]); o['spc' + n] = snap(g)
    return o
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
def drought(g): click(g, '#dmload', 8); return {'drought': snap(g)}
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
def plain(id): return lambda g: (settle(g, 10), {id: snap(g)})[1]

JOBS = [  # name, builder file, #page, what to do, hours between updates
    ('natl', 'National Weather Map', '', natl, 3), ('severe', 'Severe Weather Outlook', '', severe, 1.4), ('future', 'Futurecast Map', '', future, 2.9),
    ('space', 'Sky Weather', '', views({'aurora': 'aurora', 'tonight': 'tonight', 'moon': 'moon', 'planets': 'planets'}), 3), ('drought', 'Drought Monitor', '', drought, 12), ('climate', 'Climate Outlook', '', climate, 12),
    ('stats', 'Weather History', '', views({'stats': 'stats', 'statdays': 'days', 'stattrend': 'trend', 'records': 'records', 'history': 'today'}, 10), 6), ('almanac', 'Daily Almanac', '', almanac, 6),
    ('fire', 'Fire Weather Outlook', '', looks({'fire': 'map', 'fireweek': 'table'}), 3), ('golf', 'Golf Forecast', '', looks({'golf': 'cards', 'golfweek': 'week'}), 3)]

def save(id, im):
    os.makedirs(OUT, exist_ok=True)
    if not isinstance(im, list): im.save(os.path.join(OUT, id + '.jpg'), quality=86, optimize=True, progressive=True); return {'file': id + '.jpg'}
    if len(im) < 4: raise RuntimeError('only %d frames' % len(im))
    with tempfile.TemporaryDirectory() as t:
        seq = im + [im[-1]] * 3
        for i, f in enumerate(seq): f.save(os.path.join(t, '%03d.jpg' % i), quality=93)
        subprocess.run(['ffmpeg', '-y', '-loglevel', 'error', '-framerate', '2', '-i', os.path.join(t, '%03d.jpg'), '-vf', 'format=yuv420p', '-r', '30', '-c:v', 'libx264', '-preset', 'slow', '-crf', '24', '-movflags', '+faststart', os.path.join(OUT, id + '.mp4')], check=True)
    im[0].save(os.path.join(OUT, id + '.jpg'), quality=86, optimize=True, progressive=True); return {'file': id + '.mp4', 'poster': id + '.jpg', 'n': len(im)}

def main():
    now = dt.datetime.now(dt.timezone.utc); lp = os.path.join(OUT, 'latest.json'); man = {'items': {}, 'ran': {}}; did = False
    try: man = json.load(open(lp))
    except Exception: pass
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
