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
voirScen   = input.bool(true, "Afficher le SCENARIO ATTENDU (niveau a tester, confirmations qui manquent)", group=gA)
placeScen  = input.string("Haut droite", "Place du scenario attendu", options=["Haut droite", "Haut centre"], group=gA)
envoiScen  = input.bool(true, "Alerte et Telegram : scenario attendu, retest, invalidation", group=gA)
envoiSuivi = input.int(5, "Commenter la position toutes les (minutes, 0 = eteint)", minval=0, maxval=60, group=gA)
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
    hi := d >= 0 ? math.max(nz(hi, high), high) : hi
    lo := d <= 0 ? math.min(nz(lo, low), low) : lo
    if d >= 0 and hi - low >= 3 * a
        d := -1
        lo := low
    else if d <= 0 and high - lo >= 3 * a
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
        for s in array.from(1, -1)
            for x = 0 to 2
                f_ob1(array.get(f_reperesDe(s, false), x), array.get(f_reperesDe(s, true), x), s, x == 0 ? "15 min" : x == 1 ? "1 h" : "4 h")
    if voirRetest
        f_bloc(etat.rtVB, etat.rtVH, color.fuchsia, "SUPPORT CASSE = RESISTANCE A RETESTER\\n" + f_bords2(etat.rtVB, etat.rtVH))
        f_bloc(etat.rtAB, etat.rtAH, color.blue, "RESISTANCE CASSEE = SUPPORT A RETESTER\\n" + f_bords2(etat.rtAB, etat.rtAH))
    if voirVif
        // L'extreme 15 min en cours devient une zone confirmee apres 3 ATR ; des 1 ATR de rebond, on montre ou elle se construit.
        int sV = -vifS
        if sV != 0 and (close - vifX) * sV >= vifA
            f_bloc(vifX - 0.5 * vifA, vifX + 0.5 * vifA, sV == 1 ? color.lime : color.orange, (sV == 1 ? "SUPPORT" : "RESISTANCE") + " 15 min EN CONSTRUCTION\\nconfirme a " + f_px(vifX + sV * 3 * vifA), true)
        f_bloc(vif5AB, vif5AH, color.lime, "ORDER BLOCK 5 min ACHETEUR EN CONSTRUCTION", true)
        f_bloc(vif5VB, vif5VH, color.orange, "ORDER BLOCK 5 min VENDEUR EN CONSTRUCTION", true)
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
// Order blocks 15 min, 1 h, 4 h et niveau casse a retester, d'un cote : lus une fois, servis au dessin et au scenario.
f_reperesDe(int s, bool haut) => s == 1 ? (haut ? array.from(etat.o15AH, etat.o60AH, ob4AH, etat.rtAH) : array.from(etat.o15AB, etat.o60AB, ob4AB, etat.rtAB)) : haut ? array.from(etat.o15VH, etat.o60VH, ob4VH, etat.rtVH) : array.from(etat.o15VB, etat.o60VB, ob4VB, etat.rtVB)
f_bords2(float b, float h) => f_px(b) + " - " + f_px(h) + "  50 % " + f_px((b + h) / 2)
// Blocs des trois tableaux : texte blanc et net, place a gauche du bloc.
f_bloc(float b, float h, color c, string nom, bool vif = false) =>
    if not na(b)
        array.push(trous, box.new(bar_index - (vif ? 25 : 60), h, bar_index + 10, b, border_color=color.new(c, 10), border_style=vif ? line.style_dashed : line.style_solid, border_width=vif ? 2 : 1, bgcolor=color.new(c, vif ? 90 : 82), text=nom, text_color=color.new(color.white, 5), text_size=size.small, text_halign=text.align_left))
f_ob1(float b, float h, int s, string ut) =>
    if not na(b) and math.abs(close - (b + h) / 2) <= porteeZones * atr15
        f_bloc(b, h, s == 1 ? color.green : color.red, "ORDER BLOCK " + ut + (s == 1 ? " ACHETEUR " : " VENDEUR ") + f_bords2(b, h) + (close <= h and close >= b ? "\\nTOUCHE" : ""))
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
    ("bool preAlerte = bonneUT and moteurActif and barstate.isconfirmed and gOn", '''// ═══ SCENARIO ATTENDU ═══
// Adel, 1er janvier 2027 : « que l'indicateur nous montre precisement ce que nous attendons du marche avant de prendre position ».
// Lecture des zones, tendances et RSI deja calcules : aucun niveau nouveau, aucune entree. Seul le moteur autorise une entree.
// La zone la plus proche dans le sens s ; u : unite de la zone du moteur, 0 = repere d'ou le moteur n'entre pas seul.
f_cible(int s) =>
    float b = na
    float h = na
    string n = ""
    int u = 0
    bb = array.concat(f_reperesDe(s, false), na(zb) ? array.new<float>() : zb)
    hh = array.concat(f_reperesDe(s, true), na(zb) ? array.new<float>() : zh)
    array<string> nn = array.from("order block 15 min", "order block 1 h", "order block 4 h", s == 1 ? "ancienne resistance cassee" : "ancien support casse")
    for x = 0 to array.size(bb) - 1
        bool e = x > 3
        float bx = array.get(bb, x)
        float hx = array.get(hh, x)
        if (not e or array.get(zr, math.max(x - 4, 0)) == s) and (s == 1 ? close >= bx and hx > nz(h) : close <= hx and bx < nz(b, 1e10))
            b := bx
            h := hx
            u := e ? array.get(zt, x - 4) : 0
            n := e ? (s == 1 ? "support " : "resistance ") + f_force(u) : array.get(nn, x)
    [b, h, n, u]
var int    scS  = 0      // sens attendu
var int    scE  = 0      // 1 niveau a surveiller, 2 retest en cours, 3 retest valide, 4 entree autorisee, 5 invalide
var float  scB  = na
var float  scH  = na
var string scN  = ""
var int    scU  = 0
var int    scT  = na
var bool   scOk = false      // la cloture 1 min de confirmation est faite
var bool   scDit = false     // ce scenario a ete annonce : sa suite l'est aussi
var int    scBip = na
var float  scBipB = na
if barstate.isconfirmed and scE <= 1
    int note = nz(etat.d1) + nz(d3brut) + nz(d5) + 2 * nz(d15) + 2 * (virS != 0 ? virS : int(math.sign(virA) - math.sign(virV)))
    scS := math.abs(note) >= 3 or scS == 0 ? int(math.sign(note)) : scS
[cB1, cH1, cN1, cU1] = f_cible(scS)
[oB, oH, oN, _] = f_cible(-scS)
float scV = f_valide(scS, scS == 1 ? cP : cQ, scB, scH)
if bonneUT and barstate.isconfirmed and not na(atr15)
    if vSens != 0 or gOn
        scE := 4
        scS := vSens != 0 ? vSens : gSens
    else
        scE := scE == 4 or scE == 5 and time - scT >= 600000 ? 0 : scE
        if scE == 2 or scE == 3
            float loinS = (close - (scS == 1 ? scH : scB)) * scS
            scOk := scOk or (close - scV) * scS > 0
            if (close - (scS == 1 ? scB : scH)) * scS < 0
                scE := 5
                scT := time
            else
                scE := loinS > 2 * atr15 or time - scT > 14400000 ? 0 : loinS > 0 ? 3 : 2
        if scE <= 1
            scB := cB1
            scH := cH1
            scN := cN1
            scU := cU1
            scOk := false
            scE := scS == 0 or na(scB) ? 0 : (scS == 1 ? low <= scH : high >= scB) ? 2 : 1
            if scE == 2
                scT := time
float scNiv = scS == 1 ? scH : scB      // le bord que le prix doit venir tester
float scOpp = scS == 1 ? oB : oH      // le niveau d'en face
string scMot = scS == 1 ? "LONG" : scS == 0 ? "INDECIS" : "SHORT"
string scCl = "cloture 1 min " + (scS == 1 ? "au-dessus de " : "sous ") + f_px(scV)
string scManque = ""
if scE >= 1 and scE <= 3
    scManque := (scE == 1 ? "\\n- retour du prix dans la zone" : "") + (scOk ? "" : "\\n- " + scCl)
         + (d3brut == scS and d5 == scS ? "" : "\\n- 3 et 5 min dans le sens " + scMot)
         + (d240 == -scS ? "\\n- la 4 h est contre : ALIGN n'entre pas" : "")
         + (not moteurActif ? "\\n- dollar : information pour l'or" : scU == 0 ? "\\n- zone repere : ALIGN n'entre pas seul ici" : f_zoneEntree(scU, scS) ? "" : "\\n- RSI 5 et 15 min a " + (scS == 1 ? "30 ou moins" : "70 ou plus"))
string scEtat = scE == 3 and scOk ? "RETEST VALIDE ET CONFIRME" : vSens != 0 ? "POSITION ACTIVE" : array.get(array.from("PAS ENCORE DE ZONE", "NIVEAU A SURVEILLER", "RETEST EN COURS", "RETEST VALIDE, CONFIRMATION EN ATTENTE", "ENTREE AUTORISEE", "SCENARIO INVALIDE"), scE)
string scAction = scE == 1 ? "Attendre le retour vers " + f_px(scNiv) + ", puis la confirmation. N'entre pas encore."
     : scE == 2 or scE == 3 and not scOk ? (scE == 2 ? "Le prix teste la zone" : "La zone tient") + ". Attendre la " + scCl + "."
     : scE == 3 ? (d240 == -scS or scU == 0 ? "Confirme, mais ALIGN n'entre pas ici : voir ce qui manque." : "Confirme. Attendre le message d'entree.")
     : scE == 4 ? "Suivre Entree, SL et TP traces sur le graphique."
     : scE == 5 ? "Zone cassee en cloture. Nouveau scenario dans quelques minutes." : "Attendre que 1, 3, 5 et 15 min choisissent un sens."
f_lit(int d, float v) => (d == scS ? "dans le sens" : d == -scS ? "encore contre" : "neutre") + ", RSI " + str.tostring(v, "#") + (v <= 30 ? " TROP VENDU" : v >= 70 ? " TROP ACHETE" : "")
var table ts = table.new(placeScen == "Haut centre" ? position.top_center : position.top_right, 2, 12, border_width=1)
f_sc(int l, string a, string b, color c = #0b0e14) =>
    table.cell(ts, 0, l, a, text_color=color.white, text_size=tx, text_halign=text.align_left, bgcolor=c)
    table.cell(ts, 1, l, b, text_color=color.white, text_size=tx, text_halign=text.align_left, bgcolor=c)
f_attente(float v, string nom, color c) =>
    array.push(trRangs, line.new(bar_index - 15, v, bar_index + 45, v, color=c, width=2))
    array.push(etiqRangs, label.new(bar_index + 45, v, nom + "\\n" + f_px(v) + "  TopStep " + f_top(v), style=label.style_label_left, color=c, textcolor=color.white, size=size.small))
if barstate.islast and voirScen and bonneUT
    table.clear(ts, 0, 0, 1, 11)
    color scC = scE == 5 or scS == 0 ? color.gray : scS == 1 ? #1b8f5a : #c0392b
    f_sc(0, "SCENARIO " + scMot + "\\n" + scEtat, scAction, scC)
    f_sc(1, "1 min", virS == scS and scS != 0 ? "retournement casse" : (scS == 1 ? virA : virV) == 1 ? "retournement : casser " + f_px(scS == 1 ? virH : virB) : f_lit(etat.d1, etat.rsi1))
    f_sc(2, "3 min", f_lit(d3brut, rsi3))
    f_sc(3, "5 min", f_lit(d5, rsi5))
    f_sc(4, "15 min", f_lit(d15, rsi15))
    f_sc(5, "1 h", f_lit(d60, etat.rsi60))
    f_sc(6, "4 h", f_lit(d240, etat.rsi240))
    if scE >= 1 and scE <= 3
        f_sc(7, "A tester", f_px(scNiv) + "   TopStep " + f_top(scNiv))
        f_sc(8, "Zone de retest", f_px(scB) + " - " + f_px(scH) + "\\n" + scN + ", 50 % : " + f_px((scB + scH) / 2))
        f_sc(9, scS == 1 ? "Resistance a surveiller" : "Support a surveiller", f_px(scOpp) + "   TopStep " + f_top(scOpp) + "\\n" + oN)
        f_sc(10, "Declencheur", scCl + "\\nTopStep " + f_top(scV))
        f_sc(11, "Il manque", scManque == "" ? "rien : attendre le message d'entree" : str.substring(scManque, 1))
        f_attente(scNiv, (scE == 1 ? "⏳ A TESTER POUR UN " : "👆 RETEST ") + scMot, scC)
        f_attente(scOpp, (scS == 1 ? "RESISTANCE" : "SUPPORT") + " A SURVEILLER", #b8860b)
        if scU == 0
            f_attente(scV, "DECLENCHEUR " + scMot + " : cloture 1 min", #0e7c86)
// Alerte et Telegram : un scenario est annonce une fois (meme zone : 4 h ; deux zones : 20 min), puis sa suite. Jamais une entree.
int scAvant = nz(scE[1])
if envoiScen and moteurActif and bonneUT and barstate.isconfirmed
    if scE <= 1 and scAvant > 1 or scE == 4
        scDit := false
    bool scNeuve = scE == 1 and math.abs(close - scNiv) <= 3 * atr15 and time - nz(scBip) >= 1200000 and (math.abs(scB - nz(scBipB)) > 0.5 * atr15 or time - scBip >= 14400000)
    string scTitre = scNeuve ? "🧭 SCENARIO " + scMot + " EN PREPARATION" : not scDit ? "" : scE == 2 and scAvant == 1 ? "👆 RETEST EN COURS, " + scMot : scE == 3 and scOk and not scOk[1] ? "✅ RETEST CONFIRME, " + scMot : scE == 5 and scAvant != 5 ? "❌ SCENARIO " + scMot + " INVALIDE" : ""
    if scNeuve
        scDit  := true
        scBip  := time
        scBipB := scB
    if scTitre != ""
        string tSc = scTitre + " — " + syminfo.ticker + "  " + f_px(close) + f_bipTop(close)
             + "\\nA tester  " + f_px(scNiv) + f_bipTop(scNiv) + "\\nRetest  " + f_px(scB) + " - " + f_px(scH) + ", 50 % " + f_px((scB + scH) / 2) + " (" + scN + ")"
             + "\\nEn face  " + f_px(scOpp) + f_bipTop(scOpp) + (scManque == "" ? "" : "\\nIl manque" + scManque) + "\\n" + scAction
             + "\\nInformation : attends le message d'entree."
        alert(f_bip(tSc, f_jbase("PREPARATION") + f_jsens(scS) + (scNeuve ? f_jp("zone_low", scB) + f_jp("zone_high", scH) : "") + f_jtexte(tSc)), alert.freq_once_per_bar_close)

''', "avant"),
    ("            progD := progD or danger\n", '''        // Adel, 1er janvier 2027 : « il commente le marche en temps reel de tout ce qui se passe ». Prix, tendances et RSI du graphique seul.
        else if barstate.isconfirmed and envoiSuivi > 0 and (time_close - vHeure) % (envoiSuivi * 60000) < 60000
            int pour = (nz(etat.d1) + nz(d3brut) + nz(d5) + nz(d15)) * vSens
            float gPts = (close - vEnt) * vSens
            string tCom = "🎙 EN DIRECT — " + syminfo.ticker + "  " + (vSens == 1 ? "ACHAT" : "VENTE") + "  " + f_px(close) + f_bipTop(close)
                 + "\\n" + (gPts >= 0 ? "En gain de +" : "En perte de ") + f_px(gPts) + " pts depuis l'entree"
                 + "\\nTendances : 1 min " + f_fleche(etat.d1) + ", 3 min " + f_fleche(d3brut) + ", " + ligneSens
                 + "\\nRSI" + f_rsiTexte("1 min", etat.rsi1) + f_rsiTexte("3 min", rsi3) + f_rsiTexte("5 min", rsi5) + f_rsiTexte("15 min", rsi15)
                 + "\\n" + (pour >= 2 ? "Le mouvement continue dans ton sens." : pour <= -2 ? "Le marche va contre toi : respecte le stop." : "Le marche hesite.") + (f_surchauffe(vSens, rsi5, rsi15) ? " Surcharge 5 et 15 min : un repli est possible." : "")
                 + (na(cible) ? "" : "\\nProchain objectif : TP " + str.tostring(tpN) + "  " + f_px(cible) + f_bipTop(cible)) + "\\nStop en place  " + f_px(stopEff) + f_bipTop(stopEff)
            alert(f_bip(tCom, f_jbase("PROGRESSION") + f_jscen(scenSuivi) + f_jsens(vSens) + f_jpos() + f_jtexte(tCom)), alert.freq_once_per_bar_close)
''', "apres"),
]
# (texte v64, texte affiche) : des libelles et des noms de variables ignorees, jamais un calcul.
LIBELLES = [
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
