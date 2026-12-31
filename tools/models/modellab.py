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
BASE.update({
    # snow-to-liquid ratio (Kuchera), drawn only where snow is falling at this hour
    'slr': F(name='Snow-to-liquid ratio (Kuchera)', unit='to 1', clear=True, first=1, kind='slr',
             edges=[4, 6, 8, 10, 12, 14, 16, 18, 20, 25, 30], colors=['#5a8f7b', '#5fb7a5', '#8fd3e8', '#62b0f5', '#2f7fe0', '#2a4fc0', '#4a35b0', '#7a2fb8', '#a83cc8', '#d870d8', '#f7c6f2']),
    # ice on elevated flat surfaces: Freezing Rain Accumulation Model (Sanders and Barjenbruch 2016)
    'ice': F(name='Ice accumulation (FRAM)', unit='in', clear=True, first=1, kind='ice', acc=True,
             edges=[0.01, 0.05, 0.1, 0.25, 0.5, 0.75, 1, 1.5], colors=['#ffe3f1', '#ffc2dd', '#ff94c6', '#f0559f', '#d4237b', '#a3125f', '#6d0f52', '#3f0a3a']),
    # depth of the air between 1000 and 500 mb, in tens of meters; 540 is the classic rain/snow line
    'thick': F(name='1000-500 mb thickness', unit='dam', clear=False, kind='thick',
               edges=list(range(480, 600, 6)), colors=ramp(['#5a1f8f', '#3a3fb8', '#2f86e0', '#8fd0f5', '#e6f7ff'], 11) + ramp(['#fff3c4', '#f6c13a', '#ef7d22', '#c41e3a', '#7a0f2a'], 9)),
})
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
def wet_bulb_c(t_f, td_f):
    """Wet-bulb temperature (C) from temperature and dew point (F), Stull 2011."""
    t = (np.asarray(t_f, 'float64') - 32) / 1.8; td = np.minimum((np.asarray(td_f, 'float64') - 32) / 1.8, t)
    rh = np.clip(100 * np.exp(17.625 * td / (243.04 + td) - 17.625 * t / (243.04 + t)), 5, 99)
    return t * np.arctan(0.151977 * np.sqrt(rh + 8.313659)) + np.arctan(t + rh) - np.arctan(rh - 1.676331) + 0.00391838 * rh ** 1.5 * np.arctan(0.023101 * rh) - 4.686035
def fram_ilr(rate, tw, kt):
    """Ice-to-liquid ratio from rain rate (in/h), wet-bulb (C) and wind (kt): Sanders and Barjenbruch 2016, equations 2 to 7.
    Rates under 0.02 in/h and wet-bulbs under -2.7 C are held there, because the curves were not fitted to them."""
    p = np.maximum(rate, 0.02); w = np.clip(tw, -2.7, 0.0); v = np.clip(kt, 0, 30)
    a = 0.1395 * p ** -0.541; b = -0.0071 * w ** 3 - 0.1039 * w ** 2 - 0.3904 * w + 0.5545; c = 0.0014 * v ** 2 + 0.0027 * v + 0.7574
    return np.where(tw > -0.35, 0.70 * a + 0.29 * b + 0.01 * c, np.where(kt > 12, 0.73 * a + 0.01 * b + 0.26 * c, 0.79 * a + 0.20 * b + 0.01 * c))
def snow_frac(pt):
    """Share of the precipitation falling as snow, from the model's rain/snow/sleet/freezing-rain flags."""
    if pt.get('snow') is None: return None
    sn = np.nan_to_num(pt['snow']); tot = sn.copy()
    for k in ('rain', 'sleet', 'frz'):
        if pt.get(k) is not None: tot = tot + np.nan_to_num(pt[k])
    return np.where(tot > 0, sn / np.maximum(tot, 1e-6), 0.0)

# the same ECMWF files are kept in several places. Google's copy is the fast one; Amazon's often says "slow down".
EC_HOSTS = ['https://storage.googleapis.com/ecmwf-open-data', 'https://ecmwf-forecasts.s3.eu-central-1.amazonaws.com', 'https://data.ecmwf.int/forecasts']
def get(url, rng=None, tries=6, text=False):
    base, tail = EC_HOSTS[0], None
    if url.startswith(base): tail = url[len(base):]
    for k in range(tries):
        if tail is not None and k: url = EC_HOSTS[k % 3] + tail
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
def nc_values(data):
    """One field from a Met Office NetCDF file: values plus 1-D latitudes and longitudes."""
    import netCDF4
    ds = netCDF4.Dataset('x.nc', memory=data)
    la = next(n for n in ds.variables if n in ('latitude', 'lat', 'grid_latitude')); lo = next(n for n in ds.variables if n in ('longitude', 'lon', 'grid_longitude'))
    vn = max((n for n, v in ds.variables.items() if v.ndim >= 2 and n not in (la, lo) and ds.variables[la].dimensions[0] in v.dimensions), key=lambda n: ds.variables[n].size)
    v = np.ma.filled(ds.variables[vn][:].astype('float32'), np.nan)
    while v.ndim > 2: v = v[0]
    lat = np.asarray(ds.variables[la][:], 'float64'); lon = np.asarray(ds.variables[lo][:], 'float64'); ds.close()
    return v, lat, lon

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

FW6 = dict(FW12, nx=900, ny=530, dx=6000.0)
FW3 = dict(FW12, nx=1799, ny=1059, dx=3000.0)
class Regrid:
    """Samples a lat-lon grid (bilinear) or any other grid such as a rotated one (nearest point) onto a Lambert grid lined up with the HRRR."""
    def __init__(self, la, lo, T=FW12, points=False):
        self.T = T; la = np.asarray(la, dtype='float64'); lo = np.asarray(lo, dtype='float64')
        ii, jj = np.meshgrid(np.arange(T['nx']), np.arange(T['ny']))
        x0, y0 = lcc_fwd(T, T['lat0'], T['lon0']); tlat, tlon = lcc_inv(T, x0 + ii * T['dx'], y0 + jj * T['dx'])
        n, _, _ = lcc_setup(T); self.gam = n * np.radians(((tlon - T['lov'] + 180) % 360) - 180); self.winds = True
        if la.ndim == 2 and np.allclose(la[:, 0], la[:, -1]) and np.allclose(lo[0, :], lo[-1, :]): la, lo = la[:, 0], lo[0, :]
        if la.ndim == 1 and not points:
            self.mode = 'bil'; self.ny, self.nx = len(la), len(lo); lat1, lon1, dlat, dlon = la[0], lo[0], la[1] - la[0], lo[1] - lo[0]
            fy = (tlat - lat1) / dlat; fx = ((tlon - lon1) % 360) / dlon; glob = abs(dlon * self.nx) > 359
            self.out = (fy < -0.5) | (fy > self.ny - 0.5) | ((fx > self.nx - 0.5) & ~glob)
            self.y0 = np.clip(np.floor(fy).astype(int), 0, self.ny - 2); self.x0 = np.clip(np.floor(fx).astype(int), 0, self.nx - 1); self.x1 = (self.x0 + 1) % self.nx if glob else np.minimum(self.x0 + 1, self.nx - 1)
            self.wy = np.clip(fy - self.y0, 0, 1); self.wx = np.clip(fx - np.floor(fx), 0, 1)
        else:
            from scipy.spatial import cKDTree
            self.mode = 'nn'; self.winds = False
            def xyz(a, b): a = np.radians(a); b = np.radians(b); return np.stack([np.cos(a) * np.cos(b), np.cos(a) * np.sin(b), np.sin(a)], -1).reshape(-1, 3)
            tree = cKDTree(xyz(la, lo)); d, self.idx = tree.query(xyz(tlat, tlon), workers=-1)
            step = max(14000.0 / 6371229.0, T['dx'] / 6371229.0) if points else max(np.linalg.norm(xyz(la[0, 0], lo[0, 0]) - xyz(la[0, 1], lo[0, 1])), T['dx'] / 6371229.0)
            self.out = (d > 2.5 * step).reshape(tlat.shape); self.idx = self.idx.reshape(tlat.shape)
    def __call__(self, v):
        v = np.ma.filled(np.asarray(v).astype('float32'), np.nan)
        if self.mode == 'nn': r = v.reshape(-1)[self.idx]
        else:
            a = v[self.y0, self.x0]; b = v[self.y0, self.x1]; c = v[self.y0 + 1, self.x0]; d = v[self.y0 + 1, self.x1]
            r = (a * (1 - self.wx) + b * self.wx) * (1 - self.wy) + (c * (1 - self.wx) + d * self.wx) * self.wy
        r[self.out] = np.nan; return r
    def nearest(self, v):
        if self.mode == 'nn': return self(v)
        v = np.ma.filled(np.asarray(v).astype('float32'), np.nan); yy = np.where(self.wy < 0.5, self.y0, self.y0 + 1); xx = np.where(self.wx < 0.5, self.x0, self.x1); r = v[yy, xx]; r[self.out] = np.nan; return r
    def rotate(self, u, v):
        cg, sg = np.cos(self.gam), np.sin(self.gam); return u * cg - v * sg, u * sg + v * cg

# ---------------------------------------------------------------- index files
def parse_idx(txt):
    lines = [l.split(':') for l in txt.strip().splitlines() if l.count(':') >= 5]
    starts = [int(l[1]) for l in lines]
    return [(re.sub(r'ens mean$', '', ':' + ':'.join(l[3:])), starts[i], starts[i + 1] - 1 if i + 1 < len(lines) else None) for i, l in enumerate(lines)]
def plain(rest): return rest.endswith(' fcst:') or rest.endswith(':anl:')
def find_plain(lines, match):
    return next(((a, b) for r, a, b in lines if r.startswith(match) and plain(r)), None)
def find_any(lines, match):  # instantaneous, or an average over the last interval
    return find_plain(lines, match) or next(((a, b) for r, a, b in lines if r.startswith(match) and r.endswith(' ave fcst:')), None)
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
            if f.get('kind') in ('slr', 'ice'): continue  # built from fields that are already fetched
            if f.get('kind') == 'thick':
                for p, m in (('z500', ':HGT:500 mb:'), ('z1000', ':HGT:1000 mb:')):
                    hit = find_plain(lines, m)
                    if hit: got['thick.' + p] = ('one', hit)
                continue
            if f.get('kind') == 'snowacc':
                for p, m in PT['ptype'].items():
                    if p == 'refc': continue
                    hit = find_any(lines, m)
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
                hit = (find_any if f.get('any') else find_plain)(lines, f['match'])
                if hit: got[k] = ('one', hit)
        if self.ov and fh in self.show:
            for p, m in self.ov.items():
                hit = find_plain(lines, m)
                if hit: got['ov.' + p] = ('one', hit)
        return got
    inner = 1  # files fetched at the same time within one hour (on top of `threads` hours at once)
    def fetch(self, run, fh, loc):
        def one(item):
            k, (kind, v) = item
            if kind == 'url': return k, get(v)
            if kind == 'urls':
                ds = [get(u) for u in v]
                return k, ds if all(ds) else None
            if kind == 'one': return k, get(self.url(run, fh), v)
            return k, [(a0, d) for a0, rg in v for d in [get(self.url(run, fh), rg)] if d]
        items = [it for it in loc.items() if not it[0].startswith('lazy.')]
        if self.inner > 1 and len(items) > 1:
            with ThreadPoolExecutor(self.inner) as ex: res = list(ex.map(one, items))
        else: res = [one(it) for it in items]
        return {k: d for k, d in res if d}

class HRRR(Model):
    key, name, res, attrib, group = 'hrrr', 'HRRR', '3 km · hourly', 'NOAA/NCEP HRRR', 'hires'
    B = 'https://noaa-hrrr-bdp-pds.s3.amazonaws.com'
    fields = {'ptype': fld('ptype'), 'refc': fld('refc', match=':REFC:entire atmosphere'), 't2m': fld('t2m', match=':TMP:2 m above ground:'), 'dpt': fld('dpt', match=':DPT:2 m above ground:'),
              'gust': fld('gust', match=':GUST:surface:'), 'cape': fld('cape', match=':CAPE:surface:'), 'uh': fld('uh', match=':MXUPHL:5000-2000 m above ground:'),
              'apcp': fld('apcp', var='APCP', sum=True), 'snow': fld('snow', var='ASNOW', sum=True),
              'snow10': fld('snow10'), 'snowk': fld('snowk'), 'slr': fld('slr'), 'ice': fld('ice'), 'thick': fld('thick')}
    ov = {'mslp': ':MSLMA:mean sea level:', 'u': ':UGRD:10 m above ground:', 'v': ':VGRD:10 m above ground:'}
    def url(self, run, fh, idx=False):
        return '%s/hrrr.%s/conus/hrrr.t%sz.wrfsfcf%02d.grib2%s' % (self.B, run.strftime('%Y%m%d'), run.strftime('%H'), fh, '.idx' if idx else '')
    def wanted(self, now):
        hourly, ext = [], None
        for back in range(1, 13):
            run = now - dt.timedelta(hours=back)
            if len(hourly) < 4 and get(self.url(run, 18, True), text=True): hourly.append(run)
            if ext is None and run.hour % 6 == 0 and get(self.url(run, 48, True), text=True): ext = run
            if len(hourly) >= 4 and ext: break
        out = [(r, list(range(0, 19)), r.strftime('%Y%m%d%H')) for r in hourly]
        if ext: out.append((ext, list(range(0, 49)), ext.strftime('%Y%m%d%H') + 'x'))
        return out

class RRFS(Model):
    """NOAA's Rapid Refresh Forecast System (replaced the NAM in November 2026). The file names are found by listing the bucket."""
    key, name, res, attrib, step, group = 'rrfs', 'RRFS', '6 km shown · hourly · replaced the NAM in November 2026', 'NOAA/NCEP RRFS', 2, 'hires'
    B = 'https://noaa-rrfs-ops-pds.s3.amazonaws.com'
    fields = {'ptype': fld('ptype'), 'refc': fld('refc', match=':REFC:entire atmosphere'), 't2m': fld('t2m', match=':TMP:2 m above ground:'), 'dpt': fld('dpt', match=':DPT:2 m above ground:'),
              'gust': fld('gust', match=':GUST:surface:'), 'cape': fld('cape', match=':CAPE:surface:'), 'uh': fld('uh', match=':MXUPHL:5000-2000 m above ground:'),
              'apcp': fld('apcp', var='APCP', sum=True), 'snow': fld('snow', var='ASNOW', sum=True),
              'snow10': fld('snow10'), 'snowk': fld('snowk'), 'slr': fld('slr'), 'ice': fld('ice'), 'thick': fld('thick')}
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
    key, name, res, attrib, step, analysis, group = 'rtma', 'RTMA', '2.5 km analysis · hourly, last 24 hours', 'NOAA/NCEP RTMA', 2, True, 'analysis'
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
    key, name, res, attrib, step, group = 'nbm', 'NBM', '5 km shown · hourly to 48 h, then every 6 h', 'NOAA/NWS National Blend of Models', 2, 'regional'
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
    key, name, res, attrib, regrid, group = 'gfs', 'GFS', '25 km · every 3 h to 5 days, then 6 h to 16 days', 'NOAA/NCEP GFS', True, 'global'
    B = 'https://noaa-gfs-bdp-pds.s3.amazonaws.com'
    fields = {'ptype': fld('ptype'), 'refc': fld('refc', match=':REFC:entire atmosphere'), 't2m': fld('t2m', match=':TMP:2 m above ground:'), 'dpt': fld('dpt', match=':DPT:2 m above ground:'),
              'gust': fld('gust', match=':GUST:surface:'), 'tcdc': fld('tcdc', match=':TCDC:entire atmosphere:'), 'cape': fld('cape', match=':CAPE:surface:'),
              'apcp': fld('apcp', var='APCP', sum=True), 'snow10': fld('snow10'), 'snowk': fld('snowk'), 'slr': fld('slr'), 'ice': fld('ice'), 'thick': fld('thick')}
    ov = {'mslp': ':PRMSL:mean sea level:', 'u': ':UGRD:10 m above ground:', 'v': ':VGRD:10 m above ground:'}
    HOURS = list(range(0, 121, 3)) + list(range(126, 385, 6))
    def url(self, run, fh, idx=False):
        return '%s/gfs.%s/%s/atmos/gfs.t%sz.pgrb2.0p25.f%03d%s' % (self.B, run.strftime('%Y%m%d'), run.strftime('%H'), run.strftime('%H'), fh, '.idx' if idx else '')
    def wanted(self, now):
        out = []
        for back in range(3, 30):
            run = now - dt.timedelta(hours=back)
            if run.hour % 6 == 0 and get(self.url(run, 384, True), text=True): out.append((run, self.HOURS, run.strftime('%Y%m%d%H')))
            if len(out) >= 2: break
        return out


class RAP(Model):
    key, name, res, attrib, group = 'rap', 'RAP', '13 km · hourly', 'NOAA/NCEP Rapid Refresh', 'regional'
    B = 'https://noaa-rap-pds.s3.amazonaws.com'
    fields = {'ptype': fld('ptype'), 'refc': fld('refc', match=':REFC:entire atmosphere'), 't2m': fld('t2m', match=':TMP:2 m above ground:'), 'dpt': fld('dpt', match=':DPT:2 m above ground:'),
              'gust': fld('gust', match=':GUST:surface:'), 'cape': fld('cape', match=':CAPE:surface:'), 'apcp': fld('apcp', var='APCP', sum=True), 'snow': fld('snow', var='ASNOW', sum=True),
              'snow10': fld('snow10'), 'snowk': fld('snowk'), 'slr': fld('slr'), 'ice': fld('ice'), 'thick': fld('thick')}
    ov = {'mslp': ':MSLMA:mean sea level:', 'u': ':UGRD:10 m above ground:', 'v': ':VGRD:10 m above ground:'}
    def url(self, run, fh, idx=False):
        return '%s/rap.%s/rap.t%sz.awp130pgrbf%02d.grib2%s' % (self.B, run.strftime('%Y%m%d'), run.strftime('%H'), fh, '.idx' if idx else '')
    def wanted(self, now):
        hourly, ext = [], None
        for back in range(1, 12):
            run = now - dt.timedelta(hours=back)
            if len(hourly) < 2 and get(self.url(run, 21, True), text=True): hourly.append(run)
            if ext is None and run.hour % 6 == 3 and get(self.url(run, 51, True), text=True): ext = run
            if len(hourly) >= 2 and ext: break
        out = [(r, list(range(0, 22)), r.strftime('%Y%m%d%H')) for r in hourly if r != ext]
        if ext: out.append((ext, list(range(0, 52)), ext.strftime('%Y%m%d%H') + 'x'))
        return out

class GEFS(Model):
    key, name, res, attrib, regrid, group = 'gefs', 'GEFS mean', '50 km · average of 31 GFS runs · to 16 days', 'NOAA/NCEP Global Ensemble Forecast System', True, 'ens'
    B = 'https://noaa-gefs-pds.s3.amazonaws.com'
    fields = {'t2m': fld('t2m', match=':TMP:2 m above ground:'), 'tcdc': fld('tcdc', match=':TCDC:entire atmosphere:', any=True), 'apcp': fld('apcp', var='APCP', sum=True),
              'snow10': fld('snow10'), 'snowk': fld('snowk')}
    ov = {'mslp': ':PRMSL:mean sea level:', 'u': ':UGRD:10 m above ground:', 'v': ':VGRD:10 m above ground:'}
    HOURS = list(range(0, 241, 3)) + list(range(246, 385, 6))
    def url(self, run, fh, idx=False):
        h = run.strftime('%H'); return '%s/gefs.%s/%s/atmos/pgrb2ap5/geavg.t%sz.pgrb2a.0p50.f%03d%s' % (self.B, run.strftime('%Y%m%d'), h, h, fh, '.idx' if idx else '')
    def wanted(self, now):
        for back in range(4, 36):
            run = now - dt.timedelta(hours=back)
            if run.hour % 6 == 0 and get(self.url(run, 384, True), text=True): return [(run, self.HOURS, run.strftime('%Y%m%d%H'))]
        return []

class ECMWF(Model):
    threads = 4
    key, name, res, attrib, regrid, group = 'ecmwf', 'ECMWF', '25 km · every 3 h to 6 days, then 6 h to 15 days', 'ECMWF open data (CC BY 4.0)', True, 'global'
    path = 'ifs'
    B = EC_HOSTS[0]
    fields = {'ptype': fld('ptype', ec=True), 't2m': fld('t2m', param='2t'), 'dpt': fld('dpt', param='2d'), 'gust': fld('gust', param='10fg', first=3), 'tcdc': fld('tcdc', param='tcc'),
              'cape': fld('cape', name='Instability (most unstable CAPE)', param='mucape'), 'apcp': fld('apcp', param='tp', conv=lambda v: v * 39.3701, first=3, acc=True),
              'snow10': fld('snow10', first=3), 'snowk': fld('snowk', first=3), 'slr': fld('slr', first=3), 'ice': fld('ice', first=3), 'thick': fld('thick')}
    ov = {'mslp': 'msl', 'u': '10u', 'v': '10v'}
    HOURS = list(range(0, 145, 3)) + list(range(150, 361, 6))
    def url(self, run, fh, idx=False):
        d, h = run.strftime('%Y%m%d'), run.strftime('%H')
        return '%s/%s/%sz/%s/0p25/oper/%s%s0000-%dh-oper-fc.%s' % (self.B, d, h, self.path, d, h, fh, 'index' if idx else 'grib2')
    def wanted(self, now):
        out = []
        for back in range(5, 40):
            run = now - dt.timedelta(hours=back)
            if run.hour % 12 == 0 and get(self.url(run, self.HOURS[-1], True), text=True): out.append((run, self.HOURS, run.strftime('%Y%m%d%H')))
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
            if j.get('levtype') == 'pl' and j.get('param') == 'gh' and str(j.get('levelist')) in ('500', '1000'): rows['pl.z%s' % j['levelist']] = (j['_offset'], j['_offset'] + j['_length'] - 1)
        got = {}
        if 'thick' in self.fields and fh in self.show:
            for z in ('z500', 'z1000'):
                if 'pl.' + z in rows: got['thick.' + z] = ('one', rows['pl.' + z])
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


class AIFS(ECMWF):
    threads, inner = 4, 1
    def wanted(self, now): return super().wanted(now)[:1]  # one run keeps it under the time limit
    key, name, res, attrib, group, path = 'aifs', 'ECMWF-AIFS', '25 km · AI model · every 6 h to 15 days', 'ECMWF AIFS open data (CC BY 4.0)', 'global', 'aifs-single'
    fields = {'t2m': fld('t2m', param='2t'), 'dpt': fld('dpt', param='2d'), 'tcdc': fld('tcdc', param='tcc'), 'apcp': fld('apcp', param='tp', conv=lambda v: v * 39.3701, first=6, acc=True),
              'snow': fld('snow', name='Snowfall (model, 10:1)', param='sf', conv=lambda v: v * 393.701, first=6, swe10=True), 'snow10': fld('snow10', first=6), 'snowk': fld('snowk', first=6)}
    HOURS = list(range(0, 361, 6))

class MSC(Model):
    """Environment and Climate Change Canada models from the MSC Datamart: one GRIB2 file per field and hour."""
    regrid, threads, inner, group = True, 6, 5, 'regional'
    DD = 'https://dd.weather.gc.ca'
    base = {}
    def fname(self, run, fh, var):
        prod = self.prod
        if var.startswith('WEonG:'): prod, var = self.prod + '-WEonG', var[6:]
        return '%sT%sZ_MSC_%s_%s_%s_PT%03dH.grib2' % (run.strftime('%Y%m%d'), run.strftime('%H'), prod, var, self.gridname, fh)
    def url_of(self, run, fh, var):
        b = self.base.get(run, '%s/today/%s' % (self.DD, self.path))
        return '%s/%s/%03d/%s' % (b, run.strftime('%H'), fh, self.fname(run, fh, var))
    def find_base(self, run):
        for b in ('%s/today/%s' % (self.DD, self.path), '%s/%s/WXO-DD/%s' % (self.DD, run.strftime('%Y%m%d'), self.path)):
            self.base[run] = b
            if get(self.url_of(run, self.last, self.v['t2m']), rng=(0, 100)): return True
        return False
    def wanted(self, now):
        for back in range(3, 30):
            run = now - dt.timedelta(hours=back)
            if run.hour % self.every == 0 and self.find_base(run): return [(run, self.HOURS, run.strftime('%Y%m%d%H'))]
        log(self.name, 'nothing found, tried', self.url_of(now - dt.timedelta(hours=12 - (now.hour % 12)), self.last, self.v['t2m']))
        return []
    def locate(self, run, fh):
        got = {}
        for k, f in self.fields.items():
            if (f.get('first') is not None and fh < f['first']): continue
            if k in self.v: got[k] = ('url', self.url_of(run, fh, self.v[k]))
        if fh >= 1 or fh in self.show:
            for k, var in self.acc.items(): got['acc.' + k] = ('url', self.url_of(run, fh, var))
            for lev in KLEV:
                if self.tlev: got['lazy.t%d' % lev] = ('url', self.url_of(run, fh, self.tlev % lev))
            if self.v.get('psfc'): got['lazy.psfc'] = ('url', self.url_of(run, fh, self.v['psfc']))
            got['lazy.t2'] = ('url', self.url_of(run, fh, self.v['t2m']))
        if fh in self.show:
            for p, var in self.ovv.items(): got['ov.' + p] = ('url', self.url_of(run, fh, var))
        return got

GEM_FIELDS = {'ptype': fld('ptype'), 't2m': fld('t2m'), 'dpt': fld('dpt'), 'gust': fld('gust'), 'tcdc': fld('tcdc'), 'cape': fld('cape'), 'apcp': fld('apcp', first=1),
              'snow10': fld('snow10'), 'snowk': fld('snowk')}
class GDPS(MSC):
    key, name, res, attrib, group = 'gdps', 'GDPS', '15 km · Canadian global · every 3 h to 6 days, then 6 h to 10 days', 'Environment and Climate Change Canada (GDPS)', 'global'
    path, prod, gridname, every, last = 'model_gdps/15km', 'GDPS', 'LatLon0.15', 12, 240
    HOURS = list(range(0, 145, 3)) + list(range(150, 241, 6)); fields = dict(GEM_FIELDS, apcp=fld('apcp', first=3))
    v = {'t2m': 'AirTemp_AGL-2m', 'dpt': 'DewPoint_AGL-2m', 'gust': 'WindGust_AGL-10m', 'tcdc': 'TotalCloudCover_Sfc', 'cape': 'CAPE_Sfc', 'apcp': 'Precip-Accum_Sfc', 'psfc': 'Pressure_Sfc'}
    acc = {'snow': 'Snow-Accum_Sfc', 'rain': 'Rain-Accum_Sfc', 'frz': 'FreezingRain-Accum_Sfc', 'sleet': 'IcePellets-Accum_Sfc'}
    tlev = 'AirTemp_IsbL-%04d'; ovv = {'mslp': 'Pressure_MSL', 'u': 'WindU_AGL-10m', 'v': 'WindV_AGL-10m'}
class RDPS(MSC):
    key, name, res, attrib = 'rdps', 'RDPS', '10 km · Canadian regional · to 3½ days', 'Environment and Climate Change Canada (RDPS)'
    path, prod, gridname, every, last, target = 'model_rdps/10km', 'RDPS', 'RLatLon0.09', 6, 84, FW6
    HOURS = list(range(0, 49)) + list(range(51, 85, 3)); fields = GEM_FIELDS
    v = GDPS.v; acc = GDPS.acc; tlev = GDPS.tlev; ovv = {'mslp': 'Pressure_MSL'}
class HRDPS(MSC):
    key, name, res, attrib, group = 'hrdps', 'HRDPS', '2.5 km · Canadian high resolution · to 48 h (southern Canada and the northern and central US)', 'Environment and Climate Change Canada (HRDPS)', 'hires'
    path, prod, gridname, every, last, target = 'model_hrdps/continental/2.5km', 'HRDPS', 'RLatLon0.0225', 6, 48, FW3
    HOURS = list(range(0, 49)); fields = GEM_FIELDS
    v = {'t2m': 'TMP_AGL-2m', 'dpt': 'DPT_AGL-2m', 'gust': 'GUST_AGL-10m', 'tcdc': 'TCDC_Sfc', 'cape': 'CAPE_Sfc', 'apcp': 'APCP_Sfc', 'psfc': 'PRES_Sfc'}
    acc = {'snow': 'WEonG:WEASN_Sfc', 'rain': 'WEonG:WEARN_Sfc', 'frz': 'WEonG:WEAFR_Sfc', 'sleet': 'WEonG:WEAPE_Sfc'}
    tlev = 'TMP_ISBL_%04d'; ovv = {'mslp': 'PRMSL_MSL'}

class UKMET(Model):
    """Met Office global model (NetCDF, one file per field and step) from its AWS open data."""
    key, name, res, attrib, regrid, nc, threads, group = 'ukmet', 'UKMET', '10 km · Met Office global · every 3 h to 3 days, then 6 h to 7 days', 'Met Office global model (open data)', True, True, 6, 'global'
    inner = 4
    B = 'https://met-office-atmospheric-model-data.s3.eu-west-2.amazonaws.com'
    fields = {'ptype': fld('ptype'), 't2m': fld('t2m'), 'dpt': fld('dpt'), 'gust': fld('gust'), 'tcdc': fld('tcdc'), 'cape': fld('cape'), 'apcp': fld('apcp', conv=lambda v: v / 25.4, first=1, stepacc=True), 'snow10': fld('snow10')}
    v = {'t2m': 'temperature_at_screen_level', 'dpt': 'temperature_of_dew_point_at_screen_level', 'gust': 'wind_gust_at_10m', 'tcdc': 'cloud_amount_of_total_cloud', 'cape': 'CAPE_surface'}
    files = {}
    def run_id(self, run): return run.strftime('%Y%m%dT%H%MZ')
    def listing(self, run):
        rid = self.run_id(run)
        if rid in self.files: return self.files[rid]
        keys, tok = [], None
        for _ in range(40):
            u = self.B + '/?list-type=2&max-keys=1000&prefix=global-deterministic-10km/%s/' % rid + ('&continuation-token=' + urllib.request.quote(tok, safe='') if tok else '')
            x = get(u, text=True) or ''; keys += re.findall(r'<Key>([^<]+)</Key>', x); m = re.search(r'<NextContinuationToken>([^<]+)</NextContinuationToken>', x)
            if not m: break
            tok = m.group(1)
        self.files[rid] = {k.rsplit('/', 1)[-1] for k in keys}; return self.files[rid]
    def fn(self, run, fh, var): return '%s-PT%04dH00M-%s.nc' % (self.run_id(run + dt.timedelta(hours=fh)), fh, var)  # files are named by valid time
    def url_of(self, run, fh, var): return '%s/global-deterministic-10km/%s/%s' % (self.B, self.run_id(run), self.fn(run, fh, var))
    def wanted(self, now):
        for back in range(4, 40):
            run = now - dt.timedelta(hours=back)
            if run.hour % 12: continue
            have = self.listing(run)
            steps = sorted({int(m) for m in (re.search(r'-PT(\d{4})H00M-', f).group(1) for f in have if re.search(r'-PT(\d{4})H00M-', f))})
            if steps and steps[-1] >= 144:
                hrs = [h for h in steps if (h <= 72 and h % 3 == 0) or (h > 72 and h % 6 == 0)]
                self.gap = {h: h - p for p, h in zip(hrs, hrs[1:])}; return [(run, hrs, run.strftime('%Y%m%d%H'))]
        return []
    def locate(self, run, fh):
        have = self.listing(run); got = {}
        def add(k, var):
            if self.fn(run, fh, var) in have: got[k] = ('url', self.url_of(run, fh, var))
        for k, var in self.v.items(): add(k, var)
        g = self.gap.get(fh)
        if g:
            add('apcp', 'precipitation_accumulation-PT%02dH' % g)
            for step in (3, 1):  # otherwise add up the shorter amounts that cover the gap
                if 'apcp' in got or g % step: continue
                var = 'precipitation_accumulation-PT%02dH' % step; hs = list(range(fh - g + step, fh + 1, step))
                if all(self.fn(run, h, var) in have for h in hs): got['apcp'] = ('urls', [self.url_of(run, h, var) for h in hs])
        add('rate.snow', 'snowfall_rate'); add('rate.all', 'precipitation_rate')
        if fh in self.show: add('ov.mslp', 'pressure_at_mean_sea_level')
        return got

class ICON(Model):
    """DWD ICON global model (13 km triangle grid) from DWD open data: one GRIB2 file per field and hour."""
    key, name, res, attrib, regrid, threads, inner, group = 'icon', 'ICON', '13 km · German global model · every 3 h to 3 days, then 6 h to 7½ days', 'Deutscher Wetterdienst (ICON, CC BY 4.0)', True, 5, 5, 'global'
    B = 'https://opendata.dwd.de/weather/nwp/v1/m/icon/p'
    HOURS = list(range(0, 79, 3)) + list(range(84, 181, 6))
    fields = {'ptype': fld('ptype'), 't2m': fld('t2m'), 'dpt': fld('dpt'), 'gust': fld('gust', first=3), 'tcdc': fld('tcdc'), 'cape': fld('cape', name='Instability (mixed-layer CAPE)'),
              'apcp': fld('apcp', first=3), 'snow10': fld('snow10', first=3)}
    v = {'t2m': 'T_2M', 'dpt': 'TD_2M', 'gust': 'VMAX_10M', 'tcdc': 'CLCT', 'cape': 'CAPE_ML', 'apcp': 'TOT_PREC'}
    _ll = {}
    def url_of(self, run, fh, var): return '%s/%s/r/%s%%3A00/s/PT%03dH00M.grib2' % (self.B, var, run.strftime('%Y-%m-%dT%H'), fh)
    def wanted(self, now):
        for back in range(4, 40):
            run = now - dt.timedelta(hours=back)
            if run.hour % 12 == 0 and get(self.url_of(run, self.HOURS[-1], 'T_2M'), rng=(0, 100)): return [(run, self.HOURS, run.strftime('%Y%m%d%H'))]
        return []
    def coords(self, run):
        if run not in self._ll:
            la, lo = (pygrib.fromstring(get(self.url_of(run, 0, n))).values.astype('float64') for n in ('CLAT', 'CLON'))
            if np.nanmax(np.abs(la)) < 3.2: la, lo = np.degrees(la), np.degrees(lo)  # radians in some files
            self._ll[run] = (la, lo)
        return self._ll[run]
    def locate(self, run, fh):
        got = {}
        for k, f in self.fields.items():
            if (f.get('first') is not None and fh < f['first']): continue
            if k in self.v: got[k] = ('url', self.url_of(run, fh, self.v[k]))
        if fh >= 3:
            got['acc.snow'] = ('urls', [self.url_of(run, fh, 'SNOW_GSP'), self.url_of(run, fh, 'SNOW_CON')])
            got['acc.rain'] = ('urls', [self.url_of(run, fh, 'RAIN_GSP'), self.url_of(run, fh, 'RAIN_CON')])
        if fh in self.show: got['ov.mslp'] = ('url', self.url_of(run, fh, 'PMSL'))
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
        s = max(1, int(round(12000 / dx))); raw = mslp[::s, ::s] / 100.0; bad = ~np.isfinite(raw)
        p = box(np.where(bad, np.nanmean(raw) if np.isfinite(raw).any() else 1013.0, raw), 3)
        if bad.any(): bad = box(bad.astype('float32'), 5) > 0  # stay away from the edge of a model that does not cover the whole map
        gen = contourpy.contour_generator(z=p); lines = []
        lo, hi = int(np.nanmin(p) // 4 * 4), int(np.nanmax(p) // 4 * 4 + 4)
        for lev in range(lo, hi + 1, 4):
            for seg0 in gen.lines(lev):
                pieces, cur = [], []
                for xy in seg0:
                    if bad.any() and bad[min(bad.shape[0] - 1, int(round(xy[1]))), min(bad.shape[1] - 1, int(round(xy[0])))]:
                        if cur: pieces.append(cur); cur = []
                    else: cur.append(xy)
                if cur: pieces.append(cur)
                for seg in pieces:
                    if len(seg) < 6: continue
                    seg = seg[::2] if len(seg) > 40 else seg
                    lines.append([lev, [round(float(c) * s, 1) for xy in seg for c in xy]])
        out['p'] = lines
    if u is not None and v is not None:
        s = max(1, int(round(50000 / dx))); uu = np.nan_to_num(u[::s, ::s] * 1.94384); vv = np.nan_to_num(v[::s, ::s] * 1.94384)
        out['w'] = {'s': s, 'nx': int(uu.shape[1]), 'ny': int(uu.shape[0]), 'u': np.round(uu).astype(int).ravel().tolist(), 'v': np.round(vv).astype(int).ravel().tolist()}
    return out

POINTS = json.load(open(os.path.join(HERE, 'points.json')))
PT_KEYS = ['t2m', 'dpt', 'gust', 'apcp', 'snow', 'snow10', 'snowk', 'tcdc', 'cape', 'ptype', 'wind', 'slr', 'ice', 'thick']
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
        res = M.fetch(run, fh, loc)
        if os.environ.get('MLDEBUG'): log(M.name, 'hour', fh, 'found', len(loc), 'got', len(res), sorted(set(loc) - set(res))[:6])
        return fh, res, loc
    snowf = [k for k, f in M.fields.items() if f.get('kind') == 'snowacc']; snow_tot = {}; ap_prev = [None]; acc_prev = {}; step_tot = [0.0]; ice_tot = [0.0]; sw_prev = [None]; prev_fh = [None]
    def decode(data, near=False):
        if getattr(M, 'nc', False): vals, la, lo = nc_values(data); g = None
        else: g = pygrib.fromstring(data); vals = g.values; la = lo = None
        if M.regrid:
            if rg[0] is None:
                if hasattr(M, 'coords'): la, lo = M.coords(run); rg[0] = Regrid(la, lo, getattr(M, 'target', FW12), points=True)
                else:
                    if la is None: la, lo = g.latlons()
                    rg[0] = Regrid(la, lo, getattr(M, 'target', FW12))
            if not grid: grid.update(rg[0].T)
            return (rg[0].nearest(vals) if near else rg[0](vals)), g
        if not grid:
            gt = str(g['gridType']) if g.valid_key('gridType') else 'lambert'
            if gt != 'lambert': raise RuntimeError('grid type ' + gt + ' is not supported yet')
            grid.update(grid_of(g, M.step))
        v = np.ma.filled(g.values.astype('float32'), np.nan)
        return (v[::M.step, ::M.step] if M.step > 1 else v), g
    def sample(k, fh, arr):
        if pix[0] is None: pix[0] = point_ix(grid)
        i, j, ok = pix[0]; vals = arr[j, i]
        rnd = {'apcp': 100, 'snow': 10, 'snow10': 10, 'snowk': 10, 'ice': 100}.get(k, 1)
        series[k][fh] = [None if (not o or not np.isfinite(x)) else int(round(float(x) * rnd)) for x, o in zip(vals, ok)]
    with ThreadPoolExecutor(getattr(M, 'threads', 8)) as ex:
        for fh, res, loc in ex.map(job, fetch_hours):  # in hour order, so running totals add up
            parts = {}; hold = {}; ap_now = None; t2_now = None; sw_now = None; gap = fh - prev_fh[0] if prev_fh[0] is not None else None; prev_fh[0] = fh
            for key, data in res.items():
                if key.startswith('ov.') or '.' in key or key in ('ecptype', 'ecrate'): parts[key] = data; continue
                if key == 'apcp' and M.fields['apcp'].get('stepacc'):  # an amount for the last step: add it to the running total
                    v = sum(np.nan_to_num(decode(x)[0], nan=0.0) for x in data) if isinstance(data, list) else np.nan_to_num(decode(data)[0], nan=0.0); step_tot[0] = step_tot[0] + v; arr = M.fields['apcp']['conv'](step_tot[0]); ap_now = arr
                    if fh in M.show: save_idx(to_idx(arr, M.fields['apcp']), M.fields['apcp']['colors'], os.path.join(base, 'apcp', '%02d.png' % fh)); made['apcp'].append(fh); sample('apcp', fh, arr)
                    continue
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
                if key in ('t2m', 'dpt'): hold[key] = arr
                if key == 'snow' and f.get('swe10'): sw_now = arr / 10.0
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
            if any(k.startswith('acc.') for k in parts):  # Canadian models: running totals of rain, snow, freezing rain and ice pellets
                incs = {}
                for k2 in ('rain', 'snow', 'sleet', 'frz'):
                    if 'acc.' + k2 not in parts: continue
                    d2 = parts['acc.' + k2]
                    v = sum(np.nan_to_num(decode(x)[0], nan=0.0) for x in d2) if isinstance(d2, list) else np.nan_to_num(decode(d2)[0], nan=0.0); incs[k2] = np.clip(v - acc_prev.get(k2, 0), 0, None); acc_prev[k2] = v
                if incs:
                    tot = sum(incs.values()); pos = tot > 0.01
                    for k2, v in incs.items(): pt[k2] = np.where(pos, v / np.maximum(tot, 1e-6), 0.0)
                    if 'snow' in incs: pt['_swe'] = incs['snow'] / 25.4
                    if gap:
                        b = np.digitize(tot / gap, [0.1, 1.0, 2.5, 5.0, 10.0]); t = np.zeros(tot.shape, 'uint8')
                        for code, k2 in ((1, 'snow'), (2, 'sleet'), (3, 'frz')):
                            if k2 in pt: t[pt[k2] >= 0.5] = code
                        pt['_ecidx'] = np.where(b > 0, 1 + t * 5 + (b - 1), 0)
            if 'rate.all' in parts:  # Met Office: share of the precipitation rate that is snow
                ra, _ = decode(parts['rate.all']); ra = np.nan_to_num(ra) * 3600.0
                rs = decode(parts['rate.snow'])[0] * 3600.0 if 'rate.snow' in parts else np.zeros_like(ra); rs = np.nan_to_num(rs)
                pt['snow'] = np.where(ra > 0.01, np.clip(rs / np.maximum(ra, 1e-6), 0, 1), 0.0); pt['rain'] = np.where(ra > 0.01, 1 - pt['snow'], 0.0)
                b = np.digitize(ra, [0.1, 1.0, 2.5, 5.0, 10.0]); pt['_ecidx'] = np.where(b > 0, 1 + (pt['snow'] >= 0.5) * 5 + (b - 1), 0)
            # snowfall and ice built from each hour's new precipitation
            ratio_map = None; new_ice = None
            if snowf and ap_now is not None:
                inc = np.clip(ap_now - (ap_prev[0] if ap_prev[0] is not None else 0), 0, None); ap_prev[0] = ap_now
                if 'ice' in M.fields and pt.get('frz') is not None and {'t2m', 'dpt'} <= set(hold):
                    tot = sum(np.nan_to_num(pt[k2]) for k2 in ('rain', 'snow', 'sleet', 'frz') if pt.get(k2) is not None)
                    liq = inc * np.where(tot > 0, np.nan_to_num(pt['frz']) / np.maximum(tot, 1e-6), 0.0); hrs = max(1, gap or 1)
                    kt = np.zeros(inc.shape, 'float32')
                    if np.any(liq > 0.001) and 'ov.u' in parts and 'ov.v' in parts: kt = np.nan_to_num(np.hypot(decode(parts['ov.u'])[0], decode(parts['ov.v'])[0]) * 1.94384)
                    new_ice = np.where(liq > 0.001, liq * fram_ilr(liq / hrs, np.nan_to_num(wet_bulb_c(hold['t2m'], hold['dpt'])), kt), 0.0)
                frac = snow_frac(pt)
                if sw_now is not None: swi = np.clip(sw_now - (sw_prev[0] if sw_prev[0] is not None else 0), 0, None); sw_prev[0] = sw_now
                else: swi = pt.get('_swe')
                if frac is not None or swi is not None:
                    sw = swi if swi is not None else inc * frac; ratio = None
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
                    if ratio is not None: ratio_map = np.where(sw > 0.001, ratio, np.nan)
                    for k in snowf:
                        r = (ratio if ratio is not None else 10.0) if M.fields[k].get('kuchera') else 10.0
                        snow_tot[k] = snow_tot.get(k, 0) + sw * r
                        if fh in M.show and (M.fields[k].get('first') is None or fh >= M.fields[k]['first']):
                            arr = np.asarray(snow_tot[k], dtype='float32') + np.zeros(inc.shape, 'float32')
                            save_idx(to_idx(arr, M.fields[k]), M.fields[k]['colors'], os.path.join(base, k, '%02d.png' % fh)); made[k].append(fh); sample(k, fh, arr)
            if new_ice is not None: ice_tot[0] = ice_tot[0] + new_ice
            if fh not in M.show: continue
            def put(k, arr):
                f = M.fields[k]; save_idx(to_idx(arr, f), f['colors'], os.path.join(base, k, '%02d.png' % fh)); made[k].append(fh); sample(k, fh, arr)
            if grid and 'ice' in M.fields and fh >= M.fields['ice'].get('first', 0) and new_ice is not None: put('ice', np.asarray(ice_tot[0], 'float32'))
            if grid and 'slr' in M.fields and fh >= M.fields['slr'].get('first', 0) and ap_now is not None: put('slr', np.asarray(ratio_map if ratio_map is not None else np.full(ap_now.shape, np.nan), 'float32'))
            if 'thick.z500' in parts and 'thick.z1000' in parts: put('thick', (decode(parts['thick.z500'])[0] - decode(parts['thick.z1000'])[0]) / 10.0)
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
    meta = {'v': 2, 'model': M.name, 'group': getattr(M, 'group', 'global'), 'res': M.res, 'attrib': M.attrib, 'analysis': bool(getattr(M, 'analysis', False)), 'made': dt.datetime.now(dt.timezone.utc).strftime('%Y-%m-%dT%H:%M:%SZ'), 'grid': grid, 'runs': runs,
            'fields': {k: {kk: f[kk] for kk in ('name', 'unit', 'edges', 'colors', 'clear', 'labels', 'groups') if kk in f} for k, f in M.fields.items()}}
    with open(os.path.join(root, 'latest.json'), 'w') as fp: json.dump(meta, fp, separators=(',', ':'))
    return True

def write_index(out):
    """models.json: every model that has maps, in display order, with its group."""
    with open(os.path.join(out, 'models.json'), 'w') as fp: json.dump([{'key': k, 'name': MODELS[k].name, 'res': MODELS[k].res, 'analysis': bool(getattr(MODELS[k], 'analysis', False)), 'group': getattr(MODELS[k], 'group', 'global')} for k in MODELS if os.path.exists(os.path.join(out, k, 'latest.json'))], fp)
MODELS = {'rtma': RTMA, 'hrrr': HRRR, 'rrfs': RRFS, 'hrdps': HRDPS, 'rap': RAP, 'nbm': NBM, 'rdps': RDPS, 'gfs': GFS, 'ecmwf': ECMWF, 'aifs': AIFS, 'gdps': GDPS, 'icon': ICON, 'ukmet': UKMET, 'gefs': GEFS}
def main():
    now = dt.datetime.now(dt.timezone.utc).replace(minute=0, second=0, microsecond=0); changed = False
    only = os.environ.get('MODELS', '').split(',') if os.environ.get('MODELS') else list(MODELS)
    for key in only:
        try: changed = do_model(MODELS[key](), now) or changed
        except Exception as e:
            import traceback; log(key, 'failed:', repr(e)); log(traceback.format_exc()[-1500:])
    with open(os.path.join(OUT, 'points.json'), 'w') as fp: json.dump(POINTS, fp, separators=(',', ':'))
    write_index(OUT)
    if not changed: open(os.path.join(OUT, 'SKIP'), 'w').close(); log('Nothing new')
    return 0

if __name__ == '__main__':
    rc = 1
    try: rc = main()
    finally:
        os.makedirs(OUT, exist_ok=True)
        with open(os.path.join(OUT, 'log.txt'), 'w') as fp: fp.write('\n'.join(LOG) + '\n')
    sys.exit(rc)
