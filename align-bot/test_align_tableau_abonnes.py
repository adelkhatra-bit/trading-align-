#!/usr/bin/env python3
"""Les abonnés reçoivent tout ce que reçoit Adel, dans leur langue, et la cassure dit son sens (24/12/2026)."""
import re
import unittest
from unittest import mock

import align_bot as ab
import align_tableau_source as src

OR, BTC = "FOREXCOM:XAUUSD", "CRYPTO:BTCUSD"
G = "\nGrosses unites : 4h {q}, 1h HAUSSE, jour BAISSE, semaine BAISSE{f}"
MESSAGES = [      # (évènement, texte) : les textes exacts de ALIGN_TABLEAU.pine, sans accents
    ("PREPARATION", "👀 PRE-ALERTE — XAUUSD  ACHAT, tout est d'accord\nEntree prevue  3634.63  (TopStep 3649.00)\nStop prevu  3626.74\nTP 1 prevu  3642.00\nTP 2 prevu  3650.00"
     + G.format(q="neutre", f="") + "\nN'entre pas encore : attends que le prix revienne a l'entree. Le message ENTRE TOUT DE SUITE arrive."),
    ("PREPARATION", "👀👀 TOUJOURS EN PREPARATION — XAUUSD  VENTE\nEntree prevue  3634.63\nN'entre pas encore : attends ENTRE TOUT DE SUITE."),
    ("PREPARATION", "⛔ PAS D'ENTREE — XAUUSD  pre-alerte annulee, TP 1 atteint sans revenir sur l'entree\nN'entre pas. Si tu as place un ordre, retire-le."),
    ("PREPARATION", "⛔ PAS D'ENTREE — XAUUSD  ACHAT refuse : une resistance est juste devant\nN'entre pas. Si tu as place un ordre, retire-le."),
    ("PREPARATION", "⛔ PAS D'ENTREE — XAUUSD  ACHAT refuse : la 15 min ne confirme pas\nN'entre pas. Si tu as place un ordre, retire-le."),
    ("RETOURNEMENT", "🔄 RETOURNEMENT CONTRE TA POSITION — XAUUSD  ACHAT\nLa 1 min se retourne a la BAISSE. Le systeme reste en position.\nStop a respecter  3626.74"),
    ("PLAN_EFFACE", "🛑 STOP TOUCHE, SORS — XAUUSD  VENTE\nSortie  3641.40\nEcart avec l'entree  +6.64 pts"),
    ("PLAN_EFFACE", "🛑 STOP TOUCHE, SORS — XAUUSD  VENTE\nSortie  3653.70\nEcart avec l'entree  -5.66 pts"),
    ("PLAN_EFFACE", "🏁 DERNIER TP ATTEINT, SORS — XAUUSD  VENTE\nSortie  3621.71\nEcart avec l'entree  +26.33 pts"),
    ("PLAN_EFFACE", "🌙 FERMETURE TOPSTEP, SORS — XAUUSD  VENTE\nSortie  3641.40\nEcart avec l'entree  +0.00 pts"),
    ("TP1", "🎯 TP 1 ATTEINT — XAUUSD  3640.47\nSa barre disparait du graphique ; le stop suiveur protege le reste."),
    ("TP3", "🎯 TP 3 ATTEINT — XAUUSD  3621.71\nTous les objectifs sont pris."),
    ("OBJECTIF_DEPLACE", "🚀 OBJECTIF REPOUSSE — XAUUSD  VENTE\nTP 2  3631.00\nTP 3  3620.00"),
    ("STOP_DEPLACE", "🟠 STOP SUIVEUR DEPLACE — XAUUSD\nNouveau stop  3641.40\nIl est en dessous de ton entree : tu ne peux plus perdre.\nDeja a l'abri : +66.4 $/contrat"),
    ("STOP_DEPLACE", "🟠 STOP SUIVEUR DEPLACE — XAUUSD\nNouveau stop  3650.00\nIl est au-dessus de la derniere structure.\nPerte possible reduite a : -19 $/contrat"),
    ("TENDANCE", "🧭 LA 4 H PASSE EN HAUSSE — XAUUSD" + G.format(q="HAUSSE", f="") + "\nCe n'est pas une entree : attends ENTRY READY."),
    ("ZONE", "🧱 ZONE DE RETOURNEMENT TOUCHEE — XAUUSD\nSupport 3641.57 - 3646.96, deja touche 6 jours" + G.format(q="neutre", f=" (dans le sens de la 4h)") + "\nN'entre pas encore : attends ENTRY READY."),
    ("CASSURE_ZONE", "🧨 CASSURE — XAUUSD  3634.64\n🟥 SUPPORT casse, il devient resistance  3643.72 - 3648.36 (6 jours)" + G.format(q="neutre", f="") + "\nCe n'est pas une entree : attends ENTRY READY."),
    ("CASSURE_ZONE", "🧨 CASSURE — BTCUSD  49316.76\n🟩 RESISTANCE cassee, elle devient support  48651.32 - 48743.08 (3 jours)\n🧲 FVG haussiere 1 h comblee  48404.82 - 48415.18" + G.format(q="HAUSSE", f="") + "\nCe n'est pas une entree : attends ENTRY READY."),
    ("CASSURE_ZONE", "🧨 CASSURE — XAUUSD  3634.64\n🟥 Order block ACHAT 4 h casse a la baisse  3600.00 - 3610.00\n🟩 Order block VENTE jour casse a la hausse  3600.00 - 3610.00"),
]
PLAN = ("✅ ENTRY READY, ENTREE CONFIRMEE — XAUUSD  ACHAT\n👉 ENTRE TOUT DE SUITE, le prix a touche l'entree annoncee\nEntree  3634.63  (TopStep 3649.00)\nStop  3626.74"
        "\nTP 1  3642.00\nTP 2  3650.00" + G.format(q="HAUSSE", f=" (dans le sens de la 4h)") + "\n📈 EN POSITION — +0.00 pts   stop 3626.74")
FRANCAIS = re.compile(r"[éèêàçùîôÉÈÊÀÇ]|\b(le|la|les|un|une|de|du|des|est|pas|ton|ta|tu|et|dans|avec|entre|attends|sortie|jour|semaine|casse|prix|sens)\b", re.I)


def evenement(ev, texte, ticker=OR, **extra):
    evt, err = src.normaliser(dict({"source": "ALIGN_TABLEAU", "moteur": src.version_attendue(), "event": ev, "tickerid": ticker, "bar_time": "1", "sens": "LONG",
                                    "tp1": 3640.47, "tp3": 3621.71, "stop_suiveur": 3641.4, "position": "1798286400000", "texte": texte.replace("\n", " · ")}, **extra), 1_000_000)
    assert err is None, err
    return evt


def plan(**extra):
    return evenement("PLAN", PLAN, entry=3634.63, sl=3626.74, tp1=3642.0, tp2=3650.0, tp3=None, jour=-1, h1=1, atr15=5.4, **extra)


class SensDeLaCassure(unittest.TestCase):
    def test_titre(self):
        lu = ["\n".join(src.lignes_message(evenement(e, t))) for e, t in MESSAGES if e == "CASSURE_ZONE"]
        self.assertIn("🔴⬇️ CASSURE VERS LE BAS — XAUUSD", lu[0])
        self.assertIn("🟢⬆️ CASSURE VERS LE HAUT — BTCUSD", lu[1])
        self.assertIn("CASSURES DANS LES DEUX SENS", lu[2])

    def test_fvg_seule_n_est_pas_une_cassure(self):
        lu = "\n".join(src.lignes_message(evenement("CASSURE_ZONE", "🧨 CASSURE — XAUUSD  3642.23\n🧲 FVG haussiere 4 h comblee  3635.19 - 3642.90")))
        self.assertIn("VIDE DE PRIX COMBLÉ", lu)
        self.assertNotIn("CASSURE", lu)

    def test_titre_deja_oriente_par_le_graphique_inchange(self):
        lu = "\n".join(src.lignes_message(evenement("CASSURE_ZONE", "🔴⬇️ CASSURE VERS LE BAS — XAUUSD  3634.64\n🟥 SUPPORT casse, il devient resistance  1 - 2")))
        self.assertEqual(lu.count("CASSURE VERS LE BAS"), 1)


class ZoneExpliquee(unittest.TestCase):
    def test_zone_touchee(self):
        lu = "\n".join(src.lignes_message(evenement("ZONE", "🧱 ZONE DE RETOURNEMENT TOUCHEE — XAUUSD\nSupport 3635.92 - 3641.57, deja touche 5 jours\nN'entre pas encore : attends ENTRY READY.")))
        for mot in ("🟩 Support : 3635.92 - 3641.57", "rebondir vers le haut", "retourné dans cette zone 5 jours différents", "attends ENTRY READY"):
            self.assertIn(mot, lu)
        self.assertNotIn("touché 5 jours", lu)
        lu = "\n".join(src.lignes_message(evenement("ZONE", "🧱 ZONE DE RETOURNEMENT TOUCHEE — BTCUSD\nResistance 49000.00 - 49100.00, deja touche 7 jours", BTC)))
        self.assertIn("🟥 Résistance : 49000.00 - 49100.00", lu)
        self.assertIn("repartir vers le bas", lu)

    def test_cassure(self):
        lu = "\n".join(src.lignes_message(evenement(*MESSAGES[17])))
        self.assertIn("3643.72 - 3648.36\n💪 Le prix s'y était déjà retourné 6 jours différents", lu)


class Anglais(unittest.TestCase):
    def test_zone_approchee_aussi(self):
        fr = "\n".join(src.lignes_message(evenement("ZONE_APPROCHEE", "x", zone_low=3635.92, zone_high=3641.57), public=True))
        en = src.en_anglais(fr)
        self.assertIn("3635.92", en)
        self.assertIsNone(FRANCAIS.search(en), en)

    def test_aucun_francais_et_memes_prix(self):
        for evt in [evenement(e, t) for e, t in MESSAGES] + [plan()]:
            fr = "\n".join(src.lignes_message(evt, public=True))
            en = src.en_anglais(fr)
            self.assertIsNone(FRANCAIS.search(en), en)
            self.assertEqual(re.findall(r"\d+\.\d+", fr), re.findall(r"\d+\.\d+", en))


class Diffusion(unittest.TestCase):
    def setUp(self):
        self.t = 1_798_128_000
        self.etat = {"proprio": ["111"], "canaux_marche": {"GOLD": "-1001", "BTC": "-1002"}, "en": ["333"],
                     "auto": {"GOLD": ["222", "444"], "BTC": ["555"]}, "coach_live": {"GOLD": {"333": {}, "222": {}, "111": {}}},
                     "marches_par_chat": {"222": ["GOLD"]}, "bot_off": ["444"]}
        self.envois, self.echec, self.claviers = [], {}, {}
        for cible, valeur in ((ab, {"telegram": self._telegram, "DERNIER_ETAT": self.etat, "TELEGRAM_PULL_MODE": True, "cme_ouvert": lambda t: True}),):
            for k, v in valeur.items():
                p = mock.patch.object(cible, k, v); p.start(); self.addCleanup(p.stop)
        p = mock.patch.object(ab, "LANG_EN", {"333"}); p.start(); self.addCleanup(p.stop)

    def _telegram(self, methode, **params):
        cid = str(params["chat_id"])
        if cid in self.echec:
            raise RuntimeError(self.echec[cid])
        if not ab._telegram_sortant_autorise(methode, params):
            return {"ok": False, "blocked_by_pull_mode": True}
        self.envois.append((cid, params["text"], params.get("disable_notification")))
        self.claviers[cid] = params.get("reply_markup") or ""
        return {"ok": True}

    def _tour(self, evts=(), dt=0):
        for e in evts:
            e["recu_ms"] = self.t * 1000
        return ab.diffuser_tableau(self.etat, now=self.t + dt, lecteur=lambda m: [e for e in evts if e["marche"] == m])

    def test_chaine_et_prives_du_marche_une_seule_fois(self):
        evts = [plan()]
        self._tour(evts); self._tour(evts, 30)
        self.assertEqual(sorted(c for c, _, _ in self.envois), ["-1001", "111", "222", "333"])      # ni 444 (coupé), ni 555 (BTC)
        self.assertIn("ENTER NOW", dict((c, t) for c, t, _ in self.envois)["333"])
        public = dict((c, t) for c, t, _ in self.envois)["-1001"]
        for mot in ("ENTRY READY", "3634.63", "3626.74", "3642.00", "3650.00", "pas un conseil"):
            self.assertIn(mot, public)

    def test_chaine_vip_recoit_les_signaux_des_deux_marches_pas_les_simples_infos(self):
        """Adel, 28 décembre 12 h : l'entrée de 3 h 26 manquait dans ALIGN VIP Signaux."""
        self.etat["canal"] = "-1009"
        a = plan()
        self._tour([a]); self._tour([a], 30)
        vip = [t for c, t, _ in self.envois if c == "-1009"]
        self.assertEqual(len(vip), 1)                                   # une fois, jamais en double
        for mot in ("ENTRY READY", "3634.63", "3649.00", "3626.74", "3642.00"):
            self.assertIn(mot, vip[0])                                   # TradingView et TopStep
        self.assertIn("-1009", ab.abonnes_tableau(self.etat, "BTC"))
        for ev, texte, attendu in ((src.PLAN, "", True), (src.ZONE_APPROCHEE, "🎯 ZONE PROCHE", True), (src.PREPARATION, "❌ ZONE CASSEE, ACHAT ANNULE", True),
                                   ("TP1", "", True), (src.STOP_DEPLACE, "", True), (src.PLAN_EFFACE, "🛑 STOP TOUCHE, SORS", True), (src.PROGRESSION, "🎙 SUIVI DE POSITION", True),
                                   (src.RETOURNEMENT, "", True), (src.OBJECTIF_DEPLACE, "🚀 OBJECTIF REPOUSSE", True), (src.PREPARATION, "👀 RETOUR SUR LE DERNIER CREUX", False), (src.PREPARATION, "👀 TRAIT CASSE, SANS ENTREE", False)):
            self.assertEqual(ab.pour_la_chaine_vip({"evenement": ev, "texte": texte}), attendu, (ev, texte))
        self.etat["tableau_abonnes"] = []
        ab.mettre_en_file_ouverture(self.etat, (["BTC", "GOLD"], "fr", "en"), self.t)
        self.assertNotIn("-1009", [x["cid"] for x in self.etat["tableau_abonnes"]])

    def test_sans_chaine_vip_rien_ne_change(self):
        self.assertEqual(ab.abonnes_tableau({"canaux_marche": {"BTC": "-1002"}}, "BTC"), ["-1002"])

    def test_abonne_prive_peut_arreter_en_un_clic(self):
        self._tour([plan()])
        self.assertIn("botoff:x", self.claviers["222"])
        self.assertNotIn("botoff", self.claviers["111"] + self.claviers["-1001"])

    def test_entree_sonne_information_plus_diffusee(self):
        """Adel, 25 decembre, journal reel : 42 ZONE_APPROCHEE pour UNE entree.

        Avant, une simple information de marche partait aux abonnes en silencieux.
        Elle ne part plus du tout : le moteur la recoit toujours, l'abonne non.
        Une vraie entree, elle, part et sonne.
        """
        self._tour([plan()])
        self.assertEqual([s for c, _, s in self.envois if c == "-1001"], ["false"])
        self.envois.clear()
        self._tour([evenement(*MESSAGES[17])])
        self.assertEqual([s for c, _, s in self.envois if c == "-1001"], [],
                         "une information de marche est encore diffusee aux abonnes")

    def test_note_technique_jamais_publique(self):
        evt = plan(); evt["moteur"] = "ancien"
        self._tour([evt])
        lu = dict((c, t) for c, t, _ in self.envois)
        self.assertIn("VERSION D'INDICATEUR OBSOLÈTE BLOQUÉE", lu["111"])
        self.assertIn("Version reçue : ancien", lu["111"])
        self.assertNotIn("-1001", lu)

    def test_prealerte_zone_approchee_d_une_version_connue_reste_diffusable(self):
        evt = evenement(
            src.ZONE_APPROCHEE,
            "🎯 ZONE PROCHE — BTCUSD  VENTE (short)\nAvis rien ne bloque\nCe n'est PAS une entree : attends ENTRY READY.",
            ticker=BTC,
            moteur="M1-20261228-64",
            zone_low=49329.65,
            zone_high=49473.57,
        )
        self._tour([evt])
        publics = [texte for cid, texte, _ in self.envois if cid == "-1002"]
        self.assertEqual(len(publics), 1)
        self.assertIn("Zone :", publics[0])
        self.assertNotIn("ENTRY READY, ENTREE CONFIRMEE", publics[0])

    def test_prealerte_zone_approchee_d_un_moteur_inconnu_reste_bloquee(self):
        evt = evenement(
            src.ZONE_APPROCHEE,
            "🎯 ZONE PROCHE — BTCUSD  VENTE (short)\nAvis rien ne bloque",
            ticker=BTC,
            moteur="M1-UNKNOWN-999",
            zone_low=49329.65,
            zone_high=49473.57,
        )
        self._tour([evt])
        self.assertEqual(self.envois, [])

    def test_arrivee_zone_est_diffusee_meme_si_avis_bloque_entree(self):
        evt = evenement(
            src.ZONE_APPROCHEE,
            "🎯 ZONE PROCHE — BTCUSD  VENTE (short)\nSL prévu 50206.02\nAvis la 4 h est CONTRE",
            ticker=BTC,
            sens="SHORT",
            moteur=src.version_attendue(),
            zone_low=49329.65,
            zone_high=49473.57,
        )
        self._tour([evt])
        publics = [texte for cid, texte, _ in self.envois if cid == "-1002"]
        self.assertEqual(len(publics), 1)
        self.assertIn("Pas d'entrée pour l'instant : la 4 h est contre.", publics[0])
        self.assertIn("N'entre pas encore", publics[0])

    def test_plan_refuse_est_marque_et_ne_rejoue_pas(self):
        evt = plan()
        with mock.patch.object(src, "decider", return_value=(False, "trop_rapproche")):
            self._tour([evt])
        position = self.etat["agenda_positions"]["GOLD"]["pos"]
        self.assertTrue(position["refusee"])
        self.assertIn(evt["id"], self.etat["tableau_source"]["GOLD"]["vus"])
        self._tour([evt], 30)
        self.assertEqual(self.envois, [])
        self.assertTrue(self.etat["agenda_positions"]["GOLD"]["pos"]["refusee"])

    def test_panne_garde_l_ordre_puis_perime(self):
        self.echec = {"-1001": "HTTP Error 429: Too Many Requests: retry after 400"}
        tp = evenement("TP1", MESSAGES[10][1], tp1=3642.0)
        self._tour([plan(), tp])
        self.assertEqual([c for c, _, _ in self.envois if c == "-1001"], [])
        self.echec = {}
        self._tour(dt=30)
        self.assertEqual(["ENTRY READY" in t for c, t, _ in self.envois if c == "-1001"], [True, False])
        self.echec = {"-1001": "HTTP Error 500"}; self.envois.clear()
        e = plan(); e["id"] = "autre"
        self._tour([e], 100)
        self.echec = {}
        self._tour(dt=200)
        self.assertEqual([c for c, _, _ in self.envois if c == "-1001"], [])       # plus de trois minutes : jamais envoyée
        self.assertEqual(self.etat["tableau_abonnes"], [])

    def test_abonne_injoignable_retire_sans_bloquer(self):
        self.echec = {"222": "HTTP Error 403: Forbidden: bot was blocked by the user"}
        self._tour([plan()])
        self.assertEqual(self.etat["tableau_abonnes"], [])
        self.assertIn("-1001", [c for c, _, _ in self.envois])

    def test_autre_marche_refuse(self):
        self.assertTrue(ab._telegram_envoyer_tableau(self.etat, "-1002", "x", "GOLD").get("blocked_by_tableau_scope"))
        self.assertFalse(ab._telegram_sortant_autorise("sendMessage", {"chat_id": "-1001", "text": "x"}))


class TelegramTableau429(unittest.TestCase):
    """Le 429 d'un message TABLEAU est retenté par la file source, jamais par l'outbox générique."""

    def setUp(self):
        self.etat = {"proprio": ["111"], "canaux_marche": {"BTC": "-100BTC", "GOLD": "-100GOLD"}}
        self.ancien_etat = ab._ETAT_COURANT.get("etat")
        self.ancien_dernier = ab.DERNIER_ETAT
        self.ancien_token = ab.TOKEN
        self.ancien_pull = ab.TELEGRAM_PULL_MODE
        self.anciens_cooldowns = dict(ab.TELEGRAM_RETRY_UNTIL)
        ab._ETAT_COURANT["etat"] = self.etat
        ab.DERNIER_ETAT = self.etat
        ab.TOKEN = "test-token"
        ab.TELEGRAM_PULL_MODE = True
        ab.TELEGRAM_RETRY_UNTIL.clear()

    def tearDown(self):
        if self.ancien_etat is None:
            ab._ETAT_COURANT.pop("etat", None)
        else:
            ab._ETAT_COURANT["etat"] = self.ancien_etat
        ab.DERNIER_ETAT = self.ancien_dernier
        ab.TOKEN = self.ancien_token
        ab.TELEGRAM_PULL_MODE = self.ancien_pull
        ab.TELEGRAM_RETRY_UNTIL.clear()
        ab.TELEGRAM_RETRY_UNTIL.update(self.anciens_cooldowns)
        ab.TELEGRAM_PULL_CONTEXT.tableau_envoi = None

    def test_429_tableau_reste_dans_sa_file_et_est_reessaye_une_seule_fois(self):
        texte = "✅ ENTRY READY — BTC ACHAT"
        with mock.patch.object(ab, "http_json",
                               side_effect=RuntimeError("HTTP Error 429: Too Many Requests: retry after 30")):
            premier = ab._telegram_envoyer_tableau(self.etat, "111", texte, "BTC")
        self.assertFalse(premier.get("ok"))
        self.assertIn("111", ab.TELEGRAM_RETRY_UNTIL)
        # La source TABLEAU (Worker pour le propriétaire, tableau_abonnes pour les inscrits)
        # garde l'événement en attente ; l'outbox privée générique ne doit pas le copier.
        self.assertEqual(self.etat.get("telegram_outbox", []), [])

        ab.TELEGRAM_RETRY_UNTIL.clear()  # simule l'expiration du cooldown Telegram
        with mock.patch.object(ab, "http_json", return_value={"ok": True, "result": {"message_id": 77}}) as envoi:
            second = ab._telegram_envoyer_tableau(self.etat, "111", texte, "BTC")
        self.assertTrue(second.get("ok"))
        self.assertEqual(envoi.call_count, 1)
        self.assertEqual(self.etat.get("telegram_outbox", []), [])


if __name__ == "__main__":
    unittest.main()
