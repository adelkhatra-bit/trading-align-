import re
s=open('/home/claude/trading-align-/align-bot/pine/ALIGN_TABLEAU.pine').read()
s=s.replace('indicator("ALIGN TABLEAU", shorttitle="TABLEAU"','indicator("BANC verif", shorttitle="BANC"')
s,n=re.subn(r'int DEBUT_MOTEUR = .*','int DEBUT_MOTEUR = timestamp("Europe/Paris", 2026, 12, 19, 0, 0)',s); assert n==1
s=s.rstrip('\n')+'''
if preAlerte and time > timenow - 5 * 86400000
    log.info("R OR P" + str.format_time(time, "MM-dd-HH:mm", "UTC") + " s" + str.tostring(gSens) + " e" + str.tostring(gEnt, "#.##") + " sl" + str.tostring(gStop, "#.##") + " FIN")
if vSens != 0 and vSens[1] == 0 and barstate.isconfirmed
    log.info("R OR E" + str.format_time(vHeure, "MM-dd-HH:mm", "UTC") + " s" + str.tostring(vSens) + " e" + str.tostring(vEnt, "#.##") + " sl" + str.tostring(vStop, "#.##") + " t" + str.tostring(vObj, "#.##") + " FIN")
if refusNeuf and barstate.isconfirmed
    log.info("R OR A" + str.format_time(time, "MM-dd-HH:mm", "UTC") + " " + refus + " FIN")
if finPos != "" and barstate.isconfirmed
    log.info("R OR S" + str.format_time(time, "MM-dd-HH:mm", "UTC") + " p" + str.tostring(finPrix, "#.##") + " FIN")
'''
open('/tmp/w/bancwt/VFIN.pine','w').write(s)
