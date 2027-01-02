"""Mesures seulement (1er janvier 2027, 18 h 36 : « un seul indicateur ») : le MEME code que les trois tableaux, sans aucun message, pour rejouer les
derniers jours et controler la compilation avant une installation. Jamais pose sur les pages d'Adel, aucune alerte."""
import sys
from pathlib import Path

ICI = Path(__file__).parent
sys.path.insert(0, str(ICI.parent))
import pine_trois as p


def essai(marche):
    s = p.final(marche)
    a = f'indicator("TABLEAU {marche}", shorttitle="TABLEAU {marche}"'
    assert s.count(a) == 1
    return s.replace(a, 'indicator("ALIGN ESSAIS", shorttitle="ALIGN ESSAIS"')


if __name__ == "__main__":
    for m in p.MARCHES:
        (ICI / f"ESSAI_{m}.pine").write_text(essai(m), encoding="utf-8")
