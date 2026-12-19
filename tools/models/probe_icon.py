import urllib.request, re
B='https://opendata.dwd.de/weather/nwp/v1/m/icon/p/'
def ls(u):
    try:
        with urllib.request.urlopen(urllib.request.Request(u,headers={'User-Agent':'FirstWarn'}),timeout=60) as r: t=r.read().decode('utf-8','replace')
    except Exception as e: return ['ERR '+str(e)]
    return [h for h in re.findall(r'href="([^"?]+)"',t) if not h.startswith('/') and h!='../']
top=ls(B); print('VARS', len(top), ' '.join(top))
for v in ['T_2M/','TOT_PREC/','PMSL/','SNOW_GSP/']:
    u=B+v; a=ls(u); print(v,a[:5])
    for x in a[:1]:
        u2=u+x; b=ls(u2); print(' ',x,b[-3:])
        for y in b[-1:]:
            u3=u2+y; c=ls(u3); print('   ',y,len(c),c[:6])
            for z in c[:1]:
                u4=u3+z; d=ls(u4); print('     ',z,len(d),d[:6])
                if d and d[0].endswith('/'):
                    u5=u4+d[0]; e=ls(u5); print('       ',d[0],len(e),e[:6])
