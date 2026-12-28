"""BTC : les seules zones sont le dernier vrai haut et le dernier vrai bas de la 4 h, de la 1 h et de la 15 min."""
import pathlib
import re
import unittest

import align_tableau_source as src
from test_prealerte_utile import recu

PINE = (pathlib.Path(__file__).resolve().parent / "pine" / "ALIGN_TABLEAU.pine").read_text(encoding="utf-8")
MOTEUR = PINE.split("\nf_moteur() =>\n")[1].split("\nEtat lu = ")[0]


def vrais(bougies, atr=10.0, garde=False):
    """Meme automate que f_vrais, ATR constant. Rend (haut, bas, haut tenu, bas tenu)."""
    d, hi, lo, H, L = 0, None, None, [], []
    for h, b, c in bougies:
        if hi is None:
            hi, lo = h, b
            continue
        H = [x for x in H if c <= x + .5 * atr]
        L = [x for x in L if c >= x - .5 * atr]
        if d >= 0:
            hi = max(hi, h)
        if d <= 0:
            lo = min(lo, b)
        if d >= 0 and hi - b >= 3 * atr:
            H, d, lo = (H if garde else []) + [hi], -1, b
        elif d <= 0 and h - lo >= 3 * atr:
            L, d, hi = (L if garde else []) + [lo], 1, h
    return H[-1] if H else None, L[-1] if L else None, bool(H), bool(L)


class VraisNiveaux(unittest.TestCase):
    MONTEE = [(100, 95, 98), (118, 98, 116), (127, 112, 126), (150, 128, 148)]

    def test_un_petit_repli_ne_fait_pas_un_vrai_plus_haut(self):
        self.assertEqual(vrais(self.MONTEE + [(149, 125, 130)]), (None, 95, False, True))

    def test_un_retour_de_trois_atr_confirme_le_plus_haut(self):
        self.assertEqual(vrais(self.MONTEE + [(149, 119, 121)])[0], 150)

    def test_une_meche_ou_quelques_points_ne_cassent_pas_la_zone(self):
        self.assertTrue(vrais(self.MONTEE + [(149, 119, 121), (170, 120, 154)])[2])

    def test_une_cloture_au_dela_de_toute_la_zone_la_casse(self):
        self.assertFalse(vrais(self.MONTEE + [(149, 119, 121), (158, 120, 156)])[2])

    def test_en_4h_le_sommet_precedent_non_casse_revient(self):
        """BTC, decembre : sommet a 200, puis un sommet plus bas a 150 qui finit casse. La resistance est de nouveau 200."""
        b = [(100, 95, 98), (200, 175, 198), (199, 100, 110), (150, 120, 148), (149, 105, 110), (165, 140, 160)]
        self.assertEqual(vrais(b, garde=True)[0], 200)
        self.assertEqual(vrais(b)[0], None)      # avant : plus aucune resistance

    def test_l_automate_du_graphique_est_le_meme(self):
        f = PINE[PINE.index("f_vrais(bool garde) =>"):PINE.index("// Bords de la zone solide")]
        for x in ("close > array.get(H, x) + 0.5 * a", "close < array.get(L, x) - 0.5 * a", "if not garde\n                array.clear(H)", "hi - low >= 3.0 * a", "high - lo >= 3.0 * a",
                  "[vh[1], vl[1], a[1], okH[1], okL[1]]"):
            self.assertIn(x, f)


class UneSeuleSource(unittest.TestCase):
    def test_trois_unites_et_bougies_terminees(self):
        self.assertEqual(re.findall(r'"(\d+)",\s+f_vrais\((\w+)\), lookahead=barmerge\.lookahead_on', MOTEUR),
                         [("240", "true"), ("60", "false"), ("15", "false")])

    def test_les_zones_dessinees_sont_celles_de_l_entree(self):
        self.assertIn("f_solide(m1Sens, m1Ext, solB, solH, solR)", MOTEUR)
        for a, b in (("zb", "solB"), ("zh", "solH"), ("zt", "solT")):
            self.assertIn(f"array.copy(solide ? {b} : {a})", MOTEUR)
        self.assertIn("array<int> zr = vives ? array.copy(solR) : na\n    if vives and not solide", MOTEUR)

    def test_le_tableau_ne_lit_plus_les_petites_zones_sur_btc(self):
        self.assertIn('solide ? "Achat / short" : grise ?', PINE)
        self.assertIn(": solide ? prochesBtc : grise ?", PINE)

    def test_btc_n_entre_que_depuis_une_zone_solide(self):
        entree = next(l for l in MOTEUR.splitlines() if l.strip().startswith("bool m1Entre ="))
        self.assertIn("solide ?", entree)
        self.assertIn("and cNeuf", entree)      # cNeuf ne part que d'une zone de solB / solH
        self.assertIn("float b = array.get(solB, x)", MOTEUR)

    def test_la_4_h_contre_refuse_toujours(self):
        self.assertIn("else if nz(x240) == -s\n            m := \"la 4 h est contre\"", PINE)


class Alertes(unittest.TestCase):
    def test_btc_sans_approche_entre_deux_et_4_h_contre_annoncee_comme_telle(self):
        self.assertNotIn("zoneApprochee", PINE)
        self.assertNotIn("not (solide and nz(d240) == -arrSens)", PINE)      # 27 decembre 15 h 33 : prevenu meme quand la 4 h est contre
        self.assertIn('nz(d240) == -sz ? "la 4 h est CONTRE, pas d\'entree tant qu\'elle ne change pas"', PINE)
        self.assertIn('nz(d240) == -tS ? "la 4 h est en " + (tS == 1 ? "BAISSE" : "HAUSSE") + "\\n(attend', PINE)

    def test_le_message_dit_comment_on_entre(self):
        m = "\n".join(src.lignes_message(recu(0, sens="LONG", zone_low=48551.0, zone_high=48704.0, texte=(
            "🎯 ARRIVEE SUR ZONE — ACHAT (long) — BTCUSD · Zone  48551.00 - 48704.00   (15 min) · "
            "Declencheur  rebond confirme en 5 min, parti de cette zone · Prix  48720.00, a 16.00 de la zone · "
            "Unites  5m ▼ · RSI  5 min 41, 15 min 47 · Avis  rien ne bloque, j'attends le rebond confirme"))))
        self.assertIn("Zone : 48551.00 - 48704.00 (15 min)", m)
        self.assertIn("Déclencheur : rebond confirm", m)
        self.assertNotIn("rebonds)", m)


if __name__ == "__main__":
    unittest.main()
