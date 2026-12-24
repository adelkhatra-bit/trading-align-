s=open('/tmp/w/bancwt/VAR28.pine').read()
def r(a,b,n=1):
    global s
    assert s.count(a)==n,(s.count(a),a[:90]); s=s.replace(a,b)
r('c and (vTp < 5 ? true : vTp == 5','c and (vTp < 5 ? true : vTp >= 10 ? nz(d60) != s : vTp == 5')
r('''        if f_accord(int(pSens), pEnt, pStop, parM1, d15, d60, d240, corps15, zb, zh, atr15, closes1h) != ""
''','''        if f_accord(int(pSens), pEnt, pStop, parM1, d15, d60, d240, corps15, zb, zh, atr15, closes1h) != "" or f_plus(int(pSens), pEnt, pStop, parM1 ? m1Ext : retStop)
''')
f='''f_devantOB(int s, float ent, float st, float b, float h) =>
    float d = s == 1 ? b - ent : ent - h
    not na(b) and not na(h) and d > 0.03 * math.abs(ent - st) and d < 0.6 * math.abs(ent - st)
f_dansOBc(float ent, float b, float h) => not na(b) and not na(h) and ent >= b and ent <= h
f_plus(int s, float ent, float st, float ext) =>
    bool dev = s == 1 ? f_devantOB(1, ent, st, vB60, vH60) or f_devantOB(1, ent, st, vB240, vH240) or f_devantOB(1, ent, st, vBD, vHD) : f_devantOB(-1, ent, st, aB60, aH60) or f_devantOB(-1, ent, st, aB240, aH240) or f_devantOB(-1, ent, st, aBD, aHD)
    bool ded = s == 1 ? f_dansOBc(ent, vB240, vH240) or f_dansOBc(ent, vBD, vHD) : f_dansOBc(ent, aB240, aH240) or f_dansOBc(ent, aBD, aHD)
    bool ob = s == 1 ? f_dedansA(ext, aBD, aHD) or f_dedansA(ext, aB240, aH240) or f_dedansA(ext, aB60, aH60) : f_dedansV(ext, vBD, vHD) or f_dedansV(ext, vB240, vH240) or f_dedansV(ext, vB60, vH60)
    bool zo = false
    if array.size(zb) > 0
        for y = 0 to array.size(zb) - 1
            if f_couleur(y) == s and ext >= array.get(zb, y) - 0.25 * atr15 and ext <= array.get(zh, y) + 0.25 * atr15
                zo := true
    vTp == 10 ? dev : vTp == 11 ? ded : vTp == 12 ? not (ob or zo) : vTp == 13 ? dev or ded : false
'''
a='f_forte(int s, int mini) =>'
i=s.index(a); s=s[:i]+f+s[i:]
r('(vSens == 1 and forteA or vSens == -1 and forteV ? "1" : "0")\n','(vSens == 1 and forteA or vSens == -1 and forteV ? "1" : "0")\n')
open('/tmp/w/bancwt/VAR29.pine','w').write(s); print(len(s))
