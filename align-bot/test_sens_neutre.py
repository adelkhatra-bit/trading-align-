"""Une zone indecise ne doit JAMAIS etre etiquetee comme une vente.

Adel, 26 decembre : « Sens neutre transforme en short. La ligne 2076 envoie sens egal 0
quand le prix est entre 2 zones. La fonction f_jsens transforme toute valeur differente
de 1 en short. Consequence, une information neutre peut etre etiquetee comme une vente. »
"""
import re
import unittest
from pathlib import Path

PINE = (Path(__file__).parent / "pine" / "ALIGN_TABLEAU.pine").read_text(encoding="utf-8")
WORKER = (Path(__file__).parent.parent / "cloud" / "align-tv-mailbox" / "worker.js").read_text(encoding="utf-8")


class SensNeutre(unittest.TestCase):
    def test_f_jsens_distingue_les_trois_cas(self):
        ligne = next(l for l in PINE.splitlines() if l.startswith("f_jsens("))
        self.assertIn('sens == 1 ? "LONG"', ligne)
        self.assertIn('sens == -1 ? "SHORT"', ligne)
        self.assertIn('"NEUTRE"', ligne)

    def test_le_neutre_n_est_jamais_une_vente(self):
        """Le bug : « sens == 1 ? LONG : SHORT » renvoyait SHORT pour 0 ET pour na."""
        ligne = next(l for l in PINE.splitlines() if l.startswith("f_jsens("))
        self.assertNotIn('(sens == 1 ? "LONG" : "SHORT")', ligne)

    def test_les_trois_evenements_qui_envoyaient_un_zero(self):
        """ZONE_APPROCHEE entre deux zones, TENDANCE 4 h neutre, ZONE sans role."""
        self.assertIn("f_jsens(entreDeux ? 0 : apSens)", PINE)
        for evenement in ('f_jbase("TENDANCE") + f_jsens(', 'f_jbase("ZONE") + f_jsens('):
            self.assertIn(evenement, PINE)

    def test_le_worker_omet_un_sens_inconnu_au_lieu_de_l_inventer(self):
        """Garde-fou de l'autre bout : seuls LONG et SHORT sont retenus, NEUTRE est omis."""
        self.assertIn('payload.sens === "LONG" || payload.sens === "SHORT"', WORKER)

    def test_aucune_regle_d_entree_n_est_touchee(self):
        """Le correctif ne porte que sur l'etiquette envoyee, jamais sur la decision."""
        for verrou in ("bool entreeAuBord = estOr ? true",
                       "f_contreJour(int s, int dD, float d60)",
                       "float capStop  = estBtc ? 3.0 : 2.0"):
            self.assertIn(verrou, PINE)


if __name__ == "__main__":
    unittest.main()
