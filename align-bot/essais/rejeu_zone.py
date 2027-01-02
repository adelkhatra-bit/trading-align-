"""Mesure seulement : le vrai moteur, tel qu'il s'installe, rejoue sur l'historique charge. Jamais pose sur les pages d'Adel, aucune alerte.
Les variantes deja mesurees (2 janvier 2027) et leurs resultats sont dans docs/reference/2027-01-01/README.md ; leur code est au commit 04436e33f."""
import re
import sys
from pathlib import Path

ICI = Path(__file__).parent
sys.path.insert(0, str(ICI.parent))
import pine_trois as p

SORTIES = "eS eE eP eB eZ eH xF xP xS xO xT xA".split()


def rejeu(marche):
    s = p.final(marche)
    s = s[:s.index("Etat lu = request.security(")]
    i = s.rindex("    barstate.islast or time > timenow - 3 * 86400000 ? Etat.new(")
    s = s[:i] + ('    [ouvrir ? vSens : 0, vEnt, vStop, gBk ? 1 : 0, cB, cH, finPos == "" ? 0 : finPos == "STOP TOUCHE" ? 1 : finPos == "DERNIER TP ATTEINT" ? 2 : 3, finPrix, finSens, vObj, '
                 '(vT1 ? 1 : 0) + (vT2 ? 1 : 0) + (vT3 ? 1 : 0), atr15]\n')
    s, n = re.subn(r'int DEBUT_MOTEUR = timestamp\([^)]*\)', 'int DEBUT_MOTEUR = timestamp("Europe/Paris", 2026, 12, 22, 12, 0)', s)
    assert n == 1
    for a, b in ((f'indicator("TABLEAU {marche}", shorttitle="TABLEAU {marche}"', 'indicator("ALIGN ESSAIS", shorttitle="ALIGN ESSAIS"'), ("timenow - 5 * 86400000", "timenow - 13 * 86400000")):
        assert s.count(a) == 1, a
        s = s.replace(a, b)
    return s + f'[{", ".join(SORTIES)}] = request.security(syminfo.tickerid, "1", f_moteur())\n' + "".join(f'plot({v}, "{v}", display=display.data_window)\n' for v in SORTIES)


if __name__ == "__main__":
    for m in ("BTC", "GOLD"):
        (ICI / f"REJEU_ZONE_{m}.pine").write_text(rejeu(m), encoding="utf-8")
