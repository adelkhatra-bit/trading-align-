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

    def test_aucun_message_tant_qu_il_n_y_a_pas_de_position(self):
        """Adel, 25 decembre : « le commentateur se met en place uniquement lorsque le
        marche envoie une position. Sinon, ce n'est pas la peine qu'il parle. »
        Avant, le coach envoyait un pouls « recherche en cours » toutes les 5 minutes,
        plus un flash, plus le bilan de chaque bougie M1 — sans la moindre position.
        Ce test verrouille le silence."""
        etat = {"coach_live": {"BTC": {"111": {"started_t": self.now - 10, "dernier_t": 0}}}, "quiet": []}
        r = {"m1": _m1(5, self.now)}
        clock = [self.now]
        with mock.patch.object(ab.time, "time", side_effect=lambda: clock[0]):
            for _ in range(3):
                ab.notifier_coach_live(etat, "BTC", r, {"trade": None})
                clock[0] += ab.COACH_POULS_SEC + 10      # bien au-dela de l'ancien pouls
        self.assertEqual(self.sent, [], "le coach doit se taire tant qu'aucune position n'est ouverte")

    def test_pas_de_pouls_quand_position_ouverte(self):
        etat = {"coach_live": {"BTC": {"111": {"started_t": self.now - 10, "dernier_t": 0}}}, "quiet": []}
        r = {"m1": _m1(5, self.now)}
        trade = {"d": 1, "e": 100.0, "sl": 99.0, "tp1": 102.0, "tp2": 104.0, "ouvert_t": self.now + 1}
        with mock.patch.object(ab.time, "time", return_value=self.now + 10_000):
            ab.notifier_coach_live(etat, "BTC", r, {"trade": trade})
        self.assertFalse(any(t.startswith("🔎 Recherche") for t in self.sent))


if __name__ == "__main__":
    unittest.main()
