S=[("OR","FOREXCOM:XAUUSD"),("BTC","CRYPTO:BTCUSD"),("DXY","TVC:DXY")]
T=["1","5","15","30","60","120","240","D","W","M"]
o=['//@version=6','indicator("BANC lecture", shorttitle="BANC", overlay=true)','f() =>',
'    float a = ta.ema(close,20)','    float b = ta.ema(close,50)',
'    var float ph=na','    var float ph0=na','    var float pl=na','    var float pl0=na',
'    float x=ta.pivothigh(high,3,3)','    float y=ta.pivotlow(low,3,3)',
'    if not na(x)','        ph0:=ph','        ph:=x','    if not na(y)','        pl0:=pl','        pl:=y',
'    int d = close>a and a>b ? 1 : close<a and a<b ? -1 : 0',
'    int s = (ph>ph0 ? 1 : -1) + (pl>pl0 ? 1 : -1)',
'    [d[1], s[1], close[1]-open[1], close[1], a[1], b[1], ph[1], pl[1], ta.rsi(close,14)[1]]',
'g(string n, int d, int s, float c, float p, float a, float b, float h, float l, float r) => log.info("R "+n+" d="+str.tostring(d)+" s="+str.tostring(s)+" bougie="+str.tostring(c,"#.##")+" clot="+str.tostring(p,"#.##")+" e20="+str.tostring(a,"#.##")+" e50="+str.tostring(b,"#.##")+" sommet="+str.tostring(h,"#.##")+" creux="+str.tostring(l,"#.##")+" rsi="+str.tostring(r,"#")+" FIN")']
k=0;L=[]
for n,s in S:
    for t in T:
        k+=1
        v=[f"{c}{k}" for c in "dscpabhlr"]
        o.append(f'[{", ".join(v)}] = request.security("{s}","{t}",f(),lookahead=barmerge.lookahead_on)')
        L.append(f'    g("{n} {t}", {", ".join(v)})')
o+=['var bool fait=false','if barstate.islast and not fait','    fait:=true']+L
open('LECT.pine','w').write("\n".join(o)+"\n")
