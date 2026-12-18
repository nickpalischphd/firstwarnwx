"""First Warn Model Lab: makes map frames for the HRRR and the NBM.

For each model it finds the newest complete runs on NOAA's public AWS copy,
pulls only the fields it draws (byte ranges from the .idx files), and writes one
paletted PNG per field and forecast hour on the model's own Lambert grid.
The web viewer and the templates draw the map, borders and labels themselves.
Usage: python3 modellab.py OUTDIR
"""
import datetime as dt, json, os, re, shutil, sys, time, urllib.request, urllib.error
from concurrent.futures import ThreadPoolExecutor
import numpy as np
from PIL import Image
import pygrib

OUT = sys.argv[1] if len(sys.argv) > 1 else 'out'
LOG = []
def log(*a):
    s = ' '.join(str(x) for x in a); print(s, flush=True); LOG.append(s)
def hexrgb(h): h = h.lstrip('#'); return tuple(int(h[i:i + 2], 16) for i in (0, 2, 4))
def ramp(stops, n):
    st = [hexrgb(c) for c in stops]; out = []
    for i in range(n):
        t = i / max(1, n - 1) * (len(st) - 1); k = min(int(t), len(st) - 2); f = t - k
        out.append('#%02x%02x%02x' % tuple(round(st[k][j] + (st[k + 1][j] - st[k][j]) * f) for j in range(3)))
    return out
def F(**k): return k
T_EDGES = list(range(-30, 112, 2))
D_EDGES = list(range(-20, 82, 2))
HRRR_FIELDS = {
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


NBM_FIELDS = {
    't2m': dict(HRRR_FIELDS['t2m'], match=':TMP:2 m above ground:'),
    'dpt': dict(HRRR_FIELDS['dpt'], match=':DPT:2 m above ground:'),
    'gust': dict(HRRR_FIELDS['gust'], match=':GUST:10 m above ground:'),
    'tcdc': F(name='Cloud cover', unit='%', match=':TCDC:surface:', conv=lambda v: v, clear=True,
              edges=[10, 20, 30, 40, 50, 60, 70, 80, 90], colors=ramp(['#4b6283', '#8a9bb3', '#c3ccd8', '#eef1f5', '#ffffff'], 9)),
    'cape': dict(HRRR_FIELDS['cape']),
    'refc': dict(HRRR_FIELDS['refc'], name='Simulated radar (hourly max)', match=':MAXREF:1000 m above ground:', first=1),
    'apcp': dict(HRRR_FIELDS['apcp'], name='Total precipitation', accum='APCP', sum=True),
    'snow': dict(HRRR_FIELDS['snow'], name='Total snowfall', accum='ASNOW', sum=True),
}

def get(url, rng=None, tries=4, text=False):
    for k in range(tries):
        try:
            req = urllib.request.Request(url, headers={'User-Agent': 'FirstWarnWeather-ModelLab (firstwarnwx.com)'})
            if rng: req.add_header('Range', 'bytes=%d-%s' % (rng[0], '' if rng[1] is None else rng[1]))
            with urllib.request.urlopen(req, timeout=90) as r: d = r.read(); return d.decode('utf-8', 'replace') if text else d
        except urllib.error.HTTPError as e:
            if e.code == 404: return None
            time.sleep(2 + 3 * k)
        except Exception:
            time.sleep(2 + 3 * k)
    return None

def parse_idx(txt):
    lines = [l.split(':') for l in txt.strip().splitlines() if l.count(':') >= 5]
    starts = [int(l[1]) for l in lines]
    out = []
    for i, l in enumerate(lines):
        rest = ':'.join(l[3:])
        out.append((':' + rest, starts[i], starts[i + 1] - 1 if i + 1 < len(lines) else None))
    return out
def plain(rest):  # deterministic lines only: nothing after the time range
    return rest.endswith(' fcst:') or rest.endswith(' anl:') or rest.endswith(':anl:')

def to_png(vals, f, fn, step=1):
    v = f['conv'](np.ma.filled(vals.astype('float32'), np.nan))
    if step > 1: v = v[::step, ::step]
    idx = np.digitize(v, f['edges']).astype('uint8')
    if not f['clear']: idx[idx == 0] = 1
    idx[np.isnan(v)] = 0
    img = Image.fromarray(np.flipud(idx), 'P')
    pal = [0, 0, 0] + [c for h in f['colors'] for c in hexrgb(h)]
    img.putpalette(pal + [0] * (768 - len(pal)))
    img.save(fn, optimize=False, transparency=0, compress_level=6)

def grid_of(g, step):
    la, lo = g.latlons()
    def key(n, d):
        try: return float(g[n])
        except Exception: return d
    lov = key('LoVInDegrees', 262.5); ny, nx = la.shape
    try: r = float(g['radius'])
    except Exception: r = 6371229.0
    return {'nx': int((nx + step - 1) // step), 'ny': int((ny + step - 1) // step), 'dx': key('DxInMetres', 3000.0) * step, 'lat0': float(la[0, 0]), 'lon0': float(((lo[0, 0] + 180) % 360) - 180),
            'lov': lov - 360 if lov > 180 else lov, 'latin': key('Latin1InDegrees', 38.5), 'radius': r}

# ---------------------------------------------------------------- models
class HRRR:
    key, name, fields, step = 'hrrr', 'HRRR', HRRR_FIELDS, 1
    res = '3 km · hourly'
    B = 'https://noaa-hrrr-bdp-pds.s3.amazonaws.com'
    def url(self, run, fh, idx=False):
        return '%s/hrrr.%s/conus/hrrr.t%sz.wrfsfcf%02d.grib2%s' % (self.B, run.strftime('%Y%m%d'), run.strftime('%H'), fh, '.idx' if idx else '')
    def wanted(self, now):
        """Newest 6 hourly runs (18 hours) plus the newest 00/06/12/18Z run with all 48 hours."""
        hourly, ext = [], None
        for back in range(1, 13):
            run = now - dt.timedelta(hours=back)
            if len(hourly) < 6 and get(self.url(run, 18, True), text=True): hourly.append(run)
            if ext is None and run.hour % 6 == 0 and get(self.url(run, 48, True), text=True): ext = run
            if len(hourly) >= 6 and ext: break
        out = [(r, list(range(0, 19)), r.strftime('%Y%m%d%H')) for r in hourly]
        if ext: out.append((ext, list(range(0, 49)), ext.strftime('%Y%m%d%H') + 'x'))
        return out

class NBM:
    key, name, fields, step = 'nbm', 'NBM', NBM_FIELDS, 2
    res = '5 km shown · hourly to 48 h, then every 6 h'
    B = 'https://noaa-nbm-grib2-pds.s3.amazonaws.com'
    def url(self, run, fh, idx=False):
        return '%s/blend.%s/%s/core/blend.t%sz.core.f%03d.co.grib2%s' % (self.B, run.strftime('%Y%m%d'), run.strftime('%H'), run.strftime('%H'), fh, '.idx' if idx else '')
    def wanted(self, now):
        """The two newest 01/07/13/19Z runs that reach a week out: hourly to 48 h, then every 6 h to 168 h."""
        out = []
        for back in range(1, 30):
            run = now - dt.timedelta(hours=back)
            if run.hour % 6 != 1 or not get(self.url(run, 168, True), text=True): continue
            # beyond 48 h the full set of fields comes every 6 h at 00/06/12/18Z; rain and snow come every hour
            out.append((run, list(range(1, 49)) + [h for h in range(49, 169) if (run.hour + h) % 6 == 0], run.strftime('%Y%m%d%H')))
            if len(out) >= 2: break
        return out

def make_run(M, run, hours, base):
    grid = {}; show = set(hours)
    if M.key == 'nbm': hours = list(range(1, max(hours) + 1))  # every hour, so rain and snow totals add up
    for k in M.fields: os.makedirs(os.path.join(base, k), exist_ok=True)
    def fetch(fh):
        it = get(M.url(run, fh, True), text=True)
        if not it: log(M.name, 'no idx for hour', fh); return fh, {}
        lines = parse_idx(it); got = {}
        for k, f in M.fields.items():
            if fh < f.get('first', 0): continue
            if fh not in show and not f.get('sum'): continue
            if 'accum' in f and f.get('sum'):
                cands = []
                for rest, a, b in lines:
                    m = re.match(r':%s:surface:(\d+)-(\d+) hour acc fcst:$' % f['accum'], rest)
                    if m and int(m.group(2)) == fh: cands.append((int(m.group(1)), (a, b)))
                if cands: got[k] = ('inc', cands)
                continue
            if 'accum' in f:
                tags = [':%s:surface:0-%d hour acc' % (f['accum'], fh)] + ([':%s:surface:0-%d day acc' % (f['accum'], fh // 24)] if fh % 24 == 0 else [])
                hit = next(((a, b) for rest, a, b in lines if any(rest.startswith(t) for t in tags)), None)
            else:
                hit = next(((a, b) for rest, a, b in lines if rest.startswith(f['match']) and plain(rest)), None)
            if hit: got[k] = ('one', hit)
        res = {}
        for k, (kind, v) in got.items():
            if kind == 'one':
                d = get(M.url(run, fh), v)
                if d: res[k] = d
            else:
                res[k] = []
                for a0, rg in v:
                    d = get(M.url(run, fh), rg)
                    if d: res[k].append((a0, d))
        return fh, res
    made = {k: [] for k in M.fields}; sums = {}
    with ThreadPoolExecutor(8) as ex:
        for fh, res in ex.map(fetch, hours):  # map keeps hour order, so running totals add up in order
            for k, data in res.items():
                f = M.fields[k]
                if isinstance(data, list):
                    cum = sums.setdefault(k, {0: None})  # running totals by hour; an a-b amount adds to the total at hour a
                    pick = max(((a0, d) for a0, d in data if a0 in cum), default=None, key=lambda x: x[0])
                    if pick is None: continue
                    g = pygrib.fromstring(pick[1]); v = np.ma.filled(g.values.astype('float32'), 0)
                    base0 = cum[pick[0]]; tot = v if base0 is None else base0 + v; cum[fh] = tot; vals = tot
                    for old in [h for h in cum if h and h < fh - 12]: del cum[old]
                else:
                    g = pygrib.fromstring(data); vals = g.values
                if not grid: grid.update(grid_of(g, M.step))
                if fh not in show: continue
                to_png(vals, f, os.path.join(base, k, '%02d.png' % fh), M.step); made[k].append(fh)
    return grid, made

def do_model(M, now):
    root = os.path.join(OUT, M.key); os.makedirs(os.path.join(root, 'runs'), exist_ok=True)
    try: old = json.load(open(os.path.join(root, 'latest.json')))
    except Exception: old = {}
    have = {r['id']: r for r in old.get('runs', [])}
    want = M.wanted(now)
    if not want: log(M.name, 'no complete run found'); return False
    runs, grid, changed = [], old.get('grid'), False
    for run, hours, rid in want:
        if rid in have and os.path.isdir(os.path.join(root, 'runs', rid)): runs.append(have[rid]); continue
        t0 = time.time(); log(M.name, 'making', rid, len(hours), 'hours')
        g, made = make_run(M, run, hours, os.path.join(root, 'runs', rid)); changed = True
        if g: grid = g
        runs.append({'id': rid, 'run': run.strftime('%Y-%m-%dT%H:00:00Z'), 'last': max(hours), 'hours': made, 'made': dt.datetime.now(dt.timezone.utc).strftime('%Y-%m-%dT%H:%M:%SZ')})
        log(M.name, rid, 'done in %.0fs' % (time.time() - t0))
    keep = {r['id'] for r in runs}
    for d in os.listdir(os.path.join(root, 'runs')):
        if d not in keep: shutil.rmtree(os.path.join(root, 'runs', d)); changed = True
    for d in os.listdir(root):
        if d in M.fields: shutil.rmtree(os.path.join(root, d)); changed = True  # very first test layout
    if not changed: return False
    runs.sort(key=lambda r: (r['run'], r['last']), reverse=True)
    meta = {'model': M.name, 'res': M.res, 'made': dt.datetime.now(dt.timezone.utc).strftime('%Y-%m-%dT%H:%M:%SZ'), 'grid': grid, 'runs': runs,
            'fields': {k: {'name': f['name'], 'unit': f['unit'], 'edges': f['edges'], 'colors': f['colors'], 'clear': f['clear']} for k, f in M.fields.items()}}
    with open(os.path.join(root, 'latest.json'), 'w') as fp: json.dump(meta, fp, separators=(',', ':'))
    return True

def main():
    now = dt.datetime.now(dt.timezone.utc).replace(minute=0, second=0, microsecond=0); changed = False
    for M in (HRRR(), NBM()):
        try: changed = do_model(M, now) or changed
        except Exception as e: log(M.name, 'failed:', repr(e))
    if not changed: open(os.path.join(OUT, 'SKIP'), 'w').close(); log('Nothing new')
    return 0

if __name__ == '__main__':
    rc = 1
    try: rc = main()
    finally:
        os.makedirs(OUT, exist_ok=True)
        with open(os.path.join(OUT, 'log.txt'), 'w') as fp: fp.write('\n'.join(LOG) + '\n')
    sys.exit(rc)
