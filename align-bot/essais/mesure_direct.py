"""Mesure : les zones calculees en direct sont-elles les memes que celles recalculees apres coup ? Sommes de controle des pivots de chaque unite et des zones.
python3 essais/mesure_direct.py : lit CONTACTS_BTC.pine, ecrit DIRECT_BTC.pine. Jamais installe."""
from pathlib import Path

ICI = Path(__file__).parent
if __name__ == "__main__":
    s = (ICI / "CONTACTS_BTC.pine").read_text(encoding="utf-8")
    som = {"d5p": "p5z", "d15p": "p15z", "d30p": "p30", "d60p": "p60", "d240p": "p240", "dDp": "pD", "dWp": "pW", "dCl": "closes1h", "dZb": "zb", "dZh": "zh"}
    noms = list(som) + ["dN5", "dNz", "dAtr", "dDer", "dDer5", "dP30", "dR5", "dR15", "dR60", "dS5", "dS15", "dS60"]
    expr = [f"na({v}) ? -1 : array.sum({v})" for v in som.values()] + ["na(p5z) ? -1 : array.size(p5z)", "na(zb) ? -1 : array.size(zb)", "atr15", "na(closes1h) ? -1 : array.last(closes1h)", "na(c5) ? -1 : array.last(c5)", "na(p30) ? -1 : array.last(p30)", "rsi5", "rsi15", "rsi60", "d5", "d15", "d60"]
    i = s.rindex("\n    [ouvrir ? vSens : 0")
    j = s.index("]\n", i)
    s = s[:j] + ", " + ", ".join(expr) + s[j:]
    s = s.replace("zT3, zC] = ", "zT3, zC, " + ", ".join(noms) + "] = ")
    s += "".join(f'plot({v}, "{v}", display=display.data_window)\n' for v in noms)
    (ICI / "DIRECT_BTC.pine").write_text(s, encoding="utf-8")
