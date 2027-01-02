"""2 janvier 2027 : les messages partaient 11 à 26 s après la clôture 1 min. Lecture rapide au début de chaque minute, sans épuiser le relais."""
import unittest

import align_bot as b


class LectureRapide(unittest.TestCase):
    def lectures(self, debut, duree, pas=0.5):
        """Instants de lecture avec la même règle que diffuser_tableau."""
        derniere, lus, t = -1e9, [], debut
        while t < debut + duree:
            if t - derniere >= b.cadence_tableau(t):
                lus.append(t)
                derniere = t
            t += pas
        return lus

    def test_un_evenement_recu_a_la_cloture_est_lu_en_moins_de_quatre_secondes(self):
        lus = self.lectures(0, 3600)
        for minute in range(1, 59):
            for arrivee in (0.4, 1.0, 2.5, 6.0, 12.0):
                t = minute * 60 + arrivee
                self.assertLess(min(x for x in lus if x >= t) - t, 4)

    def test_le_relais_n_est_pas_sature(self):
        self.assertLess(len(self.lectures(0, 86400)) * 2, 25000)      # deux marchés ; le relais accepte 100 000 demandes par jour

    def test_diffuser_tableau_suit_cette_cadence(self):
        import inspect
        self.assertIn('maintenant - _TABLEAU_DERNIERE_SONDE["t"] < cadence_tableau(maintenant)', inspect.getsource(b.diffuser_tableau))


if __name__ == "__main__":
    unittest.main()
