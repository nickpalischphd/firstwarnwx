"""Upper-level winds for the First Warn Upper Level Winds Builder.
For the newest GFS and ECMWF runs it takes the wind and height of the 250, 300 and 500 mb levels and writes
  upper/latest.json                          runs, hours, grid and the highs and lows found on each map
  upper/<model>/<level>/<run>_<hour>.json    wind on a half-degree grid: base64 of signed bytes, all u then all v
Usage: python3 upper.py OUTDIR"""
import base64, datetime as dt, gzip, json, os, shutil, sys, time
from concurrent.futures import ThreadPoolExecutor
import numpy as np
import pygrib
import modellab as ml

OUT = os.path.join(sys.argv[1] if len(sys.argv) > 1 else 'out', 'upper')
W, E, S, N, RES = -180.0, -44.0, 10.0, 74.0, 0.5
NX, NY = int(round((E - W) / RES)) + 1, int(round((N - S) / RES)) + 1
SCALE = 0.8                                   # meters per second in one step
LEVELS = (250, 300, 500)
MORE = (200, 700, 850, 925)                    # newer heights: the same bytes, zipped and not base64, in <run>_<hour>.gz
ALL = LEVELS + MORE
HOURS = list(range(0, 169, 6))
VER = 1
STOP = time.time() + 15 * 60                  # the ECMWF server can be slow: stop there, publish what is done, and get the rest next time
lon = W + np.arange(NX) * RES; lat = N - np.arange(NY) * RES   # rows run north to south

def ranges(m, run, fh):
    """{(variable, level): byte range}"""
    txt = ml.get(m.url(run, fh, True), text=True)
    if not txt: return {}
    got = {}
    if m.key == 'gfs':
        lines = ml.parse_idx(txt)
        for v, g in (('u', 'UGRD'), ('v', 'VGRD'), ('z', 'HGT')):
            for p in ALL:
                hit = ml.find_plain(lines, ':%s:%d mb:' % (g, p))
                if hit: got[v, p] = hit
    else:
        for line in txt.splitlines():
            try: j = json.loads(line)
            except ValueError: continue
            v = {'u': 'u', 'v': 'v', 'gh': 'z'}.get(j.get('param'))
            if v and j.get('levtype') == 'pl' and str(j.get('levelist')) in {str(p) for p in ALL}:
                got[v, int(j['levelist'])] = (j['_offset'], j['_offset'] + j['_length'] - 1)
    return got

def regrid(b):
    g = pygrib.fromstring(b); v = np.ma.filled(g.values.astype('float32'), np.nan); la, lo = g.latlons(); la, lo = la[:, 0], lo[0]
    fy = (lat - la[0]) / (la[1] - la[0]); fx = ((lon - lo[0]) % 360) / (lo[1] - lo[0])
    j0 = np.clip(np.floor(fy).astype(int), 0, len(la) - 2); i0 = np.floor(fx).astype(int) % len(lo); i1 = (i0 + 1) % len(lo)
    wy = (fy - j0)[:, None]; wx = (fx - np.floor(fx))[None, :]
    return (v[j0][:, i0] * (1 - wx) + v[j0][:, i1] * wx) * (1 - wy) + (v[j0 + 1][:, i0] * (1 - wx) + v[j0 + 1][:, i1] * wx) * wy

def centers(z):
    """Closed highs and lows: a center has to beat everything within 6 degrees and differ from the ring around it."""
    from scipy.ndimage import gaussian_filter, maximum_filter, minimum_filter
    s = gaussian_filter(z, 2); k = int(12 / RES) + 1; out = []
    for t, f, sign in (('L', minimum_filter, 1), ('H', maximum_filter, -1)):
        for j, i in zip(*np.where(s == f(s, size=k))):
            r = int(6 / RES)
            if not (r <= j < NY - r and r <= i < NX - r): continue
            a = np.linspace(0, 2 * np.pi, 24, endpoint=False)
            ring = s[(j + r * np.sin(a)).round().astype(int), (i + r * np.cos(a)).round().astype(int)]
            depth = float(((ring - s[j, i]) * sign).min())
            if depth >= (15 if t == 'L' else 8): out.append([round(float(lon[i]), 1), round(float(lat[j]), 1), t, round(depth)])
    return sorted(out, key=lambda c: -c[3])[:12]

def hour(m, run, fh, rid):
    if time.time() > STOP: return None
    got = ranges(m, run, fh)
    if any((v, p) not in got for v in 'uvz' for p in ALL): return None
    # neighbouring messages are fetched one by one: they are small and sit far apart in the file
    data = {k: ml.get(m.url(run, fh), r) for k, r in got.items()}
    if not all(data.values()): return None
    f = {k: regrid(b) for k, b in data.items()}; hl = {}
    for p in ALL:
        uv = np.concatenate([f['u', p].ravel(), f['v', p].ravel()])
        q = np.clip(np.round(np.nan_to_num(uv) / SCALE), -127, 127).astype('int8')
        d = os.path.join(OUT, m.key, str(p)); os.makedirs(d, exist_ok=True)
        if p in LEVELS:
            with open(os.path.join(d, '%s_%03d.json' % (rid, fh)), 'w') as fp: json.dump({'d': base64.b64encode(q.tobytes()).decode()}, fp)
        else:
            with open(os.path.join(d, '%s_%03d.gz' % (rid, fh)), 'wb') as fp: fp.write(gzip.compress(q.tobytes(), 9, mtime=0))
        hl[str(p)] = centers(f['z', p])
    return hl

def newest(m, now):
    for back in range(3, 36):
        run = now - dt.timedelta(hours=back)
        if run.hour % (6 if m.key == 'gfs' else 12) == 0 and ml.get(m.url(run, HOURS[-1], True), text=True): return run
    return None

def save(man, lp, now):
    man['made'] = now.strftime('%Y-%m-%dT%H:%M:%SZ'); os.makedirs(OUT, exist_ok=True)
    with open(lp + '.tmp', 'w') as fp: json.dump(man, fp, separators=(',', ':'))
    os.replace(lp + '.tmp', lp)

def main():
    now = dt.datetime.now(dt.timezone.utc).replace(minute=0, second=0, microsecond=0)
    lp = os.path.join(OUT, 'latest.json'); old = {}
    try:
        old = json.load(open(lp))
        if old.get('ver') != VER: old = {}
    except Exception: pass
    man = {'ver': VER, 'grid': {'w': W, 'n': N, 'res': RES, 'nx': NX, 'ny': NY, 'scale': SCALE}, 'levels': list(ALL), 'zipped': list(MORE), 'models': dict(old.get('models', {}))}; changed = False
    for m, name in ((ml.GFS(), 'GFS'), (ml.ECMWF(), 'ECMWF')):
        run = newest(m, now)
        if run is None: ml.log('upper', m.key, 'no run found'); continue
        rid = run.strftime('%Y%m%d%H')
        have = man['models'].get(m.key, {}); have = have if have.get('run') == rid and have.get('lv') == list(ALL) else {}
        got = {int(h): v for h, v in have.get('hl', {}).items()}; need = [h for h in HOURS if h not in got]   # an hour that failed last time is tried again
        if not need: continue
        with ThreadPoolExecutor(4 if m.key == 'gfs' else 2) as ex: res = list(ex.map(lambda h: hour(m, run, h, rid), need))
        fresh = {h: r for h, r in zip(need, res) if r}; got.update(fresh); hrs = sorted(got)
        if not fresh: ml.log('upper', m.key, rid, 'nothing new'); continue
        ml.log('upper', m.key, rid, len(hrs), 'of', len(HOURS), 'hours')
        if len(hrs) < 8: continue
        man['models'][m.key] = {'name': name, 'run': rid, 'lv': list(ALL), 'hours': hrs, 'hl': {str(h): got[h] for h in hrs}}; changed = True; save(man, lp, now)
        for p in ALL:
            d = os.path.join(OUT, m.key, str(p))
            for f in os.listdir(d):
                if not f.startswith(rid + '_'): os.remove(os.path.join(d, f))
    if man['models']: save(man, lp, now)
    if not changed: open(os.path.join(os.path.dirname(OUT) or '.', 'SKIP'), 'w').close()
if __name__ == '__main__':
    try: main()
    finally:
        os.makedirs(os.path.dirname(OUT) or '.', exist_ok=True); open(os.path.join(os.path.dirname(OUT) or '.', 'log.txt'), 'w').write('\n'.join(ml.LOG) + '\n')
