import datetime as dt, urllib.request, os, re, sys
B='https://noaa-nbm-grib2-pds.s3.amazonaws.com'
out=sys.argv[1]; os.makedirs(out,exist_ok=True)
def get(u):
    try:
        with urllib.request.urlopen(urllib.request.Request(u,headers={'User-Agent':'FirstWarn'}),timeout=60) as r: return r.read().decode('utf-8','replace')
    except Exception as e: return 'ERR '+str(e)
now=dt.datetime.now(dt.timezone.utc)
rep=[]
for back in range(1,8):
    r=now-dt.timedelta(hours=back); pre='blend.%s/%s/core/'%(r.strftime('%Y%m%d'),r.strftime('%H'))
    lst=get(B+'/?list-type=2&max-keys=1000&prefix='+pre)
    keys=re.findall(r'<Key>([^<]+)</Key>',lst); grib=[k for k in keys if k.endswith('.co.grib2')]
    rep.append('%s %d co files: %s'%(pre,len(grib),' '.join(k.split('.')[-3] for k in grib)))
open(out+'/runs.txt','w').write('\n'.join(rep))
r=now-dt.timedelta(hours=3)
for f in [1,6,24,36,42,48,72,78,96]:
    pre='blend.%s/%s/core/blend.t%sz.core.f%03d.co.grib2.idx'%(r.strftime('%Y%m%d'),r.strftime('%H'),r.strftime('%H'),f)
    open(out+'/idx_f%03d.txt'%f,'w').write(get(B+'/'+pre))
