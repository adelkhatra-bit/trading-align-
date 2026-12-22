"""Un garde-fou contre l'erreur de compilation « Undeclared identifier ».

Pine lit le fichier de haut en bas. Une variable modifiee avec « := » a une ligne
donnee doit avoir ete creee (« = ») plus haut. Deux fois de suite une mise a jour
du panneau ARBITRE a ete publiee avec un bloc place trop haut : TradingView refusait
de compiler et le panneau disparaissait du graphique, alors que les tests Python
etaient tous verts. Ce test relit les fichiers Pine et refuse ce cas.
"""
import os
import re
import unittest

DOSSIER = os.path.join(os.path.dirname(os.path.abspath(__file__)), "pine")

# « nom = ... » eventuellement precede de var/varip et d'un type.
# Le type est facultatif, et il peut etre un type maison (EtatMtfSnapshot etc.).
CREATION = re.compile(
    r"^\s*(?:var(?:ip)?\s+)?"
    r"(?:[A-Za-z_]\w*(?:<[^>]*>)?\s+)?"
    r"([A-Za-z_]\w*)\s*=(?!=)"
)
MODIFICATION = re.compile(r"^\s*([A-Za-z_]\w*)\s*:=")


def _fichiers_pine():
    for nom in sorted(os.listdir(DOSSIER)):
        if nom.endswith(".pine"):
            yield nom, os.path.join(DOSSIER, nom)


def _sans_commentaire(ligne):
    return ligne.split("//", 1)[0]


class TestOrdreDeclaration(unittest.TestCase):
    def test_aucune_variable_modifiee_avant_sa_creation(self):
        fautes = []
        for nom, chemin in _fichiers_pine():
            with open(chemin, encoding="utf-8") as f:
                lignes = f.readlines()
            creation = {}
            for numero, brute in enumerate(lignes, start=1):
                ligne = _sans_commentaire(brute)
                trouve = CREATION.match(ligne)
                if trouve:
                    creation.setdefault(trouve.group(1), numero)
            for numero, brute in enumerate(lignes, start=1):
                ligne = _sans_commentaire(brute)
                trouve = MODIFICATION.match(ligne)
                if not trouve:
                    continue
                variable = trouve.group(1)
                ou = creation.get(variable)
                if ou is None:
                    fautes.append(
                        "%s ligne %d : « %s » est modifiee mais jamais creee."
                        % (nom, numero, variable)
                    )
                elif ou > numero:
                    fautes.append(
                        "%s ligne %d : « %s » est modifiee avant d'etre creee "
                        "(creation ligne %d)." % (nom, numero, variable, ou)
                    )
        self.assertEqual([], fautes, "\n" + "\n".join(fautes))

    def test_le_garde_fou_voit_vraiment_une_inversion(self):
        lignes = ['texte := texte + "a"\n', 'string texte = "depart"\n']
        creation = {}
        for numero, brute in enumerate(lignes, start=1):
            trouve = CREATION.match(_sans_commentaire(brute))
            if trouve:
                creation.setdefault(trouve.group(1), numero)
        trouve = MODIFICATION.match(lignes[0])
        self.assertIsNotNone(trouve)
        self.assertEqual("texte", trouve.group(1))
        self.assertEqual(2, creation["texte"])


if __name__ == "__main__":
    unittest.main()
