"""Chaîne complète avec les VRAIS textes et contenus de la version 64 installée sur TradingView (relevés dans son code) :
relais Cloudflare (worker.js exécuté par node) -> relève -> pont local -> robot -> Telegram simulé. BTC et OR séparés, achat et vente.
Chaque évènement est posté deux fois. Aucun ordre, aucun prix extérieur : le robot lève une erreur s'il en demande un."""
import json
import re
import shutil
import time
import unittest
from unittest import mock
import urllib.error
import urllib.request

import align_tableau_source as src
import test_parcours_entree as banc

V64 = "M1-20261228-64"
T0 = 1_798_286_400_000
MARCHES = {"GOLD": dict(ticker="OANDA:XAUUSD", nom="XAUUSD", ref="OR", e=3580.78, pas=4.12, atr=3.9),
           "BTC": dict(ticker="BITSTAMP:BTCUSD", nom="BTCUSD", ref="BTC", e=50120.35, pas=171.08, atr=160.0)}


# Releves tels quels dans le journal d'alertes TradingView du 31/12/2026 (heure UTC). Production : les quatre refuses ou orphelins.
REELS = {
    "18:13 annulation": '{"source":"ALIGN_TABLEAU","moteur":"M1-20261228-64","event":"PREPARATION","tickerid":"FOREXCOM:XAUUSD","interval":"1","bar_time":"1798740720000","jour":-1,"h1":1,"atr15":8.18081,"scenario":"OR-261231-1911","sens":"SHORT","texte":"❌ ZONE CASSEE, VENTE ANNULEE — XAUUSD · Une bougie 1 min a ferme au-dessus de 3580.83  (TopStep 3592.94) · Prix  3581.08 · Prochaine zone de vente  3589.44 - 3598.61 · Information seulement, attends ENTRY READY."}',
    "15:56 annulation": '{"source":"ALIGN_TABLEAU","moteur":"M1-20261228-64","event":"PREPARATION","tickerid":"CRYPTO:BTCUSD","interval":"1","bar_time":"1798732500000","jour":0,"h1":0,"atr15":245.58042,"scenario":"BTC-261231-1641","sens":"LONG","texte":"❌ ZONE CASSEE, ACHAT ANNULE — BTCUSD · Une bougie 1 min a ferme sous 49741.89  (TopStep 49980) · Prix  49735.92 · Prochaine zone d\'achat  47243.12 - 48070.62 · Information seulement, attends ENTRY READY."}',
    "14:10 annulation": '{"source":"ALIGN_TABLEAU","moteur":"M1-20261228-64","event":"PREPARATION","tickerid":"FOREXCOM:XAUUSD","interval":"1","bar_time":"1798726140000","jour":-1,"h1":0,"atr15":6.85984,"scenario":"OR-261231-1448","sens":"SHORT","texte":"❌ ZONE CASSEE, VENTE ANNULEE — XAUUSD · Une bougie 1 min a ferme au-dessus de 3580.39  (TopStep 3591.47) · Prix  3583.41 · Prochaine zone de vente  3648.30 - 3676.95 · Information seulement, attends ENTRY READY."}',
    "13:45 sortie": '{"source":"ALIGN_TABLEAU","moteur":"M1-20261228-64","event":"PLAN_EFFACE","tickerid":"FOREXCOM:XAUUSD","interval":"1","bar_time":"1798724640000","jour":-1,"h1":0,"atr15":6.18864,"scenario":"OR-261231-0934","position":"1798706100000","sens":"SHORT","entry":3565.72,"texte":"🛑 STOP TOUCHE, SORS — XAUUSD  VENTE · Sortie  3565.03  (TopStep 3575.66) · Ecart avec l\'entree  +0.69 pts"}',
}


@unittest.skipUnless(shutil.which("node"), "node absent")
class ChaineV64(unittest.TestCase):
    setUp, demarrer_relais, demarrer_pont, attendre = (getattr(banc.ParcoursEntree, n) for n in ("setUp", "demarrer_relais", "demarrer_pont", "attendre"))
    lire, telegram = banc.ParcoursEntree.lire, banc.ParcoursEntree.telegram

    def plan(self, marche, sens, n=0):
        m, s = MARCHES[marche], 1 if sens == "LONG" else -1
        px = lambda k: round(m["e"] + s * k * m["pas"], 2)
        return dict(m, marche=marche, sens=sens, s=s, mot="ACHAT" if s == 1 else "VENTE", scen=f"{m['ref']}-261231-{1449 + n}", pos=str(T0 + n * 3_600_000),
                    entry=m["e"], sl=px(-1), tp1=px(1), tp2=px(2), tp3=px(3), bas=min(m["e"], px(-0.6)), haut=max(m["e"], px(-0.6)))

    def poster(self, p, event, minute, texte, moteur=V64, **x):
        """f_bip : texte lisible, « moteur ... », puis le JSON dont le texte a ses retours à la ligne remplacés par « · »."""
        corps = {"source": "ALIGN_TABLEAU", "moteur": moteur, "event": event, "tickerid": p["ticker"], "interval": "1",
                 "bar_time": str(int(p["pos"]) + minute * 60_000), "jour": p["s"], "h1": p["s"], "atr15": p["atr"], "scenario": p["scen"], **x,
                 "texte": texte.replace("\n", " · ")}
        donnees = f"{texte}\nmoteur {moteur}\n{json.dumps(corps, ensure_ascii=False)}".encode()
        for _ in range(2):      # TradingView peut rejouer un webhook
            req = urllib.request.Request(f"http://127.0.0.1:{self.p_relais}/ingest/tradingview", data=donnees, headers={"cf-connecting-ip": "52.89.214.238"})
            self.assertEqual(urllib.request.urlopen(req, timeout=5).status, 200)
        avant = len(self.envois)
        self.lire()
        self.lire()
        return self.envois[avant:]

    def un_seul(self, p, *a, **k):
        recus = self.poster(p, *a, **k)
        self.assertEqual(len(recus), 1, (a[0], recus))
        self.assertIn(f"Réf. {p['scen']}", recus[0])
        return recus[0]

    def zone(self, p, minute, touchee):
        t = (("👆 ZONE TOUCHEE — " if touchee else "🎯 ZONE PROCHE — ") + f"{p['mot']} ({p['sens'].lower()}) — {p['nom']}" + ("\nEtat  zone touchee" if touchee else "")
             + f"\nZone  {p['bas']} - {p['haut']}   (1 h)\nEntree visee  {p['entry']}   (bord de la zone)\nSL prevu  {p['sl']}\nTP 1 prevu  {p['tp1']}\nTP 2 prevu  {p['tp2']}"
             f"\nTP 3 prevu  {p['tp3']}\nDeclencheur  valide si cloture 1 min au-dessus de {p['entry']}, entree a la cloture de cette bougie\nPrix  {p['entry']}, a 0.00 de la zone"
             "\nUnites  4h hausse\nRSI  5 min 41, 15 min 45\nAvis  rien ne bloque\nCe n'est PAS une entree : attends ENTRY READY.")
        recu = self.un_seul(p, "ZONE_APPROCHEE", minute, t, sens=p["sens"], zone_low=p["bas"], zone_high=p["haut"])
        self.prix(recu, p, "entry", "sl", "tp1", "tp2", "tp3")
        self.assertNotIn("ENTRE TOUT DE SUITE", recu)

    def prix(self, recu, p, *cles):
        nombres = {float(x) for x in re.findall(r"\d+(?:\.\d+)?", recu)}
        for c in cles:
            self.assertIn(p[c], nombres, (c, recu))

    def preparation(self, p, minute):
        t = (f"👀 PRE-ALERTE — {p['nom']}  {p['mot']} ({p['sens'].lower()}), tout est d'accord\nEntree prevue  {p['entry']}\nStop prevu  {p['sl']}\nTP 1 prevu  {p['tp1']}"
             f"\nTP 2 prevu  {p['tp2']}\nTP 3 prevu  {p['tp3']}\nN'entre pas encore : attends que le prix revienne a l'entree. Le message ENTRE TOUT DE SUITE arrive.")
        self.prix(self.un_seul(p, "PREPARATION", minute, t, sens=p["sens"]), p, "entry", "sl", "tp1", "tp2", "tp3")

    def entree(self, p, minute=0, **k):
        t = (f"✅ ENTRY READY, ENTREE CONFIRMEE — {p['nom']}  {p['mot']} ({p['sens'].lower()})\n👉 ENTRE TOUT DE SUITE, le prix a touche l'entree annoncee\nEntree  {p['entry']}"
             f"\nStop  {p['sl']}\nTP 1  {p['tp1']}\nTP 2  {p['tp2']}\nTP 3  {p['tp3']}")
        return self.poster(p, "PLAN", minute, t, sens=p["sens"], position=p["pos"], entry=p["entry"], sl=p["sl"], tp1=p["tp1"], tp2=p["tp2"], tp3=p["tp3"],
                           zone_low=p["bas"], zone_high=p["haut"], top_entry=p["entry"], **k)

    def suivi(self, p, event, minute, texte, **x):
        return self.un_seul(p, event, minute, texte, sens=p["sens"], position=p["pos"], entry=p["entry"], sl=p["sl"], **x)

    def tp(self, p, k, minute):
        recu = self.suivi(p, f"TP{k}", minute, f"🎯 TP {k} ATTEINT — {p['nom']}  {p[f'tp{k}']}", **{f"tp{k}": p[f"tp{k}"]})
        self.prix(recu, p, f"tp{k}")

    def stop(self, p, niveau, minute):
        self.etat["tableau_source"][p["marche"]]["stop_ms"] = 0      # plus de 5 min se sont passées
        recu = self.suivi(p, "STOP_DEPLACE", minute, f"🟠 STOP SUIVEUR DEPLACE — {p['nom']}\nNouveau stop  {niveau}", stop_suiveur=niveau)
        self.assertIn(src._px(niveau), recu)

    def fin(self, p, minute, motif, prix):
        points = round((prix - p["entry"]) * p["s"], 2)
        return self.un_seul(p, "PLAN_EFFACE", minute, f"{'🏁' if 'TP' in motif else '🛑'} {motif}, SORS — {p['nom']}  {p['mot']}\nSortie  {prix}\nEcart avec l'entree  {points:+} pts",
                            sens=p["sens"], position=p["pos"], entry=p["entry"])

    def cas(self):
        """BTC et OR, achat et vente : relais, pont et mémoire du robot repartent à neuf à chaque cas."""
        for n, (marche, sens) in enumerate((m, x) for m in MARCHES for x in ("LONG", "SHORT")):
            self.setUp()
            self.abonnes = ["7"]
            yield self.plan(marche, sens, n)

    def ouvrir(self, p):
        self.zone(p, -3, False)
        self.zone(p, -2, True)
        self.preparation(p, -1)
        recus = self.entree(p)
        self.assertEqual(len(recus), 1, recus)
        self.assertIn("ENTRY READY", recus[0])
        self.assertNotIn("REFUS", recus[0])
        self.prix(recus[0], p, "entry", "sl", "tp1", "tp2", "tp3")

    def conclure(self, p, total):
        self.assertIsNone(self.etat["agenda_positions"][p["marche"]]["pos"])
        self.assertEqual(len(self.envois), total, self.envois)
        self.assertEqual(len(self.recus_abonnes), total, self.recus_abonnes)      # l'abonné reçoit la même suite, une fois chacun
        self.assertEqual({x["statut"] for x in self.etat["tableau_journal"].values()}, {"livre"})

    def test_prealerte_zone_entree_tp1_tp2_tp3(self):
        for p in self.cas():
            self.ouvrir(p)
            self.tp(p, 1, 1)
            self.stop(p, p["entry"], 2)      # seuil de rentabilité
            self.tp(p, 2, 3)
            self.stop(p, p["tp1"], 4)        # stop suiveur
            self.tp(p, 3, 5)
            self.assertNotIn("SL", self.fin(p, 6, "DERNIER TP ATTEINT", p["tp3"]))
            self.conclure(p, 10)

    def test_stop_initial_touche(self):
        for p in self.cas():
            self.ouvrir(p)
            recu = self.fin(p, 1, "STOP TOUCHE", p["sl"])
            self.prix(recu, p, "sl")
            self.assertIn("TP atteints avant le SL : 0/3", recu)
            self.conclure(p, 5)

    def test_sortie_au_stop_suiveur_en_gain(self):
        for p in self.cas():
            self.ouvrir(p)
            self.tp(p, 1, 1)
            self.stop(p, p["tp1"], 2)
            recu = self.fin(p, 3, "STOP TOUCHE", p["tp1"])
            self.assertIn("TP atteints avant le SL : 1/3 (TP1)", recu)
            self.conclure(p, 7)

    def test_annulation_avant_l_entree_puis_silence(self):
        for p in self.cas():
            self.zone(p, -3, False)
            self.zone(p, -2, True)
            mort = f"❌ ZONE CASSEE, {p['mot']} ANNULE{'' if p['s'] == 1 else 'E'} — {p['nom']}\nUne bougie 1 min a ferme {'sous' if p['s'] == 1 else 'au-dessus de'} {p['sl']}\nPrix  {p['sl']}"
            self.assertIn("ANNUL", self.un_seul(p, "PREPARATION", -1, mort, sens=p["sens"]))
            avant = len(self.envois)
            self.assertEqual(self.poster(p, "TP1", 1, "🎯 TP 1 ATTEINT", sens=p["sens"], entry=p["entry"], sl=p["sl"], tp1=p["tp1"]), [])      # plus aucun suivi
            self.assertEqual(len(self.envois), avant)
            self.assertIsNone((self.etat["agenda_positions"].get(p["marche"]) or {}).get("pos"))

    def test_entree_annulee_apres_la_preparation(self):
        for p in self.cas():
            self.preparation(p, -1)
            recu = self.un_seul(p, "PREPARATION", 0, f"⛔ PAS D'ENTREE — {p['nom']}  {p['mot']} refuse : plan expire\nN'entre pas. Si tu as place un ordre, retire-le.", sens=p["sens"])
            self.assertIn("N'entre pas", recu)

    def rejouer(self, nom):
        fait = json.loads(REELS[nom])
        donnees = (fait["texte"].replace(" · ", "\n") + "\nmoteur " + fait["moteur"] + "\n" + REELS[nom]).encode()
        req = urllib.request.Request(f"http://127.0.0.1:{self.p_relais}/ingest/tradingview", data=donnees, headers={"cf-connecting-ip": "52.89.214.238"})
        self.assertEqual(urllib.request.urlopen(req, timeout=5).status, 200)
        avant = len(self.envois)
        self.lire()
        self.lire()
        return self.envois[avant:]

    def test_annulations_reelles_du_31_decembre(self):
        """Or, 14:10 et 18:13 UTC : la zone avait ete annoncee sur Telegram, son annulation jamais. BTC 15:56 : zone jamais annoncee, silence voulu."""
        for nom, scen, prix in (("14:10 annulation", "OR-261231-1448", "3580.39"), ("18:13 annulation", "OR-261231-1911", "3580.83")):
            self.setUp()
            self.zone(dict(self.plan("GOLD", "SHORT"), scen=scen, ticker="FOREXCOM:XAUUSD"), -1, True)
            recus = self.rejouer(nom)
            self.assertEqual(len(recus), 1, recus)
            self.assertIn("ANNULÉE", recus[0])
            self.assertIn(prix, recus[0])
        self.setUp()
        self.assertEqual(self.rejouer("15:56 annulation"), [])

    def test_sortie_reelle_du_31_decembre_13h45(self):
        """Vente or 3565.72, sortie 3565.03, +0.69 : « suivi_sans_position » en production car son entree de 9 h 35 avait ete refusee."""
        p = dict(self.plan("GOLD", "SHORT"), scen="OR-261231-0934", ticker="FOREXCOM:XAUUSD", pos="1798706100000",
                 entry=3565.72, sl=3574.32, tp1=3557.12, tp2=3548.52, tp3=3539.92, bas=3565.72, haut=3570.0, atr=6.2)
        self.assertEqual(len(self.entree(p)), 1)
        recus = self.rejouer("13:45 sortie")
        self.assertEqual(len(recus), 1, recus)
        self.assertIn("3565.03", recus[0])
        self.assertIn("0.69", recus[0])

    def test_la_version_installee_est_la_64_et_ne_depend_pas_du_pine_du_depot(self):
        self.assertEqual(src.version_attendue(), V64)
        self.assertIn(V64, src.VERSIONS_LISIBLES)
        self.assertIn(V64, src.VERSIONS_PREALERTES)
        self.assertIsNone(src.version_attendue("/absent"))      # illisible : rien n'est accepte par defaut

    def test_entree_perimee_toujours_refusee(self):
        """La compatibilite de version n'ouvre aucune porte : plus de 3 minutes, pas d'annonce."""
        p = self.plan("GOLD", "SHORT")
        evt, err = src.normaliser({"source": "ALIGN_TABLEAU", "moteur": V64, "event": "PLAN", "tickerid": p["ticker"], "interval": "1", "bar_time": str(T0),
                                   "sens": "SHORT", "scenario": p["scen"], "entry": p["entry"], "sl": p["sl"], "tp1": p["tp1"], "atr15": p["atr"], "texte": "ENTRY READY"}, T0)
        self.assertIsNone(err)
        self.assertEqual(src.decider({}, evt, T0 + 179_000), (True, "ok"))
        self.assertEqual(src.decider({}, evt, T0 + 181_000), (False, "perime"))
        self.assertIn("stop trop serré", src.controler(dict(evt, sl=p["entry"] + 1))[0])

    def relancer_tout(self):
        """Passage de relais réel : nouveau pont vide, nouvelle relève, mémoire du robot relue depuis sa sauvegarde. Seul le relais Cloudflare reste."""
        banc.ParcoursEntree.couper_pont(self)
        for f in __import__("pathlib").Path(self.env["RUNNER_TEMP"]).glob("*etat*.json"):
            f.unlink()
        self.demarrer_pont()
        self.etat = json.loads(json.dumps(self.etat))

    def poster_robot_eteint(self, p, event, minute, texte, **x):
        """TradingView envoie pendant la coupure : personne ne lit."""
        lire, self.lire = self.lire, lambda *a, **k: None
        try:
            self.assertEqual(self.poster(p, event, minute, texte, **x), [])
        finally:
            self.lire = lire

    def test_entree_arrivee_pendant_le_passage_de_relais(self):
        for p in self.cas():
            self.zone(p, -3, False)
            lire, self.lire = self.lire, lambda *a, **k: None
            self.assertEqual(self.entree(p), [])
            self.lire = lire
            self.relancer_tout()
            avant = len(self.envois)
            self.lire()
            self.lire()
            self.assertEqual(len(self.envois), avant + 1, self.envois)
            self.assertIn("ENTRY READY", self.envois[-1])
            self.prix(self.envois[-1], p, "entry", "sl", "tp1", "tp2", "tp3")

    def test_tp_stop_et_sortie_arrives_pendant_une_coupure(self):
        """Position déjà annoncée : ses suites sont gardées 24 h par le relais, rendues une seule fois et dans l'ordre."""
        for p in self.cas():
            self.ouvrir(p)
            commun = dict(sens=p["sens"], position=p["pos"], entry=p["entry"], sl=p["sl"])
            self.poster_robot_eteint(p, "TP1", 1, "🎯 TP 1 ATTEINT", tp1=p["tp1"], **commun)
            self.poster_robot_eteint(p, "STOP_DEPLACE", 2, f"🟠 STOP\nNouveau stop  {p['entry']}", stop_suiveur=p["entry"], **commun)
            self.poster_robot_eteint(p, "PLAN_EFFACE", 3, f"🛑 STOP TOUCHE, SORS — {p['nom']}\nSortie  {p['entry']}\nEcart avec l'entree  0.0 pts", **commun)
            self.relancer_tout()
            avant = len(self.envois)
            self.lire()
            self.lire()
            nouveaux = self.envois[avant:]
            self.assertEqual(len(nouveaux), 3, nouveaux)
            self.assertIn("TP 1", nouveaux[0])
            self.assertIsNone(self.etat["agenda_positions"][p["marche"]]["pos"])
            self.relancer_tout()      # deuxième redémarrage : tout est relu, rien n'est renvoyé
            self.lire()
            self.assertEqual(len(self.envois), avant + 3)

    def test_plan_expire_pendant_une_longue_coupure_jamais_reactive(self):
        for p in self.cas():
            lire, self.lire = self.lire, lambda *a, **k: None
            self.entree(p)
            self.lire = lire
            self.relancer_tout()
            tard = time.time() + 400
            with mock.patch("align_bot.time.time", lambda: tard):
                self.lire()
                self.lire()
            self.assertEqual(self.envois, [])
            self.assertEqual(self.recus_abonnes, [])
            self.relancer_tout()
            self.lire()
            self.assertEqual(self.envois, [])
            self.assertEqual(self.poster(p, "TP1", 1, "🎯 TP 1 ATTEINT", sens=p["sens"], position=p["pos"], entry=p["entry"], sl=p["sl"], tp1=p["tp1"]), [])

    def test_version_73_refusee_tant_qu_elle_n_est_pas_installee(self):
        for p in self.cas():
            recus = self.entree(p, moteur="M1-20261231-73")
            self.assertEqual(len(recus), 1)
            self.assertIn("VERSION D'INDICATEUR OBSOLÈTE", recus[0])
            self.assertEqual(self.recus_abonnes, [])

    def test_dxy_ne_cree_jamais_de_signal(self):
        p = dict(self.plan("GOLD", "LONG"), ticker="TVC:DXY", nom="DXY")
        with self.assertRaises(urllib.error.HTTPError) as erreur:
            self.entree(p)
        self.assertEqual(erreur.exception.code, 400)
        self.assertEqual(self.envois, [])


if __name__ == "__main__":
    unittest.main()
