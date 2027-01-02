"""Mesure : entrer au 1er, au 2e ou au 3e contact avec la ligne d'entree (demande d'Adel, 2 janvier 2027, 18 h 40). Le vrai moteur, jamais installe.
python3 essais/mesure_contacts.py V12 : lit REJEU_<marche>_V12.pine et ecrit CONTACTS_<marche>.pine. Les deux reglages se changent a la creation de l'etude.
AVANCE : ligne d'entree posee un peu avant le niveau (part de l'ATR 15 min) ; SL_SUIT : le SL garde la meme distance.
FENETRE : jours d'historique calcules (5 dans la version installee).
CONTACTS = 1 : la regle en service. 2 ou 3 : il faut autant de contacts, separes par au moins une bougie 1 min entiere qui s'ecarte de ECART x ATR 15 min."""
import sys
from pathlib import Path

ICI = Path(__file__).parent


def contacts(s):
    for a, x in (
            ("    bool ouvrir = false\n", "    bool ouvrir = false\n    var int gC = 0\n    var bool gL = true\n"),
            ("            else if touche\n                ouvrir := true\n",
             "            bool brut = gSens == 1 ? low <= gEnt : high >= gEnt\n"
             "            if gSens != 0 and not brut and ((gSens == 1 ? low : high) - gEnt) * gSens >= ECART * nz(atr15)\n                gL := true\n"
             "            if gSens != 0 and brut and gL\n                gC += 1\n                gL := false\n"
             "            if gSens != 0 and touche and gC >= CONTACTS\n                ouvrir := true\n"),
            ("        gM1 := parM1\n        annule := \"\"\n", "        gM1 := parM1\n        gC := 0\n        gL := true\n        annule := \"\"\n"),
            ("        gEnt := pEnt\n", "        gEnt := pEnt + pSens * AVANCE * nz(atr15)\n"),
            ("        gO1 := pObj1\n", "        gStop += SL_SUIT ? gEnt - pEnt : 0\n        gO1 := pObj1\n")):
        assert s.count(a) == 1, (a, s.count(a))
        s = s.replace(a, x)
    a = 'VERSION_MOTEUR = "M1-20261228-64"\n'
    assert s.count(a) == 1
    s = s.replace(a, a + 'CONTACTS = input.int(1, "CONTACTS")\nECART = input.float(0, "ECART")\nAVANCE = input.float(0, "AVANCE")\nSL_SUIT = input.bool(true, "SL_SUIT")\n')
    assert s.count("timenow - 13 * 86400000") == 1
    s = s.replace("timenow - 13 * 86400000", "timenow - FENETRE * 86400000")
    s = s.replace('SL_SUIT = input.bool(true, "SL_SUIT")\n', 'SL_SUIT = input.bool(true, "SL_SUIT")\nFENETRE = input.int(13, "FENETRE")\n')
    i = s.rindex("\n    [ouvrir ? vSens : 0")
    j = s.index("]\n", i)
    s = s[:j] + ", gC" + s[j:]
    assert s.count("zT2, zT3] = ") == 1
    s = s.replace("zT2, zT3] = ", "zT2, zT3, zC] = ")
    return s + 'plot(zC, "zC", display=display.data_window)\n'


if __name__ == "__main__":
    for m in ("BTC", "GOLD"):
        (ICI / f"CONTACTS_{m}.pine").write_text(contacts((ICI / f"REJEU_{m}_{sys.argv[1]}.pine").read_text(encoding="utf-8")), encoding="utf-8")
