"""Le coach « recherche » doit continuer à écrire tant qu'il n'y a pas de position (sans spam)."""
import time
import unittest
from unittest import mock
import align_bot as ab


def _bars(n, now):
    return [{"t": int(now) - 900 * (n - i)} for i in range(n + 1)]


def _m1(n, now):
    """Bougies M1 clôturées (la dernière vient de se clôturer), format réel du coach M1."""
    dernier = int(now) // 60 * 60 - 60
    return [{"t": dernier - 60 * (n - i), "o": 100.0, "h": 101.0, "l": 99.0, "c": 100.5} for i in range(n + 1)]


class TestCoachContinu(unittest.TestCase):
    def setUp(self):
        self.sent = []
        patches = [
            mock.patch.object(ab, "_telegram_envoyer_commentaire_coach_prive",
                              side_effect=lambda etat, cid, m, texte, **k: (self.sent.append(texte) or {"ok": True})),
            mock.patch.object(ab, "bot_on", return_value=True),
            mock.patch.object(ab, "dans_chaine", return_value=False),
            mock.patch.object(ab, "markup_analyse", return_value=None),
            mock.patch.object(ab, "flash_commentateur", return_value=None),
            mock.patch.object(ab, "texte_coach_live", side_effect=lambda m, b, r, cle, positions=None, public=False: f"bougie {b['t']}"),
            mock.patch.object(ab, "texte_coach_live_m1", side_effect=lambda m, b, r, cle: f"bilan M1 {b['t']}"),
            mock.patch.object(ab, "positions_bot", return_value=[]),
        ]
        for p in patches:
            p.start()
            self.addCleanup(p.stop)
        self.now = time.time()

    def test_pouls_toutes_les_5_min_sans_position_sans_nouvelle_bougie(self):
        etat = {"coach_live": {"BTC": {"111": {"started_t": self.now - 10, "dernier_t": 0}}}, "quiet": []}
        r = {"m1": _m1(5, self.now)}
        clock = [self.now]
        with mock.patch.object(ab.time, "time", side_effect=lambda: clock[0]):
            ab.notifier_coach_live(etat, "BTC", r, {"trade": None})       # bougie consommée
            n0 = len(self.sent)
            ab.notifier_coach_live(etat, "BTC", r, {"trade": None})       # trop tôt : rien
            self.assertEqual(len(self.sent), n0)
            clock[0] += ab.COACH_POULS_SEC                                 # 5 min plus tard
            ab.notifier_coach_live(etat, "BTC", r, {"trade": None})
            self.assertEqual(len(self.sent), n0 + 1)
            self.assertTrue(self.sent[-1].startswith("🔎 Recherche en cours"))
            clock[0] += 10
            ab.notifier_coach_live(etat, "BTC", r, {"trade": None})       # pas de doublon
            self.assertEqual(len(self.sent), n0 + 1)

    def test_pas_de_pouls_quand_position_ouverte(self):
        etat = {"coach_live": {"BTC": {"111": {"started_t": self.now - 10, "dernier_t": 0}}}, "quiet": []}
        r = {"m1": _m1(5, self.now)}
        trade = {"d": 1, "e": 100.0, "sl": 99.0, "tp1": 102.0, "tp2": 104.0, "ouvert_t": self.now + 1}
        with mock.patch.object(ab.time, "time", return_value=self.now + 10_000):
            ab.notifier_coach_live(etat, "BTC", r, {"trade": trade})
        self.assertFalse(any(t.startswith("🔎 Recherche") for t in self.sent))


if __name__ == "__main__":
    unittest.main()
