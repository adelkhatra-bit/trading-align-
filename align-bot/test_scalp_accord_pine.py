"""Régression : le scalping automatique ne publie une entrée que si elle est dans le même sens que le plan Pine M15 confirmé."""
import unittest
from unittest import mock

import align_bot as ab


class ScalpAccordPine(unittest.TestCase):
    def _plan(self, available=True, confirmed=True, direction=1):
        return {"available": available, "confirmed": confirmed, "direction": direction}

    def _ok(self, plan, label):
        with mock.patch.object(ab, "plan_indicateur", return_value=plan), \
             mock.patch.dict(ab.DERNIERS, {"BTC": {}}, clear=False):
            return ab.scalp_auto_accord_pine("BTC", label)

    def test_sans_plan_pine_confirme_rien_publie(self):
        self.assertFalse(self._ok(self._plan(confirmed=False, direction=1), "LONG"))
        self.assertFalse(self._ok(self._plan(available=False, direction=0), "SHORT"))

    def test_sens_oppose_a_pine_bloque(self):
        # Cas réel : Pine LONG, scanner SHORT -> refusé
        self.assertFalse(self._ok(self._plan(direction=1), "SHORT"))
        self.assertFalse(self._ok(self._plan(direction=-1), "LONG"))

    def test_meme_sens_que_pine_passe(self):
        self.assertTrue(self._ok(self._plan(direction=1), "LONG"))
        self.assertTrue(self._ok(self._plan(direction=-1), "SHORT"))

    def test_erreur_du_plan_bloque(self):
        with mock.patch.object(ab, "plan_indicateur", side_effect=RuntimeError("x")):
            self.assertFalse(ab.scalp_auto_accord_pine("BTC", "LONG"))


if __name__ == "__main__":
    unittest.main()


class BoutonRentrePrealerte(unittest.TestCase):
    """Régression : la pré-alerte et le point d'entrée portent le bouton « Je prends cette position » (suivi du coach)."""

    def test_prealerte_a_le_bouton_je_prends(self):
        texte = ("🟡 ALIGN FAST — BTC PRÉALERTE M1/M3/M5 • SHORT (2/3)\n"
                 "⏳ Plan Pine M15 non confirmé. Aucun Entry/SL/TP ; aucune entrée autorisée.")
        boutons = ab.boutons_canal({"bot": "align_mtf_adel_bot"}, texte)
        self.assertIn("Je prends cette position", boutons)

    def test_message_sans_position_n_a_pas_le_bouton(self):
        boutons = ab.boutons_canal({"bot": "align_mtf_adel_bot"}, "🌐 Bienvenue sur ALIGN")
        self.assertNotIn("Je prends cette position", boutons)


class BoutonRentreChaineMarche(unittest.TestCase):
    """Régression : pré-alerte dans la chaîne du marché (ALIGN BTC Commentateur) porte « Je prends cette position »."""

    def test_prealerte_chaine_marche_a_le_bouton(self):
        etat = {"canal": "-100", "canaux_marche": {"BTC": "-200"}, "bot": "align_mtf_adel_bot"}
        envois = []
        with mock.patch.object(ab, "_envoi_sur", side_effect=lambda cid, **kw: envois.append(kw)), \
             mock.patch.object(ab, "boutons_chaine_marche", return_value='{"inline_keyboard": []}'):
            ab._telegram_envoyer_fast_channel(etat, "-200", "🟡 ALIGN FAST — BTC PRÉALERTE M1/M3/M5 • SHORT", {"BTC"})
        self.assertTrue(envois)
        self.assertIn("Je prends cette position", envois[0].get("reply_markup", ""))
