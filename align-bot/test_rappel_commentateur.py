"""Rappel du commentateur : une fois par semaine au plus, trois fois en tout, jamais à qui a dit non ou suit déjà un marché."""
import datetime
import json
import os
import sys
import unittest
from unittest import mock

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import align_bot as ab
import align_textes as tx


class Rappel(unittest.TestCase):
    def setUp(self):
        self.envois = []
        p = mock.patch.object(ab, "_envoi_sur", side_effect=lambda cid, **k: self.envois.append((cid, k)))
        p.start(); self.addCleanup(p.stop)
        self.etat = {"prospects": ["11", "22", "33", "44"], "quiet": ["22"], "auto": {"BTC": ["33"]}, "coach_live": {"GOLD": {"44": {}}},
                     "liens_marche": {"BTC": "https://t.me/a", "GOLD": "https://t.me/b"}}
        self.t = datetime.datetime(2027, 1, 2, ab.PARTAGE_HEURE, 5, tzinfo=ab.PARIS)

    def test_seulement_ceux_qui_ne_suivent_rien_et_n_ont_pas_dit_non(self):
        self.assertEqual(ab.rappel_commentateur(self.etat, self.t), 1)
        self.assertEqual([c for c, _ in self.envois], ["11"])
        self.assertEqual(len(json.loads(self.envois[0][1]["reply_markup"])["inline_keyboard"]), 2)

    def test_une_fois_par_semaine_trois_fois_en_tout_et_a_l_heure(self):
        self.assertEqual(ab.rappel_commentateur(self.etat, self.t - datetime.timedelta(hours=1)), 0)
        for j in range(60):
            for m in (0, 20, 40):
                ab.rappel_commentateur(self.etat, self.t + datetime.timedelta(days=j, minutes=m))
        self.assertEqual(len(self.envois), ab.RAPPEL_MAX)

    def test_un_echec_ne_relance_pas_en_boucle(self):
        with mock.patch.object(ab, "_envoi_sur", side_effect=RuntimeError("bloqué")) as e:
            for _ in range(5):
                ab.rappel_commentateur(self.etat, self.t)
            self.assertEqual(e.call_count, 1)

    def test_risque_dit_et_tout_traduit(self):
        self.assertIn("Risque de perte", tx.RAPPEL)
        self.assertNotRegex(ab.traduire(tx.RAPPEL), r"(?i)\b(?:tu|prêt|entrée|sortie|chaîne|rappel|risque|gratuitement)\b")


if __name__ == "__main__":
    unittest.main()
