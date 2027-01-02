"""Mesure : chaque plan trace a l'ecran (entree, SL, TP) minute par minute, pour savoir ce que vaut une entree au 1er, 2e ou 3e contact (Adel, 2 janvier 2027, 19 h 47).
python3 essais/mesure_scenario.py : ecrit SCENARIO_<marche>.pine depuis FIXE_<marche>_V12.pine. Jamais installe."""
import re
from pathlib import Path

ICI = Path(__file__).parent
if __name__ == "__main__":
    for m in ("BTC", "GOLD"):
        s = (ICI / f"FIXE_{m}_V13.pine").read_text(encoding="utf-8")
        s = s[:s.index('plot(vSens, "kV"')]
        s, n = re.subn(r"timenow - 3 \* 86400000", "timenow - 9 * 86400000", s)
        assert n == 1, n
        for i, (nom, v) in enumerate((("kV", "vSens"), ("kG", "gSens"), ("sF", "scFix ? 1 : 0"), ("sV", "scVu ? 1 : 0"), ("sS", "scS"), ("sE", "scE"), ("sU", "scU"), ("g0", "array.get(gel, 0)"), ("g1", "array.get(gel, 1)"),
                                      ("g2", "array.get(gel, 2)"), ("g3", "array.get(gel, 3)"), ("g4", "array.get(gel, 4)"), ("h4", "nz(d240)"), ("d1", "nz(etat.d1)"), ("d3", "nz(d3brut)"), ("d5", "nz(d5)"), ("r1", "nz(etat.rsi1)"), ("r5", "nz(rsi5)"), ("aA", "atr15"), ("dN", "scNeuf"))):
            s += f'plot({v}, "{nom}", display=display.data_window)\n'
        s = s.replace("    if scNeuve\n", "    scNeuf := scNeuve ? 1 : 0\n    if scNeuve\n", 1).replace("int scAvant = nz(scE[1])\n", "int scAvant = nz(scE[1])\nint scNeuf = 0\n", 1)
        (ICI / f"SCENARIO_{m}.pine").write_text(s, encoding="utf-8")
