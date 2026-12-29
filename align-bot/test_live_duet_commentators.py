"""Regression tests for the integrated Thomas/Leïla live commentator duet."""
from pathlib import Path
import unittest

ROOT = Path(__file__).resolve().parent
LIVE_JS = ROOT.parent / "docs" / "live" / "align-bande-live.user.js"
LIVE_PAGE = ROOT.parent / "docs" / "live" / "index.html"


class LiveDuetCommentators(unittest.TestCase):
    def setUp(self):
        self.js = LIVE_JS.read_text(encoding="utf-8")
        self.page = LIVE_PAGE.read_text(encoding="utf-8")

    def test_visible_chart_acquires_owner_before_publishing_and_polling(self):
        initial = self.js.rindex("  ecouter();\n  pingEcran();")
        owner = self.js.index("if (estProprietaireEcran()) {", initial)
        publish = self.js.index("publierEtatCoach(voixActive);", owner)
        poll = self.js.index("ecouterDialoguesCoach();", publish)
        self.assertLess(initial, owner)
        self.assertLess(owner, publish)
        self.assertLess(publish, poll)

    def test_voice_state_is_shared_between_tabs_and_only_owner_publishes(self):
        self.assertIn("function estProprietaireEcran()", self.js)
        self.assertIn("const owner = enabled ? prendreLeaseHeartbeat() : (forceOwner || estProprietaireEcran());", self.js)
        self.assertIn("if (!owner) { terminer(false); return false; }", self.js)
        self.assertIn("window.addEventListener('storage', event => {", self.js)
        self.assertIn("event.key !== 'alignVoixActive'", self.js)
        self.assertIn("voixActive = event.newValue === '1';", self.js)
        self.assertIn("!estProprietaireEcran() || coachPollTimer", self.js)
        self.assertIn("!estProprietaireEcran() || !['ia', 'marche', 'coach'].includes(item.source)", self.js)

    def test_hidden_non_owner_tab_cannot_disable_active_tab_voice(self):
        start = self.js.index("function gererVisibilite()")
        end = self.js.index("document.addEventListener('visibilitychange', gererVisibilite);", start)
        hidden = self.js[start:end]
        self.assertIn("const etaitProprietaire = estProprietaireEcran();", hidden)
        self.assertIn("if (etaitProprietaire) {", hidden)
        self.assertIn("publierEtatCoach(false, true);", hidden)
        self.assertNotIn("publierEtatCoach(false);", hidden)

    def test_french_male_voice_map_accepts_supported_windows_and_chrome_aliases(self):
        self.assertIn("t: { fr: /\\b(?:paul|henri|pierre|david|thomas|remy|rémy|male)\\b/i", self.js)
        self.assertIn("denise", self.js.lower())
        self.assertIn("thomas", self.js.lower())

    def test_french_female_voice_map_accepts_windows_denise_and_eloise(self):
        self.assertIn("l: { fr: /\\b(?:hortense|julie|audrey|charlotte|amelie|amélie|denise|eloise|éloïse|female)\\b/i", self.js)

    def test_voice_retry_does_not_depend_only_on_voiceschanged(self):
        """v12.2.42 : programmerRepriseVoix (délais 250 ms à 6 s) est remplacé par deux mécanismes :
        1) la file : chaque fin de phrase relance voixAvancer ; 2) resynchroniserCoach (3, 8, 20, 45, 90 s).
        Le repli de voix ne dépend pas seulement de voiceschanged : voixPourLocuteur tente 4 niveaux."""
        self.assertNotIn("function programmerRepriseVoix()", self.js)
        self.assertIn("function resynchroniserCoach()", self.js)
        self.assertIn("[3000, 8000, 20000, 45000, 90000]", self.js)
        self.assertIn("window.speechSynthesis.addEventListener('voiceschanged'", self.js)
        self.assertIn("const choix = voixPourLocuteur(langue, seg.speaker);", self.js)
        self.assertIn("if (!demarre && essai === 0) { cloturer(); voixLire(seg, 1); return; }", self.js)
    def test_voice_button_reports_missing_voices_and_synthesis_errors(self):
        """v12.2.42 : « VOIX FR INCOMPLÈTE » est remplacé par le libellé « voix de secours » (repli à 4 niveaux).
        Les erreurs de synthèse restent signalées dans le titre du bouton."""
        self.assertIn("function mettreEtatVoix()", self.js)
        self.assertIn("'🔊 COACH VOCAL ON (voix de secours)'", self.js)
        self.assertIn("u.onerror = ev => {", self.js)
        self.assertIn("String(ev && ev.error || 'erreur').toLowerCase()", self.js)
        self.assertIn("'Erreur de synthèse vocale : ' + erreur", self.js)
        self.assertIn("'Impossible de démarrer la synthèse vocale : '", self.js)
    def test_ai_commentary_from_ntfy_is_connected_to_the_speech_engine(self):
        self.assertIn("const source = new EventSource('https://ntfy.sh/' + SUJET + '/sse');", self.js)
        self.assertIn("if (txt.startsWith('IA:')) { recuIA(txt.slice(3)); return; }", self.js)
        self.assertIn("const dureeFR = parlerLive(fr);", self.js)
        self.assertIn("publierEtatCoach(true, false, ok => {", self.js)

    def test_runtime_state_is_initialized_before_first_coach_poll(self):
        vivant = self.js.index("let vivant = true;")
        first_use = self.js.index("if (!vivant || !item || !voixActive")
        first_poll = self.js.index("  ecouterDialoguesCoach();")
        self.assertLess(vivant, first_use)
        self.assertLess(vivant, first_poll)

    def test_two_hosts_are_present_and_dialogue_is_sent_to_the_voice_engine(self):
        self.assertIn('id="av-t"', self.page)
        self.assertIn('id="av-l"', self.page)
        self.assertIn('id="b-t"', self.page)
        self.assertIn('id="b-l"', self.page)
        self.assertIn("function publierDialogueCoachPair(speaker1, text1, speaker2, text2, market, text1EN, text2EN)", self.page)
        self.assertIn('type: "ALIGN_SHOW", action: "PAIR"', self.page)
        self.assertIn("var premier = dernierHoteCoach", self.page)
        self.assertIn("var textes = changement.textes;", self.page)
        self.assertIn("textes[0].en, textes[1].en", self.page)
        self.assertIn("if (nom !== \"BTC\" && nom !== \"GOLD\") continue;", self.page)
        self.assertIn("parler(premier, textes[0].fr)", self.page)
        self.assertIn("parler(second, textes[1].fr)", self.page)
        self.assertIn("parler(premier, textes[0].en)", self.page)
        self.assertIn("parler(second, textes[1].en)", self.page)

    def test_tradingview_uses_explicit_male_and_female_voice_maps(self):
        self.assertIn("const VOIX_PAR_ROLE", self.js)
        self.assertIn("t: { fr:", self.js)
        self.assertIn("l: { fr:", self.js)
        self.assertIn("function choisirVoix(lang, speaker = 't')", self.js)
        self.assertIn("filtreRole.test(v.name)", self.js)
        self.assertIn("conseil financier", self.js)
        self.assertIn("function locuteurPour(item)", self.js)
        self.assertIn("const speaker = locuteurPour(item);", self.js)
        self.assertIn("const choix = voixPourLocuteur(langue, seg.speaker);", self.js)  # v12.2.42 : voixLire choisit la voix par rôle

    def test_dialogue_audio_is_gated_by_the_existing_coach_voice_toggle(self):
        """v12.2.42 : le dialogue n'est joué que si le coach vocal est ON (voixActive). Le verrou coachDialogueActive
        est supprimé ; les coachs (source 'coach') passent par la file avec une priorité 0."""
        self.assertIn("if (!vivant || !item || !voixActive", self.js)
        self.assertIn("['ia', 'marche', 'coach'].includes(item.source)", self.js)
        self.assertIn("if (voixActive) jouerDialogueCoach(show);", self.js)
        self.assertIn("publierEtatCoach(true, false, ok => {", self.js)
        self.assertIn("publierEtatCoach(false, false, ok => {", self.js)
        self.assertIn("if (item.source !== 'coach') {", self.js)
        self.assertNotIn("coachDialogueActive", self.js)
    def test_voice_events_move_the_matching_avatar_not_alternate_randomly(self):
        self.assertIn("type: 'ALIGN_VOICE', action, speaker:", self.js)
        self.assertIn("requeteWorkerShow('/show/voice?message='", self.js)
        self.assertIn("voice.speaker === 'l' ? 'l' : 't'", self.page)
        self.assertIn("voixHoteActif = speaker;", self.page)
        self.assertNotIn("voixHoteActif = voixHoteActif === 't' ? 'l' : 't';", self.page)

    def test_show_event_listener_is_closed_when_the_userscript_stops(self):
        self.assertIn("function ecouterDialoguesCoach()", self.js)
        self.assertIn("requeteWorkerShow('/show/state'", self.js)
        self.assertIn("coachPollTimer = setInterval(poll, 3000)", self.js)
        self.assertIn("arreterEcouteDialoguesCoach()", self.js)
        self.assertIn("WORKER_SHOW_URL + '/show/state'", self.page)
        self.assertNotIn("ntfy.sh", self.page)
        self.assertIn("document.visibilityState !== 'visible'", self.js)
        self.assertIn("ts <= dernierDialogueCoachTs", self.js)

    def test_show_page_reads_public_state_from_the_canonical_TABLEAU_pipeline(self):
        self.assertIn("live-data/live.json", self.page)
        bot = (ROOT / "align_bot.py").read_text(encoding="utf-8")
        start = bot.index("def construire_live(")
        end = bot.index("\\ndef _api_github", start)
        builder = bot[start:end]
        self.assertIn("evenements = lire_tableau(m)", builder)
        self.assertIn('e.get("moteur") == attendu', builder)
        self.assertIn('position.get("annoncee") is True', builder)
        self.assertIn('"source": "ALIGN_TABLEAU"', builder)
        self.assertNotIn("plan_indicateur(r)", builder)
        self.assertNotIn("tv_indicator_mtf", builder)
        self.assertIn("ALIGN_TABLEAU", self.page)

    def test_voice_relay_is_separate_from_market_mailboxes_and_ntfy(self):
        worker = (ROOT.parent / "cloud" / "align-tv-mailbox" / "worker.js").read_text(encoding="utf-8")
        self.assertIn('idFromName("LIVE_SHOW")', worker)
        self.assertIn('url.pathname === "/show/publish"', worker)
        self.assertIn('url.pathname === "/show/state"', worker)
        self.assertIn('url.pathname === "/show/voice"', worker)
        self.assertIn('url.pathname === "/show/coach"', worker)
        self.assertNotIn("'-voix'", self.js)
        self.assertNotIn("ntfy.sh", self.page)

    def test_dialogue_pacing_waits_for_speech_completion_not_estimated_duration(self):
        """v12.2.42 : le rythme du dialogue attend la fin réelle de chaque phrase (u.onend -> cloturer -> suite),
        plus de délai estimé (« pause + 500 », jouer(index + 1)). La page scène garde son échéancier de publication."""
        self.assertIn("startAt: ts + 4000", self.page)
        self.assertIn("duration1EN: duration1EN", self.page)
        self.assertIn("duration2EN: duration2EN", self.page)
        self.assertIn("function parlerLive(item, forcer = false, apresLecture = null)", self.js)
        self.assertIn("u.onend = () => {", self.js)
        self.assertIn("cloturer(); signalVoix('STOP', langue, seg.speaker); suite();", self.js)
        self.assertIn("if (seg.fin) dialogueWorkerFini = Date.now();", self.js)
        self.assertIn("{ texte: show.text1, speaker: show.speaker1, en: false }", self.js)
        self.assertIn("{ texte: show.text2, speaker: show.speaker2, en: false }", self.js)
        self.assertIn("{ texte: show.text1EN, speaker: show.speaker1EN || show.speaker1, en: true }", self.js)
        self.assertIn("{ texte: show.text2EN, speaker: show.speaker2EN || show.speaker2, en: true }", self.js)
        self.assertNotIn("pause + 500", self.js)
        self.assertIn("setInterval(echange, 30000)", self.page)
        self.assertIn('fetch(WORKER_SHOW_URL + "/show/publish?message="', self.page)
    def test_dialogue_is_only_spoken_on_the_chart_matching_its_market(self):
        """v12.2.42 : jouerDialogueCoach ne lit que le marché affiché (BTC ou GOLD) : marche !== codeMarche() bloque."""
        self.assertIn("const marche = String(show.market || '').toUpperCase();", self.js)
        self.assertIn("if (!['BTC', 'GOLD'].includes(marche) || marche !== codeMarche()) return;", self.js)
    def test_duet_continuation_survives_delayed_browser_voice_loading(self):
        """v12.2.42 : la file d'attente voixEnAttente est supprimée. Une voix qui arrive en retard est prise en compte
        par voiceschanged (mise à jour du libellé) et la lecture garde son repli si la voix manque (pitch dédié)."""
        self.assertNotIn("voixEnAttente", self.js)
        # v12.2.42 : l'écouteur est nommé (voixSurVoixChangees) et déclaré HORS du bloc if, pour que stop() puisse le retirer
        # (déclaré dans le bloc, la référence de stop() serait invalide et l'écouteur ne serait jamais retiré).
        self.assertIn("  const voixSurVoixChangees = () => { if (voixActive) mettreEtatVoix(); };\n  if ('speechSynthesis' in window) {", self.js)
        self.assertNotIn("    const voixSurVoixChangees", self.js)
        self.assertIn("window.speechSynthesis.addEventListener('voiceschanged', voixSurVoixChangees);", self.js)
        self.assertIn("window.speechSynthesis.removeEventListener('voiceschanged', voixSurVoixChangees);", self.js)
        self.assertIn("u.pitch = choix.secours ?", self.js)
    def test_synthesis_error_or_interruption_stops_duet_without_leaving_priority_lock_stuck(self):
        """v12.2.42 : une erreur ou une interruption ferme la phrase et passe à la suite (cloturer, suite).
        Une erreur de démarrage relance la phrase une fois, avec le repli. Aucun verrou ne reste bloqué."""
        start = self.js.index("      u.onerror = ev => {")
        end = self.js.index("\n      };", start)
        handler = self.js[start:end]
        self.assertIn("['canceled', 'interrupted'].includes(erreur)", handler)
        self.assertIn("if (['canceled', 'interrupted'].includes(erreur)) { cloturer(); suite(); return; }", handler)
        self.assertIn("if (!demarre && essai === 0) { cloturer(); voixLire(seg, 1); return; }", handler)
        self.assertIn("cloturer(); signalVoix('STOP', langue, seg.speaker); suite();", handler)
        self.assertIn("u.onend = () => {", self.js)
        self.assertNotIn("coachDialogueActive", self.js)
    def test_new_live_comment_joins_speech_queue_without_cutting_current_phrase(self):
        """v12.2.42 : parlerLive ne fait que mettre en file (VOIX_FILE) et n'appelle jamais cancel().
        La synthèse (speak) est dans voixLire, qui joue un segment à la fois."""
        start = self.js.index("  function parlerLive(item, forcer = false, apresLecture = null) {")
        end = self.js.index("  // Polling du relais Cloudflare", start)
        parler_live = self.js[start:end]
        self.assertNotIn("window.speechSynthesis.cancel()", parler_live)
        self.assertNotIn("speechSynthesis.speak(", parler_live)
        self.assertIn("VOIX_FILE.push({", parler_live)
        self.assertIn("window.speechSynthesis.speak(u);", self.js)
        self.assertIn("if (!narrIntentions.length || VOIX_FILE.length || voixEnCours) return;", self.js)   # v12.2.45 : garde du moteur de débat
    def test_voice_off_still_cancels_the_speech_queue(self):
        """v12.2.42 : couper le coach vide la file ET annule la synthèse (voixVider -> speechSynthesis.cancel)."""
        start = self.js.index("  voixBtn.addEventListener('click', () => {")
        end = self.js.index("  function signalVoix(", start)
        click_handler = self.js[start:end]
        self.assertIn("voixVider();", click_handler)
        self.assertIn("annulerReprisesVoix();", click_handler)
        voider = self.js[self.js.index("  function voixVider() {"):]
        voider = voider[:voider.index("\n  }")]
        self.assertIn("VOIX_FILE.length = 0;", voider)
        self.assertIn("window.speechSynthesis.cancel()", voider)
    def test_missing_browser_voice_does_not_leave_coach_priority_lock_stuck(self):
        """v12.2.42 : le verrou coachDialogueActive est supprimé : il pouvait rester bloqué quand la voix manquait.
        Une phrase sans voix passe au repli, puis la suite de la file reprend (suite() relance voixAvancer)."""
        self.assertNotIn("coachDialogueActive", self.js)
        self.assertIn("const choix = voixPourLocuteur(langue, seg.speaker);", self.js)
        self.assertIn("const suite = () => {", self.js)
        self.assertIn("voixAvancer();", self.js)
    def test_coach_duet_contains_separate_french_and_english_lines(self):
        self.assertIn("var anglaisPremiere;", self.page)
        self.assertIn("var secondeEN =", self.page)
        self.assertIn("return [{ fr: premiere, en: anglaisPremiere }, { fr: seconde, en: secondeEN }]", self.page)
        self.assertIn("function publierDialogueCoachPair(speaker1, text1, speaker2, text2, market, text1EN, text2EN)", self.page)
        self.assertIn("speaker1EN: speaker1, text1EN: text1EN", self.page)
        self.assertIn("speaker2EN: speaker2, text2EN: text2EN", self.page)
        self.assertIn("textes[0].en, textes[1].en", self.page)

    def test_coach_duet_translation_is_required_before_publishing(self):
        self.assertIn('!["BTC", "GOLD"].includes(marche)', self.page)
        self.assertIn('typeof text1EN !== "string"', self.page)
        self.assertIn('typeof text2EN !== "string"', self.page)
        worker = (ROOT.parent / "cloud" / "align-tv-mailbox" / "worker.js").read_text(encoding="utf-8")
        self.assertIn('!["BTC", "GOLD"].includes(payload.market)', worker)
        self.assertIn('typeof payload.text1EN !== "string"', worker)
        self.assertIn('typeof payload.text2EN !== "string"', worker)

    def test_voice_relay_rejects_empty_or_unknown_market_for_duet(self):
        worker = (ROOT.parent / "cloud" / "align-tv-mailbox" / "worker.js").read_text(encoding="utf-8")
        self.assertIn('![\"BTC\", \"GOLD\"].includes(payload.market)', worker)


if __name__ == "__main__":
    unittest.main()
