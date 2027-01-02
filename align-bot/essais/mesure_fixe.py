"""Mesure : entree, SL, TP et prix TopStep / VT Markets affiches, minute par minute, pendant une pre-alerte ou une position du moteur. Jamais installe.
python3 essais/mesure_fixe.py SUFFIXE : ecrit FIXE_<marche>_<suffixe>.pine (affichage, 3 jours) et REJEU_<marche>_<suffixe>.pine (moteur, 11 jours)."""
import re
import sys
from pathlib import Path

ICI = Path(__file__).parent
sys.path.insert(0, str(ICI.parent))
import pine_bibliotheque as b
import rejeu_zone as z

if __name__ == "__main__":
    for m in ("BTC", "GOLD"):
        s = b.sans_o5(b.p.final(m))
        s = b.avec_biblio(s, b.servies(s))
        s, n = re.subn(r"int DEBUT_MOTEUR = timestamp\([^)]*\)", 'int DEBUT_MOTEUR = timestamp("Europe/Paris", 2026, 12, 22, 12, 0)', s)
        assert n == 1
        for a, x in (("f_texteZone", '"essai"'), ("f_montrerRang", "0")):
            fn, l = b.c.fonctions(s), s.split("\n")
            s = "\n".join(l[:fn[a][1]] + [l[fn[a][1]][:l[fn[a][1]].index("=>") + 2] + " " + x] + l[fn[a][2]:])
        s += "\n" + "".join(f'plot({v}, "{n}", display=display.data_window)\n' for n, v in (
            ("kV", "vSens"), ("kG", "gSens"), ("aE", "aEnt"), ("aS", "aStop"), ("a1", "aObj1"), ("a2", "aObj2"), ("a3", "aObj3"), ("eT", "ecF"), ("eV", "vtF" if m == "BTC" else "0"), ("sF", "scFix ? 1 : 0"),
            ("sS", "scS"), ("sE", "array.get(gel, 0)"), ("sU", "scVu ? 1 : 0")))
        (ICI / f"FIXE_{m}_{sys.argv[1]}.pine").write_text(s, encoding="utf-8")
        r = z.rejeu(m)
        r = r.replace("(vT3 ? 1 : 0), atr15]\n", "(vT3 ? 1 : 0), atr15, gSens, gEnt, gStop, gO1, gO3]\n").replace("xT, xA] = ", "xT, xA, zG, zE, zP1, zO1, zO3] = ")
        r += "".join(f'plot({v}, "{v}", display=display.data_window)\n' for v in ("zG", "zE", "zP1", "zO1", "zO3"))
        (ICI / f"REJEU_{m}_{sys.argv[1]}.pine").write_text(r, encoding="utf-8")
