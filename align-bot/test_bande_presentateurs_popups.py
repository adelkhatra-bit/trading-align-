"""v12.2.41 : Thomas et Leïla sont les seules animations de la bande ALIGN Bande Live.
v12.2.42 : Thomas et Leïla étaient posés AU-DESSUS du tableau des unités (#align-duo, poserDuo), et non plus sur la bande.
v12.2.43 : ils étaient posés SOUS le tableau des unités (refusé par Adel).
v12.2.44 : ils sont posés AU-DESSUS du tableau des unités, dans le tableau de bord, jamais en dessous ; sans place au-dessus, ils sont masqués.
Les tests de structure (version, duo-etroit, padding de la bande) suivent cette nouvelle architecture ; la logique
d'alternance (locuteurPour) est inchangée et reste exécutée réellement via node.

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
        """Version pin mise à jour en 12.2.45."""
        self.assertIn("@version      12.2.45", self.source)
        self.assertIn("const VERSION = '12.2.45'", self.source)
        self.assertIn("const SEULS_PRESENTATEURS = true;", self.source)
        self.assertIn("document.documentElement.classList.add('align-seuls-presentateurs');", self.source)

    def test_decalage_tableau_reste_declare_pour_le_chronometre(self):
        """Régression : DECALAGE_TABLEAU_PX est lue par le chronomètre (v8.5) ET par poserDuo (v12.2.44).
        Sans déclaration, la ligne du chrono lève une ReferenceError à chaque mise à jour. La constante doit rester déclarée,
        et dans le bloc que le test de placement exécute dans node (sinon poserDuo lèverait la même erreur)."""
        self.assertIn("mq.top - DECALAGE_TABLEAU_PX", self.source)
        self.assertRegex(self.source, r"\n  const DECALAGE_TABLEAU_PX = \d+;")
        bloc = self.source[self.source.index("  const presentateurs = {"):self.source.index("  // Voix optionnelle")]
        self.assertIn("const DECALAGE_TABLEAU_PX = ", bloc)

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
        """v12.2.42 : la présence du duo est calculée par poserDuo() (remplace appliquerEtatDuo, qui pilotait la bande)."""
        self.assertIn("function poserDuo()", self.source)
        self.assertIn("!!voixActive && animationsActives", self.source)
        self.assertIn("duo.classList.add('actif');", self.source)
        self.assertIn("duo.classList.remove('actif');", self.source)
        ancre = self.source.index("let voixActive = voixEtatInitial")
        self.assertGreater(self.source.index("poserDuo();   // présentateurs", ancre), ancre)
        # toute bascule de la voix ou des animations recalcule la présence du duo
        self.assertGreaterEqual(self.source.count("poserDuo();"), 9)

    def test_locuteur_choisi_avant_la_synthese_et_pas_fixe_a_thomas(self):
        """v12.2.42 : le locuteur est choisi à la mise en file (parlerLive) et porté par chaque segment ;
        la synthèse (voixLire) lit seg.speaker. Ordre d'exécution : choix, puis file, puis synthèse."""
        self.assertNotIn("const speaker = item.speaker === 'l' ? 'l' : 't';", self.source)
        self.assertEqual(self.source.count("const speaker = locuteurPour(item);"), 1)
        choix = self.source.index("const speaker = locuteurPour(item);")
        self.assertLess(choix, self.source.index("VOIX_FILE.push({ texte, en: anglais, speaker", choix))
        self.assertIn("new SpeechSynthesisUtterance(seg.texte)", self.source)
        self.assertIn("animerLocuteur(seg.speaker, true);", self.source)
        self.assertIn("item.replayEN.speaker = item.speaker;", self.source)

    def test_logique_alternance_executee(self):
        """Exécute le vrai code (presentateurs, animerLocuteur, poserDuo, locuteurPour) dans node,
        avec un DOM minimal. Vérifie l'alternance FR/EN, la présence du duo et l'arrêt de l'animation."""
        node = shutil.which("node")
        if not node:
            self.skipTest("node indisponible")
        src = self.source
        bloc = src[src.index("  const presentateurs = {"):src.index("  // Voix optionnelle")]
        programme = (
            "function makeEl(){const s=new Set();return{s,style:{},classList:{toggle(c,f){if(f)s.add(c);else s.delete(c);},"
            "add(c){s.add(c);},remove(c){s.delete(c);},contains(c){return s.has(c);}}};}\n"
            "const innerWidth=1440;const innerHeight=900;\n"
            "const racine=makeEl();\n"
            "const masque={style:{display:'flex'},getBoundingClientRect:()=>({top:800,bottom:830,left:0,width:726,height:30})};\n"
            "const document={documentElement:racine,getElementById:(id)=>(id==='align-masque'?masque:null)};\n"
            "const api=(function(){\n"
            "const duo=makeEl();const avT=makeEl(),avL=makeEl();\n"
            "duo.querySelector=(sel)=>(sel==='#align-av-t'?avT:avL);\n"
            "let voixActive=false,animationsActives=true;\n"
            + bloc +
            "\nreturn{duo,avT,avL,animerLocuteur,poserDuo,locuteurPour,"
            "setVoix:v=>{voixActive=v;},setAnim:v=>{animationsActives=v;}};\n"
            "})();\n"
            "const mk=(x)=>Object.assign({source:'ia',en:false,texte:'x'},x);\n"
            "const out={};const s=[];\n"
            "api.poserDuo();out.presenceVoixOff=api.duo.s.has('actif');\n"
            "api.setVoix(true);api.poserDuo();out.presenceVoixOn=api.duo.s.has('actif');\n"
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
            "api.setVoix(false);api.poserDuo();out.parleApres=api.avT.s.has('parle');\n"
            "out.presenceApresOff=api.duo.s.has('actif');\n"
            "api.setVoix(true);api.setAnim(false);api.poserDuo();out.presenceAnimOff=api.duo.s.has('actif');\n"
            "api.setAnim(true);api.poserDuo();out.presenceAnimOn=api.duo.s.has('actif');\n"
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
        self.assertNotIn("voixDerniereActivite = maintenant;", self.source)       # v12.2.42 : plus de mise à jour à la mise en file
        self.assertGreaterEqual(self.source.count("voixDerniereActivite = Date.now();"), 2)  # début et fin réels
        # v12.2.42 : la garde de relecture est la file réelle (VOIX_FILE / voixEnCours) dans convTick
        # v12.2.45 : le moteur de débat ne parle que s'il a une intention en attente (narrIntentions).
        self.assertIn("if (!narrIntentions.length || VOIX_FILE.length || voixEnCours) return;", self.source)
        self.assertNotIn("< 25000) return;", self.source)

    def test_duo_pose_au_dessus_du_tableau_et_jamais_en_dessous(self):
        # v12.2.44 (demande d'Adel) : Thomas et Leïla sont au-dessus du tableau de bord, jamais en dessous.
        """Exécute le vrai code de poserDuo dans node. Le haut du tableau = haut du masque - 102 px ; le duo se pose
        au-dessus de ce haut (avec son écart), jamais dessous ; sans place au-dessus, il est masqué."""
        node = shutil.which("node")
        if not node:
            self.skipTest("node indisponible")
        bloc = self.source[self.source.index("  const presentateurs = {"):self.source.index("  // Voix optionnelle")]

        def poser(haut_masque, bas_masque, hauteur_fenetre):
            programme = (
                "function makeEl(){const s=new Set();return{s,style:{},classList:{toggle(c,f){if(f)s.add(c);else s.delete(c);},"
                "add(c){s.add(c);},remove(c){s.delete(c);},contains(c){return s.has(c);}}};}\n"
                "const innerWidth=1440;const innerHeight=" + str(hauteur_fenetre) + ";\n"
                "const racine=makeEl();\n"
                "const masque={style:{display:'flex'},getBoundingClientRect:()=>({top:" + str(haut_masque)
                + ",bottom:" + str(bas_masque) + ",left:0,width:726,height:30})};\n"
                "const document={documentElement:racine,getElementById:(id)=>(id==='align-masque'?masque:null)};\n"
                "const api=(function(){\n"
                "const duo=makeEl();const avT=makeEl(),avL=makeEl();\n"
                "duo.querySelector=(sel)=>(sel==='#align-av-t'?avT:avL);\n"
                "let voixActive=true,animationsActives=true;\n"
                + bloc +
                "\nreturn{duo,avT,avL,poserDuo};\n"
                "})();\n"
                "api.poserDuo();\n"
                "console.log(JSON.stringify({actif:api.duo.s.has('actif'),tTop:api.avT.style.top,tLeft:api.avT.style.left,"
                "lTop:api.avL.style.top,lLeft:api.avL.style.left}));\n"
            )
            resultat = subprocess.run([node, "-e", programme], capture_output=True, text=True, timeout=30)
            self.assertEqual(resultat.returncode, 0, resultat.stderr[:800])
            return json.loads(resultat.stdout.strip().splitlines()[-1])

        # Cas 1 : de la place au-dessus du tableau (masque 470-500 : tableau à 368, fenêtre 900). Duo : 368 - 6 - 82 = 280.
        place = poser(470, 500, 900)
        self.assertTrue(place["actif"])
        self.assertEqual(place["tTop"], "280px")
        self.assertEqual(place["lTop"], "280px")
        self.assertEqual(place["tLeft"], "1px")     # colonne 1 min
        self.assertEqual(place["lLeft"], "661px")   # colonne 1 jour
        self.assertLessEqual(280 + 64 + 18 + 6, 470 - 102)   # le duo (étiquette comprise) finit au-dessus du tableau
        # Cas 2 : tableau bas (masque 860-890 : tableau à 758, fenêtre 900). Le duo reste AU-DESSUS (670), jamais
        # au bas de la fenêtre (812, ancien repli v12.2.43) ni sous le tableau.
        bas = poser(860, 890, 900)
        self.assertTrue(bas["actif"])
        self.assertEqual(bas["tTop"], "670px")
        self.assertLessEqual(670 + 64 + 18 + 6, 860 - 102)
        # Cas 3 : pas de place au-dessus (masque 150-180 : tableau à 48). Masqué, et rien n'est posé en dessous.
        haut = poser(150, 180, 900)
        self.assertFalse(haut["actif"])
        self.assertNotIn("tTop", haut)
        # Garde-fou : le repli v12.2.43 (« bas du masque + écart », puis « au bas de la fenêtre ») ne doit plus exister.
        self.assertNotIn("r.bottom + DUO_ECART_PX", self.source)
        self.assertNotIn("innerHeight - encombrement - DUO_ECART_PX", self.source)
        self.assertIn("const hautTableau = r ? r.top - DECALAGE_TABLEAU_PX : -1;", self.source)

    def test_duo_retire_sur_bande_etroite(self):
        # v12.2.41 (revue Codex P2) : sous 520 px de large, les avatars ne recouvrent plus le texte de la bande.
        """v12.2.42 : Thomas et Leïla ne sont plus sur la bande, donc plus de règle « duo-etroit ». La présence du
        duo exige une largeur d'au moins 440 px du tableau et un écran de plus de 700 px (poserDuo)."""
        self.assertNotIn("duo-etroit", self.source)
        self.assertIn("innerWidth > 700", self.source)
        self.assertIn("r.width >= 440", self.source)

    def test_texte_defilant_decoupe_hors_presentateurs(self):
        # v12.2.41 (revue Codex) : une alerte qui défile ne passe jamais sous les présentateurs.
        # Le retrait se fait sur la boîte (left/right), car un padding ne découpe pas le texte qui défile.
        """v12.2.42 : la bande ne réserve plus de place aux présentateurs (ils sont sous le tableau) : plus de
        règle #align-bande.duo-actif, et le défilement occupe toute la bande."""
        self.assertNotIn("#align-bande.duo-actif", self.source)
        self.assertNotIn("#align-bande.duo-etroit", self.source)
        self.assertIn("#align-duo{position:fixed;left:0;top:0;z-index:140;pointer-events:none", self.source)


if __name__ == "__main__":
    unittest.main()
