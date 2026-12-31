import urllib.request,urllib.error,time,json,collections
from concurrent.futures import ThreadPoolExecutor
import datetime as dt
B={'aws':'https://ecmwf-forecasts.s3.eu-central-1.amazonaws.com','gcs':'https://storage.googleapis.com/ecmwf-open-data','azure':'https://ai4edataeuwest.blob.core.windows.net/ecmwf','ecmwf':'https://data.ecmwf.int/forecasts'}
def g(u,r=None):
    q=urllib.request.Request(u,headers={'User-Agent':'FirstWarnWeather-ModelLab (firstwarnwx.com)'})
    if r:q.add_header('Range','bytes=%d-%d'%r)
    t=time.time()
    try:
        with urllib.request.urlopen(q,timeout=40) as x:d=x.read();return x.status,len(d),time.time()-t,d
    except urllib.error.HTTPError as e:return e.code,0,time.time()-t,e.read()[:160]
    except Exception as e:return repr(e)[:60],0,time.time()-t,b''
for run in ('20261231/12z/ifs/0p25/oper/20261231120000','20261231/00z/ifs/0p25/oper/20261231000000'):
    for n,b in B.items():
        s,l,t,d=g(f'{b}/{run}-360h-oper-fc.index');print(run[:12],n,'last hour index',s,l,round(t,1),d[:100] if s!=200 else '')
        if s!=200:
            s,l,t,d=g(f'{b}/{run}-0h-oper-fc.index')
            if s!=200:continue
            u=f'{b}/{run}-0h-oper-fc.grib2'
        else:u=f'{b}/{run}-360h-oper-fc.grib2'
        rows=[json.loads(x) for x in d.decode().splitlines()][:40];t0=time.time()
        with ThreadPoolExecutor(4) as ex:R=list(ex.map(lambda j:g(u,(j['_offset'],j['_offset']+j['_length']-1)),rows))
        print('   40 pieces',collections.Counter(r[0] for r in R),'MB',round(sum(r[1] for r in R)/1e6,1),'in',round(time.time()-t0,1),'s')
