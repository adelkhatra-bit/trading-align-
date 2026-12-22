"""Régression : le bandeau du tableau ne doit pas suggérer un plan dans le mauvais sens.

Défaut constaté le 21 déc. : « ↩ 4/5 SHORT » s'affichait alors que 4 unités courtes sur 5
étaient haussières. Le libellé doit dire clairement que les micro-UT sont CONTRE le plan.
Le texte n'alimente que l'affichage (table), jamais le bridge ni les alertes.
"""
from pathlib import Path
import re
import unittest

PINE = Path(__file__).parent / "pine" / "ALIGN_MTF_PRO_v25.pine"


class LibellePlanContreMicroUT(unittest.TestCase):
    def setUp(self):
        self.src = PINE.read_text(encoding="utf-8")

    def test_libelle_nomme_le_plan_quand_les_micro_ut_sont_contre(self):
        self.assertIn('"/5 micro-UT contre le plan  "', self.src)
        self.assertNotIn('"/5  " : ""', self.src)

    def test_ligne_reste_affichage_seul(self):
        ligne_def = [l for l in self.src.splitlines() if re.match(r"\s*ligne\s*=", l)]
        self.assertEqual(len(ligne_def), 1)
        for l in self.src.splitlines():
            if "ligne =" in l:
                continue
            code = re.sub(r'"[^"]*"', '""', l)   # on ignore le texte entre guillemets
            if re.search(r"\bligne\b", code):
                self.assertNotIn("bridgePayload", l)
                self.assertNotIn("alert(", l)
        self.assertIn("table.cell(t, 0, 2, ligne", self.src)


if __name__ == "__main__":
    unittest.main()
