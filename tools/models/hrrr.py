"""First Warn Model Lab: HRRR frame maker.

Finds the newest complete HRRR run on NOAA's public AWS copy, pulls only the
fields we draw (byte ranges from the .idx files), and writes one paletted PNG
per field and forecast hour on the HRRR's own Lambert grid. The web viewer
draws the map, borders and labels itself, so these images hold data only.
"""
import datetime as dt, io, json, os, sys, time, urllib.request, urllib.error
from concurrent.futures import ThreadPoolExecutor
import numpy as np
from PIL import Image
import pygrib

BUCKET = 'https://noaa-hrrr-bdp-pds.s3.amazonaws.com'
OUT = sys.argv[1] if len(sys.argv) > 1 else 'out'
LOG = []
def log(*a):
    s = ' '.join(str(x) for x in a); print(s, flush=True); LOG.append(s)

def hexrgb(h): h = h.lstrip('#'); return tuple(int(h[i:i + 2], 16) for i in (0, 2, 4))
def ramp(stops, n):
    """n colors spread along a list of hex stops."""
    st = [hexrgb(c) for c in stops]; out = []
    for i in range(n):
        t = i / max(1, n - 1) * (len(st) - 1); k = min(int(t), len(st) - 2); f = t - k
        out.append('#%02x%02x%02x' % tuple(round(st[k][j] + (st[k + 1][j] - st[k][j]) * f) for j in range(3)))
    return out

# Each field: how to find it in the .idx, how to convert units, and the bins
# (values at or above edge[i] and below edge[i+1] get colour i). Below the first
# edge is see-through when 'clear' is set.
def F(**k): return k
T_EDGES = list(range(-30, 112, 2))
D_EDGES = list(range(-20, 82, 2))
FIELDS = {
    'refc': F(name='Simulated radar', unit='dBZ', match=':REFC:entire atmosphere:', conv=lambda v: v, clear=True,
              edges=[10, 15, 20, 25, 30, 35, 40, 45, 50, 55, 60, 65, 70],
              colors=['#9be3a5', '#4fc46a', '#1e9a3f', '#0f6e2c', '#f2e14a', '#f2b53a', '#ef7d22', '#e2401f', '#b8162a', '#d23ca8', '#9b30c8', '#e9d8ff', '#ffffff']),
    't2m': F(name='Temperature', unit='°F', match=':TMP:2 m above ground:', conv=lambda k: (k - 273.15) * 9 / 5 + 32, clear=False,
             edges=T_EDGES, colors=ramp(['#f2d7ff', '#9b5fd1', '#3a3fb8', '#2f86e0', '#62d0f0', '#c9f2ff', '#5fcf8a', '#2e9c4a', '#e8e15a', '#f6a53a', '#e8502a', '#a3172b', '#5c0a1e'], len(T_EDGES))),
    'dpt': F(name='Dew point', unit='°F', match=':DPT:2 m above ground:', conv=lambda k: (k - 273.15) * 9 / 5 + 32, clear=False,
             edges=D_EDGES, colors=ramp(['#5a3a1c', '#8a6236', '#c49a63', '#e6d3a5', '#d9efc4', '#7fd08a', '#2e9c4a', '#1b7f6e', '#1f6fb8', '#3a3fb8', '#7a2fb8'], len(D_EDGES))),
    'gust': F(name='Wind gusts', unit='mph', match=':GUST:surface:', conv=lambda v: v * 2.23694, clear=True,
              edges=[10, 15, 20, 25, 30, 35, 40, 45, 50, 60, 70, 80],
              colors=['#cfe8ff', '#9fd0ff', '#62b0f5', '#2f86e0', '#5fcf8a', '#e8e15a', '#f6a53a', '#e8502a', '#b8162a', '#d23ca8', '#8a2bb8', '#ffffff']),
    'cape': F(name='Instability (CAPE)', unit='J/kg', match=':CAPE:surface:', conv=lambda v: v, clear=True,
              edges=[100, 250, 500, 1000, 1500, 2000, 2500, 3000, 4000, 5000],
              colors=['#d9efc4', '#9fdc8a', '#e8e15a', '#f6c13a', '#f6a53a', '#e8502a', '#c41e3a', '#d23ca8', '#9b30c8', '#ffffff']),
    'uh': F(name='Rotating storms (updraft helicity)', unit='m²/s²', match=':MXUPHL:5000-2000 m above ground:', conv=lambda v: v, clear=True, first=1,
            edges=[25, 50, 75, 100, 150, 200, 300],
            colors=['#e8e15a', '#f6a53a', '#e8502a', '#c41e3a', '#d23ca8', '#9b30c8', '#ffffff']),
    'apcp': F(name='Total precipitation', unit='in', accum='APCP', conv=lambda v: v / 25.4, clear=True, first=1,
              edges=[0.01, 0.05, 0.1, 0.25, 0.5, 0.75, 1, 1.5, 2, 3, 4, 6],
              colors=['#cdeccd', '#8fd68f', '#3fae4f', '#1e7f3a', '#62b0f5', '#2f6fd0', '#2a3fa8', '#9b5fd1', '#d23ca8', '#e8502a', '#f6a53a', '#ffe27a']),
    'snow': F(name='Total snowfall', unit='in', accum='ASNOW', conv=lambda v: v * 39.3701, clear=True, first=1,
              edges=[0.1, 0.5, 1, 2, 3, 4, 6, 8, 12, 18, 24],
              colors=['#e3f1ff', '#bcdcff', '#8fc3f7', '#5aa0ec', '#2f6fd0', '#2a3fa8', '#6b3fb8', '#9b30c8', '#d23ca8', '#f29ad8', '#ffffff']),
}

def get(url, rng=None, tries=4):
    for k in range(tries):
        try:
            req = urllib.request.Request(url, headers={'User-Agent': 'FirstWarnWeather-ModelLab (firstwarnwx.com)'})
            if rng: req.add_header('Range', 'bytes=%d-%s' % (rng[0], '' if rng[1] is None else rng[1]))
            with urllib.request.urlopen(req, timeout=60) as r: return r.read()
        except urllib.error.HTTPError as e:
            if e.code == 404: return None
            time.sleep(2 + 3 * k)
        except Exception:
            time.sleep(2 + 3 * k)
    return None

def path(run, fh, idx=False):
    return '%s/hrrr.%s/conus/hrrr.t%sz.wrfsfcf%02d.grib2%s' % (BUCKET, run.strftime('%Y%m%d'), run.strftime('%H'), fh, '.idx' if idx else '')

def available(run, last):
    return get(path(run, last, True)) is not None

def wanted_runs():
    """Newest 3 hourly runs with all 18 hours, plus the newest 00/06/12/18Z run with all 48 hours."""
    now = dt.datetime.now(dt.timezone.utc).replace(minute=0, second=0, microsecond=0)
    hourly, ext = [], None
    for back in range(1, 10):
        run = now - dt.timedelta(hours=back)
        if len(hourly) < 3 and available(run, 18): hourly.append(run)
        if ext is None and run.hour % 6 == 0 and available(run, 48): ext = run
        if len(hourly) >= 3 and ext: break
    out = [(r, 18) for r in hourly]
    if ext: out.append((ext, 48))
    return out

def ranges(idx_text, fh):
    lines = [l.split(':') for l in idx_text.decode().strip().splitlines()]
    starts = [int(l[1]) for l in lines]
    def find(pred):
        for i, l in enumerate(lines):
            if pred(':' + ':'.join(l[3:])):
                return (starts[i], starts[i + 1] - 1 if i + 1 < len(lines) else None)
        return None
    out = {}
    for k, f in FIELDS.items():
        if fh < f.get('first', 0): continue
        if 'accum' in f:
            tags = [':%s:surface:0-%d hour acc' % (f['accum'], fh)] + ([':%s:surface:0-%d day acc' % (f['accum'], fh // 24)] if fh % 24 == 0 else [])
            out[k] = find(lambda s, tags=tags: any(s.startswith(t) for t in tags))
        else:
            out[k] = find(lambda s, m=f['match']: s.startswith(m))
    return {k: v for k, v in out.items() if v}

def to_png(vals, f, fn):
    v = f['conv'](np.ma.filled(vals.astype('float32'), np.nan))
    idx = np.digitize(v, f['edges']).astype('uint8')  # 0 = below first edge, i = bin i-1
    if not f['clear']: idx[idx == 0] = 1  # never see-through: lowest bin
    idx[np.isnan(v)] = 0
    img = Image.fromarray(np.flipud(idx), 'P')  # row 0 = north
    pal = [0, 0, 0] + [c for h in f['colors'] for c in hexrgb(h)]
    img.putpalette(pal + [0] * (768 - len(pal)))
    img.save(fn, optimize=False, transparency=0, compress_level=6)

def make_run(run, last, base):
    grid = {}; hours = list(range(0, last + 1))
    for k in FIELDS: os.makedirs(os.path.join(base, k), exist_ok=True)
    def do_hour(fh):
        it = get(path(run, fh, True))
        if not it: return fh, []
        made = []
        for k, rg in ranges(it, fh).items():
            data = get(path(run, fh), rg)
            if not data: log('missing', k, fh); continue
            g = pygrib.fromstring(data)
            if not grid:
                la, lo = g.latlons()
                def key(n, d):
                    try: return float(g[n])
                    except Exception: return d
                lov = key('LoVInDegrees', 262.5)
                grid.update({'nx': int(key('Nx', la.shape[1])), 'ny': int(key('Ny', la.shape[0])), 'dx': key('DxInMetres', 3000.0), 'lat0': float(la[0, 0]), 'lon0': float(((lo[0, 0] + 180) % 360) - 180),
                             'lov': lov - 360 if lov > 180 else lov, 'latin': key('Latin1InDegrees', 38.5), 'radius': 6371229})
            to_png(g.values, FIELDS[k], os.path.join(base, k, '%02d.png' % fh)); made.append(k)
        return fh, made
    with ThreadPoolExecutor(8) as ex: res = dict(ex.map(do_hour, hours))
    return grid, {k: [fh for fh in hours if k in res.get(fh, [])] for k in FIELDS}

def main():
    import shutil
    t0 = time.time(); root = os.path.join(OUT, 'hrrr'); os.makedirs(os.path.join(root, 'runs'), exist_ok=True)
    try: old = json.load(open(os.path.join(root, 'latest.json')))
    except Exception: old = {}
    have = {r['id']: r for r in old.get('runs', [])}
    want = wanted_runs()
    if not want: log('No complete HRRR run found'); return 1
    runs, grid, changed = [], old.get('grid'), False
    for run, last in want:
        rid = run.strftime('%Y%m%d%H') + ('x' if last == 48 else '')
        if rid in have and os.path.isdir(os.path.join(root, 'runs', rid)): runs.append(have[rid]); continue
        log('Making', rid); g, hrs = make_run(run, last, os.path.join(root, 'runs', rid)); changed = True
        if g: grid = g
        runs.append({'id': rid, 'run': run.strftime('%Y-%m-%dT%H:00:00Z'), 'last': last, 'hours': hrs})
    keep = {r['id'] for r in runs}
    for d in os.listdir(os.path.join(root, 'runs')):
        if d not in keep: shutil.rmtree(os.path.join(root, 'runs', d)); changed = True
    for d in os.listdir(root):
        if d in FIELDS: shutil.rmtree(os.path.join(root, d)); changed = True  # first test layout
    if not changed: open(os.path.join(root, 'SKIP'), 'w').close(); log('Nothing new'); return 0
    runs.sort(key=lambda r: (r['run'], r['last']), reverse=True)
    meta = {'model': 'HRRR', 'made': dt.datetime.now(dt.timezone.utc).strftime('%Y-%m-%dT%H:%M:%SZ'), 'grid': grid, 'runs': runs,
            'fields': {k: {'name': f['name'], 'unit': f['unit'], 'edges': f['edges'], 'colors': f['colors'], 'clear': f['clear']} for k, f in FIELDS.items()}}
    with open(os.path.join(root, 'latest.json'), 'w') as fp: json.dump(meta, fp, separators=(',', ':'))
    log('Done in %.0fs' % (time.time() - t0), [r['id'] for r in runs])
    return 0

if __name__ == '__main__':
    rc = 1
    try: rc = main()
    finally:
        os.makedirs(os.path.join(OUT, 'hrrr'), exist_ok=True)
        with open(os.path.join(OUT, 'hrrr', 'log.txt'), 'w') as fp: fp.write('\n'.join(LOG) + '\n')
    sys.exit(rc)
