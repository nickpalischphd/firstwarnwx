"""Live radar and satellite frames for the First Warn builders.
Radar: IEM NEXRAD N0Q national mosaic (every 5 min), recoloured to the Model Lab radar colours.
Satellite: GOES-East GeoColor and clean infrared from NASA GIBS (every 10 min).
Water vapor: GOES-East band 9 straight from NOAA's public files (about 5 minutes behind), colored for First Warn.
Everything is written on one lat/lon grid with a manifest, live.json."""
import io, json, os, sys, datetime as dt, concurrent.futures as cf
import numpy as np, requests
from PIL import Image

OUT = sys.argv[1] if len(sys.argv) > 1 else 'out'
W, S, E, N = -132.0, 19.0, -58.0, 55.0          # lower 48 with room for the corners of a national map
RES = 0.025                                       # about 2.5 km
NX, NY = int(round((E - W) / RES)), int(round((N - S) / RES))
UA = {'User-Agent': 'FirstWarnWeather/1.0 (firstwarnwx.com)'}
REFC_EDGES = [10, 15, 20, 25, 30, 35, 40, 45, 50, 55, 60, 65, 70]
REFC_COLORS = ['#9be3a5', '#4fc46a', '#1e9a3f', '#0f6e2c', '#f2e14a', '#f2b53a', '#ef7d22', '#e2401f', '#b8162a', '#d23ca8', '#9b30c8', '#e9d8ff', '#ffffff']
now = dt.datetime.now(dt.timezone.utc).replace(second=0, microsecond=0)
iso = lambda t: t.strftime('%Y-%m-%dT%H:%M:00Z')

def get(url, timeout=40):
    for _ in range(3):
        try:
            r = requests.get(url, headers=UA, timeout=timeout)
            if r.status_code == 200 and r.content: return r.content
            if r.status_code == 404: return None
        except requests.RequestException: pass
    return None

def save_idx(idx, colors, fn):
    img = Image.fromarray(idx.astype('uint8'), 'P')
    pal = [0, 0, 0] + [int(h[i:i + 2], 16) for h in colors for i in (1, 3, 5)]
    img.putpalette(pal + [0] * (768 - len(pal))); img.save(fn, optimize=False, transparency=0, compress_level=6)

# ---------------- radar ----------------
def radar_world():
    w = get('https://mesonet.agron.iastate.edu/data/gis/images/4326/USCOMP/n0q_0.wld')
    if w:
        v = [float(x) for x in w.decode().split()[:6]]
        return v[0], -abs(v[3]), v[4], v[5]       # dx, dy, west centre, north centre
    return 0.005, -0.005, -126.0 + 0.0025, 50.0 - 0.0025
def radar_frame(t, world):
    url = t.strftime('https://mesonet.agron.iastate.edu/archive/data/%Y/%m/%d/GIS/uscomp/n0q_%Y%m%d%H%M.png')
    b = get(url)
    if not b: return None
    im = Image.open(io.BytesIO(b))
    if im.mode != 'P': im = im.convert('P')
    a = np.asarray(im)                              # colour index; dBZ = index * 0.5 - 32.5, 0 = no data
    dx, dy, x0, y0 = world
    lon = W + (np.arange(NX) + 0.5) * RES; lat = N - (np.arange(NY) + 0.5) * RES
    ci = np.clip(np.round((lon - x0) / dx).astype(int), 0, a.shape[1] - 1); rj = np.clip(np.round((lat - y0) / dy).astype(int), 0, a.shape[0] - 1)
    # take the strongest echo in each output cell so thin lines of storms survive the smaller grid
    k = max(1, int(round(RES / dx))); best = np.zeros((NY, NX), 'uint8')
    for oy in range(k):
        for ox in range(k):
            sub = a[np.clip(rj + oy - k // 2, 0, a.shape[0] - 1)][:, np.clip(ci + ox - k // 2, 0, a.shape[1] - 1)]
            best = np.maximum(best, sub)
    dbz = best.astype('float32') * 0.5 - 32.5; dbz[(best == 0) | (dbz < 15)] = np.nan
    # drop lone specks (ground clutter, birds, bugs): keep echoes with at least 3 echo neighbours
    m = ~np.isnan(dbz); p = np.pad(m, 1); nb = sum(p[1 + dy:p.shape[0] - 1 + dy, 1 + dx:p.shape[1] - 1 + dx] for dy in (-1, 0, 1) for dx in (-1, 0, 1)) - m
    dbz[m & (nb < 3)] = np.nan
    idx = np.digitize(dbz, REFC_EDGES).astype('uint8'); idx[np.isnan(dbz)] = 0
    return idx

# ---------------- satellite ----------------
SAT = {'geocolor': ('GOES-East_ABI_GeoColor', 'image/jpeg', 'jpg'), 'ir': ('GOES-East_ABI_Band13_Clean_Infrared', 'image/jpeg', 'jpg')}
def sat_frame(layer, fmt, t):
    url = ('https://gibs.earthdata.nasa.gov/wms/epsg4326/best/wms.cgi?SERVICE=WMS&REQUEST=GetMap&VERSION=1.1.1&STYLES=&SRS=EPSG:4326'
           f'&LAYERS={layer}&BBOX={W},{S},{E},{N}&WIDTH={NX}&HEIGHT={NY}&FORMAT={fmt}&TRANSPARENT=TRUE&TIME={iso(t)}')
    b = get(url, 60)
    if not b or b[:5] == b'<?xml': return None
    try: im = Image.open(io.BytesIO(b)); im.load()
    except Exception: return None
    a = np.asarray(im.convert('RGBA'))
    if a[..., 3].mean() < 20 or a[..., :3].std() < 4: return None   # empty picture: that time is not ready yet
    return im

# ---------------- water vapor ----------------
# NOAA's own numbers (cloud-top and moisture temperature), so there are no labels or map lines baked in
S3 = 'https://noaa-goes19.s3.amazonaws.com/'
WVC = [(185, '#ffffff'), (200, '#7de8b0'), (210, '#19b88a'), (220, '#1b7fd6'), (230, '#86c5f5'), (238, '#f4f8fc'), (246, '#a9b4c2'), (253, '#5d6878'), (258, '#2a3140'), (263, '#6b3a16'), (270, '#c96a16'), (278, '#f2b33a'), (290, '#fff0b8')]
def wv_list(hours=4):
    import re
    out = {}
    for k in range(hours):
        t = now - dt.timedelta(hours=k); b = get(S3 + '?list-type=2&prefix=' + t.strftime('ABI-L2-CMIPC/%Y/%j/%H/OR_ABI-L2-CMIPC-M6C09_'))
        for key in re.findall(r'<Key>([^<]+)</Key>', (b or b'').decode()):
            m = re.search(r'_s(\d{4})(\d{3})(\d{2})(\d{2})', key)
            if m: out[dt.datetime.strptime(''.join(m.groups()), '%Y%j%H%M').replace(tzinfo=dt.timezone.utc)] = key
    return out
def wv_index(ds):
    """which satellite pixel sits at each spot of our lat/lon grid (GOES-R fixed grid, product guide section 5.1.2.8)"""
    p = ds['goes_imager_projection']; H = float(p.perspective_point_height) + float(p.semi_major_axis); a, b, lo0 = float(p.semi_major_axis), float(p.semi_minor_axis), np.radians(float(p.longitude_of_projection_origin))
    lon = np.radians(W + (np.arange(NX) + 0.5) * RES)[None, :]; lat = np.radians(N - (np.arange(NY) + 0.5) * RES)[:, None]; e2 = (a * a - b * b) / (a * a)
    pc = np.arctan(b * b / (a * a) * np.tan(lat)); rc = b / np.sqrt(1 - e2 * np.cos(pc) ** 2); sx = H - rc * np.cos(pc) * np.cos(lon - lo0); sy = -rc * np.cos(pc) * np.sin(lon - lo0); sz = rc * np.sin(pc) * np.ones_like(lon)
    x = np.arcsin(-sy / np.sqrt(sx * sx + sy * sy + sz * sz)); y = np.arctan(sz / sx); X, Y = np.asarray(ds['x'][:], 'float64'), np.asarray(ds['y'][:], 'float64')
    return (x - X[0]) / (X[1] - X[0]), (y - Y[0]) / (Y[1] - Y[0])
def wv_frame(key, cache={}):
    import netCDF4
    raw = get(S3 + key, 90)
    if not raw: return None
    ds = netCDF4.Dataset('m', memory=raw); v = np.ma.filled(ds['CMI'][:].astype('float32'), np.nan)
    if 'ij' not in cache: cache['ij'] = wv_index(ds)
    fx, fy = cache['ij']; ny, nx = v.shape; ok = (fx >= 0) & (fx < nx - 1.001) & (fy >= 0) & (fy < ny - 1.001); x0 = np.clip(fx, 0, nx - 2).astype(int); y0 = np.clip(fy, 0, ny - 2).astype(int); wx = np.clip(fx, 0, nx - 1.001) - x0; wy = np.clip(fy, 0, ny - 1.001) - y0
    t = (v[y0, x0] * (1 - wx) + v[y0, x0 + 1] * wx) * (1 - wy) + (v[y0 + 1, x0] * (1 - wx) + v[y0 + 1, x0 + 1] * wx) * wy; ok &= np.isfinite(t)
    if ok.mean() < 0.6: return None
    T = np.array([c[0] for c in WVC], 'float32'); C = np.array([[int(c[1][i:i + 2], 16) for i in (1, 3, 5)] for c in WVC], 'float32'); t = np.where(ok, t, 256)
    return Image.fromarray(np.stack([np.interp(t, T, C[:, i]) for i in range(3)], -1).round().astype('uint8'))
def water_vapor(man):
    L = wv_list(); ts = sorted(L, reverse=True)
    if not ts: print('wv none'); return
    pick = []
    for k in range(7):  # every 20 minutes for 2 hours, newest first
        w = ts[0] - dt.timedelta(minutes=20 * k); t = min(ts, key=lambda q: abs((q - w).total_seconds()))
        if abs((t - w).total_seconds()) <= 400 and t not in pick: pick.append(t)
    fr = []
    for t in pick:
        try: im = wv_frame(L[t])
        except Exception as e: print('wv', t, repr(e)[:120]); continue
        if im is None: continue
        fn = t.strftime('wv_%Y%m%d%H%M.jpg'); im.save(f'{OUT}/sat/{fn}', quality=84); fr.append({'t': iso(t), 'f': 'sat/' + fn})
    if fr: man['layers']['wv'] = {'name': 'Satellite (water vapor)', 'kind': 'rgb', 'credit': 'NOAA GOES-East', 'frames': sorted(fr, key=lambda g: g['t'])}
    print('wv', len(fr))

def main():
    os.makedirs(f'{OUT}/radar', exist_ok=True); os.makedirs(f'{OUT}/sat', exist_ok=True)
    man = {'v': 1, 'made': iso(now), 'grid': {'w': W, 's': S, 'e': E, 'n': N, 'nx': NX, 'ny': NY, 'res': RES}, 'layers': {}}
    # radar: the last 2 hours every 10 minutes, newest first found
    world = radar_world(); base = now - dt.timedelta(minutes=now.minute % 5)
    tries = [base - dt.timedelta(minutes=5 * k) for k in range(0, 30)]
    def rjob(t):
        idx = radar_frame(t, world)
        if idx is None: return None
        fn = t.strftime('n0q_%Y%m%d%H%M.png'); save_idx(idx, REFC_COLORS, f'{OUT}/radar/{fn}'); return {'t': iso(t), 'f': 'radar/' + fn}
    with cf.ThreadPoolExecutor(6) as ex: got = [g for g in ex.map(rjob, tries[:4]) if g]
    if got:
        newest = max(dt.datetime.strptime(g['t'], '%Y-%m-%dT%H:%M:00Z') for g in got).replace(tzinfo=dt.timezone.utc)
        rest = [newest - dt.timedelta(minutes=10 * k) for k in range(1, 13)]
        with cf.ThreadPoolExecutor(6) as ex: got += [g for g in ex.map(rjob, rest) if g]
        keep = {}; [keep.setdefault(g['t'], g) for g in got]
        fr = sorted(keep.values(), key=lambda g: g['t'])
        # thin to one frame every 10 minutes, always keeping the newest
        out, last = [], None
        for g in reversed(fr):
            t = dt.datetime.strptime(g['t'], '%Y-%m-%dT%H:%M:00Z')
            if last is None or (last - t).total_seconds() >= 590: out.append(g); last = t
            else: os.remove(f"{OUT}/{g['f']}")
        man['layers']['radar'] = {'name': 'Radar', 'kind': 'index', 'colors': REFC_COLORS, 'edges': REFC_EDGES, 'unit': 'dBZ', 'credit': 'NWS NEXRAD via Iowa Environmental Mesonet', 'frames': list(reversed(out))[-13:]}
    print('radar', len(man['layers'].get('radar', {}).get('frames', [])))
    # satellite: GIBS runs 30-50 minutes behind; walk back to find the newest ready time, then every 20 minutes for 2 hours
    for key, (layer, fmt, ext) in SAT.items():
        start = now - dt.timedelta(minutes=now.minute % 10)
        newest = None
        for k in range(3, 14):
            t = start - dt.timedelta(minutes=10 * k); im = sat_frame(layer, fmt, t)
            if im is not None: newest = (t, im); break
        if not newest: print(key, 'none'); continue
        frames = []
        def sjob(t):
            im = newest[1] if t == newest[0] else sat_frame(layer, fmt, t)
            if im is None: return None
            fn = t.strftime(f'{key}_%Y%m%d%H%M.{ext}')
            if ext == 'jpg': im.convert('RGB').save(f'{OUT}/sat/{fn}', quality=82)
            else: im.save(f'{OUT}/sat/{fn}', optimize=False, compress_level=6)
            return {'t': iso(t), 'f': 'sat/' + fn}
        ts = [newest[0] - dt.timedelta(minutes=20 * k) for k in range(0, 7)]
        with cf.ThreadPoolExecutor(4) as ex: frames = [g for g in ex.map(sjob, ts) if g]
        man['layers'][key] = {'name': 'Satellite (GeoColor)' if key == 'geocolor' else 'Satellite (infrared)', 'kind': 'rgb', 'credit': 'GOES-East · NOAA/CIRA GeoColor via NASA GIBS' if key == 'geocolor' else 'GOES-East infrared via NASA GIBS', 'frames': sorted(frames, key=lambda g: g['t'])}
        print(key, len(frames))
    try: water_vapor(man)
    except Exception as e: print('wv failed', repr(e)[:200])
    json.dump(man, open(f'{OUT}/live.json', 'w'), separators=(',', ':'))
    if not man['layers']: sys.exit('nothing fetched')
main()
