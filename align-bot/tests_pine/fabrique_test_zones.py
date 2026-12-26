import re
s=open("align-bot/pine/ALIGN_TABLEAU.pine",encoding="utf-8").read()
def r(a,b,n=1):
    global s; assert s.count(a)==n,(s.count(a),a[:90]); s=s.replace(a,b)
r('indicator("ALIGN TABLEAU", shorttitle="TABLEAU"','indicator("ALIGN TEST ZONES", shorttitle="TEST ZONES"')
r('VERSION_MOTEUR = "M1-20261226-17"','VERSION_MOTEUR = "TEST-20261226-2"')
i=s.index("int DEBUT_MOTEUR ="); j=s.index("\n",i); s=s[:i]+'''gT0 = "0 · Test (aucune alerte, aucun effet sur ALIGN TABLEAU)"
modeTest = input.string("Actuel", "Entree a tester", options=["Actuel", "Bord de zone", "Mi-chemin", "Actuel + 5 min", "Bord + 5 min", "Bord + RSI"], group=gT0)
joursTest = input.int(20, "Jours mesures", minval=1, maxval=60, group=gT0)
fraisTest = input.float(30.0, "Frais par trade (points)", group=gT0)
float partRecul = modeTest == "Mi-chemin" ? 0.5 : str.contains(modeTest, "Bord") ? 1.0 : 0.0
int DEBUT_MOTEUR = timenow - joursTest * 86400000'''+s[j:]
i=s.index("int DEBUT_ACCORD ="); j=s.index("\n",i); s=s[:i]+"int DEBUT_ACCORD = 0"+s[j:]
r("time > timenow - 5 * 86400000","time > timenow - (joursTest + 1) * 86400000")
# entree sur recul / refus en zone opposee
r('''            if not na(orB)
                zBas  := orB
                zHaut := orH
''','''            if not na(orB)
                zBas  := orB
                zHaut := orH
                float bordT = m1Sens == 1 ? orH : orB
                if partRecul > 0 and (close - bordT) * m1Sens > 0
                    pEnt := close - partRecul * (close - bordT)
            if (str.contains(modeTest, "5 min") and nz(d5) != m1Sens) or (modeTest == "Bord + RSI" and ((nz(rsi5, 50) - 50) * m1Sens <= 0 or (nz(rsi15, 50) - 50) * m1Sens <= 0))
                parM1 := false
                pSens := na
                pEnt  := na
                pStop := na
''')
r('''f_moteur() =>
''','''// Vrai si le prix d'entree est a l'interieur d'une zone qui n'est pas de la couleur du trade.
f_enFace(int s, float ent, float st, array<float> zb, array<float> zh, float atr15, array<float> closes1h) =>
    bool dedans = false
    if s != 0 and array.size(zb) > 0
        for y = 0 to array.size(zb) - 1
            if ent >= array.get(zb, y) and ent <= array.get(zh, y) and f_couleur(y, zb, zh, atr15, closes1h) != s
                dedans := true
    dedans

f_moteur() =>
    var int tN = 0
    var int tG = 0
    var float tP = 0.0
    var int tNr = 0
    var int tGr = 0
    var float tPr = 0.0
    var bool tRouge = false
    var float tM1 = 0.0
    var float tM2 = 0.0
    var float tM3 = 0.0
    var string tL = ""
''')
r('''        vHeure := time
        if parM1 and not strict
''','''        vHeure := time
        tRouge := f_enFace(vSens, vEnt, vStop, zb, zh, atr15, closes1h)
        if parM1 and not strict
''')
r('''            finSens := vSens
            vSens := 0
''','''            finSens := vSens
            float tg = (finPrix - vEnt) * vSens - fraisTest
            tN += 1
            tG += tg > 0 ? 1 : 0
            tP += tg
            if tRouge
                tNr += 1
                tGr += tg > 0 ? 1 : 0
                tPr += tg
            if tg > tM1
                tM3 := tM2
                tM2 := tM1
                tM1 := tg
            else if tg > tM2
                tM3 := tM2
                tM2 := tg
            else if tg > tM3
                tM3 := tg
            tL := str.format_time(vHeure, "dd/MM HH:mm", "Europe/Paris") + (vSens == 1 ? " A " : " V ") + str.tostring(vEnt, "#") + (tRouge ? " R " : "   ") + str.tostring(tg, "#") + "\\n" + (str.length(tL) > 1200 ? str.substring(tL, 0, 1200) : tL)
            vSens := 0
''')
m=re.search(r"^    f_recent\(\) \? Etat\.new\((.*)\) : na$",s,re.M); assert m
s=s[:m.start()]+"    f_recent() ? Etat.new("+m.group(1)+", tN, tG, tP, tNr, tGr, tPr, tM1 + tM2 + tM3, tL) : na"+s[m.end():]
i=s.index("type Etat\n"); j=s.index("\n",s.index("array<int> zr",i)); 
s=s[:j]+"\n    int tN = 0\n    int tG = 0\n    float tP = 0.0\n    int tNr = 0\n    int tGr = 0\n    float tPr = 0.0\n    float tM = 0.0\n    string tL = \"\""+s[j:]
r('request.security(syminfo.tickerid, "1", f_moteur())','request.security(syminfo.tickerid, utDecl, f_moteur())')
k=s.index("// La semaine demande trop d'historique pour le moteur"); s=s[:k]+'''
// ═════════ AFFICHAGE DU TEST : zones 1, 2 et 3 de chaque cote ═════════
var array<line> traits = array.new<line>()
var array<label> noms = array.new<label>()
f_trace(int cote, int rang) =>
    [b, h, t, d] = f_zoneRang(close, atr15, porteeZones, zb, zh, zt, cote, rang)
    [pb, ph, pt, pd] = f_zoneRang(close, atr15, porteeZones, zb, zh, zt, cote, math.max(1, rang - 1))
    if not na(b) and (rang == 1 or b != pb)
        float e = cote == 1 ? h : b
        color c = cote == 1 ? color.lime : color.red
        array.push(traits, line.new(bar_index - 30, e, bar_index + 12 + rang * 8, e, color=c, width=2, style=line.style_dashed))
        array.push(noms, label.new(bar_index + 12 + rang * 8, e, (cote == 1 ? "ACHAT" : "SHORT") + " · zone " + str.tostring(rang) + "  " + str.tostring(e, format.mintick) + "  (" + str.tostring(t) + " rebonds)", style=label.style_label_left, color=color.new(c, 15), textcolor=cote == 1 ? color.black : color.white, size=size.small))
if barstate.islast
    while array.size(traits) > 0
        line.delete(array.pop(traits))
    while array.size(noms) > 0
        label.delete(array.pop(noms))
    if not na(zb)
        for rg = 1 to 3
            f_trace(1, rg)
            f_trace(-1, rg)
    var table tt = table.new(position.top_right, 1, 2, bgcolor=color.new(color.black, 10), border_width=1, border_color=color.gray)
    table.cell(tt, 0, 0, "TEST : " + modeTest + "  |  " + str.tostring(joursTest) + " jours, frais " + str.tostring(fraisTest) + "\\n" + str.tostring(etat.tN) + " trades, " + str.tostring(etat.tG) + " gagnes, " + str.tostring(etat.tP, "#") + " pts\\nSans les 3 meilleurs : " + str.tostring(etat.tP - etat.tM, "#") + " pts\\nEntres en zone opposee (R) : " + str.tostring(etat.tNr) + ", " + str.tostring(etat.tGr) + " gagnes, " + str.tostring(etat.tPr, "#") + " pts", text_color=color.white, text_size=size.small, text_halign=text.align_left)
    table.cell(tt, 0, 1, etat.tL, text_color=color.silver, text_size=size.tiny, text_halign=text.align_left)
'''
assert "alert(" not in re.sub(r"//.*","",s) and "alertcondition" not in s
open("/home/claude/test/ALIGN_TEST_ZONES_2.pine","w",encoding="utf-8").write(s); print(len(s),s.count("\n"))
