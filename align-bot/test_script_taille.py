"""28 décembre, 0 h 30 : la version -38 a vidé l'écran d'Adel. TradingView refusait le script (101 326 unités pour 100 256 permises), et le
contrôle de syntaxe ne le voit pas. Compte approché : 30 007 mots pour la version -37 acceptée, 30 407 pour la -38 refusée."""
import re
import unittest
from pathlib import Path

PINE = (Path(__file__).parent / "pine" / "ALIGN_TABLEAU.pine").read_text(encoding="utf-8")


def mots(source):
    code = "\n".join(l for l in source.split("\n") if not l.strip().startswith("//"))
    code = re.sub(r"//.*", "", re.sub(r'"(?:\\.|[^"\\])*"', '"S"', code))
    return len(re.findall(r'"S"|[A-Za-z_][\w.]*|\d+\.?\d*|:=|=>|==|!=|<=|>=|\S', code))


class Taille(unittest.TestCase):
    def test_le_script_tient_dans_la_limite_de_tradingview(self):
        from pine_construire import construire      # ce qui s'installe : le script allege de sa bibliotheque de calculs
        self.assertLessEqual(mots(construire(PINE)[0]), 29900, "trop long : TradingView refuserait ALIGN TABLEAU et l'ecran se viderait")

    def test_l_ancien_message_inatteignable_est_retire_l_arrivee_reste(self):
        self.assertNotIn("zoneApprochee", PINE)
        self.assertNotIn("MARCHE INDECIS", PINE)
        self.assertIn("if zoneArrivee\n", PINE)
        self.assertIn('f_jbase("ZONE_APPROCHEE")', PINE)


class TableauPreEntree(unittest.TestCase):
    def test_les_prix_prevus_sont_dans_le_tableau_avec_topstep(self):
        """Adel, 28 décembre : « quand il donne la pré-entrée, pourquoi il n'envoie pas les prix sur TopStep sur le tableau »."""
        bloc = PINE.split("float np = array.get(nivPr, i)")[1].split("line.new(")[0]
        for x in ('table.cell_set_text(t, 1, i + 3 + DECAL, f_px(np))', 'table.cell_set_text(t, 3, i + 3 + DECAL, f_top(np))', '" prevu"'):
            self.assertIn(x, bloc)
        garde = PINE.split("float np = array.get(nivPr, i)")[0].rsplit("    if voirZones and solide", 1)[1]
        self.assertTrue(garde.startswith(" and vSens == 0 and not gOn"))      # jamais par-dessus une vraie position


if __name__ == "__main__":
    unittest.main()
