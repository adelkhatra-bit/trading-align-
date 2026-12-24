s=open('/tmp/w/bancwt/VAR31.pine').read()
def r(a,b,n=1):
    global s
    assert s.count(a)==n,(s.count(a),a[:90]); s=s.replace(a,b)
r('f_accord(int s, float ent','''f_zoneEntre(int s, float ent, float st, int mini, float a15) =>
    bool ok = false
    if s != 0 and array.size(zb) > 0
        for y = 0 to array.size(zb) - 1
            if array.get(zt, y) >= mini and f_role(array.get(zb, y), array.get(zh, y), estOr ? seuilOr : a15, closes1h) == s and array.get(zh, y) >= math.min(ent, st) and array.get(zb, y) <= math.max(ent, st)
                ok := true
    ok
// 21 : 1 h d'accord + zone ; 22 : achats seuls ; 23 : sans zone ; 24 : zone forte ; 25 : 4 h d'accord ou neutre et jour non contre ; 26 : note seule, 15 min gardee ; 27 : 21 + 15 min pas contre
f_tot(int s, float ent, float st, float x15, float x60, float xD, float a15) =>
    estOr and vK >= 21 and vK <= 27 and s != 0 and nz(x60) == s and (vK != 22 or s == 1) and (vK == 23 or f_zoneEntre(s, ent, st, vK == 24 ? 4 : 2, a15)) and (vK != 27 or nz(x15) != -s) and (vK != 25 or nz(xD) != -s)
f_accord(int s, float ent''')
r('and not (vK == 11 and s == 1)','and (vK == 26 or not f_tot(s, ent, st, x15, x60, dD, atr15)) and not (vK == 11 and s == 1)')
r('m1Conf >= ((vK == 13','m1Conf >= (f_tot(m1Sens, close, m1Stop, d15, d60, dD, atr15) ? 15 : (vK == 13')
open('/tmp/w/bancwt/VAR32.pine','w').write(s)
