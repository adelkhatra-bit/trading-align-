"""La carte ATTENTE doit dire clairement le sens (SHORT / LONG) : une alerte sans sens ne se comprend pas d'un coup d'œil."""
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
    def test_short_plan_is_labelled_short(self):
        message = carte(-1)
        self.assertIn("🔻 Sens : SHORT (vente)", message)
        self.assertNotIn("LONG (achat)", message)

    def test_long_plan_is_labelled_long(self):
        message = carte(1)
        self.assertIn("🔺 Sens : LONG (achat)", message)
        self.assertNotIn("SHORT (vente)", message)

    def test_no_direction_when_no_plan(self):
        message = carte(0)
        self.assertNotIn("Sens :", message)


if __name__ == "__main__":
    unittest.main()
