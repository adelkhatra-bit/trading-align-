"""Entree apres deux meches sur la zone (Adel, 27 decembre). Meme automate que le graphique, rejoue sur le cas de la nuit."""
import pathlib
import re
import unittest

PINE = (pathlib.Path(__file__).resolve().parent / "pine" / "ALIGN_TABLEAU.pine").read_text(encoding="utf-8")
BLOC = PINE.split("// DEUX MECHES.")[1].split("    [solBas0, solHaut0] = f_solide(")[0]


def rejoue(meches, zone, sens=1, atr=120.0, rsi=(44, 42), d240=1):
    """meches : (minute, prix, part de la bougie). Rend (minute, entree) ou None."""
    b, h = zone
    n, niveau, debut = 0, None, None
    for minute, prix, part in meches:
        pres = b <= prix <= h + .6 * atr if sens == 1 else b - .6 * atr <= prix <= h
        if not pres or part < .3 or d240 == -sens:
            continue
        if n and abs(prix - niveau) <= .25 * atr and minute - debut <= 240:
            n, niveau = n + 1, (min if sens == 1 else max)(niveau, prix)
        else:
            n, niveau, debut = 1, prix, minute
        if n >= 2 and (max(rsi) <= 50 if sens == 1 else min(rsi) >= 50):
            return minute, round(niveau + sens * .1 * atr, 2)
    return None


class DeuxMeches(unittest.TestCase):
    ZONE = (48930.0, 49050.0)
    NUIT = [(200, 49112.0, .5), (220, 49105.0, .5), (241, 49110.0, .5)]

    def test_le_cas_de_la_nuit_donne_l_entree_a_la_deuxieme_meche(self):
        self.assertEqual(rejoue(self.NUIT, self.ZONE), (220, 49117.0))

    def test_une_seule_meche_ne_suffit_pas(self):
        self.assertIsNone(rejoue(self.NUIT[:1], self.ZONE))

    def test_rsi_trop_haut_ou_4_h_contre_refuse(self):
        self.assertIsNone(rejoue(self.NUIT, self.ZONE, rsi=(58, 45)))
        self.assertIsNone(rejoue(self.NUIT, self.ZONE, d240=-1))

    def test_loin_de_la_zone_ou_niveaux_differents(self):
        self.assertIsNone(rejoue([(1, 49300.0, .5), (9, 49301.0, .5)], self.ZONE))
        self.assertIsNone(rejoue([(1, 49110.0, .5), (9, 48990.0, .5)], self.ZONE))

    def test_vente_en_miroir(self):
        self.assertEqual(rejoue([(1, 49950.0, .4), (9, 49955.0, .4)], (50000.0, 50120.0), sens=-1, rsi=(60, 55), d240=-1), (9, 49943.0))

    def test_le_graphique_applique_les_memes_regles(self):
        for x in ("nz(d240) != -zs", "tape <= h + 0.6 * atr15 and tape >= b : tape >= b - 0.6 * atr15 and tape <= h", ">= 0.3 * ampleur3",
                  "math.abs(tape - mP) <= 0.25 * atr15 and time - mT <= 4 * 3600000", "mN >= 2 and rsiOk and time - mPris > 4 * 3600000",
                  "<= 50 : math.min(nz(rsi5, 50), nz(rsi15, 50)) >= 50", "barstate.isconfirmed"):
            self.assertIn(x, BLOC)
        self.assertNotIn("pEnt := cX", PINE)      # depuis le 27 decembre, l'entree reste a la cloture de confirmation

    def test_une_ligne_par_duree_avec_couleurs(self):
        """Adel, 27 decembre : une ligne par duree, vert en haut, rouge en bas, orange si indecis ou en retournement."""
        entete = PINE.split("string entete = str.replace(raison")[1].split("string ligneContrats")[0]
        self.assertEqual(entete.count("\\n"), 2)      # 13 h, 28 décembre : la parenthèse passe à la ligne
        noms = re.findall(r'\n    f_duree\((\d+), "([^"]+)", "([^"]+)"', PINE)
        self.assertEqual([(int(n), x) for n, x, _ in noms], list(enumerate(("1 min", "3 min", "5 min", "15 min", "1 h", "4 h", "Jour", "Semaine"), 3)))
        self.assertIn("doute or v == 0 ? #ffa726 : v > 0 ? #00e676 : #ff5252", PINE)
        self.assertIn("d == 1 and v < 50 or d == -1 and v > 50", PINE)
        for nom in ("ligneSens", "ligneMicro"):          # utilisee ailleurs (texte Telegram) : jamais sans sa definition
            if re.search(rf"\b{nom}\b", PINE):
                self.assertIn(f"string {nom} =", PINE)
        # 28 décembre, 15 h 54 : « vert, le marché va monter ; rouge, le marché va shorter ». Même code pour le retournement et la surcharge.
        self.assertIn('v >= 70 ? "▼ TROP HAUT " : v <= 30 ? "▲ TROP BAS " : v > 50 ? "▲ " : "▼ "', PINE)
        self.assertIn("nz(rt) < 99.5 ? 0 : v < 50 ? 1 : -1)", PINE)
        self.assertIn("#ffa726, v <= 30 ? 1 : v >= 70 ? -1 : 0)", PINE)
        self.assertIn("pret != 0 ? f_teinte(pret, false)", PINE)
        self.assertIn('(d240 == -cote ? "\\n4 h contre : pas d\'entree" : f_zoneEntree(n, cote) ? ""', PINE)      # 16 h 24 : « qu'est-ce qu'on attend ? »
        self.assertIn("f_fleche(v > 50 == nz(rt) < 99.5 ? 1 : -1)", PINE)      # allumé, la flèche montre le retournement attendu
        self.assertEqual([u for _, _, u in noms], ["1", "3", "5", "15", "60", "240", "D", "W"])

    def test_aucun_nom_de_fonction_en_double(self):
        """TradingView refuse le script si un nom deja pris est redefini (vu le 27 decembre sur f_couleur)."""
        noms = re.findall(r"^(f_\w+)\(.*\) *=>", PINE, re.M)
        self.assertGreater(len(noms), 20)
        self.assertEqual(sorted({n for n in noms if noms.count(n) > 1}), [])

    def test_les_lignes_de_prix_ne_se_chevauchent_pas(self):
        self.assertIn("int DECAL = 10", PINE)
        rangs = [int(x) for x in re.findall(r"\n +f_(?:ligne|face)\((\d+),", PINE)]
        self.assertEqual(len(rangs), len(set(rangs)))
        self.assertGreater(min(rangs) + 10, 10)         # apres la derniere duree
        self.assertLess(max(rangs) + 10, 26)            # dans le tableau
        self.assertIn("table.new(position.bottom_left, 6, 26", PINE)
        self.assertIn("table.clear(t, 0, 0, 5, 25)", PINE)

    def test_pourcentage_de_retournement_du_rsi(self):
        """Adel : « a 100 %, le RSI est sur le point de se retourner », sur toutes les durees. Affichage seulement."""
        bloc = PINE.split("f_retour(float x) =>")[1].split("f_dir() =>")[0]
        self.assertIn("(x - 50) / (nivH - 50) * 100 : (50 - x) / (50 - nivB) * 100", bloc)
        self.assertIn("math.min(100,", bloc)
        for rt in ("etat.rt1", "rt3", "etat.rt5", "etat.rt15", "etat.rt60", "etat.rt240", "etat.rtJ", "rtW"):
            self.assertRegex(PINE, r'f_duree\(\d+, "[^"]+", "[^"]+", [^\n]*, ' + re.escape(rt) + ", ")
        moteur = PINE.split("f_moteur() =>")[1].split("Etat lu =")[0]
        for rt in ("rt1", "rt5", "rt15", "rt60", "rt240", "rtJ"):      # lus puis transmis, jamais utilises pour decider
            self.assertEqual(len(re.findall(rf"\b{rt}\b", moteur)), 2, rt)

    def test_bougie_et_compte_a_rebours_sur_chaque_duree(self):
        """Adel : « les clotures en temps reel dans les differentes unites », comme le 00:56 a cote du prix."""
        fins = dict(re.findall(r'\n    f_duree\(\d+, "([^"]+)", [^\n]*, (nz\([\w.]+\))\)', PINE))
        self.assertEqual({n: re.search(r"bg(\w+)", f).group(1) for n, f in fins.items()},
                         {"1 min": "1", "3 min": "3", "5 min": "5", "15 min": "15", "1 h": "60", "4 h": "240", "Jour": "J", "Semaine": "W"})
        self.assertIn("(time_close(ut) - timenow) / 1000", PINE)
        self.assertIn("table.cell(t, 5, r, f_reste(ut)", PINE)
        moteur = PINE.split("f_moteur() =>")[1].split("Etat lu =")[0]
        for u in ("1", "5", "15", "60", "240", "J"):      # lus puis transmis, jamais utilises pour decider
            self.assertEqual(len(re.findall(rf"\bbg{u}\b", moteur)), 2, u)

    def test_topstep_en_face_de_tradingview(self):
        self.assertIn('f_face(1, "", "TradingView", titreTop)', PINE)
        for a, b in (('3, "Entree"', "f_topMoi(aEnt)"), ('4, "Stop"', "f_topMoi(aStop)"), ('5, "TP 1"', "f_topMoi(aObj1)"),
                     ('6, "TP 2"', "f_topMoi(aObj2)"), ('7, "TP 3"', "f_topMoi(aObj3)")):
            ligne = next(l for l in PINE.splitlines() if "f_face(" + a in l)
            self.assertTrue(ligne.rstrip().endswith(b + ")"), ligne)
        self.assertNotIn("— TOPSTEP", PINE)

    def test_prix_tape_a_la_main_ne_touche_ni_moteur_ni_alertes(self):
        moteur = PINE.split("f_moteur() =>")[1].split("Etat lu =")[0]
        alertes = PINE.split("───── alertes ─")[1]
        for nom in ("monPrixOk", "f_topMoi", "voirTop"):
            self.assertNotIn(nom, moteur)
            self.assertNotIn(nom, alertes)
        self.assertIn("sensReel != 0 and monEntree > 0", moteur)      # sans sens choisi, le prix tape ne cree aucune position
        self.assertEqual(PINE.count("Mon prix d'entree TopStep"), 1)  # un seul reglage, pas de doublon

    def test_prix_oublie_d_un_ancien_trade_est_ignore(self):
        self.assertIn("math.abs(monEntree - attendu) <= (na(ecartTop) ? 0.03 * aEnt : math.abs(aEnt - aStop))", PINE)
        self.assertIn("ton prix trop loin", PINE)


if __name__ == "__main__":
    unittest.main()
