"""ALIGN TABLEAU est la seule source des entrées et du suivi : aucun ancien moteur n'écrit dans sa mémoire."""
import ast
import json
import os
import pathlib
import re
import tempfile
import time
import unittest
from unittest import mock

import align_bot as ab
import align_tableau_source as src
import align_tv_mailbox_feeder as feeder
import auto_trade
import topstep_trade

ICI = pathlib.Path(__file__).resolve().parent
ARBRE = ast.parse((ICI / "align_bot.py").read_text(encoding="utf-8"))
WORKER = (ICI.parent / "cloud" / "align-tv-mailbox" / "worker.js").read_text(encoding="utf-8")
PINE = (ICI / "pine" / "ALIGN_TABLEAU.pine").read_text(encoding="utf-8")
MEMOIRES = {"agenda_positions", "stats_tableau", "tableau_source"}
FONCTIONS = [n for n in ast.walk(ARBRE) if isinstance(n, ast.FunctionDef)]


def appelle(f, *noms):
    """f appelle-t-elle l'un de ces noms (« agent » ou « align_agenda.suivre ») ?"""
    return any(isinstance(n, ast.Call) and ast.unparse(n.func) in noms for n in ast.walk(f))


class SourceUnique(unittest.TestCase):
    def test_qui_touche_la_memoire_du_tableau(self):
        qui = {f.name for f in FONCTIONS if any(isinstance(n, ast.Constant) and n.value in MEMOIRES for n in ast.walk(f))}
        self.assertLessEqual({"suivre_stats_tableau", "diffuser_tableau", "diffuser_agenda"}, qui)
        self.assertEqual(qui & self.anciens(), set())

    @staticmethod
    def anciens():
        """Toute fonction qui appelle un ancien moteur ou un ancien prix."""
        return {f.name for f in FONCTIONS if appelle(f, "agent", "plan_indicateur", "auto_entree", "diffuser_micropulse", "prix_actuel", "or_spot")}

    def test_seul_diffuser_tableau_ecrit_une_position(self):
        self.assertEqual({f.name for f in FONCTIONS if appelle(f, "align_agenda.suivre", "align_agenda.marquer")}, {"diffuser_tableau"})
        self.assertEqual({f.name for f in FONCTIONS if appelle(f, "align_stats.suivre")}, {"suivre_stats_tableau"})
        self.assertEqual({f.name for f in FONCTIONS if appelle(f, "suivre_stats_tableau")}, {"diffuser_tableau"})

    def test_le_parcours_tableau_n_appelle_aucun_ancien_moteur(self):
        parcours = {"diffuser_tableau", "lire_tableau", "suivre_stats_tableau", "mettre_en_file_abonnes", "livrer_abonnes", "diffuser_agenda"}
        trouves = {f.name for f in FONCTIONS if f.name in parcours}
        self.assertEqual(trouves, parcours)
        self.assertFalse(parcours & self.anciens())

    def test_interrupteurs(self):
        self.assertTrue(ab.TABLEAU_TELEGRAM_ACTIF)
        self.assertFalse(ab.MICROPULSE_TELEGRAM_ACTIF)
        self.assertTrue(ab.V25_RETIRE)
        self.assertIs(auto_trade.REEL, False)
        self.assertIs(topstep_trade.REEL, False)

    def test_statut_sys_utilise_la_fraicheur_tableau_en_mode_canonique(self):
        with (
            mock.patch.dict(os.environ, {"ALIGN_TABLEAU_CANONICAL_ONLY": "1"}),
            mock.patch.object(ab, "CHAINE", {"lu": {"BTC": 1000.0}, "valide": {"BTC": 1000.0}}),
        ):
            message = ab.statut_sys({}, {"market": "BTC", "tv_indicator_mtf": {"available": False}}, now=1030.0)
            self.assertIn("TABLEAU✅", message)
            self.assertNotIn("TV❌", message)
            perime = ab.statut_sys({}, {"market": "BTC", "tv_indicator_mtf": {"available": False}}, now=1061.0)
            self.assertIn("TABLEAU❌", perime)
        with mock.patch.dict(os.environ, {"ALIGN_TABLEAU_CANONICAL_ONLY": "0"}):
            historique = ab.statut_sys({}, {"market": "BTC", "tv_indicator_mtf": {"available": False}}, now=1030.0)
            self.assertIn("TV❌", historique)

    def test_bridge_repondant_avec_payload_invalide_ne_devient_pas_vert(self):
        with (
            mock.patch.dict(os.environ, {"ALIGN_TABLEAU_CANONICAL_ONLY": "1"}),
            mock.patch.object(ab, "CHAINE", {"lu": {"BTC": 1000.0}, "valide": {}}),
        ):
            message = ab.statut_sys({}, {"market": "BTC"}, now=1030.0)
            self.assertIn("TABLEAU❌", message)
            self.assertNotIn("TABLEAU✅", message)

    def test_lire_tableau_distingue_reponse_valide_vide_et_payload_invalide(self):
        def lecture(payload):
            reponse = mock.MagicMock()
            reponse.__enter__.return_value.read.return_value = json.dumps(payload).encode("utf-8")
            chaine = {"lu": {}, "valide": {}, "recu": {}}
            with (
                mock.patch.object(ab, "ALIGN_TV_API_URL", "http://bridge"),
                mock.patch.object(ab, "ALIGN_TV_READ_TOKEN", "lecture-test"),
                mock.patch.object(ab, "CHAINE", chaine),
                mock.patch.object(ab.urllib.request, "urlopen", return_value=reponse),
            ):
                resultat = ab.lire_tableau("BTC")
            return resultat, chaine

        evenements, valide = lecture({"ok": True, "market": "BTC", "events": []})
        self.assertEqual(evenements, [])
        self.assertIn("BTC", valide["valide"])  # marché calme, réponse métier valide

        evenements, invalide = lecture({"ok": False, "market": "BTC", "events": []})
        self.assertEqual(evenements, [])
        self.assertIn("BTC", invalide["lu"])     # transport joignable
        self.assertNotIn("BTC", invalide["valide"])  # réponse métier invalide

        for payload in (
            {"ok": True, "market": "BTC", "events": {}},
            {"ok": True, "market": "BTC", "events": [{"marche": "GOLD"}]},
            {"ok": True, "market": "GOLD", "events": []},
        ):
            with self.subTest(payload=payload):
                evenements, invalide = lecture(payload)
                self.assertEqual(evenements, [])
                self.assertIn("BTC", invalide["lu"])
                self.assertNotIn("BTC", invalide["valide"])

    def test_agent_historique_ne_cree_aucun_nouveau_plan_apres_retrait_v25(self):
        """Le bridge MTF historique ne doit plus pouvoir ouvrir une nouvelle position."""
        with mock.patch.dict(os.environ, {"ALIGN_TABLEAU_CANONICAL_ONLY": "1"}), \
             mock.patch.object(ab, "plan_indicateur", side_effect=AssertionError("ancien plan consulte")):
            self.assertEqual(ab.agent("BTC", {"require_tv_bridge": True}, {}, ""), [])
        self.assertIn('ALIGN_TABLEAU_CANONICAL_ONLY: "1"', (ICI.parent / ".github" / "workflows" / "align-bot.yml").read_text(encoding="utf-8"))

    def test_alertes_de_zone_historiques_coupees_dans_le_worker_tableau(self):
        """Les zones MTF locales ne doivent pas concurrencer les événements de l'indicateur unique."""
        source = (ICI / "align_bot.py").read_text(encoding="utf-8")
        garde = 'if TOKEN and not mode_tableau_canonique():'
        self.assertIn(garde, source)
        bloc = source.split(garde, 1)[1].split("\n        f_ = minutes_avant_fermeture_gold()", 1)[0]
        self.assertIn("prevenir_zone(etat, nom_marche, r)", bloc)
        self.assertIn("prevenir_signal_zone(etat, nom_marche, r)", bloc)

    def test_file_abonnes_plan_garde_le_delai_de_3_minutes_depuis_la_bougie(self):
        maintenant_ms = 1_798_590_000_000
        bar_ms = maintenant_ms - 170_000
        payload = {
            "source": "ALIGN_TABLEAU", "event": "PLAN", "tickerid": "FOREXCOM:XAUUSD",
            "interval": "1", "moteur": src.version_attendue(), "bar_time": str(bar_ms),
            "sens": "LONG", "entry": 3580.0, "sl": 3570.0,
            "tp1": 3590.0, "tp2": 3600.0, "tp3": 3610.0,
        }
        evt, erreur = src.normaliser(payload, maintenant_ms)
        self.assertIsNone(erreur)
        etat = {}
        with mock.patch.object(ab, "abonnes_tableau", return_value=["123"]), \
             mock.patch.object(ab, "chaine_vip", return_value="999"):
            ab.mettre_en_file_abonnes(etat, evt, maintenant_ms / 1000)
        file = etat["tableau_abonnes"]
        self.assertEqual(len(file), 1)
        self.assertEqual(file[0]["fin"], (bar_ms + src.MAX_AGE_PLAN_MS) / 1000)
        self.assertLess(file[0]["fin"], maintenant_ms / 1000 + 20)

    def test_file_abonnes_refuse_plan_source_perime_absent_ou_futur(self):
        maintenant_ms = 1_798_590_000_000
        cas = (
            ("absent", None),
            ("perime", maintenant_ms - src.MAX_AGE_PLAN_MS - 1),
            ("futur", maintenant_ms + src.MAX_FUTURE_BAR_SKEW_MS + 1),
        )
        for nom, bar_ms in cas:
            with self.subTest(cas=nom):
                evt = {"marche": "GOLD", "evenement": "PLAN", "recu_ms": maintenant_ms}
                if bar_ms is not None:
                    evt["bar_time_ms"] = bar_ms
                etat = {}
                with mock.patch.object(ab, "abonnes_tableau", return_value=["123"]), \
                     mock.patch.object(ab, "chaine_vip", return_value="999"):
                    ab.mettre_en_file_abonnes(etat, evt, maintenant_ms / 1000)
                self.assertEqual(etat.get("tableau_abonnes", []), [])

    def test_mode_tableau_ne_consomme_pas_les_anciennes_positions_avec_le_prix_local(self):
        """Les anciennes mémoires restent intactes, mais leurs calculs et notifications sont neutralisés."""
        with mock.patch.dict(os.environ, {"ALIGN_TABLEAU_CANONICAL_ONLY": "1"}):
            self.assertTrue(ab.mode_tableau_canonique())
            self.assertEqual(ab.agent("BTC", {"require_tv_bridge": True}, {"trade": {"d": 1}}, ""), [])
        with mock.patch.dict(os.environ, {"ALIGN_TABLEAU_CANONICAL_ONLY": "0"}):
            self.assertFalse(ab.mode_tableau_canonique())
        source = (ICI / "align_bot.py").read_text(encoding="utf-8")
        self.assertIn('nouveaux = [] if tableau_canonique else', source)
        self.assertIn('if TOKEN and not tableau_canonique:', source)
        self.assertIn('if TOKEN and not tableau_canonique and cle.get("trade")', source)
        self.assertIn('coach(etat, nom_marche, r, cle)', source)
        self.assertIn('live_pnl(etat, nom_marche, cle, r)', source)
        for nom in ("_maj_chronos_verrouille", "synchroniser_veille_auto",
                    "_demarrer_scanner_scalp_test", "_demarrer_scanner_scalp_auto"):
            bloc = source.split("def " + nom + "(", 1)[1].split("\n\ndef ", 1)[0]
            self.assertIn("if mode_tableau_canonique():", bloc, nom)
        self.assertIn("if not tableau_canonique:\n            synchroniser_veille_auto", source)
        self.assertIn("notifier_canal_marche(etat, nom_marche, r, cle)", source)
        # Les appels legacy sont sous le garde canonique ; TABLEAU continue dans sa boucle dédiée.
        tour = next(n for n in FONCTIONS if n.name == "un_tour")
        self.assertTrue(appelle(tour, "mode_tableau_canonique"))
        # Le polling TABLEAU est exécuté dans le worker périodique distinct, pas dans un_tour().
        self.assertIn("diffuser_tableau(etat)", source)
        self.assertIn('if est_plan and position and raison != "doublon":', source)
        self.assertIn('align_agenda.marquer(positions, evt, "refusee")', source)
        live = source.split("def construire_live(", 1)[1].split("\n\ndef ", 1)[0]
        self.assertIn('position.get("annoncee") is True', live)
        self.assertIn("align_tableau_source.PLAN_EFFACE", live)
        for nom in ("carte_marche", "phrases_tableau_live"):
            bloc = source.split("def " + nom + "(", 1)[1].split("\n\ndef ", 1)[0]
            self.assertIn('pos.get("annoncee") is True', bloc, nom)

    def test_plan_de_version_perimee_refuse_et_alerte_proprietaire_une_seule_fois(self):
        # Versions historiques lisibles : suivi historique possible, nouveau PLAN toujours bloqué.
        for version in ("M1-20261228-64", "M1-20261228-65"):
            with self.subTest(version=version):
                now = time.time()
                payload = {
                    "source": "ALIGN_TABLEAU", "event": "PLAN", "tickerid": "BINANCE:BTCUSDT",
                    "interval": "1", "moteur": version, "bar_time": str(int(now * 1000)),
                    "sens": "LONG", "entry": 49000.0, "sl": 48900.0, "tp1": 49200.0,
                    "texte": "ENTRY READY",
                }
                evt, erreur = src.normaliser(payload, int(now * 1000))
                self.assertIsNone(erreur)
                etat, envoyes = {"proprio": ["1"]}, []
                with (
                    mock.patch.object(ab, "_telegram_envoyer_tableau", side_effect=lambda *a, **k: envoyes.append(a) or {"ok": True}),
                    mock.patch("builtins.print") as journal,
                ):
                    nombre = ab.diffuser_tableau(etat, now=now, lecteur=lambda m: [evt] if m == "BTC" else [])
                    nouveau = ab.diffuser_tableau(etat, now=now + 1, lecteur=lambda m: [evt] if m == "BTC" else [])
                self.assertEqual((nombre, nouveau), (0, 0))
                self.assertEqual(len(envoyes), 1)
                self.assertIn("VERSION D'INDICATEUR OBSOLÈTE BLOQUÉE", envoyes[0][2])
                self.assertIn(version, envoyes[0][2])
                self.assertIn(src.version_attendue(), envoyes[0][2])
                self.assertEqual(journal.call_count, 1)
                self.assertNotIn("pos", (etat.get("agenda_positions") or {}).get("BTC", {}))

    def test_notification_version_perimee_est_retentee_apres_echec_telegram(self):
        now = time.time()
        payload = {
            "source": "ALIGN_TABLEAU", "event": "PLAN", "tickerid": "BINANCE:BTCUSDT",
            "interval": "1", "moteur": "M1-20261228-65", "bar_time": str(int(now * 1000)),
            "sens": "LONG", "entry": 49000.0, "sl": 48900.0, "tp1": 49200.0,
            "texte": "ENTRY READY",
        }
        evt, erreur = src.normaliser(payload, int(now * 1000))
        self.assertIsNone(erreur)
        # Simulation d'un événement que le worker précédent avait déjà marqué « vu ».
        etat = {"proprio": ["1", "2"], "tableau_source": {"BTC": {"vus": [evt["id"]]}}}
        tentatives = []

        def envoyer(*args, **kwargs):
            tentatives.append(args)
            if len(tentatives) == 1:
                return {"ok": True}
            return {"ok": False} if len(tentatives) == 2 else {"ok": True}

        with mock.patch.object(ab, "_telegram_envoyer_tableau", side_effect=envoyer):
            ab.diffuser_tableau(etat, now=now, lecteur=lambda m: [evt] if m == "BTC" else [])
            mem = etat["tableau_source"]["BTC"]
            self.assertEqual(mem["notifications_perimees"].get(evt["id"]), ["1"])
            self.assertNotIn("pos", (etat.get("agenda_positions") or {}).get("BTC", {}))
            ab.diffuser_tableau(etat, now=now + 1, lecteur=lambda m: [evt] if m == "BTC" else [])
            ab.diffuser_tableau(etat, now=now + 2, lecteur=lambda m: [evt] if m == "BTC" else [])

        self.assertEqual([args[1] for args in tentatives], ["1", "2", "2"])
        self.assertEqual(etat["tableau_source"]["BTC"]["notifications_perimees"][evt["id"]], ["1", "2"])
        self.assertIn(evt["id"], etat["tableau_source"]["BTC"]["vus"])
        self.assertNotIn("pos", (etat.get("agenda_positions") or {}).get("BTC", {}))

    def test_relais_canonique_ne_transmet_que_tableau(self):
        self.assertFalse(feeder.legacy_relays_enabled({"ALIGN_TABLEAU_CANONICAL_ONLY": "1"}))
        self.assertTrue(feeder.legacy_relays_enabled({"ALIGN_TABLEAU_CANONICAL_ONLY": "0"}))
        workflow = (ICI.parent / ".github" / "workflows" / "align-bot.yml").read_text(encoding="utf-8")
        self.assertIn("ALIGN_TABLEAU_CANONICAL_ONLY=1", workflow)
        healthcheck = (ICI.parent / ".github" / "workflows" / "align-fast-healthcheck.yml").read_text(encoding="utf-8")
        self.assertIn("ALIGN_TABLEAU_CANONICAL_ONLY=1", healthcheck)
        relay = (ICI / "align_tv_mailbox_feeder.py").read_text(encoding="utf-8")
        self.assertIn("relay_micropulse_once(fetch_tableau, ingest)", relay)
        self.assertIn('results = {"disabled": "canonical_tableau_only"}', relay)

    def test_analyse_et_diagnostic_ne_consultent_pas_les_anciens_plans_en_mode_tableau(self):
        source = (ICI / "align_bot.py").read_text(encoding="utf-8")
        self.assertIn('if mode_tableau_canonique():', source)
        self.assertIn('if TOKEN and not mode_tableau_canonique():', source)
        self.assertIn('r["plan_tv"] = {"available": False, "reason": "SOURCE_UNIQUE_ALIGN_TABLEAU"}', source)
        diag = source.split("def texte_diag(cid=None):", 1)[1].split("\n\ndef ", 1)[0]
        self.assertIn("lire_tableau(marche)", diag)
        self.assertNotIn("fetch_tv_mtf", diag)
        fast = source.split("def _demarrer_detecteur_rapide():", 1)[1].split("\n\ndef ", 1)[0]
        self.assertIn("if mode_tableau_canonique():", fast)
        self.assertIn("FAST_LAYER_STOP.set()", fast)
        agent = source.split("def agent(", 1)[1].split("\n\ndef ", 1)[0]
        self.assertIn("if mode_tableau_canonique():", agent)
        self.assertIn("return []", agent)
        auto_scan = source.split("def _demarrer_scanner_scalp_auto(etat):", 1)[1].split("\n\ndef ", 1)[0]
        self.assertIn("if mode_tableau_canonique():", auto_scan)
        self.assertIn("SCALP_AUTO_STOP.set()", auto_scan)
        test_scan = source.split("def _demarrer_scanner_scalp_test(etat):", 1)[1].split("\n\ndef ", 1)[0]
        self.assertIn("if mode_tableau_canonique():", test_scan)
        self.assertIn("SCALP_TEST_STOP.set()", test_scan)

    def test_toutes_les_alertes_et_les_deux_ponts_exigent_m1(self):
        for garde in (
            'if (estOr or estBtc or estDollar) and bonneUT and barstate.isconfirmed',
            'if voirInfos and bonneUT and (estOr or estBtc)',
            'if bonneUT and planAffiche and not bipPlan',
            'if bonneUT and not nouveau and prepareNeuf',
            'if bonneUT and pTouchee',
            'if bonneUT and pCassee != 0',
            'if bonneUT and not nouveau and retNouveau',
            'if bonneUT and finPos != ""',
            'if bonneUT and sensBip != 0',
        ):
            self.assertIn(garde, PINE)
        self.assertIn('String(payload.interval ?? "").trim() !== "1"', WORKER)
        self.assertIn('canonicalSource: TABLEAU_SOURCE', WORKER)
        deploy = (ICI.parent / ".github" / "workflows" / "align-mailbox-secrets.yml").read_text(encoding="utf-8")
        self.assertIn('sante.get("canonicalSource") == "ALIGN_TABLEAU"', deploy)
        source = (ICI / "align_tableau_source.py").read_text(encoding="utf-8")
        self.assertIn('str(payload.get("interval") or "").strip() != "1"', source)

    def test_marqueur_ob_transmis_et_controle_sans_casser_le_minimum_non_ob(self):
        payload = {
            "source": "ALIGN_TABLEAU", "event": "PLAN", "tickerid": "FOREXCOM:XAUUSD", "interval": "1",
            "bar_time": "1798563600000", "moteur": "M1-20261229-68", "sens": "SHORT",
            "entry": 3600.0, "sl": 3600.5, "tp1": 3599.0, "atr15": 1.0, "ob": True,
        }
        evt, erreur = src.normaliser(payload, int(time.time() * 1000))
        self.assertIsNone(erreur)
        self.assertIs(evt["ob"], True)
        refus, _ = src.controler(evt, attendue="M1-20261229-68")
        self.assertNotIn("stop OB hors gabarit (0,10 à 0,75 ATR15)", refus)
        evt["ob"] = False
        refus_non_ob, _ = src.controler(evt, attendue="M1-20261229-68")
        self.assertIn("stop trop serré", refus_non_ob)
        evt["ob"] = True
        evt["sl"] = 3600.8
        refus_large, _ = src.controler(evt, attendue="M1-20261229-68")
        self.assertIn("stop OB hors gabarit (0,10 à 0,75 ATR15)", refus_large)

    def test_version_non_compatible_ne_peut_pas_creer_un_plan(self):
        evt = {"evenement": "PLAN", "marche": "BTC", "moteur": "M1-20261228-65"}
        refus, avis = src.controler(evt, attendue="M1-20261229-68")
        self.assertIn("version moteur périmée", refus)
        self.assertTrue(avis)
        evt_ancien_lisible = {"evenement": "PLAN", "marche": "BTC", "moteur": "M1-20261227-21"}
        refus_ancien, _ = src.controler(evt_ancien_lisible, attendue="M1-20261229-68")
        self.assertIn("version moteur périmée", refus_ancien)
        # v66 était la version de production avant cette PR : ses sorties/TP doivent encore
        # terminer les positions déjà ouvertes, mais ses nouveaux plans restent refusés.
        self.assertIn("M1-20261229-66", src.VERSIONS_LISIBLES)
        evt_production = {"evenement": "PLAN", "marche": "BTC", "moteur": "M1-20261229-66"}
        refus_production, _ = src.controler(evt_production, attendue="M1-20261229-68")
        self.assertIn("version moteur périmée", refus_production)

    def test_transition_v68_vers_v69_garde_le_suivi_sans_reautoriser_les_anciens_plans(self):
        ancienne, nouvelle = "M1-20261229-68", "M1-20261230-69"
        self.assertIn(ancienne, src.VERSIONS_LISIBLES)
        self.assertIn(nouvelle, src.VERSIONS_LISIBLES)

        # Une entrée/pre-alerte produite par v68 ne peut jamais être créée avec v69 actif.
        ancien_plan = {"evenement": "PLAN", "marche": "GOLD", "sens": "LONG", "moteur": ancienne}
        refus, _ = src.controler(ancien_plan, attendue=nouvelle)
        self.assertIn("version moteur périmée", refus)

        # En revanche les événements de suivi d'une position déjà ouverte ne sont pas rejetés
        # par le verrou de version ; ils exigent toujours une position réellement identifiée.
        tp = {"id": "GOLD|TP1|1798563600000", "marche": "GOLD", "evenement": "TP1",
              "moteur": ancienne, "sens": "LONG", "tp1": 3600.0, "recu_ms": 100_000}
        self.assertEqual(src.controler(tp, attendue=nouvelle), ([], []))
        self.assertEqual(src.decider({}, tp, 100_000), (False, "suivi_sans_position"))
        self.assertEqual(src.decider({}, tp, 100_000, position={"annoncee": True}), (True, "ok"))

    def test_aucun_deuxieme_commentateur_dans_les_canaux(self):
        """26/12, 13 h 57 : « PRESSION HAUSSIÈRE » publiée à côté d'ALIGN TABLEAU, bilans 15 min à prix externe."""
        self.assertIs(ab.COMMENTAIRE_CANAL_ACTIF, False)
        with mock.patch.object(ab, "_envoi_sur", side_effect=AssertionError("message publié")):
            r = ab._telegram_envoyer_commentaire_canal({"canaux_marche": {"BTC": "-1"}}, "BTC", "-1", "BILAN 15 MIN")
        self.assertFalse(r["ok"])
        self.assertEqual({f.name for f in FONCTIONS if appelle(f, "_telegram_envoyer_commentaire_canal")}, {"notifier_canal_marche", "ecran_vers_telegram"})

    def test_verrou_de_sortie_aucun_texte_de_l_ancienne_version(self):
        """Spontané : rien ne part. Demandé en privé : remplacé par l'état d'ALIGN TABLEAU, sans autre prix ni autre sens."""
        self.assertIs(ab.LECTURE_ANCIENNE_ACTIVE, False)
        partis = []
        ancien = "🎯 BTC LONG dominant 6/11 — attendre Pine v25\nPrix local M1 : 49365,93"
        etat = {"agenda_positions": {"BTC": {"pos": {"sens": "LONG", "entry": 49000.0, "sl": 48900.0, "stop": 48950.0, "tp": 1, "tp1": 49100.0, "tp2": 49200.0, "tp3": None, "annoncee": True}}}}
        with mock.patch.object(ab, "_telegram_sortant_autorise", return_value=True), mock.patch.object(ab, "DERNIER_ETAT", etat), \
             mock.patch.object(ab, "http_json", side_effect=lambda url, corps=None, **k: partis.append(corps) or {"ok": True, "result": {}}):
            self.assertFalse(ab.telegram("sendMessage", chat_id="-1", text=ancien)["ok"])
            self.assertEqual(partis, [])
            with mock.patch.object(ab.TELEGRAM_PULL_CONTEXT, "private", True, create=True):
                self.assertTrue(ab.telegram("sendMessage", chat_id="5", text=ancien)["ok"])
        from urllib.parse import parse_qs
        texte = re.sub(r"<[^>]+>", "", parse_qs(partis[0].decode())["text"][0])
        for absent in ("Pine", "49365", "dominant", "GOLD"):
            self.assertNotIn(absent, texte)
        for present in ("ALIGN TABLEAU", "49000", "48950", "49200"):
            self.assertIn(present, texte)

    def test_carte_d_un_marche_datee_et_sans_calcul(self):
        etat, t = {}, 1_798_287_240_000
        for ev, x in (("ZONE_APPROCHEE", {"sens": "SHORT", "zone_low": 49300.0, "zone_high": 49400.0}),
                      ("REFUS", {"sens": "LONG", "texte": "⛔ PAS D'ENTREE — BTCUSD  ACHAT refuse : la 4 h est contre"}),
                      ("TENDANCE", {"sens": "SHORT", "texte": "LA 4 H\nGrosses unites : 4h BAISSE, 1h neutre, jour neutre, semaine BAISSE"})):
            ab.noter_contexte(etat, src.normaliser(dict({"source": "ALIGN_TABLEAU", "event": ev, "tickerid": "CRYPTO:BTCUSD", "bar_time": str(t)}, **x), t)[0])
        with mock.patch.object(ab, "prix_actuel", side_effect=AssertionError("autre prix")), mock.patch.object(ab, "analyse_marche", side_effect=AssertionError("autre calcul")):
            carte = ab.carte_marche(etat, "BTC", now=t / 1000 + 60)
            vide = ab.carte_marche({}, "GOLD", now=t / 1000)
        for attendu in ("Aucune position", "49300 - 49400, 🟥 VENTE", "4h BAISSE", "la 4 h est contre", "13:14"):
            self.assertIn(attendu, carte)
        self.assertIn("Marché fermé", vide)
        self.assertIn("Aucun message du graphique", vide)

    def test_ecrans_normaux_jamais_pris_pour_l_ancienne_version(self):
        import align_textes
        textes = [v for k, v in vars(align_textes).items() if isinstance(v, str) and k.isupper()]
        for x in textes + [ab.align_stats.texte_bilan(ab.align_stats.nouveau(), time.time()), ab.texte_battement(time.time())]:
            self.assertIsNone(ab.texte_source_unique(x, {}), x[:80])

    def test_ancien_message_refuse_dans_la_boite_du_tableau(self):
        for source in ("ALIGN_MTF_PRO_V25", "MICROPULSE_SIMPLE", None):
            with self.subTest(source=source):
                self.assertEqual(src.TableauStore().ingest({"source": source, "event": "PLAN", "tickerid": "BITSTAMP:BTCUSD"})[0], 422)

    def test_le_dollar_est_absent_du_parcours_tableau(self):
        for f in FONCTIONS:
            if f.name in ("diffuser_tableau", "lire_tableau", "mettre_en_file_abonnes"):
                self.assertNotRegex(ast.unparse(f).lower(), r"dxy|dollar")
        self.assertNotRegex((ICI / "align_tableau_source.py").read_text(encoding="utf-8").lower(), r"\bdxy\b")


class Contrat(unittest.TestCase):
    def test_meme_liste_durable_des_deux_cotes(self):
        liste = re.search(r"TABLEAU_DURABLES = new Set\(\[(.*?)\]\)", WORKER, re.S).group(1)
        self.assertEqual(set(re.findall(r'"([A-Z0-9_]+)"', liste)), set(src.DURABLES))
        self.assertIn("TABLEAU_CONSERVATION_MS = 24 * 60 * 60 * 1000", WORKER)
        self.assertEqual(src.CONSERVATION_MS, 24 * 3600 * 1000)

    def test_seule_alerte_sans_json_impossible_dans_le_mode_utilise(self):
        """« RETOURNEMENT EN PREPARATION » : texte seul, réservé à l'ancien mode ; jamais émis avec « Nouveau (M1) »."""
        nues = [m.start() for m in re.finditer(r"(?m)^\s*alert\((?!f_bip)", PINE)]
        self.assertEqual(len(nues), 1)
        self.assertTrue(PINE[:nues[0]].rstrip().endswith("if bonneUT and not nouveau and prepareNeuf"))
        self.assertRegex(PINE, r'moteur\s*=\s*input\.string\("Nouveau \(M1\)"|moteur = "Nouveau \(M1\)"')

    def test_duree_annoncee_egale_duree_appliquee(self):
        self.assertIn("\"le prix n'est pas revenu en \" + str.tostring(dureePre) + \" min\"", PINE)
        self.assertNotIn("pas revenu en 15 min", PINE)


class Maillons(unittest.TestCase):
    """Un relais joignable ne prouve ni un webhook reçu, ni un message livré."""

    def test_chaque_maillon_separement(self):
        t = 1_798_286_400.0
        with tempfile.TemporaryDirectory() as d:
            chemin = os.path.join(d, "etat.json")
            chaine = {"lu": {"BTC": t - 20}, "recu": {}, "evt": {}, "livre": {}}
            with mock.patch.object(ab, "RELAIS_ETAT", chemin), mock.patch.object(ab, "CHAINE", chaine):
                self.assertIn("inconnu", ab._maillons("BTC", t)[0][0])
                pathlib.Path(chemin).write_text(json.dumps({"t": t, "relais": {"BTCUSD": "empty"}, "webhook": {}}))
                lignes, panne = ab._maillons("BTC", t)
                self.assertFalse(panne)
                self.assertEqual([x.rsplit(": ", 1)[1] for x in lignes], ["✅", "jamais", "a l'instant", "jamais", "jamais"])
                pathlib.Path(chemin).write_text(json.dumps({"t": t, "relais": {"BTCUSD": "mailbox_http_503"}, "webhook": {"BTCUSD": (t - 600) * 1000}}))
                lignes, panne = ab._maillons("BTC", t)
                self.assertTrue(panne)
                self.assertIn("il y a 10 min", lignes[1])


class PreflightRelaisTableau(unittest.TestCase):
    def test_deux_marches_ok_ou_vide_sont_sains(self):
        etat = {"t": 1000, "relais": {"BTCUSD": "ok", "XAUUSD": "empty"}, "webhook": {}}
        self.assertEqual(feeder.verifier_etat_relais_tableau(etat, now=1005), (True, "ok"))

    def test_deux_marches_vides_sont_un_etat_sain(self):
        etat = {"t": 1000, "relais": {"BTCUSD": "empty", "XAUUSD": "empty"}}
        self.assertEqual(feeder.verifier_etat_relais_tableau(etat, now=1005), (True, "ok"))

    def test_erreur_authentification_worker_bloque_le_demarrage(self):
        etat = {"t": 1000, "relais": {"BTCUSD": "ok", "XAUUSD": "mailbox_http_401"}}
        sain, raison = feeder.verifier_etat_relais_tableau(etat, now=1005)
        self.assertFalse(sain)
        self.assertIn("XAUUSD:mailbox_http_401", raison)

    def test_marche_absent_bloque_le_demarrage(self):
        etat = {"t": 1000, "relais": {"BTCUSD": "ok"}}
        sain, raison = feeder.verifier_etat_relais_tableau(etat, now=1005)
        self.assertFalse(sain)
        self.assertIn("XAUUSD", raison)

    def test_etat_perime_ou_horodate_dans_le_futur_est_refuse(self):
        sain, raison = feeder.verifier_etat_relais_tableau(
            {"t": 960, "relais": {"BTCUSD": "ok", "XAUUSD": "empty"}}, now=1000, max_age_s=30)
        self.assertFalse(sain); self.assertEqual(raison, "etat_relais_perime")
        sain, raison = feeder.verifier_etat_relais_tableau(
            {"t": 1010, "relais": {"BTCUSD": "ok", "XAUUSD": "empty"}}, now=1000)
        self.assertFalse(sain); self.assertEqual(raison, "horodatage_futur")
        for valeur in ("NaN", "inf", "-inf", True):
            with self.subTest(valeur=valeur):
                sain, raison = feeder.verifier_etat_relais_tableau(
                    {"t": valeur, "relais": {"BTCUSD": "ok", "XAUUSD": "empty"}}, now=1000)
                self.assertFalse(sain)
                self.assertIn("horodatage", raison)

    def test_workflow_ne_lance_pas_le_worker_sans_preflight_du_relais(self):
        workflow = (ICI.parent / ".github" / "workflows" / "align-bot.yml").read_text(encoding="utf-8")
        etape = workflow.split("- name: Démarrer le bridge local + relais de la boîte aux lettres TradingView", 1)[1]
        etape = etape.split("\n      - name:", 1)[0]
        self.assertIn("verifier_etat_relais_tableau", etape)
        self.assertIn("align_relais_etat.json", etape)
        self.assertIn("kill -0", etape)
        self.assertIn("ps -o stat= -p", etape)
        self.assertIn("FEEDER_STAT", etape)
        self.assertIn("exit 1", etape)
        self.assertIn("BTCUSD", etape)
        self.assertIn("XAUUSD", etape)


if __name__ == "__main__":
    unittest.main()
