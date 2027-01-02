"""Mesure (Adel, 2 janvier 2027, 21 h 06 : « pourquoi il ne prend pas les entrees »). Le 2 janvier, 4 vraies pre-alertes BTC : 2 entrees au retour, 2 SL ; 2 annulees, TP 1 atteint sans retour.
ENTREE 0 : regle en service (retour sur la ligne). 1 : entree a la cloture qui donne la pre-alerte, meme SL, memes TP. 2 : pareil, SL a la meme distance.
CLOS_<marche>.pine -> DIRECTE_<marche>.pine. Jamais installe."""
from pathlib import Path

ICI = Path(__file__).parent
if __name__ == "__main__":
    for m in ("BTC", "GOLD"):
        s = (ICI / f"CLOS_{m}.pine").read_text(encoding="utf-8")
        a = 'FENETRE = input.int(13, "FENETRE")\n'
        assert s.count(a) == 1
        s = s.replace(a, a + 'ENTREE = input.int(0, "ENTREE")\n')
        a = "        gO1 := pObj1\n"
        assert s.count(a) == 1
        s = s.replace(a, "        if ENTREE > 0 and (close - pEnt) * pSens > 0\n            gStop += ENTREE == 2 ? close - gEnt : 0\n            gEnt := close\n" + a)
        (ICI / f"DIRECTE_{m}.pine").write_text(s, encoding="utf-8")
