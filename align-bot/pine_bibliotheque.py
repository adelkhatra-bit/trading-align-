"""Version 16 de la bibliotheque privee de calculs : la version 15 publiee, ou chaque etiquette tient en une ligne, son detail au passage de la souris (fonctions de AJOUTS).
Meme principe que pine_construire.py : le code part TEL QUEL, rien n'est reecrit ; il ne compte plus dans la limite de TradingView (100 256).
Les tableaux deja installes gardent leur version, qui reste en ligne."""
import re
import sys
from pathlib import Path

import pine_construire as c
import pine_trois as p

VERSION = 16
AJOUTS = ("f_pose", "f_eti", "f_boite")
RETIREES = ("f_plan", "f_court")


def _code(source, f):
    fn, l = c.fonctions(source), source.split("\n")
    return "\n".join(l[fn[f][1]:fn[f][2]])


def _nu(code):
    return "\n".join(x for x in (re.sub(r"//.*", "", y).rstrip() for y in code.split("\n")) if x.strip()).replace("calc.", "")


DOSSIER = Path(__file__).resolve().parent / "pine" / "bibliotheque"
V2 = DOSSIER / f"{c.NOM}_V2.pine"      # publiee en prive le 2 janvier 2027 a 13 h 26 : ne change plus jamais
V3 = DOSSIER / f"{c.NOM}_V3.pine"      # publiee en prive le 2 janvier 2027 a 15 h 08 : ne change plus jamais
V4 = DOSSIER / f"{c.NOM}_V4.pine"      # publiee en prive le 2 janvier 2027 a 16 h 15 : ne change plus jamais
V5 = DOSSIER / f"{c.NOM}_V5.pine"      # publiee en prive le 2 janvier 2027 a 16 h 21 : ne change plus jamais
V6 = DOSSIER / f"{c.NOM}_V6.pine"      # publiee en prive le 2 janvier 2027 a 16 h 30 : ne change plus jamais
V7 = DOSSIER / f"{c.NOM}_V7.pine"      # publiee en prive le 2 janvier 2027 a 16 h 41 : ne change plus jamais
V8 = DOSSIER / f"{c.NOM}_V8.pine"      # publiee en prive le 2 janvier 2027 a 17 h 08 : ne change plus jamais
V9 = DOSSIER / f"{c.NOM}_V9.pine"      # publiee en prive le 2 janvier 2027 a 17 h 23 : ne change plus jamais
V10 = DOSSIER / f"{c.NOM}_V10.pine"      # publiee en prive le 2 janvier 2027 a 17 h 44 : ne change plus jamais
V11 = DOSSIER / f"{c.NOM}_V11.pine"      # publiee en prive le 2 janvier 2027 a 17 h 53 : ne change plus jamais
V12 = DOSSIER / f"{c.NOM}_V12.pine"      # publiee en prive le 2 janvier 2027 a 18 h 02 : ne change plus jamais
V13 = DOSSIER / f"{c.NOM}_V13.pine"      # publiee en prive le 2 janvier 2027 a 18 h 10 : ne change plus jamais
V14 = DOSSIER / f"{c.NOM}_V14.pine"      # publiee en prive le 2 janvier 2027 a 20 h 47 : ne change plus jamais
V15 = DOSSIER / f"{c.NOM}_V15.pine"      # publiee en prive le 2 janvier 2027 a 20 h 54 : ne change plus jamais
PUBLIEE = DOSSIER / f"{c.NOM}_V{VERSION}.pine"


def construire():
    """La version 15, ses fonctions de AJOUTS remplacees par celles que le tableau ecrit ; tout le reste au caractere pres."""
    s, v = p.final("BTC"), V15.read_text(encoding="utf-8").rstrip("\n")
    for f in AJOUTS + RETIREES:      # retirees de leur place, puis ecrites a la fin dans cet ordre : chacune ne lit que ce qui la precede
        v = re.sub(rf"\n// @function {f}\nexport {f}\(.*?(?=\n// @function |\Z)", "", v, count=1, flags=re.S)
    v = v.rstrip("\n") + "\n" + "".join(f"\n// @function {f}\nexport {_nu(_code(s, f))}\n" for f in AJOUTS)
    return v.rstrip("\n") + "\n"


def servies(s):
    """Fonctions du tableau dont le code est exactement celui de la bibliotheque publiee : elles seules y sont lues."""
    b = PUBLIEE.read_text(encoding="utf-8").replace("export f_", "f_")
    fb = c.fonctions(b)
    return [f for f in c.fonctions(s) if f in fb and _nu(_code(s, f)) == _nu(_code(b, f))]


def sans_o5(s):
    """f_conf recevait les ouvertures 5 min sans les lire ; une bibliotheque refuse un parametre inutile. Meme resultat."""
    i = s.find("\nf_conf(")
    if i < 0 or re.search(r"\bo5\b", s[s.index("=>", i):s.index("\nf_", i + 2)]):      # le dollar, lui, les lit
        return s
    s = p.remplacer(s, "int nmax, array<float> o5, array<float> h5", "int nmax, array<float> h5")
    s, n = re.subn(r"(= f_conf\([^()]*?)\bo5, ", r"\1", s)
    assert n == 1, n
    return s


def avec_biblio(s, fait):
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
    """Le tableau remis en un seul morceau depuis la bibliotheque : doit redonner exactement le script d'origine, fonction par fonction."""
    b = biblio.replace("export f_", "f_")
    fb = {f: _nu(_code(b, f)) for f in c.fonctions(b)}
    return {f: fb[f] for f in set(re.findall(r"(?<![\w.])calc\.(f_\w+)\(", c.nu(s)))}


def installe(marche):
    """Le texte exact qui s'installe."""
    s = sans_o5(p.final(marche))
    return avec_biblio(s, servies(s))


if __name__ == "__main__":
    PUBLIEE.write_text(construire(), encoding="utf-8")
    for m in p.MARCHES:
        Path(sys.argv[1], f"TABLEAU_{m}.pine").write_text(installe(m), encoding="utf-8")
