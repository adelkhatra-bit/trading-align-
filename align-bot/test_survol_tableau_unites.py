"""Survol du tableau du bas (v12.2.45) : chaque case explique sa lecture ligne par ligne, en français puis en anglais.

Le harnais (survol_tableau_harness.cjs) exécute le vrai code du userscript sur des infobulles au gabarit du Pine
ALIGN_MTF_PRO_v25. Ces tests vérifient les règles demandées : SHORT ou LONG dit clairement, pourcentages SHORT et LONG
(100 % intact), phrase de pression, légende des couleurs alignée sur le Pine, aucun prix, aucun ENTRÉE / SL / TP,
FR et EN séparés, déduplication et remplacement, filtre des prix des autres messages inchangé.
"""
import json
import re
import subprocess
import unittest
from pathlib import Path

RACINE = Path(__file__).resolve().parent.parent
LIVE_JS = RACINE / "docs" / "live" / "align-bande-live.user.js"
PINE = RACINE / "align-bot" / "pine" / "ALIGN_MTF_PRO_v25.pine"
HARNAIS = Path(__file__).resolve().parent / "survol_tableau_harness.cjs"

NOM_OK_PY = r"(?:\d{1,2} (?:min|heures?)|Daily|1W)"

# Mots français qui ne doivent jamais apparaître dans une ligne anglaise.
MOTS_FR_INTERDITS_EN = [
    "clôtur", "Clôture", "hausse", "baisse", "pression", "Pression", "Réponse", "ompression", "unité", "bougie",
    "aucun", "attendre", "neutre", "rouge", "jaune", "gris", "provisoire", "Ces %", "Seule", "pas encore",
    "Lecture", "incomplète", "au-dessus",
]

# Gabarit des infobulles du Pine (ALIGN_MTF_PRO_v25.pine) que la lecture du tableau utilise.
GABARIT_PINE = [
    "NON PROBABILISTE", "UT en hausse", "comprimées", " — clôture :", "va dans le sens du plan",
    "contre le plan", "pas de plan en cours", "neutre : pas encore de confirmation", "Clôture dans",
    "Compression en formation", "1W — clôture", "PLAN CONFIRMÉ", "TP1 ATTEINT",
]

# Couleurs du Pine : case d'unité (bg) et case statut (vbg0).
COULEUR_UNITE = (
    r"sq\s*\?\s*color\.rgb\(230,\s*130,\s*0\)\s*:\s*dv\s*==\s*1\s*\?\s*color\.rgb\(0,\s*140,\s*70\)"
    r"\s*:\s*dv\s*==\s*-1\s*\?\s*color\.rgb\(190,\s*30,\s*45\)\s*:\s*color\.rgb\(90,\s*90,\s*90\)"
)
COULEUR_STATUT = (
    r"zoneBas or zoneHaut\s*\?\s*color\.rgb\(170,\s*130,\s*0\)\s*:\s*planConfirmedUi and dirFig\s*==\s*1"
    r"\s*\?\s*color\.rgb\(0,\s*140,\s*70\)\s*:\s*planConfirmedUi and dirFig\s*==\s*-1"
    r"\s*\?\s*color\.rgb\(190,\s*30,\s*45\)\s*:\s*color\.rgb\(60,\s*60,\s*60\)"
)


def _lancer_harnais():
    resultat = subprocess.run(
        ["node", str(HARNAIS), str(LIVE_JS)],
        capture_output=True, text=True, timeout=120, check=False,
    )
    if resultat.returncode != 0:
        raise AssertionError("harnais en échec (code %d) : %s" % (resultat.returncode, resultat.stderr))
    return json.loads(resultat.stdout)


class SurvolTableauUnites(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.sortie = _lancer_harnais()
        cls.sc = cls.sortie["scenarios"]

    def test_type_de_lecture_par_scenario(self):
        attendu = {
            "statut_cent_baisse": "statut", "statut_cent_hausse": "statut", "statut_tout_baisse": "statut",
            "statut_tout_baisse_comprime": "statut", "statut_tout_hausse": "statut", "statut_mixte": "statut",
            "statut_plan_short_confirme": "statut", "statut_plan_oppose": "statut",
            "statut_objectif_atteint": "statut", "statut_indecis": "statut",
            "statut_incoherent": "illisible",
            "unite_hausse_plan_long": "unite", "unite_compression_contre": "unite",
            "unite_neutre_sans_plan": "unite", "unite_attente_neutre": "unite", "unite_1W": "unite",
            "unite_nom_suspect": "illisible", "illisible": "illisible", "hors_tableau": "hors_tableau",
        }
        for cle, type_attendu in attendu.items():
            with self.subTest(scenario=cle):
                self.assertEqual(self.sc[cle]["type"], type_attendu)

    def test_une_information_par_ligne_fr_et_en_en_face(self):
        for cle, sc in self.sc.items():
            if not sc["fr"]:
                continue
            with self.subTest(scenario=cle):
                self.assertEqual(len(sc["fr"]), len(sc["en"]))
                for fr, en in zip(sc["fr"], sc["en"]):
                    self.assertEqual(fr.split(" ")[0], en.split(" ")[0], (fr, en))

    def test_aucun_prix_ni_niveau_dans_les_cases(self):
        # 100 et les pourcentages sont permis ; tout nombre au-dessus de 100 serait un prix.
        for cle, sc in self.sc.items():
            for langue in ("fr", "en"):
                for ligne in sc[langue]:
                    with self.subTest(scenario=cle, ligne=ligne):
                        nombres = [int(n) for n in re.findall(r"\d+", ligne)]
                        self.assertTrue(all(n <= 100 for n in nombres), ligne)
                        self.assertIsNone(re.search(r"\b(ENTRÉE|Entrée|ENTRY|Entry|Stop|SL|TP\d?)\b", ligne), ligne)

    def test_pourcentages_short_et_long_avec_100_intact(self):
        fr = self.sc["statut_cent_baisse"]["fr"]
        en = self.sc["statut_cent_baisse"]["en"]
        self.assertIn("🔴 SHORT (baisse) : 100 %", fr)
        self.assertIn("🟢 LONG (hausse) : 0 %", fr)
        self.assertIn("🔴 SHORT (down): 100 %", en)
        self.assertIn("🟢 LONG (up): 0 %", en)
        fr_haut = self.sc["statut_tout_hausse"]["fr"]
        self.assertIn("🟢 LONG (hausse) : 78 %", fr_haut)
        self.assertIn("🔴 SHORT (baisse) : 22 %", fr_haut)

    def test_phrase_de_pression_et_reponse_claire(self):
        fr_bas = self.sc["statut_cent_baisse"]["fr"]
        self.assertIn("🔴 C'est une pression baissière visible sur toutes les unités.", fr_bas)
        self.assertIn("👉 Réponse : SHORT en lecture, pas encore le moment d'agir", fr_bas)
        fr_haut = self.sc["statut_cent_hausse"]["fr"]
        self.assertIn("🟢 C'est une pression haussière visible sur toutes les unités.", fr_haut)
        self.assertIn("👉 Réponse : LONG en lecture, pas encore le moment d'agir", fr_haut)

    def test_compression_mixte_plans_et_objectif(self):
        fr_comprime = self.sc["statut_tout_baisse_comprime"]["fr"]
        self.assertIn("🟧 Compression (orange) sur 3 unité(s) : information provisoire", fr_comprime)
        self.assertIn("🔴 C'est une pression baissière visible sur toutes les unités.", fr_comprime)
        self.assertTrue(any("Pression mixte : 4 en baisse, 6 en hausse, 1 en compression" in l
                            for l in self.sc["statut_mixte"]["fr"]))
        self.assertIn("👉 Réponse : SHORT, plan confirmé : attendre la clôture de validation",
                      self.sc["statut_plan_short_confirme"]["fr"])
        self.assertIn("👉 Réponse : lecture et plan opposés : on attend", self.sc["statut_plan_oppose"]["fr"])
        self.assertIn("👉 Réponse : premier objectif déjà atteint : ne pas agir sur ce plan",
                      self.sc["statut_objectif_atteint"]["fr"])
        self.assertIn("👉 Réponse : ni SHORT ni LONG, score indécis : on attend", self.sc["statut_indecis"]["fr"])

    def test_legende_des_couleurs_alignee_sur_le_pine(self):
        pine = PINE.read_text(encoding="utf-8")
        self.assertRegex(pine, COULEUR_UNITE)
        self.assertRegex(pine, COULEUR_STATUT)
        legende_ut = self.sortie["ts_t"]["legendeUT"][0]
        for morceau in ("🟧 orange = compression (prioritaire)", "🟩 vert = hausse clôturée",
                        "🟥 rouge = baisse clôturée", "gris = neutre"):
            self.assertIn(morceau, legende_ut)
        legende_st = self.sortie["ts_t"]["legendeST"][0]
        for morceau in ("le % ne la colore pas", "🟨 jaune = prix sur un support ou une résistance (prioritaire)",
                        "🟥 rouge = plan SHORT confirmé", "🟩 vert = plan LONG confirmé",
                        "gris = aucun plan confirmé"):
            self.assertIn(morceau, legende_st)
        self.assertNotIn("zone de retournement", legende_st)

    def test_composition_du_score_decrite_comme_dans_le_pine(self):
        pine = PINE.read_text(encoding="utf-8")
        self.assertIn("score = 0.45 * trendS + 0.30 * rsiS + 0.25 * planMomS15", pine)
        self.assertIn("pctH = math.round(50 + 50 * score)", pine)
        self.assertIn("directions, RSI, momentum M15", self.sortie["ts_t"]["pct"][0])

    def test_gabarit_pine_utilise_par_les_regex(self):
        pine = PINE.read_text(encoding="utf-8")
        for morceau in GABARIT_PINE:
            with self.subTest(morceau=morceau):
                self.assertIn(morceau, pine)

    def test_noms_des_unites_acceptes_par_la_lecture(self):
        pine = PINE.read_text(encoding="utf-8")
        ligne = next(l for l in pine.splitlines() if l.lstrip().startswith("nomsL = array.from("))
        noms = re.findall(r'"([^"]+)"', ligne)
        self.assertEqual(len(noms), 11)
        for nom in noms + ["1W"]:
            with self.subTest(nom=nom):
                self.assertIsNotNone(re.fullmatch(NOM_OK_PY, nom), nom)
        js = LIVE_JS.read_text(encoding="utf-8")
        self.assertIn(r"const NOM_OK = /^(?:\d{1,2} (?:min|heures?)|Daily|1W)$/;", js)

    def test_traductions_anglaises_sans_mot_francais(self):
        for cle, paire in self.sortie["ts_t"].items():
            with self.subTest(texte=cle):
                self.assertEqual(len(paire), 2)
                fr, en = paire
                self.assertTrue(fr.strip() and en.strip())
                for mot in MOTS_FR_INTERDITS_EN:
                    self.assertNotIn(mot, en, cle)
                self.assertIsNone(re.search(r"\bsens\b", en), cle)

    def test_masquage_des_prix_sans_toucher_aux_cases(self):
        for controle, valeur in self.sortie["masquage"].items():
            with self.subTest(controle=controle):
                self.assertTrue(valeur)

    def test_deduplication_et_remplacement(self):
        d = self.sortie["dedoublonnage"]
        self.assertEqual(d["itemsPremiere"], self.sc["statut_cent_baisse"]["items"])
        self.assertEqual(d["itemsMemeLecture"], 0)
        self.assertEqual(d["itemsApresB"], self.sc["statut_cent_hausse"]["items"])

    def test_autres_messages_gardent_le_filtre_des_prix(self):
        self.assertTrue(self.sortie["defaut"]["masqueDefaut"])

    def test_observateur_explique_le_tableau_avant_le_teaser(self):
        js = LIVE_JS.read_text(encoding="utf-8")
        self.assertIn("function montrer(texte, bulle, fois, couleur, devant, source, texteEN, texteVerifie) {", js)
        bloc = js[js.index("  // TABLEAU_SURVOL_BEGIN"):js.index("  // TABLEAU_SURVOL_END")]
        self.assertIn("l => montrer(l[0], false, 1, 'proche', false, 'survol', l[1], true)", bloc)
        self.assertNotIn("EN.push", bloc)
        self.assertNotIn("EN.unshift", bloc)
        self.assertLess(js.index("if (tableau) { tsExpliquer(tableau); return; }"),
                        js.index("montrer(teaserLigne(ligne)"))


if __name__ == "__main__":
    unittest.main()
