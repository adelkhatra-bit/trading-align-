"""Pré-alerte utile, anti-demi-tour, suivi sans entrée et référence de scénario.

Chaque message passe par la VRAIE réception (`normaliser`), jamais par un évènement fabriqué :
une première version de ce fichier la contournait et validait un champ que le Worker supprime.
"""
import json
import pathlib
import shutil
import subprocess
import unittest
from unittest import mock

import align_bot as ab
import align_tableau_source as src

RACINE = pathlib.Path(__file__).resolve().parent.parent
PINE = (RACINE / "align-bot" / "pine" / "ALIGN_TABLEAU.pine").read_text(encoding="utf-8")
T = 1_798_280_000_000
REF = "BTC-261226-1205"
TEXTE = ("🔭 ZONE APPROCHEE — VENTE (short) — BTCUSD · Le prix se dirige vers la RESISTANCE  (15 rebonds) · "
         "TradingView  49329.65 - 49473.57 · Distance  240.38  —  la-bas, une VENTE (short) deviendrait possible · "
         " · PREVU · Entree  49400.11   (au contact de la zone) · PREVU · Stop    49599.22")


def brut(event="ZONE_APPROCHEE", bar=1, **x):
    base = {"source": "ALIGN_TABLEAU", "event": event, "tickerid": "BITSTAMP:BTCUSD", "interval": "1",
            "bar_time": str(bar), "sens": "SHORT", "atr15": 150.0, "moteur": src.version_attendue(), "texte": TEXTE}
    if event == "ZONE_APPROCHEE":
        base.update(zone_low=49329.65, zone_high=49473.57)
    if event not in ("ZONE_APPROCHEE", "PREPARATION", "TENDANCE"):
        base.update(position="1798280000000")
    if event == "PLAN":
        base.update(entry=49400.0, sl=49700.0, tp1=48900.0, tp2=48400.0, tp3=47900.0, texte="")
    base.update(x)
    return base


def recu(minute=0, **x):
    evt, erreur = src.normaliser(brut(**x), T + minute * 60_000)
    assert erreur is None, erreur
    return evt


def message(**x):
    return "\n".join(src.lignes_message(recu(**x)))


class Message(unittest.TestCase):
    def test_contenu_utile(self):
        m = message()
        for attendu in ("VENTE (short) — indicatif", "Zone : 49329.65 - 49473.57", "Distance : 240.38",
                        "zone : 15", "Attends le message d'entrée."):
            self.assertIn(attendu, m)

    def test_aucun_niveau_prevu(self):
        for interdit in ("49400.11", "49599.22", "PREVU", "ENTRY READY"):
            self.assertNotIn(interdit, message())

    def test_marche_indecis_arrive_au_lieu_de_disparaitre(self):
        """Régression de la PR #1660 : NEUTRE était refusé avec « sens_inconnu »."""
        for sens in ("NEUTRE", None):
            m = message(sens=sens)
            self.assertIn("pas encore établi", m)
            self.assertNotIn("ACHAT", m)
            self.assertNotIn("VENTE", m)

    def test_sens_toujours_obligatoire_ailleurs(self):
        for ev in ("PLAN", "TP1", "STOP_DEPLACE", "PREPARATION"):
            self.assertEqual(src.normaliser(brut(event=ev, sens="NEUTRE"), T), (None, "sens_inconnu"))

    def test_version_anglaise_sans_francais(self):
        en = src.en_anglais(message(scenario=REF))
        for fr in ("Sens", "Rebonds", "Réf", "indicatif"):
            self.assertNotIn(fr, en)


class Espacement(unittest.TestCase):
    def rejouer(self, suite):
        memoire, partis = {}, []
        for i, (minute, sens, bas) in enumerate(suite):
            e = recu(minute, bar=i + 1, sens=sens, zone_low=bas, zone_high=bas + 140)
            ok, raison = src.decider(memoire, e, e["recu_ms"])
            if ok:
                src.valider_envoi(memoire, e, e["recu_ms"])
            partis.append("ok" if ok else raison)
        return partis

    def test_dix_minutes_et_demi_tour(self):
        self.assertEqual(self.rejouer([(0, "SHORT", 49000), (5, "SHORT", 50000), (15, "LONG", 48000), (16, "SHORT", 51000), (47, "LONG", 47000)]),
                         ["ok", "pre_alerte_trop_rapprochee", "demi_tour_trop_rapproche", "ok", "ok"])

    def test_un_message_ecarte_ne_repart_pas_en_retard(self):
        memoire = {}
        a, b = recu(0, bar=1), recu(5, bar=2, zone_low=50000.0, zone_high=50140.0)
        src.valider_envoi(memoire, a, a["recu_ms"])
        self.assertFalse(src.decider(memoire, b, b["recu_ms"] + 9 * 60_000)[0])

    def test_deux_zones_voisines_ne_sont_pas_confondues(self):
        """Vraies zones du 25 décembre : 49385-49530 et 49522-49646 se touchent à peine."""
        vu = [["BTC", 49385.34, 49530.69, T]]
        self.assertFalse(src.meme_zone(("BTC", 49522.18, 49646.85), vu, T))
        self.assertTrue(src.meme_zone(("BTC", 49400.0, 49540.0), vu, T))

    def test_une_zone_redevient_annoncable_apres_quatre_heures(self):
        vu = [["BTC", 49385.34, 49530.69, T]]
        self.assertTrue(src.meme_zone(("BTC", 49385.34, 49530.69), vu, T + 3 * 3_600_000))
        self.assertFalse(src.meme_zone(("BTC", 49385.34, 49530.69), vu, T + 4 * 3_600_000))

    def test_une_entree_n_est_jamais_retardee(self):
        memoire = {}
        a = recu(0)
        src.valider_envoi(memoire, a, a["recu_ms"])
        p = recu(1, event="PLAN", bar=2)
        self.assertEqual(src.decider(memoire, p, p["recu_ms"]), (True, "ok"))


class SuiviDePosition(unittest.TestCase):
    """Le suivi vient de la position RÉELLE, jamais de l'historique des messages envoyés."""
    SUIVI = [("TP1", {"tp1": 48900.0}), ("STOP_DEPLACE", {"stop_suiveur": 49300.0}), ("RETOURNEMENT", {}), ("PLAN_EFFACE", {})]

    def setUp(self):
        self.etat, self.envois, self.panne = {"proprio": ["1"]}, [], False

    def _telegram(self, etat, cid, texte, marche):
        if self.panne:
            return {"ok": False}
        self.envois.append(texte)
        return {"ok": True}

    def passer(self, e, delai_s=1):
        with mock.patch.object(ab, "TABLEAU_TELEGRAM_ACTIF", True), \
             mock.patch.object(ab, "abonnes_tableau", return_value=[]), \
             mock.patch.object(ab, "prix_actuel", side_effect=AssertionError("prix externe interdit dans le suivi TABLEAU")), \
             mock.patch.object(ab, "_telegram_envoyer_tableau", side_effect=self._telegram):
            ab.diffuser_tableau(self.etat, now=e["recu_ms"] / 1000 + delai_s, lecteur=lambda m: [dict(e)] if m == "BTC" else [])

    def test_orphelins_silencieux(self):
        for i, (ev, x) in enumerate(self.SUIVI):
            self.passer(recu(i, event=ev, bar=i + 1, **x))
        self.assertEqual(self.envois, [])

    def test_parcours_complet_une_seule_reference(self):
        for e in (recu(0, bar=1, scenario=REF), recu(12, bar=2, event="PREPARATION", scenario=REF), recu(14, bar=3, event="PLAN", scenario=REF),
                  recu(20, bar=4, event="STOP_DEPLACE", stop_suiveur=49500.0, scenario=REF), recu(40, bar=5, event="TP1", tp1=48900.0, scenario=REF),
                  recu(60, bar=6, event="PLAN_EFFACE", scenario=REF)):
            self.passer(e)
        self.assertEqual(len(self.envois), 6)
        self.assertTrue(all(f"Réf. {REF}" in t for t in self.envois), self.envois)

    def test_entree_non_livree_la_position_reste_suivie(self):
        self.panne = True
        plan = recu(0, bar=1, event="PLAN")
        self.passer(plan)
        self.assertIsNotNone(self.etat["agenda_positions"]["BTC"]["pos"])
        self.panne = False
        self.passer(recu(10, bar=2, event="TP1", tp1=48900.0))
        self.passer(recu(20, bar=3, event="PLAN_EFFACE"))
        self.assertIn("Entrée non reçue", self.envois[0])
        self.assertIn("49400", self.envois[0])
        self.assertIn("49700", self.envois[0])
        self.assertNotIn("Entrée non reçue", self.envois[1])
        self.assertEqual(len(self.envois), 2)

    def test_entree_retentee_des_que_telegram_revient(self):
        plan = recu(0, bar=1, event="PLAN")
        self.panne = True
        self.passer(plan)
        self.panne = False
        self.passer(plan, delai_s=30)
        self.assertEqual(len(self.envois), 1)
        self.assertIn("ENTRY READY", self.envois[0])

    def test_sortie_retentee_alors_que_la_position_est_deja_fermee(self):
        self.passer(recu(0, bar=1, event="PLAN"))
        sortie = recu(10, bar=2, event="PLAN_EFFACE")
        self.panne = True
        self.passer(sortie)
        self.panne = False
        self.passer(sortie, delai_s=30)
        self.passer(sortie, delai_s=60)
        self.assertEqual(len(self.envois), 2)

    def test_redemarrage_entre_l_entree_et_sa_livraison(self):
        plan = recu(0, bar=1, event="PLAN")
        self.panne = True
        self.passer(plan)
        self.etat = json.loads(json.dumps(self.etat))        # sauvegarde puis relecture de la mémoire
        self.panne = False
        self.passer(plan, delai_s=30)
        self.passer(recu(10, bar=2, event="TP1", tp1=48900.0))
        self.assertEqual(len(self.envois), 2)
        self.assertNotIn("Entrée non reçue", self.envois[1])

    def test_signal_refuse_jamais_suivi(self):
        with mock.patch.object(src, "controler", return_value=(["contre la tendance du jour"], [])):
            self.passer(recu(0, bar=1, event="PLAN"))
        self.passer(recu(10, bar=2, event="TP1", tp1=48900.0))
        self.assertEqual(len(self.envois), 1)
        self.assertIn("SIGNAL REFUSÉ", self.envois[0])

    def test_progression_vient_du_graphique_seul(self):
        texte = "🎙 SUIVI DE POSITION — BTCUSD  VENTE  49100.00\n60 % du chemin vers TP 1  48900.00\nStop en place  49700.00"
        pro = dict(event="PROGRESSION", entry=49400.0, sl=49700.0, texte=texte)
        self.passer(recu(0, bar=1, **pro) | {"entry": None})      # aucune position connue : silence
        self.assertEqual(self.envois, [])
        self.passer(recu(5, bar=2, event="PLAN", scenario=REF))
        self.passer(recu(6, bar=3, **pro))
        self.assertIn("60 % du chemin vers TP 1", self.envois[-1])
        self.assertIn(REF, self.envois[-1])
        self.passer(recu(7, bar=4, **pro), delai_s=400)            # progression vieille de 6 min : on s'abstient
        self.assertEqual(len(self.envois), 2)

    def test_aucun_commentateur_a_prix_externe(self):
        import inspect
        self.assertFalse(hasattr(ab, "commenter_positions"))
        for f in (ab.diffuser_tableau, ab.align_agenda.contexte, ab.align_agenda.suivre, ab.align_agenda.alertes):
            for mot in ("prix_actuel(", "or_spot(", "auto_entree", "auto_trade", '["trade"]'):
                self.assertNotIn(mot, inspect.getsource(f))


class Reference(unittest.TestCase):
    def test_absente_ou_mal_formee_jamais_inventee(self):
        for ref in (None, "", "x", "BTC-1", REF + "<b>"):
            self.assertNotIn("scenario", recu(scenario=ref))
            self.assertNotIn("Réf.", message(scenario=ref))

    def test_tous_les_evenements_du_parcours_la_portent_dans_le_pine(self):
        self.assertIn('f_jbase("ZONE_APPROCHEE") + f_jscen(scenZone)', PINE)
        for ev in ("PLAN", "PLAN_EFFACE", "PREPARATION") + src.TP_ATTEINTS + ("STOP_DEPLACE", "RETOURNEMENT", "OBJECTIF_DEPLACE"):
            ref = "scenPlan" if ev in ("PLAN", "PREPARATION") else "scenSuivi"
            self.assertEqual(PINE.count(f'f_jbase("{ev}")'), PINE.count(f'f_jbase("{ev}") + f_jscen({ref})') + PINE.count(f'f_jbase("{ev}") + f_jscen(nRef)') + (PINE.count('f_jbase("PREPARATION") + f_jscen(scenZone)') if ev == "PREPARATION" else 0), ev)      # scenZone : zone cassee, meme reference que sa zone touchee
        self.assertIn("? scenZone : scenNeuf", PINE.split("SCENARIO SUIVI SANS ENTREE")[1])      # trait casse : la reference de sa pre-alerte

    def test_n_entre_dans_aucune_decision(self):
        """Les variables scen* ne servent qu'au bloc de référence, au JSON et à l'étiquette."""
        for ligne in PINE.splitlines():
            code = ligne.split("//")[0]
            if "scen" in code and any(v in code for v in ("pEnt :=", "vEnt :=", "vStop :=", "gOn =", "enPos =", "bool zoneApprochee")):
                self.fail(ligne)

    @unittest.skipUnless(shutil.which("node"), "node absent")
    def test_a_travers_le_vrai_worker(self):
        """Texte TradingView réel → code du Worker → réception du robot → message."""
        for sens, attendu in (("SHORT", "VENTE (short)"), ("NEUTRE", "pas encore établi")):
            corps = "texte lisible\n" + json.dumps(brut(scenario=REF, sens=sens, touches=15))
            js = ("import {lireMessage,nettoyerTableau} from './cloud/align-tv-mailbox/worker.js';"
                  "console.log(JSON.stringify(nettoyerTableau(lireMessage(process.argv[1]))))")
            sortie = subprocess.run(["node", "--input-type=module", "-e", js, corps], cwd=RACINE, capture_output=True, text=True, check=True).stdout
            evt, erreur = src.normaliser(json.loads(sortie), T)
            self.assertIsNone(erreur)
            m = "\n".join(src.lignes_message(evt))
            for x in (attendu, f"Réf. {REF}", "Distance : 240.38", "zone : 15", "49329.65 - 49473.57"):
                self.assertIn(x, m)


if __name__ == "__main__":
    unittest.main()
