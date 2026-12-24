import re
import sys; sys.path.insert(0,'/tmp/w')
from accord import patch
s=patch(open('/tmp/w/PREVU.pine').read(),False).replace('ACTIF','(varB >= 2)',1).replace('ACTIF','(varB >= 2)')
def r(a,b,n=1):
    global s
    assert s.count(a)==n,(s.count(a),a[:90]); s=s.replace(a,b)
r('gA = "1 · Affichage"','varB = input.int(0, "BANC variante", minval=0, maxval=99999)\ngA = "1 · Affichage"')
r('and time >= DEBUT_MOTEUR and','and (varB > 0 or time >= DEBUT_MOTEUR) and')
r('timenow - 30 * 86400000','timenow - 80 * 86400000')
r('        while array.size(p) > 150\n','        while array.size(p) > 150 or (array.size(p) > 0 and array.get(j, 0) < int(time / 86400000) - 60)\n')
r('''        if not na(pW)
            array.concat(prix, pW)
            array.concat(jour, jW)
''','')
import subprocess
h=open('/tmp/w/harn.txt').read()
old=open('/tmp/w/bancwt/VAR19.pine').read()
def bloc(n):
    i=old.index('\n'+n+'(')+1; L=old[i:].split('\n'); o=[L[0]]
    for l in L[1:]:
        if l.startswith(' '): o.append(l)
        else: break
    return '\n'.join(o)+'\n'
f=bloc('f_distCouleur').replace('f_couleurZone(b, h, estOr ? seuilOr : atr15, closes1h)','f_role(b, h, estOr ? seuilOr : atr15, closes1h)')+bloc('f_obstacle')+bloc('f_stopDans')
f+='''f_corpsClos() => [int(math.sign(close[1] - open[1])), close[1], high[1], low[1]]
[b15, c15, hh15, ll15] = request.security(syminfo.tickerid, "15", f_corpsClos(), lookahead=barmerge.lookahead_on)
[b60, c60x, hh60, ll60] = request.security(syminfo.tickerid, "60", f_corpsClos(), lookahead=barmerge.lookahead_on)
[b240, c240x, hh240, ll240] = request.security(syminfo.tickerid, "240", f_corpsClos(), lookahead=barmerge.lookahead_on)
float hx4 = ta.highest(high, 240)
float lx4 = ta.lowest(low, 240)
'''
h=h.replace('str.tostring(f_distCouleur(kE, -vSens), "#.##")\n','str.tostring(f_distCouleur(kE, -vSens), "#.##") + " " + str.tostring(math.abs(kE - nz(parM1 ? m1Ext : retStop, kE)) / atr15, "#.##") + " " + str.tostring(b15) + " " + str.tostring(b60) + " " + str.tostring(b240) + " " + str.tostring(int(math.sign(close - o4))) + " " + str.tostring((vSens == 1 ? kE - lx4 : hx4 - kE) / atr15, "#.##") + " " + str.tostring(f_distCouleur(vSens == 1 ? lx4 : hx4, vSens), "#.##")\n')
assert 'b240' in h
s=s.rstrip('\n')+'\n'+f+h
r('and (preOB or (preSens == 1 ? probaH4 : 100 - probaH4) >= 60)','and (varB >= 3 or preOB or (preSens == 1 ? probaH4 : 100 - probaH4) >= 60)')
s+='''
var int cPre = 0
var int cSuite = 0
var int cEnt = 0
var bool enPre = false
if gSens != 0 and gSens[1] == 0
    cPre += 1
if vSens != 0 and vSens[1] == 0
    cEnt += 1
    if gSens[1] == vSens
        cSuite += 1
if varB > 0 and barstate.islastconfirmedhistory
    log.info("PREAL " + str.tostring(cPre) + " suivies " + str.tostring(cSuite) + " entrees " + str.tostring(cEnt) + " FINP")
'''
s=s.replace('indicator("ALIGN TABLEAU", shorttitle="TABLEAU"','indicator("BANC provisoire", shorttitle="BANC"')
open('/tmp/w/bancwt/VAR23.pine','w').write(s); print(s.count('request.security('),len(s))
