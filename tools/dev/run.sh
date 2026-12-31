O=$1
python3 - "$O" <<'P'
import sys,datetime as dt,re,json,numpy as np
sys.path.insert(0,'tools/models')
import modellab as ml
O=sys.argv[1]
now=dt.datetime.now(dt.timezone.utc).replace(minute=0,second=0,microsecond=0)
g=ml.GFS();r=now.replace(hour=0)
t=ml.get(g.url(r,240,True),text=True) or '';print('gfs',g.url(r,240,True));print([l for l in t.splitlines() if re.search(r':(TMP|UGRD|HGT):(10|30|50|850) mb:',l)])
e=ml.GEFS()
for q in(r,r-dt.timedelta(hours=6)):
    t=ml.get(e.url(q,240,True),text=True) or '';print('gefs',e.url(q,240,True));print([l for l in t.splitlines() if re.search(r':(TMP|UGRD|HGT):(10|30|50|850) mb:',l)])
d=(now-dt.timedelta(days=1)).strftime('%Y%m%d')
for pre in(d+'/00z/ifs/0p25/enfo/',d+'/00z/aifs-ens/0p25/enfo/',d+'/00z/aifs-single/0p25/oper/',d+'/00z/'):
    x=ml.get('https://ecmwf-forecasts.s3.eu-central-1.amazonaws.com/?list-type=2&max-keys=1000&prefix='+pre,text=True) or '';k=re.findall('<Key>(.*?)</Key>.*?<Size>(\d+)',x);print(pre,len(k),[a for a in k if 'ep' in a[0] or '240h' in a[0]][:14],k[:3])
    for a,_ in [a for a in k if a[0].endswith('.index') and('ep' in a[0] or '240h' in a[0])][:4]:
        s=ml.get('https://ecmwf-forecasts.s3.eu-central-1.amazonaws.com/'+a,text=True) or '';J=[json.loads(l) for l in s.splitlines() if l.startswith('{')]
        print(a,len(J),sorted({(j.get('type'),j.get('param'),j.get('levelist')) for j in J if j.get('param') in('t','gh','u') },key=str)[:60],sorted({str(j.get('step')) for j in J})[:50])
P
cd /tmp; for u in https://downloads.psl.noaa.gov/Datasets/ncep.reanalysis.derived/pressure/air.mon.ltm.1991-2020.nc https://downloads.psl.noaa.gov/Datasets/ncep.reanalysis/Monthlies/pressure/air.mon.ltm.1991-2020.nc https://psl.noaa.gov/thredds/fileServer/Datasets/ncep.reanalysis/Monthlies/pressure/air.mon.ltm.1991-2020.nc; do curl -sLf -m 120 -o c.nc "$u" -w "%{http_code} %{size_download} $u\n" && break; done; ls -la c.nc
python3 - "$O" <<'P'
import netCDF4,numpy as np,sys
d=netCDF4.Dataset('/tmp/c.nc');print(d.variables.keys(),d['air'].shape,d['level'][:],d['lat'][:4],d['lon'][:4],d['air'].units)
L=[10,30,50,850];lv=list(d['level'][:]);la=d['lat'][:];k=la>=0
a=np.stack([d['air'][:,lv.index(l)][:,k] for l in L]);print(a.shape,a.min(),a.max(),[ (l,a[i,0,0].mean().round(1),a[i,0,-1].mean().round(1)) for i,l in enumerate(L)])
np.savez_compressed(sys.argv[1]+'/polar_climo.npz',t=np.round(a*10).astype('int16'),levels=L)
P
ls -la $O
