"""Lists the newest GOES-East (GOES-19) images on NOAA STAR's public image server,
so the First Warn satellite page can loop them. Usage: python3 satlist.py OUTDIR"""
import json, os, re, sys, urllib.request, datetime as dt
from concurrent.futures import ThreadPoolExecutor
OUT = sys.argv[1] if len(sys.argv) > 1 else 'out'
CDN = 'https://cdn.star.nesdis.noaa.gov/GOES19/ABI/'
SECTORS = [('conus', 'CONUS', 'United States', '1250x750'), ('umv', 'SECTOR/umv', 'Upper Mississippi Valley', '1200x1200'), ('smv', 'SECTOR/smv', 'Southern Mississippi Valley', '1200x1200'),
           ('cgp', 'SECTOR/cgp', 'Central Great Plains', '1200x1200'), ('cgl', 'SECTOR/cgl', 'Central Great Lakes', '1200x1200')]
# key on NOAA's server, name, group on the page
PRODUCTS = [('GEOCOLOR', 'GeoColor (true color by day)', 'Popular'), ('13', 'Infrared (cloud-top temperature)', 'Popular'), ('09', 'Water vapor (mid levels)', 'Popular'), ('AirMass', 'Air mass', 'Popular'), ('Sandwich', 'Storm tops (sandwich)', 'Popular'),
            ('01', 'Ch 1 Blue', 'Visible and near-infrared'), ('02', 'Ch 2 Red', 'Visible and near-infrared'), ('03', 'Ch 3 Veggie', 'Visible and near-infrared'), ('04', 'Ch 4 Cirrus', 'Visible and near-infrared'), ('05', 'Ch 5 Snow/ice', 'Visible and near-infrared'), ('06', 'Ch 6 Cloud particle size', 'Visible and near-infrared'),
            ('08', 'Ch 8 Upper-level water vapor', 'Water vapor'), ('10', 'Ch 10 Lower-level water vapor', 'Water vapor'),
            ('07', 'Ch 7 Shortwave infrared', 'Infrared'), ('11', 'Ch 11 Cloud-top phase', 'Infrared'), ('12', 'Ch 12 Ozone', 'Infrared'), ('14', 'Ch 14 Standard infrared', 'Infrared'), ('15', 'Ch 15 Dirty infrared', 'Infrared'), ('16', 'Ch 16 CO2 infrared', 'Infrared'),
            ('DayNightCloudMicroCombo', 'Cloud types and fog', 'Color mixes'), ('Dust', 'Dust', 'Color mixes'), ('FireTemperature', 'Fire temperature', 'Color mixes')]
def listing(path, prod, size):
    url = CDN + path + '/' + prod + '/'
    try:
        with urllib.request.urlopen(urllib.request.Request(url, headers={'User-Agent': 'FirstWarnWeather (firstwarnwx.com)'}), timeout=60) as r: html = r.read().decode('utf-8', 'replace')
    except Exception as e: return []
    names = sorted(set(re.findall(r'href="(\d{11}_GOES19-ABI-[A-Za-z]+-%s-%s\.jpg)"' % (re.escape(prod), size), html)))
    return [url + n for n in names[-36:]]
# Every channel comes from the same scan, so the extra channels share infrared's picture times. Listing only the popular
# ones keeps website updates (and Post Live) quick; the newest two are left off in case a channel is still arriving.
jobs = [(s, p) for s in SECTORS for p in PRODUCTS if p[2] == 'Popular']
with ThreadPoolExecutor(8) as ex: res = list(ex.map(lambda sp: listing(sp[0][1], sp[1][0], sp[0][3]), jobs))
out = {'made': dt.datetime.now(dt.timezone.utc).strftime('%Y-%m-%dT%H:%M:%SZ'), 'products': [{'key': k, 'name': n, 'group': g} for k, n, g in PRODUCTS], 'sectors': []}
for s in SECTORS:
    prods = {}
    for (s2, p), frames in zip(jobs, res):
        if s2 == s and frames: prods[p[0]] = {'frames': frames, 'latest': CDN + s[1] + '/' + p[0] + '/' + s[3] + '.jpg'}
    ir = prods.get('13', {}).get('frames', [])[:-2]
    for k, n, g in PRODUCTS:
        if g != 'Popular' and ir: prods[k] = {'frames': [u.replace('/13/', '/' + k + '/').replace('-13-', '-' + k + '-') for u in ir], 'latest': CDN + s[1] + '/' + k + '/' + s[3] + '.jpg'}
    if prods: out['sectors'].append({'key': s[0], 'name': s[2], 'size': s[3], 'products': prods})
os.makedirs(os.path.join(OUT, 'sat'), exist_ok=True)
json.dump(out, open(os.path.join(OUT, 'sat', 'frames.json'), 'w'), separators=(',', ':'))
print('satellite:', [(s['key'], {p: len(v['frames']) for p, v in s['products'].items()}) for s in out['sectors']])
