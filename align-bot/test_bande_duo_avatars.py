"""v12.2.40 : le duo Thomas/Leïla vit dans la bande TradingView (overlay Tampermonkey), pas seulement dans la scène TikTok."""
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
        self.assertIn('id="align-av-t"', self.source)
        self.assertIn('id="align-av-l"', self.source)
        self.assertIn("bande.querySelector('#align-av-t')", self.source)
        self.assertIn("bande.querySelector('#align-av-l')", self.source)

    def test_styles_des_avatars_scopes_a_la_bande(self):
        for regle in ("#align-bande .align-av{", "#align-bande .align-av.t{",
                      "#align-bande .align-av.l{", "#align-bande.duo-actif .align-av{",
                      "#align-bande .align-av.parle .bouche{"):
            self.assertIn(regle, self.source)

    def test_avatars_ne_bloquent_jamais_les_clics(self):
        ligne = next(l for l in self.source.splitlines() if "#align-bande .align-av{position:absolute" in l)
        self.assertIn("pointer-events:none", ligne)

    def test_avatar_s_anime_au_debut_et_a_la_fin_de_la_voix(self):
        self.assertIn("function animerLocuteur(speaker, actif)", self.source)
        debut = self.source.index("utterance.onstart = () => {")
        fin_bloc = self.source.index("};", debut)
        self.assertIn("animerLocuteur(speaker, true);", self.source[debut:fin_bloc])
        self.assertIn("animerLocuteur(speaker, false);", self.source)

    def test_animations_off_masque_la_bande_et_donc_le_duo(self):
        self.assertIn("html.align-animations-off #align-bande", self.source)

    def test_scene_tiktok_garde_ses_propres_avatars(self):
        self.assertIn('id="av-t"', self.scene)
        self.assertIn('id="av-l"', self.scene)


if __name__ == "__main__":
    unittest.main()
