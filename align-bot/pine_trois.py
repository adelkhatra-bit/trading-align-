"""Trois indicateurs identiques, un par marche, produits a partir d'UNE source : l'officielle v64 installee + des DESSINS.

    python3 pine_trois.py DOSSIER_DE_SORTIE

TABLEAU GOLD, TABLEAU BTC et TABLEAU DOLLAR ont le meme code ; seuls leur nom et leur marche changent, et TradingView garde les reglages de chacun a part.
Le moteur n'est pas modifie : chaque ajout est une insertion de dessin, et `sans_ajouts` rend la v64 a l'identique (verifie par test).
"""
import pathlib
import re
import sys

from pine_construire import ALIAS, AUTEUR, NOM, SOURCE, VERSION, autonomes, fonctions, nu

OFFICIEL = pathlib.Path(__file__).resolve().parent / "pine" / "officiel" / "ALIGN_TABLEAU_v64.pine.txt"
MARCHES = {"GOLD": "XAU", "BTC": "BTC", "DOLLAR": "DXY"}

# (repere exact dans la v64, texte ajoute, "avant" ou "apres")
AJOUTS = [
    ('porteeZones = input.int(', '''voirOB     = input.bool(true, "Dessiner les order blocks 5 min, 15 min, 1 h et 4 h", group=gA)
voirVif    = input.bool(true, "Dessiner en temps reel les zones et order blocks EN CONSTRUCTION", group=gA)
voirRetest = input.bool(true, "Dessiner l'ancien support devenu resistance (et l'inverse) a retester", group=gA)
voirMilieu = input.bool(true, "Tracer le milieu exact (50 %) des zones", group=gA)
voirTour   = input.bool(true, "Dessiner le retournement 1 min en construction", group=gA)
''', "avant"),
    ('    array<int> zc = na\n', '''    float o15AB = na
    float o15AH = na
    float o15VB = na
    float o15VH = na
    float o60AB = na
    float o60AH = na
    float o60VB = na
    float o60VH = na
    float rtAB = na
    float rtAH = na
    float rtVB = na
    float rtVH = na
''', "apres"),
    ("// Bords de la zone solide d'ou part le rebond", '''// DESSIN : l'extreme en cours de la 15 min (meme calcul que f_vrais, avant ses 3 ATR de confirmation) et l'order block de la bougie en cours.
f_vif() =>
    float a = ta.atr(14)
    var int d = 0
    var float hi = na
    var float lo = na
    if na(a) or na(hi)
        hi := high
        lo := low
    else
        if d >= 0 and high > hi
            hi := high
        if d <= 0 and low < lo
            lo := low
        if d >= 0 and hi - low >= 3.0 * a
            d := -1
            lo := low
        else if d <= 0 and high - lo >= 3.0 * a
            d := 1
            hi := high
    [d, d == -1 ? lo : d == 1 ? hi : na, a]
f_obVif() =>
    var float ph = na
    var float pl = na
    var float dB = na
    var float dH = na
    var float uB = na
    var float uH = na
    float ab = na
    float ah = na
    float vb = na
    float vh = na
    float a = ta.pivothigh(high, 3, 3)
    float b = ta.pivotlow(low, 3, 3)
    if not na(a)
        ph := a
    if not na(b)
        pl := b
    if close < open
        dB := low
        dH := high
    else if close > open
        uB := low
        uH := high
    if not na(ph) and close > ph
        ab := dB
        ah := dH
        ph := na
    if not na(pl) and close < pl
        vb := uB
        vh := uH
        pl := na
    [ab, ah, vb, vh]
''', "avant"),
    ("    // 27 decembre : « Memory limits exceeded » en rejeu BTC.", '''    // DESSIN : le niveau tenu au moins 3 fois, casse puis a retester, le plus proche de chaque cote. Aucune entree ne le lit.
    float raB = na
    float raH = na
    float rvB = na
    float rvH = na
    if vives and solide and not na(closes1h) and array.size(zb) > 0
        float sR = estOr ? seuilOr : atr15
        for x = 0 to array.size(zb) - 1
            float bR = array.get(zb, x)
            float hR = array.get(zh, x)
            if array.get(zt, x) >= 3 and math.abs(close - (bR + hR) / 2) <= 12 * atr15
                int rR = f_role(bR, hR, sR, closes1h)
                bool retournee = rR == -1 ? array.max(closes1h) >= hR + sR : array.min(closes1h) <= bR - sR
                if retournee and rR == -1 and close <= hR and (na(rvB) or bR < rvB)
                    rvB := bR
                    rvH := hR
                if retournee and rR == 1 and close >= bR and (na(raB) or hR > raH)
                    raB := bR
                    raH := hR
''', "avant"),
    ('vives ? array.copy(solC) : na', ', aB15, aH15, vB15, vH15, aB60, aH60, vB60, vH60, raB, raH, rvB, rvH', "apres"),
    ("// Ou l'attente est annulee, comme le moteur", '''[vifS, vifX, vifA] = request.security(syminfo.tickerid, "15", f_vif(), calc_bars_count=600)
''', "avant"),
    ('    f_trou(fvgSousBas, fvgSousHaut, color.teal, "TROU 4 h A COMBLER")', '''    // ═══ DESSINS DES TROIS TABLEAUX : aucun signal, aucune alerte et aucun calcul du moteur ne les lisent. ═══
    if voirOB
        f_ob1(etat.o15AB, etat.o15AH, 1, "15 min")
        f_ob1(etat.o15VB, etat.o15VH, -1, "15 min")
        f_ob1(etat.o60AB, etat.o60AH, 1, "1 h")
        f_ob1(etat.o60VB, etat.o60VH, -1, "1 h")
        f_ob1(ob4AB, ob4AH, 1, "4 h")
        f_ob1(ob4VB, ob4VH, -1, "4 h")
    if voirRetest
        f_bloc(etat.rtVB, etat.rtVH, color.fuchsia, "SUPPORT CASSE = RESISTANCE A RETESTER\\n" + f_bords2(etat.rtVB, etat.rtVH))
        f_bloc(etat.rtAB, etat.rtAH, color.blue, "RESISTANCE CASSEE = SUPPORT A RETESTER\\n" + f_bords2(etat.rtAB, etat.rtAH))
    if voirVif
        // L'extreme 15 min en cours devient une zone confirmee apres 3 ATR ; des 1 ATR de rebond, on montre ou elle se construit.
        int sV = -vifS
        if sV != 0 and (close - vifX) * sV >= vifA
            f_construit(vifX - 0.5 * vifA, vifX + 0.5 * vifA, sV, (sV == 1 ? "SUPPORT" : "RESISTANCE") + " 15 min EN CONSTRUCTION\\nconfirme a " + f_px(vifX + sV * 3 * vifA))
        f_construit(vif5AB, vif5AH, 1, "ORDER BLOCK 5 min ACHETEUR EN CONSTRUCTION")
        f_construit(vif5VB, vif5VH, -1, "ORDER BLOCK 5 min VENDEUR EN CONSTRUCTION")
    if voirTour and bonneUT and vSens == 0
        string nomR = (estOr ? "" : "TEST ") + "RETOURNEMENT " + ((virS == 0 ? virA : virS) == 1 ? "ACHAT" : "VENTE")
        float  casR = virA == 1 ? virH : virB
        if virS != 0
            f_bloc(math.min(virE, virX), math.max(virE, virX), virS == 1 ? color.lime : color.red, nomR + (virOk ? " : 50 % touche " : " : casse, attendre 50 % ") + f_px(virE) + "\\nannule a " + f_px(virX))
        else if virA + virV > 0
            f_bloc(casR, casR, color.orange, nomR + " ? casser " + f_px(casR))
    if voirMilieu and solide and not na(zb) and array.size(zb) > 0
        for x = 0 to array.size(zb) - 1
            float mZ = (array.get(zb, x) + array.get(zh, x)) / 2
            if math.abs(close - mZ) <= porteeZones * atr15
                array.push(niveauxLiq, line.new(bar_index - 50, mZ, bar_index + 10, mZ, color=color.new(color.white, 35), style=line.style_dotted, width=1))
                array.push(milieux, label.new(bar_index + 22, mZ, "50 %  " + f_px(mZ), style=label.style_none, textcolor=color.new(color.white, 15), size=size.small))
''', "avant"),
    ('if barstate.islast and voirZones\n    while array.size(trous) > 0\n        box.delete(array.pop(trous))\n', '''    while array.size(milieux) > 0
        label.delete(array.pop(milieux))
''', "apres"),
    ('if barstate.islast and voirZones\n    while array.size(trous) > 0', '''var array<label> milieux = array.new<label>()
f_bords2(float b, float h) => f_px(b) + " - " + f_px(h) + "  50 % " + f_px((b + h) / 2)
// Blocs des trois tableaux : texte blanc et net, place a gauche du bloc.
f_bloc(float b, float h, color c, string nom) =>
    if not na(b)
        array.push(trous, box.new(bar_index - 60, h, bar_index + 10, b, border_color=color.new(c, 10), border_width=1, bgcolor=color.new(c, 82), text=nom, text_color=color.new(color.white, 5), text_size=size.small, text_halign=text.align_left, text_valign=text.align_center))
f_ob1(float b, float h, int s, string ut) =>
    if not na(b) and math.abs(close - (b + h) / 2) <= porteeZones * atr15
        f_bloc(b, h, s == 1 ? color.green : color.red, "ORDER BLOCK " + ut + (s == 1 ? " ACHETEUR " : " VENDEUR ") + f_bords2(b, h) + (close <= h and close >= b ? "\\nTOUCHE" : ""))
f_construit(float b, float h, int s, string nom) =>
    if not na(b)
        array.push(trous, box.new(bar_index - 25, h, bar_index + 10, b, border_color=s == 1 ? color.lime : color.orange, border_style=line.style_dashed, border_width=2, bgcolor=color.new(s == 1 ? color.lime : color.orange, 90), text=nom, text_color=s == 1 ? color.lime : color.orange, text_size=size.small, text_halign=text.align_left, text_valign=s == 1 ? text.align_bottom : text.align_top))
// Retournement 1 min : 1. surcharge 1, 3 et 5 min vue dans les 21 dernieres minutes ; 2. cloture 1 min au-dela du dernier sommet (creux) ;
// 3. retour a 50 % du mouvement. Avantage NON demontre hors echantillon : dessin seulement, jamais une entree.
f_tourne(int s, float p) =>
    float x = ta.highest(s == 1 ? -low : high, 21)
    bool chaud = math.min(ta.highest((50 - etat.rsi1) * s, 21), ta.highest((50 - rsi3) * s, 21) + 5, ta.highest((50 - rsi5) * s, 21) + 10) >= 17
    [-s * x, not chaud ? 0 : (close - p) * s <= 0 ? 1 : (close[1] - p) * s <= 0 ? 2 : 0]
float virH = fixnan(ta.pivothigh(high, 3, 3))
float virB = fixnan(ta.pivotlow(low, 3, 3))
[virXA, virA] = f_tourne(1, virH)
[virXV, virV] = f_tourne(-1, virB)
var int   virS = 0
var float virE = na
var float virX = na
var bool  virOk = false
if barstate.isconfirmed
    if virS != 0
        float gainT = ((virS == 1 ? high : low) - virE) / (virE - virX)
        float creux = ((virS == 1 ? low : high) - virE) / (virE - virX)
        virOk := virOk or creux <= 0
        if creux <= -1 or gainT >= 5 or not virOk and gainT >= 1.5
            virS := 0
    if virS == 0 and (virA == 2 or virV == 2)
        virS  := virA == 2 ? 1 : -1
        virX  := virS == 1 ? virXA : virXV
        virE  := (virX + close) / 2
        virX  -= virS * 0.1 * atr15
        virOk := false
''', "avant"),
]
# (texte v64, texte affiche) : des libelles et des noms de variables ignorees, jamais un calcul.
LIBELLES = [
    ('liqAu, liqEn, _, _, _, _] = request.security(syminfo.tickerid, utFvg, f_reperes(0))', 'liqAu, liqEn, ob4AB, ob4AH, ob4VB, ob4VH] = request.security(syminfo.tickerid, utFvg, f_reperes(0))'),
    ('blocAB, blocAH, blocVB, blocVH] = request.security(syminfo.tickerid, "5", f_reperes(1), calc_bars_count=600)', 'blocAB, blocAH, blocVB, blocVH, vif5AB, vif5AH, vif5VB, vif5VH] = request.security(syminfo.tickerid, "5", f_cinq(), calc_bars_count=600)'),
    ('array.from("ENTREE", "SL", "TP 1", "TP 2", "TP 3")\n                for i = 0 to 4\n                    float np', 'array.from("A SURVEILLER", "SL", "TP 1", "TP 2", "TP 3")\n                for i = 0 to 4\n                    float np'),
]
CINQ = '''f_cinq() =>
    [a, b, c, d, e, f, g, h, i, j] = f_reperes(1)
    [k, l, m, n] = f_obVif()
    [a, b, c, d, e, f, g, h, i, j, k, l, m, n]
'''


def remplacer(s, a, b):
    assert s.count(a) == 1, (s.count(a), a[:80])
    return s.replace(a, b)


def complet(marche):
    s = OFFICIEL.read_text(encoding="utf-8")
    for repere, texte, ou in AJOUTS:
        s = remplacer(s, repere, texte + repere if ou == "avant" else repere + texte)
    for a, b in LIBELLES:
        s = remplacer(s, a, b)
    s = remplacer(s, '[vifS, vifX, vifA] = request', CINQ + '[vifS, vifX, vifA] = request')
    # f_cinq doit exister avant son appel : il est remonte juste apres f_reperes.
    s = remplacer(s, CINQ, "")
    s = remplacer(s, "[fvgSousBas, fvgSousHaut, fvgSurBas, fvgSurHaut, liqAu", CINQ + "[fvgSousBas, fvgSousHaut, fvgSurBas, fvgSurHaut, liqAu")
    s = remplacer(s, 'indicator("ALIGN TABLEAU", shorttitle="TABLEAU"', f'indicator("TABLEAU {marche}", shorttitle="TABLEAU {marche}"')
    return remplacer(s, "var array<box> trous = array.new<box>()\n", f'''if barstate.islast and not str.contains(syminfo.ticker, "{MARCHES[marche]}")
    label.new(bar_index, close, "⚠️ TABLEAU {marche} : mauvais graphique", color=color.red, textcolor=color.white)
var array<box> trous = array.new<box>()
''')


def sans_ajouts(s, marche):
    """Retire les dessins : doit redonner la v64 octet pour octet."""
    s = s.replace(CINQ, "")
    s = re.sub(r"if barstate\.islast and not str\.contains\(syminfo\.ticker, \"\w+\"\)\n    label\.new[^\n]*\n", "", s)
    for a, b in LIBELLES:
        s = s.replace(b, a)
    for repere, texte, ou in reversed(AJOUTS):
        s = s.replace(texte + repere if ou == "avant" else repere + texte, repere)
    return s.replace(f'indicator("TABLEAU {marche}", shorttitle="TABLEAU {marche}"', 'indicator("ALIGN TABLEAU", shorttitle="TABLEAU"')


def communes():
    """Les fonctions de la bibliotheque privee deja publiee dont le code est identique dans la v64."""
    b, a = SOURCE.read_text(encoding="utf-8"), OFFICIEL.read_text(encoding="utf-8")
    fb, ok = autonomes(b)
    fa, la, lb = fonctions(a), a.split("\n"), b.split("\n")
    def corps(l, f):
        return "\n".join(x for x in (re.sub(r"//.*", "", y).rstrip() for y in l[f[1]:f[2]]) if x.strip())
    return sorted(f for f in ok if f in fa and corps(la, fa[f]) == corps(lb, fb[f]))


def alleger(source):
    ok, fn = set(communes()), fonctions(source)
    retire = {i for f in ok for i in range(fn[f][1], fn[f][2])}
    script = "\n".join(l for i, l in enumerate(source.split("\n")) if i not in retire)
    sortie, der = [], 0
    for m in re.finditer(r"(?<![\w.])(f_\w+)(?=\()", nu(script)):
        if m.group(1) in ok:
            sortie += [script[der:m.start()], ALIAS + "."]
            der = m.start()
    script = "".join(sortie) + script[der:]
    k = script.index("\n", script.index("\nindicator(") + 1) + 1
    return script[:k] + f"import {AUTEUR}/{NOM}/{VERSION} as {ALIAS}\n" + script[k:]


if __name__ == "__main__":
    d = pathlib.Path(sys.argv[1])
    d.mkdir(parents=True, exist_ok=True)
    for m in MARCHES:
        (d / f"TABLEAU_{m}.pine").write_text(alleger(complet(m)), encoding="utf-8")
