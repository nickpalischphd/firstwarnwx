"""Runs when the website is put together. Writes Dr. Nick's newest forecast into the pages themselves,
so Google and people without JavaScript can read it, and updates the site map's dates.
Usage: python3 tools/site/words.py _site"""
import html, json, re, sys, os
S = sys.argv[1]
def rd(f): return open(os.path.join(S, f), encoding='utf8').read()
def wr(f, t): open(os.path.join(S, f), 'w', encoding='utf8').write(t)
fc = json.loads(rd('forecast.json'))
words = re.sub(r'<[^>]*>', '', str(fc.get('narrative') or '')).strip()
if words:
    w = html.escape(words, quote=False)
    s = rd('forecast-center.html')
    t = s.replace('id="narrBox" hidden', 'id="narrBox"', 1).replace('<p class="narr" id="narr"></p>', '<p class="narr" id="narr">' + w + '</p>', 1)
    if t != s: wr('forecast-center.html', t)
day = re.match(r'\d{4}-\d\d-\d\d', str(fc.get('updated') or ''))
if day:
    s = rd('sitemap.xml')
    for u in ('https://firstwarnwx.com/', 'https://firstwarnwx.com/forecast-center.html'):
        s = re.sub('(<loc>' + re.escape(u) + r'</loc><lastmod>)[^<]*', lambda m: m[1] + day[0], s)
    wr('sitemap.xml', s)
print('words:', len(words), 'date:', day and day[0])
