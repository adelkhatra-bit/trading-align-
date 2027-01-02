"""Construit les deux fichiers installables a partir de la source unique pine/ALIGN_TABLEAU.pine.

TradingView refuse un script de plus de 100 256 jetons compiles, mais le code d'une bibliotheque importee n'y compte pas.
Les fonctions autonomes (aucune variable du script) partent TELLES QUELLES dans la bibliotheque ; rien n'est supprime, rien n'est reecrit.
La source complete ne change pas : pour revenir en arriere, il suffit de l'installer seule.

    python3 pine_construire.py DOSSIER_DE_SORTIE
"""
import pathlib
import re
import sys

SOURCE = pathlib.Path(__file__).resolve().parent / "pine" / "ALIGN_TABLEAU.pine"
AUTEUR, NOM, VERSION, ALIAS = "adel_khatra", "ALIGN_TABLEAU_CALCULS", 1, "calc"
_CHAINE = re.compile(r'"(?:\\.|[^"\\])*"')


def nu(texte):
    """Le code sans chaines ni commentaires, longueur conservee."""
    texte = _CHAINE.sub(lambda m: '"' + " " * (len(m.group(0)) - 2) + '"', texte)
    return re.sub(r"//[^\n]*", lambda m: " " * len(m.group(0)), texte)


def fonctions(source):
    lignes, trouve, i = source.split("\n"), {}, 0
    while i < len(lignes):
        m = re.match(r"^(f_\w+)\((.*)\) =>", lignes[i])
        if not m:
            i += 1
            continue
        fin = j = i + 1
        while j < len(lignes) and (not lignes[j].strip() or lignes[j].startswith((" ", "//"))):
            if lignes[j].startswith(" "):
                fin = j + 1
            j += 1
        trouve[m.group(1)] = (m.group(2), i, fin)
        i = fin
    return trouve


def autonomes(source):
    lignes, fn = source.split("\n"), fonctions(source)
    propre = nu(source)
    globales = set(re.findall(r"(?m)^(?:var |varip )?(?:[\w<>\[\].]+ +)?(\w+) *=(?![=>])", propre))
    for tup in re.findall(r"(?m)^\[([^\]]+)\] *=", propre):
        globales |= {x.strip() for x in tup.split(",")}
    types = set(re.findall(r"(?m)^type (\w+)", propre))
    besoins = {}
    for f, (params, a, b) in fn.items():
        corps = nu("\n".join(lignes[a:b]))
        ids = set(re.findall(r"(?<![\w.])([A-Za-z_]\w*)", corps))
        locales = set(re.findall(r"(\w+)\s*(?:,|$)", params)) | set(re.findall(r"(?m)^\s+(?:var )?(?:[\w<>\[\].]+ +)?(\w+) *=(?![=>])", corps)) | set(re.findall(r"for (\w+)", corps))
        for tup in re.findall(r"(?m)^\s+\[([^\]]+)\] *=", corps):
            locales |= {x.strip() for x in tup.split(",")}
        types_ok = all(re.match(r"^(?:simple |series )?[\w<>]+ \w+$", p.strip()) for p in params.split(",") if p.strip())
        besoins[f] = (bool((ids & globales) - locales) or bool(ids & types) or not types_ok or "request." in corps, {x for x in ids if x in fn and x != f})
    ok = {f for f in fn if not besoins[f][0]}
    while True:
        reste = {f for f in ok if besoins[f][1] <= ok}
        if reste == ok:
            return fn, ok
        ok = reste


def construire(source):
    fn, ok = autonomes(source)
    lignes = source.split("\n")
    ordre = sorted(ok, key=lambda f: fn[f][1])
    biblio = ["//@version=6", f"// Calculs de ALIGN TABLEAU, extraits tels quels de pine/ALIGN_TABLEAU.pine par pine_construire.py. Ne pas modifier a la main.",
              "// @description Calculs internes de ALIGN TABLEAU.", f'library("{NOM}")', ""]
    retire = set()
    for f in ordre:
        _, a, b = fn[f]
        biblio += [f"// @function {f}", "export " + lignes[a]] + lignes[a + 1:b] + [""]
        retire |= set(range(a, b))
    script = "\n".join(l for i, l in enumerate(lignes) if i not in retire)
    masque, sortie, der = nu(script), [], 0
    for m in re.finditer(r"(?<![\w.])(f_\w+)(?=\()", masque):
        if m.group(1) in ok:
            sortie += [script[der:m.start()], ALIAS + "."]
            der = m.start()
    script = "".join(sortie) + script[der:]
    k = script.index("\n", script.index("\nindicator(") + 1) + 1
    script = script[:k] + f"import {AUTEUR}/{NOM}/{VERSION} as {ALIAS}\n" + script[k:]
    return script, "\n".join(biblio), ordre


if __name__ == "__main__":
    dossier = pathlib.Path(sys.argv[1])
    dossier.mkdir(parents=True, exist_ok=True)
    s, b, o = construire(SOURCE.read_text(encoding="utf-8"))
    (dossier / "ALIGN_TABLEAU.pine").write_text(s, encoding="utf-8")
    (dossier / f"{NOM}.pine").write_text(b, encoding="utf-8")
    print(len(o), "fonctions dans la bibliotheque")
