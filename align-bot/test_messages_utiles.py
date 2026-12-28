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
LIBRE = "rien ne bloque, j'attends le rebond confirme"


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

    def test_les_textes_reconnus_sont_ceux_du_graphique(self):
        for x in BLOQUE + (LIBRE, "👀 TRAIT CASSE, SANS ENTREE", "👀 RETOUR SUR LE DERNIER ", "❌ ZONE CASSEE, "):
            self.assertIn(x, PINE)


class Tendance(unittest.TestCase):
    def test_zone_15_min_dans_le_sens_de_la_1_h_et_du_jour(self):
        moteur = PINE.split("f_moteur() =>")[1].split("Etat lu =")[0]
        self.assertIn("int dTend = nz(d60) == nz(dD) ? nz(d60) : 0", moteur)
        self.assertEqual(moteur.count("(f_utEntree(array.get(solT, x), zs, tVendu, tAchete) or dTend == zs)"), 2)
        self.assertEqual(moteur.count("d4 != -zs"), 2)      # le frein 4 h, tenu par un seul interrupteur
        self.assertIn("or nz(d60) == cote and nz(dD) == cote", PINE)      # l'écran et les messages suivent la même règle


class Frein4h(unittest.TestCase):
    """Adel, 28 décembre 17 h : « faire en sorte que la 4 heures ne freine plus »."""

    def test_un_seul_interrupteur_pour_le_moteur_le_dessin_et_les_messages(self):
        code = "\n".join(l.split("//")[0] for l in PINE.split("\n"))
        self.assertEqual(code.count("bool frein4 = estBtc\n"), 1)      # or sans frein, BTC avec
        self.assertEqual(code.count("int d4 = frein4 ? nz(d240) : 0"), 2)      # moteur et affichage : même règle
        for oublie in ("nz(d240) != -zs", "nz(d240) == -cS", "nz(d240) == -cz", "nz(d240) == -sz", "nz(d240) == -tS", "nz(d240) != -cote", "nz(d240) != cote"):
            self.assertNotIn(oublie, code)
        self.assertEqual(code.count("d15, d60, d4, corps15, zb"), 2)      # le dernier contrôle avant le plan ne remet pas le frein
        self.assertNotIn("d15, d60, d240, corps15, zb", code)


if __name__ == "__main__":
    unittest.main()
