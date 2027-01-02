"""Version 2 de la bibliotheque privee de calculs : la version 1, telle quelle, plus les fonctions autonomes ajoutees depuis aux trois tableaux.
Meme principe que pine_construire.py : le code part TEL QUEL, rien n'est reecrit ; il ne compte plus dans la limite de TradingView (100 256).
Les tableaux deja installes gardent la version 1, qui reste en ligne."""
import re
import sys
from pathlib import Path

import pine_construire as c
import pine_trois as p

VERSION = 2


def _code(source, f):
    fn, l = c.fonctions(source), source.split("\n")
    return "\n".join(l[fn[f][1]:fn[f][2]])


def _nu(code):
    return "\n".join(x for x in (re.sub(r"//.*", "", y).rstrip() for y in code.split("\n")) if x.strip()).replace("calc.", "")


def ajouts():
    """Fonctions autonomes encore dans les tableaux, identiques partout ou elles existent, et absentes de la version 1."""
    v1 = set(c.construire(c.SOURCE.read_text(encoding="utf-8"))[2])
    trouve = {}
    for m in p.MARCHES:
        s = p.final(m)
        for f in c.autonomes(s)[1]:
            trouve.setdefault(f, {})[m] = _code(s, f)
    return {f: next(iter(x.values())) for f, x in trouve.items() if f not in v1 and len({_nu(y) for y in x.values()}) == 1}, {f for f in trouve if f in v1}, {f for f, x in trouve.items() if len({_nu(y) for y in x.values()}) > 1}


def bibliotheque():
    texte = c.construire(c.SOURCE.read_text(encoding="utf-8"))[1]
    plus, autre, varie = ajouts()
    reste, fait = dict(plus), []
    while True:      # une fonction qui en appelle une dont le code a change depuis la version 1, ou qui varie selon le marche, reste dans le tableau
        sale = [f for f in reste if any(re.search(rf"\b{g}\(", reste[f]) for g in autre | varie)]
        if not sale:
            break
        varie = varie | set(sale)
        for f in sale:
            del reste[f]
    while reste:      # une fonction apres celles qu'elle appelle
        f = next(f for f in sorted(reste) if not any(re.search(rf"\b{g}\(", reste[f]) for g in reste if g != f))
        fait.append(f)
        texte += f"\n// @function {f}\nexport " + reste.pop(f).replace("calc.", "") + "\n"
    return texte, fait


def avec_v2(s, fait):
    fn, l = c.fonctions(s), s.split("\n")
    retire = {i for f in fait if f in fn for i in range(fn[f][1], fn[f][2])}
    s = "\n".join(x for i, x in enumerate(l) if i not in retire)
    sortie, der = [], 0
    for m in re.finditer(r"(?<![\w.])(f_\w+)(?=\()", c.nu(s)):
        if m.group(1) in fait:
            sortie += [s[der:m.start()], c.ALIAS + "."]
            der = m.start()
    s = "".join(sortie) + s[der:]
    return p.remplacer(s, f"import {c.AUTEUR}/{c.NOM}/1 as {c.ALIAS}", f"import {c.AUTEUR}/{c.NOM}/{VERSION} as {c.ALIAS}")


if __name__ == "__main__":
    texte, fait = bibliotheque()
    d = Path(sys.argv[1]); d.mkdir(parents=True, exist_ok=True)
    (d / f"{c.NOM}_V{VERSION}.pine").write_text(texte, encoding="utf-8")
    (d / "TABLEAU_GOLD_V2.pine").write_text(avec_v2(p.final("GOLD"), fait), encoding="utf-8")
    print(len(fait), "fonctions ajoutees :", ", ".join(fait))
