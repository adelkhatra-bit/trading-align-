"""ALIGN TABLEAU est la seule source des entrées et du suivi : aucun ancien moteur n'écrit dans sa mémoire."""
import ast
import json
import os
import pathlib
import re
import tempfile
import unittest
from unittest import mock

import align_bot as ab
import align_tableau_source as src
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

    def test_aucun_deuxieme_commentateur_dans_les_canaux(self):
        """26/12, 13 h 57 : « PRESSION HAUSSIÈRE » publiée à côté d'ALIGN TABLEAU, bilans 15 min à prix externe."""
        self.assertIs(ab.COMMENTAIRE_CANAL_ACTIF, False)
        with mock.patch.object(ab, "_envoi_sur", side_effect=AssertionError("message publié")):
            r = ab._telegram_envoyer_commentaire_canal({"canaux_marche": {"BTC": "-1"}}, "BTC", "-1", "BILAN 15 MIN")
        self.assertFalse(r["ok"])
        self.assertEqual({f.name for f in FONCTIONS if appelle(f, "_telegram_envoyer_commentaire_canal")}, {"notifier_canal_marche", "ecran_vers_telegram"})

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
        self.assertTrue(PINE[:nues[0]].rstrip().endswith("if not nouveau and prepareNeuf"))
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


if __name__ == "__main__":
    unittest.main()
