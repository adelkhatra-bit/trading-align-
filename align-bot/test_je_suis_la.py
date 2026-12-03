import os, sys, json, unittest
from unittest import mock
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import align_bot as ab


class JeSuisLa(unittest.TestCase):
    def setUp(self):
        self.envoyes, self.publies, self.cb = [], [], []
        self.patches = [
            mock.patch.object(ab, "_envoi_sur", side_effect=lambda cid, **k: self.envoyes.append((cid, k)) or {"ok": True}),
            mock.patch.object(ab, "live_publier", side_effect=lambda m: self.publies.append(m) or True),
            mock.patch.object(ab, "telegram", side_effect=lambda m, **k: self.cb.append((m, k)) or {"ok": True}),
            mock.patch.dict(ab._LIVE_DERNIER, {}, clear=True),
        ]
        for p in self.patches:
            p.start()

    def tearDown(self):
        for p in self.patches:
            p.stop()

    def test_bouton_present_dans_accueil(self):
        etat = {"liens_marche": {"BTC": "https://t.me/+abc"}, "live_on": True}
        ab.accueil_liens(etat, "7", "BTC")
        markup = json.loads(self.envoyes[-1][1]["reply_markup"])
        textes = {b["text"]: b.get("callback_data") for ligne in markup["inline_keyboard"] for b in ligne}
        self.assertEqual(textes.get("👋 Je suis là"), "present:x")

    def test_pas_de_bouton_present_hors_live(self):
        etat = {"liens_marche": {"BTC": "https://t.me/+abc"}, "live_on": False}
        with mock.patch.object(ab, "LIVE_24H", False):
            ab.accueil_liens(etat, "7", "BTC")
        self.assertNotIn("Je suis là", self.envoyes[-1][1]["reply_markup"])

    def test_clic_present_hors_live_ne_publie_rien(self):
        etat = {"prenoms": {"7": "Marie"}, "live_on": False}
        with mock.patch.object(ab, "LIVE_24H", False):
            self.assertTrue(ab.live_callback(etat, set(), {"id": "cb9"}, "present", "x", "7"))
        self.assertEqual(self.publies, [])
        self.assertIn("Pas de live", self.envoyes[-1][1]["text"])

    def test_prefixe_present_routable(self):
        self.assertIn("present", ab.TELEGRAM_CALLBACK_HANDLER_PREFIXES)

    def test_clic_present_publie_prenom_et_repond(self):
        etat = {"prenoms": {"7": "Marie Dupont"}, "live_on": True}
        self.assertTrue(ab.live_callback(etat, set(), {"id": "cb1"}, "present", "x", "7"))
        self.assertTrue(any("MARIE" in m and "EST SUR LE LIVE" in m for m in self.publies))
        self.assertEqual(self.cb[-1][1]["callback_query_id"], "cb1")

    def test_double_clic_anti_spam(self):
        etat = {"prenoms": {"7": "Marie"}, "live_on": True}
        ab.live_callback(etat, set(), {"id": "cb1"}, "present", "x", "7")
        ab.live_callback(etat, set(), {"id": "cb2"}, "present", "x", "7")
        self.assertEqual(len(self.publies), 1)
        self.assertIn("Déjà envoyé", self.envoyes[-1][1]["text"])


class PreImpulsionCooldown(unittest.TestCase):
    """Régression Codex : une bougie vue pendant le cooldown ne doit pas être perdue."""
    def _bars(self, dernier_t):
        bars = [{"t": dernier_t - 60 * (16 - i), "o": 100.0, "h": 100.5, "l": 99.5, "c": 100.2} for i in range(15)]
        bars.append({"t": dernier_t, "o": 100.0, "h": 110.0, "l": 99.0, "c": 109.0})
        return bars

    def test_bougie_qualifiante_reste_disponible_apres_cooldown(self):
        t = 1_800_000_000 - 1_800_000_000 % 60
        now = t + 60 + 5
        r = {"m1": self._bars(t)}
        mem = {"pre_imp_sent_t": now - 10}           # une pré-alerte vient d'être envoyée
        self.assertIsNone(ab.pre_impulsion_m1(r, mem, now))
        self.assertNotIn("pre_imp_t", mem)           # rien consommé pendant le cooldown
        res = ab.pre_impulsion_m1(r, mem, now + 60)  # 60 s plus tard, bougie encore fraîche
        self.assertIsNotNone(res)
        self.assertEqual(res["direction"], 1)
        self.assertEqual(mem["pre_imp_t"], t)


if __name__ == "__main__":
    unittest.main()
