"""Polar vortex and long range pattern maps for the First Warn Polar Vortex and Pattern Builder.
Temperatures high above the North Pole (10, 30 and 50 mb) and the ensemble average about a mile up (850 mb),
each with its difference from the 1991-2020 normal (NOAA PSL, NCEP/NCAR Reanalysis monthly means). Writes
  polar/latest.json                          runs, hours, grids and the 10 mb wind circling the pole at 60 N
  polar/<model>/<run>_<level>_<hour>.gz      zipped signed bytes: the difference from normal, then the temperature, rows from the pole south
  polar/ussnow.json                          snow since July 1 and the normal to date at every U.S. station that has both (once a day)
Usage: python3 polar.py OUTDIR"""
import datetime as dt, gzip, json, os, sys, urllib.parse, urllib.request
from concurrent.futures import ThreadPoolExecutor
import numpy as np
import pygrib
import modellab as ml

OUT = os.path.join(sys.argv[1] if len(sys.argv) > 1 else 'out', 'polar')
VER = 2
ASCALE = 0.5                                  # degrees C in one step of "a"; "t" is whole degrees C plus 50
RES = {'10': 2.0, '30': 2.0, '50': 2.0, '850': 1.5}
C = np.load(os.path.join(os.path.dirname(os.path.abspath(__file__)), 'polar_climo.npz')); CL = {str(l): C['t'][i] / 10.0 for i, l in enumerate(C['levels'])}

def axes(lv): r = RES[lv]; return 90 - np.arange(int(round(90 / r)) + 1) * r, np.arange(int(round(360 / r))) * r

def bilin(v, la, lo, lat, lon):
    fy = (lat - la[0]) / (la[1] - la[0]); fx = ((lon - lo[0]) % 360) / (lo[1] - lo[0]); j = np.clip(np.floor(fy).astype(int), 0, len(la) - 2); i = np.floor(fx).astype(int) % len(lo); k = (i + 1) % len(lo)
    y = (fy - j)[:, None]; x = (fx - np.floor(fx))[None, :]
    return (v[j][:, i] * (1 - x) + v[j][:, k] * x) * (1 - y) + (v[j + 1][:, i] * (1 - x) + v[j + 1][:, k] * x) * y

def normal(lv, t):
    """monthly normals moved smoothly from the middle of one month to the middle of the next"""
    m = t.month - 1; mid = lambda y, k: dt.datetime(y + k // 12, k % 12 + 1, 15, 12, tzinfo=dt.timezone.utc)
    a = m if t >= mid(t.year, m) else m - 1; A, B = mid(t.year, a), mid(t.year, a + 1); w = (t - A) / (B - A)
    v = CL[lv][a % 12] * (1 - w) + CL[lv][(a + 1) % 12] * w; lat, lon = axes(lv)
    return bilin(v, 90 - np.arange(37) * 2.5, np.arange(144) * 2.5, lat, lon)

def grib(b):
    g = pygrib.fromstring(b); v = np.ma.filled(g.values.astype('float32'), np.nan); la, lo = g.latlons(); return v, la[:, 0], lo[0]

b8 = lambda q: np.clip(np.round(q), -127, 127).astype('int8').tobytes()

def noaa(url, run, fh):
    lines = ml.parse_idx(ml.get(url(run, fh, True), text=True) or ''); got = {}
    for lv in ('10', '30', '50', '850'):
        h = ml.find_plain(lines, ':TMP:%s mb:' % lv)
        if h: got['t', lv] = h
    h = ml.find_plain(lines, ':UGRD:10 mb:')
    if h: got['u', '10'] = h
    return url(run, fh), got

EB = ml.ECMWF.B
def euro(path):
    def f(run, fh):
        b = '%s/%s/%sz/%s/0p25/oper/%s0000-%dh-oper-fc.' % (EB, run.strftime('%Y%m%d'), run.strftime('%H'), path, run.strftime('%Y%m%d%H'), fh)
        return b + 'grib2', rows(b + 'index', lambda j: True)
    return f
def euro_mean(path):
    def f(run, fh):
        b = '%s/%s/%sz/%s/0p25/enfo/%s0000-%dh-enfo-ep.' % (EB, run.strftime('%Y%m%d'), run.strftime('%H'), path, run.strftime('%Y%m%d%H'), 240 if fh <= 240 else 360)
        return b + 'grib2', rows(b + 'index', lambda j: j.get('type') == 'em' and str(j.get('step')) == str(fh))
    return f
IDX = {}
def rows(url, ok):
    if url not in IDX: IDX[url] = [json.loads(l) for l in (ml.get(url, text=True) or '').splitlines() if l.startswith('{')]
    return {(j['param'], str(j['levelist'])): (j['_offset'], j['_offset'] + j['_length'] - 1) for j in IDX[url] if j.get('levtype') == 'pl' and j.get('param') in ('t', 'u') and ok(j)}

GFS, GEFS = ml.GFS(), ml.GEFS(); H12 = list(range(0, 361, 12)); D1 = list(range(0, 361, 24))
SRC = [  # key, name, where, levels, hours, hours between runs, last hour that must be there, the 10 mb wind too
    ('aifs', 'ECMWF AIFS', euro('aifs-single'), ('10', '50'), H12, 12, True), ('gfs', 'GFS', lambda r, f: noaa(GFS.url, r, f), ('10', '30', '50'), H12 + [372, 384], 6, True),
    ('ecmwf', 'ECMWF', euro('ifs'), ('10', '50'), H12, 12, True), ('gefs', 'GEFS average', lambda r, f: noaa(GEFS.url, r, f), ('10', '50'), H12 + [372, 384], 6, True),
    ('aifsens', 'ECMWF AIFS ensemble', euro_mean('aifs-ens'), ('850',), D1, 12, False), ('ecens', 'ECMWF ensemble', euro_mean('ifs'), ('850',), D1, 12, False), ('gefsens', 'GEFS ensemble', lambda r, f: noaa(GEFS.url, r, f), ('850',), D1 + [384], 6, False)]

def hour(key, loc, levels, run, fh, rid, wind):
    url, got = loc(run, fh); done = []; u60 = None; d = os.path.join(OUT, key); os.makedirs(d, exist_ok=True)
    for lv in levels:
        r = got.get(('t', lv)); b = r and ml.get(url, r)
        if not b: continue
        v, la, lo = grib(b); lat, lon = axes(lv); t = bilin(v, la, lo, lat, lon) - 273.15; a = t - normal(lv, run + dt.timedelta(hours=fh))
        if not np.isfinite(t).all(): continue
        with open(os.path.join(d, '%s_%s_%03d.gz' % (rid, lv, fh)), 'wb') as fp: fp.write(gzip.compress(b8(a / ASCALE) + b8(t + 50), 9, mtime=0))
        done.append(lv)
    if wind and got.get(('u', '10')):
        b = ml.get(url, got['u', '10'])
        if b: v, la, lo = grib(b); u60 = round(float(np.nanmean(v[int(np.abs(la - 60).argmin())])), 1)
    return done, u60

def newest(loc, levels, hours, step, now):
    for back in range(4, 44):
        run = now - dt.timedelta(hours=back)
        if run.hour % step == 0 and all(('t', l) in loc(run, hours[-1])[1] for l in levels): return run
    return None

def ussnow(now):
    """snow since July 1 against normal, from the ACIS climate records. Yesterday's reports are mostly in by late morning."""
    day = ((now - dt.timedelta(hours=16)).date() - dt.timedelta(days=1)).isoformat(); fn = os.path.join(OUT, 'ussnow.json')
    try:
        if json.load(open(fn))['day'] == day: return False
    except Exception: pass
    e = {'name': 'snow', 'interval': 'dly', 'duration': 'std', 'season_start': '07-01', 'reduce': 'sum', 'maxmissing': 10}
    q = {'bbox': '-125,24,-66.5,49.5', 'date': day, 'meta': ['name', 'll', 'sids', 'state'], 'elems': [e, dict(e, normal='1')]}
    with urllib.request.urlopen('https://data.rcc-acis.org/MultiStnData?params=' + urllib.parse.quote(json.dumps(q)), timeout=400) as r: data = json.load(r)['data']
    num = lambda s: 0.0 if s.strip().upper() == 'T' else float(s); rows = []
    for d in data:
        try: a, n = num(d['data'][0]), num(d['data'][1])
        except ValueError: continue
        ids = [s.split(' ')[0] for s in d['meta']['sids'] if s.endswith(' 3')]
        rows.append([d['meta']['name'], d['meta'].get('state', ''), round(d['meta']['ll'][1], 2), round(d['meta']['ll'][0], 2), a, n, ids[0] if ids else ''])
    ml.log('polar', 'ussnow', day, len(rows), 'stations')
    if len(rows) < 500: return False
    os.makedirs(OUT, exist_ok=True); json.dump({'day': day, 'rows': rows}, open(fn, 'w'), separators=(',', ':')); return True

def save(man, lp, now):
    man['made'] = now.strftime('%Y-%m-%dT%H:%M:%SZ'); os.makedirs(OUT, exist_ok=True)
    with open(lp + '.tmp', 'w') as fp: json.dump(man, fp, separators=(',', ':'))
    os.replace(lp + '.tmp', lp)

def main():
    now = dt.datetime.now(dt.timezone.utc).replace(minute=0, second=0, microsecond=0); lp = os.path.join(OUT, 'latest.json'); old = {}; changed = False
    try:
        old = json.load(open(lp)); old = old if old.get('ver') == VER else {}
    except Exception: pass
    man = {'ver': VER, 'res': RES, 'ascale': ASCALE, 'models': dict(old.get('models', {}))}
    try: changed = ussnow(now) or changed
    except Exception as e: ml.log('polar', 'ussnow', 'failed', repr(e)[:200])
    for key, name, loc, levels, hours, step, wind in SRC:
        try:
            run = newest(loc, levels, hours, step, now)
            if run is None: ml.log('polar', key, 'no run found'); continue
            rid = run.strftime('%Y%m%d%H'); have = man['models'].get(key, {}); have = have if have.get('run') == rid else {}
            got = {l: set(have.get('hours', {}).get(l, [])) for l in levels}; u60 = dict(have.get('u60', {})); need = [h for h in hours if any(h not in got[l] for l in levels)]
            if not need: continue
            with ThreadPoolExecutor(4) as ex: res = list(ex.map(lambda h: hour(key, loc, levels, run, h, rid, wind), need))
            for h, (done, u) in zip(need, res):
                for l in done: got[l].add(h)
                if u is not None: u60[str(h)] = u
            n = min(len(got[l]) for l in levels); ml.log('polar', key, rid, n, 'of', len(hours), 'hours')
            if n < len(hours) * 0.7: continue
            man['models'][key] = {'name': name, 'run': rid, 'hours': {l: sorted(got[l]) for l in levels}, **({'u60': u60} if wind else {})}; changed = True; save(man, lp, now); d = os.path.join(OUT, key)
            for f in os.listdir(d):
                if not f.startswith(rid + '_'): os.remove(os.path.join(d, f))
        except Exception as e: ml.log('polar', key, 'failed', repr(e)[:200])
    if man['models']: save(man, lp, now)
    if not changed: open(os.path.join(os.path.dirname(OUT) or '.', 'SKIP'), 'w').close()
if __name__ == '__main__':
    try: main()
    finally:
        os.makedirs(os.path.dirname(OUT) or '.', exist_ok=True); open(os.path.join(os.path.dirname(OUT) or '.', 'log.txt'), 'w').write('\n'.join(ml.LOG) + '\n')
