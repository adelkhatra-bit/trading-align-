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


PUBLIEE = Path(__file__).resolve().parent / "pine" / "bibliotheque" / f"{c.NOM}_V{VERSION}.pine"      # publiee en prive le 2 janvier 2027 a 13 h 26 : ne change plus jamais


def servies(s):
    """Fonctions du tableau dont le code est exactement celui de la bibliotheque publiee : elles seules y sont lues."""
    b = PUBLIEE.read_text(encoding="utf-8").replace("export f_", "f_")
    fb = c.fonctions(b)
    return [f for f in c.fonctions(s) if f in fb and _nu(_code(s, f)) == _nu(_code(b, f))]


def sans_o5(s):
    """f_conf recevait les ouvertures 5 min sans les lire ; une bibliotheque refuse un parametre inutile. Meme resultat."""
    if "f_conf(" not in s:
        return s
    s = p.remplacer(s, "int nmax, array<float> o5, array<float> h5", "int nmax, array<float> h5")
    s, n = re.subn(r"(= f_conf\([^()]*?)\bo5, ", r"\1", s)
    assert n == 1, n
    return s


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


def relire(s, biblio):
    """Le tableau remis en un seul morceau depuis la bibliotheque v2 : doit redonner exactement le script d'origine, fonction par fonction."""
    b = biblio.replace("export f_", "f_")
    fb = {f: _nu(_code(b, f)) for f in c.fonctions(b)}
    return {f: fb[f] for f in set(re.findall(r"(?<![\w.])calc\.(f_\w+)\(", c.nu(s)))}


def installe(marche):
    """Le texte exact qui s'installe. Le dollar tient sans la version 2."""
    s = p.final(marche)
    if marche == "DOLLAR":
        return s
    s = sans_o5(s)
    return avec_v2(s, servies(s))


if __name__ == "__main__":
    for m in p.MARCHES:
        Path(sys.argv[1], f"TABLEAU_{m}.pine").write_text(installe(m), encoding="utf-8")
