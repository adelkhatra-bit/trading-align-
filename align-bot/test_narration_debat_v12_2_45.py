"""v12.2.45 : débat Thomas / Leïla bougie par bougie, testé sur le vrai moteur de la bande.

Le harnais node (align-bot/narration_debat_harness.cjs) charge le bloc de narration de
docs/live/align-bande-live.user.js, simule 40 minutes de bougies (horloge figée, graine fixe) et mesure :
répétitions, gardes, LONG ou SHORT explicite, accolades, variantes, news, pause, annulation, verdicts et débit.
Ces tests échouent si l'une de ces garanties casse. Ils ne prouvent pas le rendu réel dans TradingView.
"""
import json
import shutil
import subprocess
import unittest
from pathlib import Path

ALIGN_BOT = Path(__file__).resolve().parent
HARNESS = ALIGN_BOT / "narration_debat_harness.cjs"
LIVE_JS = ALIGN_BOT.parent / "docs" / "live" / "align-bande-live.user.js"


def lancer_harnais():
    node = shutil.which("node")
    if not node:
        raise unittest.SkipTest("node indisponible")
    proc = subprocess.run(
        [node, str(HARNESS), str(LIVE_JS)],
        capture_output=True,
        text=True,
        timeout=300,
        check=False,
    )
    if proc.returncode != 0:
        raise AssertionError(f"harnais en échec (code {proc.returncode}) : {proc.stderr[-1500:]}")
    return json.loads(proc.stdout)


class DebatThomasLeilaV12245(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.rapport = lancer_harnais()
        cls.statique = cls.rapport["statique"]

    def test_moteur_execute_40_minutes_sans_erreur(self):
        self.assertTrue(self.rapport["ok"], self.rapport)
        self.assertIsNone(self.rapport["erreurMoteur"])
        self.assertEqual(self.rapport["minutesSimulees"], 40)

    def test_le_debat_produit_vraiment_de_la_parole(self):
        # Garde contre un faux vert : sans parole, les compteurs à zéro passeraient sans rien prouver.
        self.assertGreaterEqual(self.rapport["phrasesLues"], 100)
        self.assertGreaterEqual(self.rapport["verdicts"], 1)
        self.assertGreaterEqual(self.rapport["intentionsParType"].get("debat", 0), 1)
        self.assertGreaterEqual(self.rapport["intentionsParType"].get("resultat", 0), 1)

    def test_aucune_phrase_repetee_dans_une_fenetre_de_30_minutes(self):
        self.assertEqual(self.rapport["repetitions30min"], 0, self.rapport["repetitionsDetail"])
        self.assertEqual(self.rapport["repetitionsPhrase30min"], 0, self.rapport["repetitionsPhraseDetail"])

    def test_aucune_garde_ne_bloque_le_debat(self):
        self.assertEqual(self.rapport["gardes"], 0, self.rapport["gardesDetail"])

    def test_chaque_tendance_retournement_ou_pause_dit_long_ou_short(self):
        self.assertEqual(self.rapport["sansSens"], 0, self.rapport["sansSensDetail"])
        self.assertEqual(self.statique["sansSens"], 0, self.statique["sansSensDetail"])
        self.assertTrue(self.rapport["pauseLongEtShort"])

    def test_aucune_accolade_non_remplie_ni_variante_rejetee(self):
        self.assertEqual(self.statique["accolades"], 0, self.statique["accoladesDetail"])
        self.assertEqual(self.statique["thomasRejetees"], 0)
        for cote in ("haut", "bas", "sur"):
            self.assertEqual(self.statique["leila"][cote]["directionsRejetees"], 0, cote)

    def test_thomas_au_moins_30_variantes_distinctes_par_combinaison(self):
        for combinaison, stats in self.statique["thomas"].items():
            self.assertGreaterEqual(stats["distinctes"], 30, combinaison)

    def test_leila_au_moins_30_directions_haut_et_bas(self):
        for cote in ("haut", "bas"):
            self.assertGreaterEqual(self.statique["leila"][cote]["directions"], 30, cote)

    def test_news_dite_une_seule_fois_en_francais_puis_en_anglais(self):
        self.assertEqual(self.rapport["newsLuesFR"], 1)
        self.assertEqual(self.rapport["newsLuesEN"], 1)

    def test_annulation_explicite_de_preparation_une_seule_fois(self):
        self.assertEqual([a["type"] for a in self.rapport["annulations"]], ["prep_annulee"])

    def test_chaque_fenetre_de_10_minutes_contient_de_la_parole(self):
        fenetres = self.rapport["lectureParFenetre10min"]
        self.assertEqual(len(fenetres), 4)
        self.assertTrue(all(n > 0 for n in fenetres), fenetres)

    def test_premiere_replique_apres_un_verdict_lue_dans_les_9_secondes(self):
        # Mesure du harnais : délai entre l'intention de verdict et la lecture de la première réplique
        # mise en file à partir de cet instant (la réplique de verdict elle-même n'est pas isolée).
        self.assertLessEqual(self.rapport["delaiVerdictMaxMs"], 9000)

    def test_plafond_de_latence_de_file_non_regresse(self):
        # Plafond de non-régression, pas une cible temps réel : en simulation la file retarde une réplique
        # jusqu'à 38 s (p90 25 s). Ce point reste ouvert et doit être signalé au propriétaire.
        self.assertLessEqual(self.rapport["latenceMaxMs"], 60000)

    # ── Garanties ajoutées à la mesure v2 (attentes de clôture, verdicts, coupures, longueur, micro-scénarios) ──

    def test_chaque_attente_lue_recoit_son_resultat_a_la_cloture_suivante(self):
        # Garde contre un faux vert : sans attente évaluée, le compteur à zéro ne prouverait rien.
        self.assertGreaterEqual(self.rapport["attentesEvaluees"], 1)
        self.assertEqual(self.rapport["attentesSansResultat"], 0, self.rapport["attentesSansResultatDetail"])

    def test_aucun_verdict_n_ouvre_une_attente(self):
        self.assertEqual(self.statique["verdictsAvecAttente"], 0, self.statique["verdictsAvecAttenteDetail"])

    def test_chaque_phrase_qui_parle_de_cloture_est_classee(self):
        self.assertEqual(self.statique["attenteNonClassee"], [])

    def test_la_bande_classe_les_attentes_comme_la_reference(self):
        self.assertFalse(self.statique["attenteAbsente"], "NARR_ATTENTE absent de la bande")
        self.assertEqual(self.statique["attenteEquivalence"], 0)

    def test_aucun_verdict_sans_parole(self):
        self.assertEqual(self.rapport["resultatsSansParole"], 0, self.rapport["resultatsSansParoleDetail"])

    def test_aucune_news_sans_parole(self):
        self.assertEqual(self.rapport["newsSansParole"], 0, self.rapport["newsSansParoleDetail"])

    def test_aucune_replique_dont_un_morceau_est_retire_de_la_file(self):
        self.assertEqual(self.rapport["phrasesCoupees"], 0, self.rapport["phrasesCoupeesDetail"])

    def test_aucun_morceau_au_dela_de_110_caracteres(self):
        self.assertEqual(self.rapport["morceauxTropLongs"], 0, self.rapport["morceauMaxCar"])

    def test_micro_scenarios_de_regression_passent(self):
        micro = self.rapport["micro"]
        self.assertNotIn("erreur", micro, micro)
        for nom, resultat in micro.items():
            self.assertTrue(resultat.get("ok"), (nom, resultat))

    def test_un_retracement_baissier_ne_devient_pas_un_short_en_tendance_haussiere(self):
        resultat = self.rapport["micro"]["retracement_baissier_dans_fond_haussier"]
        self.assertTrue(resultat["ok"], resultat)
        self.assertEqual(resultat["biais_fond"], "haussier")
        self.assertEqual(resultat["mouvement_local"], "baissier")
        self.assertIn("retracement", resultat["fr"].lower())
        self.assertIn("short", resultat["fr"].lower())
        self.assertIn("bullish", resultat["en"].lower())
        self.assertNotIn("short bias", resultat["en"].lower())

    def test_un_rebond_haussier_ne_devient_pas_un_long_en_tendance_baissiere(self):
        resultat = self.rapport["micro"]["rebond_haussier_dans_fond_baissier"]
        self.assertTrue(resultat["ok"], resultat)
        self.assertEqual(resultat["biais_fond"], "baissier")
        self.assertEqual(resultat["mouvement_local"], "haussier")
        self.assertIn("rebond", resultat["fr"].lower())
        self.assertIn("long", resultat["fr"].lower())
        self.assertIn("bearish", resultat["en"].lower())
        self.assertNotIn("long bias", resultat["en"].lower())

    def test_news_vocale_annonce_impact_et_direction_distincte_pour_btc_et_gold(self):
        resultat = self.rapport["micro"]["news_classee_par_marche"]
        self.assertTrue(resultat["ok"], resultat)
        self.assertIn("impact élevé", resultat["fr"].lower())
        self.assertIn("btc", resultat["fr"].lower())
        self.assertIn("haussier", resultat["fr"].lower())
        self.assertIn("gold", resultat["fr"].lower())
        self.assertIn("baissier", resultat["fr"].lower())
        self.assertIn("high impact", resultat["en"].lower())
        self.assertIn("bullish", resultat["en"].lower())
        self.assertIn("bearish", resultat["en"].lower())


if __name__ == "__main__":
    unittest.main()
