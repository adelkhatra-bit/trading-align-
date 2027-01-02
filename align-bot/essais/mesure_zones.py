"""Mesure : les zones autour du prix, minute par minute, pour les comparer a celles que l'alerte vivante a annoncees. CLOS_BTC.pine -> ZONES_BTC.pine. Jamais installe."""
from pathlib import Path

ICI = Path(__file__).parent
if __name__ == "__main__":
    s = (ICI / "CLOS_BTC.pine").read_text(encoding="utf-8")
    f = '''f_autour(array<float> zb, array<float> zh) =>
    array<float> r = array.new<float>(8, na)
    int n = na(zb) ? 0 : array.size(zb)
    int p = na
    if n > 0
        for i = 0 to n - 1
            if na(p) and array.get(zh, i) >= close
                p := i
        if not na(p)
            for k = 0 to 3
                int q = p - 2 + k
                if q >= 0 and q < n
                    array.set(r, 2 * k, array.get(zb, q))
                    array.set(r, 2 * k + 1, array.get(zh, q))
    r
'''
    s = s.replace("\nf_moteur() =>\n", "\n" + f + "f_moteur() =>\n", 1)
    k = s.rindex("\n    [ouvrir ? vSens : 0"); q = s.index("]\n", k)
    noms = [f"{c}{i}" for i in range(4) for c in ("yb", "yh")]
    s = s[:k] + "\n    yy = f_autour(zb, zh)" + s[k:q] + ", " + ", ".join(f"array.get(yy, {i})" for i in range(8)) + s[q:]
    s = s.replace("dDer, dR60] = ", "dDer, dR60, " + ", ".join(noms) + "] = ") + "".join(f'plot({v}, "{v}", display=display.data_window)\n' for v in noms)
    (ICI / "ZONES_BTC.pine").write_text(s, encoding="utf-8")
