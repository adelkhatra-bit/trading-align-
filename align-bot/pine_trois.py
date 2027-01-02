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
voirScen   = input.bool(true, "Afficher le scenario attendu dans le tableau", group=gA)
envoiScen  = input.bool(true, "Alerte et Telegram : scenario attendu, retest, invalidation", group=gA)
envoiSuivi = input.int(5, "Commenter la position toutes les (minutes, 0 = eteint)", minval=0, maxval=60, group=gA)
envoiTest  = input.bool(true, "Entrees TEST sur les retests (comptees a part, aucun ordre reel)", group=gA)
debutTest  = input.time(timestamp("01 Jan 2027 16:30 +0100"), "Entrees TEST : depuis", group=gA)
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
            if (x == 3 ? voirRetest : voirOB) and math.abs(close - (bO + hO) / 2) <= porteeZones * atr15
                f_bloc(bO, hO, x == 3 ? (s == 1 ? color.blue : color.fuchsia) : s == 1 ? color.green : color.red, (x == 3 ? (s == 1 ? "RESISTANCE CASSEE = SUPPORT A RETESTER" : "SUPPORT CASSE = RESISTANCE A RETESTER")
                     : "ORDER BLOCK " + (x == 0 ? "15 min" : x == 1 ? "1 h" : "4 h") + (s == 1 ? " ACHETEUR" : " VENDEUR")) + (close <= hO and close >= bO ? ", TOUCHE\\n" : "\\n") + f_px(bO) + " - " + f_px(hO) + "  50 % " + f_px((bO + hO) / 2))
    if voirVif
        // L'extreme 15 min en cours devient une zone confirmee apres 3 ATR ; des 1 ATR de rebond, on montre ou elle se construit.
        int sV = -vifS
        if (close - vifX) * sV >= vifA
            f_bloc(vifX - 0.5 * vifA, vifX + 0.5 * vifA, sV == 1 ? color.lime : color.orange, (sV == 1 ? "SUPPORT" : "RESISTANCE") + " 15 min EN CONSTRUCTION\\nconfirme a " + f_px(vifX + sV * 3 * vifA), true)
        f_bloc(vif5AB, vif5AH, color.lime, "ORDER BLOCK 5 min ACHETEUR EN CONSTRUCTION", true)
        f_bloc(vif5VB, vif5VH, color.orange, "ORDER BLOCK 5 min VENDEUR EN CONSTRUCTION", true)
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
// Entree TEST en cours : declaree avant le plan d'ALIGN, qui s'efface tant qu'elle est ouverte. Un seul plan a la fois.
var bool  teO = false
var int   scCote = 0      // retest tout proche du prix : son sens et son niveau. Plus proche que le plan contraire d'ALIGN, c'est lui qui s'affiche
var float scNiv = na
var int   teS = 0
var float teE = na      // entree
var float teL = na      // stop en vigueur
var float teA = na      // dernier stop annonce
var float teR = na      // risque de depart
var int   teK = 0      // objectifs atteints
var float teH = na      // meilleur gain depuis l'entree
var bool  teY = false      // repli deja commente depuis ce meilleur gain
var int   teN = 0
var int   teG = 0
var float teP = 0.0
int          scAs = 0
int          scTr = 0      // le moteur trace deja ses traits CONFIRME et ANNULE
float        scTm = na     // et son niveau de confirmation : le panneau dit le meme
array<float> scAn = na      // entree, SL, TP 1, 2 et 3 du plan d'ALIGN
string entV = entete      // l'en-tete du tableau, tel qu'affiche : le scenario s'ecrit a sa suite
// Order blocks 15 min, 1 h, 4 h et niveau casse a retester, d'un cote : lus une fois, servis au dessin et au scenario.
f_reperesDe(int s, bool haut) => s == 1 ? (haut ? array.from(etat.o15AH, etat.o60AH, ob4AH, etat.rtAH) : array.from(etat.o15AB, etat.o60AB, ob4AB, etat.rtAB)) : haut ? array.from(etat.o15VH, etat.o60VH, ob4VH, etat.rtVH) : array.from(etat.o15VB, etat.o60VB, ob4VB, etat.rtVB)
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
// Adel, 1er janvier 2027, 21 h 21 et 21 h 25 : « resserre a fond les SL », « max 50 EUR ». Un seul SL, pre-alerte et entree au retest : 50 points sur le BTC, 5 sur
// l'or (50 $ par contrat MGC), jamais plus d'un demi ATR 15 min. Rejeu approche, 11 jours, BTC : 30 points 5 gagnants sur 17 (+476), 50 points 9 sur 17 (+770).
float slMax  = math.min(estOr ? 5 : 50, 2 * avance)
float scLoin = 1.75 * atr15      // plan et pre-alerte : 192 points le 1er janvier (27 decembre : « 150 a 200 points avant la zone »)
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
    array<string> nn = array.from("order block 15 min", "order block 1 h", "order block 4 h", s == 1 ? "resistance cassee" : "support casse")
    for [x, bx] in bb
        bool e = x > 3
        float hx = array.get(hh, x)
        float v = s == 1 ? (hx < lim ? hx : bx < lim ? bx : na) : bx > lim ? bx : hx > lim ? hx : na
        bool o = not e or array.get(zr, math.max(x - 4, 0)) == s
        array.push(vv, o ? v : na)
        if o and (v - nz(r, v - s)) * s > 0
            b := bx
            h := hx
            r := v
            u := e ? array.get(zt, x - 4) : 0
            n := e ? (s == 1 ? "support " : "resistance ") + f_force(u) : array.get(nn, x)
    array.push(vv, s == 1 ? b : h)      // l'autre bord de la zone visee est le premier arret possible si le prix pousse
    for v in vv
        if (r - v) * s >= avance and (v - nz(q, v - s)) * s > 0
            q := v
    // 16 h 30 : « pourquoi le retest du short, il etait plus haut ? ». Le prix s'arrete souvent juste avant le bord (16 h 20 : sommet 49121 pour un bord a 49151).
    // 19 h 07 : « j'ai l'impression qu'il suit la bougie, il faut le garder au bon endroit » (49280, 49243 puis 49122 en vingt minutes). Le niveau choisi est
    // FIGE avec sa zone. Il ne change que si le prix le depasse, ou s'en eloigne de plus de 1,5 ATR 15 min : alors seulement on prend le suivant.
    // 21 h 38 : l'entree visee (48772, ancien bloc 48743-48852) ne correspondait plus au bloc dessine (48820-48922). Si sa zone n'existe plus, le niveau est repris.
    var Niv k = Niv.new()
    if na(k.r) or (k.r - ref) * s > 0 or math.abs(close - k.r) > 1.5 * atr15 or not array.includes(bb, k.b)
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
// De -7 a 7 : tendances 1, 3, 5 min (1 point chacune), 15 min (2) et retournement 1 min CASSE (2).
int note = nz(etat.d1) + nz(d3brut) + nz(d5) + 2 * nz(d15) + 2 * virS
// Adel, 1er janvier 2027, 13 h 36 : « le retest short, c'est ou le marche doit s'arreter » en montant : au-dessus des bougies. « Il doit revenir
// tester le retest long et ensuite repartir » : en dessous. Les deux sont toujours visibles, quel que soit le scenario.
[rlB, rlH, rlN, rlU, rtL, rtL2] = f_cible(1, math.min(low, low[1]))      // 18 h 29 : « le short devrait toujours rester au-dessus de la bougie » : la meche compte aussi
[rsB, rsH, rsN, rsU, rtS, rtS2] = f_cible(-1, math.max(high, high[1]))
// Le declencheur est AU niveau, jamais plus loin : 14 h 01, long touche a 49205, declencheur a 49386, le rebond de 190 points etait deja fait.
f_tr() => scS == 1 ? math.min(scP, nz(cP, scP)) : math.max(scP, nz(cQ, scP))
if bonneUT and barstate.isconfirmed and not na(atr15)
    if vSens != 0 or gOn
        scE := 4
        scS := vSens != 0 ? vSens : gSens
    else
        // 13 h 47 : « une notification sur retest short et il n'est meme pas venu le toucher ». Seul compte le niveau affiche a la bougie
        // d'avant, deja place un quart d'ATR 15 min avant le bord (13 h 48 : creux a 49205.65 pour un bord a 49199.06). Zone short touchee apres un long (12 h 05) : le scenario passe short, et inversement.
        // 23 h 43 : chute de 450 points, la bougie traverse 47648 et ferme a 47258 : le LONG restait « a surveiller » au-dessus des bougies, SL deja franchi.
        // Un niveau traverse au-dela de son SL en cloture n'est pas touche, il est casse : on prend le suivant.
        int tch = high >= rtS[1] - 0.05 * atr15 and close <= rtS[1] + slMax ? -1 : low <= rtL[1] + 0.05 * atr15 and close >= rtL[1] - slMax ? 1 : 0      // 17 h 12 : sommet a un demi-point du niveau
        // 17 h 41 : « quand on arrive d'un rejet short, il dit d'attendre un long, c'est dommage ». Rejet confirme depuis moins d'une heure : un niveau
        // contraire a moins d'un ATR 15 min ne compte pas, on attend la vraie zone, plus loin. Pareil dans l'autre sens.
        if scOk and scE < 4 and tch == -scS and time - scT < 3600000 and math.abs(scP - (tch == 1 ? rtL[1] : rtS[1])) < atr15
            tch := 0
        scE := scE == 4 or scE == 5 and time - scT >= 180000 ? 0 : scE
        if scE == 2 or scE == 3
            float loinS = (close - scP) * scS
            scOk := scOk or (close - f_tr()) * scS > 0 and nz(etat.d1) != -scS
            if (close - scP) * scS < -slMax or not scOk and note * scS <= -5 and time - scT > 1800000      // zone cassee, ou aucun retournement en 30 minutes
                scE := 5
                scT := time
                scBip := na      // la zone suivante peut etre annoncee tout de suite
            else
                // 17 h 08 : « il met long attendu alors qu'on arrive dans une zone de retest short ». Retest confirme, le prix file vers l'autre niveau,
                // plus proche : c'est lui qu'on attend.
                float autre = scS == 1 ? rtS : rtL
                scE := loinS > 2 * atr15 or time - scT > 14400000 or scOk and mvV == scS and loinS > atr15 and math.abs(close - autre) < atr15 ? 0 : loinS > 0 ? 3 : 2
        // 13 h 48 : la zone 49312 casse et la suivante, 49199, est touchee sur la meme bougie ; la pause de 3 minutes la cachait.
        // Meme cote, niveau egal ou plus proche du prix : rien de neuf (15 h 04, deuxieme « confirme » ; 13 h 55, surcharge remise a zero).
        if scE <= 1 or tch != 0 and (scE == 5 or tch != scS or (scP - (tch == 1 ? rtL[1] : rtS[1])) * scS > 0.25 * atr15)
            int a = math.abs(tch)
            scS := tch != 0 ? tch : mvV != 0 ? -mvV : note == 0 ? scS : -int(math.sign(note))      // le prix monte : il va vers le retest short
            scP := scS == 1 ? rtL[a] : rtS[a]
            scB := scS == 1 ? rlB[a] : rsB[a]
            scH := scS == 1 ? rlH[a] : rsH[a]
            scU := scS == 1 ? rlU[a] : rsU[a]
            scOk := false
            scK := 0
            scE := scS == 0 or na(scP) ? 0 : 1 + a
            scT := time
        int nK = 0
        for v in array.from(etat.rsi1, rsi3, rsi5)
            nK += (v - 50) * scS <= -20 ? 1 : 0
        scK := math.max(scK, nK)
        scCote := scE <= 3 and math.abs(close - scP) <= scLoin ? scS : 0
        scNiv := scP
// ═══ ENTREES TEST ═══
// Adel, 1er janvier 2027, 17 h 49 : « la cassure dans un premier temps, le MSS, et par la suite un retest de notre zone [...] avec le RSI, la surcharge ».
// BREAKER BLOCK 15 min : l'order block casse en cloture change de role, la structure casse dans le meme sens (MSS), le prix s'eloigne puis revient
// le tester ; entree a la premiere bougie 1 min qui repart dans le bon sens, avec le RSI 1, 3 ou 5 min en surcharge au contact. Or : jamais contre la 4 h.
// Stop a 0,5 ATR 15 min derriere l'extreme ; des +1 fois le risque, a l'entree, puis derriere l'extreme des 15 dernieres minutes.
// Rejoue sur 7 a 11 jours : BTC 13 trades, 10 gagnants ; or 8 trades, 5 gagnants. Trop peu pour conclure : comptees a part, aucun ordre.
type Bloc
    int   s           // sens de l'order block d'origine : 1 acheteur
    float b
    float h
    int   j           // bougie 15 min de naissance
    int   c = 0       // bougie 15 min de la cassure
    bool  m = false   // structure cassee dans le meme sens
    int   t = 0       // 0 pas encore eloigne, -1 eloigne, sinon bougie 1 min du contact
    float x = na      // l'extreme depuis le contact
var array<Bloc>  bks = array.new<Bloc>()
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
int teD = 0
float teX = na
if bonneUT and barstate.isconfirmed
    suH := math.max(nz(etat.rsi1), nz(rsi3), nz(rsi5)) >= 70 ? bar_index : suH
    suB := math.min(nz(etat.rsi1, 50), nz(rsi3, 50), nz(rsi5, 50)) <= 30 ? bar_index : suB
    if timeframe.change("15")
        bN += 1
        array.unshift(bO, open)
        if bN > 1
            array.unshift(bH, bkQh)
            array.unshift(bL, bkQb)
            array.unshift(bC, close[1])
        bkQh := high
        bkQb := low
        if bN > 24
            array.pop(bO)
            array.pop(bH)
            array.pop(bL)
            array.pop(bC)
            bkH := array.get(bH, 3) == array.max(array.slice(bH, 0, 7)) ? array.get(bH, 3) : bkH
            bkL := array.get(bL, 3) == array.min(array.slice(bL, 0, 7)) ? array.get(bL, 3) : bkL
            float c = array.get(bC, 0)
            int   ms = c > bkH ? 1 : c < bkL ? -1 : 0
            bkH := ms == 1 ? na : bkH
            bkL := ms == -1 ? na : bkL
            for z in bks
                if z.c == 0 and (c - (z.s == 1 ? z.b : z.h)) * z.s < 0
                    z.c := bN
                z.m := z.m or z.c > 0 and ms == -z.s and bN - z.c <= 20
            if ms != 0
                for y = 1 to 20
                    if (array.get(bC, y) - array.get(bO, y + 1)) * ms < 0
                        array.push(bks, Bloc.new(ms, array.get(bL, y), array.get(bH, y), bN))
                        break
    bkQh  := math.max(bkQh, high)
    bkQb := math.min(bkQb, low)
    if array.size(bks) > 0
        for y = array.size(bks) - 1 to 0
            Bloc z = array.get(bks, y)
            int   s = -z.s
            float pres = s == 1 ? z.h : z.b
            bool fini = bN - math.max(z.j, z.c) > (z.c == 0 ? 192 : 96) or z.m and (close - (s == 1 ? z.b : z.h)) * s < -0.1 * atr15
            if z.m and not fini
                if z.t == 0
                    z.t := (close - pres) * s > 0.5 * atr15 ? -1 : 0
                else
                    z.x := s == 1 ? math.min(nz(z.x, low), low) : math.max(nz(z.x, high), high)
                    if z.t == -1
                        z.t := (z.x - pres) * s <= 0 ? bar_index : -1
                        z.x := z.t == -1 ? na : z.x
                    else
                        fini := bar_index - z.t > 30
                        if (close - pres) * s > 0 and (close - open) * s > 0
                            fini := true
                            if (s == 1 ? suB : suH) >= z.t - 5
                                teD := s
                                teX := z.x
            if fini
                array.remove(bks, y)
float teQb = ta.lowest(16)
float teQh = ta.highest(16)
string teM = ""
if moteurActif and bonneUT and barstate.isconfirmed and envoiTest
    if teO
        bool st = teS == 1 ? low <= teL : high >= teL
        float ga = ((teS == 1 ? high : low) - teE) * teS
        if st or ferme
            float g = ((st ? teL : close) - teE) * teS - (estBtc ? 5 : 0.3)
            teO := false
            teN += 1
            teG += g > 0 ? 1 : 0
            teP += g
            teM := "TERMINE, " + (g > 0 ? "GAIN " : "PERTE ") + f_px(math.abs(g)) + " pts"
        else
            int k = math.max(teK, math.min(9, int(ga / teR)))
            if ga >= teR
                teL := teS == 1 ? math.max(teL, teE, teQb) : math.min(teL, teE, teQh)
            teM := k > teK ? "TP " + str.tostring(k) + " ATTEINT" : (teL - teA) * teS > 0.5 * atr15 ? "STOP DEPLACE" : ""
            teY := teY and ga <= teH
            teH := math.max(teH, ga)
            // 17 h 44 : « rassurer l'utilisateur, conservez votre position ». Jamais une promesse : le SL decide.
            float gc = (close - teE) * teS
            if teM == "" and not teY and gc > 0 and teH - gc > 0.5 * atr15
                teY := true
                teM := (d3brut + d5) * teS < -1 ? "PRUDENCE, 3 ET 5 MIN CONTRE" : "CONSERVE, SIMPLE REPLI"
            teK := k
    else if time >= debutTest and teD != 0 and vSens == 0 and not gOn and not ferme and (estBtc or d240 != -teD)
        teO := true
        teS := teD
        teE := close
        teL := teX - teD * 0.5 * atr15
        teR := (teE - teL) * teS
        teK := 0
        teH := 0
        teY := false
        teM := "ENTREE, BREAKER BLOCK 15 MIN"
    if teM != ""
        teA := teL
string teNom = "🧪 TEST " + (teS == 1 ? "LONG" : "SHORT")
string teBil = "🧪 Bilan TEST : " + str.tostring(teN) + " trades, " + str.tostring(teG) + " gagnants, " + f_px(teP) + " pts"
string scMot = scS == 1 ? "LONG" : scS == 0 ? "INDECIS" : "SHORT"
float scTv = f_tr()
if scTr == scS
    scTv := nz(scTm, scTv)      // 23 h 28 : panneau 47 678, trait 48 026 : un seul niveau, celui du moteur s'il suit ce sens
string scCl = "cloture 1 min " + (scS == 1 ? "au-dessus de " : "sous ") + f_px(scTv)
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
float scSL = scP - scS * slMax
[scT1, scT2, scT3] = f_objectifs(scP, scSL, scS, zbS, zhS, avance)
// 21 h 25 : « quand il y a une pre-alerte, que ca mette bien l'entree, le TP 1, TP 2, TP 3 ». Zone suivante a plus de 6 ATR 15 min (51216 pour une entree a
// 48945) : hors de portee. Les trois TP sont alors a 50, 75 et 100 % du chemin vers la derniere zone atteignable (27 decembre : « TP 1 vers 50 % du chemin »).
f_loin(float v) => na(v) or math.abs(v - scP) > 6 * atr15
// 23 h 47, « le TP, il n'est pas au bon endroit » : entree 47160, SL 50 points, TP 1 a 50 points et TP 3 a 1504. TP 1 a moins de 1,5 fois le SL : on vise le
// retest d'en face, trois fois le SL au moins, comme l'entree du moteur.
bool scPr = math.abs(scT1 - scP) < 1.5 * slMax
if f_loin(scT3) or scPr      // TP 1 <= TP 2 <= TP 3 et jamais vides : le troisieme suffit
    float but = scPr or f_loin(scT1) ? (scS == 1 ? rtS : rtL) : f_loin(scT2) ? scT1 : scT2
    but := scP + scS * math.max(nz(math.abs(but - scP)), 3 * slMax)
    scT1 := (scP + but) / 2
    scT2 := (scT1 + but) / 2
    scT3 := but
array<float> scPs = scAs == 0 ? array.from(scP, scSL, scT1, scT2, scT3) : scAn
array<float> scPx = teO ? array.from(teE, teL, teE + teS * teR, teE + 2 * teS * teR, teE + 3 * teS * teR) : scPs      // le plan affiche, et lui seul
array<string> scNom = array.from("📍 Entrée visée", "🛑 SL prévu", "🎯 TP 1 prévu", "🎯 TP 2 prévu", "🎯 TP 3 prévu")
f_nom(int i) => teO and teK > 0 and i == 1 ? "🛑 SL SUIVEUR" : array.get(scNom, i)
// Les mots que la mise en page du robot reconnait : bloc TradingView, bloc TopStep.
string nivTx = ""
if barstate.isrealtime
    string a = ""
    string b = "🏦 TopStep : "
    for [i, v] in teM == "" ? scPs : scPx
        if not na(v)
            a += array.get(scNom, i) + "  " + f_px(v) + "\\n"
            b += array.get(array.from("entrée ", ", SL ", ", TP ", " / ", " / "), i) + f_top(v)
    nivTx := a + b + "\\n"
// 17 h 42 : « au moins il dit que le marche est en train de se retourner et qu'on l'attend au retest, au point d'entree prevu ».
float scSuiv = scS == 1 ? (rtS - scP > atr15 ? rtS : rtS2) : scP - rtL > atr15 ? rtL : rtL2
string scTour = "Le marche se retourne a la " + (scS == 1 ? "HAUSSE" : "BAISSE") + ".\\n👉 " + (scS == 1 ? "SHORT" : "LONG") + " attendu plus loin, a " + f_deux(scSuiv) + "."
string scEtat = scVif and scOk ? "RETEST VALIDE ET CONFIRME" : array.get(array.from("PAS ENCORE DE ZONE", "NIVEAU A SURVEILLER", "RETEST EN COURS", "RETEST VALIDE, CONFIRMATION EN ATTENTE", "ENTREE AUTORISEE", "SCENARIO INVALIDE"), scE)
bool scInv = teO and scVif and scS == -teS      // TEST ouvert, et l'autre sens se prepare
string scAction = teO and not scInv ? "TEST OUVERT. Seul son SL compte." : scE == 1 ? "Attendre que le prix touche " + f_px(scP) + ", puis le declencheur."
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
string scForce = scE < 2 or scE > 3 ? "" : "\\n⚡ Surcharge 1, 3, 5 min : " + str.tostring(scK) + " sur 3, retest " + array.get(array.from("FAIBLE", "BON", "BON", "RISQUE, ca pousse encore"), scK)
string scSui = "\\n↕ Si ca pousse : " + f_px(rtS2) + " en haut, " + f_px(rtL2) + " en bas" + scForce + scDol
string scNivx = "🔎 RETEST SHORT : " + f_px(rtS) + " (" + rsN + ")\\n🔎 RETEST LONG : " + f_px(rtL) + " (" + rlN + ")\\n"
     + (scVif ? "🔎 Zone " + scMot + " : " + f_px(scB) + " - " + f_px(scH) + ", 50 % " + f_px((scB + scH) / 2) + "\\n🕯 Declencheur : " + scCl + "\\n" : "")
if barstate.islast and bonneUT and voirScen and vSens == 0 and not gOn
    // 18 h 29 : « il me met le long en rouge ». Une seule regle : LONG en vert, SHORT en rouge, SL en orange. Chaque case prend la couleur du sens ECRIT dedans.
    int   scVu = teO ? teS : scAs != 0 ? scAs : scS
    // 18 h 51 et 19 h 48 : « si la position est deja partie, je ne vois pas pourquoi on voit encore le point d'entree et les TP », « attendre qu'il approche
    // le point d'entree ». Visible de la pre-alerte (un ATR 15 min) jusqu'au retest ; retire quand le prix en est reparti. Affichage seul.
    array<string> scMots = array.from("A SURVEILLER", "SL", "TP 1", "TP 2", "TP 3")
    bool  scPres = (close - scP) * scS <= (scOk ? 2 * avance : scLoin) and (close - scP) * scS >= -slMax
    color scC  = scS == 1 ? #1b8f5a : scS == 0 ? #5d606b : #c0392b
    table.cell_set_text(t, 0, 1, entV + "\\nSCENARIO " + scMot + " : " + scEtat + "\\n" + mvT + "ACTION : " + scAction + "\\n" + scNivx + scMq + scSui + "\\n" + teBil)
    table.cell_set_bgcolor(t, 0, 1, scC)
    if teO or scVif and (scE == 1 or scPres) or scAs != 0
        // « le prix attendu, et si c'est un long ou un short, a cote du prix ».
        table.cell_set_text(t, 0, 2 + DECAL, teO ? teNom + " ouvert" + (scInv ? "\\nPuis " + scMot + " attendu" : "") : "Prix, " + (scAs == 0 ? scMot : scAs == 1 ? "LONG" : "SHORT") + " attendu")
        table.cell_set_bgcolor(t, 0, 2 + DECAL, scVu == 1 ? #1b8f5a : #c0392b)
        table.cell_set_text(t, 1, 2 + DECAL, f_px(close) + " → " + f_px(array.get(scPx, 0)) + (scInv ? "\\n→ " + f_px(scP) : ""))
        table.cell_set_text(t, 3, 2 + DECAL, f_top(close) + " → " + f_top(array.get(scPx, 0)))
        for [i, v] in scPx
            if scAs == 0 and scPres
                table.cell_set_text(t, 0, i + 3 + DECAL, array.get(scMots, i) + " prevu")
                table.cell_set_text(t, 1, i + 3 + DECAL, f_px(v))
                table.cell_set_text(t, 3, i + 3 + DECAL, f_top(v))
    f_marque(rtS, "👆 RETEST SHORT\\nla hausse doit s'arreter ici\\n" + f_deux(rtS) + "\\nsi ca pousse : " + f_px(rtS2), #c0392b, #c0392b, label.style_label_lower_left)
    f_marque(rtL, "👆 RETEST LONG\\nla baisse doit s'arreter ici\\n" + f_deux(rtL) + "\\nsi ca pousse : " + f_px(rtL2), #1b8f5a, #1b8f5a, label.style_label_upper_left)
    // 15 h 04 : « quand il envoie la pre-alerte, on voit le tracage, et quand elle est validee, elle vient retester ». Le plan du scenario, avec les
    // niveaux du tableau et de Telegram : gris en attente, vert et rouge une fois le retest confirme. Jamais une position ALIGN.
    if teO or scVif and scAs == 0 and scPres
        array<float> scTx = array.copy(scPx)
        // 21 h 38 : « la copie conforme du Gold ». Prix dans la zone : memes marques CONFIRME et ANNULE que le plan du moteur, sauf si lui-meme les trace.
        if scE > 1 and not scOk and scTr == 0
            array.push(scTx, scTv)
            array.push(scTx, scSL)
        for [i, v] in scTx
            if not na(v)      // 20 h 14 : « du moment qu'il donne l'entree a surveiller, il faut qu'il la pretrace », long comme short
                // 21 h 04 : « utilise le meme design, regarde le Gold, et fais pareil sur le BTC, le Gold et le dollar ». Memes mots, memes traits et memes
                // couleurs que le plan prevu de l'or : entree et TP en gris, SL en orange, a gauche, avec l'heure du message Telegram.
                color cP2 = i == 5 ? color.aqua : i == 6 ? color.orange : i == 1 ? #b8560b : color.gray
                array.push(niveauxLiq, line.new(bar_index - 50, v, bar_index + 30, v, color=cP2, width=i == 1 ? 3 : 1, style=line.style_dotted))
                array.push(milieux, label.new(bar_index - (i > 4 ? 15 : 50), v, i == 5 ? "✔ " + scMot + " CONFIRME\\nsi " + scCl : i == 6 ? "✖ " + scMot + " ANNULE avant entree\\nsi cloture 1 min au-dela de " + f_px(v) : array.get(scMots, i) + (i == 0 ? " " + scMot : "") + " prevu\\n" + f_px(v) + (i == 0 and scDit and not na(scBip) ? "\\n(Telegram " + str.format_time(scBip + 60000, "HH:mm", "Europe/Paris") + ")" : ""),
                     style=i % 5 == (scS == 1 ? 0 : 1) ? label.style_label_lower_right : label.style_label_upper_right, color=color.new(cP2, 20), textcolor=i > 4 ? color.black : color.white, size=size.small))
// REPLI PROBABLE, dessin seul. Adel, 1er janvier 2027, 19 h 34 : « dire que le marche va se retourner a 50 % et mettre le prix, sans prendre de position,
// juste le voir, sans toucher ce qu'il y a deja ». Poussee d'au moins un ATR 15 min avec 2 des RSI 1, 3 et 5 min en surcharge : milieu du mouvement.
// Mesure TradingView, 95 poussees (BTC et or) : 38 % touche 87 fois, 50 % touche 75 fois dans les 4 heures. Ensuite le mouvement repart 26 fois et
// casse 26 fois : le repli est probable, la reprise ne l'est pas. Aucune alerte, aucun message, aucune entree.
float rpH = ta.highest(90)
float rpL = ta.lowest(90)
int   rpA = ta.highestbars(90)
int   rpB = ta.lowestbars(90)
int   rpN = rpA > rpB ? 1 : -1
float rpE = rpN == 1 ? rpH : rpL
int   rpK = 0
for v in array.from(etat.rsi1, rsi3, rsi5)
    rpK += (v - 50) * rpN >= 20 ? 1 : 0
var int   rpS = 0
var float rpX = na      // l'extreme de la poussee
var float rpM = na      // son milieu
if barstate.isconfirmed
    // 20 h 53 : « une fois qu'il vient retester le short, tu me mets a quel endroit il peut revenir ; si je suis sur un long, jusqu'ou il peut redescendre ; sur
    // un short, jusqu'ou il peut remonter ». Donc aussi au contact d'un retest, et pendant toute position tant que le mouvement va dans son sens.
    // 21 h 38 : « il faut vraiment utiliser le RSI, la surcharge ». Au contact d'un retest (sommet ou creux de moins de 5 minutes) ou en position : 1 RSI sur 3 en surcharge ; sinon 2.
    if (rpK >= 2 or scE % 4 > 1 and rpN == -scS and scK > 0 and math.max(rpA, rpB) >= -5 or rpN == vSens and rpK > 0) and rpH - rpL >= atr15 or rpS == rpN and (rpE - rpX) * rpN > 0
        rpS := rpN
        rpX := rpE
        rpM := (rpH + rpL) / 2
    if (close - rpM) * rpS <= 0      // milieu atteint : fini
        rpS := 0
if barstate.islast and rpS != 0
    // 19 h 57 : « ne le mets pas en plein milieu, mets-le bien dans les bords, avec la ligne » ; 20 h 06 : « aligne-le aux autres ». Trait fin apres la
    // derniere bougie, etiquette dans la colonne des RETEST, de l'autre cote du trait. Derriere le RETEST, elle s'ecarte de sa hauteur : jamais dessus.
    float rpR = rpS == 1 ? rtL : rtS
    bool  rpD = voirRetest and (rpR - rpM) * rpS > 0
    float rpY = not rpD ? rpM : rpS == 1 ? math.min(rpM, rpR - 0.95 * atr15) : math.max(rpM, rpR + 0.95 * atr15)
    array.push(niveauxLiq, line.new(bar_index + 1, rpM, bar_index + 28, rpM, color=color.aqua, width=1, style=line.style_dotted))
    array.push(milieux, label.new(bar_index + 28, rpY, (rpS == 1 ? "↩ REPLI" : "↪ REBOND") + " 50 %\\n" + f_deux(rpM), style=(rpS == 1) == rpD ? label.style_label_upper_left : label.style_label_lower_left, color=color.new(color.blue, 30), textcolor=color.white, size=size.small))
// Alerte et Telegram : un scenario est annonce une fois (meme zone : 4 h ; deux zones : 20 min), puis sa suite. Jamais une entree.
int scAvant = nz(scE[1])
if teM != ""
    string tSc = teNom + ", " + teM + " — " + syminfo.ticker + "  " + f_deux(close) + "\\n" + (teS == 1 ? "🟩 " : "🟥 ") + f_avl(teS) + "\\n" + (teO ? nivTx : "")
         + (teO and not str.startswith(teM, "ENTREE") ? "🎯 TP " + str.tostring(teK + 1) + " vise : " + f_px(teE + (teK + 1) * teS * teR) + ", tant que le SL n'est pas touche.\\n" : "") + "👉 Aucun ordre reel, ALIGN n'est pas entre.\\n" + teBil
    alert(f_bip(tSc, f_jbase("PREPARATION") + f_jsens(teS) + f_jtexte(tSc)), alert.freq_once_per_bar_close)
if envoiScen and moteurActif and bonneUT and barstate.isconfirmed and (not teO or scInv) and teM == ""
    if scE <= 1 and scAvant > 1 or scE == 4
        scDit := false
    // Deux zones du meme cote : 20 min ; l'autre cote : tout de suite. scBipB porte le signe du sens annonce.
    // 15 h 33 a 15 h 35 : trois « ACHAT possible » en pleine chute. Les trois RSI en surcharge : ca pousse encore, on se tait.
    bool scNeuve = scK < 3 and (scE == 1 and math.abs(close - scP) <= scLoin and time - (scS == 1 ? scPreL : scPreS) >= 1200000 or scE == 2 and (scAvant % 5 < 2 or scP != scP[1])) and (time - nz(scBip) >= 1200000 or scP * scS * scBipB < 0) and (math.abs(scP * scS - nz(scBipB)) > 0.25 * atr15 or time - scBip >= 14400000)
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
        else if barstate.isconfirmed and envoiSuivi > 0 and (time_close - vHeure) % (envoiSuivi * 60000) < 60000
            int pour = note * vSens
            float gPts = (close - vEnt) * vSens
            string tCom = "🎙 EN DIRECT — " + syminfo.ticker + "  " + (vSens == 1 ? "ACHAT" : "VENTE") + "  " + f_deux(close)
                 + "\\n" + (gPts >= 0 ? "En gain de +" : "En perte de ") + f_px(gPts) + " pts depuis l'entree"
                 + "\\n" + scLu
                 + "\\n" + (pour >= 3 ? "Le mouvement continue dans ton sens." : pour <= -3 ? "Le marche va contre toi : respecte le stop." : gPts > 0 ? "Simple repli : garde ta position tant que le stop n'est pas touche." : "Le marche hesite.") + (f_surchauffe(vSens, rsi5, rsi15) ? " Surcharge 5 et 15 min : un repli est possible." : "")
                 + (na(cible) ? "" : "\\n🎯 Prochain TP " + str.tostring(tpN) + " : " + f_deux(cible)) + "\\nStop en place  " + f_deux(stopEff)
            alert(f_bip(tCom, f_jbase("PROGRESSION") + f_jscen(scenSuivi) + f_jsens(vSens) + f_jpos() + f_jtexte(tCom)), alert.freq_once_per_bar_close)
''', "apres"),
]
# (texte v64, texte affiche) : des libelles et des noms de variables ignorees, jamais un calcul.
# Le corps et l'ATR de la bougie 15 min terminee : une demande au lieu de deux, memes valeurs. TradingView en permet 40 ; le dollar prend la place.
LIBELLES = [
    # 18 h 51 : « depasser un certain niveau, il faut l'enlever » : zone touchee dont le prix est reparti d'un ATR 15 min, ou trait casse depuis une heure.
    ('        int   tS = cE > 0 ? cS : gOn ? gSens : nS != 0 ? nS : pS != 0 ? pS : procheA ? 1 : procheV ? -1 : 0', '        int   pP = (close - pC) * pS > atr15 or time - pCas > 3600000 ? 0 : pS\n        int   tS = cE > 0 ? cS : gOn ? gSens : nS != 0 ? nS : pP != 0 ? pP : procheA ? 1 : procheV ? -1 : 0'),
    ('        float tH = cE > 0 or gOn ? cH : nS != 0 ? nH : pS != 0 ? pH : tS == 1 ? a1Haut : v1Haut', '        float tH = cE > 0 or gOn ? cH : nS != 0 ? nH : pP != 0 ? pH : tS == 1 ? a1Haut : v1Haut'),
    ('        float tB = cE > 0 or gOn ? cB : nS != 0 ? nB : pS != 0 ? pB : tS == 1 ? a1Bas : v1Bas', '        float tB = cE > 0 or gOn ? cB : nS != 0 ? nB : pP != 0 ? pB : tS == 1 ? a1Bas : v1Bas'),
    ('        float tV = tS == 0 ? na : gOn ? gEnt : f_valide(tS, cE == 2 ? na : cE == 1 ? cC : nS == 0 and pS != 0 ? pC : tS == 1 ? cP : cQ, tB, tH)', '        float tV = tS == 0 ? na : gOn ? gEnt : f_valide(tS, cE == 2 ? na : cE == 1 ? cC : nS == 0 and pP != 0 ? pC : tS == 1 ? cP : cQ, tB, tH)'),
    ('            bool   casseP = libre and nS == 0 and pS != 0 and not na(pCas)', '            bool   casseP = libre and nS == 0 and pP != 0 and not na(pCas)'),
    # 18 h 29 : « il me met le long en rouge » : le SL prevu d'un LONG etait rouge. Un SL est orange partout, le rouge ne dit plus que SHORT.
    ("color cPr = i == 1 ? color.red : color.gray", "color cPr = i == 1 ? #b8560b : color.gray"),
    # Adel, 1er janvier 2027, 16 h 46 : « oui, vas-y », TP du moteur un quart d'ATR 15 min avant le bord de la zone, jamais sous 1 fois le risque :
    # le choix des zones et les entrees ne changent pas. Aucune position ouverte a l'installation ; DEBUT_MOTEUR avance, rien n'est rejoue.
    ("f_objectifs(float ent, float st, float sens, array<float> zb, array<float> zh) =>", "f_objectifs(float ent, float st, float sens, array<float> zb, array<float> zh, float m) =>"),
    ("    [a, b, na(o3) ? b + sens * r * 1.5 : o3]\n", "    float e = sens * math.min(m, (a - ent) * sens - 1.01 * r)\n    [a - e, b - e, (na(o3) ? b + sens * r * 1.5 : o3) - e]\n"),
    ("f_objectifs(pEnt, pStop, pSens, zb, zh)", "f_objectifs(pEnt, pStop, pSens, zb, zh, 0.25 * atr15)"),
    ("f_objectifs(ex, sl, float(sx), zb, zh)", "f_objectifs(ex, sl, float(sx), zb, zh, 0.25 * atr15)"),
    ("vObj2 := f_apres(vObj2, vSens, pas, zb, zh)", "vObj2 := f_apres(vObj2, vSens, pas, zb, zh) - vSens * 0.25 * atr15"),
    ("vObj3 := f_apres(vObj2, vSens, pas, zb, zh)", "vObj3 := f_apres(vObj2, vSens, pas, zb, zh) - vSens * 0.25 * atr15"),
    ("vObj3 := f_apres(vObj3, vSens, pas, zb, zh)", "vObj3 := f_apres(vObj3, vSens, pas, zb, zh) - vSens * 0.25 * atr15"),
    ('int DEBUT_MOTEUR = timestamp("Europe/Paris", 2026, 12, 28, 18, 45)', 'int DEBUT_MOTEUR = timestamp("Europe/Paris", 2027, 1, 1, 17, 0)'),
    # Entree TEST ouverte : les traits « annule » et « confirme » du plan en attente s'effacent, un seul plan a l'ecran.
    ('    if voirZones and solide and bonneUT and vSens == 0\n        bool  procheA', '    if voirZones and solide and bonneUT and vSens == 0 and not teO\n        bool  procheA'),
    # « Rejouer les derniers jours » rejoue aussi les entrees TEST, sur toute la duree choisie.
    ("barstate.islast or time > last_bar_time - 86400000) ?", "barstate.islast or time > last_bar_time - joursMesure * 86400000) ?"),
    ("if not na(pr) and nz(d240) != -cote and pd <= arrPortee", "if not teO and not (scCote == -cote and math.abs(close - scNiv) < math.abs(close - (cote == 1 ? ph : pb))) and not na(pr) and nz(d240) != -cote and pd <= arrPortee and (close - (cote == 1 ? ph : pb)) * cote <= atr15 and (close - array.get(zs, pr)) * cote > 0"),      # 22 h 28 : LONG prevu a 48026, SL 47976, prix 47880 : SL deja franchi, plan retire
    # 15 h 27 : « pas logique de mettre le SL au-dela du long annule » : l'annulation vaut AVANT l'entree, le SL apres. Le texte le dit.
    ('" ANNULE\\nclot. 1 min "', '" ANNULE avant entree\\nsi clot. 1 min "'),
    # L'en-tete du JSON, calcule une fois par bougie : TradingView recopie chaque fonction a chaque appel. Meme texte envoye.
    ('f_jbase(string evenement) => "{\\"source\\":\\"ALIGN_TABLEAU\\",\\"moteur\\":\\"" + VERSION_MOTEUR + "\\",\\"event\\":\\"" + evenement\n     + "\\",\\"tickerid\\":\\"" + syminfo.tickerid + "\\",\\"interval\\":\\"" + timeframe.period\n     + "\\",\\"bar_time\\":\\"" + str.tostring(time) + "\\""\n     + ",\\"jour\\":" + str.tostring(nz(dD), "#") + ",\\"h1\\":" + str.tostring(nz(h1Bip), "#") + (na(atrBip) ? "" : ",\\"atr15\\":" + str.tostring(atrBip, "#.#####"))\n',
     'string jFixe = "\\",\\"tickerid\\":\\"" + syminfo.tickerid + "\\",\\"interval\\":\\"" + timeframe.period\n     + "\\",\\"bar_time\\":\\"" + str.tostring(time) + "\\""\n     + ",\\"jour\\":" + str.tostring(nz(dD), "#") + ",\\"h1\\":" + str.tostring(nz(h1Bip), "#") + (na(atrBip) ? "" : ",\\"atr15\\":" + str.tostring(atrBip, "#.#####"))\nf_jbase(string evenement) => "{\\"source\\":\\"ALIGN_TABLEAU\\",\\"moteur\\":\\"" + VERSION_MOTEUR + "\\",\\"event\\":\\"" + evenement + jFixe\n'),
    ('nz(d240) == s ? " (dans le sens de la 4h)" : "")\n', 'nz(d240) == s ? " (dans le sens de la 4h)" : "") + dol\n'),
    ('    corps15 = request.security(syminfo.tickerid, "15", math.sign(close - open)[1], lookahead=barmerge.lookahead_on)\n',
     '    [corps15, atr15] = request.security(syminfo.tickerid, "15", [math.sign(close - open)[1], ta.atr(14)[1]], lookahead=barmerge.lookahead_on)\n'),
    ('f_closes())\n    atr15        = request.security(syminfo.tickerid, "15",  ta.atr(14)[1], lookahead=barmerge.lookahead_on)\n', 'f_closes())\n'),
    ('        string motT = tS == 1 ? "LONG" : "SHORT"\n', '        string motT = tS == 1 ? "LONG" : "SHORT"\n        scTr := tS\n'),
    ('        if not na(tV)\n            // Adel, 11 h 13', '        scTm := cE > 0 ? tV : na      // seulement si le moteur suit vraiment cette zone : 23 h 47, trait 47792 d\'une zone annulee\n        if not na(tV)\n            // Adel, 11 h 13'),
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


def sans_test(s):
    """Adel, 1er janvier 2027, 17 h 37 : « que tu me laisses mon visuel a moi, comme c'etait avant ». Les entrees TEST vivent dans ALIGN ESSAIS :
    ses trois tableaux n'en portent plus rien, ni reglage, ni calcul, ni dessin, ni message."""
    def r(a, b="", n=1):
        nonlocal s
        k = len(re.findall(a, s))
        assert k == n, (k, a)
        s = re.sub(a, lambda m: b, s)
    r(r"(?m)^(?:envoiTest|debutTest) +=.*\n", n=2)
    r(r"(?m)^// Entree TEST en cours.*\n")
    r(r"(?m)^var (?:bool|int|float|string) +te[A-Z] .*\n", n=12)
    i = s.index("// ═══ ENTREES TEST ═══")
    s = s[:i] + s[s.index("string scMot = ", i):]
    r(r"array<float> scPs = ", "array<float> scPx = ")
    r(r"(?m)^array<float> scPx = teO .*\n")
    r(r'in teM == "" \? scPs : scPx', "in scPx")
    r(r"(?m)^f_nom\(int i\) => .*\n")
    r(r"(?m)^bool scInv = .*\n")
    r(r"teO and not scInv \? \"[^\"]*\" : ")
    r(r' \+ "\\n" \+ teBil')
    r(r'teO \? teNom \+ " ouvert" \+ \(scInv \? [^:]*: ""\) : ')
    r(r' \+ \(scInv \? "\\n→ " \+ f_px\(scP\) : ""\)')
    r(r'(?m)^if teM != ""\n(?:    .*\n| {5,}.*\n)+')
    r(r' and \(not teO or scInv\) and teM == ""')
    r(r"scVu = teO \? teS : ", "scVu = ")
    s = re.sub(r"(?<![\w])teO or ", "", s)
    s = re.sub(r"(?<![\w])not teO and ", "", s)
    r(r" and not teO\n", "\n")
    reste = re.findall(r"\bte[A-Z]\w*|\bscInv\b|🧪", s)
    assert not reste, reste
    return s


# ═══ LA STRATEGIE BREAKER BLOCK, dans le moteur unique de BTC et GOLD ═══
# Adel, 1er janvier 2027, 20 h 25 : « vas-y, fais-le, un seul moteur », en reponse a « veux-tu que j'ajoute cette strategie a ton indicateur sur BTC et
# GOLD ? ». Le dollar reste une information. TP, stop suiveur, commentateur et bilan sont ceux du moteur ; aucun ordre chez un courtier.
BREAKER_TYPE = '''// BREAKER BLOCK 15 min, dans le moteur unique. Adel, 1er janvier 2027, 17 h 49 : « la cassure, le MSS, et par la suite un retest de notre zone [...] avec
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
'''
BREAKER = '''    var array<Bloc>  bks = array.new<Bloc>()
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
    string bkN = ""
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
                        z.t := 0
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
            // Adel, 1er janvier 2027, 22 h 51 : « order block, support : pre-alerte, puis il valide l'entree ». Order block 15 min intact : meme retest, dans SON sens,
            // si 3 et 5 min ne sont pas contre ; une seule fois. Rejeu approche, SL 50 / 5 points, frais compris : BTC 11 jours 26 trades, 8 gagnants, +964 a +1 380 ;
            // or 22 trades, 8 gagnants, +29 a +51. Positif par moitie, long et short ; mieux que 81 a 98 % des memes trades decales. Regle choisie parmi 8.
            bool  ob = z.c == 0
            int   s = ob ? z.s : -z.s
            float n = ob ? z.l : z.p
            float e = s == 1 ? low : high
            float w = (close - n) * s
            bool fini = bN - math.max(z.j, z.c) > (ob ? 192 : 96) or not ob and z.m and (close - z.l) * s < -0.1 * atr15
            if ob and (close - z.p) * s < 0
                z.t := -2
            if (ob ? z.t > -2 : z.m) and not fini
                if not ob and s == 1 and na(bAh)
                    bAb := z.l
                    bAh := z.p
                if not ob and s == -1 and na(bVh)
                    bVb := z.p
                    bVh := z.l
                if z.t == 0
                    z.t := w > 0.5 * atr15 ? -1 : 0
                else if z.t == -1
                    z.t := (e - n) * s <= 0 ? bar_index : -1
                else
                    bool pris = w > 0 and (close - open) * s > 0
                    if pris and bon == s and (ob ? d3 != -s and d5 != -s : (s == 1 ? suB : suH) >= z.t - 5)
                        bkS := s
                        bkN := (ob ? "order block" : "breaker block") + " 15 min " + f_px(z.p) + " / " + f_px(z.l)
                    pris := pris or bar_index - z.t > 30
                    fini := pris and not ob
                    z.t := pris ? -2 : z.t
            if fini
                array.remove(bks, y)
    bool parBk = moteurActif and bkS != 0 and libre and (estBtc or d240 != -bkS)
    if parBk
        ouvrir := true
        gSens := 0
        annule := ""
        pSens := float(bkS)
        pEnt  := close
        pStop := close - bkS * math.min(estOr ? 5 : 50, 0.5 * atr15)      // le SL de la pre-alerte : 50 points sur le BTC, 5 sur l'or
        [k1, k2, k3] = f_objectifs(pEnt, pStop, pSens, zb, zh, atr15 / 4)      // la meme avance que les autres entrees
        // Zone suivante a plus de 6 ATR 15 min : hors de portee (51229 au-dessus de 49260). TP a 50, 75 et 100 % du chemin vers la derniere atteignable, trois fois le SL au moins.
        pObj1 := k1
        pObj2 := k2
        pObj3 := k3
        if math.abs(k3 - pEnt) > 6 * atr15
            float kD = math.abs(k2 - pEnt) <= 6 * atr15 ? k2 : math.abs(k1 - pEnt) <= 6 * atr15 ? k1 : pEnt
            kD := bkS * math.max(math.abs(kD - pEnt), 3 * math.abs(pEnt - pStop))
            pObj1 := pEnt + kD / 2
            pObj2 := pEnt + kD * 0.75
            pObj3 := pEnt + kD
'''
# 22 h 18 : plan LONG a 48026 avec un SL a 47271, 755 points. « Aucune position avec des aussi grands SL » (21 h 21). L'or garde ses SL de zone : 15 points
# environ, et le robot refuse les entrees de zone a moins d'un ATR.
SL_BTC = """    if ouvrir and estBtc
        pStop := pEnt - pSens * math.min(math.abs(pEnt - pStop), 50, 0.5 * atr15)
"""
CHAMPS = """    int d3 = 0
    float rsi3 = na
    float rt3 = na
    int bg3 = 0
    bool bk = false
    float bAb = na
    float bAh = na
    float bVb = na
    float bVh = na
    string bkN = ""
"""
BON = """    // Adel, 23 h 20 : « que le point d'entree se valide jamais au-dessus des bougies pour un long, jamais en dessous pour un short », MACD qui confirme.
    // LONG : MACD 1 min qui remonte ET prix dans la moitie basse des 30 dernieres minutes ; SHORT : l'inverse. Rejeu approche des retests, frais compris :
    // BTC 42 trades +428 sans, 32 trades +603 avec ; or 30 trades +19 sans, 21 trades +11 avec. Exiger la surcharge RSI partout fait perdre (BTC -160).
    [_, _, mcd] = ta.macd(close, 12, 26, 9)
    float mil = math.avg(ta.highest(30), ta.lowest(30))
    int bon = mcd > mcd[1] and close <= mil ? 1 : mcd < mcd[1] and close >= mil ? -1 : 0
"""
LIBRE = "vSens == 0 and not reel and not ferme and (time >= DEBUT_MOTEUR or (joursMesure > 0 and time > last_bar_time - joursMesure * 86400000))"


def avec_strategie(s):
    for a, b in (
        ("f_moteur() =>\n", BREAKER_TYPE + "f_moteur() =>\n" + BON),
        ("    if ouvrir\n        vSens := int(pSens)\n", BREAKER + SL_BTC + "    if ouvrir\n        vSens := int(pSens)\n"),
        # 22 h 42 : LONG valide a 22 h 36 (47997) alors que 3, 5, 15 min et 1 h baissaient ; le tableau disait « il manque 3 et 5 min LONG ». Meme condition dans le
        # moteur : il attend, sans perdre la zone, que 3 et 5 min ne soient plus contre. Le breaker block a deja sa propre confirmation.
        ("            if cE == 2 and (cBloc or", "            if cE == 2 and d3 != -cS and d5 != -cS and bon == cS and (cBloc or"),
        ("                    if mN >= 2 and rsiOk and", "                    if mN >= 2 and rsiOk and d3 != -zs and d5 != -zs and bon == zs and"),
        ("            array.push(prS, sl)\n", "            array.push(prS, estBtc ? ex - sx * math.min(math.abs(ex - sl), 50, 0.5 * atr15) : sl)\n"),
        (f"    bool pret = moteurActif and {LIBRE} and", f"    bool libre = {LIBRE}\n    bool pret = moteurActif and libre and"),
        ("    float rtVH\n", "    float rtVH\n" + CHAMPS),
        # Le RSI 3 min entre dans le moteur : la demande est deplacee, pas ajoutee (limite 40).
        ('[d3brut, rsi3, rt3, bg3] = request.security(syminfo.tickerid, "3", f_dir())      // affichage seulement\n', "int d3brut = etat.d3\nfloat rsi3 = etat.rsi3\n"),
        ("nz(d3brut), rsi3, rt3, nz(bg3))", "nz(d3brut), rsi3, etat.rt3, etat.bg3)"),
        ("    [d5,   rsi5, rt5, bg5]   = request", '    [d3, rsi3, rt3, bg3] = request.security(syminfo.tickerid, "3", f_dir())\n    [d5,   rsi5, rt5, bg5]   = request'),
        ("raB, raH, rvB, rvH) : na", "raB, raH, rvB, rvH, int(d3), rsi3, rt3, int(bg3), parBk, bAb, bAh, bVb, bVh, bkN) : na"),
        ('(accordStrict ? ", le prix a touche l\'entree annoncee"', '(etat.bk ? ", au prix du marche" : accordStrict ? ", le prix a touche l\'entree annoncee"'),
        # Adel, 23 h 13 : « qu'il justifie pourquoi il donne un point d'entree. Est-ce qu'il y a un order block ou un support ? » Zone, 3 et 5 min, RSI : ceux du moteur.
        ('         + "\\n" + f_grosses(aSens)\n         + "\\n" + verdict', '         + "\\n🔎 Pourquoi : " + (etat.bk ? etat.bkN : (aSens == 1 ? "support " : "resistance ") + f_de(planBas, planHaut)) + " touche, confirme en 1 min"'
         ' + "\\n🧭 3m " + f_fleche(d3brut) + "  " + ligneSens + "\\n" + rsiX\n         + "\\n" + f_grosses(aSens)\n         + "\\n" + verdict'),
        ('"\\nRSI  5 min " + str.tostring(rsi5, "#") + ", 15 min " + str.tostring(rsi15, "#")', '"\\n" + rsiX'),
        ("// Sens de chaque duree, repris dans le texte des pre-alertes Telegram.\n", 'string rsiX = "RSI  5 min " + str.tostring(rsi5, "#") + ", 15 min " + str.tostring(rsi15, "#")\n// Sens de chaque duree, repris dans le texte des pre-alertes Telegram.\n'),
        # Le robot n'accepte sur l'or un SL de moins d'un ATR 15 min que pour un order block declare (0,10 a 0,75 ATR) : 4 entrees sur 8 auraient ete refusees.
        ('f_jsens(aSens)\n         + f_jp("entry", aEnt)', 'f_jsens(aSens) + (etat.bk ? ",\\"ob\\":true" : "")\n         + f_jp("entry", aEnt)'),
        # En attente de son retest, le breaker block est un niveau de retest comme les autres : pre-alerte, trace, tableau.
        ("ob4AH, etat.rtAH)", "ob4AH, etat.rtAH, etat.bAh)"), ("ob4AB, etat.rtAB)", "ob4AB, etat.rtAB, etat.bAb)"),
        ("ob4VH, etat.rtVH)", "ob4VH, etat.rtVH, etat.bVh)"), ("ob4VB, etat.rtVB)", "ob4VB, etat.rtVB, etat.bVb)"),
        ('s == 1 ? "resistance cassee" : "support casse")\n', 's == 1 ? "resistance cassee" : "support casse", "breaker block 15 min")\n'),
        ("        bool e = x > 3\n", "        bool e = x > 4\n"), ("array.get(zr, math.max(x - 4, 0))", "array.get(zr, math.max(x - 5, 0))"), ("array.get(zt, x - 4)", "array.get(zt, x - 5)"),
        # Regle d'entree ajoutee : DEBUT_MOTEUR avance, aucune position ancienne n'est rejouee ni annoncee.
        ('DEBUT_MOTEUR = timestamp("Europe/Paris", 2027, 1, 1, 17, 0)', 'DEBUT_MOTEUR = timestamp("Europe/Paris", 2027, 1, 2, 1, 0)'),
    ):
        s = remplacer(s, a, b)
    return s


VT_FACE = """    table.cell(t, 3, r + DECAL, top, text_color=color.new(color.yellow, 20), text_size=tx, text_halign=text.align_right)
    table.merge_cells(t, 3, r + DECAL, %s, r + DECAL)
"""


def avec_vt(s, marche):
    """Adel, 23 h 20 : VT Markets a la suite de TopStep, meme presentation, BTC et or.

    VT Markets n'est pas cote sur TradingView. Mesure le 1er janvier sur vtmarkets.com : BTC 47 a 59 points au-dessus de CRYPTO:BTCUSD, comme
    BINANCE:BTCUSDT ; or 3576,84 pour 3576,95 ici : meme prix. Ecart lu a chaque bougie, jamais fige. Affichage seulement : aucune entree n'en depend.
Rien dans les messages : reponse d'Adel du 2 janvier, 0 h 15, « oui, sans VT Markets » (liste noire de l'AMF)."""
    ecart = "0.0" if marche == "GOLD" else 'request.security("BINANCE:BTCUSDT", "1", close, ignore_invalid_symbol=true) - close'
    for a, b in (
        ("f_face(int r, string a, string b, string top) =>\n", "float vtE = " + ecart + "\nf_face(int r, string a, string b, string top) =>\n"
         "    float v = str.tonumber(str.match(b, \"[0-9]+[.][0-9]+\")) + vtE\n"
         "    table.cell(t, 5, r + DECAL, r == 1 ? \"VT Markets\" : f_px(v), text_color=color.new(color.aqua, 20), text_size=tx, text_halign=text.align_right)\n"),
        (VT_FACE % 5, VT_FACE % 4),
        ("DECAL, f_top(np))\n", "DECAL, f_top(np))\n                            table.cell_set_text(t, 5, i + 3 + DECAL, f_px(np + vtE))\n"),      # le plan prevu aussi
        ("DECAL, f_top(v))\n", "DECAL, f_top(v))\n                table.cell_set_text(t, 5, i + 3 + DECAL, f_px(v + vtE))\n"),
    ):
        s = remplacer(s, a, b)
    # 1er et 2 janvier : « que le point d'entree soit jamais au-dessus des bougies pour un long, jamais en dessous pour un short ». Prix deja entre dans la zone de plus
    # d'un dixieme d'ATR 15 min : son bord n'est plus une entree (or : SHORT 3565 pour un prix a 3577). Le plan affiche devient celui du retest, du bon cote.
    s = remplacer(s, "(close - array.get(zs, pr)) * cote > 0 and", "(close - (cote == 1 ? ph : pb)) * cote >= -0.1 * atr15 and (close - array.get(zs, pr)) * cote > 0 and")
    # Meme regle pour le message « zone touchee » : prix deja passe au travers du bord, c'est le message du retest qui donne l'entree.
    s = remplacer(s, "\nif pTouchee\n    int prT = f_rangZone(pB, pH)\n", "\nif pTouchee and (close - (pS == 1 ? pH : pB)) * pS >= -0.25 * atr15\n    int prT = f_rangZone(pB, pH)\n")
    # 2 janvier, 0 h 08 : « short annule, est-ce qu'il est au bon endroit ? ». Le trait dit ou le plan s'annule ; une fois ce trait franchi, il n'a plus rien a dire.
    s = remplacer(s, "        if tS != 0 and not na(tN)", "        if tS != 0 and (close - tN) * tS >= 0")
    # 2 janvier, 0 h 08 : « reviens a la ligne. J'ai le point d'entree, TopStep, reviens a la ligne, VT Markets ; TradingView c'est pas la peine, j'ai le graphique ».
    s = remplacer(s, "f_deux(float v) =>", 'f_trio(float v) => f_px(v) + (aTop ? "\\nTopStep " + f_prixTop(v) : "") + "\\nVT Markets " + f_px(v + vtE)\nf_deux(float v) =>')
    for a, b in (("ici\\n\" + f_deux(rtS)", "ici\\n\" + f_trio(rtS)"), ("ici\\n\" + f_deux(rtL)", "ici\\n\" + f_trio(rtL)"), ("50 %\\n\" + f_deux(rpM)", "50 %\\n\" + f_trio(rpM)"),
                 ('(i == 0 ? " " + sensPr : "") + " prevu\\n" + f_px(np)', '(i == 0 ? " " + sensPr : "") + " prevu\\n" + (i == 0 ? f_trio(np) : f_px(np))'),
                 ('(i == 0 ? " " + scMot : "") + " prevu\\n" + f_px(v)', '(i == 0 ? " " + scMot : "") + " prevu\\n" + (i == 0 ? f_trio(v) : f_px(v))')):
        s = remplacer(s, a, b)
    if marche == "GOLD":      # VT Markets cote l'or au comptant comme ce graphique (3576,84 pour 3576,95) : meme nombre, sans calcul
        s = remplacer(s, "float vtE = 0.0\n", "")
        s = remplacer(s, 'float v = str.tonumber(str.match(b, "[0-9]+[.][0-9]+")) + vtE\n', 'string v = str.match(b, "[0-9]+[.][0-9]+")\n')
        s = remplacer(s, '"VT Markets" : f_px(v)', '"VT Markets" : v == "" ? "—" : v')
        s = s.replace("f_px(np + vtE)", "f_px(np)").replace("f_px(v + vtE)", "f_px(v)")
    # 40 cotations au plus, et la place manque : deux lectures de la meme unite, memes options, deviennent une seule (1 h puis 15 min). Memes valeurs.
    s = remplacer(s, "f_moteur() =>\n", "f_lus() =>\n    [a, b, c, d] = f_ob()\n    [e, f, g, h, i] = f_vrais(false)\n    [a, b, c, d, e, f, g, h, i]\nf_moteur() =>\n")
    for ut, ob, vr in (("60", "vH60]    ", "60"), ("15", "vH15]", "15")):
        for l in s.split("\n"):
            if l.startswith(f"    [aB{ut}, ") and "f_ob()" in l:
                s = remplacer(s, l + "\n", l.replace(ob, f"vH{ut}, vh{ut}, vl{ut}, va{ut}, okH{ut}, okL{ut}]").replace("f_ob()", "f_lus()") + "\n")
            if l.startswith(f"    [vh{ut}, ") and "f_vrais(false)" in l:
                s = remplacer(s, l + "\n", "")
    return s


def avec_accord(s, marche):
    """2 janvier 2027, 0 h 45 et 1 h 03 : « on recoit les pre-alertes, pourquoi on n'arrive pas a avoir les confirmations ? ». La pre-alerte suivait le niveau de retest le plus
    proche, le moteur attendait SON bloc 15 min : deux niveaux. 0 h 42 a 0 h 50 : pre-alerte 47288.80, touchee, « confirmee », jamais d'entree. Accord d'Adel a 1 h 09 :
    le meme niveau pour les deux, ce que le moteur attend encore, et « confirme » seulement quand il entre. La regle d'entree ne change pas : DEBUT_MOTEUR n'avance pas."""
    for a, b in (
        # Le moteur dit ou il attend (bloc le plus proche de chaque cote ; genre -1 order block, -2 breaker block), pourquoi un bloc touche n'a pas donne d'entree, et le sens
        # de sa MACD 1 min. Il ne relit rien de tout cela. Les quatre champs du breaker block servent aux deux genres de blocs.
        ("    var array<Bloc>  bks = array.new<Bloc>()\n", "    var array<Bloc>  bks = array.new<Bloc>()\n    var int moL = 0\n    var int moS = 0\n    int moR = 0\n"),
        ("    float bAb = na      // le breaker block le plus recent de chaque cote, en attente de son retest\n    float bAh = na\n    float bVb = na\n    float bVh = na\n",
         "    var float bAb = na      // de chaque cote, le bloc le plus proche dont le moteur attend le retest\n    var float bAh = na\n    var float bVb = na\n    var float bVh = na\n"),
        ("                if not ob and s == 1 and na(bAh)\n                    bAb := z.l\n                    bAh := z.p\n                if not ob and s == -1 and na(bVh)\n"
         "                    bVb := z.p\n                    bVh := z.l\n", ""),
        ("    if barstate.isconfirmed\n        suH := ", "    if barstate.isconfirmed\n        bAh := na\n        bVb := na\n        suH := "),
        ("                    pris := pris or bar_index - z.t > 30\n", "                    if (pris or bar_index - z.t > 30) and bkS == 0\n"
         "                        moR := s * (not pris ? 4 : (mcd - mcd[1]) * s <= 0 ? 1 : bon != s ? 2 : ob ? 3 : 5)\n                    pris := pris or bar_index - z.t > 30\n"),
        ("            if fini\n                array.remove(bks, y)\n", "            if z.t == -1 and not fini and (ob or z.m)" + (" and d240 != -s" if marche == "GOLD" else "") + "\n"
         "                if s == 1 and n > nz(bAh)\n                    bAh := n\n                    bAb := ob ? z.p : z.l\n                    moL := ob ? -1 : -2\n"
         "                if s == -1 and n < nz(bVb, 1e10)\n                    bVb := n\n                    bVh := ob ? z.p : z.l\n                    moS := ob ? -1 : -2\n"
         "            if fini\n                array.remove(bks, y)\n"),
        ('    string bkN = ""\n\n', '    string bkN = ""\n    int moL = 0\n    int moS = 0\n    int moR = 0\n    int mcS = 0\n\n'),
        ("bVb, bVh, bkN) : na", "bVb, bVh, bkN, moL, moS, moR, int(math.sign(mcd - mcd[1]))) : na"),
        ('"support casse", "breaker block 15 min")', '"support casse", "bloc 15 min")'),
        # Un ATR 15 min avant le niveau : 9 minutes d'avance au milieu des 84 contacts rejoues (1,75 ATR : trop tot ; 0,5 ATR : 2 minutes).
        ("float scLoin = 1.75 * atr15      // plan et pre-alerte : 192 points le 1er janvier (27 decembre : « 150 a 200 points avant la zone »)\n", "float scLoin = atr15      // plan et pre-alerte : 9 minutes avant le contact, au milieu\n"),
        ("// Le declencheur est AU niveau, jamais plus loin", """// Le bloc du moteur, s'il est a moins de 1,5 ATR 15 min, devient LE retest : trace, tableau et pre-alerte donnent le prix ou ALIGN peut entrer. Unite negative : c'est lui.
if math.min(low, low[1]) > etat.bAh and close - etat.bAh <= 1.5 * atr15
    rtL2 := rtL < etat.bAh - avance ? rtL : etat.bAb
    rlB := etat.bAb
    rlH := etat.bAh
    rlN := "bloc 15 min"
    rlU := etat.moL
    rtL := etat.bAh
if math.max(high, high[1]) < etat.bVb and etat.bVb - close <= 1.5 * atr15
    rtS2 := rtS > etat.bVb + avance ? rtS : etat.bVh
    rsB := etat.bVb
    rsH := etat.bVh
    rsN := "bloc 15 min"
    rsU := etat.moS
    rtS := etat.bVb
var int    scW  = 0      // pourquoi le moteur n'est pas entre
var string scZ  = ""      // mesures au contact
float volX = volume / ta.sma(volume, 50)[1]
// Le declencheur est AU niveau, jamais plus loin"""),
        ("high >= rtS[1] - 0.05 * atr15 and", "high >= rtS[1] - (rsU[1] < 0 ? 0 : 0.05 * atr15) and"),
        ("low <= rtL[1] + 0.05 * atr15 and", "low <= rtL[1] + (rlU[1] < 0 ? 0 : 0.05 * atr15) and"),
        ("            scOk := scOk or (close - f_tr()) * scS > 0", "            scOk := scOk or scU >= 0 and (close - f_tr()) * scS > 0"),
        ("            if (close - scP) * scS < -slMax or not scOk and note", "            scW := scU < 0 and etat.moR * scS > 0 ? math.abs(etat.moR) : 0\n            if scW > 0 or (close - scP) * scS < -slMax or not scOk and note"),
        ("            int a = math.abs(tch)\n            scS := tch != 0 ? tch : mvV", "            int a = math.abs(tch)\n"
         "            int mo = (rlU < 0 and close - rtL <= scLoin ? 1 : 0) - (rsU < 0 and rtS - close <= scLoin ? 1 : 0)\n            scS := tch != 0 ? tch : mo != 0 ? mo : mvV"),
        ("        scK := math.max(scK, nK)\n", "        scK := math.max(scK, nK)\n        if scT == time\n"
         '            scZ := scE != 2 ? "" : "🧭 Au contact : surcharge 1, 3, 5 min " + str.tostring(nK) + " sur 3, MACD 1 min " + f_fleche(etat.mcS) + ", volume x" + str.tostring(volX, "#.#") + "\\n"\n'),
        # Un seul plan a la fois : le bloc du moteur tout proche passe avant le plan de la zone, meme du meme cote.
        ("<= scLoin ? scS : 0\n", "<= scLoin ? (scU < 0 ? 2 * scS : scS) : 0\n"),
        ("not (scCote == -cote and", "not ((scCote == -cote or math.abs(scCote) > 1) and"),
        ("float scTv = f_tr()\nif scTr == scS\n", "float scTv = scU < 0 ? scP : f_tr()\nif scTr == scS and scU >= 0\n"),
        # Ce qui manque au moteur, et rien d'autre.
        ('"⏳ Il manque : " + (scOk ? "" : "declencheur, ") + (d3brut == scS and d5 == scS ? "" :', '"⏳ Il manque : " + (scU < 0 ? (scE == 1 ? "contact, " : "") + (etat.mcS == scS ? "" : "MACD 1 min, ") : scOk ? "" : "declencheur, ")\n'
         '     + (scU == -2 ? (scK > 0 ? "" : "surcharge RSI, ") : (scU < 0 ? d3brut != -scS and d5 != -scS : d3brut == scS and d5 == scS) ? "" :'),
        ("(scU == 0 or f_zoneEntree(scU, scS) ?", "(scZe ?"), ("string scMq = ", "bool scZe = scU <= 0 or f_zoneEntree(scU, scS)\nstring scMq = "),
        ('"70 ou plus, ")) + "signal du moteur"\n', '"70 ou plus, ")) + (scU < 0 ? scCl : "signal du moteur")\n'),
        ('scE == 5 ? "Zone cassee', 'scW > 0 and scE == 5 ? "ALIGN n\'entre pas : " + array.get(array.from("MACD 1 min contre", "prix deja trop loin du niveau", "3 ou 5 min contre", "aucune confirmation en 30 min", "aucune surcharge RSI"), scW - 1) + ". Zone suivante attendue."\n     : scE == 5 ? "Zone cassee'),
        # « retest FAIBLE / BON » retire : sur les 83 contacts des blocs du moteur, la surcharge au contact ne separe rien (42, 41 et 38 % tiennent). Les valeurs, sans verdict.
        ('string scForce = scE < 2 or scE > 3 ? "" : "\\n⚡ Surcharge 1, 3, 5 min : " + str.tostring(scK) + " sur 3, retest " + array.get(array.from("FAIBLE", "BON", "BON", "RISQUE, ca pousse encore"), scK)\n', ""),
        (' + " en bas" + scForce + scDol\n', ' + " en bas" + scDol\n'), ('"ACTION : " + scAction + "\\n" + scNivx', '"ACTION : " + scAction + "\\n" + scZ + scNivx'),
        ('"\\n" + scNivx + scLu\n', '"\\n" + scZ + scNivx + scLu\n'),
        # Telegram : pre-alerte seulement la ou le moteur peut entrer ; « confirme » n'est plus un message, c'est l'entree elle-meme.
        ("    bool scNeuve = scK < 3 and (", "    bool scNeuve = (scU < 0 or scU > 0 and scZe and d240 != -scS) and scK < 3 and ("),
        (' : scVif and scOk and not scOk[1] ? "✅ RETEST CONFIRME, "', ""),
        # 11 h 16, 2 janvier : 47061.19, annonce a 6 h 54, touche sans un mot. Une annulation efface scBip ; « time - na » vaut faux : le meme niveau n'etait plus jamais annonce.
        # L'heure de la derniere pre-alerte du meme cote ne s'efface pas. Un bloc du moteur ne se touche qu'une fois : son contact est toujours dit.
        ("and (time - nz(scBip) >= 1200000 or scP * scS * scBipB < 0) and (math.abs(scP * scS - nz(scBipB)) > 0.25 * atr15 or time - scBip >= 14400000)",
         "and (scE == 2 and scU < 0 or (time - nz(scBip) >= 1200000 or scP * scS * scBipB < 0) and (math.abs(scP * scS - nz(scBipB)) > 0.25 * atr15 or time - nz(scS == 1 ? scPreL : scPreS) >= 14400000))"),
        # 6 h 02 et 7 h 19, 2 janvier : « RETEST EN COURS, LONG » sur une zone repere, parce qu'un SHORT avait ete annonce. La suite ne suit que le niveau annonce, ou un bloc du moteur.
        ('string scSuite = not scDit ? "" :', 'string scSuite = not scDit or scU >= 0 and math.abs(scP * scS - nz(scBipB)) > 0.25 * atr15 ? "" :'),
    ):
        s = remplacer(s, a, b)
    return s


def en_boucle(s):
    # Les sept lignes TradingView / TopStep / VT Markets passent dans une boucle : memes textes, memes cellules, sept fois moins de code compile (l'or depassait).
    i = s.index('    f_face(1, "", "TradingView", titreTop)\n')
    j = s.index("\n    f_ligne(8, ", i) + 1
    l = [x.strip() for x in s[i:j].split("\n") if "f_face(" in x]
    args = []
    for x in l:      # f_face(rang, nom, tv, top) : decoupe aux virgules de premier niveau
        x, prof, bouts, txt = x[x.index("(") + 1:-1], 0, [""], False
        for c in x:
            txt ^= c == '"'
            prof += 0 if txt else (c in "([") - (c in ")]")
            if c == "," and not prof and not txt:
                bouts.append("")
            else:
                bouts[-1] += c
        args.append([b.strip() for b in bouts])
    assert [a[0] for a in args] == list("1234567"), args
    s = s[:i] + "".join(f"    array<string> {nom} = array.from({', '.join(a[k] for a in args)})\n" for nom, k in (("fN", 1), ("fV", 2), ("fT", 3))) + (
        "    for i = 0 to 3 + nbObj\n        f_face(i + 1, array.get(fN, i), array.get(fV, i), array.get(fT, i))\n") + s[j:]
    return s


def sans_mort(s):
    """Calculs dont plus personne ne lit le resultat (zone d'origine de l'ancien moteur, pivots de la semaine sur l'or). Retires seulement si c'est bien le cas."""
    for motif in (r" +\[orB0, orH0\] = .*\n", r" +\[solBas0, solHaut0\] = .*\n", r" +bc = array\.get\(c5, k\)\n", r" +bo = array\.get\(o5, k\)\n", r" +\[pW, jW\] +=.*\n"):
        m = re.search("(?m)^" + motif, s)
        noms = re.findall(r"\w+", m.group(0).split("=")[0])
        if all(len(re.findall(rf"\b{x}\b", nu(s))) == 1 for x in noms):
            s = s[:m.start()] + s[m.end():]
    if len(re.findall(r"\bf_zoneOrigine\(", nu(s))) == 1:
        s = re.sub(r"(?m)^f_zoneOrigine\(.*\n(?:    .*\n)+", "", s)
    return s


def sans_mesure(s):
    """Outil « 5 · Mesure sur l'historique » (eteint, pour mes essais) : retire des trois tableaux avec l'accord d'Adel du 2 janvier, 0 h 15. Rien d'autre ne change :
    a zero, sa condition « joursMesure > 0 » etait toujours fausse."""
    if "joursMesure" not in s:
        return s
    s = re.sub(r"(?m)^gQ = .*\n|^joursMesure = input.*\n", "", s)
    s = re.sub(r"(?m)^ +(?:var )?(?:int|float|string) +q[NGPL] = .*\n", "", s)
    s = re.sub(r"(?m)^( +)if joursMesure > 0\n(?:\1    .*\n)+", "", s)
    s = re.sub(r"(?m)^if barstate\.islast and joursMesure > 0\n(?:    .*\n)+", "", s)
    s = re.sub(r" or \(joursMesure > 0 and [^()]*(?:\([^()]*\)[^()]*)*\)", "", s)
    s = re.sub(r" or joursMesure > 0\b", "", s)
    s = s.replace("(joursMesure == 0 ? barstate.islast or time > timenow - 3 * 86400000 : barstate.islast or time > last_bar_time - joursMesure * 86400000) ?", "barstate.islast or time > timenow - 3 * 86400000 ?")
    s = s.replace(", qN, qG, qP, qL", "")
    assert not re.search(r"joursMesure|\bq[NGPL]\b", nu(s)), re.findall(r".*(?:joursMesure|\bq[NGPL]\b).*", nu(s))[:4]
    return s


def regrouper(s):
    """Place : TradingView recopie f_info a chaque appel. Messages qui ne partent jamais ensemble, ou a la suite (TP 1, 2, 3) : un seul appel. Memes textes, memes conditions, meme ordre."""
    def bloc(debut, fin):
        i = s.index(debut)
        return s[i:s.index(fin, i)]
    # TP 1, TP 2, TP 3
    a = bloc("    if vT1 and not vT1[1]\n", "    // 3 bis.")
    assert a.count("f_info(") == 3 and a.count("\n") == 11, a
    s = remplacer(s, a, """    array<bool> tpN3 = array.from(vT1 and not vT1[1], vT2 and not vT2[1], vT3 and not vT3[1])
    for [i, v] in array.from(vObj, vObj2, vObj3)
        if array.get(tpN3, i)
            string nT = str.tostring(i + 1)
            string t1 = "🎯 TP " + nT + " ATTEINT — " + syminfo.ticker + "  " + f_deux(v)
                 + (i == 0 ? "\\nSa barre disparait du graphique ; le stop suiveur protege le reste." : i == 2 ? "\\nTous les objectifs sont pris." : "")
            f_info(t1, "TP" + nT, f_jsuivi(scenSuivi, sensBip) + calc.f_jp("tp" + nT, v))
""")
    # Pre-alerte du plan et son rappel de 5 minutes : jamais sur la meme bougie.
    a = bloc("// Un seul rappel si le prix", "// 1 bis.")
    s = remplacer(s, a, "")
    a = bloc("if preAlerte\n", "// La pre-alerte n'a pas donne d'entree")
    s = remplacer(s, a, a.replace("if preAlerte\n    preBar := bar_index\n    string tPre = \"👀 PRE-ALERTE — \" + syminfo.ticker + \"  \" + f_avl(gSens) + \", tout est d'accord\"\n         + \"\\nEntree prevue  \" + f_deux(gEnt)\n         + ",
        "// Un seul rappel si le prix n'est pas encore revenu apres 5 minutes.\nbool rappel5 = not preAlerte and bonneUT and gOn and barstate.isconfirmed and bar_index - nz(preBar) == 5\nif preAlerte or rappel5\n"
        "    preBar := preAlerte ? bar_index : preBar\n    string tPre = (rappel5 ? \"👀👀 TOUJOURS EN PREPARATION — \" : \"👀 PRE-ALERTE — \") + syminfo.ticker + \"  \" + f_avl(gSens) + (rappel5 ? \"\" : \", tout est d'accord\")\n"
        "         + \"\\nEntree prevue  \" + f_deux(gEnt)\n         + (rappel5 ? \"\\nN'entre pas encore : attends ENTRE TOUT DE SUITE.\" : ").replace("Le message ENTRE TOUT DE SUITE arrive.\"\n", "Le message ENTRE TOUT DE SUITE arrive.\")\n"))
    assert "rappel5 ?" in s
    # Fin de position, ou plan efface : l'un ou l'autre.
    a = bloc('if finPos != ""\n', "// 2 bis.")
    b = a.replace('if finPos != ""\n', 'string tFin = ""\nstring jFin = calc.f_jscen(scenSuivi)\nif finPos != ""\n', 1).replace("    string tFin = (finPos", "    tFin := (finPos")
    b = remplacer(b, '    f_info(tFin, "PLAN_EFFACE", calc.f_jscen(scenSuivi) + f_jid()', '    jFin += f_jid()').replace('calc.f_jp("entry", vEnt))\n', 'calc.f_jp("entry", vEnt)\n')
    b = remplacer(b, "    string tEff = ", "    tFin := ")
    b = remplacer(b, '    f_info(tEff, "PLAN_EFFACE", calc.f_jscen(scenSuivi))\n', 'if tFin != ""\n    f_info(tFin, "PLAN_EFFACE", jFin)\n')
    s = remplacer(s, a, b)
    # Suivi a 50 et 80 %, ou commentaire en direct : l'un ou l'autre.
    a = bloc("        if barstate.isconfirmed and (etape > progE or danger)\n", "    // 4. la ligne orange")
    b = remplacer("        string tPro = \"\"\n        string jPro = \"\"\n" + a, "            string tPro = ", "            tPro := ")
    b = remplacer(b, '            f_info(tPro, "PROGRESSION", f_jsuivi(scenSuivi, vSens) + calc.f_jp("niveau", danger ? stopEff : cible))\n', '            jPro := calc.f_jp("niveau", danger ? stopEff : cible)\n')
    b = remplacer(b, "            string tCom = ", "            tPro := ")
    b = remplacer(b, '            f_info(tCom, "PROGRESSION", f_jsuivi(scenSuivi, vSens))\n', '        if tPro != ""\n            f_info(tPro, "PROGRESSION", f_jsuivi(scenSuivi, vSens) + jPro)\n')
    return remplacer(s, a, b)


def sans_or(s):
    """Place, BTC seulement : fermeture TopStep, jours feries et position saisie a la main ne valent que pour l'or (`estOr and ...`, toujours faux ici). Code retire, resultat identique."""
    def couper(debut, fin, mis=""):
        nonlocal s
        assert s.count(debut) == 1, (s.count(debut), debut[:80])
        i = s.index(debut)
        s = s[:i] + mis + s[s.index(fin, i):]
    couper("    // TopStep oblige a etre a plat a 15 h 10 (Chicago)", "\n    // L'ecart entre l'or TradingView et le contrat TopStep", "    bool ferme = false\n    bool reel = false\n")
    couper("    if pauseTop\n", "    // ───────────────────────────── position en cours et stop suiveur")
    couper("    if reel and not reelPris and vSens == 0 and time_close > monHeure", "    // Retest consomme, qu'une position ait ete prise ou non")
    couper("        bool cloture = ferme and not reel", "        if stopTouche or tousTp or cloture\n")
    couper("if reel and reelPris and not enPos\n", "// Adel, 23 decembre : \" et les montants qu'il m'a donnes \"")
    for a, b in (
        ("    bool pauseTop = ferme and nouveau and not reel\n", ""), ("    bool plan = not pauseTop and ", "    bool plan = "),
        ("vSens == 0 and not reel and not ferme and (time >= DEBUT_MOTEUR)", "vSens == 0 and time >= DEBUT_MOTEUR"),
        ("if vSens != 0 or reel or ferme or parti or", "if vSens != 0 or parti or"),
        ('annule := vSens != 0 or reel ? "" : ferme ? "le marche ferme" : parti ?', 'annule := vSens != 0 ? "" : parti ?'),
        ("        if stopTouche or tousTp or cloture\n", "        if stopTouche or tousTp\n"),
        ('stopTouche ? "STOP TOUCHE" : tousTp ? "DERNIER TP ATTEINT" : "FERMETURE TOPSTEP"', 'stopTouche ? "STOP TOUCHE" : "DERNIER TP ATTEINT"'),
        ('and finPos == "" and not reel and not ferme and nz(refusM)', 'and finPos == "" and nz(refusM)'),
        ('verdict := reel ? "🏦 MA POSITION" : "📈 EN POSITION"', 'verdict := "📈 EN POSITION"'),
        ("monEntree > 0 and not reel and niveauxLa", "monEntree > 0 and niveauxLa"), ("monEntree <= 0 or reel ?", "monEntree <= 0 ?"),
        ("if barstate.isconfirmed and vSens == 0 and not ferme and not na(zb)", "if barstate.isconfirmed and vSens == 0 and not na(zb)"),
    ):
        s = remplacer(s, a, b)
    for a in ("    bool ferme = false\n    bool reel = false\n", "bool ferme = etat.ferme\nbool reel = etat.reel\n", "bool reelPris = etat.reelPris\n", "    bool reelPris = false\n", "    var bool reelPris = false\n"):
        assert a in s, a
        s = s.replace(a, "")
    s = remplacer(remplacer(s, "Etat.new(ferme, reel, ", "Etat.new("), "stopEff, reelPris, finPos", "stopEff, finPos")
    assert not re.search(r"\b(?:reel|ferme|reelPris)\b", nu(s))
    return s


def avec_retour(s, marche):
    """2 janvier 2027, 12 h 44 : « il confirme sa baisse, ensuite il reteste, et ensuite il coule ; quand il vient le retester, avec la tendance, le RSI et la surcharge, on peut rentrer ».
    A la confirmation, le moteur n'entre plus : il annonce l'entree a mi-chemin entre la cloture de confirmation et le niveau de la zone, et attend le retour (60 min au plus).
    Au retour : 5 min pas contre, RSI 5 et 15 min pas en surcharge du mauvais cote ; une cloture au-dela du SL ou TP 1 atteint annule. L'attente existait deja (gSens), deux chemins
    la contournaient. Rejeu du vrai moteur du 22 decembre au 2 janvier, frais compris : BTC +151 en 33 trades avant, +505 en 19 apres ; or -9 en 20 avant, +37 en 19 apres ;
    positif sur chaque moitie. Peu de trades : a suivre en direct. Regle d'entree changee : DEBUT_MOTEUR avance, rien d'ancien n'est rejoue."""
    plafond = "math.min(math.abs(pEnt - pStop), 50, 0.5 * atr15)" if marche == "BTC" else "math.abs(pEnt - pStop)"
    for a, b in (
        ('DEBUT_MOTEUR = timestamp("Europe/Paris", 2027, 1, 2, 1, 0)', 'DEBUT_MOTEUR = timestamp("Europe/Paris", 2027, 1, 2, 13, 0)'),
        ("    bool pret = libre", "    var bool gBk = false\n    var string gN = \"\"\n    float bkP = na\n    bool pret = libre"),
        ("            bool parti  = not touche and (gSens == 1 ? high >= gO1 : low <= gO1)\n", "            bool casG = (close - gStop) * gSens < 0\n            bool parti  = casG or not touche and (gSens == 1 ? high >= gO1 : low <= gO1)\n"
         "            touche := touche and d5 != -gSens and not f_surchauffe(gSens, rsi5, rsi15)\n"),
        ('parti ? "TP 1 atteint sans revenir sur l\'entree"', 'casG ? "cloture au-dela du SL" : parti ? "TP 1 atteint sans revenir sur l\'entree"'),
        ("        if pret and not ouvrir\n            gSens := int(pSens)\n            gEnt  := pEnt\n            gStop := pStop\n            gO1   := pObj1\n            gO2   := pObj2\n            gO3   := pObj3\n"
         "            gT    := time\n            gM1   := parM1\n            annule := \"\"\n",
         "        pret := pret and not ouvrir\n        if pret\n            float bP = pSens == 1 ? cH : cB\n            if (pEnt - bP) * pSens > 0\n"
         f"                pStop := (pEnt + bP) / 2 - pSens * {plafond}\n                pEnt := (pEnt + bP) / 2\n            gBk := false\n"),
        ("                        bkS := s\n", "                        bkS := s\n                        bkP := n\n"),
        ("    bool parBk = bkS != 0 and libre", "    bool parBk = bkS != 0 and libre and not ouvrir"),
        ("    if parBk\n        ouvrir := true\n        gSens := 0\n        annule := \"\"\n", "    if parBk\n"),
        ("        pEnt  := close\n        pStop := close - bkS", "        pEnt  := (close + bkP) / 2\n        pStop := pEnt - bkS"),
        ("            pObj3 := pEnt + kD\n", "            pObj3 := pEnt + kD\n        gBk := true\n        gN := bkN\n    if pret or parBk\n        gSens := int(pSens)\n        gEnt := pEnt\n        gStop := pStop\n"
         "        gO1 := pObj1\n        gO2 := pObj2\n        gO3 := pObj3\n        gT := time\n        gM1 := parM1\n        annule := \"\"\n"),
        (", parBk, bAb,", ", gBk, bAb,"), (", bkN, moL,", ", gN, moL,"),
        ('(etat.bk ? ", au prix du marche" : ", le prix a touche l\'entree annoncee")', '", le prix a touche l\'entree annoncee"'),
    ):
        s = remplacer(s, a, b)
    return s


def avec_lecture(s, marche):
    """2 janvier 2027, 11 h 57 a 12 h 09 : « pourquoi le point d'entree bouge, pareil pour les TP », « je ne vois pas la MACD des differentes UT », « la ligne un tout petit peu
    plus grosse pour l'entree », « sur le SL et les TP, il n'y a pas TopStep et VT Markets ». Affichage et textes seulement : aucune condition du moteur ne change. 12 h 44 : MACD en pourcentage, avant la cloture, et la meme chose sur
    l'or et le dollar. Le dollar n'est cote ni chez TopStep ni chez VT Markets : il garde son seul prix, et n'a pas d'entree."""
    dol = marche == "DOLLAR"
    def sauf(x):      # le dollar n'a pas cette ligne
        return () if dol else (x,)
    for a, b in (
        # MACD 12, 26, 9 de chaque unite. 12 h 44 : « le pourcentage ; a 100 %, le marche se retourne sur l'unite de temps ». Part du chemin deja faite entre le plus fort
        # ecart de la vague et le croisement ; 100 % = la MACD vient de croiser, pendant cette bougie. Meme lecture que le RSI : la fleche est le sens en cours, puis le nouveau a 100 %.
        # 12 h 53 : colonne « Aligne » avant la cloture, LONG ou SHORT quand tendance, RSI, bougie et MACD vont du meme cote, sans surcharge.
        ("[d3brut, rsi3, rt3, bg3] = request.security(syminfo.tickerid, \"3\", calc.f_dir())", "[d3brut, rsi3, rt3, bg3, m3] = request.security(syminfo.tickerid, \"3\", f_dirM())") if dol else
        ("    [d3, rsi3, rt3, bg3] = request.security(syminfo.tickerid, \"3\", calc.f_dir())\n", "    [d3, rsi3, rt3, bg3, m3] = request.security(syminfo.tickerid, \"3\", f_dirM())\n"),
        ("    [d5,   rsi5, rt5, bg5]   = request.security(syminfo.tickerid, \"5\",   calc.f_dir())\n", "    [d5,   rsi5, rt5, bg5, m5]   = request.security(syminfo.tickerid, \"5\",   f_dirM())\n"),
        ("    [d15,  rsi15, rt15, bg15]  = request.security(syminfo.tickerid, \"15\",  calc.f_dir())\n", "    [d15,  rsi15, rt15, bg15, m15]  = request.security(syminfo.tickerid, \"15\",  f_dirM())\n"),
        ("    [d60,  rsi60, rt60, bg60]  = request.security(syminfo.tickerid, \"60\",  calc.f_dir())\n", "    [d60,  rsi60, rt60, bg60, m60]  = request.security(syminfo.tickerid, \"60\",  f_dirM())\n"),
        ("    [d240, rsi240, rt240, bg240] = request.security(syminfo.tickerid, \"240\", calc.f_dir())\n", "    [d240, rsi240, rt240, bg240, m240] = request.security(syminfo.tickerid, \"240\", f_dirM())\n"),
        ("    [dD,   rsiD, rtJ, bgJ]   = request.security(syminfo.tickerid, \"D\",   calc.f_dir())\n", "    [dD,   rsiD, rtJ, bgJ, mJ]   = request.security(syminfo.tickerid, \"D\",   f_dirM())\n"),
        ("    [d1,   rsi1, rt1, bg1]   = calc.f_dir() ", "    [d1,   rsi1, rt1, bg1, m1]   = f_dirM() "),
        ("[dWbrut, rsiW, rtW, bgW] = request.security(syminfo.tickerid, \"W\", calc.f_dir(), calc_bars_count=300)", "[dWbrut, rsiW, rtW, bgW, mW] = request.security(syminfo.tickerid, \"W\", f_dirM(), calc_bars_count=300)"),
        (("    float rtVH\n" if dol else "    int mcS = 0\n\n"), ("    float rtVH\n" if dol else "    int mcS = 0\n") + "    array<int> mac\n\nf_dirM() =>\n    [a, b, c, d] = calc.f_dir()\n    [_, _, h] = ta.macd(close, 12, 26, 9)\n"
         "    var float pic = na\n    bool cr = h * h[1] < 0\n    pic := cr ? math.abs(h) : math.max(nz(pic), math.abs(h))\n"
         "    [a, b, c, d, int(nz(math.sign(h) * (cr ? 50 : 1 + math.round(48 * (1 - math.abs(h) / pic)))))]\n\n"),
        (("raB, raH, rvB, rvH) : na" if dol else "int(math.sign(mcd - mcd[1]))) : na"), ("raB, raH, rvB, rvH" if dol else "int(math.sign(mcd - mcd[1]))") + ", vives ? array.from(m1, " + ("0" if dol else "m3") + ", m5, m15, m60, m240, mJ) : na) : na"),
        ("table.new(position.bottom_left, 6, 26, border_width=1)", "table.new(position.bottom_left, 8, 26, border_width=1)"),
        ("    table.clear(t, 0, 0, 5, 25)\n", "    table.clear(t, 0, 0, 7, 25)\n"),
        ("    f_titre(5, \"Cloture\")\n", "    f_titre(7, \"Cloture\")\n    f_titre(5, \"MACD\")\n    f_titre(6, \"Aligne\")\n"),
        ("    table.cell(t, 5, r, calc.f_reste(ut)", "    int q = r == 10 ? mW : " + ("r == 4 ? m3 : " if dol else "") + "array.get(etat.mac, r - 3)\n    int pc = math.round((math.abs(q) - 1) / 0.49)\n"
         "    f_voyant(5, r, calc.f_fleche(q) + \" \" + str.tostring(pc) + \"%\", calc.f_teinte(q, pc >= 80), pc < 100 ? 0 : q)\n"
         "    int al = math.abs(v - 50) < 20 and nz(rt) < 99.5 and math.abs(d + b + (v > 50 ? 1 : -1) + math.sign(q)) == 4 ? d : 0\n"
         "    f_voyant(6, r, al == 0 ? \"-\" : al == 1 ? \"LONG\" : \"SHORT\", color.gray, al)\n    table.cell(t, 7, r, calc.f_reste(ut)"),
        ("table.merge_cells(t, 0, 0, 5, 0)", "table.merge_cells(t, 0, 0, 7, 0)"), ("table.merge_cells(t, 0, 1, 5, 1)", "table.merge_cells(t, 0, 1, 7, 1)"),
        # Les TP annonces ne bougent plus : Telegram 46951, graphique 46986 puis 46913 pour la meme zone. Ils sont poses a l'annonce et relus partout, graphique et messages.
        *sauf(("int arrRang = f_rangZone(arrBas, arrHaut)\n", "var float gB = na\nvar float gH = na\nvar array<float> gT = array.from(0.0, 0.0, 0.0)\nint gR = f_rangZone(gB, gH)\nif not na(gR)\n"
         "    array.set(z1, gR, array.get(gT, 0))\n    array.set(z2, gR, array.get(gT, 1))\n    array.set(z3, gR, array.get(gT, 2))\nint arrRang = f_rangZone(arrBas, arrHaut)\n")),
        *sauf(("        scenBas  := arrBas\n", "        scenBas  := arrBas\n        if not na(arrRang)\n            gB := arrBas\n            gH := arrHaut\n            gT := array.from(array.get(z1, arrRang), array.get(z2, arrRang), array.get(z3, arrRang))\n")),
        ("array<float> scPx = scAs == 0 ? array.from(scP, scSL, scT1, scT2, scT3) : scAn\n", "var array<float> gel = array.from(0.0, 0, 0, 0, 0)\n" + ("if array.get(gel, 0) != scP\n"
         "    gel := array.from(scP, scSL, scT1, scT2, scT3)\narray<float> scPx = scAs == 0 ? gel : scAn\n" if dol else
         "array<float> scPx = scAs != 0 ? scAn : scDit and array.get(gel, 0) == scP ? gel : array.from(scP, scSL, scT1, scT2, scT3)\n")),
        *sauf(("        scDit  := true\n", "        scDit  := true\n        gel    := array.copy(scPx)\n")),
        # Le prix attendu, fixe, d'abord ; le prix du marche, qui bouge, ensuite.
        ('"Prix, " + (scAs == 0 ? scMot : scAs == 1 ? "LONG" : "SHORT") + " attendu"', '(scAs == 0 ? scMot : scAs == 1 ? "LONG" : "SHORT") + " attendu ← prix"'),
        ('calc.f_px(close) + " → " + calc.f_px(array.get(scPx, 0))', 'calc.f_px(array.get(scPx, 0)) + " ← " + calc.f_px(close)'),
        ('f_top(close) + " → " + f_top(array.get(scPx, 0))', 'f_top(array.get(scPx, 0)) + " ← " + f_top(close)'),
        # TradingView, TopStep et VT Markets sur le SL et les TP aussi.
        *sauf(("(i == 0 ? f_trio(np) : calc.f_px(np))", "f_trio(np)")), *sauf(("(i == 0 ? f_trio(v) : calc.f_px(v))", "f_trio(v)")),
        # 12 h 10 : « pour short confirme ou short annule, il faut mettre aussi les tarifs des autres plateformes, un en dessous de l'autre ».
        *sauf(('(tS == 1 ? "< " : "> ") + calc.f_px(tN)', '(tS == 1 ? "< " : "> ") + f_trio(tN)')),
        # 12 h 44 : « il dit SHORT CONFIRME, attends qu'il remonte sur la ligne, et ca la fait clignoter ; quand il vient la retester, c'est valide ».
        *sauf(('(gOn ? " VALIDE\\nentree au retour a\\n" : " CONFIRME\\nsi cloture 1 min\\n" + f_cote(tS)) + calc.f_px(tV)',
               '(gOn ? " CONFIRME\\nattends qu\'il " + (tS == 1 ? "redescende" : "remonte") + "\\nsur la ligne = entree\\n" : " CONFIRME\\nsi cloture 1 min\\n" + f_cote(tS)) + f_trio(tV)')),
        *sauf(('"\\napres contact de la zone" : "")', '"\\napres contact de la zone" : "") + (gOn ? "" : "\\npuis retour = entree")')),
        *sauf(("gOn ? color.lime : color.aqua\n", "gOn ? (int(timenow / 1000) % 2 == 0 ? color.lime : color.yellow) : color.aqua\n")),
        ('" CONFIRME\\nsi " + scCl : i == 6', '" CONFIRME\\nsi cloture 1 min " + f_cote(scS) + ' + ("calc.f_px(v)" if dol else "f_trio(v)") + ' + "\\napres contact de la zone' + ('' if dol else '\\npuis retour = entree') + '" : i == 6'),
        *sauf(('" ANNULE avant entree\\nsi cloture 1 min au-dela de " + calc.f_px(v)', '" ANNULE avant entree\\nsi cloture 1 min au-dela de " + f_trio(v)')),
        # Trait d'entree un peu plus gros.
        *sauf(("line.new(bar_index - 50, np, bar_index + 30, np, color=cPr, width=i == 1 ? 3 : 1,", "line.new(bar_index - 50, np, bar_index + 30, np, color=cPr, width=i == 1 ? 3 : i == 0 ? 2 : 1,")),
        ("line.new(bar_index - 50, v, bar_index + 30, v, color=cP2, width=i == 1 ? 3 : 1,", "line.new(bar_index - 50, v, bar_index + 30, v, color=cP2, width=i == 1 ? 3 : i == 0 ? 2 : 1,"),
        ("enPos ? color.lime : color.white, line.style_solid, enPos ? 4 : 2)", "enPos ? color.lime : color.white, line.style_solid, enPos ? 5 : 3)"),
    ):
        s = remplacer(s, a, b)
    return s


def avec_verrou(s, marche):
    """2 janvier 2027, 13 h 30 : « short attendu a, comment ca se fait que les prix ne restent pas fixes ? [...] il doit rester fixe jusqu'a ce que le plan est annule et recalcule tres
    rapidement ». Quatre causes : (1) avant le contact, sens et niveau rechoisis a chaque minute ; (2) SL et TP suivaient l'ATR en direct tant que le message n'etait pas parti ;
    (3) les prix TopStep et VT Markets suivaient l'ecart de chaque seconde ; (4) deux plans, scenario et zone, se passaient la main. Desormais UN plan, choisi a la cloture 1 min, tenu
    jusqu'a son annulation : SL depasse en cloture, TP 1 atteint sans contact, bloc disparu, 4 heures, ou le prix parti vers un autre niveau. L'annonce d'une zone devient ce plan.
    L'ecart TopStep / VT est pris a la naissance du plan, a la confirmation et a chaque deplacement du SL. Aucune condition d'entree du moteur ne change."""
    dol, vt = marche == "DOLLAR", marche == "BTC"
    def oter(debut, fin):
        nonlocal s
        assert s.count(debut) == 1, (s.count(debut), debut[:90])
        i = s.index(debut)
        s = s[:i] + s[s.index(fin, i):]
    def r(a, b, n=1):
        nonlocal s
        assert s.count(a) == n, (s.count(a), a[:130])
        s = s.replace(a, b)
    # 3. l'ecart des plateformes
    r("f_prixTop(float v) =>", "var bool  scFix = false      // un plan est tenu : rien de ce qui s'affiche ne bouge\nvar array<float> gel = array.from(0.0, 0, 0, 0, 0)      // entree, SL, TP 1, 2, 3 de ce plan\n"
      + ("" if dol else "var float ecF = na\nbool majE = na(ecF) or not scFix and vSens == 0 and gSens == 0 or gSens != 0 and gSens != nz(gSens[1]) or nz(vSui) != nz(vSui[1])\nif majE\n    ecF := ecartTop\n") + "f_prixTop(float v) =>")
    if not dol:
        i, j = s.index("f_prixTop(float v) =>"), s.index("\n", s.index("f_topNum(float v) =>"))
        assert s[i:j].count("ecartTop") == 2, s[i:j]
        s = s[:i] + s[i:j].replace("ecartTop", "ecF") + s[j:]
        s = s.replace("f_top(close)", "f_top(close + ecartTop - ecF)")
        r("f_deux(float v) =>", "f_prixVif() => calc.f_px(close) + f_bipTop(close + ecartTop - ecF)\nf_deux(float v) =>")
        s = s.replace("f_deux(close)", "f_prixVif()")
    if vt:
        r("ignore_invalid_symbol=true) - close\n", "ignore_invalid_symbol=true) - close\nvar float vtF = na\nif majE or na(vtF)\n    vtF := vtE\n")
        r('"[0-9]+[.][0-9]+")) + vtE', '"[0-9]+[.][0-9]+")) + (r == 2 ? vtE : vtF)')
        r("calc.f_px(v + vtE)", "calc.f_px(v + vtF)", 2)
    maj = "" if dol else "            ecF := ecartTop\n" + ("            vtF := vtE\n" if vt else "")
    # 4. un seul plan
    if not dol:
        oter("    // Adel, 27 decembre : « quand ca s'approche de la zone d'achat, le point d'entree en grisonnant", "    // Adel, 27 decembre : « s'il casse la zone, le trade est annule")
        oter("var float gB = na\nvar float gH = na\n", "int arrRang = f_rangZone(arrBas, arrHaut)\n")
        i = s.index("f_annonceLe(float b, float h) =>")
        s = s[:i] + s[s.index("f_arriveeVue(", i):]
        r("            gB := arrBas\n            gH := arrHaut\n            gT := array.from(", "            zP := array.from(arrSens == 1 ? arrHaut : arrBas, array.get(zs, arrRang), ")
        r("if zoneArrivee\n", "array<float> zP = na      // la zone annoncee a l'instant : elle devient le plan\nif zoneArrivee\n")
    if dol:
        i = s.index("f_annonceLe(float b, float h) =>")
        s = s[:i] + s[s.index("f_arriveeVue(", i):]
    oter("// 15 h 18 : « pourquoi il y a des doubles SL", "int          scTr = 0")
    r("array<float> scAn = na      // entree, SL, TP 1, 2 et 3 du plan d'ALIGN\n", "")
    i = s.index("        scCote := "); j = s.index("        scNiv := scP\n", i)
    s = s[:i] + s[j + len("        scNiv := scP\n"):]
    r("    int   scVu = scAs != 0 ? scAs : scS\n", ""); r("scVu == 1 ? #1b8f5a", "scS == 1 ? #1b8f5a")
    r('(scAs == 0 ? scMot : scAs == 1 ? "LONG" : "SHORT") + " attendu', 'scMot + " attendu'); r("if scAs == 0 and scPres\n", "if scPres\n"); r("if scVif and scAs == 0 and scPres\n", "if scPres\n")
    i = s.index("    bool  scPres = "); s = s[:i] + "    bool  scPres = scVu\n" + s[s.index("\n", i) + 1:]
    r("if scVif and (scE == 1 or scPres) or scAs != 0\n", "if scFix and (scE == 1 or scPres)\n")
    # 1. le niveau reste celui du plan
    r("// Le declencheur est AU niveau, jamais plus loin", """var int    scN  = 0      // naissance du plan
var bool   scVu = false     // le prix s'en est approche : il est trace jusqu'a son annulation
var bool   scZo = false     // plan ne de l'annonce d'une zone
var string scNm = ""
float natL = rtL
float natS = rtS
if scFix and scE == 1
    if scS == 1
        rtL := scP
        rlB := scB
        rlH := scH
        rlU := scU
        rlN := scNm
        rtL2 := math.min(rtL2, scB)
    else
        rtS := scP
        rsB := scB
        rsH := scH
        rsU := scU
        rsN := scNm
        rtS2 := math.max(rtS2, scH)
// Le declencheur est AU niveau, jamais plus loin""")
    r("scE == 5 and time - scT >= 180000 ? 0 : scE\n", "scE == 5 and time - scT >= 60000 ? 0 : scE\n"); r("Nouveau scenario dans 3 minutes.", "Nouveau scenario dans 1 minute.")
    r("(close - scP) * scS < -slMax or not scOk and note", "(close - array.get(gel, 1)) * scS < 0 or not scOk and note")
    adopter = "" if dol else """        if not na(zP) and scE % 5 < 2 and nz(d240) != -arrSens and (close - array.get(zP, 0)) * arrSens >= -0.1 * atr15
            scS := arrSens
            scP := array.get(zP, 0)
            scB := arrBas
            scH := arrHaut
            scU := arrSens == 1 ? a1Touches : v1Touches
            scNm := "zone " + f_force(scU)
            gel := zP
            scFix := true
            scZo := true
            scVu := true
            scDit := false
            scOk := false
            scK := 0
            scE := 1
            scT := time
            scN := time
            scBipB := scP * scS
            if scS == 1
                rtL := scP
            else
                rtS := scP
            tch := 0
""" + maj
    bloc = "" if dol else " or scU < 0 and (scS == 1 ? nz(etat.bAh) < scP : nz(etat.bVb, 1e10) > scP)"
    r("        if scE <= 1 or tch != 0 and (scE == 5 or tch != scS or (scP - (tch == 1 ? rtL[1] : rtS[1])) * scS > 0.25 * atr15)\n", adopter + """        bool tenu = scFix and scE == 1
        if tenu and tch == 0
            float memeC = scS == 1 ? natL : natS
            float ici = math.abs(close - scP) / scLoin
            bool autreN = ici > 1.25 and (math.abs(close - (scS == 1 ? natS : natL)) <= scLoin or math.abs(memeC - scP) > 2 * avance and math.abs(close - memeC) <= scLoin)
            if autreN or scVu and ici > 1.5 and (close - array.get(gel, 2)) * scS >= 0 or time - scT > 14400000""" + bloc + """
                scFix := false      // plan annule : le suivant est choisi a la minute d'apres
                scE := scVu and not autreN ? 5 : 0
                scT := time
        if tenu and tch == scS
            scE := 2
            scK := 0
            scT := time
        else if tenu ? tch != 0 : scE <= 1 or tch != 0 and (scE == 5 or tch != scS)
            scFix := false
            scZo := false
            scVu := false
            scDit := false
            scN := time
""" + maj)
    r("            scU := scS == 1 ? rlU[a] : rsU[a]\n", "            scU := scS == 1 ? rlU[a] : rsU[a]\n            scNm := scS == 1 ? rlN[a] : rsN[a]\n")
    # 2. SL et TP
    # le plan suivant est celui du niveau dont le prix s'approche, sinon celui d'avant revenait aussitot (33 fois en 3 jours)
    r("            scS := tch != 0 ? tch : ", "            int pres = (close - rtL <= scLoin ? 1 : 0) - (rtS - close <= scLoin ? 1 : 0)\n            scS := tch != 0 ? tch : ")
    r("mvV != 0 ? -mvV : note == 0", "pres != 0 ? pres : mvV != 0 ? -mvV : note == 0")
    i = s.index("array<float> scPx = "); k = s.rindex("var array<float> gel = array.from(0.0, 0, 0, 0, 0)\n", 0, i)
    s = s[:k] + """if bonneUT and barstate.isconfirmed
    if scN == time and not scZo
        gel := array.from(scP, scSL, scT1, scT2, scT3)
        scFix := true
    scFix := scFix and scVif
    float lo = (close - scP) * scS
    scVu := scFix and (scVu or scE < 3 and math.abs(lo) <= scLoin and (close - array.get(gel, 2)) * scS < 0) and (scE == 1 or lo <= (scOk ? 2 * avance : scLoin))
array<float> scPx = gel
""" + s[s.index("\n", i) + 1:]
    r("    for [i, v] in scPx\n        if not na(v)\n            a +=", "    for [i, v] in scPx\n        if scFix and not na(v)\n            a +=")
    r('    nivTx := a + b + "\\n"\n', '    nivTx := scFix ? a + b + "\\n" : ""\n')
    if not dol:
        i = s.index('(not scVif ? "" : scAs != -scS ? nivTx : '); j = s.index(" + mvT + ", i)
        s = s[:i] + "nivTx" + s[j:]
        r("    bool scNeuve = (scU < 0", "    bool scNeuve = not scZo and (scU < 0")
        r("        gel    := array.copy(scPx)\n", "")
    r('(i == 0 and scDit and not na(scBip) ? "\\n(Telegram " + str.format_time(scBip + 60000,', '(i == 0 and (scZo or scDit and not na(scBip)) ? "\\n(Telegram " + str.format_time((scZo ? scN : scBip) + 60000,')
    if not dol:      # 13 h 35 : « quand il valide l'entree sur le BTC, il ne met pas VT Markets » : etiquettes de la position, du SL suiveur et du plan confirme
        s, n = re.subn(r'\((?:i == 0 and )?voirTop \? "\\nTopStep " \+ f_topMoi\((\w+)\) : ""\)', r"f_plates(\1)", s)
        assert n == 7, n
        r("f_barre(float prix, string texte,", 'f_plates(float v) => (voirTop ? "\\nTopStep " + f_topMoi(v) : "") + "\\nVT Markets " + calc.f_px(v' + (" + vtF" if vt else "") + ")\nf_barre(float prix, string texte,")
    for x in ("scAs", "scAn", "scCote", "scNiv", "f_annonceLe", "nivPr"):
        assert not re.search(rf"\b{x}\b", nu(s)), (x, [l for l in nu(s).split("\n") if re.search(rf"\b{x}\b", l)][:3])
    return s


PRET = """f_pret(float v, float rt, int q, int pc, int g) =>
    // Le marche monte (RSI au-dessus de 50) : SHORT se prepare ; il baisse : LONG. Quatre voyants (RSI, surcharge, MACD, Fibonacci), PRET quand les quatre y sont.
    // 16 h 58 : « le MACD commence a se croiser » : des 15 % d'essoufflement, a 50 % le prix etait deja reparti ; Fibonacci : prix dans la zone, entre 50 et 100 % du dernier grand mouvement.
    int al = v > 50 ? -1 : 1
    int f = g * al > 0 ? int(math.abs(g) / 200) : 0      // memoire de 5 bougies, pres de l'extreme : 1 zone, 2 RSI, 4 surcharge
    int nb = (nz(rt) >= 90 or int(f / 2) % 2 == 1 ? 1 : 0) + (math.abs(v - 50) >= 16 or int(f / 4) % 2 == 1 ? 1 : 0) + (q * al < 0 and pc >= 15 or q * al > 0 and pc > 99 ? 1 : 0)
         + f % 2
    [al, nb, nb < 2 ? "-" : (al == 1 ? "LONG " : "SHORT ") + (nb == 4 ? "PRET" : str.tostring(nb) + "/4")]
"""


FIBO = """f_jambe(int x) =>
    // Adel, 2 janvier 2027, 16 h 58 : « le dernier plus haut et le dernier plus bas, pas des dernieres bougies ». x = -1, le marche monte : du dernier vrai sommet encore au-dessus du prix
    // (confirme par une chute de 3 ATR) au plus bas atteint depuis ; 50 a 100 % de ce trajet est la zone de vente. x = 1, il baisse : l'inverse, zone d'achat. Prix au signe pres, un seul calcul.
    // Code : sens * (200 dans la zone + 100 si l'extreme est encore tout pres + 10 * etat + rang du niveau). Etats : 0 attente, 1 approche (moins d'un ATR), 2 touche, 3 pret, 4 dans la zone ;
    // apres cloture seulement : 5 confirme, 6 invalide.
    var array<float> pv = array.new<float>()
    var array<float> ps = array.new<float>()
    var int   d  = 1
    var float ha = -1e10
    var float ba = 1e10
    var float o0 = na
    var float o1 = na
    var float rt = na
    var int   tj = 0
    var int   tb = 0
    var int   cf = 0
    var int   tc = 0
    float a  = nz(ta.atr(14)[1], high - low)
    float hi = x == 1 ? high : -low
    float lo = x == 1 ? low : -high
    if d == 1
        if hi > ha
            ha := hi
        else if ha - lo >= 3 * a
            d  := -1
            ba := lo
    else if lo < ba
        ba := lo
    else if hi - ba >= 3 * a
        d  := 1
        ha := hi
        array.push(pv, ba)
        array.push(ps, hi)
        if array.size(pv) > 30
            array.shift(pv)
            array.shift(ps)
    while array.size(pv) > 0 and array.get(pv, math.max(array.size(pv) - 1, 0)) > lo      // sommet (creux) depasse : on reprend le precedent, plus loin
        array.pop(pv)
        float m = array.pop(ps)
        if array.size(ps) > 0
            array.push(ps, math.max(array.pop(ps), m))
    int g = 0
    if array.size(pv) > 0
        float p0 = array.last(pv)
        float p1 = math.max(array.last(ps), hi)
        array.set(ps, array.size(ps) - 1, p1)
        bool neuf = na(o0) or p0 != o0 or p1 != o1
        o0 := p0
        o1 := p1
        float re = hi >= p1 ? close * x : lo      // la bougie de l'extreme : sa meche opposee est d'AVANT lui, ce n'est pas un repli (15 min, 17 h 20 : 78.6 % affiche pour 28 %)
        rt := neuf ? re : math.min(rt, re)
        if neuf
            tj := 0
            cf := 0
        array<float> nv = array.from(23.6, 38.2, 50, 61.8, 78.6, 100)
        for i = 0 to 4      // jamais « tj to 4 » : Pine compte a l'envers quand tj vaut 5, et la confirmation s'effacait
            if i >= tj and rt <= p1 - (p1 - p0) * array.get(nv, i) / 100
                tj := i + 1
                tb := bar_index
                cf := 0
        float l = p1 - (p1 - p0) * array.get(nv, math.max(tj - 1, 0)) / 100
        bool reagit = tj > 0 and close * x > l and (close - open) * x > 0
        if barstate.isconfirmed
            if cf == 0 and reagit and bar_index - tb <= 3
                cf := 1
                tc := bar_index
            else if cf == 1 and close * x - l < -0.25 * a
                cf := 2
                tc := bar_index
        bool zone = re <= (p0 + p1) / 2
        int e = cf == 1 and bar_index - tc <= 5 ? 5 : cf == 2 and bar_index - tc <= 3 ? 6 : tj > 0 and cf == 0 and bar_index - tb <= 3 ? (reagit ? 3 : 2) : zone ? 4 : 0
        int j = tj
        if e == 0 and tj < 5
            j := tj + 1
            e := close * x - p1 + (p1 - p0) * array.get(nv, tj) / 100 <= a ? 1 : 0
        g := x * ((zone ? 200 : 0) + (p1 - rt < 2 * a ? 100 : 0) + 10 * e + j)
    g
f_fib() =>
    // 17 h 37 : « le RSI commence a se retourner, le MACD commence a se croiser ». Le RSI plafonne quelques bougies AVANT que le MACD faiblisse : au plus haut seulement, les deux voyants ne
    // s'allumaient presque jamais ensemble. RSI, surcharge et zone gardent donc leur voyant 5 bougies, tant que le prix reste a 1,5 ATR de son extreme : jamais un SHORT annonce apres la chute.
    // Code du niveau + 200 zone + 400 RSI + 800 surcharge.
    int achat = f_jambe(1)
    int vente = f_jambe(-1)
    float r = ta.rsi(close, 14)
    float t = calc.f_retour(r)
    float sommet = ta.highest(high, 6)
    float creux  = ta.lowest(low, 6)
    float a = 1.5 * ta.atr(14)
    int x = r > 50 ? -1 : 1
    int g = math.abs(x == 1 ? achat : vente)
    int lus = x * ((t >= 90 ? 1 : 0) + (math.abs(r - 50) >= 16 ? 2 : 0) + (g > 199 ? 4 : 0))
    bool pres = (x == 1 ? close - creux : sommet - close) <= a
    int z = 0
    int m = 0
    int u = 0
    for k = 0 to 5
        int e = nz(lus[k]) * x
        if e > 0 and (k == 0 or pres)
            m := math.max(m, e % 2)
            u := math.max(u, int(e / 2) % 2)
            z := math.max(z, int(e / 4))
    x * (g % 200 + 200 * z + 400 * m + 800 * u)
""" + PRET + """f_dirF() =>
    // 17 h 47 : « quand on doit attendre une cloture, fais-la clignoter ; des qu'elle est passee, verte pour le long, rouge pour le short ». Validee : Aligne a 3/4 ou PRET, et la bougie de CETTE
    // unite s'est fermee dans ce sens. Lu sur la bougie d'avant, donc toujours fermee. + 1600 long, + 3200 short.
    [a, b, c, d, e] = f_dirM()
    int g = f_fib()
    [al, nb, _] = f_pret(b, c, e, int(math.round((math.abs(e) - 1) / 0.49)), g)
    int v = nb > 2 and (close - open) * al > 0 ? al : 0
    [a, b, c, d, e, al * (math.abs(g) + (nz(v[1]) == 1 ? 1600 : nz(v[1]) == -1 ? 3200 : 0))]
f_fibT(int g) =>
    string m = g > 0 ? " LONG" : " SHORT"
    int k = math.abs(g) % 100
    k == 0 ? "-" : calc.f_fleche(int(math.sign(g))) + " " + array.get(array.from("23.6", "38.2", "50", "61.8", "78.6"), k % 10 - 1) + "%  "
         + array.get(array.from("attente", "approche" + m, "zone touchee", "PRET" + m, "zone" + m, "CONFIRME" + m, "invalide"), int(k / 10)) + (int(math.abs(g) / 100) % 2 == 1 ? " ~" : "")
f_fibL(array<int> codes) =>
    // Convergence : les unites qui approchent, touchent, sont pretes ou confirmees ; et celles dont l'impulsion va dans l'autre sens. Un comptage, jamais une entree.
    array<string> nom = array.from("M1", "M3", "M5", "M15", "H1", "H4", "J", "S")
    int s = 0
    for g in codes
        s += math.abs(g) % 100 > 9 and math.abs(g) % 100 < 60 ? int(math.sign(g)) : 0
    string pour = ""
    string contre = ""
    int n = 0
    for [i, g] in codes
        if g * s > 0 and math.abs(g) % 100 > 9 and math.abs(g) % 100 < 60
            pour += " " + array.get(nom, i)
            n += 1
        else if g * s < 0 and math.abs(g) % 100 > 0
            contre += " " + array.get(nom, i)
    string m = s == 0 ? "partage" : (s > 0 ? "LONG " : "SHORT ") + str.tostring(n) + "/8"
    [m, m + (s == 0 ? "" : " :" + pour + (contre == "" ? "" : ". Contre :" + contre))]
"""


def avec_fibo(s, marche):
    """2 janvier 2027, 13 h 57 : colonne Fibonacci, huit unites independantes, avant et apres cloture, convergence et contradictions. Aucune demande de donnees en plus : le calcul
    passe dans les huit demandes existantes. REPERE SEUL : mesure sur 250 000 bougies, trois marches, huit unites, les niveaux tiennent 44 a 50 % du temps, comme des niveaux
    temoins (30, 44, 56, 70 %). Ni le moteur, ni une alerte, ni un message ne lit ces valeurs."""
    dol = marche == "DOLLAR"
    def r(a, b, n=1):
        nonlocal s
        assert s.count(a) == n, (s.count(a), a[:130])
        s = s.replace(a, b)
    i = s.index("f_dirM() =>"); i = s.index("\n\n", i)
    s = s[:i + 1] + FIBO + s[i + 1:]
    for nom, avant in (("3", "m3"), ("5", "m5"), ("15", "m15"), ("60", "m60"), ("240", "m240"), ("D", "mJ"), ("1", "m1"), ("W", "mW")):
        s, n = re.subn(rf"(\[[\w, ]+, {avant})(\] *= (?:request\.security\(syminfo\.tickerid, \"{nom}\", +)?)f_dirM\(\)", rf"\1, fg{nom}\2f_dirF()", s)
        assert n == 1, (nom, n)
    r("    array<int> mac\n", "    array<int> mac\n    array<int> fbC\n")
    g3 = "0" if dol else "fg3"
    i = s.index("vives ? array.from(m1, "); j = s.index(" : na) : na", i) + len(" : na")
    s = s[:j] + f", vives ? array.from(fg1, {g3}, fg5, fg15, fg60, fg240, fgD) : na" + s[j:]
    # le dollar, en 15 min, dans la demande qui existe deja
    if not dol:
        s, n = re.subn(r'\[dxP, dxV, dxT\] = request\.security\((?:syminfo\.tickerid|"TVC:DXY"), "15", \[close, 100 \* \(close / close\[4\] - 1\), time\]\)',
                       'f_dx() => [close, 100 * (close / close[4] - 1), time, f_fib()]\n[dxP, dxV, dxT, dxG] = request.security("TVC:DXY", "15", f_dx())', s)
        assert n == 1
    # tableau
    r("table.new(position.bottom_left, 8, 26", "table.new(position.bottom_left, 9, 26"); r("table.clear(t, 0, 0, 7, 25)", "table.clear(t, 0, 0, 8, 25)")
    r("table.merge_cells(t, 0, 0, 7, 0)", "table.merge_cells(t, 0, 0, 8, 0)"); r("table.merge_cells(t, 0, 1, 7, 1)", "table.merge_cells(t, 0, 1, 8, 1)")
    r("table.cell(t, 7, r, calc.f_reste(ut)", "table.cell(t, 8, r, calc.f_reste(ut)"); r('f_titre(7, "Cloture")', 'f_titre(8, "Cloture")'); r('f_titre(6, "Aligne")', 'f_titre(7, "Aligne")')
    r("f_duree(int r, string nom,", """f_fibC(int r) => nz(r == 10 ? fgW : """ + ("r == 4 ? fg3 : " if dol else "") + """array.get(etat.fbC, r - 3))
f_duree(int r, string nom,""")
    i = s.index("    int al = math.abs(v - 50) < 20"); j = s.index("\n", s.index("    f_voyant(6, r, al == 0", i)) + 1
    s = s[:i] + """    int g = f_fibC(r)
    int fs = int(math.sign(g))
    int fe = int(math.abs(g) % 100 / 10)
    f_voyant(6, r, f_fibT(g), fe % 6 == 0 ? color.silver : fe < 3 ? #ffa726 : calc.f_teinte(fs, false), fe == 5 ? fs : 0)
    int al = math.abs(v - 50) < 20 and nz(rt) < 99.5 and fe < 6 and math.abs(d + b + (v > 50 ? 1 : -1) + math.sign(q) + fs) == 5 ? d : 0
    f_voyant(7, r, al == 0 ? "-" : al == 1 ? "LONG" : "SHORT", color.gray, al)
""" + s[j:]
    r('    f_titre(5, "MACD")\n', """    f_titre(5, "MACD")
    array<int> fbA = array.new<int>()
    for i = 3 to 10
        array.push(fbA, f_fibC(i))
    [fbM, fbC] = f_fibL(fbA)
    f_titre(6, "Fibonacci  " + fbM)
    fbT := "\\n📐 Fibonacci (repere) " + fbC""" + ("" if dol else """ + ". Dollar M15 " + (time - dxT < 3600000 ? f_fibT(nz(dxG)) : "ferme")""") + """
""")
    r("var table t = table.new(", 'string fbT = ""\nvar table t = table.new(')
    i = s.index('table.cell_set_text(t, 0, 1, entV + "\\nSCENARIO "'); j = s.index("+ scSui)", i)
    s = s[:j] + "+ scSui + fbT)" + s[j + len("+ scSui)"):]
    if not dol:      # la demande du dollar passe avant le tableau, qui la lit
        i = s.index("f_dx() =>"); j = s.index("\n", s.index("[dxP, dxV, dxT, dxG]", i)) + 1
        bloc, s = s[i:j], s[:i] + s[j:]
        r('string fbT = ""\nvar table t', bloc + 'string fbT = ""\nvar table t')
    # Place, sans rien changer : le meme bloc etait ecrit deux fois (zone retenue), et la pre-alerte recalculait scenPrep a l'identique.
    def bloc(x, y):
        return "".join("        " + z + "\n" for z in (f"array.push(arrVuBas, {x})", f"array.push(arrVuHaut, {y})", "array.push(arrVuT, time)", "array.push(arrVuLoin, false)", "if array.size(arrVuT) > 20",
                                                      "    array.shift(arrVuBas)", "    array.shift(arrVuHaut)", "    array.shift(arrVuT)", "    array.shift(arrVuLoin)"))
    r(bloc("arrBas", "arrHaut"), "        f_retenir(arrBas, arrHaut)\n")
    r(bloc("pB", "pH"), "        f_retenir(pB, pH)\n")
    r("bool zoneArrivee = ", "f_retenir(float x, float y) =>\n" + bloc("x", "y").replace("        ", "    ", 1).replace("\n        ", "\n    ") + "    0\nbool zoneArrivee = ")
    r("barstate.isconfirmed and gOn and (nz(gSens[1]) != gSens or nz(gEnt[1]) != gEnt)", "barstate.isconfirmed and scenPrep")
    r("not na(vBE) and math.abs(vSui - vBE) < syminfo.mintick", "suiBE", 3)
    r("float vSui = etat.vSui\n", "float vSui = etat.vSui\nbool suiBE = not na(vBE) and math.abs(vSui - vBE) < syminfo.mintick      // stop suiveur a l'entree : dit a trois endroits, calcule une fois\n")
    return s


ECART = """f_ecart(int tF, float cF) =>
    var array<float> e = array.new<float>()
    float v = na
    for k = 0 to 15
        if tF[k] == time[15]
            v := cF[k] - close[15]
    if barstate.isconfirmed and timeframe.period == "1" and not na(v)
        array.push(e, v)
        if array.size(e) > 10
            array.shift(e)
    array.size(e) >= 5 ? array.median(e) : na
"""

ETI = """f_eti(array<float> r, array<line> fils, float u, int x, float y, string txt, string st, color fond, color encre, color fil) =>
    // Une etiquette ne recouvre jamais la precedente : place prise, elle passe juste a cote, sinon un peu plus haut ou plus bas. Un trait de sa couleur la relie alors a son prix exact.
    // r : places prises (colonne, bas, haut) ; u : hauteur d'une ligne en prix. Le prix exact est ecrit dedans et son trait ne bouge pas.
    float h = (array.size(str.split(txt, "\\n")) + 0.7) * u
    bool bas = str.contains(st, "upper")
    float b0 = str.contains(st, "lower") ? y : bas ? y - h : y - h / 2
    int q = x - bar_index
    int p = x
    float dy = 0
    for k = 0 to 15      // sa place, la colonne d'a cote, puis un demi-cran d'un cote, de l'autre, un cran...
        int m = int(k / 2)
        p := k % 2 == 0 or q > 60 ? x : q < 0 ? x - 38 : 2 * bar_index + 54 - x
        dy := (m % 2 == 1 ? 1 : -1) * int((m + 1) / 2) * 0.5 * h * (bas ? -1 : 1)
        bool pris = false
        int n = array.size(r)
        if n > 0
            for i = 0 to n - 1 by 3
                pris := pris or math.abs(array.get(r, i) - p) < (q < 0 ? 37 : 30) and b0 + dy < array.get(r, i + 2) and b0 + dy + h > array.get(r, i + 1)
        if not pris
            break
    array.push(r, p)
    array.push(r, b0 + dy)
    array.push(r, b0 + dy + h)
    if p != x or dy != 0
        array.push(fils, line.new(x, y, p, y + dy, color=not na(fil) ? fil : color.t(fond) > 60 ? encre : color.new(fond, 0), width=2))
    label.new(p, y + dy, txt, style=st, color=fond, textcolor=encre, size=size.small)
f_boite(box b, array<label> la, array<line> fils, color c, array<float> places, array<float> r, float u, float haut, float bas, string txt, string voulu) =>
    // Le texte d'un rectangle : en haut, en bas ou au milieu, la ou aucun autre texte n'est deja ecrit ; plus de place dedans, il passe a gauche du rectangle.
    float h = (array.size(str.split(txt, "\\n")) + 0.2) * 0.85 * u
    string ou = ""
    for v in array.from(voulu, text.align_top, text.align_bottom, text.align_center)
        float d = v == text.align_top ? haut - h : v == text.align_bottom ? bas : (haut + bas - h) / 2
        bool pris = false
        int n = array.size(r)
        if n > 0
            for i = 0 to n - 1
                pris := pris or math.abs(d - array.get(r, i)) < h
        if ou == "" and not pris
            ou := v
            array.push(r, d)
    if ou == ""
        box.set_text(b, "")
        array.push(la, f_eti(places, fils, u, bar_index - 62, (haut + bas) / 2, txt, label.style_label_right, color.new(#131722, 15), color.white, color.new(c, 0)))
    else
        box.set_text_valign(b, ou)
    b
"""




CLOTURE = """f_cloture(int r, string rs, int ok, bool attend) =>
    // Attendue : elle clignote en orange (a chaque prix recu). Passee : verte, long valide ; rouge, short valide. Affichage seulement.
    color c = ok == 1 ? calc.f_teinte(1, false) : ok == 2 ? calc.f_teinte(-1, false) : attend and rs != "ferme" and timenow % 2000 < 1000 ? #ffa726 : FOND_DUREE
    table.cell(t, 8, r, rs, text_color=c == FOND_DUREE ? color.white : color.black, text_size=tx, text_halign=text.align_right, bgcolor=c)
"""


def avec_pret(s):
    """2 janvier 2027, 16 h 31 : « je ne veux pas qu'il me dise short quand le marche est deja en train de shorter ; je veux quand il est en train de monter, et chaque unite de temps se valide
    pour la descente ». La colonne Aligne faisait l'inverse : tendance, RSI et MACD deja du meme cote, et eteinte a 100 %. Elle annonce maintenant le retournement AVANT qu'il ait lieu, unite
    par unite : RSI proche de ses derniers sommets, surcharge, MACD qui s'essouffle, Fibonacci. La bougie ne compte pas. Un etat, jamais une entree : le moteur ne le lit pas."""
    i = s.index("    int al = math.abs(v - 50) < 20"); fin = "color.gray, al)\n"; j = s.index(fin, i) + len(fin)
    s = s[:i] + """    [al, nb, dit] = f_pret(v, rt, q, pc, g)
    f_voyant(7, r, dit, nb == 3 ? calc.f_teinte(al, false) : color.gray, nb == 4 ? al : 0)
""" + s[j:]
    a = "    table.cell(t, 8, r, calc.f_reste(ut), text_color=color.white, text_size=tx, text_halign=text.align_right, bgcolor=FOND_DUREE)\n"
    assert s.count(a) == 1
    s = s.replace(a, """    string rs = calc.f_reste(ut)
    f_cloture(r, rs, int(math.abs(g) / 1600), nb > 2)
""")
    i = s.index("f_duree(int r, string nom,")
    return s[:i] + CLOTURE + s[i:]


def en_parametres(s):
    """Place, sans rien changer au calcul : ces fonctions recoivent en parametre ce qu'elles lisaient dehors. Elles peuvent alors vivre dans la bibliotheque privee, qui ne compte pas dans la
    limite de TradingView. Ajouts du 2 janvier, l'or : 102 658 jetons pour 100 256."""
    def ajouter(f, types, noms):
        nonlocal s
        i = s.index(f"\n{f}(") + 1
        j = s.index(") =>", i)
        vide = s[j - 1] == "("
        s = s[:j] + ("" if vide else ", ") + types + s[j:]
        der = s.index("\n", j)
        while True:
            m = re.compile(r"(?<![\w.])" + f + r"\(").search(s, der)
            if not m:
                return
            prof, q = 1, m.end()
            while prof:
                prof += {"(": 1, ")": -1}.get(s[q], 0)
                q += 1
            s = s[:q - 1] + ("" if s[q - 2] == "(" else ", ") + noms + s[q - 1:]
            der = q + len(noms)
    # « memeCouleur » vaut toujours faux : le test etait toujours vrai, et f_couleur n'etait jamais lue
    assert len(re.findall(r"f_structure\(ext, sens, 0\.0, false, ", s)) == len(re.findall(r"(?<![\w.])f_structure\(", s)) - 1
    s = s.replace("f_structure(ext, sens, 0.0, false, ", "f_structure(ext, sens, 0.0, ").replace("float ecart, bool memeCouleur, ", "float ecart, ")
    s, n = re.subn(r"            if not memeCouleur or f_couleur\(y, zb, zh, atr15, closes1h\) == sens\n    (            r := )", r"\1", s)
    assert n == 1, n
    if s.count("f_couleur(") == 1:
        i = s.index("\nf_couleur("); s = s[:i] + s[s.index("\n", i + 1):]
    i = s.index("\nf_piv() =>"); j = s.index("\nf_", i + 2)
    corps = s[i:j]
    m = re.search(r"array\.size\(p\) > pivotsGardes or \(array\.size\(p\) > 0 and array\.get\(j, 0\) < int\(time / 86400000\) - \((.+?)\)\)\n", corps)
    assert m, corps[:900]
    jours = m.group(1)
    s = s[:i] + corps.replace(m.group(0), m.group(0).replace("pivotsGardes", "garde").replace(f"({jours}))", "jours)")) + s[j:]
    ajouter("f_piv", "int garde, int jours", f"pivotsGardes, {jours}")
    ajouter("f_objectifs", "float gainCible", "gainCible")
    ajouter("f_zonesDe", "array<float> zb, array<float> zh, array<int> zr, array<int> zt", "zb, zh, zr, zt")
    ajouter("f_roleZone", "array<float> zb, array<float> zh, array<int> zr", "zb, zh, zr")
    ajouter("f_rangZone", "array<float> zb, array<float> zh, array<float> zs", "zb, zh, zs")
    if "\nf_rangProche(" in s:
        ajouter("f_rangProche", "array<float> zb, array<float> zh, array<int> zr", "zb, zh, zr")
    ajouter("f_arriveeVue", "array<float> arrVuBas, array<float> arrVuHaut, array<int> arrVuT, array<bool> arrVuLoin", "arrVuBas, arrVuHaut, arrVuT, arrVuLoin")
    return re.sub(r"(?<![\w.])f_reperes\(", "f_reperesN(", s)      # la bibliotheque a deja une f_reperes, d'une autre forme


def avec_etiquettes(s, marche):
    """2 janvier 2027, 15 h 43 : « je ne veux pas des etiquettes l'une sur l'autre, il le met sur le cote pour que je puisse toujours voir les etiquettes entieres ». Toutes passent par f_eti.
    Le zoom n'est pas lu : chart.left_visible_bar_time relancerait tout le calcul a chaque mouvement de l'ecran et a chaque minute. La hauteur vient des 300 dernieres bougies."""
    def args(t):
        out, prof, deb, chaine = [], 0, 0, False
        for k, x in enumerate(t):
            if x == '"' and t[k - 1] != "\\\\":
                chaine = not chaine
            if chaine:
                continue
            prof += x in "([" ; prof -= x in ")]"
            if prof < 0:
                out.append(t[deb:k])
                return [a.strip() for a in out], k
            if x == "," and prof == 0:
                out.append(t[deb:k])
                deb = k + 1
        raise AssertionError(t[:80])
    sortie, der, n = [], 0, 0
    while True:
        i = s.find("label.new(", der)
        if i < 0:
            break
        a, k = args(s[i + 10:])
        nom = dict(x.split("=", 1) for x in a[3:] if re.match(r"(style|color|textcolor|size)=", x))
        assert nom.pop("size") == "size.small" and len(nom) == len(a) - 4, a
        sortie += [s[der:i], f"f_eti(etR, etF, etU, {a[0]}, {a[1]}, {a[2]}, {nom['style']}, {nom.get('color', 'color(na)')}, {nom['textcolor']}, color(na))"]
        der = i + 10 + k + 1
        n += 1
    assert n == (8 if marche == "DOLLAR" else 11), n
    s = "".join(sortie) + s[der:]
    assert s.count("bar_index + 28") == 4
    s = s.replace("bar_index + 28", "bar_index + 44")      # une colonne a elles, a droite des etiquettes de zone
    der, n = 0, 0
    while True:      # les textes des rectangles
        i = s.find("box.new(", der)
        if i < 0:
            break
        a, k = args(s[i + 8:])
        nom = dict(x.split("=", 1) for x in a[4:])
        x = f"f_boite({s[i:i + 9 + k]}, etL, etF, {nom['border_color']}, etR, bxR, etU, {a[1]}, {a[3]}, {nom['text']}, {nom['text_valign']})"
        s = s[:i] + x + s[i + 9 + k:]
        der = i + len(x)
        n += 1
    assert n == (4 if marche == "DOLLAR" else 5), n
    # « 50 % 46658 » : sa colonne a lui, sinon il poussait le RETEST
    a = s.index("f_marque(float v, string nom,"); z = s.index("color(na)))\n", a) + len("color(na)))\n")
    f = s[a:z]
    assert f.count("bar_index + 44") == 2, f
    s = s[:a] + f.replace("=>\n", '=>\n    int x = bar_index + (str.startswith(nom, "50") ? 74 : 44)\n', 1).replace("bar_index + 44,", "x,") + s[z:]
    assert s.count("max_lines_count=60") == 1
    s = s.replace("max_lines_count=60", "max_lines_count=120")
    i = s.index("var bool  scFix = false      //")
    return s[:i] + ETI + "array<float> etR = array.new<float>()\narray<float> bxR = array.new<float>()\nvar array<label> etL = array.new<label>()\nvar array<line> etF = array.new<line>()\nif barstate.islast\n    while array.size(etL) > 0\n        label.delete(array.pop(etL))\n    while array.size(etF) > 0\n        line.delete(array.pop(etF))\nfloat etU = 0.04 * (ta.highest(300) - ta.lowest(300))\n" + s[i:]


def avec_jour(s, marche):
    """2 janvier 2027 : retournement RSI du Jour affiche 30 % pour 48 %. Dans le moteur, le Jour n'a que 68 bougies (depuis le 26 octobre). La ligne « Jour » lit maintenant 300 jours, comme
    la semaine. Affichage seul : le moteur garde sa lecture. Le dollar, a la limite de 40 demandes, rend celle du contrat TopStep, qu'il n'a jamais utilisee."""
    def r(a, b, n=1):
        nonlocal s
        assert s.count(a) == n, (s.count(a), a[:130])
        s = s.replace(a, b)
    if marche == "DOLLAR":
        i = s.index("    [tFut, cFut] = request.security("); fin = "    float ecartMesure = array.size(ecarts) >= 5 ? array.median(ecarts) : na\n"
        s = s[:i] + "    float ecartMesure = na\n" + s[s.index(fin, i) + len(fin):]
    i = s.index("\n", s.index("[dWbrut, rsiW, rtW, bgW, mW, fgW]")) + 1
    s = s[:i] + '[dJo, rsiJo, rtJo, bgJo, mJo, fgJo] = request.security(syminfo.tickerid, "D", f_dirF(), calc_bars_count=300)\n' + s[i:]
    r('"D", nz(dD), etat.rsiJour, etat.rtJ, nz(etat.bgJ))', '"D", nz(dJo), rsiJo, rtJo, nz(bgJo))')
    r("int q = r == 10 ? mW : ", "int q = r == 10 ? mW : r == 9 ? mJo : ")
    r("nz(r == 10 ? fgW : ", "nz(r == 10 ? fgW : r == 9 ? fgJo : ")
    return s


def avec_fin_annoncee(s):
    """2 janvier 2027, 16 h 51 : VENTE prevue a 46669.35 (SL 46719.35) envoyee sur Telegram ; a 16 h 52 une seule bougie traverse la zone et ferme a plus de 150 points au-dela. Aucune
    annulation : le suivi exigeait un contact sur une bougie PRECEDENTE, et il etait deja passe a la zone d'achat plus proche ; le robot, lui, n'accepte une annulation qu'avec la reference
    de la pre-alerte envoyee. Chaque pre-alerte de zone garde donc sa reference et sa zone jusqu'a sa fin. Meme trou pour un retest annonce : SL franchi sans contact, le plan restait
    affiche ou changeait sans le dire. Messages et plan dessine seulement : le moteur ne lit rien de tout cela."""
    def r(a, b, n=1):
        nonlocal s
        assert s.count(a) == n, (s.count(a), a[:130])
        s = s.replace(a, b)
    r("if zoneArrivee\n", "var int   anS = 0      // la pre-alerte de zone en attente de sa fin : sens, zone, reference\nvar float anB = na\nvar float anH = na\nvar string anZ = \"\"\nif zoneArrivee\n")
    l = next(x for x in s.split("\n") if 'f_info(tArr, "ZONE_APPROCHEE"' in x)
    r(l + "\n", l + "\n        if nz(d240) != -arrSens\n            anS := arrSens\n            anB := arrBas\n            anH := arrHaut\n            anZ := scenZone\n")
    r("if pCassee != 0\n", "string caZ = scenZone\nif vSens != 0 or gOn\n    anS := 0\nelse if barstate.isconfirmed and anS != 0 and (anS == 1 ? close < anB : close > anH)\n    pCassee := anS\n    pCasseeB := anB\n"
      "    pCasseeH := anH\n    caZ := anZ\n    anS := 0\nif pCassee != 0\n")
    r("f_jss(scenZone, pCassee)", "f_jss(caZ, pCassee)")
    i = s.index("            if autreN or scVu and ici > 1.5 "); j = s.index("                scT := time\n", i)
    bloc = s[i:j]
    neuf = bloc.replace("            if autreN or ", "            bool perdu = (close - array.get(gel, 1)) * scS < 0      // SL franchi sans contact : annule, et dit\n            if perdu or autreN or ", 1).replace("scE := scVu and not autreN ? 5 : 0", "scE := perdu or scVu and not autreN ? 5 : 0")
    assert neuf.count("perdu") == 3
    return s[:i] + neuf + s[j:]


DEVANT = """f_devant(float tp, float e, int s, array<float> b, array<float> h, float avance, float mini) =>
    // Un TP tombe dans une zone qui barre la route : il se pose un peu avant son bord, s'il reste assez loin de l'entree.
    float v = tp
    for [x, bx] in b
        float hx = array.get(h, x)
        float av = s == 1 ? bx - avance : hx + avance
        if bx < v and hx > v and (av - e) * s >= mini
            v := av
    v
"""
PILE = """f_plan(array<float> r, array<line> fils, array<label> cl, array<line> cf, array<float> cd, float u, int x, float y, string txt, string st, color fond, color encre, color fil) =>
    // Entree, SL et TP : une seule colonne, toujours dans l'ordre des prix, chaque etiquette au plus pres du sien, un trait de sa couleur jusqu'a son prix. st ne sert plus : toutes se lisent pareil.
    float h = (array.size(str.split(txt, "\\n")) + 0.1) * u
    int q = x - bar_index
    color c = not na(fil) ? fil : color.t(fond) > 60 ? encre : color.new(fond, 0)
    label e = label.new(x, y, txt, style=st == "" ? st : label.style_label_right, color=fond, textcolor=encre, size=size.small)
    line w = line.new(x, y, x, y, color=c, width=2)
    array.push(fils, w)
    array.push(cl, e)
    array.push(cf, w)
    array.push(cd, q)
    array.push(cd, y)
    array.push(cd, h)
    array.push(cd, array.size(r))
    array.push(r, q)
    array.push(r, y)
    array.push(r, y)
    // celles de cette colonne, du prix le plus bas au plus haut
    array<int> o = array.new<int>()
    array<float> p = array.new<float>()
    int n = array.size(cl)
    for i = 0 to n - 1
        if array.get(cd, 4 * i) == q
            int k = 0
            for v in p
                k += v <= array.get(cd, 4 * i + 1) ? 1 : 0
            array.insert(p, k, array.get(cd, 4 * i + 1))
            array.insert(o, k, i)
    // du bas vers le haut, puis du haut vers le bas ; la moyenne des deux partage l'ecart et garde les hauteurs
    int m = array.size(o)
    array<float> a = array.new<float>(m, 0.0)
    array<float> b = array.new<float>(m, 0.0)
    for i = 0 to m - 1
        float hi = array.get(cd, 4 * array.get(o, i) + 2)
        array.set(a, i, i == 0 ? array.get(p, i) : math.max(array.get(p, i), array.get(a, i - 1) + (hi + array.get(cd, 4 * array.get(o, i - 1) + 2)) / 2))
    for i = m - 1 to 0
        float hi = array.get(cd, 4 * array.get(o, i) + 2)
        array.set(b, i, i == m - 1 ? array.get(p, i) : math.min(array.get(p, i), array.get(b, i + 1) - (hi + array.get(cd, 4 * array.get(o, i + 1) + 2)) / 2))
    for i = 0 to m - 1
        int k = array.get(o, i)
        float pos = (array.get(a, i) + array.get(b, i)) / 2
        float hi = array.get(cd, 4 * k + 2)
        int z = int(array.get(cd, 4 * k + 3))
        label.set_y(array.get(cl, k), pos)
        line.set_xy1(array.get(cf, k), x + 6, array.get(p, i))
        line.set_xy2(array.get(cf, k), x, pos)
        array.set(r, z + 1, pos - hi / 2)
        array.set(r, z + 2, pos + hi / 2)
    e
"""


def avec_plan_range(s):
    """2 janvier 2027, 17 h 45 : « pourquoi le TP1 et TP2 est pas au bon endroit sur le BTC ». Deux causes. (1) Les etiquettes : faute de place, TP 1 montait 300 points au-dessus de son prix et
    TP 2 partait sous le tableau. Elles restent maintenant dans une seule colonne, dans l'ordre des prix. (2) Le prix : TP 1, a mi-chemin du retest d'en face, tombait DANS la zone qui barre la
    route (46889.22 pour une resistance 46875.59 - 47110.94) ; il se pose un peu avant son bord, comme les TP du moteur. Meme chose sur les trois tableaux ; le moteur n'est pas touche."""
    a = "f_eti(etR, etF, etU, bar_index - 50,"
    b = "f_eti(etR, etF, etU, bar_index - (i > 4 ? 15 : 50),"
    assert s.count(a) in (2, 3) and s.count(b) == 1, (s.count(a), s.count(b))
    for x in (a, b):
        s = s.replace(x, x.replace("f_eti(etR, etF, ", "f_plan(etR, etF, plE, plF, plD, "))
    i = s.index("array<float> etR = array.new<float>()\n")
    s = s[:i] + DEVANT + PILE + "array<label> plE = array.new<label>()\narray<line> plF = array.new<line>()\narray<float> plD = array.new<float>()\n" + s[i:]
    a = "    scT3 := but\n"
    assert s.count(a) == 1
    return s.replace(a, a + """    scT1 := f_devant(scT1, scP, scS, array.concat(f_reperesDe(-scS, false), zbS), array.concat(f_reperesDe(-scS, true), zhS), avance, 1.5 * slMax)
""")


def avec_confirme_cote(s, marche):
    """2 janvier 2027, 21 h 06 : « short confirme, pousse-le un peu plus sur le cote. Tu le pousses du cote a l'entree de l'order block, ou il y a marque order block ». Le CONFIRME quitte
    le milieu des bougies pour le bord gauche des order blocks (60 bougies). Ses voisins (ANNULE, ENTREE, SL, TP prevus) prennent la meme colonne : sinon ils se couvriraient. Rien d'autre."""
    s = un_seul_sens(rectangles_egaux(sans_doublon(avec_vt_message(s, marche), marche), marche), marche)
    a = "bar_index - (i > 4 ? 15 : 50), v, i == 5"
    assert s.count(a) == 1, s.count(a)
    s = s.replace(a, "bar_index - 62, v, i == 5")
    if marche != "DOLLAR":
        for a, b in (("f_eti(etR, etF, etU, bar_index - 15, tV, ", "f_plan(etR, etF, plE, plF, plD, etU, bar_index - 62, tV, "), ("etU, bar_index - 50, tN, ", "etU, bar_index - 62, tN, ")):
            assert s.count(a) == 1, (marche, a, s.count(a))
            s = s.replace(a, b)
    # f_plan pose toujours ses etiquettes vers la gauche : le choix du style ne sert plus (l'or depassait sa limite de 11 jetons).
    L = s.split("\n")
    for i, l in enumerate(L):
        if "f_plan(etR, etF, plE, plF, plD, etU, bar_index - 62," in l:
            L[i], n = re.subn(r"(?:tS == 1|i % 5 == \(scS == 1 \? 0 : 1\)) \? label\.style_label_\w+ : label\.style_label_\w+", "label.style_label_right", l)
            assert n == 1, (marche, l)
    return "\n".join(L)


def sans_doublon(s, marche):
    """2 janvier 2027, 21 h 46 : « enleve-moi tout ce qui est doublon en etiquette. Quand c'est marque sur la bande, tu l'enleves. Sur le cote, c'est pas la peine. Tu ne touches pas le
    tableau de bord ». La bande (rectangle) porte deja le nom, les bords : elle recoit aussi le 50 %, TopStep et VT Markets, et les etiquettes qui les repetaient partent. La place liberee
    sert aux RETEST, juste a droite des bougies."""
    s, n = re.subn(r"(?m)^ +array\.push\(etiqRangs, (?:calc\.)?f_eti\(etR, etF, etU, bar_index \+ 10, (?:niv|achEnt|shoEnt), .*\n", "", s)
    assert n == 3, (marche, n)
    px = "calc.f_px" if "calc.f_px(" in s else "f_px"
    if marche != "DOLLAR":
        a = 'f_marque(mZ, "50 %  " + ' + px + "(mZ), color.new(color.white, 35), #00000000, label.style_label_left)"
        assert s.count(a) == 1, (marche, s.count(a))
        s = s.replace(a, "array.push(niveauxLiq, line.new(bar_index - 50, mZ, bar_index + 10, mZ, color=color.new(color.white, 35), style=line.style_dashed))")
    s, n = re.subn(r"(str\.tostring\(bas, format\.mintick\) \+ \" - \" \+ str\.tostring\(haut, format\.mintick\))(\n +\+ \((?:solide and )?not na\(array\.get\(etat\.zc, x\)\) \? \"\\n)vue le ",
                   lambda m: m.group(1) + ' + "\\n50 % " + ' + px + "((bas + haut) / 2)" + ("" if marche == "DOLLAR" else ' + "  " + (aTop ? "TopStep " + f_prixTop(role == 1 ? haut : bas) + "  " : "") + "VT Markets " + ' + px + "((role == 1 ? haut : bas)" + (" + vtF" if marche == "BTC" else "") + ")") + m.group(2) + "vue le ", s)
    assert n == 1, (marche, n)
    if marche == "BTC":      # l'ecart VT Markets est lu avant le dessin des zones
        i = s.index("float vtE = request.security("); j = s.index("    vtF := vtE\n", i) + len("    vtF := vtE\n")
        bloc, s = s[i:j], s[:i] + s[j:]
        a = "var box[] boites = array.new<box>()\n"
        assert bloc.count("\n") == 4 and s.count(a) == 1, bloc
        s = s.replace(a, bloc + a)
    if marche != "DOLLAR":      # zone touchee : elle s'allume, et l'etiquette d'entree clignote ; le refus se lit dans le tableau
        s, n = re.subn(r"boiteTouchee := (?:calc\.)?f_boite\((box\.new\(.*?), text=\"👆 ZONE TOUCHEE\".*", r"boiteTouchee := \1)", s)
        assert n == 1, (marche, n)
        s, n = re.subn(r'(?m)^( +)if motif != ""\n +array\.push\(etiqRangs, .*⛔ PAS D\'ENTREE .*\n +else\n', r'\1if motif == ""\n', s)
        assert n == 1, (marche, n)
    a = 'bar_index + (str.startswith(nom, "50") ? 74 : 44)'
    assert s.count(a) == 1
    return s.replace(a, "bar_index + 14")


def _args(s, i):
    """Arguments de l'appel dont la parenthese ouvrante est en i : (liste, fin)."""
    L, prof, chaine, d, j = [], 0, False, i + 1, i
    while True:
        c = s[j]
        if chaine:
            if c == "\\":
                j += 1
            elif c == '"':
                chaine = False
        elif c == '"':
            chaine = True
        elif c in "([":
            prof += 1
        elif c in ")]":
            prof -= 1
            if prof == 0:
                return L + [s[d:j].strip()], j + 1
        elif c == "," and prof == 1:
            L.append(s[d:j].strip())
            d = j + 1
        j += 1


def rectangles_egaux(s, marche):
    """2 janvier 2027, 21 h 51 : « resistance, order block, pourquoi tu mets pas la meme grandeur ? Pas des couleurs trop foncees, qu'on voie les bougies a travers. Les ecritures en extremite
    pour pas que ca couvre. Assure-toi qu'ils font tous la meme grandeur, en longueur ». Tous les rectangles vont de GAUCHE a DROITE bougies ; leurs noms sont ranges par prix dans le vide, apres
    la derniere bougie, jamais l'un sur l'autre (meme rangement que les etiquettes du plan)."""
    gauche, droite = "bar_index - 60", "bar_index + 48"
    n = 0
    while True:
        m = re.search(r"(?m)^( +)(array\.push\(\w+, |boiteVisee := )f_boite\(box\.new\(", s)
        if not m:
            break
        i = m.end() - 1
        boite, j = _args(s, i)                                      # box.new(...)
        reste, k = _args(s, s.index("f_boite(", m.start()) + 7)      # f_boite(...)
        fin = s.index("\n", k)
        nom = reste[9]
        boite = [x for x in boite if not x.startswith("text")]
        boite[0], boite[2] = gauche, droite
        ferme = ")" if m.group(2).startswith("array") else ""
        s = (s[:m.start()] + m.group(1) + m.group(2) + "box.new(" + ", ".join(boite) + ")" + ferme + "\n"
             + m.group(1) + f"f_nom({reste[7]}, {reste[8]}, {nom})" + s[fin:])
        n += 1
    assert n == 4, (marche, n)
    if marche != "DOLLAR":
        a = "boiteTouchee := box.new(bar_index - 50, array.get(zh, rAl), bar_index + 10,"
        assert s.count(a) == 1
        s = s.replace(a, f"boiteTouchee := box.new({gauche}, array.get(zh, rAl), {droite},")
        s, k = re.subn(r"(boiteTouchee := .*)color\.red, 60\)\)", r"\1color.red, 82))", s)
        assert k == 1
    # couleurs plus claires : les bougies se voient a travers
    for a, b, k in (("color.new(color.green, 85) : role == -1 ? color.new(color.red, 85) : color.new(color.orange, 85)", "color.new(color.green, 91) : role == -1 ? color.new(color.red, 91) : color.new(color.orange, 91)", 1),
                    ("bgcolor=color.new(c, 88)", "bgcolor=color.new(c, 94)", 1), ("bgcolor=color.new(c, 85)", "bgcolor=color.new(c, 91)", 1), ("bgcolor=color.new(color.blue, 65)", "bgcolor=color.new(color.blue, 85)", 1)):
        assert s.count(a) == k, (marche, a, s.count(a))
        s = s.replace(a, b)
    a = "var array<line> etF = array.new<line>()\n"
    assert s.count(a) == 1
    s = s.replace(a, a + "f_nom(float h, float b, string nom) =>\n"
                  '    label e = f_plan(bxR, etF, plE, plF, plD, etU, bar_index + 42, (h + b) / 2, array.get(str.split(nom, "\\nvue"), 0), "x", color.new(color.black, 100), color.white, color(na))\n'
                  "    label.set_tooltip(e, nom)\n    array.push(etL, e)\n")
    # RETEST et REPLI / REBOND : juste apres les rectangles, dans une seule colonne
    for a in ("    int x = bar_index + 14\n", "f_eti(etR, etF, etU, bar_index + 44, rpY,"):
        assert s.count(a) == 1, a
        s = s.replace(a, re.sub(r"bar_index \+ \d+", "bar_index + 62", a))
    return s


def un_seul_sens(s, marche):
    """2 janvier 2027, 21 h 52, vu sur le BTC : « SHORT CONFIRME » et « LONG prevu » en meme temps. Un seul plan a la fois : les traits de la zone s'effacent quand le plan affiche va dans l'autre sens,
    sauf pendant une pre-alerte du moteur. Affichage seul."""
    if marche == "DOLLAR":
        return s
    for a, b in (("int          scTr = 0 ", "var int      scDir = 0      // sens du plan affiche a la bougie d'avant\nint          scTr = 0 "),
                 ("        scTr := tS\n", "        bool oppose = not gOn and tS != 0 and scDir == -tS\n        scTr := oppose ? 0 : tS\n"),
                 ("        if tS != 0 and (close - tN) * tS >= 0 and not contre\n", "        if tS != 0 and (close - tN) * tS >= 0 and not contre and not oppose\n"),
                 ("            if not contre\n                color  cTr", "            if not contre and not oppose\n                color  cTr")):
        assert s.count(a) == 1, (marche, s.count(a), a)
        s = s.replace(a, b)
    m = re.search(r"(?m)^( *)scVu := scFix and \(scVu or .*\n", s)
    return s[:m.end()] + m.group(1) + "scDir := scVu ? scS : 0\n" + s[m.end():]


def avec_vt_message(s, marche):
    """2 janvier 2027, 21 h 21 : « sur le Telegram, il manque le prix, le VT Market, les positions, rajoute ca » (annule le « oui, sans VT Markets » de 0 h 15). Le message porte l'ecart fige
    du plan ; le robot en fait un bloc sous TopStep. L'or cote comme le graphique : rien a envoyer. Le dollar n'y est pas cote."""
    if marche == "DOLLAR":
        return s
    if marche == "BTC":
        a = "f_info(string t, string e, string j) =>"
        assert s.count(a) == 1
        s = s.replace(a, 'f_vtx(string t) => str.replace(t, "\\n", "\\n🔎 Ecart VT Markets  " + str.tostring(str.contains(t, "ZONE PROCHE") ? vtE : vtF, "0.0") + "\\n", 0)\n' + a)
        s, n = re.subn(r"((?:calc\.)?f_jtexte)\((t|tPlan)\)", r"\1(f_vtx(\2))", s)
        assert n == 2, n
    # 21 h 16 puis 21 h 24, meme entree 47061.16 : TopStep 47210 puis 47220. La pre-alerte de zone partait avec l'ecart du plan d'AVANT, le plan figeait le sien juste apres. Meme ecart des le premier message.
    a = '"\\nTopStep  entree " + f_top(ent) + ", SL " + f_top(array.get(zs, rg)) + ", TP " + f_top(array.get(z1, rg)) + " / " + f_top(array.get(z2, rg)) + " / " + f_top(array.get(z3, rg))'
    assert s.count(a) == 1, s.count(a)
    s = s.replace(a, re.sub(r"f_top\((.+?)\)(?= \+|$)", r"f_top(\1 + eZ)", a))
    a = "    float ent = sz == 1 ? hz : bz\n"
    assert s.count(a) == 1
    return s.replace(a, a + "    float eZ = touchee ? 0.0 : ecartTop - ecF\n")


def avec_cloture_attendue(s):
    """La ligne 1 min suit aussi la cloture que le texte du tableau demande d'attendre : elle clignote jusqu'au declencheur, et prend la couleur du moteur quand LUI confirme. Une fois le
    declencheur passe, elle redevient celle de son unite : 18 h 23, verte pour le scenario long a cote d'un SHORT PRET en 1 min."""
    a = "// Alerte et Telegram : un scenario est annonce une fois"
    assert s.count(a) == 1
    return s.replace(a, "if barstate.islast and vSens == 0 and (gOn or (scE == 2 or scE == 3) and not scOk)\n    f_cloture(3, calc.f_reste(\"1\"), not gOn ? 0 : gSens == 1 ? 1 : 2, true)\n" + a)


def avec_boucle_unites(s):
    """Les 8 lignes du tableau : meme fonction, memes valeurs, appelee dans une boucle. TradingView recopie une fonction a chaque appel ecrit : l'or depassait sa limite de 1 223 jetons."""
    L = re.findall(r'(?m)^    f_duree\((\d+), ("[^"]+"), ("[^"]+"), (.+?), (.+?), (.+?), (.+)\)$', s)
    assert [x[0] for x in L] == [str(i) for i in range(3, 11)], L
    i = s.index('    f_duree(3, "1 min"'); j = s.index("\n", s.index('    f_duree(10, "Semaine"')) + 1
    col = lambda c, f="{}": "array.from(" + ", ".join(f.format(x[c]) for x in L) + ")"
    s = s[:i] + f"""    uN = {col(1)}
    uC = {col(2, "calc.f_reste({})")}
    uT = {col(3)}
    uV = {col(4)}
    uR = {col(5)}
    uB = {col(6)}
    for i = 0 to 7
        f_duree(i + 3, array.get(uN, i), array.get(uC, i), array.get(uT, i), array.get(uV, i), array.get(uR, i), array.get(uB, i))
""" + s[j:]
    for a, b in (("f_duree(int r, string nom, string ut, ", "f_duree(int r, string nom, string rs, "), ("    string rs = calc.f_reste(ut)\n", "")):
        assert s.count(a) == 1, a
        s = s.replace(a, b)
    # f_duree, f_voyant et f_cloture recoivent ce qu'elles lisaient dehors : elles vivent alors dans la bibliotheque, qui ne compte pas dans la limite.
    q = re.search(r"(?m)^    int q = (r == 10 .+)\n", s)
    s = s.replace(q.group(0), "", 1)
    assert s.count("    int g = f_fibC(r)\n") == 1
    s = s.replace("    int g = f_fibC(r)\n", "").replace("float rt, int b) =>\n    table.cell(t, 0, r, nom", "float rt, int b, int q, int g) =>\n    table.cell(t, 0, r, nom")
    s = s.replace("array.get(uB, i))\n", "array.get(uB, i), " + re.sub(r"\br\b", "(i + 3)", q.group(1)) + ", f_fibC(i + 3))\n")
    for f in ("f_voyant", "f_cloture", "f_duree", "f_titre"):
        s = re.sub(rf"(?<![\w.]){f}\((?!int )", f + "(t, tx, FOND_DUREE, ", s)
        s, n = re.subn(rf"(?m)^{f}\(int ", f + "(table t, string tx, color FOND_DUREE, int ", s)
        assert n == 1, f
    return s


def avec_prix_zones(s, marche):
    """2 janvier 2027, 17 h 37 : « les zones d'achat et short, il y a bien TopStep et VT Markets ». Elles n'avaient que le prix TradingView : memes trois lignes que toutes les autres etiquettes."""
    if marche == "DOLLAR":      # cote ni chez TopStep ni chez VT Markets
        return s
    a = 'str.tostring(rang) + "\\n" + calc.f_px(niv) + "  (" + f_nomForce(t, cote)'
    assert s.count(a) == 1, s.count(a)
    return s.replace(a, 'str.tostring(rang) + "\\n" + f_trio(niv) + "\\n(" + f_nomForce(t, cote)')


def avec_plan_fixe(s, marche):
    """2 janvier 2027, 15 h 33 : « une fois qu'elles ont ete en prealerte, elles restent fixes, il n'y a que le prix du marche qui bouge ». Constate en direct : entree TopStep annoncee 47065
    a 15 h 28, 47040 au tableau a 15 h 35. Quatre causes : (1) un nouveau calcul remplacait l'entree, le SL et les TP d'une pre-alerte encore en attente ; (2) le SL etait recalcule avec l'ATR
    du moment de l'entree ; (3) un scenario d'arriere-plan reprenait l'ecart TopStep / VT Markets pendant une pre-alerte ou une position ; (4) chaque deplacement du SL suiveur aussi.
    Une pre-alerte n'est plus remplacee : elle est tenue, puis entree ou annulee ; la suivante part au plus tot une minute apres l'annulation."""
    def r(a, b, n=1):
        nonlocal s
        assert s.count(a) == n, (s.count(a), a[:130])
        s = s.replace(a, b)
    # 15 h 40 : « pourquoi tu as enleve le retest du long et du short ? ne enleve plus jamais quelque chose ». Le code les cachait pendant une pre-alerte ou une position : toujours la.
    i = s.index("    f_marque(rtS, "); j = s.index("\n", s.index("    f_marque(rtL, ", i)) + 1
    marques, s = s[i:j], s[:i] + s[j:]
    k = s.index("// REPLI PROBABLE, dessin seul.")
    s = s[:k] + "if barstate.islast and bonneUT and voirScen\n" + marques + "    if vSens != 0 or gOn\n        table.cell_set_text(t, 0, 1, entV + \"\\n\" + scRt + fbT)\n" + s[k:]
    i = s.index('string scNivx = "'); j = s.index("\n", i)
    s = s[:i] + "string scRt = " + s[i + len("string scNivx = "):j] + "\nstring scNivx = scRt" + s[j:]
    # Textes faux releves le 2 janvier : le marche etait parti dans le bon sens, pas contre ; et l'entree se fait au retour, plus a la cloture.
    r('"Zone cassee, ou marche reparti contre. Nouveau scenario dans 1 minute."', '((close - array.get(gel, 2)) * scS >= 0 ? "Le prix est parti sans passer par l\'entree." : "Zone cassee, ou aucun retournement.") + " Nouveau scenario dans 1 minute."')
    r(", entree a la cloture de cette bougie", ", puis entree au retour sur la ligne")
    # meme recherche, deja ecrite dans f_roleZone : elle passe avant son premier usage
    if "int apRole = 0\n" in s:
        i = s.index("int apRole = 0\n"); j = s.index("            apRole := array.get(zr, i)\n", i) + len("            apRole := array.get(zr, i)\n")
        k = s.index("f_roleZone(float b, float h) =>\n"); q = s.index("\n    v\n", k) + 7
        f = s[k:q]
        s = s[:k] + s[q:]
        s = s[:i] + f + "int apRole = f_roleZone(apBas, apHaut)\n" + s[j:]
    if marche == "DOLLAR":      # aucune entree, aucun prix TopStep
        return s
    # L'abonnement TradingView recoit CME et COMEX avec 10 minutes de retard (delayed_streaming_600) : la meme minute n'existait jamais des deux cotes en direct, et l'ecart TopStep restait
    # bloque a sa valeur du chargement (138 au graphique, 163 dans l'alerte, 15 h 28). La minute comparee est celle d'il y a un quart d'heure, connue partout : memes prix en direct,
    # sur Telegram et apres un rechargement.
    for x in ('"CME:MBT1!"', '"COMEX:GC1!"'):
        s = s.replace(x + ', "1", [time, close]', x + ', "1", [time[1], close[1]]')
    i = s.index("    var float[] ecarts = array.new<float>()\n"); fin = "    float ecartMesure = array.size(ecarts) >= 5 ? array.median(ecarts) : na\n"; j = s.index(fin, i) + len(fin)
    s = s[:i] + "    float ecartMesure = f_ecart(tFut, cFut)\n" + s[j:]
    r("f_moteur() =>\n", ECART + "f_moteur() =>\n")
    r("    bool ouvrir = false\n", "    bool ouvrir = false\n    bool tenue = gSens != 0      // une pre-alerte attend : rien ne la remplace\n")
    r("        pret := pret and not ouvrir\n", "        pret := pret and not tenue\n")
    r(" and libre and not ouvrir", " and libre and not tenue")
    if marche == "BTC":
        plafond = "pSens * math.min(math.abs(pEnt - pStop), 50, 0.5 * atr15)\n"
        r("    if ouvrir\n        pStop := pEnt - " + plafond, "")
        r("        gStop := pStop\n", "        gStop := pEnt - " + plafond)
    r(" or nz(vSui) != nz(vSui[1])\n", "\n")
    r("            ecF := ecartTop\n" + ("            vtF := vtE\n" if marche == "BTC" else ""), "            if not auMoteur\n                ecF := ecartTop\n" + ("                vtF := vtE\n" if marche == "BTC" else ""), 2)
    r("bool majE = ", "bool auMoteur = vSens != 0 or gSens != 0      // pre-alerte ou position : l'ecart des plateformes est celui de l'annonce\nbool majE = ")
    return s


def avec_ligne_vraie(s, marche):
    """2 janvier 2027, 18 h 40 : « lorsqu'il rentre sur la zone d'entree, fais clignoter la ligne ». Pendant une pre-alerte, la ligne d'entree clignote toujours, meme 4 h contraire
    (order block : elle restait invisible) ; et le trait « annule avant entree » est au niveau ou le moteur annule vraiment, son SL, plus au bord de la zone. Affichage seulement."""
    if marche == "DOLLAR":      # aucune entree
        return s
    for a, b in (("float tN = gOn ? (tS == 1 ? tB : tH) : f_limite(tB, tH, tS)", "float tN = gOn ? gStop : f_limite(tB, tH, tS)"),
                 ("        bool contre = nz(d240) == -tS\n", "        bool contre = not gOn and nz(d240) == -tS\n"),
                 ("int   tS = cE > 0 ? cS : gOn ? gSens :", "int   tS = gOn ? gSens : cE > 0 ? cS :")):
        assert s.count(a) == 1, (s.count(a), a)
        s = s.replace(a, b)
    return s


def avec_annonce_tenue(s, marche):
    """2 janvier 2027, 19 h 47 : « on recoit une prealerte et je vois pas le pre-tracage », « quand il vient tester l'entree, ca la fait clignoter ». Constat en direct : LONG 47098,34 annonce a 19 h 10,
    remplace a l'ecran par un SHORT 47470,69 jamais annonce et d'ou le moteur n'entre pas (niveau repere). Sur 9 jours BTC : 208 des 316 plans traces etaient des reperes.
    (1) un plan annonce sur Telegram reste trace jusqu'a son contact ou sa fin, dite sur Telegram : SL franchi, TP 1 depasse, bloc remplace, ou 4 heures ; (2) un repere est nomme repere ;
    (3) au premier contact, la ligne d'entree clignote. Affichage et annonces : le moteur n'en lit rien."""
    dol = marche == "DOLLAR"
    cli = "scE > 1" if dol else "scE > 1 and scU != 0"
    for a, b in (("bool autreN = ici > 1.25 and (", "bool autreN = not scDit and ici > 1.25 and ("),
                 ("if tenu and tch == 0\n", "if tenu and (tch == 0 or scDit and tch != scS)\n"),
                 ("else if tenu ? tch != 0 : scE <= 1 or tch != 0 and (scE == 5 or tch != scS)", "else if tenu ? tch != 0 and not scDit : scE <= 1 or tch != 0 and (scE == 5 or tch != scS and not scDit)"),
                 ("    if scNeuve\n        scDit  := true\n", "    if scNeuve\n        scDit  := true\n        scVu   := scFix      // annonce = trace, des la meme minute\n"),
                 (": i == 1 ? #b8560b : color.gray", f": i == 1 ? #b8560b : i == 0 and {cli} ? (int(timenow / 1000) % 2 == 0 ? color.lime : color.yellow) : color.gray"),
                 ("width=i == 1 ? 3 : i == 0 ? 2 : 1, style=line.style_dotted))", f"width=i == 1 ? 3 : i == 0 ? ({cli} ? 4 : 2) : 1, style=line.style_dotted))")):
        if dol and "scDit" in b:      # le dollar n'annonce rien sur Telegram : rien a tenir
            continue
        assert s.count(a) == 1, (marche, s.count(a), a)
        s = s.replace(a, b)
    if not dol:
        # un repere ne promet pas d'entree
        a = '"\\napres contact de la zone\\npuis retour = entree" : i == 6'
        assert s.count(a) == 1, s.count(a)
        s = s.replace(a, '(scU == 0 ? "\\nrepere, pas d\'entree" : "\\napres contact de la zone\\npuis retour = entree") : i == 6')
        # 20 h 07 : « ALIGN n'entre pas : la 4 h est contre » sous un order block 15 min, alors que le moteur y entre quelle que soit la 4 h (parBk).
        a = ': d240 == -scS ? "\\n⛔ ALIGN n'
        assert s.count(a) == 1 and ("libre and not tenue and (d240 != -bkS)" in s) == (marche == "GOLD"), s.count(a)
        if marche == "BTC":      # sur l'or, le moteur refuse vraiment un order block contre la 4 h
            s = s.replace(a, ': scU >= 0 and d240 == -scS ? "\\n⛔ ALIGN n')
        a = 'array.from("A SURVEILLER", "SL", "TP 1", "TP 2", "TP 3")'
        assert s.count(a) == 1, s.count(a)
        s = s.replace(a, a.replace('"A SURVEILLER"', 'scU == 0 ? "REPERE, pas d\'entree :" : "A SURVEILLER"'))
    return s


def final(marche):
    s = sans_test(complet(marche))
    if not FIXES[marche]["moteurActif"]:
        return avec_confirme_cote(avec_annonce_tenue(avec_boucle_unites(avec_prix_zones(avec_cloture_attendue(avec_plan_range(avec_fin_annoncee(en_parametres(avec_pret(avec_etiquettes(avec_jour(avec_plan_fixe(avec_fibo(avec_verrou(avec_lecture(sans_mesure(alleger(figer(s, marche))), marche), marche), marche), marche), marche), marche)))))), marche)), marche), marche)
    s = avec_strategie(s)
    s = avec_accord(s, marche)
    s = alleger(en_boucle(figer(avec_vt(s, marche), marche)))
    for nom in ("solide", "estBtc", "estOr", "DEBUT_ACCORD", "repart", "m1Veto", "finDecl", "bordZone"):      # valeurs pures que plus personne ne lit
        if len(re.findall(rf"\b{nom}\b", nu(s))) == 1:
            s = re.sub(rf"(?m)^ *(?:bool |float |int )?{nom} = .*\n", "", s)
    s = sans_mesure(sans_mort(s))
    s = regrouper(s)
    return avec_confirme_cote(avec_annonce_tenue(avec_ligne_vraie(avec_boucle_unites(avec_prix_zones(avec_cloture_attendue(avec_plan_range(avec_fin_annoncee(en_parametres(avec_pret(avec_etiquettes(avec_jour(avec_plan_fixe(avec_fibo(avec_verrou(avec_lecture(avec_retour(sans_or(s) if marche == "BTC" else s, marche), marche), marche), marche), marche), marche), marche)))))), marche)), marche), marche), marche)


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
    if "bool parBk" in texte:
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
