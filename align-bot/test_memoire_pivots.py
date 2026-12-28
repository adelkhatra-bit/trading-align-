"""Adel, 28 décembre : « Memory limits exceeded » en rejeu BTC. Les zones ne sont recalculées que si un pivot ou l'ATR a changé."""
import random
import re
import unittest
from pathlib import Path

PINE = (Path(__file__).parent / "pine" / "ALIGN_TABLEAU.pine").read_text(encoding="utf-8")
PIV = PINE.split("f_piv() =>")[1].split("f_closes() =>")[0]
CALCUL = PINE.split("bool refaire = false")[1].split("nz_ = array.size(zb)")[0]


def zones(listes, atr):
    p = sorted(x for l in listes for x in l)
    out, i = [], 0
    while i < len(p):
        debut, n = p[i][0], 0
        jours = set()
        while i < len(p) and p[i][0] - debut <= atr:
            fin = p[i][0]; jours.add(p[i][1]); n += 1; i += 1
        if len(jours) >= 2 or n >= 3:
            out.append((debut, fin, n))
    return out


class MemoirePivots(unittest.TestCase):
    def test_ne_pas_recalculer_donne_les_memes_zones(self):
        evites = 0
        for graine in range(8):
            r = random.Random(graine)
            listes, compte, atr = [[] for _ in range(7)], [0] * 7, 5.0
            vu, gardees = None, []
            for pas in range(600):
                for u in range(7):
                    if r.random() < .2 / (u + 1):
                        listes[u].append((r.randint(1, 900), pas // 40)); compte[u] += 1
                    while len(listes[u]) > 40 or (listes[u] and listes[u][0][1] < pas // 40 - 8):
                        listes[u].pop(0); compte[u] += 1
                if pas % 3 == 0:
                    atr = max(1.0, round(atr + r.uniform(-.5, .5), 2))
                if (sum(compte), atr) != vu or not gardees:
                    vu, gardees = (sum(compte), atr), zones(listes, atr)
                else:
                    evites += 1
                self.assertEqual(gardees, zones(listes, atr))
        self.assertGreater(evites, 800)

    def test_tout_changement_de_liste_est_compte(self):
        self.assertEqual(PIV.count("c += 1"), PIV.count("array.push(p, ") + PIV.count("array.shift(p)"))
        self.assertIn("v := Piv.new(array.copy(p), array.copy(j), c)", PIV)
        self.assertIn("refaire := n != pvN or atr15 != pvA or array.size(zb) == 0", CALCUL)
        self.assertEqual(len(re.findall(r"^    Piv \w+ = request\.security\(", PINE, re.M)), 7)

    def test_listes_provisoires_reutilisees(self):
        self.assertNotIn("array.new<", CALCUL)
        for nom in ("prix", "jour", "jours"):
            self.assertIn(f"array.clear({nom})", CALCUL)

    def test_listes_du_plan_prevu_seulement_sur_la_derniere_bougie(self):
        for nom in ("prS", "pr1", "pr2", "pr3"):
            self.assertIn(f"array<float> {nom} = barstate.islast ? array.new<float>() : na", PINE)


if __name__ == "__main__":
    unittest.main()
