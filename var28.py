s=open('/tmp/w/bancwt/VAR27.pine').read()
def r(a,b,n=1):
    global s
    assert s.count(a)==n,(s.count(a),a[:90]); s=s.replace(a,b)
r('f_contreJour(int s) => jourFiltre and s != 0 and nz(dD) == -s','''f_forte(int s, int mini) =>
    bool ok = false
    float bas = ta.lowest(low, 10)
    float hau = ta.highest(high, 10)
    float ext = s == 1 ? bas : hau
    if s != 0 and array.size(zb) > 0
        for y = 0 to array.size(zb) - 1
            if array.get(zt, y) >= mini and f_couleur(y) == s and ext >= array.get(zb, y) - 0.25 * atr15 and ext <= array.get(zh, y) + 0.25 * atr15
                ok := true
    ok
bool forteA = f_forte(1, 4)
bool forteV = f_forte(-1, 4)
f_contreJour(int s) =>
    bool c = jourFiltre and s != 0 and nz(dD) == -s
    bool f = s == 1 ? forteA : forteV
    c and (vTp < 5 ? true : vTp == 5 ? false : vTp == 6 ? nz(d60) != s : vTp == 7 ? not f : vTp == 8 ? not (f and nz(d60) == s) : not (nz(d60) == s and nz(d15) == s))''')
r('str.tostring(f_distCouleur(vSens == 1 ? lx4 : hx4, vSens), "#.##")\n','str.tostring(f_distCouleur(vSens == 1 ? lx4 : hx4, vSens), "#.##") + " " + (vSens == 1 and forteA or vSens == -1 and forteV ? "1" : "0")\n')
open('/tmp/w/bancwt/VAR28.pine','w').write(s); print(len(s))
