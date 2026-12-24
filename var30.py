s=open('/tmp/w/bancwt/VAR28.pine').read()
def r(a,b,n=1):
    global s
    assert s.count(a)==n,(s.count(a),a[:90]); s=s.replace(a,b)
r('int vTp = int(varIn / 100)\n','int vTp = int(varIn / 100) % 100\nint vS = int(varIn / 10000)\n')
r('nz(vBE, vEnt) : na\n        float parTp','nz(vBE, vEnt) : na\n        if vS >= 6 and not (vS == 6 ? vT1 : vS == 7 ? vT2 : vS == 8 ? vT1 : vT1)\n            brut := na\n        float parTp')
r('vT1 ? nz(vBE, vEnt) : na\n','vT1 and vS != 7 ? nz(vBE, vEnt) : na\n')
r('        if slS and barstate.isconfirmed and (vExt - vExtSL) * vSens > 0\n','        if slS and barstate.isconfirmed and (vExt - vExtSL) * vSens > 0 and (vS == 4 or vS == 6 or vS == 9 ? vT1 : vS == 5 ? false : vS == 7 or vS == 8 ? vT2 : true)\n')
r('f_structure(close, vSens, 0.5 * nz(atr15)','f_structure(close, vSens, (vS == 1 or vS == 6 ? 1.0 : vS == 2 or vS == 9 ? 1.5 : vS == 3 ? 2.0 : 0.5) * nz(atr15)')
open('/tmp/w/bancwt/VAR30.pine','w').write(s); print(len(s))
