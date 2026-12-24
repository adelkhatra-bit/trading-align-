import re,sys
sys.path.insert(0,'/tmp/w')
src=open('/tmp/w/accord.py').read()
fn=re.search(r"fn='''(.*?)'''",src,re.S).group(1).replace("\\'","'")
P='/home/claude/trading-align-/align-bot/pine/ALIGN_TABLEAU.pine'
s=open(P).read()
def r(a,b,n=1):
    global s
    assert s.count(a)==n,(s.count(a),a[:110]); s=s.replace(a,b)
fn=fn.replace('ACTIF','accordStrict')
fn=re.sub(r'// Mesure moteur complet, 19 octobre.*\n','''// Mesure moteur complet, frais compris, avec l'entree au retour sur le niveau annonce :
// or, 19 octobre - 24 decembre 2026 : avant 408 entrees +605 points (47 % gagnantes, creux 102) ; apres 152 entrees
// +516 points (55 % gagnantes, creux 74). BTC, 26 octobre - 24 decembre : avant 226 entrees +11 839 points (creux 2 106) ;
// apres 179 entrees +15 037 (creux 2 571). Les entrees retirees sur l'or ne rapportaient rien au total.
''',fn)
r('bool zoneCouleur = estBtc\n','bool zoneCouleur = estBtc\nbool accordStrict = estOr or estBtc\n')
r('''        // 60 jours au plus : toutes les unites de temps disposent alors des memes zones. Mesure or, memes trades.
''','''        // Or : 60 jours au plus, toutes les unites de temps disposent alors des memes zones. Mesure, memes trades.
        // BTC : tout l'historique. Du 3 au 6 decembre 2026 il evoluait sous ses 60 derniers jours : sans zone, plus une
        // seule entree, et +515 points au lieu de +5 856 sur la semaine.
''')
r('int(time / 86400000) - 60)','int(time / 86400000) - (estBtc ? 5000 : 60))')
anc="// L'extreme du retournement est dans une zone de sa couleur"
r(anc,fn+anc)
r('    // Le filtre mesure : M15 et M5','    corps15 = request.security(syminfo.tickerid, "15", math.sign(close - open)[1], lookahead=barmerge.lookahead_on)\n\n    // Le filtre mesure : M15 et M5')
A='d15, d60, d240, corps15, zb, zh, atr15, closes1h'
x='        // Les objectifs : les zones suivantes dans le sens du trade, a au moins une fois le risque.\n'
r(x,f'''        // Tout doit confirmer : sinon, pas de plan.
        if not na(pEnt) and not na(pStop) and nz(pSens) != 0
            if f_accord(int(pSens), pEnt, pStop, parM1, {A}) != ""
                pSens := na
                pEnt  := na
                pStop := na
                parM1 := false
                parCassure := false
'''+x)
q='"pas parti d\'une zone de la bonne couleur" : ""'
r(q,'"pas parti d\'une zone de la bonne couleur" : f_accord(m1Sens, close, m1Stop, true, '+A+')')
# ancienne pre-alerte : supprimee
r(', m1Sens, m1T, preSens, preExt, preT, m1Pris, m1Entre, preBon, ',', m1Sens, m1T, m1Entre, ')
r('    int preSens = 0\n    float preExt = na\n    int preT = na\n    int m1Pris = na\n    bool m1Entre = false\n    bool preBon = false\n','    bool m1Entre = false\n')
i=s.index("    // La pre-alerte n'annonce jamais de niveau"); j=s.index('\n',s.index('    bool preBon = preSens',i))+1; s=s[:i]+s[j:]
r('[m1Sens, m1Ext, m1T, atr1, preSens, preExt, preT, preDecl]','[m1Sens, m1Ext, m1T, atr1]')
i=s.index('    // Pre-alerte : le meme retournement, une etape plus tot'); j=s.index('// Stop derriere l\'extreme',i)
s=s[:i]+'    [sens, vente ? eh : achat ? el : na, vente ? time[kh] : achat ? time[kl] : na, a]\n'+s[j:]
for l in ['int preSens = etat.preSens\n','float preExt = etat.preExt\n','int preT = etat.preT\n','int m1Pris = etat.m1Pris\n','bool preBon = etat.preBon\n']: r(l,'')
# annonce puis entree
i=s.index('    // ───────────────────────────── pre-alerte : les niveaux PREVUS'); j=s.index("    // Le retournement est confirme mais l'entree est refusee",i); s=s[:i]+s[j:]
r('''    if moteurActif and vSens == 0 and not reel and not ferme and time >= DEBUT_MOTEUR and barstate.isconfirmed and plan and sensOk and microOk and gain1 >= 1.0
''','''    // ───────────────────────────── annoncer, puis entrer ─────────────────────────────
    // Adel, 24 decembre : " quand on recoit une prealerte, je veux qu'on voie sur le graphique le point d'entree ; une fois
    // qu'il est revenu toucher le point d'entree, on recoit un message : entrez tout de suite ". La pre-alerte est donc
    // un plan complet ou tout est d'accord ; l'entree se fait au prix annonce, quand il est touche dans les 15 minutes.
    // Sinon elle est annulee, et le tableau le dit.
    var int   gSens = 0
    var float gEnt  = na
    var float gStop = na
    var float gO1   = na
    var float gO2   = na
    var float gO3   = na
    var int   gT    = na
    var bool  gM1   = false
    string annule = ""
    bool pret = moteurActif and vSens == 0 and not reel and not ferme and time >= DEBUT_MOTEUR and barstate.isconfirmed and plan and sensOk and microOk and gain1 >= 1.0
    bool ouvrir = pret and not accordStrict
    if accordStrict and barstate.isconfirmed
        if gSens != 0
            bool touche = gSens == 1 ? low <= gEnt : high >= gEnt
            bool parti  = not touche and (gSens == 1 ? high >= gO1 : low <= gO1)
            if vSens != 0 or reel or ferme or parti or time - gT > 15 * 60000
                annule := vSens != 0 or reel ? "" : ferme ? "le marche ferme" : parti ? "TP 1 atteint sans revenir sur l'entree" : "le prix n'est pas revenu en 15 min"
                gSens := 0
            else if touche
                ouvrir := true
                pSens := float(gSens)
                pEnt  := gEnt
                pStop := gStop
                pObj1 := gO1
                pObj2 := gO2
                pObj3 := gO3
                parM1 := gM1
                gSens := 0
        if pret and not ouvrir
            gSens := int(pSens)
            gEnt  := pEnt
            gStop := pStop
            gO1   := pObj1
            gO2   := pObj2
            gO3   := pObj3
            gT    := time
            gM1   := parM1
            annule := ""
            if parM1
                m1Pris := m1T
    if ouvrir
''')
r('        if parM1\n            m1Pris := m1T\n\n    // Position REELLE','        if parM1 and not accordStrict\n            m1Pris := m1T\n\n    // Position REELLE')
r('    if moteurActif and m1Entre and vSens == 0 and finPos == "" and not reel and not ferme and nz(refusM) != m1T\n','''    if annule != ""
        refusNeuf := true
        refus  := "pre-alerte annulee, " + annule
        refusT := time
    else if moteurActif and m1Entre and vSens == 0 and gSens == 0 and finPos == "" and not reel and not ferme and nz(refusM) != m1T
''')
r('            refusNeuf := gSens[1] == m1Sens\n','')
# affichage
r('raison  := "N\'ENTRE PAS ENCORE : attends une cloture " + (gSens == 1 ? "au-dessus de " : "sous ") + str.tostring(gEnt, format.mintick) + ", puis ENTRY READY"','raison  := "N\'ENTRE PAS ENCORE : attends le retour a " + str.tostring(gEnt, format.mintick) + ", puis ENTRY READY"')
r('         + "\\n👉 ENTRE TOUT DE SUITE, au prix du marche"\n','         + "\\n👉 ENTRE TOUT DE SUITE" + (accordStrict ? ", le prix a touche l\'entree annoncee" : ", au prix du marche")\n')
i=s.index('// Pre-alerte du moteur M1 : une seule par sommet'); j=s.index('// 1 bis. la ligne de retournement vient de casser',i)
s=s[:i]+'''// Pre-alerte : tout est d'accord, les niveaux sont traces en gris pointille. Une seule par plan annonce.
var float preEnt = na
var int   preBar = na
bool preAlerte = bonneUT and moteurActif and barstate.isconfirmed and gOn and (nz(gSens[1]) != gSens or nz(gEnt[1]) != gEnt)
if preAlerte
    preBar := bar_index
    string tPre = "👀 PRE-ALERTE — " + syminfo.ticker + "  " + (gSens == 1 ? "ACHAT" : "VENTE") + ", tout est d'accord"
         + "\\nEntree prevue  " + f_px(gEnt) + f_bipTop(gEnt)
         + "\\nStop prevu  " + f_px(gStop) + f_bipTop(gStop)
         + "\\nTP 1 prevu  " + f_px(gO1) + f_bipTop(gO1)
         + (nbObj >= 2 ? "\\nTP 2 prevu  " + f_px(gO2) + f_bipTop(gO2) : "")
         + (nbObj >= 3 ? "\\nTP 3 prevu  " + f_px(gO3) + f_bipTop(gO3) : "")
         + "\\n" + f_grosses(gSens)
         + "\\nN'entre pas encore : attends que le prix revienne a l'entree. Le message ENTRE TOUT DE SUITE arrive."
    alert(f_bip(tPre, f_jbase("PREPARATION") + f_jsens(gSens) + f_jtexte(tPre)), alert.freq_once_per_bar_close)
// La pre-alerte n'a pas donne d'entree : le dire une fois, avec la raison.
if bonneUT and refusNeuf
    string tRef = "⛔ PAS D'ENTREE — " + syminfo.ticker + "  " + refus
         + "\\nN'entre pas. Si tu as place un ordre, retire-le."
    alert(f_bip(tRef, f_jbase("PREPARATION") + f_jsens(nz(gSens[1])) + f_jtexte(tRef)), alert.freq_once_per_bar_close)
// Un seul rappel si le prix n'est pas encore revenu apres 5 minutes.
if bonneUT and gOn and barstate.isconfirmed and bar_index - nz(preBar) == 5
    string tRel = "👀👀 TOUJOURS EN PREPARATION — " + syminfo.ticker + "  " + (gSens == 1 ? "ACHAT" : "VENTE")
         + "\\nEntree prevue  " + f_px(gEnt) + f_bipTop(gEnt)
         + "\\nN'entre pas encore : attends ENTRE TOUT DE SUITE."
    alert(f_bip(tRel, f_jbase("PREPARATION") + f_jsens(gSens) + f_jtexte(tRel)), alert.freq_once_per_bar_close)
'''+s[j:]
r('var float preEnt = na\n','')
open(P,'w').write(s); print(len(s.split('\n')),s.count('request.security('))
