"""Air quality from AirNow (U.S. EPA and state agencies): the newest reading at each monitor and the official forecasts near Missouri and Illinois.
Writes air.json. Free public data; AirNow asks that it be called preliminary."""
import csv, datetime as dt, io, json, sys, requests
OUT = sys.argv[1] if len(sys.argv) > 1 else 'out'
BOX = (35.4, 42.2, -96.0, -86.4)
B = 'https://s3-us-west-1.amazonaws.com//files.airnowtech.org/airnow/'
near = lambda la, lo: BOX[0] <= la <= BOX[1] and BOX[2] <= lo <= BOX[3]
num = lambda s: int(float(s)) if s not in ('', 'N/A', None) and float(s) >= 0 else None
def get(u):
    r = requests.get(u, timeout=40, headers={'User-Agent': 'firstwarnwx.com'}); r.raise_for_status(); return r.content.decode('latin-1')
now = dt.datetime.now(dt.timezone.utc); sites, when = [], None
for back in range(1, 5):
    t = now - dt.timedelta(hours=back)
    try: rows = list(csv.DictReader(io.StringIO(get(B + t.strftime('%Y/%Y%m%d/HourlyAQObs_%Y%m%d%H.dat')))))
    except Exception as e: print('no hour', t.hour, e); continue
    for r in rows:
        try: la, lo = float(r['Latitude']), float(r['Longitude'])
        except Exception: continue
        v = [(x, k) for x, k in ((num(r.get('PM25_AQI')), 'Fine particles'), (num(r.get('OZONE_AQI')), 'Ozone'), (num(r.get('PM10_AQI')), 'Dust')) if x is not None]
        if near(la, lo) and v: m = max(v); sites.append([r['SiteName'].strip(), round(la, 3), round(lo, 3), m[0], m[1]])
    if len(sites) > 15: when = t.replace(minute=0, second=0, microsecond=0).isoformat(); break
    sites = []
fc = {}
for line in get(B + 'today/reportingarea.dat').splitlines():
    p = line.split('|')
    if len(p) < 14 or p[5] != 'F': continue
    try: la, lo = float(p[9]), float(p[10])
    except ValueError: continue
    if not near(la, lo): continue
    m, d, y = p[1].split('/'); day = f'20{y[-2:]}-{int(m):02d}-{int(d):02d}'
    a = fc.setdefault(p[7] + ', ' + p[8], {'la': la, 'lo': lo, 'days': {}}); old = a['days'].get(day)
    v = [num(p[12]), p[13].strip()]
    if not old or (v[0] or 0) > (old[0] or 0): a['days'][day] = v
assert sites or fc, 'AirNow gave nothing'
json.dump({'time': when, 'sites': sites, 'areas': fc}, open(f'{OUT}/air.json', 'w'), separators=(',', ':'))
print('air', when, len(sites), 'monitors', len(fc), 'forecast areas'); print(sites[:60]); print(json.dumps(fc)[:1500])
