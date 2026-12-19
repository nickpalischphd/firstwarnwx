import sys, os, datetime as dt, re, traceback
sys.path.insert(0, os.path.dirname(__file__))
import modellab as ml
M = ml.UKMET(); now = dt.datetime.now(dt.timezone.utc).replace(tzinfo=None) if False else dt.datetime.utcnow()
w = M.wanted(now); print('wanted', [(r.strftime('%Y%m%d%H'), h[:8], len(h)) for r, h, _ in w])
run, hrs, rid = w[0]; have = M.listing(run); print('files', len(have))
for fh in hrs[:4]:
    names = sorted(f for f in have if '-PT%04dH00M-' % fh in f); print(fh, len(names), names[:3])
    loc = M.locate(run, fh); print('  loc', {k: v[1][-60:] for k, v in loc.items()})
    try:
        res = M.fetch(run, fh, loc); print('  got', {k: len(v) for k, v in res.items()})
        for k, d in list(res.items())[:2]:
            try: v, la, lo = ml.nc_values(d); print('  decode', k, v.shape, float(v[~v.mask].mean()) if hasattr(v, 'mask') else float(v.mean()))
            except Exception: traceback.print_exc()
    except Exception: traceback.print_exc()
