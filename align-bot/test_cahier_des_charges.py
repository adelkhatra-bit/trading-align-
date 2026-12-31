"""Le cahier des charges doit dire la verite sur le code.

Adel, 25 decembre : « un putain de cahier des charges, qu'on n'ait plus jamais ces
problemes dans tout le systeme ». Un document que personne ne verifie devient faux en
quelques jours — c'est ainsi que la racine s'est retrouvee avec 78 fichiers perimes.
Ces tests lient le document au code : si l'un change sans l'autre, la suite casse.
"""
import pathlib
import os
import unittest

ROOT = pathlib.Path(__file__).resolve().parent.parent
CAHIER = (ROOT / "docs" / "CAHIER_DES_CHARGES.md").read_text(encoding="utf-8")
PINE = (ROOT / "align-bot" / "pine" / "ALIGN_TABLEAU.pine").read_text(encoding="utf-8")
BOT = (ROOT / "align-bot" / "align_bot.py").read_text(encoding="utf-8")


class CahierDesChargesDitLaVerite(unittest.TestCase):

    def test_contrat_entry_ready_retest_et_anti_retard_est_documente(self):
        for clause in (
            "SHORT PRÉVU / LONG PRÉVU",
            "ENTRY READY",
            "quart supérieur",
            "quart inférieur",
            "Aucune entrée au marché pour",
            "clôture précédente est sous le prix limite",
            "au-dessus du bord supérieur de sa résistance/OB",
            "chemin d'entrée OB M1 est conditionné par `not solide`",
            "compilation réelle dans TradingView",
        ):
            self.assertIn(clause, CAHIER)
    def test_les_verrous_par_marche_annonces_sont_ceux_du_code(self):
        """Le tableau des verrous du document doit correspondre au Pine, ligne par ligne."""
        for annonce, reel in (
            ("| Unité du déclencheur | 5 min | 1 min |", 'string utDecl  = estBtc ? "5" : "1"'),
            ("| Plafond du stop (`capStop`) | 3,0 ATR | 2,0 ATR |", "float capStop  = estBtc ? 3.0 : 2.0"),
            ("| Objectif de secours (`gainCible`) | 5× le risque | réglage d'Adel |",
             "float gainCible = estBtc ? 5.0 : gainMini"),
            ("| Pivots gardés | 600 | 150 |", "int  pivotsGardes     = estBtc ? 600 : estOr ? 150 : pivotsMax"),
            ("| Entrée au bord de la zone | oui | oui |",
             "bool entreeAuBord = estOr ? true : estBtc ? true : bordReglage"),
            ("| Couleur de zone exigée | oui | non |", "bool zoneCouleur = estBtc"),
        ):
            self.assertIn(annonce, CAHIER, "le document ne porte plus cette ligne : " + annonce)
            self.assertIn(reel, PINE, "le code ne correspond plus au document : " + reel)

    def test_le_budget_security_annonce_est_le_vrai(self):
        self.assertIn("budget `request.security` 40, dont 40 utilisés (DXY H4 en confirmation)", CAHIER)
        self.assertEqual(PINE.count("request.security"), 40)

    def test_la_limite_de_zones_annoncee_est_la_vraie(self):
        self.assertIn("20 zones dessinées au maximum", CAHIER)
        self.assertIn("int maxZones = 20", PINE)

    def test_le_sens_est_lu_en_direct_comme_annonce(self):
        self.assertIn("**Lues en direct**", CAHIER)
        self.assertEqual(PINE.count("f_dir()[1], lookahead=barmerge.lookahead_on"), 0)
        self.assertNotIn("f_dir(), lookahead", PINE)

    def test_l_atr_du_stop_reste_sur_bougies_terminees_comme_annonce(self):
        self.assertIn("l'ATR qui calcule le stop", CAHIER)
        self.assertIn('ta.atr(14)[1], lookahead=barmerge.lookahead_on', PINE)

    def test_aucune_source_interdite_n_est_appelee(self):
        """Le document promet TradingView seul. Les noms peuvent rester dans les
        commentaires qui expliquent leur retrait, mais aucune couche externe active."""
        self.assertIn("Une seule source de vérité : TradingView", CAHIER)
        self.assertIn("PLATEFORMES_EXTERNES_ACTIVES = False", BOT)
        self.assertIn('os.environ.get("ALIGN_FAST_LAYER_ENABLED", os.environ.get("FAST_LAYER_ENABLED", "0")) != "1"', BOT)

    def test_le_battement_de_coeur_ne_porte_aucun_signal_comme_annonce(self):
        self.assertIn("Il ne porte aucun signal", CAHIER)
        self.assertIn("Ce message ne porte aucun signal", BOT)

    def test_le_commentateur_se_tait_hors_position_comme_annonce(self):
        """Adel y est revenu trois fois. Ce test ferme le sujet."""
        self.assertIn("Le commentateur ne parle que lorsqu'il y a une position", CAHIER)
        self.assertIn("if not trade:\n            continue", BOT)
        # le pouls « recherche en cours » ne doit jamais revenir
        self.assertNotIn("🔎 Recherche en cours", BOT)

    def test_le_piege_du_commentateur_est_documente(self):
        """commentaire_autorise n'est PAS la porte du commentateur : c'est ce qui m'a
        fait croire que c'etait corrige alors que ca ne l'etait pas."""
        self.assertIn("ce n'est **pas** la porte du commentateur", CAHIER)

    def test_les_trous_connus_sont_ecrits_noir_sur_blanc(self):
        """Un cahier des charges qui cache ce qui manque ne sert a rien."""
        for trou in ("Aucun déclencheur de continuation",
                     "Les objectifs ne visent pas la liquidité",
                     "L'or n'est pas mesuré",
                     "Les mesures ne portent pas encore sur les bougies d'Adel"):
            self.assertIn(trou, CAHIER)

    def test_l_archive_des_bougies_annoncee_existe_vraiment(self):
        """TradingView refuse l'export : le robot archive lui-meme ce qu'il recoit."""
        self.assertIn("bougies/", CAHIER)
        self.assertIn("def enregistrer_bougies(market, S):", BOT)
        self.assertIn('BOUGIES_UT = ("m1", "m5", "m15", "h1", "h4", "d1")', BOT)

    def test_la_regle_des_mesures_sequentielles_est_ecrite(self):
        """Le 25 decembre, une mesure a chevauchement a annonce +33 195 la ou la realite
        donne +3 886. La regle doit rester ecrite pour que ca ne se reproduise pas."""
        self.assertIn("Une mesure se fait à UNE SEULE POSITION À LA FOIS", CAHIER)
        self.assertIn("une seule position à la fois", CAHIER)
        self.assertIn("pire creux", CAHIER)
        # l'ancien chiffre trompeur ne doit plus etre presente comme un resultat
        self.assertNotIn("| 3,0 ATR | 15 ATR | 501 | +33 195", CAHIER)
        # le meme chiffre trainait encore dans l'indicateur le 25 decembre au soir :
        # le cahier etait corrige, pas le Pine. Les deux sont desormais tenus.
        import io as _io
        pine = _io.open(os.path.join(os.path.dirname(os.path.abspath(__file__)), "pine",
                                     "ALIGN_TABLEAU.pine"), encoding="utf-8").read()
        self.assertNotIn("+33 195 points", pine,
                         "l'indicateur annonce encore le chiffre a chevauchement")
        self.assertIn("+3 886 points", pine, "le vrai chiffre sequentiel a disparu du Pine")

    def test_la_patience_sur_les_zones_reste_debranchee_et_on_sait_pourquoi(self):
        """25 decembre, 17 h 35. La premiere mesure comparait « entrer a la zone situee 3 crans
        SOUS le prix » : la 3e zone y gagnait partout. Mais le moteur ne sait pas faire cela, il
        entre sur la zone que le prix TOUCHE. Refaite avec la vraie regle (refuser les 2 premieres
        zones touchees) : la 1re zone gagne dans les 4 reglages, la 3e perd dans trois. Adel avait
        dit « branche », sur la foi du premier chiffre. Ce test garde la correction visible pour
        que personne ne rebranche la patience sur un chiffre qui ne mesurait pas la bonne regle."""
        import io as _io
        pine = _io.open(os.path.join(os.path.dirname(os.path.abspath(__file__)), "pine",
                                     "ALIGN_TABLEAU.pine"), encoding="utf-8").read()
        self.assertNotIn("est positif dans LES QUATRE", pine,
                         "l'indicateur vante encore la 3e zone avec la mesure qui ne correspond "
                         "pas a ce que le moteur sait faire")
        self.assertIn("La 1re zone gagne dans LES QUATRE", pine,
                      "le resultat de la mesure fidele au moteur a disparu du Pine")
        self.assertIn("on ne branche PAS", pine,
                      "la conclusion (ne pas brancher la patience) a disparu du Pine")

    def test_chaque_mesure_porte_son_perimetre(self):
        """Un chiffre sans perimetre ne vaut rien : la regle est dans le document."""
        self.assertIn("30 jours de BTC en 5 min", CAHIER)
        self.assertIn("frais 30 points", CAHIER)
        self.assertIn("données qui ne viennent pas de", CAHIER)


if __name__ == "__main__":
    unittest.main()
