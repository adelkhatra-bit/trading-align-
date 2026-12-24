s=open('/tmp/w/bancwt/VAR32.pine').read()
def r(a,b,n=1):
    global s
    assert s.count(a)==n,(s.count(a),a[:90]); s=s.replace(a,b)
r('f_zoneEntre(int s,','''var float o15v = na
if timeframe.change("15") or na(o15v)
    o15v := open
int vif15 = int(math.sign(close - o15v))
f_zoneEntre(int s,''')
# 31/32 : zone + 1 h, 15 min en cours ; 33 : 15 min en cours pour tous ; 35/36 : memoire du signal ; 37 : memoire sans passe-droit de note
r('estOr and vK >= 21 and vK <= 27 and s != 0','estOr and ((vK >= 21 and vK <= 27) or ((vK == 31 or vK == 32) and vif15 == s) or vK == 35 or vK == 36) and s != 0')
r('(vK != 22 or s == 1)','((vK != 22 and vK != 32 and vK != 36) or s == 1)')
r('(vK == 26 or not f_tot(','(vK == 26 or vK == 35 or vK == 36 or not f_tot(')
r('and not (vK == 11 and s == 1)','and not (vK == 33 and vif15 == s) and not (vK == 11 and s == 1)')
r('[m1Sens, m1Ext, m1T, atr1,','[m0Sens, m0Ext, m0T, atr1,')
i=s.index('[m0Sens, m0Ext, m0T, atr1,'); j=s.index('\n',i)
s=s[:j+1]+'''// Memoire : un retournement refuse seulement parce que la 15 min n'avait pas encore cloture est repris a sa cloture.
var int memS = 0
var float memE = na
var int memT = na
if m0Sens != 0
    memS := m0Sens
    memE := m0Ext
    memT := m0T
else if memS != 0 and ((close - memE) * memS < 0 or time - memT > 30 * 60000)
    memS := 0
bool memOui = vK >= 35 and vK <= 37 and m0Sens == 0 and memS != 0 and nz(corps15) == memS and nz(corps15[1]) != memS and (vK != 36 or memS == 1)
int m1Sens = memOui ? memS : m0Sens
float m1Ext = memOui ? memE : m0Ext
int m1T = memOui ? memT : m0T
'''+s[j+1:]
open('/tmp/w/bancwt/VAR33.pine','w').write(s)
