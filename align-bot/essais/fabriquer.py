"""ALIGN ESSAIS : l'indicateur d'essai, separe des trois tableaux d'Adel (1er janvier 2027, 17 h 37 et 17 h 41). Meme calcul, plus les entrees TEST
(breaker block 15 min) et leur liste quand « Rejouer les derniers jours » est allume. Il n'envoie que les messages TEST, jamais un PLAN, aucun ordre."""
import re
import sys
from pathlib import Path

ICI = Path(__file__).parent
sys.path.insert(0, str(ICI.parent))
import pine_trois as p


def sans_les_autres_alertes(s):
    """Chaque bloc de premier niveau qui envoie un message part, sauf celui des entrees TEST : rien n'est annonce deux fois."""
    lignes, sortie, i = s.split("\n"), [], 0
    while i < len(lignes):
        f = i + 1
        if re.match(r"if ", lignes[i]):
            while f < len(lignes) and (not lignes[f].strip() or lignes[f][0] == " " or lignes[f].startswith("else")):
                f += 1
            bloc = "\n".join(lignes[i:f])
            if re.search(r"\b(?:f_info|alert)\(", bloc) and not lignes[i].startswith('if teM != ""'):
                i = f
                continue
        sortie.extend(lignes[i:f])
        i = f
    return "\n".join(sortie)


def essai(marche):
    s = p.complet(marche)

    def r(a, b):
        nonlocal s
        assert s.count(a) == 1, (s.count(a), a)
        s = s.replace(a, b)

    r(f'indicator("TABLEAU {marche}", shorttitle="TABLEAU {marche}"', 'indicator("ALIGN ESSAIS", shorttitle="ALIGN ESSAIS"')
    r("var float teP = 0.0\n", 'var float teP = 0.0\nvar string teJ = ""\n')
    r("            teP += g\n", '            teP += g\n            teJ += joursMesure > 0 ? " = " + f_px(g) : ""\n')
    r("        teK := 0\n", '        teK := 0\n        teJ += joursMesure > 0 ? "\\n" + str.format_time(time, "dd/MM HH:mm", "Europe/Paris") + (teS == 1 ? " L " : " S ") + '
      'f_px(teE) + " SL " + f_px(teL) + " 4h " + str.tostring(d240 * teS) : ""\n')
    r('f_px(teP) + " pts"', 'f_px(teP) + " pts" + teJ')
    return p.alleger(p.figer(sans_les_autres_alertes(s), marche))


if __name__ == "__main__":
    for m in ("BTC", "GOLD"):
        (ICI / f"ESSAI_{m}.pine").write_text(essai(m), encoding="utf-8")
