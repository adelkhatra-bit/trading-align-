"""v12.2.40 : le duo Thomas/Leïla vit dans l'overlay TradingView (Tampermonkey), pas seulement dans la scène TikTok.
v12.2.44 : Thomas et Leïla sont posés AU-DESSUS du tableau des unités, dans #align-duo (overlay séparé,
pointer-events:none), avec de vrais portraits SVG. Les tests suivent cette architecture."""
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
LIVE_JS = ROOT / "docs" / "live" / "align-bande-live.user.js"
SCENE = ROOT / "docs" / "live" / "index.html"


class DuoAvatarsDansLaBande(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.source = LIVE_JS.read_text(encoding="utf-8")
        cls.scene = SCENE.read_text(encoding="utf-8")

    def test_deux_avatars_dans_le_markup_de_la_bande(self):
        """v12.2.44 : les avatars sont dans #align-duo (au-dessus du tableau), pas dans la bande."""
        self.assertIn('id="align-av-t"', self.source)
        self.assertIn('id="align-av-l"', self.source)
        self.assertIn("duo.querySelector('#align-av-t')", self.source)
        self.assertIn("duo.querySelector('#align-av-l')", self.source)
        self.assertNotIn("bande.querySelector('#align-av-t')", self.source)

    def test_portraits_svg_remplacent_les_emoticones(self):
        # v12.2.44 (demande d'Adel) : deux vrais portraits (SVG) au lieu des émoticônes (yeux / bouche en CSS).
        self.assertEqual(self.source.count('<svg viewBox="0 0 64 64"'), 2)
        self.assertIn('class="cligne"', self.source)     # les yeux clignent
        self.assertIn('class="bouche"', self.source)     # la bouche bouge quand ils parlent
        self.assertNotIn('class="yeux"', self.source)
        self.assertIn("#align-duo .align-av svg{", self.source)

    def test_styles_des_avatars_scopes_a_la_bande(self):
        for regle in ("#align-duo .align-av{", "#align-duo .align-av.t{",
                      "#align-duo .align-av.l{", "#align-duo.actif{display:block}",
                      "#align-duo .align-av.parle .bouche{"):
            self.assertIn(regle, self.source)

    def test_avatars_ne_bloquent_jamais_les_clics(self):
        ligne = next(l for l in self.source.splitlines() if "#align-duo .align-av{position:absolute" in l)
        self.assertIn("pointer-events:none", ligne)
        self.assertIn("#align-duo{position:fixed;left:0;top:0;z-index:140;pointer-events:none", self.source)

    def test_avatar_s_anime_au_debut_et_a_la_fin_de_la_voix(self):
        self.assertIn("function animerLocuteur(speaker, actif)", self.source)
        debut = self.source.index("u.onstart = () => {")
        fin_bloc = self.source.index("};", debut)
        self.assertIn("animerLocuteur(seg.speaker, true);", self.source[debut:fin_bloc])
        self.assertIn("animerLocuteur(seg.speaker, false);", self.source)

    def test_animations_off_masque_la_bande_et_donc_le_duo(self):
        self.assertIn("html.align-animations-off #align-bande", self.source)

    def test_scene_tiktok_garde_ses_propres_avatars(self):
        self.assertIn('id="av-t"', self.scene)
        self.assertIn('id="av-l"', self.scene)


if __name__ == "__main__":
    unittest.main()
