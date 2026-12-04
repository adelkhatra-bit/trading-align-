"""v12.2.41 : Thomas et Leïla sont les seules animations de la bande ALIGN Bande Live.

Contrôles :
- le duo suit le coach vocal (présent seulement quand la voix ET les animations sont ON) ;
- chaque nouveau commentaire FR passe à l'autre présentateur, sa version EN reste avec lui,
  une relecture ne change jamais le tour (comportement vérifié en exécutant le vrai code) ;
- les petites fenêtres animées sont masquées, MAIS les caches de prix (align-masque, align-etiq)
  ne le sont jamais : ce sont des règles produit (prix cachés, lien en bio).
"""
import json
import shutil
import subprocess
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
LIVE_JS = ROOT / "docs" / "live" / "align-bande-live.user.js"

POPUPS_MASQUEES = (
    "#align-feu", ".align-billet", ".align-argent", "#align-flash-or", "#align-pnl",
    "#align-show", "#align-cadre", "#align-chrono", ".align-coeur", ".align-punch",
    ".align-ping", "#align-ennui",
)


def _ligne_masquage(source):
    ligne = next(l for l in source.splitlines() if l.strip().startswith("cssSeuls.textContent = "))
    return ligne


class PresentateursEtPopups(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.source = LIVE_JS.read_text(encoding="utf-8")

    def test_version_et_drapeau_presentateurs(self):
        self.assertIn("@version      12.2.41", self.source)
        self.assertIn("const VERSION = '12.2.41'", self.source)
        self.assertIn("const SEULS_PRESENTATEURS = true;", self.source)
        self.assertIn("document.documentElement.classList.add('align-seuls-presentateurs');", self.source)

    def test_popups_animees_masquees(self):
        ligne = _ligne_masquage(self.source)
        for selecteur in POPUPS_MASQUEES:
            self.assertIn("html.align-seuls-presentateurs " + selecteur, ligne)
        self.assertIn("{display:none!important}", ligne)

    def test_caches_de_prix_jamais_masques(self):
        # v8.2 / v8.3 : prix remplacés par « ❓ + lien en bio ». Ces caches ne doivent JAMAIS entrer dans la liste.
        ligne = _ligne_masquage(self.source)
        self.assertNotIn("#align-masque", ligne)
        self.assertNotIn("#align-etiq", ligne)
        self.assertIn("html.align-cache #align-masque{visibility:hidden!important}", self.source)
        self.assertIn("html.align-cache #align-etiq{visibility:hidden!important}", self.source)

    def test_duo_branche_sur_le_coach_vocal_et_les_animations(self):
        self.assertIn("function appliquerEtatDuo()", self.source)
        self.assertIn("bande.classList.toggle('duo-actif', !!voixActive && animationsActives);", self.source)
        ancre = self.source.index("let voixActive = voixEtatInitial")
        self.assertGreater(self.source.index("appliquerEtatDuo();   // présentateurs", ancre), ancre)
        # toute bascule de la voix ou des animations recalcule la présence du duo
        self.assertGreaterEqual(self.source.count("appliquerEtatDuo();"), 9)

    def test_locuteur_choisi_avant_la_synthese_et_pas_fixe_a_thomas(self):
        self.assertNotIn("const speaker = item.speaker === 'l' ? 'l' : 't';", self.source)
        self.assertEqual(self.source.count("const speaker = locuteurPour(item);"), 1)
        choix = self.source.index("const speaker = locuteurPour(item);")
        synthese = self.source.index("new SpeechSynthesisUtterance(phrase)")
        self.assertLess(choix, synthese)
        self.assertIn("item.replayEN.speaker = item.speaker;", self.source)

    def test_logique_alternance_executee(self):
        node = shutil.which("node")
        if not node:
            self.skipTest("node indisponible")
        src = self.source
        bloc = src[src.index("  const presentateurs = {"):src.index("  // Voix optionnelle")]
        programme = (
            "function makeEl(){const s=new Set();return{s,classList:{toggle(c,f){if(f)s.add(c);else s.delete(c);},"
            "add(c){s.add(c);},remove(c){s.delete(c);},contains(c){return s.has(c);}}};}\n"
            "const api=(function(){\n"
            "const bande=makeEl();const avT=makeEl(),avL=makeEl();\n"
            "bande.querySelector=(sel)=>(sel==='#align-av-t'?avT:avL);\n"
            "let voixActive=false,animationsActives=true;\n"
            + bloc +
            "\nreturn{bande,avT,avL,animerLocuteur,appliquerEtatDuo,locuteurPour,"
            "setVoix:v=>{voixActive=v;},setAnim:v=>{animationsActives=v;}};\n"
            "})();\n"
            "const mk=(x)=>Object.assign({source:'ia',en:false,texte:'x'},x);\n"
            "const out={};const s=[];\n"
            "api.appliquerEtatDuo();out.presenceVoixOff=api.bande.s.has('duo-actif');\n"
            "api.setVoix(true);api.appliquerEtatDuo();out.presenceVoixOn=api.bande.s.has('duo-actif');\n"
            "const f1=mk({}),e1=mk({en:true});f1.replayEN=e1;\n"
            "const f2=mk({}),e2=mk({en:true});f2.replayEN=e2;\n"
            "const f3=mk({}),e3=mk({en:true});f3.replayEN=e3;\n"
            "s.push(api.locuteurPour(f1));s.push(api.locuteurPour(e1));\n"
            "s.push(api.locuteurPour(f2));s.push(api.locuteurPour(e2));\n"
            "s.push(api.locuteurPour(f1));\n"
            "s.push(api.locuteurPour(f3));s.push(api.locuteurPour(e3));\n"
            "s.push(api.locuteurPour(mk({source:'coach',speaker:'l'})));\n"
            "s.push(api.locuteurPour(mk({})));s.push(api.locuteurPour(mk({})));\n"
            "api.animerLocuteur('t',true);out.parleAvant=api.avT.s.has('parle');\n"
            "api.setVoix(false);api.appliquerEtatDuo();out.parleApres=api.avT.s.has('parle');\n"
            "out.presenceApresOff=api.bande.s.has('duo-actif');\n"
            "api.setVoix(true);api.setAnim(false);api.appliquerEtatDuo();out.presenceAnimOff=api.bande.s.has('duo-actif');\n"
            "api.setAnim(true);api.appliquerEtatDuo();out.presenceAnimOn=api.bande.s.has('duo-actif');\n"
            "out.sequence=s.join(',');\n"
            "console.log(JSON.stringify(out));\n"
        )
        resultat = subprocess.run([node, "-e", programme], capture_output=True, text=True, timeout=30)
        self.assertEqual(resultat.returncode, 0, resultat.stderr[:800])
        out = json.loads(resultat.stdout.strip().splitlines()[-1])
        self.assertFalse(out["presenceVoixOff"])
        self.assertTrue(out["presenceVoixOn"])
        # FR t,l puis EN suit son FR ; relecture de f1 = t sans changer le tour ; f3 = t ; coach l ; f = t puis l
        self.assertEqual(out["sequence"], "t,t,l,l,t,t,t,l,t,l")
        self.assertTrue(out["parleAvant"])
        self.assertFalse(out["parleApres"])
        self.assertFalse(out["presenceApresOff"])
        self.assertFalse(out["presenceAnimOff"])
        self.assertTrue(out["presenceAnimOn"])

    def test_relecture_garde_sur_activite_reelle(self):
        # v12.2.41 (revue Codex P2) : la garde de relecture ne se fonde plus sur la mise en file seule.
        # Une paire FR+EN de plus de 25 s ne doit plus laisser passer une nouvelle paire par-dessus.
        self.assertNotIn("voixDebutLecture", self.source)
        self.assertIn("let voixDerniereActivite = 0;", self.source)
        self.assertIn("voixDerniereActivite = maintenant;", self.source)          # mise en file
        self.assertGreaterEqual(self.source.count("voixDerniereActivite = Date.now();"), 2)  # début et fin réels
        garde = self.source.index("Date.now() - voixDerniereActivite < 60000) return;")
        self.assertGreater(garde, self.source.index("const voixContinuT = setInterval"))
        self.assertNotIn("< 25000) return;", self.source)

    def test_duo_retire_sur_bande_etroite(self):
        # v12.2.41 (revue Codex P2) : sous 520 px de large, les avatars ne recouvrent plus le texte de la bande.
        self.assertIn("const largeur = Math.max(200, r.width - axe - marge);", self.source)
        self.assertIn("bande.classList.toggle('duo-etroit', largeur < 520);", self.source)
        self.assertIn("#align-bande.duo-etroit .align-av{display:none!important}", self.source)
        self.assertIn("#align-bande.duo-etroit.duo-actif .zone{left:0;right:0;", self.source)

    def test_texte_defilant_decoupe_hors_presentateurs(self):
        # v12.2.41 (revue Codex) : une alerte qui défile ne passe jamais sous les présentateurs.
        # Le retrait se fait sur la boîte (left/right), car un padding ne découpe pas le texte qui défile.
        self.assertIn("#align-bande.duo-actif .flash{left:96px;right:96px;padding-left:0;padding-right:0}", self.source)
        self.assertIn("#align-bande.duo-etroit.duo-actif .flash{left:0;right:0;padding-left:0;padding-right:0}", self.source)
        self.assertIn("#align-bande.duo-actif .flash{left:0;right:0;padding-left:0;padding-right:0}#align-bande.duo-actif .zone{left:0;right:0;", self.source)
        self.assertNotIn("#align-bande.duo-actif .flash{padding-left:96px", self.source)


if __name__ == "__main__":
    unittest.main()
