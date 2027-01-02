"""Mesure : apres le contact d'un bloc 15 min, attendre la confirmation (MACD, 3 et 5 min, surcharge) pendant ATTENTE bougies au lieu d'abandonner le bloc a la premiere bougie dans le bon sens.
Constat en direct le 2 janvier 2027 : contact 47098,34 a 20 h 19, bloc abandonne a 20 h 20, « MACD 1 min contre ». CLOS_<marche>.pine -> PATIENCE_<marche>.pine. Jamais installe."""
from pathlib import Path

ICI = Path(__file__).parent
if __name__ == "__main__":
    for m in ("BTC", "GOLD"):
        s = (ICI / f"CLOS_{m}.pine").read_text(encoding="utf-8")
        cond = "bon == s and (ob ? d3 != -s and d5 != -s : (s == 1 ? suB : suH) >= z.t - 5)"
        for a, b in (("                    bool pris = w > 0 and (close - open) * s > 0\n",
                      f"                    bool pris = w > 0 and (close - open) * s > 0 and (not PATIENT or {cond})\n                    pris := pris and (PRES <= 0 or w <= PRES * atr15)\n"),
                     ("bar_index - z.t > 30 and", "bar_index - z.t > ATTENTE and"), ("bar_index - z.t > 30)", "bar_index - z.t > ATTENTE)"), ("pris or bar_index - z.t > 30\n", "pris or bar_index - z.t > ATTENTE\n")):
            if "30 and" in a and a not in s:
                continue
            assert s.count(a) == 1, (m, s.count(a), a)
            s = s.replace(a, b)
        a = 'FENETRE = input.int(13, "FENETRE")\n'
        assert s.count(a) == 1
        s = s.replace(a, a + 'PATIENT = input.bool(false, "PATIENT")\nATTENTE = input.int(30, "ATTENTE")\nPRES = input.float(0, "PRES")\n')
        (ICI / f"PATIENCE_{m}.pine").write_text(s, encoding="utf-8")
