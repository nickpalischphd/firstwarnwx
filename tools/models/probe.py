import urllib.request, re, datetime as dt, json, sys
def get(u, n=None, rng=None):
    try:
        rq = urllib.request.Request(u, headers={'User-Agent': 'FirstWarn-probe'})
        if rng: rq.add_header('Range', 'bytes=0-%d' % rng)
        with urllib.request.urlopen(rq, timeout=60) as r: d = r.read(); return d.decode('utf-8', 'replace')
    except Exception as e: return 'ERR ' + repr(e)
now = dt.datetime.utcnow(); d = now.strftime('%Y%m%d'); y = (now - dt.timedelta(days=1)).strftime('%Y%m%d')
def keys(b, pre, n=40):
    x = get(b + '/?list-type=2&max-keys=1000&prefix=' + pre); ks = re.findall(r'<Key>([^<]+)</Key>', x); print('##', b, pre, len(ks)); [print('  ', k) for k in ks[:n]]; return ks
print('=== RAP'); ks = keys('https://noaa-rap-pds.s3.amazonaws.com', 'rap.%s/' % y, 25)
idx = [k for k in ks if k.endswith('.idx') and 'awp130pgrb' in k]
if idx: print(get('https://noaa-rap-pds.s3.amazonaws.com/' + idx[0])[:6000])
print('=== GEFS'); ks = keys('https://noaa-gefs-pds.s3.amazonaws.com', 'gefs.%s/00/atmos/pgrb2ap5/geavg' % y, 10)
i2 = [k for k in ks if k.endswith('.idx')]
if i2: print(get('https://noaa-gefs-pds.s3.amazonaws.com/' + i2[min(5,len(i2)-1)])[:5000])
keys('https://noaa-gefs-pds.s3.amazonaws.com', 'gefs.%s/00/atmos/pgrb2bp5/geavg' % y, 3)
print('=== AIFS'); x = get('https://ecmwf-forecasts.s3.eu-central-1.amazonaws.com/%s/00z/aifs-single/0p25/oper/%s000000-24h-oper-fc.index' % (y, y))
ps = sorted({(json.loads(l).get('param'), json.loads(l).get('levtype')) for l in x.splitlines() if l.startswith('{')}); print(ps)
print('=== IFS'); x = get('https://ecmwf-forecasts.s3.eu-central-1.amazonaws.com/%s/00z/ifs/0p25/oper/%s000000-240h-oper-fc.index' % (y, y)); print(x[:300])
x = get('https://ecmwf-forecasts.s3.eu-central-1.amazonaws.com/%s/00z/ifs/0p25/oper/%s000000-360h-oper-fc.index' % (y, y)); print('360h:', x[:200])
for nm, u in [('GDPS', 'https://dd.weather.gc.ca/today/model_gdps/15km/12/024/'), ('GDPS-root', 'https://dd.weather.gc.ca/today/model_gdps/15km/'), ('RDPS', 'https://dd.weather.gc.ca/today/model_rdps/10km/12/024/'), ('HRDPS', 'https://dd.weather.gc.ca/today/model_hrdps/continental/2.5km/12/024/'), ('HRDPS-root', 'https://dd.weather.gc.ca/today/model_hrdps/')]:
    x = get(u); fs = re.findall(r'href="([^"?/][^"]*)"', x); print('===', nm, u, len(fs)); [print('  ', f) for f in fs[:400] if (nm.endswith('root') or re.search(r'(TMP|APCP|PRATE|PTYPE|SN|RN|FR|PE|PR|CAPE|GUST|PRMSL|MSL|UGRD|VGRD|TCDC|DPT|REFL|RE|CloudCover|Precip|Temp|Wind|Snow|Rain|Pressure|Reflect|Dew|Gust|Ice|Freez)', f))][:120]
print('=== ICON'); x = get('https://opendata.dwd.de/weather/nwp/icon/grib/12/'); print(re.findall(r'href="([^"]+)"', x)[:80])
x = get('https://opendata.dwd.de/weather/nwp/icon/grib/12/t_2m/'); print(re.findall(r'href="([^"]+)"', x)[:6])
print('=== UKMET'); 
for pre in ['', 'global/', 'global-deterministic-10km/']:
    x = get('https://met-office-atmospheric-model-data.s3.eu-west-2.amazonaws.com/?list-type=2&delimiter=/&max-keys=200&prefix=' + pre); print(pre, re.findall(r'<Prefix>([^<]+)</Prefix>', x)[:40], re.findall(r'<Key>([^<]+)</Key>', x)[:10])
