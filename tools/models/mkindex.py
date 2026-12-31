"""Writes models.json (every model that has maps, in display order) and points.json into the maps folder."""
import json, os, shutil, sys
OUT = sys.argv[1] if len(sys.argv) > 1 else 'models-data'
HERE = os.path.dirname(os.path.abspath(__file__))
ORDER = ['rtma', 'hrrr', 'rrfs', 'hrdps', 'rap', 'nbm', 'rdps', 'gfs', 'ecmwf', 'aifs', 'gdps', 'icon', 'ukmet', 'gefs']
out = []
for k in ORDER + sorted(d for d in os.listdir(OUT) if d not in ORDER and d not in ('upper', 'polar', 'auto')):
    p = os.path.join(OUT, k, 'latest.json')
    if not os.path.isfile(p): continue
    try: m = json.load(open(p))
    except Exception: continue
    out.append({'key': k, 'name': m.get('model', k.upper()), 'res': m.get('res', ''), 'analysis': bool(m.get('analysis')), 'group': m.get('group', 'analysis' if m.get('analysis') else 'global')})
json.dump(out, open(os.path.join(OUT, 'models.json'), 'w'))
shutil.copy(os.path.join(HERE, 'points.json'), os.path.join(OUT, 'points.json'))
print('models.json:', [m['key'] for m in out])
