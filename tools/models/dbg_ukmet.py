import urllib.request, re, datetime as dt
B = 'https://met-office-atmospheric-model-data.s3.eu-west-2.amazonaws.com'
def raw(u):
    try:
        with urllib.request.urlopen(urllib.request.Request(u, headers={'User-Agent': 'FirstWarn'}), timeout=60) as r: return r.status, r.read().decode('utf-8', 'replace')
    except urllib.error.HTTPError as e: return e.code, e.read().decode('utf-8', 'replace')[:300]
    except Exception as e: return 0, str(e)
st, x = raw(B + '/?list-type=2&delimiter=/&prefix=global-deterministic-10km/&max-keys=1000')
pre = re.findall(r'<Prefix>([^<]+)</Prefix>', x); print('runs', st, pre[-6:])
now = dt.datetime.utcnow()
pre=['global-deterministic-10km/20261219T0000Z/','global-deterministic-10km/20261219T1200Z/','global-deterministic-10km/20261218T1200Z/']
for p in pre:
    keys, tok, pages = [], None, 0
    while pages < 60:
        u = B + '/?list-type=2&max-keys=1000&prefix=' + p + ('&continuation-token=' + urllib.request.quote(tok, safe='') if tok else '')
        st, x = raw(u); pages += 1
        k = re.findall(r'<Key>([^<]+)</Key>', x); keys += k
        m = re.search(r'<NextContinuationToken>([^<]+)</NextContinuationToken>', x)
        if st != 200: print('  page', pages, st, x[:200])
        if not m: break
        tok = m.group(1)
    steps = sorted({int(s) for s in re.findall(r'-PT(\d{4})H00M-', ' '.join(keys))})
    print(p, 'pages', pages, 'keys', len(keys), 'steps', steps[:5], '...', steps[-5:], 'n', len(steps))
    vs = sorted({k.split('H00M-')[-1] for k in keys if '-PT0003H00M-' in k}); print('  vars at 3h', len(vs), vs[:80])

import sys, os
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import modellab as ml
M = ml.UKMET(); run = dt.datetime(2026, 12, 19, 12)
u = M.B + '/?list-type=2&max-keys=1000&prefix=global-deterministic-10km/%s/' % M.run_id(run)
print('URL', u); x = ml.get(u, text=True); print('GET', None if x is None else len(x), (x or '')[:300])
have = M.listing(run); print('listing', len(have))
now = dt.datetime.utcnow(); print('now', now)
for back in range(4, 40):
    r = now - dt.timedelta(hours=back)
    if r.hour % 12: continue
    print('try', r, M.run_id(r), len(M.listing(r)))
