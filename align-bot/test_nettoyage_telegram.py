import unittest

import nettoyer_telegram as n

ETAT = {"canaux_marche": {"BTC": "-1", "GOLD": "-2"}, "canal": "-3", "canal_preuves": "-4"}


class Nettoyage(unittest.TestCase):
    def jouer(self, plan, effacer, droit=True):
        self.appels = []

        def appel(m, **p):
            self.appels.append((m, p))
            return {"ok": True, "result": {"getMe": {"id": 9}, "getChatMember": {"status": "administrator", "can_delete_messages": droit},
                                           "getChat": {"pinned_message": {"message_id": 7}}}.get(m, True)}
        return n.nettoyer(ETAT, n.lire_plan(plan), effacer, appel, pause=lambda s: None)

    def effaces(self):
        return [(p["chat_id"], i) for m, p in self.appels if m == "deleteMessages" for i in p["message_ids"]]

    def test_verifier_n_efface_rien(self):
        self.assertEqual(self.jouer("BTC:250:5", False), 0)
        self.assertEqual(self.effaces(), [])

    def test_garde_les_epingles_et_ne_sort_pas_du_canal(self):
        self.jouer("BTC:250:5,8", True)
        self.assertEqual(self.effaces(), [("-1", i) for i in range(1, 251) if i not in (5, 7, 8)])
        self.assertTrue(all(len(p["message_ids"]) <= 100 for m, p in self.appels if m == "deleteMessages"))

    def test_sans_droit_rien_n_est_tente(self):
        self.assertEqual(self.jouer("VIP:10:", True, droit=False), 1)
        self.assertEqual(self.effaces(), [])

    def test_un_message_ineffacable_n_en_bloque_pas_cent(self):
        effaces = []

        def appel(m, **p):
            if m != "deleteMessages":
                return {"ok": True, "result": {"id": 9, "status": "administrator", "can_post_messages": True}}
            if 1 in p["message_ids"] or 57 in p["message_ids"]:
                return {"ok": False, "description": "Bad Request: message can't be deleted"}
            effaces.extend(p["message_ids"])
            return {"ok": True}
        self.assertEqual(n.nettoyer(ETAT, n.lire_plan("GOLD:200:99"), True, appel, pause=lambda s: None), 0)
        self.assertEqual(sorted(effaces), [i for i in range(1, 201) if i not in (1, 57, 99)])

    def test_plan_douteux_refuse(self):
        for p in ("", "LORY:10:", "BTC:abc:", "BTC:0:", "BTC:10:;BTC:20:", "BTC:10:x"):
            with self.subTest(p=p), self.assertRaises(ValueError):
                n.lire_plan(p)


if __name__ == "__main__":
    unittest.main()
