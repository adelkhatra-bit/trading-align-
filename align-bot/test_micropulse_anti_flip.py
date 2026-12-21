"""Anti-flip-flop MICROPULSE : pas d'entrée dans le sens opposé moins de 30 min après une sortie."""
import unittest

import align_micropulse as mp

T0 = 1_800_000_000_000
MIN = 60_000


def evt(id_, type_, sens, t_ms):
    return {"id": id_, "marche": "BTC", "sens": sens, "type": type_, "recu_ms": t_ms,
            "entry": 100.0, "sl": 99.0 if sens == "LONG" else 101.0, "tp": 102.0 if sens == "LONG" else 98.0}


class AntiFlipTest(unittest.TestCase):
    def ouvre_puis_sort(self, m, sens, t0, duree_min=10):
        e = evt("e" + sens + str(t0), "ENTRY", sens, t0)
        self.assertEqual(mp.decider(m, e, t0), (True, "entree"))
        mp.valider_envoi(m, e, t0)
        t1 = t0 + duree_min * MIN
        s = evt("s" + sens + str(t0), "SORTIE", sens, t1)
        self.assertEqual(mp.decider(m, s, t1), (True, "sortie"))
        mp.valider_envoi(m, s, t1)

    def test_entree_oppose_dans_les_30_min_apres_sortie_bloquee(self):
        m = {}
        self.ouvre_puis_sort(m, "SHORT", T0)               # sortie SHORT à T0+10 min
        l = evt("l1", "ENTRY", "LONG", T0 + 23 * MIN)      # LONG 13 min après la sortie
        self.assertEqual(mp.decider(m, l, T0 + 23 * MIN), (False, "flip_apres_sortie"))

    def test_entree_oppose_apres_30_min_autorisee(self):
        m = {}
        self.ouvre_puis_sort(m, "SHORT", T0)
        l = evt("l1", "ENTRY", "LONG", T0 + 41 * MIN)      # 31 min après la sortie
        self.assertEqual(mp.decider(m, l, T0 + 41 * MIN), (True, "entree"))

    def test_meme_sens_apres_sortie_non_bloque(self):
        m = {}
        self.ouvre_puis_sort(m, "LONG", T0)
        l = evt("l2", "ENTRY", "LONG", T0 + 15 * MIN)
        self.assertEqual(mp.decider(m, l, T0 + 15 * MIN), (True, "entree"))

    def test_sortie_jamais_bloquee_par_le_garde_fou(self):
        # Une sortie LONG reste annoncée même si une sortie SHORT récente est mémorisée.
        m = {"sorties": {"BTC|SHORT": (T0 + 10 * MIN) / 1000.0},
             "positions": {"BTC|LONG": {"entry": 100.0, "sl": 99.0, "tp": 102.0, "t": T0 / 1000.0}}}
        s = evt("sx", "SORTIE", "LONG", T0 + 12 * MIN)
        self.assertEqual(mp.decider(m, s, T0 + 12 * MIN), (True, "sortie"))

if __name__ == "__main__":
    unittest.main()
