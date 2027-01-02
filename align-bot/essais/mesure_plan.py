"""Mesure : le tableau complet, tel qu'installe, avec les valeurs du plan affiche en plus dans la fenetre de donnees. Preuve que rien ne bouge tant qu'un plan est tenu. Jamais installe."""
import sys
from pathlib import Path

ICI = Path(__file__).parent
sys.path.insert(0, str(ICI.parent))
import pine_bibliotheque as b
import pine_trois as p

if __name__ == "__main__":
    fait = b.bibliotheque()[1]
    for m in ("BTC", "GOLD"):
        s = p.final(m)
        s = b.avec_v2(b.sans_o5(s), fait)
        s += ("\nfor [i, v] in array.from(0) \n    na\n" if False else "\n") + "".join(
            f'plot({v}, "{n}", display=display.data_window)\n' for n, v in (("pN", "scN"), ("pS", "scFix ? scS : 0"), ("pV", "scVu ? 1 : 0"), ("pZ", "scZo ? 1 : 0"), ("pE", "array.get(gel, 0)"), ("pL", "array.get(gel, 1)"),
                                                                             ("p1", "array.get(gel, 2)"), ("p3", "array.get(gel, 4)"), ("pT", "nz(ecF)"), ("pX", "scE"), ("pG", "nz(ecartTop)"), ("pA", "atr15")))
        (ICI / f"MESURE_PLAN_{m}.pine").write_text(s, encoding="utf-8")
