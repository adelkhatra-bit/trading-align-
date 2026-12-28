"""Adel, 28 décembre : « Memory limits exceeded » en rejeu BTC. Les pivots ne sont plus recopiés en entier à chaque changement."""
import random
import re
import unittest
from pathlib import Path

PINE = (Path(__file__).parent / "pine" / "ALIGN_TABLEAU.pine").read_text(encoding="utf-8")
PIV = PINE.split("f_piv() =>")[1].split("f_closes() =>")[0]


def rejoue(graine, limite, age):
    """La nouvelle forme (base commune, k sortis, derniers) doit redonner la copie complète, dans le même ordre."""
    r = random.Random(graine)
    p, j, base, k, v, debut = [], [], None, 0, None, r.randint(0, 900)
    for t in range(2000):
        jour = t // 20
        for _ in range(2):
            if r.random() < .12:
                p.append(r.randint(1, 900)); j.append(jour); v = None
        while len(p) > limite or (p and j[0] < jour - age):
            p.pop(0); j.pop(0); k += 1; v = None
        if t >= debut:
            if v is None:
                n = -1 if base is None else len(base[0]) - k
                if n < 0 or len(p) - n > 60:
                    base, k, n = (p[:], j[:]), 0, len(p)
                v = (base, k, p[n:], j[n:])
            yield (p, j), (v[0][0][v[1]:] + v[2], v[0][1][v[1]:] + v[3])


class MemoirePivots(unittest.TestCase):
    def test_memes_listes_que_la_copie_complete(self):
        for graine in range(6):
            for limite, age in ((600, 5000), (150, 60), (30, 3), (600, 1)):
                for attendu, obtenu in rejoue(graine, limite, age):
                    self.assertEqual(attendu, obtenu)

    def test_le_script_suit_cette_forme(self):
        self.assertIn("int n = na(bp) ? -1 : array.size(bp) - k", PIV)
        self.assertIn("if n < 0 or array.size(p) - n > 60", PIV)
        self.assertIn("v := Piv.new(bp, bj, k, f_part(p, n), f_part(j, n))", PIV)
        self.assertEqual(PIV.count("array.copy("), 2)
        self.assertEqual(len(re.findall(r"^    Piv \w+ = request\.security\(", PINE, re.M)), 7)
        self.assertEqual(len(re.findall(r"f_verse\(prix, jour, \w+\)", PINE)), 7)

    def test_listes_du_plan_prevu_seulement_sur_la_derniere_bougie(self):
        for nom in ("prS", "pr1", "pr2", "pr3"):
            self.assertIn(f"array<float> {nom} = barstate.islast ? array.new<float>() : na", PINE)


if __name__ == "__main__":
    unittest.main()
