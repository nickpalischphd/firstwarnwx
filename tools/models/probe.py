import urllib.request, re
def get(u):
    try:
        with urllib.request.urlopen(urllib.request.Request(u, headers={'User-Agent': 'FirstWarn-probe'}), timeout=60) as r: return r.read().decode('utf-8', 'replace')
    except Exception as e: return 'ERR ' + repr(e)
seen = 0
def walk(u, depth):
    global seen
    if depth > 6 or seen > 60: return
    x = get(u); hs = [h for h in re.findall(r'href="([^"]+)"', x) if not h.startswith('..') and not h.startswith('?')]
    print('  ' * depth + u.split('/nwp/')[-1], len(hs), hs[:8]); seen += 1
    for h in [h for h in hs if h.endswith('/')][:3 if depth > 2 else 6]:
        if any(k in u + h for k in ('icon', 'v1', 'm/', 'p/', 'r/', 'T_2M', 't_2m')) or depth < 2: walk(u + h, depth + 1)
walk('https://opendata.dwd.de/weather/nwp/', 0)
