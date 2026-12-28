"""Adel, 27 décembre 22 h 24 : pré-alerte avec une entrée à 49 363, un TP 1 à 49 583 et un trait de validation à 49 827."""
import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parent))
import align_tableau_source as src

SURCHARGE = "zone 15 min a surveiller, entree seulement apres une surcharge 5 et 15 min"
LIBRE = "rien ne bloque, j'attends le rebond confirme"
CONTRE = "la 4 h est CONTRE, pas d'entree tant qu'elle ne change pas"


def message(sens, bas, haut, sl, tps, trait, avis, marche="BTC", etat=""):
    achat = sens == "LONG"
    brut = (f"🎯 ARRIVEE SUR ZONE — {'ACHAT (long)' if achat else 'VENTE (short)'} — X{etat}\nZone  {bas} - {haut}   (15 min)\nEntree visee  {haut if achat else bas}   (bord de la zone)\nSL prevu  {sl}"
            f"\nTP 1 prevu  {tps[0]}\nTP 2 prevu  {tps[1]}\nTP 3 prevu  {tps[2]}\nTopStep  entree 1, SL 1, TP 1 / 1 / 1\nDeclencheur  valide si cloture 1 min {'au-dessus de' if achat else 'sous'} {trait}, entree a la cloture de cette bougie"
            f"\nPrix  1, a 1 de la zone\nUnites  5m ▼\nAvis  {avis}\nCe n'est PAS une entree : attends ENTRY READY.")
    return "\n".join(src._lignes_message({"evenement": "ZONE_APPROCHEE", "marche": marche, "sens": sens, "zone_low": float(bas), "zone_high": float(haut), "texte": brut}))


CAS = (("BTC", "LONG", "49197.27", "49363.11", "49180.68", ("49583.53", "49762.16", "49939.45"), "49827.25", "TP 2", "49400.00"),
       ("BTC", "SHORT", "50202.13", "50367.97", "50384.00", ("50000.00", "49800.00", "49600.00"), "49900.00", "TP 1", "50150.00"),
       ("GOLD", "LONG", "3603.77", "3609.49", "3602.50", ("3625.00", "3640.00", "3656.77"), "3626.10", "TP 1", "3611.00"),
       ("GOLD", "SHORT", "3656.77", "3668.48", "3669.60", ("3640.00", "3630.00", "3620.00"), "3619.00", "TP 3", "3655.00"))


class TraitTropLoin(unittest.TestCase):
    def test_trait_au_dela_des_tp_dit_clairement_btc_et_or_achat_et_vente(self):
        for m, sens, bas, haut, sl, tps, loin, tp, pres in CAS:
            with self.subTest(m=m, sens=sens):
                t = message(sens, bas, haut, sl, tps, loin, LIBRE, m)
                self.assertIn(f"⚠️ Trait de validation {loin} : au-delà du {tp}. Si l'entrée vient de ce trait, le SL et les TP seront recalculés.", t)
                for prix in (sl, *tps):
                    self.assertIn(prix, t)
                self.assertNotIn("Trait de validation", message(sens, bas, haut, sl, tps, pres, LIBRE, m))

    def test_visible_et_traduit(self):
        m, sens, bas, haut, sl, tps, loin, _, _ = CAS[0]
        t = message(sens, bas, haut, sl, tps, loin, SURCHARGE, m)
        ouvert = src.rendu_telegram(t).split("<blockquote")[0]
        self.assertIn("Trait de validation 49827.25", ouvert)
        self.assertIn("il manque la surcharge RSI 5 et 15 min", ouvert)
        self.assertIn("J'attends d'abord : RSI 5 min et 15 min à", ouvert)
        anglais = src.en_anglais(t)
        self.assertIn("5 and 15 min RSI at", anglais)
        self.assertIn("Validation line 49827.25 : beyond TP 2. If the entry comes from this line, SL and TPs will be recalculated.", anglais)
        self.assertIn("RSI overload is missing", anglais)

    def test_quatre_heures_contre_un_seul_avis(self):
        m, sens, bas, haut, sl, tps, loin, _, _ = CAS[0]
        t = message(sens, bas, haut, sl, tps, loin, CONTRE, m)
        self.assertIn("la 4 h est contre", t)
        self.assertNotIn("Trait de validation", t)
        self.assertNotIn("il manque la surcharge", t)


if __name__ == "__main__":
    unittest.main()
