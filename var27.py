import re
import sys; sys.path.insert(0,'/tmp/w')
from accord import patch
s=patch(open('/tmp/w/PREVU.pine').read(),False).replace('ACTIF','(varB >= 2)',1).replace('ACTIF','(varB >= 2)')
def r(a,b,n=1):
    global s
    assert s.count(a)==n,(s.count(a),a[:90]); s=s.replace(a,b)
r('gA = "1 · Affichage"','varIn = input.int(0, "BANC variante", minval=0, maxval=99999)\nint varB = varIn % 100\nint vHor = int(varIn / 100) == 1 ? 120 : int(varIn / 100) == 2 ? 250 : int(varIn / 100) == 3 ? 5000 : 60\ngA = "1 · Affichage"')
r('and time >= DEBUT_MOTEUR and','and (varB > 0 or time >= DEBUT_MOTEUR) and')
r('timenow - 30 * 86400000','timenow - 80 * 86400000')
r('        while array.size(p) > 150\n','        while array.size(p) > 150 or (array.size(p) > 0 and array.get(j, 0) < int(time / 86400000) - vHor)\n')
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
a='if moteurActif and vSens == 0 and not reel and not ferme and (varB > 0 or time >= DEBUT_MOTEUR) and barstate.isconfirmed and plan and sensOk and microOk and gain1 >= 1.0\n'
r(a,'''var int wS = 0
var float wE = na
var float wSt = na
var float w1 = na
var float w2 = na
var float w3 = na
var int wT = na
var bool wM = false
int wV = varB % 10
float wK = wV <= 1 ? 0.0 : wV == 2 ? 0.15 : wV <= 4 ? 0.3 : 0.5
int wMn = wV == 0 ? 15 : wV <= 3 ? 30 : 60
bool ouvrir = moteurActif and vSens == 0 and not reel and not ferme and (varB > 0 or time >= DEBUT_MOTEUR) and barstate.isconfirmed and plan and sensOk and microOk and gain1 >= 1.0
var int cAtt = 0
var int cTou = 0
if varB >= 10
    bool neuf = ouvrir
    ouvrir := false
    if wS != 0
        if vSens != 0 or ferme or time - wT > wMn * 60000 or (wS == 1 ? low <= wE and low <= wSt - 99999 or high >= w1 and low > wE : low <= w1 and high < wE)
            wS := 0
        else if wS == 1 ? low <= wE : high >= wE
            ouvrir := true
            cTou += 1
            pSens := wS
            pEnt := wE
            pStop := wSt
            pObj1 := w1
            pObj2 := w2
            pObj3 := w3
            parM1 := wM
            wS := 0
    if neuf and not ouvrir
        cAtt += 1
        wS := int(pSens)
        wE := pEnt - pSens * wK * math.abs(pEnt - pStop)
        wSt := pStop
        w1 := pObj1
        w2 := pObj2
        w3 := pObj3
        wT := time
        wM := parM1
        if parM1
            m1Pris := m1T
if ouvrir
''')
r('    if parM1\n        m1Pris := m1T\n// La zone','    if parM1 and varB < 10\n        m1Pris := m1T\n// La zone')
r('        pObj3 := o3\n','''        pObj3 := o3
        float rO = math.abs(pEnt - pStop)
        if vTp == 1
            pObj2 := o1 + pSens * 0.5 * rO
            pObj3 := o1 + pSens * 1.0 * rO
        if vTp == 2
            pObj2 := o1 + pSens * 1.0 * rO
            pObj3 := o1 + pSens * 2.0 * rO
        if vTp == 3
            pObj1 := pEnt + pSens * 1.0 * rO
            pObj2 := pEnt + pSens * 1.5 * rO
            pObj3 := pEnt + pSens * 2.5 * rO
        if vTp == 4
            pObj1 := pEnt + pSens * 1.0 * rO
            pObj2 := o1 > 0 and math.abs(o1 - pEnt) > 1.2 * rO ? o1 : o2
            pObj3 := math.abs(o1 - pEnt) > 1.2 * rO ? o2 : o3
''')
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
    log.info("PREAL " + str.tostring(cPre) + " suivies " + str.tostring(cSuite) + " entrees " + str.tostring(cEnt) + " att " + str.tostring(cAtt) + " tou " + str.tostring(cTou) + " FINP")
'''
s=s.replace('indicator("ALIGN TABLEAU", shorttitle="TABLEAU"','indicator("BANC provisoire", shorttitle="BANC"')
open('/tmp/w/bancwt/VAR27.pine','w').write(s); print(s.count('request.security('),len(s))
