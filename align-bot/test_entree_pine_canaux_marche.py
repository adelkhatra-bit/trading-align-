"""Entrées Pine validées : reconnues quel que soit le gabarit (FR/EN, en-tête marché ou regroupement « ⚡ N infos »),
routées vers la chaîne de LEUR marché (BTC → chaîne BTC, GOLD → chaîne GOLD), et jamais livrées dans la chaîne d'un autre marché.

Régression : le titre « 🎯 ENTRÉE PINE VALIDÉE » vient après l'en-tête « 🥇 GOLD » ; est_entree ne lisait que la 1re ligne,
donc aucune entrée Pine n'arrivait dans les chaînes marché et la chaîne VIP la bloquait."""
import unittest
from unittest import mock

import align_bot as ab


def ev_pine(m, d=1):
    """Événement « entrée Pine validée » minimal, avec les champs que produit evenements_pine."""
    return dict(
        kind="pine_entry", m=m, ic=ab.ICONE[m], seuil=ab.MIN_ALIGN, n=8, c=2, d=d,
        compression_uts=[], bull_count=8, bear_count=0, neutral_count=3,
        ordre="achat" if d == 1 else "vente", profil="INTRADAY",
        ut_plan="M15", ut="M15", entree="2650,10", za="2648,00", zb="2651,00",
        sl="2640,00", tp1="2665,00", tp="2680,00", rr="2,1", rrp="3,4",
        rejets="Retest Pine + clôture M15 confirmée",
        rejets_en="Pine retest + confirmed M15 close",
        pine_confirmed=True,
    )


def texte_entree(m, anglais=False, etat=None):
    return "\n".join(ab.texte_pine({} if etat is None else etat, ev_pine(m), anglais))


ETAT_CHAINES = {"canal": "-100VIP", "canaux_marche": {"BTC": "-100BTC", "GOLD": "-100GOLD"}, "marches_par_chat": {}}


class EntreePineReconnue(unittest.TestCase):
    def test_chaque_gabarit_fr_et_en_est_reconnu_sur_gold_et_btc(self):
        for anglais in (False, True):
            for m in ("GOLD", "BTC"):
                etat = {}
                for _ in range(3):                      # les 3 variantes du gabarit pine_entry tournent
                    texte = texte_entree(m, anglais, etat)
                    self.assertTrue(ab.est_entree(texte), texte)

    def test_la_premiere_ligne_est_seulement_l_entete_marche(self):
        # Cause racine documentée : le titre d'entrée n'est jamais en 1re ligne.
        self.assertEqual(texte_entree("GOLD").split("\n")[0], "🥇 GOLD")
        self.assertEqual(texte_entree("BTC").split("\n")[0], "🟠 BTC")

    def test_reconnue_quand_regroupee_avec_une_autre_info(self):
        groupe = ab.regrouper_alertes([ab.texte_pine({}, ev_pine("GOLD")), ["🟩 GOLD : suivi du plan"]])
        texte = "\n".join(groupe)
        self.assertIn("ENTRÉE PINE VALIDÉE", texte)
        self.assertTrue(ab.est_entree(texte), texte)

    def test_sniper_suivi_et_niveaux_seuls_ne_sont_pas_des_entrees(self):
        etat = {}
        for _ in range(3):
            sniper = "\n".join(ab.texte_pine(etat, dict(ev_pine("GOLD"), kind="sniper")))
            self.assertFalse(ab.est_entree(sniper), sniper)
        self.assertFalse(ab.est_entree("🥇 GOLD\n🛑 SL Pine 2640,00 • TP1 Pine 2665,00 • TP2 Pine 2680,00"))
        self.assertFalse(ab.est_entree("🥇 GOLD\n✅ GOLD : RETOURNEMENT CONFIRMÉ SHORT"))
        self.assertFalse(ab.est_entree(""))
        self.assertFalse(ab.est_entree(None))

    def test_entrees_historiques_toujours_reconnues(self):
        self.assertTrue(ab.est_entree("🟢 GOLD - LONG\nSL 2640"))
        self.assertTrue(ab.est_entree("J'ENTRE MAINTENANT sur BTC"))

    def test_titres_lus_dans_les_gabarits_fr_et_en(self):
        titres = ab._titres_entree_pine()
        self.assertTrue(any(t.startswith("🎯 ENTRÉE PINE VALIDÉE") for t in titres))
        self.assertTrue(any(t.startswith("🎯 PINE ENTRY CONFIRMED") for t in titres))


class RoutageEntreePine(unittest.TestCase):
    def setUp(self):
        self.etat = dict(ETAT_CHAINES, canaux_marche=dict(ETAT_CHAINES["canaux_marche"]))

    def _message(self, texte, marche):
        t = ab.Msg(texte)
        t.marches = frozenset({marche})
        return t

    def test_entree_gold_va_dans_la_chaine_gold_et_jamais_dans_la_vip(self):
        dest = ab.destinataires_message(self.etat, [], self._message(texte_entree("GOLD"), "GOLD"))
        self.assertEqual(dest, ["-100GOLD"])

    def test_entree_btc_va_dans_la_chaine_btc_et_jamais_dans_la_vip(self):
        dest = ab.destinataires_message(self.etat, [], self._message(texte_entree("BTC"), "BTC"))
        self.assertEqual(dest, ["-100BTC"])

    def test_sans_chaine_configuree_pour_le_marche_repli_sur_la_vip(self):
        etat = dict(self.etat, canaux_marche={})
        dest = ab.destinataires_message(etat, [], self._message(texte_entree("GOLD"), "GOLD"))
        self.assertEqual(dest, ["-100VIP"])

    def test_message_qui_n_est_pas_une_entree_garde_son_routage(self):
        dest = ab.destinataires_message(self.etat, [], self._message("📈 GOLD : 3/11 UT dans le sens du plan", "GOLD"))
        self.assertEqual(dest, ["-100VIP"])


class GateChaineMarche(unittest.TestCase):
    def setUp(self):
        self.etat = dict(ETAT_CHAINES, canaux_marche=dict(ETAT_CHAINES["canaux_marche"]))
        self.patches = [mock.patch.object(ab, "DERNIER_ETAT", self.etat), mock.patch.object(ab, "TELEGRAM_PULL_MODE", True)]
        for p in self.patches:
            p.start()

    def tearDown(self):
        for p in reversed(self.patches):
            p.stop()

    def _autorise(self, cid, texte):
        return ab._telegram_sortant_autorise("sendMessage", {"chat_id": cid, "text": texte})

    def test_entree_passe_dans_sa_chaine_et_jamais_dans_celle_d_un_autre_marche(self):
        self.assertTrue(self._autorise("-100GOLD", texte_entree("GOLD")))
        self.assertTrue(self._autorise("-100BTC", texte_entree("BTC")))
        self.assertFalse(self._autorise("-100BTC", texte_entree("GOLD")))
        self.assertFalse(self._autorise("-100GOLD", texte_entree("BTC")))

    def test_commentaire_reste_bloque_dans_la_chaine_marche(self):
        self.assertFalse(self._autorise("-100GOLD", "📈 GOLD : 3/11 UT dans le sens du plan"))


class DiffusionEntreePine(unittest.TestCase):
    def test_entree_gold_livree_sur_la_chaine_gold_seule_et_acceptee_par_le_filtre(self):
        etat = dict(ETAT_CHAINES, canaux_marche=dict(ETAT_CHAINES["canaux_marche"]))
        envoyes = []

        def enregistre(_etat, cid, texte, _marches):
            envoyes.append((str(cid), texte))

        with mock.patch.object(ab, "DERNIER_ETAT", etat), mock.patch.object(ab, "TELEGRAM_PULL_MODE", True), \
                mock.patch.object(ab, "_telegram_envoyer_coach_prealerte", side_effect=enregistre):
            fr = ab.texte_pine(etat, ev_pine("GOLD"))
            en = ab.texte_pine(etat, ev_pine("GOLD"), True)
            ab.diffuser_evenements(etat, [], [({"GOLD"}, fr, en)])
            self.assertEqual([cid for cid, _ in envoyes], ["-100GOLD"])
            cid, texte = envoyes[0]
            self.assertTrue(ab._telegram_sortant_autorise("sendMessage", {"chat_id": cid, "text": texte}))


if __name__ == "__main__":
    unittest.main()
