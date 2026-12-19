"""First Warn Model Lab: makes map frames, overlays and city data for several models.

For each model it finds the newest complete runs on NOAA's (and ECMWF's) public
AWS copies, pulls only what it draws (byte ranges from the index files) and writes:
  runs/<id>/<field>/<hour>.png   one paletted image per field and hour
  runs/<id>/ov/<hour>.json       pressure lines and wind barbs
  runs/<id>/pts.json             hour-by-hour values for every city in points.json
Native Lambert models keep their own grid; global models are resampled to a
12 km Lambert grid that lines up with the HRRR.
Usage: python3 modellab.py OUTDIR
"""
import datetime as dt, json, math, os, re, shutil, sys, time, urllib.request, urllib.error
from concurrent.futures import ThreadPoolExecutor
import numpy as np
from PIL import Image
import pygrib
try:
    import contourpy
except Exception:
    contourpy = None

OUT = sys.argv[1] if len(sys.argv) > 1 else 'out'
HERE = os.path.dirname(os.path.abspath(__file__))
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
K2F = lambda k: (k - 273.15) * 9 / 5 + 32
T_EDGES = list(range(-30, 112, 2))
D_EDGES = list(range(-20, 82, 2))
BASE = {
    'ptype': F(name='Rain, snow and ice', unit='type', kind='ptype', clear=True,
               edges=list(range(20)), labels=[t + ' · ' + s for t in ('Rain', 'Snow', 'Sleet', 'Freezing rain') for s in ('light', 'moderate', 'heavy', 'very heavy', 'intense')],
               groups=[['Rain', 0, 5], ['Snow', 5, 10], ['Sleet', 10, 15], ['Freezing rain', 15, 20]],
               colors=['#a8e6a3', '#4fc46a', '#1e9a3f', '#f2e14a', '#ef7d22', '#cfe8ff', '#8fc3f7', '#3d7ff0', '#2a3fa8', '#1b1f7a', '#e7c6ff', '#c58ff0', '#9b5fd1', '#7a2fb8', '#5a1f8f', '#ffc2dd', '#f58fbf', '#e8508f', '#c41e62', '#8f0f45']),
    'refc': F(name='Simulated radar', unit='dBZ', conv=lambda v: v, clear=True,
              edges=[10, 15, 20, 25, 30, 35, 40, 45, 50, 55, 60, 65, 70],
              colors=['#9be3a5', '#4fc46a', '#1e9a3f', '#0f6e2c', '#f2e14a', '#f2b53a', '#ef7d22', '#e2401f', '#b8162a', '#d23ca8', '#9b30c8', '#e9d8ff', '#ffffff']),
    't2m': F(name='Temperature', unit='°F', conv=K2F, clear=False,
             edges=T_EDGES, colors=ramp(['#f2d7ff', '#9b5fd1', '#3a3fb8', '#2f86e0', '#62d0f0', '#c9f2ff', '#5fcf8a', '#2e9c4a', '#e8e15a', '#f6a53a', '#e8502a', '#a3172b', '#5c0a1e'], len(T_EDGES))),
    'dpt': F(name='Dew point', unit='°F', conv=K2F, clear=False,
             edges=D_EDGES, colors=ramp(['#5a3a1c', '#8a6236', '#c49a63', '#e6d3a5', '#d9efc4', '#7fd08a', '#2e9c4a', '#1b7f6e', '#1f6fb8', '#3a3fb8', '#7a2fb8'], len(D_EDGES))),
    'gust': F(name='Wind gusts', unit='mph', conv=lambda v: v * 2.23694, clear=True,
              edges=[10, 15, 20, 25, 30, 35, 40, 45, 50, 60, 70, 80],
              colors=['#cfe8ff', '#9fd0ff', '#62b0f5', '#2f86e0', '#5fcf8a', '#e8e15a', '#f6a53a', '#e8502a', '#b8162a', '#d23ca8', '#8a2bb8', '#ffffff']),
    'wind': F(name='Wind speed', unit='mph', conv=lambda v: v * 2.23694, clear=True,
              edges=[5, 10, 15, 20, 25, 30, 35, 40, 50, 60], colors=['#cfe8ff', '#9fd0ff', '#62b0f5', '#2f86e0', '#5fcf8a', '#e8e15a', '#f6a53a', '#e8502a', '#b8162a', '#d23ca8']),
    'tcdc': F(name='Cloud cover', unit='%', conv=lambda v: v, clear=True,
              edges=[10, 20, 30, 40, 50, 60, 70, 80, 90], colors=ramp(['#4b6283', '#8a9bb3', '#c3ccd8', '#eef1f5', '#ffffff'], 9)),
    'cape': F(name='Instability (CAPE)', unit='J/kg', conv=lambda v: v, clear=True,
              edges=[100, 250, 500, 1000, 1500, 2000, 2500, 3000, 4000, 5000],
              colors=['#d9efc4', '#9fdc8a', '#e8e15a', '#f6c13a', '#f6a53a', '#e8502a', '#c41e3a', '#d23ca8', '#9b30c8', '#ffffff']),
    'uh': F(name='Rotating storms (updraft helicity)', unit='m²/s²', conv=lambda v: v, clear=True, first=1,
            edges=[25, 50, 75, 100, 150, 200, 300], colors=['#e8e15a', '#f6a53a', '#e8502a', '#c41e3a', '#d23ca8', '#9b30c8', '#ffffff']),
    'apcp': F(name='Total precipitation', unit='in', conv=lambda v: v / 25.4, clear=True, first=1,
              edges=[0.01, 0.05, 0.1, 0.25, 0.5, 0.75, 1, 1.5, 2, 3, 4, 6],
              colors=['#cdeccd', '#8fd68f', '#3fae4f', '#1e7f3a', '#62b0f5', '#2f6fd0', '#2a3fa8', '#9b5fd1', '#d23ca8', '#e8502a', '#f6a53a', '#ffe27a']),
    'snow': F(name='Snowfall (model)', unit='in', conv=lambda v: v * 39.3701, clear=True, first=1,
              edges=[0.1, 0.5, 1, 2, 3, 4, 6, 8, 12, 18, 24],
              colors=['#e3f1ff', '#bcdcff', '#8fc3f7', '#5aa0ec', '#2f6fd0', '#2a3fa8', '#6b3fb8', '#9b30c8', '#d23ca8', '#f29ad8', '#ffffff']),
    # built here from the precipitation, the precipitation type and (Kuchera) the warmest temperature in the lowest half of the air
    'snow10': F(name='Snowfall (10:1 ratio)', unit='in', clear=True, first=1, kind='snowacc', acc=True,
              edges=[0.1, 0.5, 1, 2, 3, 4, 6, 8, 12, 18, 24],
              colors=['#e3f1ff', '#bcdcff', '#8fc3f7', '#5aa0ec', '#2f6fd0', '#2a3fa8', '#6b3fb8', '#9b30c8', '#d23ca8', '#f29ad8', '#ffffff']),
    'snowk': F(name='Snowfall (Kuchera ratio)', unit='in', clear=True, first=1, kind='snowacc', acc=True, kuchera=True,
              edges=[0.1, 0.5, 1, 2, 3, 4, 6, 8, 12, 18, 24],
              colors=['#e3f1ff', '#bcdcff', '#8fc3f7', '#5aa0ec', '#2f6fd0', '#2a3fa8', '#6b3fb8', '#9b30c8', '#d23ca8', '#f29ad8', '#ffffff']),
}
def fld(k, **over): return dict(BASE[k], **over)
PT = {'ptype': dict(refc=':REFC:entire atmosphere', rain=':CRAIN:surface:', snow=':CSNOW:surface:', sleet=':CICEP:surface:', frz=':CFRZR:surface:')}
KLEV = (1000, 925, 850, 700, 600, 500)  # pressure levels checked for the Kuchera ratio
def kuchera_ratio(t2k, levs, psfc):
    """Snow-to-liquid ratio from the warmest temperature between the ground and 500 mb (Kuchera): 12 at -2 C, higher when colder, lower when warmer."""
    tmax = np.array(t2k, dtype='float32')
    for p, t in levs.items():
        t = np.array(t, dtype='float32')
        if psfc is not None: t = np.where(np.asarray(psfc) >= p * 100.0, t, np.nan)  # skip levels under the ground
        tmax = np.fmax(tmax, t)
    r = np.where(tmax > 271.16, 12 + 2 * (271.16 - tmax), 12 + (271.16 - tmax))
    return np.clip(np.nan_to_num(r, nan=10.0), 0, 40)
def snow_frac(pt):
    """Share of the precipitation falling as snow, from the model's rain/snow/sleet/freezing-rain flags."""
    if pt.get('snow') is None: return None
    sn = np.nan_to_num(pt['snow']); tot = sn.copy()
    for k in ('rain', 'sleet', 'frz'):
        if pt.get(k) is not None: tot = tot + np.nan_to_num(pt[k])
    return np.where(tot > 0, sn / np.maximum(tot, 1e-6), 0.0)

def get(url, rng=None, tries=6, text=False):
    for k in range(tries):
        try:
            req = urllib.request.Request(url, headers={'User-Agent': 'FirstWarnWeather-ModelLab (firstwarnwx.com)'})
            if rng: req.add_header('Range', 'bytes=%d-%s' % (rng[0], '' if rng[1] is None else rng[1]))
            with urllib.request.urlopen(req, timeout=90) as r: d = r.read(); return d.decode('utf-8', 'replace') if text else d
        except urllib.error.HTTPError as e:
            if e.code in (403, 404): return None
            time.sleep(2 + 3 * k)
        except Exception:
            time.sleep(2 + 3 * k)
    return None

# ---------------------------------------------------------------- Lambert grid math (sphere)
def lcc_setup(g):
    p1 = math.radians(g['latin']); n = math.sin(p1); R = g['radius']
    Fc = math.cos(p1) * math.tan(math.pi / 4 + p1 / 2) ** n / n
    return n, R, Fc
def lcc_fwd(g, lat, lon):
    n, R, Fc = lcc_setup(g)
    lat = np.radians(np.asarray(lat, dtype='float64')); lon = np.asarray(lon, dtype='float64')
    rho = R * Fc / np.tan(np.pi / 4 + lat / 2) ** n
    th = n * np.radians(((lon - g['lov'] + 180) % 360) - 180)
    return rho * np.sin(th), -rho * np.cos(th)
def lcc_inv(g, x, y):
    n, R, Fc = lcc_setup(g)
    rho = np.sign(n) * np.sqrt(x ** 2 + y ** 2); th = np.arctan2(x, -y)
    lat = 2 * np.arctan((R * Fc / rho) ** (1 / n)) - np.pi / 2
    return np.degrees(lat), g['lov'] + np.degrees(th / n)
def grid_index(g, lat, lon):
    x, y = lcc_fwd(g, lat, lon); x0, y0 = lcc_fwd(g, g['lat0'], g['lon0'])
    return (x - x0) / g['dx'], (y - y0) / g['dx']
FW12 = {'nx': 450, 'ny': 265, 'dx': 12000.0, 'lat0': 21.138123, 'lon0': -122.719528, 'lov': -97.5, 'latin': 38.5, 'radius': 6371229.0}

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

class Regrid:
    """Bilinear sampling of a regular lat-lon grid onto FW12."""
    def __init__(self, g):
        la, lo = g.latlons(); self.lat1, self.lon1 = float(la[0, 0]), float(lo[0, 0]); self.dlat, self.dlon = float(la[1, 0] - la[0, 0]), float(lo[0, 1] - lo[0, 0]); self.ny, self.nx = la.shape
        ii, jj = np.meshgrid(np.arange(FW12['nx']), np.arange(FW12['ny']))
        x0, y0 = lcc_fwd(FW12, FW12['lat0'], FW12['lon0']); tlat, tlon = lcc_inv(FW12, x0 + ii * FW12['dx'], y0 + jj * FW12['dx'])
        fy = (tlat - self.lat1) / self.dlat; fx = (((tlon - self.lon1) % 360) / self.dlon)
        self.y0 = np.clip(np.floor(fy).astype(int), 0, self.ny - 2); self.x0 = np.floor(fx).astype(int) % self.nx; self.x1 = (self.x0 + 1) % self.nx
        self.wy = np.clip(fy - self.y0, 0, 1); self.wx = fx - np.floor(fx)
        n, _, _ = lcc_setup(FW12); self.gam = n * np.radians(((tlon - FW12['lov'] + 180) % 360) - 180)
    def __call__(self, v):
        v = np.ma.filled(v.astype('float32'), np.nan); a = v[self.y0, self.x0]; b = v[self.y0, self.x1]; c = v[self.y0 + 1, self.x0]; d = v[self.y0 + 1, self.x1]
        return (a * (1 - self.wx) + b * self.wx) * (1 - self.wy) + (c * (1 - self.wx) + d * self.wx) * self.wy
    def nearest(self, v):
        v = np.ma.filled(v.astype('float32'), np.nan); yy = np.where(self.wy < 0.5, self.y0, self.y0 + 1); xx = np.where(self.wx < 0.5, self.x0, self.x1); return v[yy, xx]
    def rotate(self, u, v):
        cg, sg = np.cos(self.gam), np.sin(self.gam); return u * cg - v * sg, u * sg + v * cg

# ---------------------------------------------------------------- index files
def parse_idx(txt):
    lines = [l.split(':') for l in txt.strip().splitlines() if l.count(':') >= 5]
    starts = [int(l[1]) for l in lines]
    return [(':' + ':'.join(l[3:]), starts[i], starts[i + 1] - 1 if i + 1 < len(lines) else None) for i, l in enumerate(lines)]
def plain(rest): return rest.endswith(' fcst:') or rest.endswith(':anl:')
def find_plain(lines, match):
    return next(((a, b) for r, a, b in lines if r.startswith(match) and plain(r)), None)
def find_incs(lines, var, fh):
    out = []
    for r, a, b in lines:
        m = re.match(r':%s:surface:(\d+)-(\d+) hour acc fcst:$' % var, r)
        if m and int(m.group(2)) == fh: out.append((int(m.group(1)), (a, b)))
        m = re.match(r':%s:surface:0-(\d+) day acc fcst:$' % var, r)
        if m and int(m.group(1)) * 24 == fh: out.append((0, (a, b)))
    return out

# ---------------------------------------------------------------- models
class Model:
    step, regrid, keep_pts = 1, False, True
    ov = None  # {'mslp': match, 'u': match, 'v': match}
    def locate(self, run, fh):
        """{key: ('one', range) | ('inc', [(a, range)])} for everything needed at this hour."""
        it = get(self.url(run, fh, True), text=True)
        if not it: return None
        lines = parse_idx(it); got = {}
        for k, f in self.fields.items():
            if (f.get('first') is not None and fh < f['first']) or (fh not in self.show and not f.get('sum') and not f.get('acc')): continue
            if f.get('kind') == 'snowacc':
                for p, m in PT['ptype'].items():
                    if p == 'refc': continue
                    hit = find_plain(lines, m)
                    if hit: got['ptype.' + p] = ('one', hit)
                if f.get('kuchera'):
                    for lev in KLEV:
                        hit = find_plain(lines, ':TMP:%d mb:' % lev)
                        if hit: got['lazy.t%d' % lev] = ('one', hit)
                    hit = find_plain(lines, ':PRES:surface:'); t2 = find_plain(lines, ':TMP:2 m above ground:')
                    if hit: got['lazy.psfc'] = ('one', hit)
                    if t2: got['lazy.t2'] = ('one', t2)
            elif f.get('kind') == 'ptype':
                for p, m in PT['ptype'].items():
                    hit = find_plain(lines, m)
                    if hit: got[k + '.' + p] = ('one', hit)
            elif f.get('sum'):
                c = find_incs(lines, f['var'], fh)
                if c: got[k] = ('inc', c)
            else:
                hit = find_plain(lines, f['match'])
                if hit: got[k] = ('one', hit)
        if self.ov and fh in self.show:
            for p, m in self.ov.items():
                hit = find_plain(lines, m)
                if hit: got['ov.' + p] = ('one', hit)
        return got
    def fetch(self, run, fh, loc):
        out = {}
        for k, (kind, v) in loc.items():
            if k.startswith('lazy.'): continue
            if kind == 'one':
                d = get(self.url(run, fh), v)
                if d: out[k] = d
            else:
                out[k] = [(a0, d) for a0, rg in v for d in [get(self.url(run, fh), rg)] if d]
        return out

class HRRR(Model):
    key, name, res, attrib = 'hrrr', 'HRRR', '3 km · hourly', 'NOAA/NCEP HRRR'
    B = 'https://noaa-hrrr-bdp-pds.s3.amazonaws.com'
    fields = {'ptype': fld('ptype'), 'refc': fld('refc', match=':REFC:entire atmosphere'), 't2m': fld('t2m', match=':TMP:2 m above ground:'), 'dpt': fld('dpt', match=':DPT:2 m above ground:'),
              'gust': fld('gust', match=':GUST:surface:'), 'cape': fld('cape', match=':CAPE:surface:'), 'uh': fld('uh', match=':MXUPHL:5000-2000 m above ground:'),
              'apcp': fld('apcp', var='APCP', sum=True), 'snow': fld('snow', var='ASNOW', sum=True),
              'snow10': fld('snow10'), 'snowk': fld('snowk')}
    ov = {'mslp': ':MSLMA:mean sea level:', 'u': ':UGRD:10 m above ground:', 'v': ':VGRD:10 m above ground:'}
    def url(self, run, fh, idx=False):
        return '%s/hrrr.%s/conus/hrrr.t%sz.wrfsfcf%02d.grib2%s' % (self.B, run.strftime('%Y%m%d'), run.strftime('%H'), fh, '.idx' if idx else '')
    def wanted(self, now):
        hourly, ext = [], None
        for back in range(1, 13):
            run = now - dt.timedelta(hours=back)
            if len(hourly) < 6 and get(self.url(run, 18, True), text=True): hourly.append(run)
            if ext is None and run.hour % 6 == 0 and get(self.url(run, 48, True), text=True): ext = run
            if len(hourly) >= 6 and ext: break
        out = [(r, list(range(0, 19)), r.strftime('%Y%m%d%H')) for r in hourly]
        if ext: out.append((ext, list(range(0, 49)), ext.strftime('%Y%m%d%H') + 'x'))
        return out

class RRFS(Model):
    """NOAA's Rapid Refresh Forecast System (replaced the NAM in November 2026). The file names are found by listing the bucket."""
    key, name, res, attrib, step = 'rrfs', 'RRFS', '6 km shown · hourly', 'NOAA/NCEP RRFS', 2
    B = 'https://noaa-rrfs-ops-pds.s3.amazonaws.com'
    fields = {'ptype': fld('ptype'), 'refc': fld('refc', match=':REFC:entire atmosphere'), 't2m': fld('t2m', match=':TMP:2 m above ground:'), 'dpt': fld('dpt', match=':DPT:2 m above ground:'),
              'gust': fld('gust', match=':GUST:surface:'), 'cape': fld('cape', match=':CAPE:surface:'), 'uh': fld('uh', match=':MXUPHL:5000-2000 m above ground:'),
              'apcp': fld('apcp', var='APCP', sum=True), 'snow': fld('snow', var='ASNOW', sum=True),
              'snow10': fld('snow10'), 'snowk': fld('snowk')}
    ov = {'mslp': ':MSLMA:mean sea level:', 'u': ':UGRD:10 m above ground:', 'v': ':VGRD:10 m above ground:'}
    tpl = {}
    def keys(self, prefix):
        x = get(self.B + '/?list-type=2&max-keys=1000&prefix=' + prefix, text=True) or ''
        return re.findall(r'<Key>([^<]+)</Key>', x)
    def find_tpl(self, run):
        k = run.strftime('%Y%m%d%H')
        if k in self.tpl: return self.tpl[k]
        for pre in ('rrfs.%s/%s/' % (run.strftime('%Y%m%d'), run.strftime('%H')), 'rrfs_a/rrfs.%s/%s/' % (run.strftime('%Y%m%d'), run.strftime('%H')), 'prod/rrfs.%s/%s/' % (run.strftime('%Y%m%d'), run.strftime('%H'))):
            ks = [x for x in self.keys(pre) if x.endswith('.grib2') and 'conus' in x.lower() and re.search(r'\.f0\d\d\.', x) and 'subh' not in x]
            if not ks: continue
            best = sorted(ks, key=lambda x: (('2dfld' not in x) * 4 + ('nomads' in x) * 2 + ('3km' not in x)))
            for x in best:
                m = re.search(r'f(\d{2,3})', x.rsplit('/', 1)[-1])
                if m: self.tpl[k] = (x[:m.start(1)] if False else x, m.group(1)); return self.tpl[k]
        self.tpl[k] = None; return None
    def url(self, run, fh, idx=False):
        t = self.find_tpl(run)
        if not t: return self.B + '/missing'
        key, sample = t; name = key.rsplit('/', 1)[-1]; nm = re.sub(r'f\d{2,3}', 'f%0*d' % (len(sample), fh), name, count=1)
        return self.B + '/' + key.rsplit('/', 1)[0] + '/' + nm + ('.idx' if idx else '')
    def wanted(self, now):
        out = []
        for back in range(1, 12):
            run = now - dt.timedelta(hours=back)
            if self.find_tpl(run) and get(self.url(run, 18, True), text=True):
                last = 60 if run.hour % 6 == 0 and get(self.url(run, 60, True), text=True) else 18
                out.append((run, list(range(0, last + 1)), run.strftime('%Y%m%d%H') + ('x' if last > 18 else '')))
            if len(out) >= 3: break
        if not out: log('RRFS sample keys', self.keys('rrfs.%s/' % (now - dt.timedelta(hours=3)).strftime('%Y%m%d'))[:15])
        return out

class RTMA(Model):
    """Real-Time Mesoscale Analysis: NOAA's hour-by-hour best picture of current weather, blending
    surface observations with a short model forecast. One 'run' holds the last 24 hourly analyses;
    hours are counted back from the newest one (0 = newest, -23 = a day ago)."""
    key, name, res, attrib, step, analysis = 'rtma', 'RTMA', '2.5 km analysis · hourly, last 24 hours', 'NOAA/NCEP RTMA', 2, True
    B = 'https://noaa-rtma-pds.s3.amazonaws.com'
    fields = {'t2m': fld('t2m', match=':TMP:2 m above ground:'), 'dpt': fld('dpt', match=':DPT:2 m above ground:'), 'wind': fld('wind', match=':WIND:10 m above ground:'),
              'gust': fld('gust', match=':GUST:10 m above ground:'), 'tcdc': fld('tcdc', match=':TCDC:entire atmosphere')}
    ov = {'u': ':UGRD:10 m above ground:', 'v': ':VGRD:10 m above ground:'}
    names = {}
    def find_name(self, t):
        """The analysis file for one hour; the exact name is found by listing that day's folder."""
        day = t.strftime('%Y%m%d')
        if day not in self.names:
            x = get(self.B + '/?list-type=2&max-keys=1000&prefix=rtma2p5.%s/' % day, text=True) or ''
            self.names[day] = re.findall(r'<Key>([^<]+)</Key>', x)
            if not self.names[day]: log('RTMA: nothing listed for', day)
        hh = 't%sz' % t.strftime('%H')
        c = [k for k in self.names[day] if '.%s.' % hh in k and '2dvaranl' in k and not k.endswith('.idx') and '_ru' not in k]
        c.sort(key=lambda k: ('ndfd' not in k, 'wexp' not in k, len(k)))
        return c[0] if c else None
    def url(self, run, fh, idx=False):
        k = self.find_name(run + dt.timedelta(hours=fh))
        return self.B + '/' + (k or 'missing') + ('.idx' if idx else '')
    def wanted(self, now):
        for back in range(0, 4):
            t = now - dt.timedelta(hours=back)
            if self.find_name(t) and get(self.url(t, 0, True), text=True): log('RTMA file', self.find_name(t)); return [(t, list(range(-23, 1)), t.strftime('%Y%m%d%H'))]
        log('RTMA sample keys', (self.names.get(now.strftime('%Y%m%d')) or [])[:12])
        return []

class NBM(Model):
    key, name, res, attrib, step = 'nbm', 'NBM', '5 km shown · hourly to 48 h, then every 6 h', 'NOAA/NWS National Blend of Models', 2
    B = 'https://noaa-nbm-grib2-pds.s3.amazonaws.com'
    fields = {'t2m': fld('t2m', match=':TMP:2 m above ground:'), 'dpt': fld('dpt', match=':DPT:2 m above ground:'), 'gust': fld('gust', match=':GUST:10 m above ground:'),
              'tcdc': fld('tcdc', match=':TCDC:surface:'), 'cape': fld('cape', match=':CAPE:surface:'),
              'refc': fld('refc', name='Simulated radar (hourly max)', match=':MAXREF:1000 m above ground:', first=1),
              'apcp': fld('apcp', var='APCP', sum=True), 'snow': fld('snow', var='ASNOW', sum=True)}
    def url(self, run, fh, idx=False):
        return '%s/blend.%s/%s/core/blend.t%sz.core.f%03d.co.grib2%s' % (self.B, run.strftime('%Y%m%d'), run.strftime('%H'), run.strftime('%H'), fh, '.idx' if idx else '')
    def wanted(self, now):
        out = []
        for back in range(1, 30):
            run = now - dt.timedelta(hours=back)
            if run.hour % 6 != 1 or not get(self.url(run, 168, True), text=True): continue
            out.append((run, list(range(1, 49)) + [h for h in range(49, 169) if (run.hour + h) % 6 == 0], run.strftime('%Y%m%d%H')))
            if len(out) >= 2: break
        return out
    def all_hours(self, hours): return list(range(1, max(hours) + 1))

class GFS(Model):
    key, name, res, attrib, regrid = 'gfs', 'GFS', '25 km · every 3 h to 5 days, then 6 h', 'NOAA/NCEP GFS', True
    B = 'https://noaa-gfs-bdp-pds.s3.amazonaws.com'
    fields = {'ptype': fld('ptype'), 'refc': fld('refc', match=':REFC:entire atmosphere'), 't2m': fld('t2m', match=':TMP:2 m above ground:'), 'dpt': fld('dpt', match=':DPT:2 m above ground:'),
              'gust': fld('gust', match=':GUST:surface:'), 'tcdc': fld('tcdc', match=':TCDC:entire atmosphere:'), 'cape': fld('cape', match=':CAPE:surface:'),
              'apcp': fld('apcp', var='APCP', sum=True), 'snow10': fld('snow10'), 'snowk': fld('snowk')}
    ov = {'mslp': ':PRMSL:mean sea level:', 'u': ':UGRD:10 m above ground:', 'v': ':VGRD:10 m above ground:'}
    HOURS = list(range(0, 121, 3)) + list(range(126, 169, 6))
    def url(self, run, fh, idx=False):
        return '%s/gfs.%s/%s/atmos/gfs.t%sz.pgrb2.0p25.f%03d%s' % (self.B, run.strftime('%Y%m%d'), run.strftime('%H'), run.strftime('%H'), fh, '.idx' if idx else '')
    def wanted(self, now):
        out = []
        for back in range(3, 30):
            run = now - dt.timedelta(hours=back)
            if run.hour % 6 == 0 and get(self.url(run, 168, True), text=True): out.append((run, self.HOURS, run.strftime('%Y%m%d%H')))
            if len(out) >= 2: break
        return out

class ECMWF(Model):
    threads = 4
    key, name, res, attrib, regrid = 'ecmwf', 'ECMWF', '25 km · every 3 h to 6 days, then 6 h', 'ECMWF open data (CC BY 4.0)', True
    B = 'https://ecmwf-forecasts.s3.eu-central-1.amazonaws.com'
    fields = {'ptype': fld('ptype', ec=True), 't2m': fld('t2m', param='2t'), 'dpt': fld('dpt', param='2d'), 'gust': fld('gust', param='10fg', first=3), 'tcdc': fld('tcdc', param='tcc'),
              'cape': fld('cape', name='Instability (most unstable CAPE)', param='mucape'), 'apcp': fld('apcp', param='tp', conv=lambda v: v * 39.3701, first=3, acc=True),
              'snow10': fld('snow10', first=3), 'snowk': fld('snowk', first=3)}
    ov = {'mslp': 'msl', 'u': '10u', 'v': '10v'}
    HOURS = list(range(0, 145, 3)) + list(range(150, 169, 6))
    def url(self, run, fh, idx=False):
        d, h = run.strftime('%Y%m%d'), run.strftime('%H')
        return '%s/%s/%sz/ifs/0p25/oper/%s%s0000-%dh-oper-fc.%s' % (self.B, d, h, d, h, fh, 'index' if idx else 'grib2')
    def wanted(self, now):
        out = []
        for back in range(5, 40):
            run = now - dt.timedelta(hours=back)
            if run.hour % 12 == 0 and get(self.url(run, 168, True), text=True): out.append((run, self.HOURS, run.strftime('%Y%m%d%H')))
            if len(out) >= 2: break
        return out
    def locate(self, run, fh):
        it = get(self.url(run, fh, True), text=True)
        if not it: return None
        rows = {}
        for line in it.splitlines():
            try: j = json.loads(line)
            except Exception: continue
            if j.get('levtype') == 'sfc' and j.get('param') not in rows: rows[j['param']] = (j['_offset'], j['_offset'] + j['_length'] - 1)
            if j.get('levtype') == 'pl' and j.get('param') == 't' and str(j.get('levelist')) in {str(p) for p in KLEV}: rows['pl.t%s' % j['levelist']] = (j['_offset'], j['_offset'] + j['_length'] - 1)
        got = {}
        if fh >= 3 or fh in self.show:
            if 'ptype' in rows: got['ecptype'] = ('one', rows['ptype'])
            if 'tprate' in rows and fh in self.show: got['ecrate'] = ('one', rows['tprate'])
            if '2t' in rows: got['lazy.t2'] = ('one', rows['2t'])
            if 'sp' in rows: got['lazy.psfc'] = ('one', rows['sp'])
            for p in KLEV:
                if 'pl.t%d' % p in rows: got['lazy.t%d' % p] = ('one', rows['pl.t%d' % p])
        for k, f in self.fields.items():
            if (f.get('first') is not None and fh < f['first']) or fh not in self.show: continue
            if f.get('param') in rows: got[k] = ('one', rows[f['param']])
        for p, m in self.ov.items():
            if m in rows: got['ov.' + p] = ('one', rows[m])
        return got

# ---------------------------------------------------------------- drawing helpers
def save_idx(idx, colors, fn):
    img = Image.fromarray(np.flipud(idx.astype('uint8')), 'P')
    pal = [0, 0, 0] + [c for h in colors for c in hexrgb(h)]
    img.putpalette(pal + [0] * (768 - len(pal))); img.save(fn, optimize=False, transparency=0, compress_level=6)
def to_idx(v, f):
    idx = np.digitize(v, f['edges']).astype('uint8')
    if not f['clear']: idx[idx == 0] = 1
    idx[np.isnan(v)] = 0; return idx
def ptype_idx(p):
    r = p.get('refc')
    if r is None: return None
    b = np.digitize(r, [10, 20, 30, 40, 50])  # 0 = nothing, 1..5 = intensity
    t = np.zeros(r.shape, 'uint8')
    for code, name in ((1, 'snow'), (2, 'sleet'), (3, 'frz')):
        if name in p: t[p[name] > 0.5] = code
    idx = np.where(b > 0, 1 + t * 5 + (b - 1), 0); idx[np.isnan(r)] = 0; return idx
def box(a, k):
    if k <= 1: return a
    pad = np.pad(a, k // 2, mode='edge'); c = pad.cumsum(0).cumsum(1); c = np.pad(c, ((1, 0), (1, 0)))
    return (c[k:, k:] - c[:-k, k:] - c[k:, :-k] + c[:-k, :-k]) / (k * k)
def overlay(mslp, u, v, dx):
    out = {}
    if mslp is not None and contourpy is not None:
        s = max(1, int(round(12000 / dx))); p = box(np.nan_to_num(mslp[::s, ::s] / 100.0, nan=1013.0), 3)
        gen = contourpy.contour_generator(z=p); lines = []
        lo, hi = int(np.nanmin(p) // 4 * 4), int(np.nanmax(p) // 4 * 4 + 4)
        for lev in range(lo, hi + 1, 4):
            for seg in gen.lines(lev):
                if len(seg) < 6: continue
                seg = seg[::2] if len(seg) > 40 else seg
                lines.append([lev, [round(float(c) * s, 1) for xy in seg for c in xy]])
        out['p'] = lines
    if u is not None and v is not None:
        s = max(1, int(round(50000 / dx))); uu = np.nan_to_num(u[::s, ::s] * 1.94384); vv = np.nan_to_num(v[::s, ::s] * 1.94384)
        out['w'] = {'s': s, 'nx': int(uu.shape[1]), 'ny': int(uu.shape[0]), 'u': np.round(uu).astype(int).ravel().tolist(), 'v': np.round(vv).astype(int).ravel().tolist()}
    return out

POINTS = json.load(open(os.path.join(HERE, 'points.json')))
PT_KEYS = ['t2m', 'dpt', 'gust', 'apcp', 'snow', 'snow10', 'snowk', 'tcdc', 'cape', 'ptype', 'wind']
def point_ix(grid):
    lat = np.array([p[1] for p in POINTS]); lon = np.array([p[2] for p in POINTS])
    i, j = grid_index(grid, lat, lon); i = np.round(i).astype(int); j = np.round(j).astype(int)
    ok = (i >= 0) & (j >= 0) & (i < grid['nx']) & (j < grid['ny'])
    return np.where(ok, i, 0), np.where(ok, j, 0), ok

# ---------------------------------------------------------------- one run
def make_run(M, run, hours, base):
    M.show = set(hours); fetch_hours = M.all_hours(hours) if hasattr(M, 'all_hours') else hours
    for k in M.fields: os.makedirs(os.path.join(base, k), exist_ok=True)
    os.makedirs(os.path.join(base, 'ov'), exist_ok=True)
    grid = {}; made = {k: [] for k in M.fields}; sums = {}; rg = [None]; pix = [None]
    series = {k: {} for k in PT_KEYS}
    def job(fh):
        loc = M.locate(run, fh)
        if loc is None: log(M.name, 'no index for hour', fh); return fh, {}, {}
        return fh, M.fetch(run, fh, loc), loc
    snowf = [k for k, f in M.fields.items() if f.get('kind') == 'snowacc']; snow_tot = {}; ap_prev = [None]
    def decode(data, near=False):
        g = pygrib.fromstring(data)
        if M.regrid and near:
            if rg[0] is None: rg[0] = Regrid(g)
            if not grid: grid.update(FW12)
            return rg[0].nearest(g.values), g
        if M.regrid:
            if rg[0] is None: rg[0] = Regrid(g)
            if not grid: grid.update(FW12)
            return rg[0](g.values), g
        if not grid:
            gt = str(g['gridType']) if g.valid_key('gridType') else 'lambert'
            if gt != 'lambert': raise RuntimeError('grid type ' + gt + ' is not supported yet')
            grid.update(grid_of(g, M.step))
        v = np.ma.filled(g.values.astype('float32'), np.nan)
        return (v[::M.step, ::M.step] if M.step > 1 else v), g
    def sample(k, fh, arr):
        if pix[0] is None: pix[0] = point_ix(grid)
        i, j, ok = pix[0]; vals = arr[j, i]
        rnd = {'apcp': 100, 'snow': 10, 'snow10': 10, 'snowk': 10}.get(k, 1)
        series[k][fh] = [None if (not o or not np.isfinite(x)) else int(round(float(x) * rnd)) for x, o in zip(vals, ok)]
    with ThreadPoolExecutor(getattr(M, 'threads', 8)) as ex:
        for fh, res, loc in ex.map(job, fetch_hours):  # in hour order, so running totals add up
            parts = {}; ap_now = None; t2_now = None
            for key, data in res.items():
                if key.startswith('ov.') or '.' in key or key in ('ecptype', 'ecrate'): parts[key] = data; continue
                if key not in M.fields: continue
                f = M.fields[key]
                if isinstance(data, list):
                    cum = sums.setdefault(key, {0: None})
                    pick = max(((a0, d) for a0, d in data if a0 in cum), default=None, key=lambda x: x[0])
                    if pick is None: continue
                    v, _ = decode(pick[1]); v = np.nan_to_num(v, nan=0.0); b0 = cum[pick[0]]; tot = v if b0 is None else b0 + v; cum[fh] = tot
                    for old in [h for h in cum if h and h < fh - 13]: del cum[old]
                    arr = f['conv'](tot)
                else:
                    v, _ = decode(data); arr = f['conv'](v)
                    if key == 'tcdc' and np.nanmax(arr) <= 1.01: arr = arr * 100
                if key == 'apcp': ap_now = arr
                if fh not in M.show: continue
                save_idx(to_idx(arr, f), f['colors'], os.path.join(base, key, '%02d.png' % fh)); made[key].append(fh)
                if key in PT_KEYS: sample(key, fh, arr)
            pt = {}
            for key, data in parts.items():
                if key.startswith('ptype.'):
                    v, _ = decode(data); pt[key[6:]] = v
            if 'ecptype' in parts:  # ECMWF gives one type code: 1 rain, 3 freezing rain, 5 snow, 6 wet snow, 7 rain and snow, 8 ice pellets, 12 freezing drizzle
                code, _ = decode(parts['ecptype'], near=True); code = np.nan_to_num(code)
                pt['snow'] = np.isin(code, (5, 6)) + 0.5 * (code == 7); pt['rain'] = np.isin(code, (1, 2)) + 0.5 * (code == 7); pt['sleet'] = (code == 8) * 1.0; pt['frz'] = np.isin(code, (3, 4, 12)) * 1.0
                if 'ecrate' in parts:
                    rate, _ = decode(parts['ecrate']); mmh = np.nan_to_num(rate) * 3600.0
                    b = np.digitize(mmh, [0.1, 1.0, 2.5, 5.0, 10.0]); t = np.zeros(code.shape, 'uint8')
                    t[pt['snow'] >= 0.5] = 1; t[pt['sleet'] > 0] = 2; t[pt['frz'] > 0] = 3
                    pt['_ecidx'] = np.where((b > 0) & (code > 0), 1 + t * 5 + (b - 1), 0)
            # snowfall built from each hour's new precipitation
            if snowf and ap_now is not None:
                inc = np.clip(ap_now - (ap_prev[0] if ap_prev[0] is not None else 0), 0, None); ap_prev[0] = ap_now
                frac = snow_frac(pt)
                if frac is not None:
                    sw = inc * frac; ratio = None
                    if np.any(sw > 0.001) and any(M.fields[k].get('kuchera') for k in snowf):
                        lz = {k: v for k, v in loc.items() if k.startswith('lazy.')}; got = {}
                        if lz:  # the column temperatures, fetched side by side
                            with ThreadPoolExecutor(8) as lex: got = {k: d for k, d in lex.map(lambda kv: (kv[0][5:], M.fetch(run, fh, {kv[0][5:]: kv[1]}).get(kv[0][5:])), lz.items()) if d}
                        levs = {}; psfc = None; t2k = None
                        for k2, d2 in got.items():
                            v2, _ = decode(d2)
                            if k2 == 'psfc': psfc = v2
                            elif k2 == 't2': t2k = v2
                            else: levs[int(k2[1:])] = v2
                        if t2k is not None or levs: ratio = kuchera_ratio(t2k if t2k is not None else np.full(sw.shape, np.nan, 'float32'), levs, psfc)
                    for k in snowf:
                        r = (ratio if ratio is not None else 10.0) if M.fields[k].get('kuchera') else 10.0
                        snow_tot[k] = snow_tot.get(k, 0) + sw * r
                        if fh in M.show and (M.fields[k].get('first') is None or fh >= M.fields[k]['first']):
                            arr = np.asarray(snow_tot[k], dtype='float32') + np.zeros(inc.shape, 'float32')
                            save_idx(to_idx(arr, M.fields[k]), M.fields[k]['colors'], os.path.join(base, k, '%02d.png' % fh)); made[k].append(fh); sample(k, fh, arr)
            if fh not in M.show: continue
            if pt.get('_ecidx') is not None and 'ptype' in M.fields:
                idx = pt['_ecidx']; save_idx(idx, M.fields['ptype']['colors'], os.path.join(base, 'ptype', '%02d.png' % fh)); made['ptype'].append(fh)
                sample('ptype', fh, np.where(idx > 0, (idx - 1) // 5 + 1, 0).astype('float32'))
            if pt.get('refc') is not None and 'ptype' in M.fields:
                idx = ptype_idx(pt); save_idx(idx, M.fields['ptype']['colors'], os.path.join(base, 'ptype', '%02d.png' % fh)); made['ptype'].append(fh)
                sample('ptype', fh, np.where(idx > 0, (idx - 1) // 5 + 1, 0).astype('float32'))
            ov = {}
            for p in ('mslp', 'u', 'v'):
                if 'ov.' + p in parts: v, _ = decode(parts['ov.' + p]); ov[p] = v
            if M.regrid and 'u' in ov and 'v' in ov: ov['u'], ov['v'] = rg[0].rotate(ov['u'], ov['v'])
            if ov and grid:
                with open(os.path.join(base, 'ov', '%02d.json' % fh), 'w') as fp: json.dump(overlay(ov.get('mslp'), ov.get('u'), ov.get('v'), grid['dx']), fp, separators=(',', ':'))
                made.setdefault('ov', []).append(fh)
    if M.keep_pts and grid:
        hrs = sorted({h for k in series for h in series[k]})
        pts = {'h': hrs, 'f': {k: [[series[k].get(h, [None] * len(POINTS))[n] for h in hrs] for n in range(len(POINTS))] for k in PT_KEYS if series[k]}}
        with open(os.path.join(base, 'pts.json'), 'w') as fp: json.dump(pts, fp, separators=(',', ':'))
    return grid, made

def do_model(M, now):
    root = os.path.join(OUT, M.key); os.makedirs(os.path.join(root, 'runs'), exist_ok=True)
    try: old = json.load(open(os.path.join(root, 'latest.json')))
    except Exception: old = {}
    have = {r['id']: r for r in old.get('runs', [])} if old.get('v') == 2 else {}
    want = M.wanted(now)[:int(os.environ.get('MAXRUNS', '99'))]
    if not want: log(M.name, 'no complete run found'); return False
    runs, grid, changed = [], old.get('grid'), False
    for run, hours, rid in want:
        if rid in have and os.path.isdir(os.path.join(root, 'runs', rid)): runs.append(have[rid]); continue
        shutil.rmtree(os.path.join(root, 'runs', rid), ignore_errors=True)
        t0 = time.time(); log(M.name, 'making', rid, len(hours), 'hours')
        g, made = make_run(M, run, hours, os.path.join(root, 'runs', rid)); changed = True
        if g: grid = g
        runs.append({'id': rid, 'run': run.strftime('%Y-%m-%dT%H:00:00Z'), 'last': max(hours), 'hours': {k: v for k, v in made.items() if k != 'ov'}, 'ov': made.get('ov', []),
                     'pts': os.path.exists(os.path.join(root, 'runs', rid, 'pts.json')), 'made': dt.datetime.now(dt.timezone.utc).strftime('%Y-%m-%dT%H:%M:%SZ')})
        log(M.name, rid, 'done in %.0fs' % (time.time() - t0), {k: len(v) for k, v in made.items()})
    keep = {r['id'] for r in runs}
    for d in os.listdir(os.path.join(root, 'runs')):
        if d not in keep: shutil.rmtree(os.path.join(root, 'runs', d)); changed = True
    for d in os.listdir(root):
        if d in M.fields: shutil.rmtree(os.path.join(root, d)); changed = True
    if not changed: return False
    runs.sort(key=lambda r: (r['run'], r['last']), reverse=True)
    meta = {'v': 2, 'model': M.name, 'res': M.res, 'attrib': M.attrib, 'analysis': bool(getattr(M, 'analysis', False)), 'made': dt.datetime.now(dt.timezone.utc).strftime('%Y-%m-%dT%H:%M:%SZ'), 'grid': grid, 'runs': runs,
            'fields': {k: {kk: f[kk] for kk in ('name', 'unit', 'edges', 'colors', 'clear', 'labels', 'groups') if kk in f} for k, f in M.fields.items()}}
    with open(os.path.join(root, 'latest.json'), 'w') as fp: json.dump(meta, fp, separators=(',', ':'))
    return True

MODELS = {'rtma': RTMA, 'hrrr': HRRR, 'rrfs': RRFS, 'nbm': NBM, 'gfs': GFS, 'ecmwf': ECMWF}
def main():
    now = dt.datetime.now(dt.timezone.utc).replace(minute=0, second=0, microsecond=0); changed = False
    only = os.environ.get('MODELS', '').split(',') if os.environ.get('MODELS') else list(MODELS)
    for key in only:
        try: changed = do_model(MODELS[key](), now) or changed
        except Exception as e:
            import traceback; log(key, 'failed:', repr(e)); log(traceback.format_exc()[-1500:])
    with open(os.path.join(OUT, 'points.json'), 'w') as fp: json.dump(POINTS, fp, separators=(',', ':'))
    with open(os.path.join(OUT, 'models.json'), 'w') as fp: json.dump([{'key': k, 'name': MODELS[k].name, 'res': MODELS[k].res, 'analysis': bool(getattr(MODELS[k], 'analysis', False))} for k in MODELS if os.path.exists(os.path.join(OUT, k, 'latest.json'))], fp)
    if not changed: open(os.path.join(OUT, 'SKIP'), 'w').close(); log('Nothing new')
    return 0

if __name__ == '__main__':
    rc = 1
    try: rc = main()
    finally:
        os.makedirs(OUT, exist_ok=True)
        with open(os.path.join(OUT, 'log.txt'), 'w') as fp: fp.write('\n'.join(LOG) + '\n')
    sys.exit(rc)
