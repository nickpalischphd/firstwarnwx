import urllib.request, re, datetime as dt, json
def get(u):
    try:
        with urllib.request.urlopen(urllib.request.Request(u, headers={'User-Agent': 'FirstWarn-probe'}), timeout=60) as r: return r.read().decode('utf-8', 'replace')
    except Exception as e: return 'ERR ' + repr(e)
now = dt.datetime.utcnow(); y = (now - dt.timedelta(days=1)).strftime('%Y%m%d')
for u in ['https://ecmwf-forecasts.s3.eu-central-1.amazonaws.com/?list-type=2&delimiter=/&prefix=%s/00z/' % y, 'https://ecmwf-forecasts.s3.eu-central-1.amazonaws.com/?list-type=2&max-keys=20&prefix=%s/00z/aifs-single/0p25/oper/' % y,
          'https://ecmwf-forecasts.s3.eu-central-1.amazonaws.com/?list-type=2&max-keys=10&prefix=%s/00z/aifs-single/' % y]:
    x = get(u); print('###', u); print(re.findall(r'<(?:Prefix|Key)>([^<]+)</', x)[:30] or x[:300])
ks = re.findall(r'<Key>([^<]+)</Key>', get('https://ecmwf-forecasts.s3.eu-central-1.amazonaws.com/?list-type=2&max-keys=400&prefix=%s/00z/aifs-single/0p25/oper/' % y))
ix = [k for k in ks if k.endswith('.index')]
if ix:
    x = get('https://ecmwf-forecasts.s3.eu-central-1.amazonaws.com/' + ix[min(4, len(ix) - 1)]); print('AIFS', ix[min(4, len(ix) - 1)], sorted({(json.loads(l).get('param'), json.loads(l).get('levtype'), json.loads(l).get('levelist')) for l in x.splitlines() if l.startswith('{')}))
print('IFS steps', sorted({int(m) for m in re.findall(r'-(\d+)h-oper-fc\.index', get('https://ecmwf-forecasts.s3.eu-central-1.amazonaws.com/?list-type=2&max-keys=1000&prefix=%s/00z/ifs/0p25/oper/' % y))})[-12:])
for u in ['https://opendata.dwd.de/weather/nwp/icon/grib/00/', 'https://opendata.dwd.de/weather/nwp/icon/grib/00/t_2m/', 'https://opendata.dwd.de/weather/nwp/']:
    x = get(u); print('###', u, x[:200] if x.startswith('ERR') else re.findall(r'href="([^"]+)"', x)[:60])
b = 'https://met-office-atmospheric-model-data.s3.eu-west-2.amazonaws.com'
d0 = (now - dt.timedelta(hours=12)).strftime('%Y%m%dT') + ('00' if now.hour >= 12 else '12') + '00Z'
for run in [(now - dt.timedelta(days=1)).strftime('%Y%m%dT0000Z'), (now - dt.timedelta(days=1)).strftime('%Y%m%dT1200Z')]:
    x = get(b + '/?list-type=2&max-keys=1000&prefix=global-deterministic-10km/%s/' % run); ks = re.findall(r'<Key>([^<]+)</Key>', x); print('### UKMET', run, len(ks)); [print('  ', k) for k in ks[:25]]
    names = sorted({re.sub(r'^.*?PT\d+H\d*M?-?', '', k.rsplit('/', 1)[-1]) for k in ks}); print('  vars:', names[:120])
    steps = sorted({k.rsplit('/', 1)[-1].split('-')[1] if '-' in k.rsplit('/', 1)[-1] else '' for k in ks}); print('  steps sample', steps[:5], steps[-5:])
