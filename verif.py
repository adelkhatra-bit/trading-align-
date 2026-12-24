import re
def f(src,dst):
    s=open(src).read()
    s=s.replace('indicator("ALIGN TABLEAU", shorttitle="TABLEAU"','indicator("BANC verif", shorttitle="BANC"')
    s,n=re.subn(r'int DEBUT_MOTEUR = .*','int DEBUT_MOTEUR = timestamp("Europe/Paris", 2026, 12, 20, 0, 0)',s); assert n==1
    s=s.rstrip('\n')+'''
if vSens != 0 and vSens[1] == 0
    log.info("R OR E" + str.format_time(VH, "MM-dd-HH:mm", "Europe/Paris") + " s" + str.tostring(vSens) + " e" + str.tostring(vEnt, "#.##") + " sl" + str.tostring(vStop, "#.##") + " t" + str.tostring(vObj, "#.##") + "/" + str.tostring(vObj3, "#.##") + " FIN")
if finPos != "" and timeframe.period == "1"
    log.info("R OR S" + str.format_time(time, "MM-dd-HH:mm", "Europe/Paris") + " p" + str.tostring(finPrix, "#.##") + " FIN")
if barstate.islast
    log.info("R NEST v" + str.tostring(vSens) + " e" + str.tostring(vEnt, "#.##") + " sl" + str.tostring(vStop, "#.##") + " sui" + str.tostring(stopEff, "#.##") + " t" + str.tostring(vObj, "#.##") + "/" + str.tostring(vObj2, "#.##") + "/" + str.tostring(vObj3, "#.##") + " zone" + str.tostring(zBas, "#.##") + " top" + str.tostring(ecartTop, "#.##") + " g" + str.tostring(gSens) + "/" + str.tostring(gEnt, "#.##") + "/" + str.tostring(gStop, "#.##") + "/" + str.tostring(gO1, "#.##") + " d" + str.tostring(d5) + str.tostring(d15) + str.tostring(d60) + str.tostring(d240) + str.tostring(dD) + str.tostring(dW) + " FIN")
'''
    if 'gSens' not in open(src).read(): s=s.replace('" g" + str.tostring(gSens) + "/" + str.tostring(gEnt, "#.##") + "/" + str.tostring(gStop, "#.##") + "/" + str.tostring(gO1, "#.##") + ','')
    s=s.replace('VH','vHeure' if 'UNIQUE' in src else 'time')
    open(dst,'w').write(s)
f('/tmp/w/UNIQUE.pine','/tmp/w/bancwt/VUNI.pine')
f('/tmp/w/PREVU.pine','/tmp/w/bancwt/VPREVU.pine')
f('/home/claude/trading-align-/align-bot/pine/ALIGN_TABLEAU.pine','/tmp/w/bancwt/VPROD.pine')
s=open('/tmp/w/bancwt/VUNI.pine').read()
s+='''
if casse != "" and time > timenow - 3 * 86400000
    log.info("R BTC " + str.format_time(time, "dd-HH:mm", "Europe/Paris") + " px" + str.tostring(close, "#.##") + str.replace_all(casse, "\\n", " / ") + " FIN")
'''
open('/tmp/w/bancwt/VCAS.pine','w').write(s)
