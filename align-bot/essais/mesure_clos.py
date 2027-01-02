"""Mesure : le moteur qui ne lit les unites superieures qu'a bougie FERMEE. Constat du 2 janvier 2027, 19 h 50 (DIRECT_BTC.pine) : sur l'historique, les lectures sans lookahead faites dans
la lecture 1 min donnent des la premiere minute la fin de la bougie 5 min, 15 min, 1 h... ; en direct elles ne la connaissent qu'a la fin. Un rejeu n'etait donc pas ce que le direct fait.
python3 essais/mesure_clos.py : lit CONTACTS_<marche>.pine, ecrit CLOS_<marche>.pine. Jamais installe."""
import re
from pathlib import Path

ICI = Path(__file__).parent
ENV = '''f_dirC() =>
    [a, b, c, d, e, g] = f_dirF()
    [a[1], b[1], c[1], d[1], e[1], g[1]]
f_pivC(int garde, int jours) =>
    [a, b] = f_piv(garde, jours)
    [a[1], b[1]]
f_closesC() =>
    a = f_closes()
    a[1]
f_b5C() =>
    [a, b, c, d] = f_b5()
    [a[1], b[1], c[1], d[1]]
f_m1C() =>
    [a, b, c, d] = calc.f_m1()
    [a[1], b[1], c[1], d[1]]
'''


def clos(s):
    i = s.index("\nf_moteur() =>\n") + 1
    j = s.rindex("\n[eS, eE")
    m, n = s[i:j], 0
    for f in ("f_dirF()", "f_piv(pivotsGardes, 5000)", "f_piv(pivotsGardes, joursOr)", "f_closes()", "f_b5()"):
        m, k = re.subn(r'(request\.security\(syminfo\.tickerid, "[^"]+", *)' + re.escape(f) + r"\)", lambda x: x.group(1) + f.replace("(", "C(", 1).replace("f_dirFC", "f_dirC") + ", lookahead=barmerge.lookahead_on)", m)
        n += k
    a = "request.security(syminfo.tickerid, utDecl, calc.f_m1())"
    assert m.count(a) == 1
    if 'string utDecl  = "1"' not in s:      # en 1 min, la bougie lue est deja la bonne
        m = m.replace(a, "request.security(syminfo.tickerid, utDecl, f_m1C(), lookahead=barmerge.lookahead_on)")
    reste = [l for l in m.split("\n") if "request.security(" in l and "lookahead" not in l and not l.strip().startswith("//")]
    s = s[:i] + ENV + m + s[j:]
    a = "\n    [ouvrir ? vSens : 0"
    k = s.rindex(a); q = s.index("]\n", k)
    s = s[:q] + ", na(closes1h) ? -1 : array.last(closes1h), rsi60" + s[q:]
    s = s.replace("zT3, zC] = ", "zT3, zC, dDer, dR60] = ") + 'plot(dDer, "dDer", display=display.data_window)\nplot(dR60, "dR60", display=display.data_window)\n'
    return s, n, reste


if __name__ == "__main__":
    for m in ("BTC", "GOLD"):
        s, n, reste = clos((ICI / f"CONTACTS_{m}.pine").read_text(encoding="utf-8"))
        print(m, n, "lectures fermees ; restent :", reste)
        (ICI / f"CLOS_{m}.pine").write_text(s, encoding="utf-8")
