"""Régression : « Savoir plus » ouvre le détail du message cliqué, pas le dernier événement du marché."""
import json, os, sys, unittest
from unittest import mock
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import align_bot as ab


class SavoirPlusDuMessage(unittest.TestCase):
    def _envoi_canal(self, etat, texte):
        envois = []
        with mock.patch.object(ab, "_envoi_sur", side_effect=lambda cid, **kw: envois.append(kw)), \
             mock.patch.object(ab, "boutons_chaine_marche", return_value='{"inline_keyboard": []}'):
            ab._telegram_envoyer_fast_channel(etat, "-200", texte, {"BTC"})
        kb = json.loads(envois[-1]["reply_markup"])
        return next(b["url"] for row in kb["inline_keyboard"] for b in row if "Savoir plus" in b["text"])

    def _clic(self, etat, url):
        charge = url.split("?start=", 1)[1]
        envois = []
        etat["_test_uid"] = etat.get("_test_uid", 0) + 1
        upd = {"update_id": etat["_test_uid"], "message": {"message_id": 1, "text": "/start " + charge,
                                          "chat": {"id": 42, "type": "private"}, "from": {"id": 42}}}
        with mock.patch.object(ab, "_envoi_sur", side_effect=lambda cid, **kw: envois.append(kw)), \
             mock.patch.object(ab, "journal_ajouter"):
            try:
                ab.traiter(etat, {"42"}, [upd])
            except Exception:
                pass
        return envois[0]["text"] if envois else ""

    def test_chaque_bouton_ouvre_son_detail(self):
        etat = {"canal": "-100", "canaux_marche": {"BTC": "-200"}, "fast_detail": {"BTC": "DÉTAIL PRÉALERTE 22:10"}}
        url1 = self._envoi_canal(etat, "🟡 ALIGN FAST — BTC PRÉALERTE")
        etat["fast_detail"]["BTC"] = "DÉTAIL AGITATION 22:30"
        url2 = self._envoi_canal(etat, "⚡ ALIGN FAST — BTC MARCHÉ EN FORTE AGITATION")
        self.assertNotEqual(url1, url2)
        self.assertLessEqual(len(url1.split("?start=")[1]), 64)
        self.assertIn("DÉTAIL PRÉALERTE 22:10", self._clic(etat, url1))
        self.assertIn("DÉTAIL AGITATION 22:30", self._clic(etat, url2))

    def test_ancien_lien_sans_numero(self):
        etat = {"fast_detail": {"BTC": "DERNIER DÉTAIL"}}
        self.assertIn("DERNIER DÉTAIL", self._clic(etat, ab.BOT_LIEN + "?start=ecran_btc"))

    def test_memoire_bornee(self):
        etat = {}
        for i in range(ab.DETAILS_MSG_MAX + 50):
            ab.memoriser_detail(etat, "BTC", f"d{i}")
        self.assertEqual(len(etat["details_msg"]), ab.DETAILS_MSG_MAX)


if __name__ == "__main__":
    unittest.main()
