"""Variantes d'essai du Fibonacci, avec la bibliotheque v2 deja publiee. Le BTC et le dollar sont complets ; l'or perd trois fonctions de texte et de dessin pour tenir dans la limite. Jamais installe."""
import sys
from pathlib import Path

ICI = Path(__file__).parent
sys.path.insert(0, str(ICI.parent.parent))
import pine_bibliotheque as b

c = b.c


def vide(s, f, corps):
    fn, l = c.fonctions(s), s.split("\n")
    a, tete = fn[f], l[fn[f][1]]
    return "\n".join(l[:a[1]] + [tete[:tete.index("=>") + 2] + " " + corps] + l[a[2]:])


if __name__ == "__main__":
    for m in ("BTC", "GOLD"):
        s = b.sans_o5(b.p.final(m))
        s = b.avec_biblio(s, [x for x in b.servies(s) if x not in b.AJOUTS]).replace("CALCULS/3 as", "CALCULS/2 as")
        if m == "GOLD":
            for f, x in (("f_texteZone", '"essai"'), ("f_montrerRang", "0"), ("f_trou", "0")):
                s = vide(s, f, x)
        (ICI / f"{m}.pine").write_text(s, encoding="utf-8")
    (ICI / "DOLLAR.pine").write_text(b.p.final("DOLLAR"), encoding="utf-8")
