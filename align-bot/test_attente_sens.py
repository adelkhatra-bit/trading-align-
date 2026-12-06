"""La carte ATTENTE doit dire tout de suite LONG ou SHORT à venir (code couleur), puis « pas d'entrée »."""
import unittest
from unittest.mock import patch

import align_bot as ab


def carte(dir_plan):
    with (
        patch.object(ab, "dxy_court", return_value="stable"),
        patch.object(ab, "news_prochaine_courte", return_value="aucune"),
        patch.object(ab, "statut_sys", return_value="Système OK"),
        patch.object(ab, "coach_fvg", return_value=[]),
    ):
        return ab.carte_coach(
            "BTC",
            {"macro_data": {}, "m1": [{"c": 100.0, "h": 101.0, "l": 99.0}], "dirPlan": dir_plan},
            {},
            "attente",
            raison="Attente rejet",
            declencheur="Clôture",
            etat={},
        )


class AttenteSensTests(unittest.TestCase):
    def test_short_is_in_the_headline(self):
        lines = carte(-1).split("\n")
        self.assertEqual(lines[1], "🔴 SHORT à venir")
        self.assertEqual(lines[2], "⛔ Pas d'entrée — attendre")
        self.assertNotIn("LONG à venir", carte(-1))

    def test_long_is_in_the_headline(self):
        lines = carte(1).split("\n")
        self.assertEqual(lines[1], "🟢 LONG à venir")
        self.assertNotIn("SHORT à venir", carte(1))

    def test_no_direction_is_said_plainly(self):
        message = carte(0)
        self.assertIn("⚪ Sens pas encore validé", message)
        self.assertNotIn("à venir", message)


if __name__ == "__main__":
    unittest.main()
