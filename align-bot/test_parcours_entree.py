"""Parcours réel de bout en bout : TradingView → relais → pont → robot → Telegram.

Les VRAIS programmes tournent et se parlent en HTTP local : code du Worker, `align_tv_bridge.py`,
`align_tv_mailbox_feeder.py`, puis `lire_tableau` et `diffuser_tableau`. Seuls Telegram et le prix
courant sont simulés. Aucun ordre, aucun réseau extérieur.
"""
import json
import os
import pathlib
import re
import shutil
import socket
import subprocess
import sys
import tempfile
import time
import unittest
import urllib.error
import urllib.request
from unittest import mock

import align_bot as ab
import align_tableau_source as src

ICI = pathlib.Path(__file__).resolve().parent
JETON_IN, JETON_LEC, JETON_BOITE = "i" * 48, "l" * 48, "r" * 48
RELAIS_JS = """
import http from 'node:http';
import w, {AlignMailbox} from './worker.js';
import fs from 'node:fs';
const o = new Map();
const lus = fs.existsSync(process.env.DISQUE) ? JSON.parse(fs.readFileSync(process.env.DISQUE)) : {};
const ecrire = () => fs.writeFileSync(process.env.DISQUE, JSON.stringify(Object.fromEntries([...disques].map(([k, m]) => [k, [...m]]))));
const disques = new Map(Object.entries(lus).map(([k, l]) => [k, new Map(l)]));
const ns = {idFromName: n => n, get: id => {
  if (!o.has(id)) { if (!disques.has(id)) disques.set(id, new Map()); const m = disques.get(id);
    o.set(id, new AlignMailbox({storage: {put: async (k, v) => { m.set(k, v); ecrire(); }, get: async k => m.get(k), delete: async k => { m.delete(k); ecrire(); },
    list: async ({prefix = ''} = {}) => new Map([...m].filter(([k]) => k.startsWith(prefix)))}})); }
  return {fetch: (u, i) => o.get(id).fetch(new Request(u, i))}; }};
const env = {ALIGN_TV_INGEST_TOKEN: process.env.JI, ALIGN_TV_MAILBOX_TOKEN: process.env.JB, ALIGN_PRESENCE_TOKEN: 'p'.repeat(40), ALIGN_TV_MAILBOX: ns};
http.createServer(async (q, r) => {
  let b = ''; for await (const c of q) b += c;
  const x = await w.fetch(new Request('http://x' + q.url, {method: q.method, headers: q.headers, body: b || undefined}), env);
  r.writeHead(x.status, {'content-type': 'application/json'}); r.end(await x.text());
}).listen(+process.env.PORT, '127.0.0.1', () => console.log('PRET'));
"""


def port_libre():
    with socket.socket() as s:
        s.bind(("127.0.0.1", 0))
        return s.getsockname()[1]


@unittest.skipUnless(shutil.which("node"), "node absent")
class ParcoursEntree(unittest.TestCase):
    def setUp(self):
        self.T0 = int(time.time() * 1000) - 60_000
        self.p_relais, self.p_pont = port_libre(), port_libre()
        env = dict(os.environ, JI=JETON_IN, JB=JETON_BOITE, PORT=str(self.p_relais), ALIGN_TV_INGEST_TOKEN=JETON_IN,
                   ALIGN_TV_READ_TOKEN=JETON_LEC, ALIGN_TV_BRIDGE_PORT=str(self.p_pont), ALIGN_TV_MAILBOX_TOKEN=JETON_BOITE,
                   ALIGN_TV_MAILBOX_URL=f"http://127.0.0.1:{self.p_relais}", ALIGN_TV_LOCAL_URL=f"http://127.0.0.1:{self.p_pont}", ALIGN_TABLEAU_CANONICAL_ONLY="1")
        self.env = env
        env["RUNNER_TEMP"] = tempfile.mkdtemp()
        self.addCleanup(shutil.rmtree, env["RUNNER_TEMP"], True)
        env["DISQUE"] = os.path.join(env["RUNNER_TEMP"], "relais.json")
        self.abonnes = []
        self.demarrer_relais()
        self.demarrer_pont()
        self.etat, self.envois, self.telegram_ok, self.or_ouvert, self.recus_abonnes = {"proprio": ["1"]}, [], True, True, []

    def demarrer_relais(self):
        self.relais = subprocess.Popen(["node", "--input-type=module", "-e", RELAIS_JS], cwd=ICI.parent / "cloud" / "align-tv-mailbox", env=self.env,
                                       stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
        self.addCleanup(self.relais.wait)
        self.addCleanup(self.relais.kill)
        self.attendre(self.p_relais)

    def demarrer_pont(self):
        self.pont = subprocess.Popen([sys.executable, "align_tv_bridge.py"], cwd=ICI, env=self.env, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
        self.addCleanup(self.pont.wait)
        self.addCleanup(self.pont.kill)
        self.attendre(self.p_pont)

    def couper_pont(self):
        self.pont.kill()
        self.pont.wait()

    def attendre(self, *ports):
        for port in ports:
            fin = time.time() + 15
            while True:
                try:
                    socket.create_connection(("127.0.0.1", port), 1).close()
                    break
                except OSError:
                    self.assertLess(time.time(), fin, "programme non démarré")
                    time.sleep(0.1)

    def publier(self, event, ticker, bar, **x):
        """Ce que TradingView envoie vraiment : un texte lisible, puis le JSON en dernière ligne."""
        corps = "texte lisible\nmoteur\n" + json.dumps({"source": "ALIGN_TABLEAU", "moteur": src.version_attendue(), "event": event, "tickerid": ticker,
                                                       "interval": "1", "bar_time": str(bar), "jour": 0, "h1": 1, "atr15": 3.0, "texte": "", **x})
        req = urllib.request.Request(f"http://127.0.0.1:{self.p_relais}/ingest/tradingview", data=corps.encode(), headers={"cf-connecting-ip": "52.89.214.238"})
        self.assertEqual(urllib.request.urlopen(req, timeout=5).status, 200)

    def alerte(self, event, ticker, bar, **x):
        self.publier(event, ticker, bar, **x)
        self.lire()

    def evenements(self, marche):
        """Ce que le robot lit vraiment sur le pont."""
        with mock.patch.multiple(ab, ALIGN_TV_API_URL=f"http://127.0.0.1:{self.p_pont}", ALIGN_TV_READ_TOKEN=JETON_LEC):
            return {e["evenement"]: e for e in ab.lire_tableau(marche)}

    def redemarrer_robot(self):
        self.etat = json.loads(json.dumps(self.etat))      # tout ce qui n'est pas dans la sauvegarde est perdu

    def telegram(self, texte):
        if self.telegram_ok:
            self.envois.append(texte)
        return {"ok": self.telegram_ok}

    def lire(self, relayer=True):
        relayer and subprocess.run([sys.executable, "align_tv_mailbox_feeder.py", "--once"], cwd=ICI, env=self.env, capture_output=True, timeout=60)
        with mock.patch.multiple(ab, ALIGN_TV_API_URL=f"http://127.0.0.1:{self.p_pont}", ALIGN_TV_READ_TOKEN=JETON_LEC, TABLEAU_TELEGRAM_ACTIF=True,
                                 cme_ouvert=lambda t: self.or_ouvert, abonnes_tableau=lambda e, m: list(self.abonnes), prix_actuel=mock.Mock(side_effect=AssertionError('prix externe interdit')), dxy_info=lambda *a, **k: None,
                                 _telegram_envoyer_tableau=lambda e, c, t, m, *a: self.telegram(t) if c == "1" else self.recus_abonnes.append(t) or {"ok": True}):
            ab.diffuser_tableau(self.etat, lecteur=ab.lire_tableau)

    def cycle(self, ticker, sens, ref, zone, plan, debut=None):
        debut = self.T0 - 120_000 if debut is None else debut
        b, j = (lambda n: debut + n * 60_000), {"sens": sens, "scenario": ref, "position": str(debut + 3 * 60_000), "tickerid": ticker, "moteur": src.version_attendue()}
        rappel = {"entry": plan["entry"], "sl": plan["sl"]}
        self.alerte("ZONE_APPROCHEE", ticker, b(1), sens=sens, scenario=ref, **zone)
        self.alerte("PREPARATION", ticker, b(2), sens=sens, scenario=ref)
        self.alerte("PLAN", ticker, b(3), **j, **plan)
        self.alerte("TP1", ticker, b(4), **j, **rappel, tp1=plan["tp1"])
        self.alerte("STOP_DEPLACE", ticker, b(5), **j, **rappel, stop_suiveur=plan["entry"])
        self.alerte("PLAN_EFFACE", ticker, b(6), scenario=ref, position=j["position"], texte="🛑 STOP TOUCHE, SORS — X  ACHAT\nSortie  %s" % plan["entry"])
        self.assertEqual(len(self.envois), 6, self.envois)
        self.assertTrue(all(f"Réf. {ref}" in m for m in self.envois), self.envois)
        entree = self.envois[2]
        self.assertIn("ENTRY READY", entree)
        for cle in ("entry", "sl", "tp1", "tp2", "tp3"):
            self.assertIn(src._px(plan[cle]), entree)       # les niveaux du graphique, au centime
        self.assertIn(src._px(plan["tp1"]), self.envois[3])
        self.assertIn(src._px(plan["entry"]), self.envois[4])
        self.assertIsNone(self.etat["agenda_positions"]["BTC" if "BTC" in ticker else "GOLD"]["pos"])
        self.lire()                                         # relu : rien ne repart
        self.assertEqual(len(self.envois), 6)

    def test_bridge_refuse_les_sources_historiques_en_mode_tableau(self):
        if self.__class__ is not ParcoursEntree:
            self.skipTest("test d'intégration du bridge exécuté une seule fois")
        auth = {"Authorization": "Bearer " + JETON_LEC}
        health = json.loads(urllib.request.urlopen(
            urllib.request.Request(f"http://127.0.0.1:{self.p_pont}/health", headers=auth), timeout=5
        ).read())
        self.assertEqual(health.get("canonicalSource"), "ALIGN_TABLEAU")
        self.assertTrue(health.get("legacySourcesDisabled"))
        for path in ("/bridge/robot-v12/mtf?symbol=BTCUSD", "/bridge/micropulse?symbol=BTCUSD"):
            with self.assertRaises(urllib.error.HTTPError) as erreur:
                urllib.request.urlopen(urllib.request.Request(f"http://127.0.0.1:{self.p_pont}{path}", headers=auth), timeout=5)
            self.assertEqual(erreur.exception.code, 410)
        ancien = json.dumps({"source": "ALIGN_MTF_PRO_V25", "symbol": "BTCUSD", "timeframe": "M1"}).encode()
        req = urllib.request.Request(
            f"http://127.0.0.1:{self.p_pont}/ingest/{JETON_IN}", data=ancien,
            headers={"Content-Type": "application/json"},
        )
        with self.assertRaises(urllib.error.HTTPError) as erreur:
            urllib.request.urlopen(req, timeout=5)
        self.assertEqual(erreur.exception.code, 410)
        tableau = json.loads(urllib.request.urlopen(
            urllib.request.Request(f"http://127.0.0.1:{self.p_pont}/bridge/tableau?symbol=BTCUSD", headers=auth),
            timeout=5,
        ).read())
        self.assertTrue(tableau.get("ok"))
        self.assertEqual(tableau.get("market"), "BTC")

    def test_btc_achat(self):
        self.cycle("BITSTAMP:BTCUSD", "LONG", "BTC-261226-1205", {"zone_low": 48699.68, "zone_high": 48798.74},
                   {"entry": 48798.74, "sl": 48412.31, "tp1": 49185.17, "tp2": 49900.5, "tp3": 50730.25})

    def test_or_achat_sans_aucune_donnee_dollar(self):
        self.cycle("FOREXCOM:XAUUSD", "LONG", "OR-261228-0915", {"zone_low": 3630.8, "zone_high": 3635.92},
                   {"entry": 3635.92, "sl": 3629.9, "tp1": 3642.9, "tp2": 3648.6, "tp3": 3654.09})

    BTC, OR = "CRYPTO:BTCUSD", "OANDA:XAUUSD"
    T0 = 0

    def ouvrir(self, ticker, n, entry, lire=True, **x):
        """Position n : achat, stop 10 points dessous. Renvoie les champs de suivi."""
        t = self.T0 + n * 1_000
        pos = {} if x.get("moteur") else {"position": str(t)}
        self.publier("PLAN", ticker, t, sens="LONG", entry=entry, sl=entry - 10, tp1=entry + 10, tp2=entry + 20, tp3=entry + 30, **pos, **x)
        lire and self.lire()
        return t, dict(sens="LONG", entry=entry, sl=entry - 10, tickerid=ticker, moteur=src.version_attendue(), **pos, **x)

    def sortir(self, ticker, t, j, prix):
        self.publier("PLAN_EFFACE", ticker, t, **{k: v for k, v in j.items() if k in ("position", "moteur", "tickerid")},
                     texte=f"🛑 STOP TOUCHE, SORS — X  ACHAT · Sortie  {prix} · Ecart avec l'entree  {prix - j['entry']:+.2f} pts")

    def test_deux_positions_completes_pendant_une_coupure_rien_n_est_remplace(self):
        """Avant : un seul emplacement par type, le second PLAN, TP1 et PLAN_EFFACE effacaient les premiers."""
        for n, e in ((0, 49000.0), (1, 49500.0)):
            t, j = self.ouvrir(self.BTC, n, e, lire=False)
            self.publier("TP1", self.BTC, t + 60_000, **j, tp1=e + 10)
            self.publier("STOP_DEPLACE", self.BTC, t + 120_000, **j, stop_suiveur=e)
            self.publier("STOP_DEPLACE", self.BTC, t + 180_000, **j, stop_suiveur=e + 5)
            self.sortir(self.BTC, t + 240_000, j, e + 5)
        self.lire()
        recus = self.etat["agenda_positions"]["BTC"]["vus"]
        self.assertEqual({k: sum("|" + k + "|" in v for v in recus) for k in ("PLAN", "TP1", "STOP_DEPLACE", "PLAN_EFFACE")},
                         {"PLAN": 2, "TP1": 2, "STOP_DEPLACE": 4, "PLAN_EFFACE": 2})
        self.assertIsNone(self.etat["agenda_positions"]["BTC"]["pos"])

    def test_pont_coupe_puis_relance_la_sortie_arrive_et_l_entree_ne_repart_pas(self):
        t, j = self.ouvrir(self.OR, 0, 3600.0)
        self.couper_pont()
        self.publier("TP1", self.OR, t + 60_000, **j, tp1=3610.0)
        self.sortir(self.OR, t + 120_000, j, 3600.0)
        self.lire()
        self.assertEqual(len(self.envois), 1)
        self.demarrer_pont()                                # memoire vide
        self.lire()
        self.assertEqual(sum("ENTRY READY" in m for m in self.envois), 1)
        self.assertEqual(len(self.envois), 3, self.envois)
        self.assertIn("SORS", self.envois[-1])

    def test_robot_relance_pendant_une_position(self):
        t, j = self.ouvrir(self.BTC, 0, 49000.0)
        self.redemarrer_robot()
        self.alerte("STOP_DEPLACE", self.BTC, t + 60_000, **j, stop_suiveur=48995.0)
        self.redemarrer_robot()
        self.sortir(self.BTC, t + 120_000, j, 48995.0)
        self.lire()
        self.redemarrer_robot()
        self.lire()
        self.assertEqual(len(self.envois), 3, self.envois)
        self.assertNotIn("Entrée non reçue", "".join(self.envois))

    def test_telegram_en_panne_puis_revenu(self):
        self.telegram_ok = False
        t, j = self.ouvrir(self.BTC, 0, 49000.0)
        self.telegram_ok = True
        self.lire()
        self.telegram_ok = False
        self.sortir(self.BTC, t + 60_000, j, 48990.0)
        self.lire()
        self.redemarrer_robot()
        self.telegram_ok = True
        self.lire(); self.lire()
        self.assertEqual(["ENTRY READY" in m for m in self.envois], [True, False])
        self.assertIn("SORS", self.envois[1])

    def test_evenements_d_une_ancienne_position_ne_touchent_pas_la_nouvelle(self):
        for moteur in (None,):             # le plan neuf doit toujours porter la version courante
            with self.subTest(moteur=moteur):
                self.etat, self.envois = {"proprio": ["1"]}, []
                n = 10 if moteur else 0
                x = {"moteur": moteur} if moteur else {}
                t, j = self.ouvrir(self.BTC, n, 49000.0, **x)
                self.sortir(self.BTC, t + 60_000, j, 48990.0)
                self.lire()
                self.etat["tableau_source"]["BTC"]["dernier_ms"] = 0
                self.ouvrir(self.BTC, n + 1, 49500.0, **x)
                avant, envoyes = dict(self.etat["agenda_positions"]["BTC"]["pos"]), len(self.envois)
                self.publier("TP1", self.BTC, t + 30_000, **j, tp1=49010.0)
                self.publier("STOP_DEPLACE", self.BTC, t + 40_000, **j, stop_suiveur=49999.0)
                self.publier("RETOURNEMENT", self.BTC, t + 50_000, **dict(j, sens="LONG"))
                self.sortir(self.BTC, t + 55_000, j, 48990.0)
                self.publier("TP1", self.BTC, t + 60_000, **j, tp1=49010.0)      # doublon tardif
                self.lire()
                self.assertEqual(self.etat["agenda_positions"]["BTC"]["pos"], avant)
                self.assertEqual(len(self.envois), envoyes, self.envois)

    def test_or_ferme_position_gardee_sortie_annoncee(self):
        t, j = self.ouvrir(self.OR, 0, 3600.0)
        self.or_ouvert = False
        for h in range(49):
            ab.align_agenda.purger(self.etat["agenda_positions"], time.time() + h * 3600, or_ouvert=False)
        self.redemarrer_robot()
        self.assertEqual(self.etat["agenda_positions"]["GOLD"]["pos"]["entry"], 3600.0)
        self.alerte("ZONE_APPROCHEE", self.OR, t + 30_000, sens="LONG", zone_low=3580.0, zone_high=3585.0)      # seance fermee : aucune annonce
        self.assertEqual(len(self.envois), 1)
        self.sortir(self.OR, t + 60_000, j, 3590.0)        # derniere bougie, recue apres la cloche
        self.lire()
        self.assertIn("SORS", self.envois[-1])
        self.or_ouvert = True
        self.lire()
        self.assertEqual(len(self.envois), 2, self.envois)

    def test_sortie_recue_tres_en_retard_dite_quand_meme(self):
        t, j = self.ouvrir(self.BTC, 0, 49000.0)
        sortie = src.normaliser({"source": "ALIGN_TABLEAU", "event": "PLAN_EFFACE", "tickerid": self.BTC, "bar_time": str(t + 60_000), "position": j["position"],
                                 "texte": "🛑 STOP TOUCHE, SORS — X  ACHAT\nSortie  48990.0", "moteur": src.version_attendue()}, time.time() * 1000)[0]
        with mock.patch.multiple(ab, TABLEAU_TELEGRAM_ACTIF=True, abonnes_tableau=lambda e, m: [], _telegram_envoyer_tableau=lambda e, c, x, m: self.telegram(x)):
            for _ in range(2):
                ab.diffuser_tableau(self.etat, now=time.time() + 5 * 3600, lecteur=lambda m: [dict(sortie)] if m == "BTC" else [])
        self.assertEqual(len(self.envois), 2)
        self.assertIn("300 min de retard", self.envois[1])
        self.assertIn("48990", self.envois[1])

    def test_ancienne_version_16_ne_peut_plus_creer_une_entree(self):
        x, t = {"moteur": "M1-20261226-16"}, self.T0
        self.alerte("ZONE_APPROCHEE", self.BTC, t, sens="LONG", zone_low=48900.0, zone_high=48950.0, **x)
        self.alerte("PREPARATION", self.BTC, t + 300_000, sens="LONG", texte="👀 PRE-ALERTE\nEntree prevue  49000.00", **x)
        self.publier("PLAN", self.BTC, t + 360_000, sens="LONG", entry=49000.0, sl=48990.0, tp1=49010.0, **x)
        self.lire()
        # PREPARATION et PLAN sont deux événements distincts : chacun est notifié une fois au propriétaire.
        # Aucun des deux ne doit créer de position ni être diffusé aux abonnés.
        self.assertEqual(len(self.envois), 2)
        for message in self.envois:
            self.assertIn("VERSION D'INDICATEUR OBSOLÈTE BLOQUÉE", message)
            self.assertIn("M1-20261226-16", message)
        self.assertEqual(self.recus_abonnes, [])
        self.assertFalse((self.etat.get("agenda_positions") or {}).get("BTC", {}).get("pos"))

    def test_ancienne_version_peut_suivre_une_position_deja_ouverte(self):
        if self.__class__ is not ParcoursEntree:
            self.skipTest("test de compatibilité historique exécuté une seule fois")
        t, j = self.ouvrir(self.BTC, 0, 49000.0)
        historique = "M1-20261228-65"
        texte = "TP1"
        self.publier("TP1", self.BTC, t + 60_000, moteur=historique, position=j["position"],
                     sens=j["sens"], entry=j["entry"], tp1=j["entry"] + 10, texte=texte)
        self.lire()
        self.assertIn("TP 1 ATTEINT", self.envois[-1])
        self.assertIn("49010", self.envois[-1])
        position = self.etat["agenda_positions"]["BTC"]["pos"]
        self.assertEqual(position["entry"], 49000.0)
        self.assertFalse(position.get("refusee", False))

    def test_sortie_orpheline_du_26_decembre_13h14(self):
        """Message reel recu par Adel, au caractere pres. L'entree 48902.84 datait d'avant l'alerte : jamais annoncee."""
        texte = ("🛑 STOP TOUCHE, SORS — BTCUSD  ACHAT · Sortie  49179.21  (TopStep 49470) · Ecart avec l'entree  +276.37 pts")
        x = {"moteur": "M1-20261226-16", "jour": 0, "h1": 0, "atr15": 148.00979, "texte": texte}
        self.assertEqual(src._position_soldee({"texte": texte}), ["LONG", 48902.84])
        self.abonnes = ["7"]
        self.alerte("PLAN_EFFACE", self.BTC, 1798287240000, **x)
        self.assertEqual((self.envois, self.recus_abonnes), ([], []))
        orph = self.etat["agenda_positions"]["BTC"]["orphelins"]["BTC|PLAN_EFFACE|1798287240000"]
        self.assertEqual(orph["solde"], ["LONG", 48902.84])
        self.assertEqual(self.etat["tableau_journal"]["BTC|PLAN_EFFACE|1798287240000"]["statut"], "suivi_sans_position")
        self.assertIn("ignore : PLAN_EFFACE", "".join(ab._maillons("BTC", time.time())[0]))
        self.assertEqual((self.etat.get("stats_tableau") or {}).get("fermees") or [], [])
        # la meme sortie, alors qu'une AUTRE position est ouverte : elle ne la ferme pas
        self.etat, self.envois = {"proprio": ["1"]}, []
        self.publier("PLAN", self.BTC, 1798287000000, sens="LONG", entry=49150.0, sl=49000.0, tp1=49400.0)
        self.lire()
        self.assertEqual(self.etat["agenda_positions"]["BTC"]["pos"]["entry"], 49150.0)
        self.assertEqual(len(self.envois), 1, self.envois)

    def test_cycle_jusqu_au_tp3_puis_nouvelle_position(self):
        """Pre-alerte, preparation, entree, TP 1, TP 2, objectif repousse, TP 3, sortie, nouvelle entree ; champs identiques partout."""
        for ticker, marche, e in ((self.BTC, "BTC", 49000.0), (self.OR, "GOLD", 3600.0)):
            with self.subTest(marche=marche):
                self.envois, self.recus_abonnes, self.abonnes = [], [], ["7"]
                ref = ("BTC" if marche == "BTC" else "OR") + "-261226-1300"
                self.alerte("ZONE_APPROCHEE", ticker, self.T0 - 600_000, sens="LONG", scenario=ref, zone_low=e - 5, zone_high=e)
                self.alerte("PREPARATION", ticker, self.T0 - 60_000, sens="LONG", scenario=ref)
                self.assertIsNone((self.etat["agenda_positions"].get(marche) or {}).get("pos"))      # rien de cela n'est une entree
                t, j = self.ouvrir(ticker, 0, e, scenario=ref)
                recu = self.evenements(marche)["PLAN"]
                self.assertEqual({k: recu[k] for k in ("marche", "sens", "position", "scenario", "entry", "sl", "tp1", "tp2", "tp3", "tickerid")},
                                 {"marche": marche, "sens": "LONG", "position": str(t), "scenario": ref, "entry": e, "sl": e - 10, "tp1": e + 10, "tp2": e + 20, "tp3": e + 30, "tickerid": ticker})
                self.assertEqual(recu["id"], f"{marche}|PLAN|{t}")
                self.alerte("TP1", ticker, t + 60_000, **j, tp1=e + 10)
                self.alerte("TP2", ticker, t + 120_000, **j, tp2=e + 20)
                self.alerte("OBJECTIF_DEPLACE", ticker, t + 180_000, **j, tp2=e + 20, tp3=e + 45)
                self.assertEqual(self.etat["agenda_positions"][marche]["pos"]["tp3"], e + 45)
                self.alerte("TP3", ticker, t + 240_000, **j, tp3=e + 45)
                self.assertIn(src._px(e + 45), self.envois[-1])
                self.sortir(ticker, t + 300_000, j, e + 45)
                self.lire()
                self.assertIsNone(self.etat["agenda_positions"][marche]["pos"])
                self.assertEqual(len(self.envois), 8, self.envois)
                self.assertEqual(len(self.recus_abonnes), 8, self.recus_abonnes)
                self.assertTrue(all(ref in m for m in self.envois))
                self.assertEqual({l["statut"] for l in self.etat["tableau_journal"].values()}, {"livre"})
                self.etat["tableau_source"][marche]["dernier_ms"] = 0
                self.ouvrir(ticker, 2, e + 50)
                self.assertEqual(self.etat["agenda_positions"][marche]["pos"]["entry"], e + 50)
                self.assertEqual(self.etat["agenda_positions"][marche]["pos"]["tp"], 0)

    def test_stop_suiveur_apres_tp_retablit_ordre_des_bougies_et_affiche_le_bilan(self):
        """Les webhooks arrivent en désordre ; le graphique, les TP suivis et Telegram doivent raconter le même trade."""
        ticker, entry = self.OR, 3600.0
        t, j = self.ouvrir(ticker, 0, entry, lire=False)
        # Le STOP est reçu AVANT les événements plus anciens : ce n'est pas leur ordre de marché.
        self.sortir(ticker, t + 180_000, j, entry + 5)
        self.publier("TP1", ticker, t + 60_000, **j, tp1=entry + 10)
        self.publier("STOP_DEPLACE", ticker, t + 120_000, **j, stop_suiveur=entry + 5)
        self.lire()

        self.assertEqual(len(self.envois), 4, self.envois)
        self.assertIn("TP 1 ATTEINT", self.envois[1])
        self.assertIn("STOP DÉPLACÉ", self.envois[2])
        sortie = self.envois[3]
        self.assertIn("SL SUIVEUR TOUCHÉ", sortie)
        self.assertIn("TP atteints avant le SL : 1/3 (TP1)", sortie)
        self.assertIn("✅ Gain : +5.00 pts", sortie)

        fermees = [p for p in self.etat["stats_tableau"]["fermees"] if p["m"] == "GOLD"]
        self.assertEqual(len(fermees), 1)
        self.assertEqual((fermees[0]["motif"], fermees[0]["suiveur"], fermees[0]["tp"]), ("stop", True, 1))
        bilan = ab.align_stats.texte_bilan(self.etat["stats_tableau"], time.time())
        self.assertIn("SL SUIVEURS   1", bilan)
        self.assertIn("1 SL suiveur gagnant", bilan)
        self.assertIn("après 1/3 TP atteints (TP1)", ab.align_stats._ligne(fermees[0]))

    def test_statistiques_tp_et_stops_apres_de_vrais_parcours(self):
        """Une position gagnee au dernier TP, une perdue au stop, une sortie au stop suiveur : chacune comptee une fois, au point pres."""
        for ticker, marche, e in ((self.BTC, "BTC", 49000.0), (self.OR, "GOLD", 3600.0)):
            with self.subTest(marche=marche):
                self.envois = []
                t, j = self.ouvrir(ticker, 0, e)                                   # 1. TP 1, TP 2, puis TP 3 et sortie sur la meme bougie
                self.alerte("TP1", ticker, t + 60_000, **j, tp1=e + 10)
                self.alerte("TP2", ticker, t + 120_000, **j, tp2=e + 20)
                # Le TABLEAU a déplacé TP3 : le parcours doit transmettre ce déplacement
                # avant la clôture, sinon le contrôle de cohérence doit rejeter le TP3 divergent.
                self.alerte("OBJECTIF_DEPLACE", ticker, t + 120_000, **j, tp2=e + 20, tp3=e + 40)
                self.publier("PLAN_EFFACE", ticker, t + 180_000, **j,
                             texte=f"🏁 DERNIER TP ATTEINT, SORS — X  ACHAT · Sortie  {e + 40} · Ecart avec l'entree  +40.00 pts")
                self.publier("TP3", ticker, t + 180_000, **j, tp3=e + 40)
                self.lire()
                self.assertNotIn(f"{marche}|TP3|{t + 180_000}", self.etat["agenda_positions"][marche].get("orphelins") or {})
                self.etat["tableau_source"][marche]["dernier_ms"] = 0
                t, j = self.ouvrir(ticker, 1, e)                                   # 2. stop d'origine
                self.sortir(ticker, t + 60_000, j, e - 10)
                self.lire()
                self.redemarrer_robot()
                self.etat["tableau_source"][marche]["dernier_ms"] = 0
                t, j = self.ouvrir(ticker, 2, e)                                   # 3. TP 1 puis stop suiveur en gain de 35 points
                self.alerte("TP1", ticker, t + 60_000, **j, tp1=e + 10)
                self.alerte("STOP_DEPLACE", ticker, t + 120_000, **j, stop_suiveur=e + 35)
                self.sortir(ticker, t + 180_000, j, e + 35)
                self.lire(); self.redemarrer_robot(); self.lire()                  # relu apres redemarrage : rien n'est compte deux fois
                siennes = [p for p in self.etat["stats_tableau"]["fermees"] if p["m"] == marche]
                lu = [(ab.align_stats.points(p), p["motif"], p["tp"]) for p in siennes]
                self.assertEqual(lu, [(40.0, "tp", 3), (-10.0, "stop", 0), (35.0, "stop", 1)])
                gagnees = ab.align_stats.texte_liste(self.etat["stats_tableau"], True, time.time())
                perdues = ab.align_stats.texte_liste(self.etat["stats_tableau"], False, time.time())
                for attendu in ("dernier TP atteint", "SL suiveur gagnant", "après 1/3 TP atteints (TP1)", "+40.0 pts", "+35.0 pts"):
                    self.assertIn(attendu, gagnees)
                self.assertIn("SL initial touché" if marche == "GOLD" else "sortie à l'entrée", perdues)      # 10 points sur BTC : sous le seuil des frais
                self.assertIn("TP1 : 2 · TP2 : 1 · TP3 : 1", gagnees)

    def test_e2e_plan_a_un_seul_tp_compte_exactement_1_sur_1(self):
        """TradingView → Worker réel (Durable Object local simulé) → feeder → bridge → agenda → Telegram → stats."""
        if self.__class__ is not ParcoursEntree:
            self.skipTest("test bout en bout exécuté une seule fois")
        ticker, marche, entry = self.OR, "GOLD", 3600.0
        t = self.T0 + 20_000
        j = {"sens": "LONG", "entry": entry, "position": str(t),
             "tickerid": ticker, "moteur": src.version_attendue()}

        # Le PLAN ne contient volontairement ni TP2 ni TP3, comme le JSON Pine avec nbObj=1.
        self.publier("PLAN", ticker, t, **j, sl=entry - 10, tp1=entry + 10)
        self.lire()
        self.assertTrue(any("ENTRY READY" in message for message in self.envois), self.envois)
        self.assertIsNone(self.etat["agenda_positions"][marche].get("pos", {}).get("tp2"))
        self.assertIsNone(self.etat["agenda_positions"][marche].get("pos", {}).get("tp3"))

        # Le Pine envoie la clôture finale et l'alerte TP1 sur la même bougie.
        # Le bridge/bot traite d'abord PLAN_EFFACE, puis rattache le TP tardif à la sortie TP.
        self.publier("PLAN_EFFACE", ticker, t + 60_000, **j,
                     texte=f"🏁 DERNIER TP ATTEINT, SORS — X  ACHAT · Sortie  {entry + 10:.2f} · Ecart avec l'entree  +10.00 pts")
        self.publier("TP1", ticker, t + 60_000, **j, tp1=entry + 10)
        self.lire()

        fermees = [p for p in self.etat["stats_tableau"]["fermees"] if p["m"] == marche]
        self.assertEqual(len(fermees), 1, fermees)
        fermee = fermees[0]
        self.assertEqual((fermee["motif"], fermee["tp"], fermee["tp_total"]), ("tp", 1, 1))
        self.assertIsNone(fermee.get("tp2"))
        self.assertIsNone(fermee.get("tp3"))
        self.assertNotIn(f"{marche}|TP1|{t + 60_000}", self.etat["agenda_positions"][marche].get("orphelins") or {})
        ligne = ab.align_stats._ligne(fermee)
        self.assertIn("après 1/1 TP atteints (TP1)", ligne)
        bilan = ab.align_stats.texte_bilan(self.etat["stats_tableau"], time.time())
        self.assertIn("TP1 : 1 · TP2 : 0 · TP3 : 0", bilan)

    def test_restauration_legacy_1tp_ou_2tp_ne_fabrique_pas_un_tp3(self):
        """Une position antérieure à tp_total garde ses vrais niveaux après migration et clôture."""
        if self.__class__ is not ParcoursEntree:
            self.skipTest("migration legacy exécutée une seule fois")
        ticker, marche, entry = self.OR, "GOLD", 3600.0
        t = self.T0 + 8 * 3_600_000
        identite = {"sens": "LONG", "entry": entry, "position": str(t),
                    "tickerid": ticker, "moteur": src.version_attendue()}
        # Forme persistée avant PR #1754 : les niveaux existent, mais tp_total n'existe pas.
        legacy = {**identite, "sl": entry - 10, "stop": entry - 10,
                  "tp1": entry + 10, "tp2": entry + 20, "tp3": None,
                  "tp": 0, "suiveur": False, "barre": t, "annoncee": True}
        self.etat = {"proprio": ["1"], "agenda_positions": {
            marche: {"pos": legacy, "fin": t - 1, "vus": [], "orphelins": {}, "lies": {}}
        }}
        self.assertTrue(ab.align_stats.migrer(self.etat))
        self.assertEqual(self.etat["stats_tableau"]["ouvertes"][marche]["tp_total"], 2)

        self.alerte("TP1", ticker, t + 60_000, **identite, tp1=entry + 10)
        self.alerte("STOP_DEPLACE", ticker, t + 120_000, **identite, stop_suiveur=entry + 5)
        self.alerte("PLAN_EFFACE", ticker, t + 180_000, **identite,
                    texte=f"🛑 STOP TOUCHE, SORS — XAUUSD  ACHAT · Sortie  {entry + 5:.2f} · Ecart avec l'entree  +5.00 pts")

        sortie = next(m for m in reversed(self.envois) if "SORS" in m)
        self.assertIn("TP atteints avant le SL : 1/2 (TP1)", sortie)
        self.assertNotIn("1/3", sortie)
        fermee = [p for p in self.etat["stats_tableau"]["fermees"] if p["m"] == marche]
        self.assertEqual(len(fermee), 1)
        self.assertEqual((fermee[0]["tp"], fermee[0]["tp_total"], fermee[0]["suiveur"]), (1, 2, True))
        self.assertIn("après 1/2 TP atteints (TP1)", ab.align_stats._ligne(fermee[0]))
        agenda_fin = self.etat["agenda_positions"][marche]["derniere"]
        self.assertEqual((agenda_fin["tp"], agenda_fin["tp_total"]), (1, 2))
        self.assertIsNone(agenda_fin.get("tp3"))

    def test_desordre_total(self):
        """Suivi avant l'entree : applique une fois l'entree connue. Sortie avant l'entree : l'entree n'est jamais annoncee."""
        t = self.T0
        j = dict(sens="LONG", entry=49000.0, sl=48990.0, position=str(t))
        self.alerte("TP1", self.BTC, t + 60_000, **j, tp1=49010.0)
        self.assertEqual(self.envois, [])
        self.ouvrir(self.BTC, 0, 49000.0)
        self.lire()
        self.assertEqual(["ENTRY READY" in m for m in self.envois], [True, False])
        self.assertEqual(self.etat["agenda_positions"]["BTC"]["pos"]["tp"], 1)
        t2, self.envois = self.T0 + 3_600_000, []
        self.sortir(self.OR, t2 + 60_000, {"position": str(t2), "entry": 3600.0}, 3590.0)
        self.lire()
        self.ouvrir(self.OR, 1, 3600.0)
        self.lire()
        self.assertEqual(self.envois, [])
        self.assertIsNone(self.etat["agenda_positions"]["GOLD"].get("pos"))

    def test_deux_sorties_differentes_sur_la_meme_bougie(self):
        """Deux alertes en parallele (ancienne et nouvelle) : la sortie etrangere n'ecrase pas la bonne."""
        t, j = self.ouvrir(self.BTC, 0, 49000.0)
        self.sortir(self.BTC, t + 60_000, dict(j, entry=48500.0, position="BTC-OLD-POS"), 48990.0)
        self.sortir(self.BTC, t + 60_000, j, 48990.0)
        self.sortir(self.BTC, t + 60_000, j, 48990.0)
        self.lire()
        self.assertIsNone(self.etat["agenda_positions"]["BTC"]["pos"])
        self.assertEqual(len(self.envois), 2, self.envois)
        self.assertIn("-10", self.envois[1])

    def test_tout_redemarre_pendant_une_position(self):
        t, j = self.ouvrir(self.OR, 0, 3600.0)
        self.publier("STOP_DEPLACE", self.OR, t + 60_000, **j, stop_suiveur=3602.0)
        self.relais.kill(); self.relais.wait(); self.couper_pont(); self.redemarrer_robot()
        self.demarrer_relais(); self.demarrer_pont()
        self.sortir(self.OR, t + 120_000, j, 3602.0)
        self.lire()
        self.assertEqual(len(self.envois), 3, self.envois)
        self.assertIsNone(self.etat["agenda_positions"]["GOLD"]["pos"])

    def test_memoire_du_robot_perdue_la_position_revient_sans_fausse_entree(self):
        t, j = self.ouvrir(self.BTC, 0, 49000.0)
        self.etat = {"proprio": ["1"]}
        with mock.patch.object(src, "MAX_AGE_PLAN_MS", -1):      # l'entree a maintenant plus de 3 minutes
            self.lire()
        self.assertEqual(len(self.envois), 1)
        self.assertEqual(self.etat["agenda_positions"]["BTC"]["pos"]["entry"], 49000.0)

    def test_refus_trace_mais_jamais_envoye(self):
        self.alerte("REFUS", self.BTC, self.T0, sens="LONG", texte="⛔ PAS D'ENTREE — ACHAT refuse : 4 h contre")
        self.assertEqual(self.envois, [])


if __name__ == "__main__":
    unittest.main()
