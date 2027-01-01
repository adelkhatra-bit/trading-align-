"""Trois indicateurs identiques, un par marche, produits a partir d'UNE source : l'officielle v64 installee + des DESSINS.

    python3 pine_trois.py DOSSIER_DE_SORTIE

TABLEAU GOLD, TABLEAU BTC et TABLEAU DOLLAR ont le meme code ; seuls leur nom et leur marche changent, et TradingView garde les reglages de chacun a part.
Le moteur n'est pas modifie : chaque ajout est une insertion de dessin, et `sans_ajouts` rend la v64 a l'identique (verifie par test).
"""
import pathlib
import re
from collections import Counter
import sys

from pine_construire import ALIAS, AUTEUR, NOM, SOURCE, VERSION, autonomes, fonctions, nu

OFFICIEL = pathlib.Path(__file__).resolve().parent / "pine" / "officiel" / "ALIGN_TABLEAU_v64.pine.txt"
MARCHES = {"GOLD": "XAU", "BTC": "BTC", "DOLLAR": "DXY"}

# (repere exact dans la v64, texte ajoute, "avant" ou "apres")
AJOUTS = [
    ("f_moteur() =>\n", '''// BREAKER BLOCK 15 min, dans le moteur unique. Adel, 1er janvier 2027, 17 h 49 : « la cassure, le MSS, et par la suite un retest de notre zone [...] avec
// le RSI, la surcharge », 18 h 36 : « un seul indicateur [...] avec la strategie que tu avais integree ». L'order block casse en cloture change de role, la
// structure casse dans le meme sens, le prix s'eloigne puis revient le tester ; entree a la premiere bougie 1 min qui repart, avec un RSI 1, 3 ou 5 min en
// surcharge au contact. Or : jamais contre la 4 h. Stop a 0,5 ATR 15 min derriere l'extreme ; TP, stop suiveur, commentateur et bilan : ceux du moteur.
type Bloc
    int   s           // sens de l'order block d'origine : 1 acheteur
    float p           // bord casse : on y revient pour le retest
    float l           // l'autre bord
    int   j           // bougie 15 min de naissance
    int   c = 0       // bougie 15 min de la cassure
    bool  m = false   // structure cassee dans le meme sens
    int   t = 0       // 0 pas encore eloigne, -1 eloigne, sinon bougie 1 min du contact
    float x = na      // l'extreme depuis le contact
''', "avant"),
    ("    if ouvrir\n        vSens := int(pSens)\n", '''    var array<Bloc>  bks = array.new<Bloc>()
    var array<float> bO = array.new<float>()
    var array<float> bH = array.new<float>()
    var array<float> bL = array.new<float>()
    var array<float> bC = array.new<float>()
    var int   bN = 0
    var float bkH = na      // dernier sommet et dernier creux 15 min pas encore casses
    var float bkL = na
    var float bkQh = na
    var float bkQb = na
    var int   suH = 0      // derniere bougie 1 min avec un RSI 1, 3 ou 5 min en surcharge, haute puis basse
    var int   suB = 0
    int bkS = 0
    float bkX = na
    float bAb = na      // le breaker block le plus recent de chaque cote, en attente de son retest
    float bAh = na
    float bVb = na
    float bVh = na
    if barstate.isconfirmed
        suH := math.max(rsi1, nz(rsi3), nz(rsi5)) >= 70 ? bar_index : suH
        suB := math.min(rsi1, nz(rsi3, 50), nz(rsi5, 50)) <= 30 ? bar_index : suB
        if timeframe.change("15")
            bN += 1
            array.unshift(bO, open)
            array.unshift(bH, bkQh)
            array.unshift(bL, bkQb)
            array.unshift(bC, close[1])
            bkQh := high
            bkQb := low
            if bN > 24
                float pH = array.get(bH, 3)
                float pL = array.get(bL, 3)
                bkH := pH == array.max(array.slice(bH, 0, 7)) ? pH : bkH
                bkL := pL == array.min(array.slice(bL, 0, 7)) ? pL : bkL
                float c = array.get(bC, 0)
                int   ms = c > bkH ? 1 : c < bkL ? -1 : 0
                bkH := ms == 1 ? na : bkH
                bkL := ms == -1 ? na : bkL
                for z in bks
                    if z.c == 0 and (c - z.p) * z.s < 0
                        z.c := bN
                    z.m := z.m or z.c > 0 and ms == -z.s and bN - z.c <= 20
                if ms != 0
                    for y = 1 to 20
                        if (array.get(bC, y) - array.get(bO, y + 1)) * ms < 0
                            array.push(bks, Bloc.new(ms, array.get(ms == 1 ? bL : bH, y), array.get(ms == 1 ? bH : bL, y), bN))
                            break
        bkQh  := math.max(bkQh, high)
        bkQb := math.min(bkQb, low)
        int y = array.size(bks)
        while y > 0
            y -= 1
            Bloc z = array.get(bks, y)
            int   s = -z.s
            float e = s == 1 ? low : high
            float w = (close - z.p) * s
            bool fini = bN - math.max(z.j, z.c) > (z.c == 0 ? 192 : 96) or z.m and (close - z.l) * s < -0.1 * atr15
            if z.m and not fini
                if s == 1 and na(bAh)
                    bAb := z.l
                    bAh := z.p
                if s == -1 and na(bVh)
                    bVb := z.p
                    bVh := z.l
                z.x := z.t < 1 or (z.x - e) * s > 0 ? e : z.x
                if z.t == 0
                    z.t := w > 0.5 * atr15 ? -1 : 0
                else if z.t == -1
                    z.t := (e - z.p) * s <= 0 ? bar_index : -1
                else
                    fini := bar_index - z.t > 30
                    if w > 0 and (close - open) * s > 0
                        fini := true
                        if (s == 1 ? suB : suH) >= z.t - 5
                            bkS := s
                            bkX := z.x
            if fini
                array.remove(bks, y)
    bool parBk = moteurActif and bkS != 0 and libre and (estBtc or d240 != -bkS)
    if parBk
        ouvrir := true
        gSens := 0
        annule := ""
        pSens := float(bkS)
        pEnt  := close
        pStop := bkX - bkS * 0.5 * atr15
        [k1, k2, k3] = f_objectifs(pEnt, pStop, pSens, zb, zh, atr15 / 4)      // la meme avance que les autres entrees
        pObj1 := k1
        pObj2 := k2
        pObj3 := k3
''', "avant"),
    ('// Adel, 24 decembre : " ne te base jamais que sur les petites unites de temps ". Chaque entree montre les grosses.\n', '''// Le dollar, lu sur TradingView dans la page de l'or et ecrit dans ses messages : information, jamais un filtre (mesure du 1er janvier : il
// n'ameliore pas les trades). Meme seuil que le robot : 0,03 % en 1 h. Muet si sa derniere bougie a plus d'une heure.
[dxP, dxV, dxT] = request.security(estOr ? "TVC:DXY" : syminfo.tickerid, "15", [close, 100 * (close / close[4] - 1), time])
int dxS = dxV > 0.03 ? 1 : dxV < -0.03 ? -1 : 0
string dol = estOr and time - dxT < 3600000 ? "\\n💵 Dollar " + str.tostring(dxP, "#.###") + " " + f_fleche(dxS) + " " + str.tostring(dxV, "#.###") + " % en 1 h" : ""
''', "avant"),
    ('porteeZones = input.int(', '''voirOB     = input.bool(true, "Dessiner les order blocks 5 min, 15 min, 1 h et 4 h", group=gA)
voirVif    = input.bool(true, "Dessiner en temps reel les zones et order blocks EN CONSTRUCTION", group=gA)
voirRetest = input.bool(true, "Dessiner l'ancien support devenu resistance (et l'inverse) a retester", group=gA)
voirMilieu = input.bool(true, "Tracer le milieu exact (50 %) des zones", group=gA)
voirTour   = input.bool(true, "Dessiner le retournement 1 min en construction", group=gA)
voirScen   = input.bool(true, "Afficher le scenario attendu dans le tableau", group=gA)
envoiScen  = input.bool(true, "Alerte et Telegram : scenario attendu, retest, invalidation", group=gA)
envoiSuivi = input.int(5, "Commenter la position toutes les (minutes, 0 = eteint)", minval=0, maxval=60, group=gA)
''', "avant"),
    ('    array<int> zc = na\n', '''    float o15AB
    float o15AH
    float o15VB
    float o15VH
    float o60AB
    float o60AH
    float o60VB
    float o60VH
    float rtAB
    float rtAH
    float rtVB
    float rtVH
    int d3 = 0
    float rsi3 = na
    float rt3 = na
    int bg3 = 0
    bool bk = false
    float bAb = na
    float bAh = na
    float bVb = na
    float bVh = na
''', "apres"),
    ("// Bords de la zone solide d'ou part le rebond", '''// DESSIN : l'extreme en cours de la 15 min (meme calcul que f_vrais, avant ses 3 ATR de confirmation) et l'order block de la bougie en cours.
f_vif() =>
    float a = ta.atr(14)
    var int d = 0
    var float hi = na
    var float lo = na
    if d >= 0
        hi := math.max(nz(hi, high), high)
    if d <= 0
        lo := math.min(nz(lo, low), low)
    if d >= 0 and hi - low >= 3 * a
        d := -1
        lo := low
    else if d <= 0 and high - lo >= 3 * a
        d := 1
        hi := high
    [d, d == -1 ? lo : hi, a]
f_obVif() =>
    var float ph = na
    var float pl = na
    var float dB = na
    var float dH = na
    var float uB = na
    var float uH = na
    ph := nz(ta.pivothigh(high, 3, 3), ph)
    pl := nz(ta.pivotlow(low, 3, 3), pl)
    if close < open
        dB := low
        dH := high
    else if close > open
        uB := low
        uH := high
    bool a = close > ph
    bool v = close < pl
    if a
        ph := na
    if v
        pl := na
    [a ? dB : na, a ? dH : na, v ? uB : na, v ? uH : na]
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
            if array.get(zt, x) >= 3
                int rR = f_role(bR, hR, sR, closes1h)
                if rR == -1 and array.max(closes1h) >= hR + sR and close <= hR and bR < nz(rvB, 1e10)
                    rvB := bR
                    rvH := hR
                if rR == 1 and array.min(closes1h) <= bR - sR and close >= bR and hR > nz(raH)
                    raB := bR
                    raH := hR
''', "avant"),
    ('vives ? array.copy(solC) : na', ', aB15, aH15, vB15, vH15, aB60, aH60, vB60, vH60, raB, raH, rvB, rvH', "apres"),
    ("// Ou l'attente est annulee, comme le moteur", '''[vifS, vifX, vifA] = request.security(syminfo.tickerid, "15", f_vif(), calc_bars_count=600)
''', "avant"),
    ('    f_trou(fvgSousBas, fvgSousHaut, color.teal, "TROU 4 h A COMBLER")', '''    // ═══ DESSINS DES TROIS TABLEAUX : aucun signal, aucune alerte et aucun calcul du moteur ne les lisent. ═══
    for s in array.from(1, -1)
        for x = 0 to 3
            float bO = array.get(f_reperesDe(s, false), x)
            float hO = array.get(f_reperesDe(s, true), x)
            float mO = (bO + hO) / 2
            if (x == 3 ? voirRetest : voirOB) and math.abs(close - mO) <= porteeZones * atr15
                f_bloc(bO, hO, x == 3 ? (s == 1 ? color.blue : color.fuchsia) : s == 1 ? color.green : color.red, (x == 3 ? (s == 1 ? "RESISTANCE CASSEE = SUPPORT A RETESTER" : "SUPPORT CASSE = RESISTANCE A RETESTER")
                     : "ORDER BLOCK " + (x == 0 ? "15 min" : x == 1 ? "1 h" : "4 h") + (s == 1 ? " ACHETEUR" : " VENDEUR")) + (close <= hO and close >= bO ? ", TOUCHE\\n" : "\\n") + f_px(bO) + " - " + f_px(hO) + "  50 % " + f_px(mO))
    if voirVif
        // L'extreme 15 min en cours devient une zone confirmee apres 3 ATR ; des 1 ATR de rebond, on montre ou elle se construit.
        int sV = -vifS
        if (close - vifX) * sV >= vifA
            f_bloc(vifX - 0.5 * vifA, vifX + 0.5 * vifA, sV == 1 ? color.lime : color.orange, (sV == 1 ? "SUPPORT" : "RESISTANCE") + " 15 min EN CONSTRUCTION\\nconfirme a " + f_px(vifX + sV * 3 * vifA), true)
        f_bloc(vif5AB, vif5AH, color.lime, "ORDER BLOCK 5 min ACHETEUR EN CONSTRUCTION", true)
        f_bloc(vif5VB, vif5VH, color.orange, "ORDER BLOCK 5 min VENDEUR EN CONSTRUCTION", true)
    if voirTour and bonneUT and trS != 0 and not ((close - virE) * virS > atr15)      // parti d'un ATR : il n'est plus montre
        string nomR = "RETOURNEMENT (TEST) " + (trS == 1 ? "ACHAT" : "VENTE")
        float virP = trS == 1 ? virH : virB
        if virS != 0
            f_bloc(math.min(virE, virX), math.max(virE, virX), virS == 1 ? color.lime : color.red, nomR + (virOk ? " : 50 % touche " : " : casse, attendre 50 % ") + f_px(virE) + "\\nannule a " + f_px(virX))
        else
            f_bloc(virP, virP, color.orange, nomR + " ? casser " + f_px(virP))
    if voirMilieu and solide and not na(zb) and array.size(zb) > 0
        for x = 0 to array.size(zb) - 1
            float mZ = (array.get(zb, x) + array.get(zh, x)) / 2
            if math.abs(close - mZ) <= porteeZones * atr15
                f_marque(mZ, "50 %  " + f_px(mZ), color.new(color.white, 35), #00000000, label.style_label_left)
''', "avant"),
    ('if barstate.islast and voirZones\n    while array.size(trous) > 0\n        box.delete(array.pop(trous))\n', '''    while array.size(milieux) > 0
        label.delete(array.pop(milieux))
''', "apres"),
    ('if barstate.islast and voirZones\n    while array.size(trous) > 0', '''var array<label> milieux = array.new<label>()
// 15 h 18 : « pourquoi il y a des doubles SL, des deux cotes ? ». Un seul plan a la fois : celui d'ALIGN s'il en prevoit un (sens et entree),
// sinon celui du retest. Graphique, tableau, case Prix et Telegram suivent la meme regle.
var int   scCote = 0      // retest tout proche du prix : son sens et son niveau. Plus proche que le plan contraire d'ALIGN, c'est lui qui s'affiche
var float scNiv = na
int          scAs = 0
array<float> scAn = na      // entree, SL, TP 1, 2 et 3 du plan d'ALIGN
string entV = entete      // l'en-tete du tableau, tel qu'affiche : le scenario s'ecrit a sa suite
// Order blocks 15 min, 1 h, 4 h et niveau casse a retester, d'un cote : lus une fois, servis au dessin et au scenario.
f_reperesDe(int s, bool haut) => s == 1 ? (haut ? array.from(etat.o15AH, etat.o60AH, ob4AH, etat.rtAH, etat.bAh) : array.from(etat.o15AB, etat.o60AB, ob4AB, etat.rtAB, etat.bAb)) : haut ? array.from(etat.o15VH, etat.o60VH, ob4VH, etat.rtVH, etat.bVh) : array.from(etat.o15VB, etat.o60VB, ob4VB, etat.rtVB, etat.bVb)
f_coul(int s) => s == 1 ? #1b8f5a : s == 0 ? #5d606b : #c0392b      // LONG vert, SHORT rouge, partout
f_marque(float v, string nom, color c, color fond, string st) =>
    array.push(niveauxLiq, line.new(bar_index - 50, v, bar_index + 28, v, color=c, width=2, style=line.style_dashed))
    array.push(milieux, label.new(bar_index + 28, v, nom, style=st, color=fond, textcolor=color.white, size=size.small))
// Blocs des trois tableaux : texte blanc et net, place a gauche du bloc.
f_bloc(float b, float h, color c, string nom, bool vif = false) =>
    if not na(b)
        array.push(trous, box.new(bar_index - (vif ? 25 : 60), h, bar_index + 10, b, border_color=c, border_style=vif ? line.style_dashed : line.style_solid, bgcolor=color.new(c, 85), text=nom, text_color=color.white, text_size=size.small, text_halign=text.align_left, text_valign=vif ? text.align_center : c == color.blue or c == color.fuchsia ? text.align_bottom : text.align_top))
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
        float dT = virE - virX
        float gainT = ((virS == 1 ? high : low) - virE) / dT
        float creux = ((virS == 1 ? low : high) - virE) / dT
        virOk := virOk or creux <= 0
        if creux <= -1 or gainT >= 5 or not virOk and gainT >= 1.5
            virS := 0
    if virS == 0 and (virA == 2 or virV == 2)
        virS  := virA == 2 ? 1 : -1
        virX  := virS == 1 ? virXA : virXV
        virE  := (virX + close) / 2
        virX  -= virS * 0.1 * atr15
        virOk := false
// Retracement en cours : une cloture 1 min casse le dernier creux (sommet) 1 min apres 0,75 ATR 15 min de chemin. Il dure tant que le
// dernier sommet (creux) 1 min n'est pas repris en cloture. Sans condition de RSI : le 1er janvier, le tableau se taisait pendant la baisse.
var int   mvV = 0
var float mvX = na
if barstate.isconfirmed
    if (close - (mvV == 1 ? virB : virH)) * mvV < 0
        mvV := 0
    if mvV != -1 and close < virB and virXV - close >= 0.75 * atr15
        mvV := -1
        mvX := virXV
    else if mvV != 1 and close > virH and close - virXA >= 0.75 * atr15
        mvV := 1
        mvX := virXA
int trS = vSens != 0 ? 0 : virS != 0 ? virS : virV == 1 ? -1 : virA == 1 ? 1 : 0
''', "avant"),
    ("bool preAlerte = bonneUT and moteurActif and barstate.isconfirmed and gOn", '''// ═══ SCENARIO ATTENDU ═══
// Adel, 1er janvier 2027 : « que l'indicateur nous montre precisement ce que nous attendons du marche avant de prendre position ».
// Lecture des zones, tendances et RSI deja calcules : aucun niveau nouveau, aucune entree. Seul le moteur autorise une entree.
// La zone la plus proche dans le sens s ; u : unite de la zone du moteur, 0 = repere d'ou le moteur n'entre pas seul.
array<float> zbS = na(zb) ? array.new<float>() : zb
array<float> zhS = na(zb) ? array.new<float>() : zh
// La zone la plus proche devant ref : sous lui pour un long, au-dessus pour un short. Si le prix est deja dans la zone, son autre bord
// compte. Le 5e resultat est le niveau a toucher, donc toujours du bon cote du prix. Le 6e est le suivant, au moins 0,25 ATR plus loin :
// 14 h 30, « il peut pousser encore un peu ». Une seule passe : TradingView recopie la fonction a chaque appel.
float avance = 0.25 * atr15
type Niv
    float  b = na
    float  h = na
    string n = ""
    int    u = 0
    float  r = na
    float  q = na
f_cible(int s, float ref) =>
    float b = na
    float h = na
    float r = na
    string n = ""
    int u = 0
    float q = na
    float lim = ref - s * avance
    vv = array.new<float>()
    bb = array.concat(f_reperesDe(s, false), zbS)
    hh = array.concat(f_reperesDe(s, true), zhS)
    array<string> nn = array.from("order block 15 min", "order block 1 h", "order block 4 h", s == 1 ? "resistance cassee" : "support casse", "breaker block 15 min")
    for [x, bx] in bb
        bool e = x > 4
        float hx = array.get(hh, x)
        float v = s == 1 ? (hx < lim ? hx : bx < lim ? bx : na) : bx > lim ? bx : hx > lim ? hx : na
        bool o = not e or array.get(zr, math.max(x - 5, 0)) == s
        array.push(vv, o ? v : na)
        if o and (v - nz(r, v - s)) * s > 0
            b := bx
            h := hx
            r := v
            u := e ? array.get(zt, x - 5) : 0
            n := e ? (s == 1 ? "support " : "resistance ") + f_force(u) : array.get(nn, x)
    array.push(vv, s == 1 ? b : h)      // l'autre bord de la zone visee est le premier arret possible si le prix pousse
    for v in vv
        if (r - v) * s >= avance and (v - nz(q, v - s)) * s > 0
            q := v
    // 16 h 30 : « pourquoi le retest du short, il etait plus haut ? ». Le prix s'arrete souvent juste avant le bord (16 h 20 : sommet 49121 pour un bord a 49151).
    // 19 h 07 : « j'ai l'impression qu'il suit la bougie, il faut le garder au bon endroit » (49280, 49243 puis 49122 en vingt minutes). Le niveau choisi est
    // FIGE avec sa zone. Il ne change que si le prix le depasse, ou s'en eloigne de plus de 1,5 ATR 15 min : alors seulement on prend le suivant.
    var Niv k = Niv.new()
    if na(k.r) or (k.r - ref) * s > 0 or math.abs(close - k.r) > 1.5 * atr15
        k := Niv.new(b, h, n, u, r + s * avance, q + s * avance)
    [k.b, k.h, k.n, k.u, k.r, k.q]
var int    scS  = 0      // sens attendu
var int    scE  = 0      // 1 niveau a surveiller, 2 retest en cours, 3 retest valide, 4 entree autorisee, 5 invalide
var float  scP  = na      // LE niveau : celui qui est affiche est celui qu'on attend, qu'on touche et qu'on annonce
var float  scB  = na
var float  scH  = na
var int    scU  = 0
var int    scT  = na
var bool   scOk = false      // la cloture 1 min de confirmation est faite
var bool   scDit = false     // ce scenario a ete annonce : sa suite l'est aussi
var int    scBip = na
var int    scK  = 0      // combien des RSI 1, 3 et 5 min ont ete en surcharge depuis le contact
var float  scBipB = na
var int    mvBip = na
var int    scPreL = 0      // derniere pre-alerte d'approche de chaque sens : une par 20 minutes
var int    scPreS = 0
var int    rjS  = 0      // dernier retest confirme : son sens, son niveau, son heure. Il reste en memoire une heure, son trace s'efface bien avant
var float  rjP  = na
var int    rjT  = 0
// De -7 a 7 : tendances 1, 3, 5 min (1 point chacune), 15 min (2) et retournement 1 min CASSE (2).
int note = nz(etat.d1) + nz(d3brut) + nz(d5) + 2 * nz(d15) + 2 * virS
// Adel, 1er janvier 2027, 13 h 36 : « le retest short, c'est ou le marche doit s'arreter » en montant : au-dessus des bougies. « Il doit revenir
// tester le retest long et ensuite repartir » : en dessous. Les deux sont toujours visibles, quel que soit le scenario.
[rlB, rlH, rlN, rlU, rtL, rtL2] = f_cible(1, math.min(low, low[1]))      // 18 h 29 : « le short devrait toujours rester au-dessus de la bougie » : la meche compte aussi
[rsB, rsH, rsN, rsU, rtS, rtS2] = f_cible(-1, math.max(high, high[1]))
// Le declencheur est AU niveau, jamais plus loin : 14 h 01, long touche a 49205, declencheur a 49386, le rebond de 190 points etait deja fait.
f_niv(int s) => s == 1 ? rtL : rtS
f_charge(int s) =>      // combien des RSI 1, 3 et 5 min sont en surcharge pour un retournement dans le sens s
    int n = 0
    for v in array.from(etat.rsi1, rsi3, rsi5)
        n += (v - 50) * s <= -20 ? 1 : 0
    n
f_rejet(int s, float v) => s == -rjS and time - rjT < 3600000 and math.abs(rjP - v) < atr15
f_tr() => scS == 1 ? math.min(scP, nz(cP, scP)) : math.max(scP, nz(cQ, scP))
if bonneUT and barstate.isconfirmed and not na(atr15)
    if vSens != 0 or gOn
        scE := 4
        scS := vSens != 0 ? vSens : gSens
    else
        // 13 h 47 : « une notification sur retest short et il n'est meme pas venu le toucher ». Seul compte le niveau affiche a la bougie
        // d'avant, deja place un quart d'ATR 15 min avant le bord (13 h 48 : creux a 49205.65 pour un bord a 49199.06). Zone short touchee apres un long (12 h 05) : le scenario passe short, et inversement.
        int tch = high >= rtS[1] - 0.05 * atr15 ? -1 : low <= rtL[1] + 0.05 * atr15 ? 1 : 0      // 17 h 12 : sommet a un demi-point du niveau
        // 17 h 41 : « quand on arrive d'un rejet short, il dit d'attendre un long, c'est dommage ». Rejet confirme depuis moins d'une heure : un niveau
        // contraire a moins d'un ATR 15 min ne compte pas, on attend la vraie zone, plus loin. Pareil dans l'autre sens.
        if f_rejet(tch, tch == 1 ? rtL[1] : rtS[1])
            tch := 0
        scE := scE == 4 or scE == 5 and time - scT >= 180000 ? 0 : scE
        if scE == 2 or scE == 3
            float loinS = (close - scP) * scS
            if not scOk and (close - f_tr()) * scS > 0 and nz(etat.d1) != -scS
                scOk := true
                rjS  := scS
                rjP  := scP
                rjT  := time
            if (close - (scS == 1 ? scB : scH)) * scS < -avance or not scOk and note * scS <= -5 and time - scT > 1800000      // zone cassee, ou aucun retournement en 30 minutes
                scE := 5
                scT := time
                rjS := 0
                scBip := na      // la zone suivante peut etre annoncee tout de suite
            else
                // 18 h 51 : « si la position est deja partie, je ne vois pas pourquoi on voit encore le point d'entree et les TP. Depasser un certain
                // niveau, il faut l'enlever ». Confirme puis parti d'un demi ATR 15 min, ou confirme depuis 20 minutes : loupe, on passe au prochain
                // endroit ou le marche doit se retourner. Une entree prise, elle, reste affichee jusqu'a sa sortie : c'est le moteur qui la trace.
                scE := loinS > (scOk ? 0.5 : 1) * atr15 or time - (scOk ? rjT : scT) > (scOk ? 1200000 : 14400000) ? 0 : loinS > 0 ? 3 : 2
        // 13 h 48 : la zone 49312 casse et la suivante, 49199, est touchee sur la meme bougie ; la pause de 3 minutes la cachait.
        // Meme cote, niveau egal ou plus proche du prix : rien de neuf (15 h 04, deuxieme « confirme » ; 13 h 55, surcharge remise a zero).
        if scE <= 1 or tch != 0 and (scE == 5 or tch != scS or (scP - (tch == 1 ? rtL[1] : rtS[1])) * scS > avance)
            int a = math.abs(tch)
            scS := tch != 0 ? tch : mvV != 0 ? -mvV : note == 0 ? scS : -int(math.sign(note))      // le prix monte : il va vers le retest short
            // 18 h 36 : « le prix attendu, il est super bas ; pourquoi on ne chercherait pas plutot un short pour aller chercher le long par la suite ? ».
            // Le niveau attendu est a plus d'un ATR 15 min et l'autre est plus proche : c'est l'autre qui passe d'abord. Pareil dans les deux sens.
            if a == 0 and math.abs(close - f_niv(scS)) > math.max(atr15, math.abs(close - f_niv(-scS)))
                scS := -scS
            if a == 0 and f_rejet(scS, f_niv(scS))
                scS := -scS
            scP := scS == 1 ? rtL[a] : rtS[a]
            scB := scS == 1 ? rlB[a] : rsB[a]
            scH := scS == 1 ? rlH[a] : rsH[a]
            scU := scS == 1 ? rlU[a] : rsU[a]
            scOk := false
            scK := 0
            scE := scS == 0 or na(scP) ? 0 : 1 + a
            scT := time
        scK := math.max(scK, f_charge(scS))
        scCote := scE <= 3 ? scS : 0
        scNiv := scP
string scMot = scS == 1 ? "LONG" : scS == 0 ? "INDECIS" : "SHORT"
string scAut = scS == 1 ? "SHORT" : "LONG"
string scCl = "cloture 1 min " + (scS == 1 ? "au-dessus de " : "sous ") + f_px(f_tr())
bool   scVif = scE >= 1 and scE <= 3
// Adel, 1er janvier 2027, 12 h 29 : « regarde le retracement a la baisse, il l'a pas dit », 12 h 34 : « anticipe les retracements ».
// POSSIBLE : surcharge 1, 3 et 5 min et dernier creux (sommet) 1 min pas encore casse. Jamais une entree.
int    mvS  = vSens != 0 ? 0 : mvV != 0 ? mvV : trS
bool   mvC  = mvS == -scS and mvS != 0      // contre le scenario
string mvN  = (mvS == 1 ? "REBOND A LA HAUSSE " : "REPLI A LA BAISSE ") + (mvV == 0 ? "POSSIBLE" : "EN COURS")
string mvT  = mvS == 0 ? "" : mvN + (mvV == 0 ? " si une bougie 1 min ferme " : " : " + f_px(math.abs(close - mvX)) + " depuis " + f_px(mvX) + "\\n🕯 Fini si une bougie 1 min ferme ") + (mvS == 1 == (mvV == 0) ? "au-dessus de " + f_px(virH) : "sous " + f_px(virB))
     + "\\nArret probable " + f_px(mvS == 1 ? rtS : rtL) + (trS == -mvS ? ", surcharge" : "") + "\\n"
string scMq = not scVif ? "" : "⏳ Il manque : " + (scOk ? "" : "declencheur, ") + (d3brut == scS and d5 == scS ? "" : "3 et 5 min " + scMot + ", ")
     + (scU == 0 or f_zoneEntree(scU, scS) ? "" : "RSI 5 et 15 min a " + (scS == 1 ? "30 ou moins, " : "70 ou plus, ")) + "signal du moteur"
     + (not moteurActif ? "\\n⛔ Dollar : information pour l'or" : d240 == -scS ? "\\n⛔ ALIGN n'entre pas : la 4 h est contre" : scU == 0 ? "\\n⛔ Zone repere : ALIGN n'entre pas seul" : "")
// Niveaux du scenario : entree au bord de la zone, comme les pre-alertes du moteur, et SL et TP par SES fonctions. Reperes, jamais une entree.
float scSL = f_stopBloc(scP, (scS == 1 ? scB : scH) - scS * margeConf * atr15, scS, atr15)
[scT1, scT2, scT3] = f_objectifs(scP, scSL, scS, zbS, zhS, avance)
array<float> scPx = scAs == 0 ? array.from(scP, scSL, scT1, scT2, scT3) : scAn
array<string> scNom = array.from("📍 Entrée visée", "🛑 SL prévu", "🎯 TP 1 prévu", "🎯 TP 2 prévu", "🎯 TP 3 prévu")
// Les mots que la mise en page du robot reconnait : bloc TradingView, bloc TopStep.
string nivTx = ""
if barstate.isrealtime
    string a = ""
    string b = "🏦 TopStep : "
    for [i, v] in scPx
        a += array.get(scNom, i) + "  " + f_px(v) + "\\n"
        b += array.get(array.from("entrée ", ", SL ", ", TP ", " / ", " / "), i) + f_top(v)
    nivTx := a + b + "\\n"
// 17 h 42 : « au moins il dit que le marche est en train de se retourner et qu'on l'attend au retest, au point d'entree prevu ».
float scSuiv = scS == 1 ? (rtS - scP > atr15 ? rtS : rtS2) : scP - rtL > atr15 ? rtL : rtL2
string scTour = "Le marche se retourne a la " + (scS == 1 ? "HAUSSE" : "BAISSE") + ".\\n👉 " + scAut + " attendu plus loin, a " + f_deux(scSuiv) + "."
string scEtat = scVif and scOk ? "RETEST VALIDE ET CONFIRME" : array.get(array.from("PAS ENCORE DE ZONE", "NIVEAU A SURVEILLER", "RETEST EN COURS", "RETEST VALIDE, CONFIRMATION EN ATTENTE", "ENTREE AUTORISEE", "SCENARIO INVALIDE"), scE)
string scAction = scE == 1 ? "Attendre que le prix touche " + f_px(scP) + ", puis le declencheur."
     : scVif and not scOk ? "Attendre la " + scCl + "."
     : scVif ? scTour + "\\nALIGN n'entre que si son message d'entree arrive."
     : scE == 5 ? "Zone cassee, ou marche reparti contre. Nouveau scenario dans 3 minutes." : "Attendre que 1, 3, 5 et 15 min choisissent un sens."
// Tendance et RSI de chaque unite, replies dans « En savoir plus » ; le relais coupe a 900 caracteres : tout doit tenir.
string scLu = ""
for [i, v] in array.from(etat.rsi1, rsi3, rsi5, rsi15, etat.rsi60, etat.rsi240)
    scLu += array.get(array.from("🧭 M1 ", ", M3 ", ", M5 ", "\\n🧭 M15 ", ", H1 ", ", H4 "), i) + f_fleche(array.get(array.from(etat.d1, d3brut, d5, d15, d60, d240), i)) + " " + str.tostring(v, "#") + (v <= 30 ? " SURVENDU" : v >= 70 ? " SURACHETE" : "")
string scDol = dol == "" ? "" : dol + (dxS * scS == 0 ? ", neutre" : dxS == scS ? ", contre" : ", confirme")
// Mesure du 1er janvier, BTC et or, avant et apres le 21 decembre : un retest marche mieux quand 1 ou 2 des RSI 1, 3 et 5 min sont en surcharge ;
// aucune : il perd ; les trois : le mouvement pousse encore. Information, jamais une entree.
string scForce = scE < 2 or scE > 3 ? "" : "\\n⚡ Surcharge 1, 3, 5 min : " + str.tostring(scK) + " sur 3, retest " + (scK == 0 ? "FAIBLE" : scK == 3 ? "RISQUE, ca pousse encore" : "BON")
string scSui = "\\n↕ Si ca pousse : " + f_px(rtS2) + " en haut, " + f_px(rtL2) + " en bas" + scForce + scDol
string scNivx = "🔎 RETEST SHORT : " + f_px(rtS) + " (" + rsN + ")\\n🔎 RETEST LONG : " + f_px(rtL) + " (" + rlN + ")\\n"
     + (scVif ? "🔎 Zone " + scMot + " : " + f_px(scB) + " - " + f_px(scH) + ", 50 % " + f_px((scB + scH) / 2) + "\\n🕯 Declencheur : " + scCl + "\\n" : "")
if barstate.islast and bonneUT and voirScen and vSens == 0 and not gOn
    // 18 h 29 : « il me met le long en rouge ». Une seule regle : LONG en vert, SHORT en rouge, SL en orange. Chaque case prend la couleur du sens ECRIT dedans.
    int   scVu = scAs != 0 ? scAs : scS
    bool  scPres = scE > 1 or math.abs(close - scP) <= atr15      // ni trop tot, ni trop tard : des la pre-alerte, jusqu'a ce que le prix soit parti
    table.cell_set_text(t, 0, 1, entV + "\\nSCENARIO " + scMot + " : " + scEtat + "\\n" + mvT + "ACTION : " + scAction + "\\n" + scNivx + scMq + scSui)
    table.cell_set_bgcolor(t, 0, 1, f_coul(scS))
    if scVif or scAs != 0
        // « le prix attendu, et si c'est un long ou un short, a cote du prix ».
        table.cell_set_text(t, 0, 2 + DECAL, "Prix, " + (scAs == 0 ? scMot : scAs == 1 ? "LONG" : "SHORT") + " attendu" + (scAs == 0 ? "\\npuis " + scAut : ""))
        table.cell_set_bgcolor(t, 0, 2 + DECAL, f_coul(scVu))
        table.cell_set_text(t, 1, 2 + DECAL, f_px(close) + " → " + f_px(array.get(scPx, 0)) + (scAs == 0 ? "\\n→ " + f_px(scSuiv) : ""))
        table.cell_set_text(t, 3, 2 + DECAL, f_top(close) + " → " + f_top(array.get(scPx, 0)))
        for [i, v] in scPx
            if scAs == 0 and scPres
                table.cell_set_text(t, 0, i + 3 + DECAL, array.get(scNom, i))
                table.cell_set_text(t, 1, i + 3 + DECAL, f_px(v))
                table.cell_set_text(t, 3, i + 3 + DECAL, f_top(v))
    f_marque(rtS, "👆 RETEST SHORT\\nla hausse doit s'arreter ici\\n" + f_deux(rtS) + "\\nsi ca pousse : " + f_px(rtS2), f_coul(-1), f_coul(-1), label.style_label_lower_left)
    f_marque(rtL, "👆 RETEST LONG\\nla baisse doit s'arreter ici\\n" + f_deux(rtL) + "\\nsi ca pousse : " + f_px(rtL2), f_coul(1), f_coul(1), label.style_label_upper_left)
    // 18 h 51 : « des qu'on recoit la prealerte, il est visible ; une fois confirme, il s'allume, et c'est parti ». GRIS de la pre-alerte au retest ; seule
    // une entree du moteur s'allume, avec ses propres traits, et reste jusqu'a la sortie. Loupe : le trace s'efface (voir scE).
    if scVif and scAs == 0 and scPres
        for [i, v] in scPx
            if not na(v) and (i > 0 or scOk)
                f_marque(v, "RETEST " + scMot + (i == 0 ? " CONFIRME, attendre l'entree" : "\\n" + array.get(scNom, i)) + "\\n" + f_deux(v), color.gray, color.gray, (i == 1) == (scS == 1) ? label.style_label_upper_left : label.style_label_lower_left)      // jamais sur l'etiquette du retest
// 19 h 12 : « on approche le TP 3 et une zone de retournement, le RSI et la surcharge le confirment : le systeme commence a nous prevenir qu'un short va
// venir. Si le RSI ou la surcharge donnent plus, on conserve ». Pendant une position, a un demi ATR 15 min du niveau de retest du sens contraire.
float niN = f_niv(-vSens)
bool  niP = vSens != 0 and (niN - close) * vSens <= 0.5 * atr15
int   niK = f_charge(-vSens)
var int niT = 0
bool  niA = niP and time - niT > 1200000      // annonce tout de suite, puis au plus toutes les 20 minutes
if niA
    niT := time
string niX = not niP ? "" : "\\n🔄 Zone de retournement " + f_deux(niN) + (niK == 0 ? " sans surcharge : conserve, le prix peut aller plus loin." : ", surcharge " + str.tostring(niK) + " sur 3 : " + (vSens == 1 ? "SHORT" : "LONG") + " en preparation ensuite, protege ton gain.")
// REPLI PROBABLE, dessin seul. Adel, 1er janvier 2027, 19 h 34 : « dire que le marche va se retourner a 50 % et mettre le prix, sans prendre de position,
// juste le voir, sans toucher ce qu'il y a deja ». Poussee d'au moins un ATR 15 min avec 2 des RSI 1, 3 et 5 min en surcharge : milieu du mouvement.
// Mesure TradingView (BTC 12 jours, or 7 jours, 95 poussees) : 38 % touche 87 fois, 50 % touche 75 fois dans les 4 heures. Ensuite le mouvement repart 26
// fois et casse 26 fois : le repli est probable, la reprise ne l'est pas. Aucune alerte, aucun message, aucune entree.
float rpH = ta.highest(90)
float rpL = ta.lowest(90)
int   rpN = ta.highestbars(90) > ta.lowestbars(90) ? 1 : -1
float rpE = rpN == 1 ? rpH : rpL
var int   rpS = 0
var float rpX = na      // l'extreme de la poussee
var float rpM = na      // son milieu
if barstate.isconfirmed
    if f_charge(-rpN) >= 2 and rpH - rpL >= atr15 or rpS == rpN and (rpE - rpX) * rpN > 0
        rpS := rpN
        rpX := rpE
        rpM := (rpH + rpL) / 2
    if (close - rpM) * rpS <= 0      // milieu atteint : fini
        rpS := 0
if barstate.islast and rpS != 0
    f_marque(rpM, (rpS == 1 ? "↩ REPLI" : "↪ REBOND") + " PROBABLE vers\\n" + f_deux(rpM) + "\\n50 % du mouvement, pas une entree", color.aqua, color.new(color.blue, 30), label.style_label_right)
// Alerte et Telegram : un scenario est annonce une fois (meme zone : 4 h ; deux zones : 20 min), puis sa suite. Jamais une entree.
int scAvant = nz(scE[1])
if envoiScen and moteurActif and bonneUT and barstate.isconfirmed
    if scE <= 1 and scAvant > 1 or scE == 4
        scDit := false
    // Deux zones du meme cote : 20 min ; l'autre cote : tout de suite. scBipB porte le signe du sens annonce.
    // 15 h 33 a 15 h 35 : trois « ACHAT possible » en pleine chute. Les trois RSI en surcharge : ca pousse encore, on se tait.
    bool scNeuve = scK < 3 and (scE == 1 and math.abs(close - scP) <= atr15 and time - (scS == 1 ? scPreL : scPreS) >= 1200000 or scE == 2 and (scAvant % 5 < 2 or scP != scP[1])) and (time - nz(scBip) >= 1200000 or scP * scS * scBipB < 0) and (math.abs(scP * scS - nz(scBipB)) > avance or time - scBip >= 14400000)
    string scSuite = not scDit ? "" : scE == 2 and scAvant == 1 ? "👆 RETEST EN COURS, " : scVif and scOk and not scOk[1] ? "✅ RETEST CONFIRME, " : scE == 5 and scAvant != 5 ? "❌ SCENARIO INVALIDE, " : ""
    bool mvCasse = mvV != 0 and mvV != mvV[1]
    // Anticipe, une fois par demi-heure.
    bool mvPret = mvV == 0 and time - nz(mvBip) >= 1800000
    bool scMvt = not scNeuve and mvC and (mvCasse or mvPret) and scSuite == ""
    string scTitre = scNeuve ? (scE == 1 ? "👀 PRE-ALERTE, RETEST " + scMot : "👆 ZONE TOUCHEE, RETEST " + scMot) : scMvt ? (mvS == 1 ? "📈 " : "📉 ") + mvN : scSuite + (scSuite == "" ? "" : scMot)
    if scMvt and mvPret
        mvBip := time
    if scNeuve
        scDit  := true
        scPreL := scE == 1 and scS == 1 ? time : scPreL
        scPreS := scE == 1 and scS == -1 ? time : scPreS
        scBip  := time
        scBipB := scP * scS
    if scTitre != ""
        string tSc = scTitre + " — " + syminfo.ticker + "  " + f_deux(close)
             + (scS == 1 ? "\\n🟩 " : "\\n🟥 ") + f_avl(scS) + " possible\\n" + (not scVif ? "" : scAs != -scS ? nivTx : "📌 Plan ALIGN : " + (scAs == 1 ? "LONG a " : "SHORT a ") + f_deux(array.get(scPx, 0)) + "\\n") + mvT + "👉 " + scAction + "\\n" + scMq + "\\n" + scNivx + scLu
        tSc += str.length(tSc + scSui) < 840 ? scSui : ""      // le relais coupe a 900 et compte 3 caracteres par ligne
        alert(f_bip(tSc, f_jbase("PREPARATION") + f_jsens(scS) + f_jtexte(tSc)), alert.freq_once_per_bar_close)

''', "avant"),
    ("            progD := progD or danger\n", '''        // Adel, 1er janvier 2027 : « il commente le marche en temps reel de tout ce qui se passe ». Prix, tendances et RSI du graphique seul.
        else if barstate.isconfirmed and envoiSuivi > 0 and (niA or (time_close - vHeure) % (envoiSuivi * 60000) < 60000)
            int pour = note * vSens
            float gPts = (close - vEnt) * vSens
            string tCom = "🎙 EN DIRECT — " + syminfo.ticker + "  " + (vSens == 1 ? "ACHAT" : "VENTE") + "  " + f_deux(close)
                 + "\\n" + (gPts >= 0 ? "En gain de +" : "En perte de ") + f_px(gPts) + " pts depuis l'entree"
                 + "\\n" + scLu
                 + "\\n" + (pour >= 3 ? "Le mouvement continue dans ton sens." : pour <= -3 ? "Le marche va contre toi : respecte le stop." : gPts > 0 ? "Simple repli : garde ta position tant que le stop n'est pas touche." : "Le marche hesite.") + (f_surchauffe(vSens, rsi5, rsi15) ? " Surcharge 5 et 15 min : un repli est possible." : "")
                 + niX
                 + ((stopEff - vEnt) * vSens < 0 ? "" : "\\n💡 Ton stop protege deja l'entree : conserve" + (pour >= 3 ? ", le prix peut aller plus loin que ce TP." : " tant qu'il n'est pas touche."))
                 + (na(cible) ? "" : "\\n🎯 Prochain TP " + str.tostring(tpN) + " : " + f_deux(cible)) + "\\nStop en place  " + f_deux(stopEff)
            alert(f_bip(tCom, f_jbase("PROGRESSION") + f_jscen(scenSuivi) + f_jsens(vSens) + f_jpos() + f_jtexte(tCom)), alert.freq_once_per_bar_close)
''', "apres"),
]
# (texte v64, texte affiche) : des libelles et des noms de variables ignorees, jamais un calcul.
# Le corps et l'ATR de la bougie 15 min terminee : une demande au lieu de deux, memes valeurs. TradingView en permet 40 ; le dollar prend la place.
LIBELLES = [
    ("nz(d3brut), rsi3, rt3, nz(bg3))", "nz(d3brut), rsi3, etat.rt3, etat.bg3)"),
    # 18 h 51 : « depasser un certain niveau, il faut l'enlever » : la zone touchee dont le prix est reparti d'un ATR 15 min au-dela du trait, ou dont le trait est casse depuis une heure, n'est plus montree.
    ('        int   tS = cE > 0 ? cS : gOn ? gSens : nS != 0 ? nS : pS != 0 ? pS : procheA ? 1 : procheV ? -1 : 0', '        int   pP = (close - pC) * pS > atr15 or time - pCas > 3600000 ? 0 : pS\n        int   tS = cE > 0 ? cS : gOn ? gSens : nS != 0 ? nS : pP != 0 ? pP : procheA ? 1 : procheV ? -1 : 0'),
    ('        float tH = cE > 0 or gOn ? cH : nS != 0 ? nH : pS != 0 ? pH : tS == 1 ? a1Haut : v1Haut', '        float tH = cE > 0 or gOn ? cH : nS != 0 ? nH : pP != 0 ? pH : tS == 1 ? a1Haut : v1Haut'),
    ('        float tB = cE > 0 or gOn ? cB : nS != 0 ? nB : pS != 0 ? pB : tS == 1 ? a1Bas : v1Bas', '        float tB = cE > 0 or gOn ? cB : nS != 0 ? nB : pP != 0 ? pB : tS == 1 ? a1Bas : v1Bas'),
    ('        float tV = tS == 0 ? na : gOn ? gEnt : f_valide(tS, cE == 2 ? na : cE == 1 ? cC : nS == 0 and pS != 0 ? pC : tS == 1 ? cP : cQ, tB, tH)', '        float tV = tS == 0 ? na : gOn ? gEnt : f_valide(tS, cE == 2 ? na : cE == 1 ? cC : nS == 0 and pP != 0 ? pC : tS == 1 ? cP : cQ, tB, tH)'),
    ('            bool   casseP = libre and nS == 0 and pS != 0 and not na(pCas)', '            bool   casseP = libre and nS == 0 and pP != 0 and not na(pCas)'),
    ("    bool pret = moteurActif and vSens == 0 and not reel and not ferme and (time >= DEBUT_MOTEUR or (joursMesure > 0 and time > last_bar_time - joursMesure * 86400000)) and", "    bool libre = vSens == 0 and not reel and not ferme and (time >= DEBUT_MOTEUR or (joursMesure > 0 and time > last_bar_time - joursMesure * 86400000))\n    bool pret = moteurActif and libre and"),
    # Le RSI 3 min entre dans le moteur pour le breaker block : la demande est deplacee, pas ajoutee (limite 40).
    ('[d3brut, rsi3, rt3, bg3] = request.security(syminfo.tickerid, "3", f_dir())      // affichage seulement\n', 'int d3brut = etat.d3\nfloat rsi3 = etat.rsi3\n'),
    ('    [d5,   rsi5, rt5, bg5]   = request', '    [d3, rsi3, rt3, bg3] = request.security(syminfo.tickerid, "3", f_dir())\n    [d5,   rsi5, rt5, bg5]   = request'),
    ("raB, raH, rvB, rvH) : na", "raB, raH, rvB, rvH, int(d3), rsi3, rt3, int(bg3), parBk, bAb, bAh, bVb, bVh) : na"),
    ('(accordStrict ? ", le prix a touche l\'entree annoncee"', '(etat.bk ? ", zone cassee puis retestee (breaker block 15 min), RSI en surcharge. Regle recente" : accordStrict ? ", le prix a touche l\'entree annoncee"'),
    # 18 h 29 : « il me met le long en rouge » : le SL prevu d'un LONG etait rouge. Un SL est orange partout, le rouge ne dit plus que SHORT.
    ("color cPr = i == 1 ? color.red : color.gray", "color cPr = i == 1 ? #b8560b : color.gray"),
    # Adel, 1er janvier 2027, 16 h 46 : « oui, vas-y », TP du moteur un quart d'ATR 15 min avant le bord de la zone, jamais sous 1 fois le risque :
    # le choix des zones et les entrees ne changent pas. Aucune position ouverte a l'installation ; DEBUT_MOTEUR avance, rien n'est rejoue. 19 h 30 : le breaker block entre dans le moteur, meme regle.
    ("f_objectifs(float ent, float st, float sens, array<float> zb, array<float> zh) =>", "f_objectifs(float ent, float st, float sens, array<float> zb, array<float> zh, float m) =>"),
    ("    [a, b, na(o3) ? b + sens * r * 1.5 : o3]\n", "    float e = sens * math.min(m, (a - ent) * sens - 1.01 * r)\n    [a - e, b - e, (na(o3) ? b + sens * r * 1.5 : o3) - e]\n"),
    ("f_objectifs(pEnt, pStop, pSens, zb, zh)", "f_objectifs(pEnt, pStop, pSens, zb, zh, 0.25 * atr15)"),
    ("f_objectifs(ex, sl, float(sx), zb, zh)", "f_objectifs(ex, sl, float(sx), zb, zh, 0.25 * atr15)"),
    ("vObj2 := f_apres(vObj2, vSens, pas, zb, zh)", "vObj2 := f_apres(vObj2, vSens, pas, zb, zh) - vSens * 0.25 * atr15"),
    ("vObj3 := f_apres(vObj2, vSens, pas, zb, zh)", "vObj3 := f_apres(vObj2, vSens, pas, zb, zh) - vSens * 0.25 * atr15"),
    ("vObj3 := f_apres(vObj3, vSens, pas, zb, zh)", "vObj3 := f_apres(vObj3, vSens, pas, zb, zh) - vSens * 0.25 * atr15"),
    ('int DEBUT_MOTEUR = timestamp("Europe/Paris", 2026, 12, 28, 18, 45)', 'int DEBUT_MOTEUR = timestamp("Europe/Paris", 2027, 1, 1, 19, 30)'),
    # « Rejouer les derniers jours » rejoue aussi les entrees TEST, sur toute la duree choisie.
    ("barstate.islast or time > last_bar_time - 86400000) ?", "barstate.islast or time > last_bar_time - joursMesure * 86400000) ?"),
    ("if not na(pr) and nz(d240) != -cote and pd <= arrPortee", "if not (scCote == -cote and math.abs(close - scNiv) < math.abs(close - (cote == 1 ? ph : pb))) and not na(pr) and nz(d240) != -cote and pd <= arrPortee and (close - (cote == 1 ? ph : pb)) * cote <= atr15"),
    # 15 h 27 : « pas logique de mettre le SL au-dela du long annule » : l'annulation vaut AVANT l'entree, le SL apres. Le texte le dit.
    ('" ANNULE\\nclot. 1 min "', '" ANNULE avant entree\\nsi clot. 1 min "'),
    # L'en-tete du JSON, calcule une fois par bougie : TradingView recopie chaque fonction a chaque appel. Meme texte envoye.
    ('f_jbase(string evenement) => "{\\"source\\":\\"ALIGN_TABLEAU\\",\\"moteur\\":\\"" + VERSION_MOTEUR + "\\",\\"event\\":\\"" + evenement\n     + "\\",\\"tickerid\\":\\"" + syminfo.tickerid + "\\",\\"interval\\":\\"" + timeframe.period\n     + "\\",\\"bar_time\\":\\"" + str.tostring(time) + "\\""\n     + ",\\"jour\\":" + str.tostring(nz(dD), "#") + ",\\"h1\\":" + str.tostring(nz(h1Bip), "#") + (na(atrBip) ? "" : ",\\"atr15\\":" + str.tostring(atrBip, "#.#####"))\n',
     'string jFixe = "\\",\\"tickerid\\":\\"" + syminfo.tickerid + "\\",\\"interval\\":\\"" + timeframe.period\n     + "\\",\\"bar_time\\":\\"" + str.tostring(time) + "\\""\n     + ",\\"jour\\":" + str.tostring(nz(dD), "#") + ",\\"h1\\":" + str.tostring(nz(h1Bip), "#") + (na(atrBip) ? "" : ",\\"atr15\\":" + str.tostring(atrBip, "#.#####"))\nf_jbase(string evenement) => "{\\"source\\":\\"ALIGN_TABLEAU\\",\\"moteur\\":\\"" + VERSION_MOTEUR + "\\",\\"event\\":\\"" + evenement + jFixe\n'),
    ('nz(d240) == s ? " (dans le sens de la 4h)" : "")\n', 'nz(d240) == s ? " (dans le sens de la 4h)" : "") + dol\n'),
    ('    corps15 = request.security(syminfo.tickerid, "15", math.sign(close - open)[1], lookahead=barmerge.lookahead_on)\n',
     '    [corps15, atr15] = request.security(syminfo.tickerid, "15", [math.sign(close - open)[1], ta.atr(14)[1]], lookahead=barmerge.lookahead_on)\n'),
    ('f_closes())\n    atr15        = request.security(syminfo.tickerid, "15",  ta.atr(14)[1], lookahead=barmerge.lookahead_on)\n', 'f_closes())\n'),
    ('                            table.cell_set_text(t, 0, i + 3 + DECAL, array.get(nomPr, i) + " prevu")', '                            scAs := cote\n                            scAn := nivPr\n                            table.cell_set_text(t, 0, i + 3 + DECAL, array.get(nomPr, i) + " prevu")'),
    ('                table.cell_set_text(t, 0, 1, str.replace(entete, "signal " + nomDecl + " attendu", motif))', '                entV := str.replace(entete, "signal " + nomDecl + " attendu", motif)\n                table.cell_set_text(t, 0, 1, entV)'),
    ('liqAu, liqEn, _, _, _, _] = request.security(syminfo.tickerid, utFvg, f_reperes(0))', 'liqAu, liqEn, ob4AB, ob4AH, ob4VB, ob4VH] = request.security(syminfo.tickerid, utFvg, f_reperes(0))'),
    ('blocAB, blocAH, blocVB, blocVH] = request.security(syminfo.tickerid, "5", f_reperes(1), calc_bars_count=600)', 'blocAB, blocAH, blocVB, blocVH, vif5AB, vif5AH, vif5VB, vif5VH] = request.security(syminfo.tickerid, "5", f_cinq(), calc_bars_count=600)'),
    ('"  " + (vSens == 1 ? "ACHAT" : "VENTE") + "  " + f_px(close)\n                 + (danger ? "\\nLe prix revient vers ton stop  " + f_px(stopEff) + "',
     '"  " + (vSens == 1 ? "ACHAT" : "VENTE") + "  " + f_px(close) + f_bipTop(close)\n                 + (danger ? "\\nLe prix revient vers ton stop  " + f_px(stopEff) + f_bipTop(stopEff) + "'),
    ('"  " + f_px(cible) + "\\nStop en place  " + f_px(stopEff))\n', '"  " + f_px(cible) + f_bipTop(cible) + "\\nStop en place  " + f_px(stopEff) + f_bipTop(stopEff))\n'),
    ('array.from("ENTREE", "SL", "TP 1", "TP 2", "TP 3")\n                for i = 0 to 4\n                    float np', 'array.from("A SURVEILLER", "SL", "TP 1", "TP 2", "TP 3")\n                for i = 0 to 4\n                    float np'),
]
CINQ = '''f_cinq() =>
    [a, b, c, d, e, f, g, h, i, j] = f_reperes(1)
    [k, l, m, n] = f_obVif()
    [a, b, c, d, e, f, g, h, i, j, k, l, m, n]
'''


# Meme texte affiche, ecrit plus court : TradingView refuse au-dela de 100 256 unites. f_deux(x) EST f_px(x) + f_bipTop(x), f_de(a, b) EST « a - b ».
COURT = """f_deux(float v) => f_px(v) + f_bipTop(v)
f_de(float a, float b) => f_px(a) + " - " + f_px(b)
f_cote(int s) => s == 1 ? "au-dessus de " : "sous "
f_av(int s) => s == 1 ? "ACHAT" : "VENTE"
f_avl(int s) => s == 1 ? "ACHAT (long)" : "VENTE (short)"
f_jss(string r, int s) => f_jscen(r) + f_jsens(s)
f_jsuivi(string r, int s) => f_jss(r, s) + f_jpos()
"""
# Meme envoi, ecrit une fois ; l'ENTREE (jPlan) garde son ecriture d'origine.
ENVOI = """f_info(string t, string e, string j) => alert(f_bip(t, f_jbase(e) + j + f_jtexte(t)), alert.freq_once_per_bar_close)
"""
APRES_BIP = 'f_bip(string lisible, string json) => lisible + f_signe() + (envoyerJson ? "\\n" + json : "")\n'
INFOS = ("tArr", "tTou", "t4", "tz", "tC", "tMort", "tRet", "tCas0", "tRef", "tRel", "tCas", "tSc", "tCom", "tPro", "tInv", "tObj", "tPre", "t1", "t2", "t3", "tSui", "tFin", "tEff")
COTES = ("f_cote", "au-dessus de ", "sous "), ("f_av", "ACHAT", "VENTE"), ("f_avl", "ACHAT (long)", "VENTE (short)")
BIP = 'f_bipTop(float v) => aTop and not na(v) ? "  (TopStep " + f_prixTop(v) + ")" : ""\n'


def court(s):
    a, b = s.split(BIP)
    return a + BIP + COURT + remplacer(_court(b), APRES_BIP, APRES_BIP + ENVOI)


def _court(b):
    b = re.sub(r"f_jscen\(scenSuivi\) \+ f_jsens\((\w+)\) \+ f_jpos\(\)", r"f_jsuivi(scenSuivi, \1)", b)
    b = re.sub(r"f_jscen\((\w+)\) \+ f_jsens\((\w+)\)", r"f_jss(\1, \2)", b)
    b = re.sub(rf"alert\(f_bip\(({'|'.join(INFOS)}), f_jbase\(((?:[^()]|\([^()]*\))*)\) \+ (.*) \+ f_jtexte\(\1\)\), alert\.freq_once_per_bar_close\)", r"f_info(\1, \2, \3)", b)
    b = re.sub(r"f_px\((\w+)\) *\+ f_bipTop\(\1\)", r"f_deux(\1)", b)
    for nom, a, v in COTES:
        b = re.sub(rf'\((\w+) == 1 \? "{re.escape(a)}" : "{re.escape(v)}"\)', rf"{nom}(\1)", b)
    return re.sub(r'f_px\(([\w.]+)\) \+ " - " \+ f_px\(([\w.]+)\)', r"f_de(\1, \2)", b)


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
    s = court(s)
    s = remplacer(s, 'indicator("ALIGN TABLEAU", shorttitle="TABLEAU"', f'indicator("TABLEAU {marche}", shorttitle="TABLEAU {marche}"')
    return remplacer(s, "var array<box> trous = array.new<box>()\n", f'''if barstate.islast and not str.contains(syminfo.ticker, "{MARCHES[marche]}")
    runtime.error("TABLEAU {marche} : mauvais graphique")
var array<box> trous = array.new<box>()
''')


# Ce que le nom du graphique fixe une fois pour toutes (le script refuse tout autre marche).
FIXES = {
    "GOLD": {"estOr": True, "estBtc": False, "estDollar": False, "solide": True, "moteurActif": True,
             "entreeAuBord": True, "suivreStruct": False, "semaineDansZones": False, "jourFiltre": False, "cassureActive": False, "accordStrict": True, "zoneCouleur": False},
    "BTC": {"estOr": False, "estBtc": True, "estDollar": False, "solide": True, "moteurActif": True,
            "entreeAuBord": True, "suivreStruct": False, "semaineDansZones": True, "jourFiltre": False, "cassureActive": False, "accordStrict": True},
    "DOLLAR": {"estOr": False, "estBtc": False, "estDollar": True, "solide": False, "moteurActif": False},
}


def _fin(l, i):
    """Fin de l'expression commencee en i : parenthese ou virgule de meme niveau, ou fin de ligne. Donne aussi la place du « : » du meme niveau."""
    prof, chaine, tern, deux = 0, False, 0, None
    while i < len(l):
        c = l[i]
        if chaine:
            i += c == "\\"
            chaine = c != '"'
        elif c == '"':
            chaine = True
        elif l.startswith("//", i):
            break
        elif c in "([":
            prof += 1
        elif c in ")]":
            if prof == 0:
                break
            prof -= 1
        elif c == "," and prof == 0:
            break
        elif prof == 0 and c == "?":
            tern += 1
        elif prof == 0 and l.startswith(" : ", i):
            if tern == 0 and deux is None:
                deux = i
            tern -= 1
        i += 1
    return deux, i


def final(marche):
    s = alleger(figer(complet(marche), marche))
    if FIXES[marche]["solide"]:      # le nom du graphique est verifie en tete de script ; ces valeurs pures ne sont plus lues par personne
        for nom in ("solide", "estBtc", "estOr", "DEBUT_ACCORD", "repart", "m1Veto", "finDecl", "bordZone"):
            if len(re.findall(rf"\b{nom}\b", nu(s))) == 1:
                s = re.sub(rf"(?m)^ *(?:bool |float |int )?{nom} = .*\n", "", s)
    return s


def _toujours(l, fixes):
    """« vrai and x » et « x and vrai » valent x : le and lie plus fort que le or, la simplification est toujours exacte."""
    if re.match(r" *(?:bool +)?(?:%s) *=" % "|".join(fixes), l):
        return l
    morceaux = re.split(r'("(?:[^"\\\\]|\\\\.)*")', l)
    for i in range(0, len(morceaux), 2):
        x = morceaux[i]
        if fixes["moteurActif"]:
            x = re.sub(r"\(estOr or estBtc(?: or estDollar)?\) and ", "", x)
        for c, vrai in fixes.items():
            v = c if vrai else "not " + c
            x = re.sub(r"(?<!not )\b%s and " % v, "", x)
            x = re.sub(r" and %s\b(?! or)" % v, "", x)
            f = "not " + c if vrai else r"(?<!not )" + c      # toujours faux : « (faux or x) » et « (x or faux) » valent (x)
            x = re.sub(r"\((?:%s) or " % f, "(", x)
            x = re.sub(r" or %s\)" % f, ")", x)
        morceaux[i] = x
    return "".join(morceaux)


def figer(s, marche):
    """Retire le code des autres marches, qui ne s'execute jamais sur celui-ci : choix « marche ? a : b » et blocs « if ». Aucun calcul change."""
    fixes, sortie, lignes, i = FIXES[marche], [], s.split("\n"), 0
    while i < len(lignes):
        l = lignes[i]
        if l.strip().startswith("//"):
            sortie.append(l)
            i += 1
            continue
        suite = i + 1 < len(lignes) and re.match(r" +(?:[+:?]|and |or )", lignes[i + 1]) is not None
        l = _toujours(l, fixes)
        k = 0
        while m := re.compile(r"(?:(?<=\()|(?<== )|(?<=, )|(?<==> )|(?<= \? )|(?<= : ))(%s) \? " % "|".join(fixes)).search(l, k):
            k = m.start() + 1
            if l[:m.start()].count('"') - l[:m.start()].count('\\"') & 1:
                continue
            deux, fin = _fin(l, m.end())
            if deux is None or fin == len(l) and suite:
                continue
            garde = l[m.end():deux] if fixes[m.group(1)] else l[deux + 3:fin]
            # « a + » devant un choix sans parentheses n'existe pas en Pine : l'expression gardee prend la place de tout le choix.
            l = l[:m.start()] + garde.rstrip() + l[len(l[:fin].rstrip()):]
            k = m.start()
        bloc = re.match(r"( *)if (?:.* and )?(not )?(%s)(?= and |\s*(?://.*)?$)" % "|".join(fixes), l)
        if bloc and " or " not in re.sub(r"\([^()]*\)", "", re.sub(r'"[^"]*"', "", l)) and fixes[bloc.group(3)] == bool(bloc.group(2)):
            retrait, f = len(bloc.group(1)), i + 1
            while f < len(lignes) and (not lignes[f].strip() or len(lignes[f]) - len(lignes[f].lstrip()) > retrait):
                f += 1
            if f < len(lignes) and re.match(r" *else\b", lignes[f]):      # un « else » suit : on ne touche pas
                sortie.append(l)
                i += 1
                continue
            i = f
            continue
        sortie.append(l)
        i += 1
    texte = "\n".join(sortie)
    if fixes["solide"] and "bool m1Entre" in texte:
        # Sur l'or et le BTC les zones sont toujours « solides » : la condition de couleur et celle du jour repondent toujours « oui », l'ancien choix
        # de sens ne sert jamais. Le code qui ne s'execute pas part ; la regle reste la meme.
        zone = "(solide or f_bonneZone(m1Sens, m1Ext, zb, zh, atr15, closes1h))"
        for vieux, neuf in ((f" and {zone}", ""), (f" : not {zone} ? \"pas parti d'une zone de la bonne couleur\"", ""), (" and not f_contreJour(m1Sens, dD, d60)", ""),
                            (' : f_contreJour(m1Sens, dD, d60) ? "contre la tendance du jour"', "")):
            texte = remplacer(texte, vieux, neuf)
        for motif in (r"f_bonneZone\(int s.*\n(?:    .*\n)+", r"f_contreJour\(int s.*\n"):
            texte, k = re.subn(r"(?m)^" + motif, "", texte)
            assert k == 1, (k, motif)
        texte, k = re.subn(r"(bool m1Entre = )(?:solide \? )?(nouveau and barstate\.isconfirmed and cNeuf)\n         : .*\n", r"\1\2\n", texte)
        assert k == 1
        # Reponses connues d'avance : le jour ne filtre plus, l'or a toujours TopStep, le BTC n'a ni fermeture, ni stop minimum, ni position saisie.
        exact = [(' + (jourFiltre and nz(dD) != 0 and nz(d60) != -nz(dD) ? (dD == 1 ? ", achats seulement (jour en hausse)" : ", ventes seulement (jour en baisse)") : math.abs(probaH4 - 50) < 10 ? "" :',
                  ' + (math.abs(probaH4 - 50) < 10 ? "" :'), ("bool jourFiltre = estOr and refuserContre and not solide\n", ""),
                 ("    if estOr or estBtc\n        f_face(1", "    f_face(1"), ("=> not solide or f_utEntree", "=> f_utEntree")]
        if fixes["estOr"]:
            exact += [("float ecartTop = estBtc ? (na(ecartMesure) or math.abs(ecartMesure) > 0.03 * close ? na : ecartMesure)\n         : ", "float ecartTop = "),
                      ("bool aTop = estOr or (estBtc and not na(ecartTop))", "bool aTop = true"), ("(not zoneCouleur or f_couleur(y, zb, zh, atr15, closes1h) == s) and ", ""),
                      ("bool zoneCouleur = estBtc\n", ""), ('        else if estBtc and not declencheur\n            m := "pas de retournement confirme en 5 min"\n', ""),
                      ("=> stopMini == 0 or math.abs(ent - st)", "=> math.abs(ent - st)"), ("    stopMini == 0 ? v : s == 1", "    s == 1")]
        else:
            exact += [("\n         : na(ecartMesure) or math.abs(ecartMesure - ecartRegle) > 8 ? ecartRegle : ecartMesure", ""), ("float ecartTop = estBtc ? (", "float ecartTop = ("),
                      ("bool aTop = estOr or (not na(ecartTop))", "bool aTop = not na(ecartTop)"), ("(not zoneCouleur or f_couleur(", "(f_couleur("), ("bool zoneCouleur = estBtc\n", ""),
                      ('estOr and time - dxT < 3600000 ? "\\n💵 Dollar " + str.tostring(dxP, "#.###") + " " + f_fleche(dxS) + " " + str.tostring(dxV, "#.###") + " % en 1 h" : ""', '""'),
                      ("libre and (estBtc or d240 != -bkS)", "libre")]
        # L'accord complet vaut depuis le 24 decembre et pendant tout rejeu ; aucune position n'est ouverte avant DEBUT_MOTEUR : « strict » est toujours vrai.
        exact += [("    bool strict = (time >= DEBUT_ACCORD or joursMesure > 0)\n", ""), ("rsi15)) or strict and f_accord(", "rsi15)) or f_accord("), ("bool ouvrir = pret and not strict", "bool ouvrir = false"),
                  ("    if strict and barstate.isconfirmed\n", "    if barstate.isconfirmed\n"), ("        if parM1 and not strict\n            m1Pris := m1T\n", ""), (': not strict ? "" : f_accord(', ": f_accord("),
                  ("            if parM1\n                m1Pris := m1T\n", ""), ("    var int m1Pris = na\n", "")]
        exact.append(("bool envoyerJson = estOr or estBtc ? true : jsonReglage", "bool envoyerJson = true"))
        exact.append(("int   rangZone = (%s) ? 3 : 1" % ("estOr" if fixes["estOr"] else "estBtc"), "int   rangZone = 3"))
        for vieux, neuf in exact:
            texte = remplacer(texte, vieux, neuf)
        texte = re.sub(r"(?m)^( +)if solide$", r"\1if true", texte)
    if "suivreStruct" in fixes:      # le suiveur derriere la structure 5 bougies est eteint : ses valeurs sont ecrites et jamais relues
        texte = re.sub(r"    float phStruct = .*\n    float plStruct = .*\n    if not na\(phStruct\)\n.*\n    if not na\(plStruct\)\n.*\n", "", texte)
        texte = re.sub(r"(?m)^ +(?:var float )?(?:pivotHaut|pivotBas|vExtSL) *:?= .*\n", "", texte)
    vus = Counter(re.findall(r"\w+", nu(texte)))
    # une valeur simple que plus rien ne lit : sa declaration part aussi (jamais un reglage)
    return re.sub(r"(?m)^(?:bool|float|int) (\w+) *= (?!.*(?:input|request|ta)\.).*\n", lambda m: "" if vus[m[1]] == 1 else m[0], texte)


def sans_ajouts(s, marche):
    """Retire les dessins : doit redonner la v64 octet pour octet, aux ecritures courtes de court() pres."""
    s = s.replace(CINQ, "")
    s = re.sub(r"if barstate\.islast and not str\.contains\(syminfo\.ticker, \"\w+\"\)\n    runtime\.error[^\n]*\n", "", s)
    for a, b in LIBELLES:
        s = s.replace(_court(b), _court(a))
    for repere, texte, ou in reversed(AJOUTS):
        repere, texte = (repere, texte) if texte in s else (_court(repere), _court(texte))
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
        (d / f"TABLEAU_{m}.pine").write_text(final(m), encoding="utf-8")
