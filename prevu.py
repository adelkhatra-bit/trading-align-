# Ajoute le trace PREVU des pre-alertes au script officiel, avant la mise en moteur unique.
import subprocess
src=subprocess.check_output(['git','-C','/home/claude/trading-align-','show','bbe9eba7334be88cebb9c3fa42a8d31dcd81c947:align-bot/pine/ALIGN_TABLEAU.pine'],text=True)
s=src
def r(a,b,n=1):
    global s
    assert s.count(a)==n,(s.count(a),a[:90]); s=s.replace(a,b)
r('pre == -1 ? time[kh] : pre == 1 ? time[kl] : na]','pre == -1 ? time[kh] : pre == 1 ? time[kl] : na,\n     pre == -1 ? math.min(low[kh], eh - 0.8 * a) : pre == 1 ? math.max(high[kl], el + 0.8 * a) : na]')
r('atr1, preSens, preExt, preT] =','atr1, preSens, preExt, preT, preDecl] =')
i=s.index('float m1Serre = '); j=s.index('var int m1Pris = na')
s=s[:i]+'''f_stopM1(float ext, int sens, float ent, float atr1) =>
    float serre = sens == 1 ? math.min(ext - margeConf * atr15, ent - atr1) : math.max(ext + margeConf * atr15, ent + atr1)
    // Stop de depart derriere la structure ; si elle est a plus de 2 ATR 15 min, derriere la meche.
    float large = f_structure(ext, sens, 0.0, false) - sens * margeSL * atr15
    slStructure and not na(large) and math.abs(ent - large) <= 2 * atr15 ? (sens == 1 ? math.min(large, serre) : math.max(large, serre)) : serre
float m1Stop = m1Sens == 0 ? na : f_stopM1(m1Ext, m1Sens, close, atr1)
'''+s[j:]
i=s.index('        float r = math.abs(pEnt - pStop)\n'); j=s.index('// ───────────────────────────── micro bougies')
s=s[:i]+'''        [o1, o2, o3] = f_objectifs(pEnt, pStop, pSens)
        pObj1 := o1
        pObj2 := o2
        pObj3 := o3

'''+s[j:]
r('float pSens = na\nfloat pEnt  = na','''// Les objectifs : les zones suivantes dans le sens du trade, a au moins une fois le risque.
f_objectifs(float ent, float st, float sens) =>
    float r = math.abs(ent - st)
    float o1 = na
    float o2 = na
    float o3 = na
    int n = array.size(zb)
    if n > 0
        for y = 0 to n - 1
            float v = sens == 1 ? array.get(zb, y) : array.get(zh, y)
            if (v - ent) * sens >= r
                if na(o1) or (v - ent) * sens < (o1 - ent) * sens
                    o3 := o2
                    o2 := o1
                    o1 := v
                else if na(o2) or (v - ent) * sens < (o2 - ent) * sens
                    o3 := o2
                    o2 := v
                else if na(o3) or (v - ent) * sens < (o3 - ent) * sens
                    o3 := v
    float a = na(o1) ? ent + sens * r * gainMini : o1
    float b = na(o2) ? a + sens * r * 1.5 : o2
    [a, b, na(o3) ? b + sens * r * 1.5 : o3]
float pSens = na
float pEnt  = na''')
r('// Le chemin du stop suiveur :','''// ───────────────────────────── pre-alerte : les niveaux PREVUS ─────────────────────────────
// Adel, 24 decembre : " quand il y a une prealerte, ce serait bien qu'il y ait le point d'entree, le SL et les TP ".
// Entree prevue = le prix que la bougie doit franchir EN CLOTURE pour confirmer. Memes regles de stop et d'objectifs
// que la vraie entree. Rien n'est ouvert : le trace disparait apres 15 minutes, si l'extreme casse, ou a l'entree.
var int   gSens = 0
var float gExt  = na
var float gEnt  = na
var float gStop = na
var float gO1   = na
var float gO2   = na
var float gO3   = na
var int   gT    = na
if moteurActif and nouveau and barstate.isconfirmed and preBon and vSens == 0 and not reel and not ferme and not m1Entre and finPos == "" and nz(gT) != preT and nz(m1Pris) != preT
    gT    := preT
    gSens := preSens
    gExt  := preExt
    gEnt  := preDecl
    gStop := f_stopM1(preExt, preSens, preDecl, atr1)
    [q1, q2, q3] = f_objectifs(gEnt, gStop, float(gSens))
    gO1 := q1
    gO2 := q2
    gO3 := q3
else if gSens != 0 and (vSens != 0 or m1Entre or ferme or (close - gExt) * gSens < 0 or time - gT > 15 * 60000)
    gSens := 0
// Le retournement est confirme mais l'entree est refusee : on dit pourquoi, au lieu de laisser la pre-alerte sans suite.
var string refus  = ""
var int    refusT = na
var int    refusM = na
bool refusNeuf = false
if moteurActif and m1Entre and vSens == 0 and finPos == "" and not reel and not ferme and nz(refusM) != m1T
    string motif = f_contreJour(m1Sens) ? "contre la tendance du jour" : not f_stopLarge(close, m1Stop) ? "stop trop serre" : not f_bonneZone(m1Sens, m1Ext) ? "pas parti d'une zone de la bonne couleur" : ""
    if motif != ""
        refusNeuf := gSens[1] == m1Sens
        refus  := (m1Sens == 1 ? "ACHAT" : "VENTE") + " refuse : " + motif
        refusT := time
        refusM := m1T
if vSens != 0 or gSens != 0 or (not na(refusT) and time - refusT > 15 * 60000)
    refus := ""

// Le chemin du stop suiveur :''')
r('float aEnt  = enPos ? vEnt   : pEnt','bool  gOn   = not enPos and gSens != 0\nfloat aEnt  = enPos ? vEnt   : gOn ? gEnt : pEnt')
r('float aStop = enPos ? vStop : pStop','float aStop = enPos ? vStop : gOn ? gStop : pStop')
r('float aObj1 = enPos ? vObj   : pObj1','float aObj1 = enPos ? vObj   : gOn ? gO1 : pObj1')
r('float aObj2 = enPos ? vObj2  : pObj2','float aObj2 = enPos ? vObj2  : gOn ? gO2 : pObj2')
r('float aObj3 = enPos ? vObj3  : pObj3','float aObj3 = enPos ? vObj3  : gOn ? gO3 : pObj3')
r('float aSens = enPos ? float(vSens) : pSens','float aSens = enPos ? float(vSens) : gOn ? float(gSens) : pSens')
r('if reel and reelPris and not enPos\n','''if gOn
    verdict := gSens == 1 ? "👀 PRE-ALERTE ACHAT" : "👀 PRE-ALERTE VENTE"
    fond    := color.new(color.gray, 15)
    raison  := "N'ENTRE PAS ENCORE : attends une cloture " + (gSens == 1 ? "au-dessus de " : "sous ") + str.tostring(gEnt, format.mintick) + ", puis ENTRY READY"

if not enPos and not gOn and refus != ""
    verdict := "⛔ PAS D'ENTREE"
    fond    := color.new(color.gray, 15)
    raison  := refus + ". N'entre pas"

if reel and reelPris and not enPos
''')
r('        if nbObj >= 3 and not na(aObj3) and not (enPos and vT3)\n','        if nbObj >= 3 and not na(aObj3) and not (enPos and vT3)\n')
r('            lT3 := a5\n            eT3 := b5\n','''            lT3 := a5
            eT3 := b5
    // Les niveaux prevus, en gris pointille : jamais confondus avec une position ouverte.
    if voirLignes and gOn
        color gris = color.new(color.gray, 25)
        [a1, b1] = f_barre(gEnt, "PREVU · ENTREE " + (gSens == 1 ? "ACHAT  " : "VENTE  ") + f_px(gEnt) + (aTop ? "   |   TopStep " + f_top(gEnt) : ""), gris, line.style_dotted, 2)
        lEnt := a1
        eEnt := b1
        [a2, b2] = f_barre(gStop, "PREVU · STOP  " + f_px(gStop), gris, line.style_dotted, 1)
        lSl := a2
        eSl := b2
        [a3, b3] = f_barre(gO1, "PREVU · TP 1  " + f_px(gO1), gris, line.style_dotted, 1)
        lT1 := a3
        eT1 := b3
        if nbObj >= 2
            [a4, b4] = f_barre(gO2, "PREVU · TP 2  " + f_px(gO2), gris, line.style_dotted, 1)
            lT2 := a4
            eT2 := b4
        if nbObj >= 3
            [a5, b5] = f_barre(gO3, "PREVU · TP 3  " + f_px(gO3), gris, line.style_dotted, 1)
            lT3 := a5
            eT3 := b5
''')
r('''(preSens == 1 ? "HAUSSE" : "BAISSE") + "."
         + "\\nN'entre pas encore : attends ENTRY READY."''','''(preSens == 1 ? "HAUSSE" : "BAISSE") + "."
         + (gOn ? "\\nPrevu, si la bougie cloture " + (gSens == 1 ? "au-dessus de " : "sous ") + f_px(gEnt) + f_bipTop(gEnt)
         + "\\nStop prevu  " + f_px(gStop) + f_bipTop(gStop) + "\\nTP 1 prevu  " + f_px(gO1) + f_bipTop(gO1) : "")
         + "\\nN'entre pas encore : attends ENTRY READY."''')
r('// Un seul rappel, 3 a 10 minutes apres,','''// La pre-alerte annoncee est confirmee par la bougie mais refusee par une regle mesuree : le dire une fois.
if bonneUT and refusNeuf
    string tRef = "⛔ PAS D'ENTREE — " + syminfo.ticker + "  " + refus
         + "\\nLa pre-alerte est annulee : n'entre pas."
    alert(f_bip(tRef, f_jbase("PREPARATION") + f_jsens(m1Sens) + f_jtexte(tRef)), alert.freq_once_per_bar_close)
// Un seul rappel, 3 a 10 minutes apres,''')
r('''    string tPlan = "✅ ENTRY READY, ENTREE CONFIRMEE — " + syminfo.ticker + "  " + bipSens
''','''    string tPlan = "✅ ENTRY READY, ENTREE CONFIRMEE — " + syminfo.ticker + "  " + bipSens
         + "\\n👉 ENTRE TOUT DE SUITE, au prix du marche"
''')

# --- cassures : zones, order blocks, FVG
r('// ───────────────────────────── pre-alerte : les niveaux PREVUS','''// ───────────────────────────── cassures : zones, order blocks, FVG ─────────────────────────────
// Adel, 24 decembre : " est-ce qu'on recoit un message pour dire que ca a casse la resistance ou l'OB, ou mange la FVG ? "
// Tout est juge en CLOTURE de l'unite concernee, jamais sur une meche. Information seulement, aucune entree.
f_fvg() =>
    var float hB = na
    var float hH = na
    var float bB = na
    var float bH = na
    // Comblee : le prix a traverse tout le vide laisse par trois bougies.
    if not na(hB) and low <= hB
        hB := na
        hH := na
    if not na(bH) and high >= bH
        bB := na
        bH := na
    if low > high[2] and close[1] > open[1]
        hB := high[2]
        hH := low
    if high < low[2] and close[1] < open[1]
        bB := high
        bH := low[2]
    [hB[1], hH[1], bB[1], bH[1]]
[f60B, f60H, g60B, g60H]     = request.security(syminfo.tickerid, "60",  f_fvg(), lookahead=barmerge.lookahead_on)
[f240B, f240H, g240B, g240H] = request.security(syminfo.tickerid, "240", f_fvg(), lookahead=barmerge.lookahead_on)
f_bords(float bas, float haut) => str.tostring(bas, format.mintick) + " - " + str.tostring(haut, format.mintick)
f_perdu(float bas, float avBas, float avHaut, string nom) => na(bas) and not na(avBas) ? "\\n" + nom + "  " + f_bords(avBas, avHaut) : ""
string casse = ""
if moteurActif and barstate.isconfirmed
    casse += f_perdu(aB60,  aB60[1],  aH60[1],  "🟥 Order block ACHAT 1 h casse a la baisse")
    casse += f_perdu(aB240, aB240[1], aH240[1], "🟥 Order block ACHAT 4 h casse a la baisse")
    casse += f_perdu(aBD,   aBD[1],   aHD[1],   "🟥 Order block ACHAT jour casse a la baisse")
    casse += f_perdu(vB60,  vB60[1],  vH60[1],  "🟩 Order block VENTE 1 h casse a la hausse")
    casse += f_perdu(vB240, vB240[1], vH240[1], "🟩 Order block VENTE 4 h casse a la hausse")
    casse += f_perdu(vBD,   vBD[1],   vHD[1],   "🟩 Order block VENTE jour casse a la hausse")
    casse += f_perdu(f60B,  f60B[1],  f60H[1],  "🧲 FVG haussiere 1 h comblee")
    casse += f_perdu(f240B, f240B[1], f240H[1], "🧲 FVG haussiere 4 h comblee")
    casse += f_perdu(g60B,  g60B[1],  g60H[1],  "🧲 FVG baissiere 1 h comblee")
    casse += f_perdu(g240B, g240B[1], g240H[1], "🧲 FVG baissiere 4 h comblee")
// Une resistance ou un support touche au moins 3 jours differents change de couleur : la derniere cloture 1 h l'a franchi.
var float derC1h = na
if moteurActif and barstate.isconfirmed and not na(closes1h)
    if array.size(closes1h) > 1
        float c1h = array.last(closes1h)
        if not na(derC1h) and c1h != derC1h and array.size(zb) > 0
            array<float> avant = array.copy(closes1h)
            array.pop(avant)
            float s1h = estOr ? seuilOr : atr15
            for x = 0 to array.size(zb) - 1
                int ra = f_role(array.get(zb, x), array.get(zh, x), s1h, avant)
                int rb = f_role(array.get(zb, x), array.get(zh, x), s1h, closes1h)
                if array.get(zt, x) >= 3 and ra * rb == -1
                    casse += "\\n" + (rb == 1 ? "🟩 RESISTANCE cassee, elle devient support  " : "🟥 SUPPORT casse, il devient resistance  ") + f_bords(array.get(zb, x), array.get(zh, x)) + " (" + str.tostring(array.get(zt, x)) + " jours)"
        derC1h := c1h

// ───────────────────────────── pre-alerte : les niveaux PREVUS''')
r('// 1. le plan vient d\'etre trace sur le graphique','''// Une zone, un order block ou une FVG vient de ceder : un seul message par minute, tout regroupe.
if bonneUT and barstate.isconfirmed and casse != ""
    string tC = "🧨 CASSURE — " + syminfo.ticker + "  " + f_px(close) + casse
         + "\\n" + f_grosses(0)
         + "\\nCe n'est pas une entree : attends ENTRY READY."
    alert(f_bip(tC, f_jbase("CASSURE_ZONE") + f_jsens(close >= open ? 1 : -1) + f_jtexte(tC)), alert.freq_once_per_bar_close)
// 1. le plan vient d'etre trace sur le graphique''')
open('/tmp/w/PREVU.pine','w').write(s); print('ok',len(s.split('\n')))
