"""Sous le titre de notification (2 lignes), plus de « ALIGN FAST — BTC … » ni de « BTC » seul : l'info arrive tout de suite."""
import os, sys, unittest, urllib.parse
from unittest.mock import patch
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import align_bot as ab

S = "━━━━━━━━━━━━━━━"
CAS_FR = {
    "agitation": (f"⚡ ALIGN FAST — BTC MARCHÉ EN FORTE AGITATION • IMPULSION HAUSSIÈRE RAPIDE\n{S}\n💵 Bybit BTCUSDT : 47,765.30\nnet : +0,098%",
                  "ATTENDS", "IMPULSION HAUSSIÈRE RAPIDE"),
    "confluence": (f"👀 ALIGN FAST — BTC CONFLUENCE MICRO EN FORMATION • HAUSSIER\n{S}\n💵 Prix TradingView M3 : 47,808.45",
                   "ATTENDS", "HAUSSIER"),
    "setup": (f"🟠 ALIGN FAST — BTC SETUP\n{S}\n💵 Prix TradingView M3 : 47,764.05\n🧭 Sens surveillé : SHORT",
              "ZONE ATTEINTE", "Prix TradingView M3"),
    "prealerte": (f"🟠 BTC\n{S}\n🟡 ALIGN FAST — BTC PRÉALERTE M1/M3/M5 • tendance locale LONG (2/3) — pas un signal Pine\nPlan Pine M15 non confirmé.",
                  "PRÉALERTE LONG", "tendance locale LONG (2/3)"),
    "gold": (f"⚡ ALIGN FAST — GOLD MARCHÉ EN FORTE AGITATION • IMPULSION BAISSIÈRE RAPIDE\n{S}\n💵 Prix : 2650.5",
             "ATTENDS", "IMPULSION BAISSIÈRE RAPIDE"),
}


def envoie(texte, chat="-1002"):
    """Passe par telegram() pour de vrai (mise en page + titre de notification) et renvoie le texte envoyé."""
    pris = []

    def faux(url, data=None, *a, **k):
        pris.append(dict(urllib.parse.parse_qsl(data.decode())))
        return {"ok": True, "result": {"message_id": 1}}
    etat = {"canal": "-1001", "canaux_marche": {"BTC": "-1002", "GOLD": "-1003"}, "bot": "x"}
    avant = ab.DERNIER_ETAT
    ab.DERNIER_ETAT = etat
    try:
        with patch.object(ab, "_telegram_sortant_autorise", return_value=True), patch.object(ab, "http_json", side_effect=faux), \
                patch.object(ab, "TOKEN", "x"), patch.object(ab, "TELEGRAM_HTML", True), patch.object(ab, "LANG_EN", set()):
            ab.telegram("sendMessage", chat_id=chat, text=texte)
    finally:
        ab.DERNIER_ETAT = avant
    return pris[-1]["text"]


class SansEnteteRepete(unittest.TestCase):
    @patch.object(ab, "LECTURE_ANCIENNE_ACTIVE", True)      # ancien moteur : mécanisme gardé, éteint en service
    def test_titre_puis_info_tout_de_suite(self):
        for nom, (brut, titre1, premiere_info) in CAS_FR.items():
            with self.subTest(nom):
                lignes = envoie(brut).split("\n")
                self.assertEqual(lignes[0], f"<b>{'⏳ ' if nom in ('agitation', 'confluence', 'gold') else '🟠 ' if nom == 'setup' else '🟡 '}{titre1}</b>")
                self.assertIn(" · ", lignes[1])
                self.assertNotIn("ALIGN FAST", "\n".join(lignes))
                self.assertIn(premiere_info, lignes[2], f"3e ligne = première info utile, pas une marque : {lignes[2]!r}")

    def test_marche_seul_et_marque_retires_mais_pas_le_reste(self):
        t = ab.sans_entete_redondant(f"🟠 BTC\n{S}\n🟡 ALIGN FAST — BTC PRÉALERTE M1/M3/M5\n{S}\ntendance locale LONG (2/3)", "🟡 PRÉALERTE LONG\nBTC · prépare-toi")
        self.assertEqual(t, "tendance locale LONG (2/3)")
        # une info qui n'est pas dans le titre est gardée, sans la marque ni le marché
        t = ab.sans_entete_redondant(f"🟡 ALIGN FAST — BTC M1/M3/M5 WATCH\n{S}\nLONG (2/3)", "ℹ️ WATCH LONG\nBTC · détail dans le message")
        self.assertEqual(t, "M1/M3/M5 WATCH\nLONG (2/3)")

    def test_marche_dans_l_en_tete_apres_le_mot(self):
        t = ab.sans_entete_redondant("🧠 ALIGN FAST — EXPLICATION BTC\nÉvénement : x", "🧠 EXPLICATION\nBTC · le pourquoi du signal")
        self.assertEqual(t, "Événement : x")

    def test_anglais(self):
        t = ab.sans_entete_redondant(f"⚡ ALIGN FAST — BTC MARKET HIGH ACTIVITY\n{S}\nFAST UP-MOVE", "⬆️ SHARP RISE\nBTC · wait for the zone")
        self.assertEqual(t, "FAST UP-MOVE")


class BilanCoach(unittest.TestCase):
    BILAN = (f"🎙 COACH COMMENTATEUR\n👁 EN DIRECT\n{S}\n📊 BILAN 15 MIN\n💵 BTC (prix actuel) : 47801\nℹ️ Info, pas une entrée\n{S}\n"
             "🟢 Bougie en hausse — M15 clôturée\nCorps M15 : +52,40")

    @patch.object(ab, "LECTURE_ANCIENNE_ACTIVE", True)      # ancien moteur : mécanisme gardé, éteint en service
    def test_titre_dit_la_bougie_puis_le_prix(self):
        lignes = envoie(self.BILAN).split("\n")
        self.assertEqual(lignes[0], "<b>🎙 BILAN 15 MIN</b>")
        self.assertEqual(lignes[1], "BTC · bougie en hausse")
        self.assertIn("BTC (prix actuel) :", lignes[2])
        corps = "\n".join(lignes)
        for repete in ("COACH COMMENTATEUR", "EN DIRECT"):
            self.assertNotIn(repete, corps)
        self.assertEqual(corps.count("BILAN 15 MIN"), 1)

    def test_bougie_baisse_plat_et_anglais(self):
        self.assertEqual(ab.titre_notification(self.BILAN.replace("🟢 Bougie en hausse", "🔴 Bougie en baisse")), "🎙 BILAN 15 MIN\nBTC · bougie en baisse")
        self.assertEqual(ab.titre_notification(self.BILAN.replace("🟢 Bougie en hausse", "⚪ Bougie à plat")), "🎙 BILAN 15 MIN\nBTC · bougie à plat")
        self.assertEqual(ab.titre_notification(self.BILAN, anglais=True), "🎙 15-MIN RECAP\nBTC · candle up")
        self.assertEqual(ab.sans_entete_redondant("🎙 LIVE COMMENTATOR\n👁 LIVE\n" + S + "\n📊 15-MINUTE SUMMARY\nBTC (current price) : 1", "🎙 15-MIN RECAP\nBTC · candle up"),
                         "BTC (current price) : 1")

    def test_sans_bougie_titre_par_defaut(self):
        self.assertEqual(ab.titre_notification(f"🎙 COACH COMMENTATEUR\n👁 EN DIRECT\n{S}\n📊 BILAN 15 MIN\nBTC (prix actuel) : 47801"),
                         "🎙 BILAN 15 MIN\nBTC · point du marché")


class LigneQuiRepeteLeTitre(unittest.TestCase):
    def test_rien_n_a_bouge_garde_le_prix_sans_repeter_le_titre(self):
        lignes = envoie(f"😎 RIEN N'A BOUGÉ — 🟠 BTC   47736,04\n{S}\nPetites unités :\n1m").split("\n")
        self.assertEqual(lignes[0], "<b>😴 RIEN N'A BOUGÉ</b>")
        self.assertEqual(lignes[1], "BTC · aucune entrée, j'attends")
        self.assertIn("BTC 47736,04", lignes[2])
        self.assertNotIn("RIEN N'A BOUGÉ", "\n".join(lignes[2:]))

    def test_attente_ne_repete_plus_attente(self):
        lignes = envoie(f"BTC\n{S}\n🟡 ATTENTE ⬆️ HAUSSIER 🟢 — pas encore confirmé").split("\n")
        self.assertEqual(lignes[:2], ["<b>⏳ ATTENTE</b>", "BTC · rien à faire"])
        self.assertEqual(" ".join(x.strip() for x in lignes[2:]), "⬆️ HAUSSIER 🟢 — pas encore confirmé")     # (la ligne est coupée à 26 caractères pour le mobile)
        self.assertNotIn("ATTENTE", "\n".join(lignes[2:]))

    def test_une_phrase_qui_commence_par_le_titre_reste_entiere(self):
        t = "ATTENTE de la clôture M15 avant toute décision\nBTC : 1"
        self.assertEqual(ab.sans_entete_redondant(t, "⏳ ATTENTE\nBTC · rien à faire"), t)


class RienD_Autre(unittest.TestCase):
    def test_entree_inchangee(self):
        brut = "🟢 BTC - LONG\n🎯 Entrée : 47800\n🛑 SL : 47500"
        sortie = envoie(brut).split("\n")
        self.assertEqual(sortie[0], "<b>🟢 ENTRÉE LONG</b>")
        self.assertEqual(sortie[2], "<b>🟢 BTC - LONG</b>")          # la carte d'entrée garde son titre et son séparateur
        self.assertEqual(sortie[3], ab.SEPARATEUR)
        self.assertEqual(ab.sans_entete_redondant(brut, "🟢 ENTRÉE LONG\nBTC · entre maintenant"), brut)

    def test_menus_inchanges(self):
        sortie = envoie("⚙️ Réglages\nChoisis une option")
        self.assertTrue(sortie.startswith("<b>⚙️ Réglages</b>\n" + ab.SEPARATEUR))
        self.assertNotIn(" · ", sortie.split("\n")[1])

    def test_sans_en_tete_rendu_tel_quel(self):
        t = "💵 Prix : 1\nnet : 2"
        self.assertIs(ab.sans_entete_redondant(t, "ℹ️ X\nBTC · y"), t)

    def test_options_par_defaut_inchangees(self):
        self.assertEqual(ab.rendu_html("TITRE\nPrix : 1").split("\n")[:2], ["<b>TITRE</b>", ab.SEPARATEUR])
        self.assertNotEqual(ab.colonne_mobile("Prix TradingView M3 : 47,764.05 et la suite", titre=False),
                            ab.colonne_mobile("Prix TradingView M3 : 47,764.05 et la suite", titre=True))


class CarteAgitationEnClair(unittest.TestCase):
    """« ÇA MONTE/BAISSE FORT » : phrases courtes, pas de jargon, rien de coupé au milieu ; les garde-fous restent affichés."""

    def _item(self, impulse, net, plan=None):
        ev = {"market": "BTC", "state": "MARKET_ACTIVE", "price": 48043.6, "feed_source": "Bybit BTCUSDT",
              "activity_window_s": 60, "activity_range_pct": 0.100, "net_change_pct": net,
              "impulse_direction": impulse, "sample_count": 24, "plan": plan}
        return ab._evenement_fast_vers_telegram({}, ev)

    def _envoye(self, impulse, net, plan=None, idx=1):
        item = self._item(impulse, net, plan)
        return envoie("\n".join(ab.regrouper_alertes([item[idx]])))

    def test_sans_jargon_et_lignes_courtes(self):
        for impulse, net in (("HAUSSIER", 0.091), ("BAISSIER", -0.096), ("INDECIS", 0.01)):
            with self.subTest(impulse):
                sortie = self._envoye(impulse, net)
                for mot in ("inventé", "Entry/SL/TP", "Préalerte uniquement", "surveillance", "ALIGN FAST"):
                    self.assertNotIn(mot, sortie)
                propre = sortie.replace("<b>", "").replace("</b>", "").replace("<blockquote expandable>", "").replace("</blockquote>", "")
                self.assertLessEqual(max(len(l) for l in propre.split("\n")), 30, propre)
                # garde-fous toujours visibles
                self.assertIn("Pas de plan confirmé", propre)
                self.assertIn("aucun niveau d'entrée", propre)
                self.assertIn("Pas une entrée", propre)
                self.assertIn("aucun ordre broker", propre)
                self.assertIn("en 60 s", propre)
                self.assertIn("amplitude 0,100%", propre)

    def test_sens_inconnu_ne_repete_pas_le_titre(self):
        sortie = self._envoye("INDECIS", 0.01)
        self.assertEqual(sortie.split("\n")[0], "<b>⚡ ÇA BOUGE FORT</b>")
        self.assertEqual(sortie.count("AGITATION"), 0)
        self.assertIn("SENS NON CONFIRMÉ", sortie)

    def test_anglais(self):
        en = "\n".join(self._item("HAUSSIER", 0.091)[2])
        for mot in ("fabricated", "Watch alert only"):
            self.assertNotIn(mot, en)
        self.assertIn("No confirmed plan", en)
        self.assertIn("Not an entry", en)
        self.assertIn("no broker order", en)
        self.assertIn("MARKET HIGH ACTIVITY", en)

    def test_plan_confirme_et_contre_plan(self):
        from types import SimpleNamespace as NS
        plan = NS(fresh_now=True, confirmed=True, has_levels=True, direction="LONG", candidate_only=False)
        contre = "\n".join(self._item("BAISSIER", -0.09, plan)[1])
        self.assertIn("Contre le plan LONG", contre)
        self.assertIn("attends la reprise", contre)
        dans = "\n".join(self._item("HAUSSIER", 0.09, plan)[1])
        self.assertIn("Plan LONG confirmé", dans)
        self.assertNotIn("Contre le plan", dans)
        cand = NS(fresh_now=False, confirmed=False, has_levels=False, direction="SHORT", candidate_only=True)
        self.assertIn("Plan SHORT en préparation", "\n".join(self._item("BAISSIER", -0.09, cand)[1]))


if __name__ == "__main__":
    unittest.main()
