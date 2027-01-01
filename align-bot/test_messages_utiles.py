"""Adel, 28 décembre 14 h 46 : « s'il n'y a pas d'entrée, pourquoi il y a besoin d'avoir un message ? » BTC et or, achat et vente."""
import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parent))
import test_parcours_entree as parcours

PINE = (Path(__file__).parent / "pine" / "ALIGN_TABLEAU.pine").read_text(encoding="utf-8")
CAS = (("CRYPTO:BTCUSD", "BTCUSD", "SHORT", "VENTE (short)", 48361.4, 48553.7), ("CRYPTO:BTCUSD", "BTCUSD", "LONG", "ACHAT (long)", 47576.31, 47779.03),
       ("FOREXCOM:XAUUSD", "XAUUSD", "SHORT", "VENTE (short)", 3615.04, 3622.45), ("FOREXCOM:XAUUSD", "XAUUSD", "LONG", "ACHAT (long)", 3581.01, 3589.6))
BLOQUE = ("la 4 h est CONTRE, pas d'entree tant qu'elle ne change pas", "zone 15 min a surveiller, entree seulement apres une surcharge 5 et 15 min",
          "RSI en surcharge, pas d'entree tant qu'il n'est pas revenu")
LIBRE = "filtre valide, j'attends le rebond confirme"


import align_tableau_source as src


class Utiles(parcours.ParcoursEntree):
    def zone(self, tk, m, sens, mot, bas, haut, minute, ref, avis, touchee=False):
        self.alerte("ZONE_APPROCHEE", tk, self.T0 + minute * 60_000, sens=sens, scenario=ref, zone_low=bas, zone_high=haut, texte=(
            f"{'👆 ZONE TOUCHEE' if touchee else '🎯 ZONE PROCHE'} — {mot} — {m}{' · Etat  zone touchee' if touchee else ''} · Zone  {bas} - {haut}   (15 min) · Entree visee  {haut if sens == 'LONG' else bas}   (bord de la zone)"
            f" · SL prevu  1.00 · Prix  2.00, a 0.00 de la zone · Avis  {avis} · Ce n'est PAS une entree : attends ENTRY READY."))

    def info(self, tk, sens, minute, ref, texte):
        self.alerte("PREPARATION", tk, self.T0 + minute * 60_000, sens=sens, scenario=ref, texte=texte + " · Information seulement, attends ENTRY READY.")

    def test_rien_quand_aucune_entree_n_est_possible(self):
        for n, (tk, m, sens, mot, bas, haut) in enumerate(CAS):
            for k, avis in enumerate(BLOQUE):
                for touchee in (False, True):
                    self.zone(tk, m, sens, mot, bas, haut, 1 + n * 10 + k, f"{'BTC' if 'BTC' in m else 'OR'}-261228-1{n}{k}{int(touchee)}", avis, touchee)
            for texte in (f"👀 TRAIT CASSE, SANS ENTREE — {m}  {mot}", f"👀 RETOUR SUR LE DERNIER SOMMET — {m}", f"❌ ZONE CASSEE, VENTE ANNULEE — {m}"):
                self.info(tk, sens, 5 + n * 10, f"{'BTC' if 'BTC' in m else 'OR'}-261228-1{n}09", texte)
        self.assertEqual(self.envois, [])

    def test_pre_alerte_utile_puis_annulation_de_la_meme_zone_seulement(self):
        for n, (tk, m, sens, mot, bas, haut) in enumerate(CAS):
            avant, ref = len(self.envois), f"{'BTC' if 'BTC' in m else 'OR'}-261228-120{n}"
            self.zone(tk, m, sens, mot, bas, haut, 1 + n * 20, ref, LIBRE)
            self.assertEqual(len(self.envois), avant + 1, m + sens)
            self.assertIn("PRÉ-ALERTE", self.envois[-1])
            self.info(tk, sens, 5 + n * 20, ref[:-4] + "0004", f"❌ ZONE CASSEE, ACHAT ANNULE — {m}")
            self.assertEqual(len(self.envois), avant + 1)
            self.info(tk, sens, 6 + n * 20, ref, f"❌ ZONE CASSEE, ACHAT ANNULE — {m}")
            self.assertEqual(len(self.envois), avant + 2)

    def test_filtre_valide_autorise_la_prealerte_et_un_filtre_bloquant_la_refuse(self):
        base = {"evenement": src.ZONE_APPROCHEE, "texte": "🎯 ZONE PROCHE — BTCUSD · Avis  filtre valide, j'attends le rebond confirme"}
        self.assertFalse(src.sans_entree_possible({}, base))
        bloque = dict(base, texte="🎯 ZONE PROCHE — BTCUSD · Avis  la 4 h est CONTRE, pas d'entree")
        self.assertTrue(src.sans_entree_possible({}, bloque))

    def test_les_textes_reconnus_sont_ceux_du_graphique(self):
        for x in BLOQUE + (LIBRE, "❌ ZONE CASSEE, "):
            self.assertIn(x, PINE)

    def test_deux_alertes_de_la_64_conservees_chacune_avec_sa_case(self):
        """Adel, 1er janvier 2027 : ne supprimer aucune alerte, des cases indépendantes. Remplace le retrait du 28 décembre 18 h 37."""
        for case, garde, texte in (("voirRetour", "if voirRetour and not na(reN)\n", "👀 RETOUR SUR LE DERNIER "),
                                   ("voirTrait", "if voirTrait and (nCasse or pCasse)\n", "👀 TRAIT CASSE, SANS ENTREE — ")):
            self.assertRegex(PINE, rf"(?m)^{case} +?= input\.bool\(true, ")
            self.assertEqual(PINE.count(garde), 1)
            self.assertIn(texte, PINE.split(garde)[1].split("alert(")[0])
            self.assertEqual(len(__import__("re").findall(rf"\b{case}\b", PINE)), 2)      # sa case et son message, rien d'autre
        moteur = PINE.split("f_moteur() =>")[1].split("Etat lu =")[0]
        for x in ("f_retourExt", "nCasse", "pCasse", "voirRetour", "voirTrait"):      # information : aucune entrée ne les lit
            self.assertNotIn(x, moteur)


class GrisSilencieux(unittest.TestCase):
    """Adel, 28 décembre 18 h 37 : « on devrait recevoir les notifications et les bips uniquement quand elles s'allument »."""
    def test_approche_et_contact_exigent_une_zone_allumee(self):
        self.assertIn("f_allumee(int s, int rg) => s != 0 and not na(rg) and not f_surchauffe(s, rsi5, rsi15) and not f_eteinte(array.get(zt, rg), s)", PINE)
        self.assertIn("not enPos and not gOn and f_allumee(arrSens, arrRang)", PINE)
        self.assertIn("bool allumee = f_allumee(pS, f_rangProche(pB, pH, pS))", PINE)
        self.assertIn("pGris := not allumee", PINE)      # touchée en gris, puis allumée : le message part à ce moment-là
        self.assertIn("if f_allumee(tS, rAl) and", PINE)      # le bloc ne s'éclaire pas s'il est gris

    def test_informations_sans_entree_allumees_comme_en_v64_avec_leur_case(self):
        self.assertIn('voirInfos  = input.bool(true, ', PINE)
        self.assertIn("if sens4 != 0 and voirInfos\n", PINE)
        self.assertEqual(PINE.count("if voirInfos and "), 2)      # zone de retournement, zone ou vide de prix cassé
        self.assertIn("if bonneUT and refusNeuf and (voirInfos or nz(gSens[1]) != 0)", PINE)
        self.assertIn("pCassee  := not na(f_annonceLe(pB, pH)) ? pS : 0", PINE)

    def test_plan_seulement_pres_de_l_entree_jamais_apres_le_tp_1(self):
        def visible(cote, prix, bord, tp1, portee):
            return cote * (prix - bord) <= min(portee, abs(tp1 - bord))
        self.assertFalse(visible(-1, 3587.0, 3596.17, 3589.40, 3.0))      # son écran de 18 h 37
        self.assertTrue(visible(-1, 3593.2, 3596.17, 3589.40, 3.0))
        self.assertTrue(visible(1, 47910.0, 47866.92, 48010.0, 50.0))
        self.assertFalse(visible(1, 47930.0, 47866.92, 48010.0, 50.0))


class Tendance(unittest.TestCase):
    def test_zone_15_min_dans_le_sens_de_la_1_h_et_du_jour(self):
        moteur = PINE.split("f_moteur() =>")[1].split("Etat lu =")[0]
        self.assertIn("int dTend = nz(d60) == nz(dD) ? nz(d60) : 0", moteur)
        self.assertEqual(moteur.count("(f_utEntree(array.get(solT, x), zs, tVendu, tAchete) or dTend == zs)"), 2)
        self.assertEqual(moteur.count("nz(d240) != -zs"), 2)      # la 4 h contre interdit toujours
        self.assertIn("or nz(d60) == cote and nz(dD) == cote", PINE)      # l'écran et les messages suivent la même règle


class ZonesAllumees(unittest.TestCase):
    """Adel, 28 décembre 17 h 37 : « quand la surcharge va s'allumer, la zone s'allumera pour dire que ça y est »."""

    def test_eteinte_tant_qu_aucune_entree_n_est_possible_achat_et_short(self):
        self.assertIn("f_eteinte(int ut, int cote) => vSens != 0 or nz(d240) == -cote or not f_zoneEntree(ut, cote)", PINE)
        self.assertLess(PINE.index("f_zoneEntree(int ut"), PINE.index("f_eteinte(int ut"))      # Pine lit de haut en bas
        self.assertLess(PINE.index("f_eteinte(int ut"), PINE.index("f_eteinte(array.get(zt, x), role)"))
        for x in ("f_eteinte(array.get(zt, x), role) ? color.new(color.gray, 88)", "bool eteinte = f_eteinte(t, cote)", "f_eteinte(achTouches, 1) ? color.gray : color.lime", "f_eteinte(shoTouches, -1) ? color.gray : color.red"):
            self.assertEqual(PINE.count(x), 1, x)


if __name__ == "__main__":
    unittest.main()
