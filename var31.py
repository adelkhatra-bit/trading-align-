s=open('/tmp/w/bancwt/VAR30.pine').read()
def r(a,b,n=1):
    global s
    assert s.count(a)==n,(s.count(a),a[:90]); s=s.replace(a,b)
r('maxval=99999)','maxval=999999)')
r('int vS = int(varIn / 10000)\n','int vK = int(varIn / 10000)\nint vS = vK >= 10 ? 0 : vK\n')
r('else if estOr and nz(x15) != s and nz(corps15) != s','else if estOr and nz(x15) != s and nz(corps15) != s and not (vK == 11 and s == 1) and vK != 12 and not (vK == 13 and s == 1)')
r('m1Conf >= confMini and','m1Conf >= ((vK == 13 or vK == 15) and m1Sens == 1 ? 40 : vK == 14 ? 40 : confMini) and')
open('/tmp/w/bancwt/VAR31.pine','w').write(s)
