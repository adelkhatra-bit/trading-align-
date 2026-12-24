# Applique la regle " accord complet " au moteur (PREVU = banc, ou production = moteur unique)
def patch(s,prod):
    def r(a,b,n=1):
        nonlocal s
        assert s.count(a)==n,(s.count(a),a[:100]); s=s.replace(a,b)
    ind='    ' if prod else ''
    fn='''// ───────────────────────────── accord complet ─────────────────────────────
// Adel, 24 decembre : " il ne faut pas que tu sois d'accord a moitie ". Une entree n'est annoncee que si tout la
// confirme ; sinon le tableau dit ce qui manque. Rend "" quand tout est d'accord.
// Mesure moteur complet, 19 octobre - 24 decembre 2026 (or) et 26 octobre - 24 decembre 2026 (BTC), frais compris : voir la PR.
f_accord(int s, float ent, float st, bool declencheur, float x15, float x60, float x240, float corps15, array<float> zb, array<float> zh, float atr15, array<float> closes1h) =>
    string m = ""
    if ACTIF and s != 0
        if (ent - st) * s <= 0
            m := "le stop est du mauvais cote"
        else if stopMini > 0 and math.abs(ent - st) < stopMini * nz(atr15)
            m := "stop trop serre"
        else if nz(x240) == -s
            m := "la 4 h est contre"
        else if estBtc and not declencheur
            m := "pas de retournement confirme en 5 min"
        else if estOr and nz(x60) == -s
            m := "la 1 h est contre"
        else if estOr and nz(x15) != s and nz(corps15) != s
            m := "la 15 min ne confirme pas"
        else if estOr and array.size(zb) > 0
            float devant = na
            for y = 0 to array.size(zb) - 1
                float b = array.get(zb, y)
                float h = array.get(zh, y)
                if st >= b and st <= h
                    m := "le stop tombe au milieu d'une zone"
                if f_role(b, h, seuilOr, closes1h) != s and (s == 1 ? h > ent : b < ent)
                    float d = math.max(0.0, s == 1 ? b - ent : ent - h)
                    devant := na(devant) ? d : math.min(devant, d)
            // Deja dans la zone d'en face, elle est en train de ceder ; juste devant, elle arrete le prix.
            if m == "" and not na(devant) and devant > 0.03 * math.abs(ent - st) and devant < 0.6 * math.abs(ent - st)
                m := s == 1 ? "une resistance est juste devant" : "un support est juste devant"
    m
'''
    anc='// L\'extreme du retournement est dans une zone de sa couleur'
    r(anc,fn+anc)
    r(ind+'// Le filtre mesure : M15 et M5',ind+'corps15 = request.security(syminfo.tickerid, "15", math.sign(close - open)[1], lookahead=barmerge.lookahead_on)\n\n'+ind+'// Le filtre mesure : M15 et M5')
    A='d15, d60, d240, corps15, zb, zh, atr15, closes1h'
    x='        // Les objectifs : les zones suivantes dans le sens du trade, a au moins une fois le risque.\n' if prod else '    // Les objectifs : les zones suivantes dans le sens du trade, a au moins une fois le risque.\n'
    i2=x[:len(x)-len(x.lstrip())]
    r(x,f'''{i2}// Tout doit confirmer : sinon, pas de plan.
{i2}if not na(pEnt) and not na(pStop) and nz(pSens) != 0
{i2}    if f_accord(int(pSens), pEnt, pStop, parM1, {A}) != ""
{i2}        pSens := na
{i2}        pEnt  := na
{i2}        pStop := na
{i2}        parM1 := false
{i2}        parCassure := false
'''+x)
    # pre-alerte : seulement si l'entree prevue serait acceptee
    import re
    m=re.search(r'gStop := (f_stopM1\(preExt, preSens, preDecl.*\))\n',s); call=m.group(1)
    sl='f_stopLarge(preDecl, preStop, atr15)' if prod else 'f_stopLarge(preDecl, preStop)'
    m=re.search(r'\n'+ind+r'bool preBon = (preSens != 0 and .*)\n',s); old=m.group(0)
    s=s.replace(old,f"\n{ind}bool  preDepart = {m.group(1)}\n{ind}// Elle n'est annoncee que si l'entree prevue serait acceptee : memes regles que la vraie entree.\n{ind}float preStop = preDepart ? {call} : na\n{ind}bool  preBon = preDepart and (not ACTIF or {sl} and f_accord(preSens, preDecl, preStop, true, {A}) == \"\")\n",1)
    r('gStop := '+call,'gStop := preStop')
    q='"pas parti d\'une zone de la bonne couleur" : ""'
    r(q,'"pas parti d\'une zone de la bonne couleur" : f_accord(m1Sens, close, m1Stop, true, '+A+')')
    return s
