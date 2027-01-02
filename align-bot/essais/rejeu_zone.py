"""Mesure seulement (2 janvier 2027, 11 h 07) : le vrai moteur BTC rejoue sur l'historique charge, avec quatre facons d'entrer sur une zone. Jamais pose sur les pages d'Adel, aucune alerte.
RETOUR (12 h 14, « il doit revenir tester le point d'entree ») : apres la confirmation, entree seulement si le prix revient toucher le niveau (1), ou la moitie du chemin (2),
dans les 60 minutes et avant TP 1. 0 en service : entree a la cloture de confirmation.
TRAIT : la confirmation 1 min casse le creux / sommet des TRAIT dernieres bougies, s'il est plus proche que la derniere structure (0 en service).
PALIER : le stop remonte a l'entree apres PALIER fois le risque (1 en service).
0 : regle en service. 1 : ordre place dans la zone pour que le SL plafonne tombe derriere elle. 2 : pas d'entree si ce SL tombe dans la zone. 3 : SL de la structure, sans plafond."""
import sys
from pathlib import Path

ICI = Path(__file__).parent
sys.path.insert(0, str(ICI.parent))
import pine_trois as p


def rejeu(marche="BTC", cap="50"):
    s = p.final(marche)
    s = s[:s.index("Etat lu = request.security(")]
    i = s.rindex("    barstate.islast or time > timenow - 3 * 86400000 ? Etat.new(")
    s = s[:i] + ("    [ouvrir ? vSens : 0, vEnt, vStop, parBk ? 1 : 0, cB, cH, finPos == \"\" ? 0 : finPos == \"STOP TOUCHE\" ? 1 : finPos == \"DERNIER TP ATTEINT\" ? 2 : 3, finPrix, finSens, vObj, (vT1 ? 1 : 0) + (vT2 ? 1 : 0) + (vT3 ? 1 : 0), atr15]\n")
    def r(a, b):
        nonlocal s
        assert s.count(a) == 1, (s.count(a), a)
        s = s.replace(a, b)
    r(f'indicator("TABLEAU {marche}", shorttitle="TABLEAU {marche}"', 'indicator("ALIGN ESSAIS", shorttitle="ALIGN ESSAIS"')
    r('int DEBUT_MOTEUR = timestamp("Europe/Paris", 2027, 1, 2, 1, 0)', 'int DEBUT_MOTEUR = timestamp("Europe/Paris", 2026, 12, 22, 12, 0)\nint VARIANTE = input.int(0, "Variante", minval=0, maxval=3)')
    r("    if barstate.isconfirmed\n        if gSens != 0\n            bool touche", f"""    float zCap = math.min(math.abs(pEnt - pStop), {cap}, 0.5 * atr15)
    float zLoin = pSens == 1 ? cB - 0.05 * atr15 : cH + 0.05 * atr15
    bool zDans = pret and (pEnt - pSens * zCap - zLoin) * pSens > 0      // le SL tombe avant le bord loin de la zone
    if VARIANTE == 1 and zDans
        pEnt := zLoin + pSens * zCap
    if VARIANTE == 2 and zDans
        pret := false
    if barstate.isconfirmed
        if gSens != 0
            bool touche""")
    r("timenow - 5 * 86400000", "timenow - 13 * 86400000")
    a = f"        pStop := pEnt - pSens * math.min(math.abs(pEnt - pStop), {cap}, 0.5 * atr15)\n"
    if marche == "BTC":      # l'or n'a pas ce plafond sur le chemin des zones
        r(a, "        if VARIANTE != 3 or parBk\n    " + a)
    r("float brut = rPlan > 0 and (vExt - vEnt) * vSens >= rPlan ?", "float brut = rPlan > 0 and (vExt - vEnt) * vSens >= PALIER * rPlan ?")
    r("                cC := cS == 1 ? dH1 : dL1\n", "                cC := TRAIT == 0 ? (cS == 1 ? dH1 : dL1) : cS == 1 ? math.min(nz(dH1, 1e10), hTr) : math.max(nz(dL1), bTr)\n")
    r("    var float dL1 = na\n", "    var float dL1 = na\n    float hTr = ta.highest(high, math.max(TRAIT, 1))[1]\n    float bTr = ta.lowest(low, math.max(TRAIT, 1))[1]\n")
    r('"Variante", minval=0, maxval=3)', '"Variante", minval=0, maxval=3)\nfloat PALIER = input.float(1.0, "Palier", minval=0.5)\nint TRAIT = input.int(0, "Trait", minval=0)\nint RETOUR = input.int(0, "Retour", minval=0, maxval=2)\nint FILTRE = input.int(0, "Filtre", minval=0, maxval=1)')
    r("    if parBk\n        ouvrir := true\n        gSens := 0\n", "    if parBk\n        ouvrir := RETOUR == 0\n        gSens := 0\n")
    r("        pEnt  := close\n        pStop := close - bkS * math.min(" + cap + ", 0.5 * atr15)", "        pEnt  := RETOUR == 0 ? close : RETOUR == 1 ? bkP : (close + bkP) / 2\n        pStop := pEnt - bkS * math.min(" + cap + ", 0.5 * atr15)")
    r("            pObj3 := pEnt + kD\n", "            pObj3 := pEnt + kD\n        if RETOUR > 0\n            gSens := bkS\n            gEnt := pEnt\n            gStop := pStop\n            gO1 := pObj1\n            gO2 := pObj2\n            gO3 := pObj3\n            gT := time\n            gBk := true\n")
    r("    bool pret = libre", "    var bool gBk = false\n    float bkP = na\n    bool pret = libre")
    r("                        bkS := s\n", "                        bkS := s\n                        bkP := n\n")
    r("            gT    := time\n            gM1   := parM1\n", "            gT    := time\n            gM1   := parM1\n            gBk   := false\n")
    r("    if VARIANTE == 2 and zDans", "    if RETOUR > 0 and pret and (pEnt - (pSens == 1 ? cH : cB)) * pSens > 0\n        pEnt := RETOUR == 1 ? (pSens == 1 ? cH : cB) : (pEnt + (pSens == 1 ? cH : cB)) / 2\n    if VARIANTE == 2 and zDans")
    r("vEnt, vStop, parBk ? 1 : 0,", "vEnt, vStop, (RETOUR == 0 ? parBk : gBk) ? 1 : 0,")
    # FILTRE 1 : au retour sur la ligne, 5 min pas contre et RSI 5 / 15 min pas en surcharge du mauvais cote ; sinon on attend encore, et une cloture au-dela du SL annule.
    r("            bool parti  = not touche and (gSens == 1 ? high >= gO1 : low <= gO1)", "            bool parti  = not touche and (gSens == 1 ? high >= gO1 : low <= gO1) or FILTRE == 1 and (close - gStop) * gSens < 0\n            touche := touche and (FILTRE == 0 or d5 != -gSens and not f_surchauffe(gSens, rsi5, rsi15))")
    return s + ("[eS, eE, eP, eB, eZ, eH, xF, xP, xS, xO, xT, xA] = request.security(syminfo.tickerid, \"1\", f_moteur())\n"
                + "".join(f'plot({v}, "{v}", display=display.data_window)\n' for v in "eS eE eP eB eZ eH xF xP xS xO xT xA".split())) + 'plot(VARIANTE * 10000 + PALIER * 100 + TRAIT + RETOUR * 100000 + FILTRE * 1000000, "REGLAGE", display=display.data_window)\n'


if __name__ == "__main__":
    for m, c in (("BTC", "50"), ("GOLD", "5")):
        (ICI / f"REJEU_ZONE_{m}.pine").write_text(rejeu(m, c), encoding="utf-8")
