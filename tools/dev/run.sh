time python3 tools/models/polar.py $1; cat $1/log.txt; du -sh $1/polar $1/polar/*; time python3 tools/models/polar.py $1; ls $1
for st in MO CO NY; do python3 - $st <<'P'
import urllib.request,urllib.parse,json,time,sys,datetime
E={"name":"snow","interval":"dly","duration":"std","season_start":"07-01","reduce":"sum","maxmissing":10};t=time.time()
p={"state":sys.argv[1],"date":"2026-12-30","meta":["name","ll","sids"],"elems":[E,dict(E,normal="1")]}
r=urllib.request.urlopen("https://data.rcc-acis.org/MultiStnData?params="+urllib.parse.quote(json.dumps(p)));j=json.load(r);D=j['data'];g=[d for d in D if d['data'][0]!='M' and d['data'][1]!='M'];print(sys.argv[1],round(time.time()-t,1),'s',len(D),len(g),len(json.dumps(j)),g[:3],r.headers.get('access-control-allow-origin'))
P
done
python3 - <<'P'
import urllib.request,urllib.parse,json,time
E={"name":"snow","interval":"dly","duration":"std","season_start":"07-01","reduce":"sum","maxmissing":10};t=time.time()
p={"bbox":"-125,24,-66.5,49.5","date":"2026-12-30","meta":["name","ll","sids","state"],"elems":[E,dict(E,normal="1")]}
try:
    r=urllib.request.urlopen("https://data.rcc-acis.org/MultiStnData?params="+urllib.parse.quote(json.dumps(p)),timeout=240);b=r.read();j=json.loads(b);D=j['data'];g=[d for d in D if d['data'][0]!='M' and d['data'][1]!='M'];print('US',round(time.time()-t,1),'s',len(D),len(g),len(b),len([d for d in g if any(s.endswith(' 3') for s in d['meta']['sids'])]))
    import os;json.dump(dict(data=g),open('/tmp/res/ussnow.json','w'))
except Exception as e:print('US failed',e,time.time()-t)
P
