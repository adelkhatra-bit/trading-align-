"""Message SÉCURITÉ VIP (bouton payant, une seule fois) et page publique ALIGN LIVE (niveau gratuit, jamais de donnée VIP)."""
import base64
import json
import re
import unittest
from pathlib import Path
from unittest.mock import patch

import align_bot as ab
import align_tableau_source as src

RACINE = Path(__file__).resolve().parent.parent
LIEN = "https://t.me/+PaidSubscriptionLink"


class SecuriteVip(unittest.TestCase):
    def _etat(self, **kw):
        return dict({"proprio": ["1", "2"], "lien": LIEN, "lien_primaire_revoque_v1": 1.0}, **kw)

    def test_message_has_paid_button_and_real_price_once_per_user(self):
        etat, envois = self._etat(), []
        with patch.object(ab, "_envoi_sur", side_effect=lambda c, **k: envois.append((c, k)) or {"ok": True}):
            ab.notifier_securite_vip(etat); ab.notifier_securite_vip(etat); ab.notifier_securite_vip(etat)
        self.assertEqual(sorted(c for c, _ in envois), ["1", "2"])                # une fois par utilisateur, jamais en doublon
        for _, k in sorted(envois, key=lambda e: e[0]):
            bouton = json.loads(k["reply_markup"])["inline_keyboard"][0][0]
            self.assertEqual((bouton["text"], bouton["url"]), ("💎 Rejoindre le VIP", LIEN))
            self.assertIn(f"💎 Abonnement VIP : {ab.PRIX_STARS} ⭐ / mois", k["text"])
            self.assertIn("L'ancien lien gratuit de la chaîne VIP est révoqué", k["text"])

    def test_english_version_and_late_new_owner(self):
        etat, envois = self._etat(proprio=["1"]), []
        ab.LANG_EN.add("1")
        try:
            with patch.object(ab, "_envoi_sur", side_effect=lambda c, **k: envois.append((c, k)) or {"ok": True}):
                ab.notifier_securite_vip(etat)
                etat["proprio"].append("3")
                ab.notifier_securite_vip(etat)
        finally:
            ab.LANG_EN.discard("1")
        self.assertEqual([c for c, _ in envois], ["1", "3"])
        self.assertEqual(json.loads(envois[0][1]["reply_markup"])["inline_keyboard"][0][0]["text"], "💎 Join VIP")
        self.assertIn(f"VIP subscription: {ab.PRIX_STARS} ⭐ / month", envois[0][1]["text"])
        self.assertEqual(json.loads(envois[1][1]["reply_markup"])["inline_keyboard"][0][0]["text"], "💎 Rejoindre le VIP")

    def test_no_message_without_paid_link_then_sent_once_when_it_exists(self):
        etat, envois = self._etat(lien=""), []
        with patch.object(ab, "_envoi_sur", side_effect=lambda c, **k: envois.append(c) or {"ok": True}):
            ab.notifier_securite_vip(etat)
            self.assertEqual(envois, [])
            etat["lien"] = LIEN
            ab.notifier_securite_vip(etat); ab.notifier_securite_vip(etat)
        self.assertEqual(sorted(envois), ["1", "2"])

    def test_failed_send_is_retried_not_marked_as_seen(self):
        etat = self._etat(proprio=["1"])
        with patch.object(ab, "_envoi_sur", return_value=None):
            ab.notifier_securite_vip(etat)
        self.assertEqual(etat.get("secu_vip_vu"), [])

    def test_vip_link_is_the_paid_subscription_link_and_no_free_link_exists_in_code(self):
        src = (Path(ab.__file__)).read_text(encoding="utf-8")
        # Les créations VIP passent par le wrapper qui limite l’action au canal explicitement ciblé.
        vip_calls = list(re.finditer(r'_telegram_lien_canal\("createChatSubscriptionInviteLink"[^)]*\)', src))
        self.assertGreaterEqual(len(vip_calls), 2)
        for m in vip_calls:
            self.assertIn("subscription_price=PRIX_STARS", m.group(0))
            self.assertIn("subscription_period=2592000", m.group(0))
        # Le lien simple reste réservé au canal de validation, jamais au canal VIP.
        for m in re.finditer(r'_telegram_lien_canal\("createChatInviteLink"[^)]*\)', src):
            self.assertIn('etat["canal_preuves"]', m.group(0))
            self.assertNotIn('etat["canal"]', m.group(0))
        self.assertEqual(len(re.findall(r'_telegram_lien_canal\("exportChatInviteLink"', src)), 1)  # révocation contrôlée de l’ancien lien
        self.assertNotIn("sendMessage\", chat_id=cid, text=etat[\"lien_primaire", src)


class DonneesLive(unittest.TestCase):
    def _r(self, **kw):
        r = {"dirPlan": -1, "bull": 2, "bear": 6, "sens": -1, "pctH": 30, "strat": "DAY", "dirs": [-1] * 11, "dirW": 0, "atr": 2.0, "prix": 3983.52,
             "m1": [{"t": 1_800_000_000 - 20, "c": 3983.52}], "zone_pine": {"za": 3990.0, "zb": 4001.0, "zmil": 3995.0}}
        r.update(kw)
        return r

    def test_public_json_uses_only_current_align_tableau_events(self):
        now = 1_800_000_000
        moteur = src.version_attendue()
        plan, erreur = src.normaliser({
            "source": "ALIGN_TABLEAU", "event": "PLAN", "tickerid": "FOREXCOM:XAUUSD",
            "interval": "1", "moteur": moteur, "bar_time": str(now * 1000),
            "sens": "LONG", "entry": 4000.0, "sl": 3990.0, "tp1": 4020.0,
            "texte": "ENTRY READY",
        }, now * 1000)
        self.assertIsNone(erreur)
        preparation, erreur = src.normaliser({
            "source": "ALIGN_TABLEAU", "event": "PREPARATION", "tickerid": "BINANCE:BTCUSDT",
            "interval": "1", "moteur": moteur, "bar_time": str(now * 1000),
            "sens": "SHORT", "texte": "PREPARATION",
        }, now * 1000)
        self.assertIsNone(erreur)
        derniers = {"GOLD": self._r(), "BTC": self._r()}
        etat = {
            "bot": "align_mtf_adel_bot",
            "agenda_positions": {"GOLD": {"pos": {
                "sens": "LONG", "entry": 4000.0, "maj": now, "annoncee": True, "refusee": False
            }}},
        }
        chaine = {"lu": {"BTC": now, "GOLD": now}, "recu": {}, "evt": {}, "livre": {}, "orphelin": {}}
        evenements = {"BTC": [preparation], "GOLD": [plan]}
        with patch.object(ab, "CHAINE", chaine), patch.object(ab, "lire_tableau", side_effect=lambda m: evenements[m]), \
             patch.object(ab, "etat_marche_hb", return_value=("ok", None)), patch.object(ab, "cme_ouvert", return_value=True):
            data = ab.construire_live(etat, derniers, now)
        self.assertEqual(set(data), {"v", "maj", "bot", "marches"})
        self.assertEqual({m["m"]: m["etat"] for m in data["marches"]}, {"BTC": "preparation", "GOLD": "entree"})
        self.assertEqual({m["m"]: m["biais"] for m in data["marches"]}, {"BTC": "baissier", "GOLD": "haussier"})
        for market in data["marches"]:
            self.assertEqual(market["source"], "ALIGN_TABLEAU")
            self.assertEqual(set(market), {"m", "etat", "biais", "ut", "seuil", "profil", "source"})
        text = json.dumps(data)
        for forbidden in ("4000", "3990", "4020", "entry", "sl", "tp", "price", "token"):
            self.assertNotIn(forbidden, text.lower())

    def test_public_live_does_not_promote_an_unannounced_plan(self):
        now = 1_800_000_000
        plan, erreur = src.normaliser({
            "source": "ALIGN_TABLEAU", "event": "PLAN", "tickerid": "FOREXCOM:XAUUSD",
            "interval": "1", "moteur": src.version_attendue(), "bar_time": str(now * 1000),
            "sens": "LONG", "entry": 4000.0, "sl": 3990.0, "tp1": 4020.0,
            "texte": "ENTRY READY",
        }, now * 1000)
        self.assertIsNone(erreur)
        derniers = {"GOLD": self._r(), "BTC": self._r()}
        chaine = {"lu": {"BTC": now, "GOLD": now}, "recu": {}, "evt": {}, "livre": {}, "orphelin": {}}
        etat = {"agenda_positions": {"GOLD": {"pos": {
            "sens": "LONG", "entry": 4000.0, "maj": now, "annoncee": False, "refusee": False
        }}}}
        with patch.object(ab, "CHAINE", chaine), patch.object(ab, "lire_tableau", side_effect=lambda m: [plan] if m == "GOLD" else []), \
             patch.object(ab, "etat_marche_hb", return_value=("ok", None)), patch.object(ab, "cme_ouvert", return_value=True):
            data = ab.construire_live(etat, derniers, now)
        gold = next(m for m in data["marches"] if m["m"] == "GOLD")
        self.assertEqual((gold["etat"], gold["biais"], gold["profil"]), ("calme", "indecis", "aucun"))

    def test_public_live_rejects_expired_and_legacy_plans(self):
        now = 1_800_000_000
        moteur = src.version_attendue()
        plan, erreur = src.normaliser({
            "source": "ALIGN_TABLEAU", "event": "PLAN", "tickerid": "BINANCE:BTCUSDT",
            "interval": "1", "moteur": moteur, "bar_time": str((now - 600) * 1000),
            "sens": "LONG", "entry": 49000.0, "sl": 48900.0, "tp1": 49200.0,
            "texte": "ENTRY READY",
        }, (now - 600) * 1000)
        self.assertIsNone(erreur)
        ancien = dict(plan, moteur="M1-20261228-65", recu_ms=now * 1000)
        expire = dict(plan, recu_ms=now * 1000 - src.MAX_AGE_PLAN_MS - 1)
        derniers = {"BTC": self._r(), "GOLD": self._r()}
        chaine = {"lu": {"BTC": now, "GOLD": now}, "recu": {}, "evt": {}, "livre": {}, "orphelin": {}}
        with patch.object(ab, "CHAINE", chaine), patch.object(ab, "lire_tableau", side_effect=lambda m: [ancien, expire] if m == "BTC" else []), \
             patch.object(ab, "etat_marche_hb", return_value=("ok", None)), patch.object(ab, "cme_ouvert", return_value=True):
            data = ab.construire_live({}, derniers, now)
        btc = next(m for m in data["marches"] if m["m"] == "BTC")
        self.assertEqual((btc["etat"], btc["biais"], btc["profil"]), ("calme", "indecis", "aucun"))

    def test_system_status_reports_the_active_TABLEAU_bridge_not_retired_MTF(self):
        now = 1_800_000_000
        r = {"market": "BTC", "tv_indicator_mtf": {"available": False}}
        with patch.object(ab, "mode_tableau_canonique", return_value=True), \
             patch.object(ab, "CHAINE", {"lu": {"BTC": now}, "valide": {"BTC": now}}):
            healthy = ab.statut_sys({}, r, now)
        self.assertIn("TABLEAU✅", healthy)
        self.assertNotIn("TV❌", healthy)
        with patch.object(ab, "mode_tableau_canonique", return_value=True), \
             patch.object(ab, "CHAINE", {"lu": {"BTC": now - 120}, "valide": {"BTC": now - 120}}):
            stale = ab.statut_sys({}, r, now)
        self.assertIn("TABLEAU❌", stale)
        self.assertNotIn("TV❌", stale)

    def test_private_card_and_ai_commentary_hide_unannounced_positions(self):
        now = 1_800_000_000
        etat = {"agenda_positions": {"BTC": {"pos": {
            "sens": "LONG", "entry": 49000.0, "maj": now, "annoncee": False, "refusee": False
        }}}}
        with patch.object(ab, "cme_ouvert", return_value=True):
            carte = ab.carte_marche(etat, "BTC", now)
            phrases = ab.phrases_tableau_live(etat, now)
        self.assertIn("Aucune position en cours", carte)
        self.assertNotIn("Position en cours", carte)
        texte_live = " ".join(" ".join(part) for part in phrases["BTC"])
        self.assertNotIn("position est suivie en direct", texte_live)
        self.assertIn("aucune zone proche", texte_live)

    def test_publication_throttled_unchanged_skipped_token_never_exposed(self):
        etat, appels = {}, []
        derniers = {"GOLD": self._r()}

        def faux_api(chemin, methode="GET", corps=None):
            appels.append((chemin, methode, corps))
            if methode == "GET" and "contents" in chemin:
                return {"sha": "abc"}
            return {}
        calme = {"v": 1, "maj": 1000, "bot": "@align_mtf_adel_bot", "marches": [
            {"m": "GOLD", "etat": "calme", "biais": "indecis", "ut": 0, "seuil": 1, "profil": "aucun", "source": "ALIGN_TABLEAU"}
        ]}
        preparation = {"v": 1, "maj": 1530, "bot": "@align_mtf_adel_bot", "marches": [
            {"m": "GOLD", "etat": "preparation", "biais": "baissier", "ut": 1, "seuil": 1, "profil": "TABLEAU", "source": "ALIGN_TABLEAU"}
        ]}
        with patch.dict("os.environ", {"GITHUB_TOKEN": "ghs_SECRETTOKEN123"}), patch.object(ab, "_api_github", side_effect=faux_api), \
             patch.object(ab, "construire_live", side_effect=[calme, calme, calme, preparation]):
            self.assertTrue(ab.publier_live(etat, derniers, 1000))
            self.assertFalse(ab.publier_live(etat, derniers, 1060))               # < 2 min
            self.assertFalse(ab.publier_live(etat, derniers, 1130))               # inchangé et < 5 min : pas de commit
            self.assertTrue(ab.publier_live(etat, derniers, 1400))                # rafraîchissement forcé après 5 min
            self.assertTrue(ab.publier_live(etat, derniers, 1530))                # évolution TABLEAU
        puts = [a for a in appels if a[1] == "PUT"]
        self.assertEqual(len(puts), 3)
        for chemin, _, corps in puts:
            self.assertIn("contents/live.json", chemin)
            self.assertEqual(corps["branch"], "live-data")
            self.assertNotIn("ghs_SECRETTOKEN123", json.dumps(corps))
            contenu = base64.b64decode(corps["content"]).decode()
            self.assertNotIn("ghs_", contenu); self.assertNotIn("3983", contenu)

    def test_publication_error_is_silent_for_token_and_backs_off(self):
        etat = {}
        donnees = {"v": 1, "maj": 1000, "bot": "@align_mtf_adel_bot", "marches": [
            {"m": "GOLD", "etat": "calme", "biais": "indecis", "ut": 0, "seuil": 1, "profil": "aucun", "source": "ALIGN_TABLEAU"}
        ]}
        with patch.dict("os.environ", {"GITHUB_TOKEN": "ghs_SECRETTOKEN123"}), patch.object(ab, "_api_github", side_effect=RuntimeError("boom ghs_SECRETTOKEN123")), \
             patch.object(ab, "construire_live", return_value=donnees), patch("builtins.print") as pr:
            self.assertFalse(ab.publier_live(etat, {"GOLD": self._r()}, 1000))
        self.assertNotIn("ghs_SECRETTOKEN123", " ".join(str(a) for c in pr.call_args_list for a in c.args))
        self.assertGreaterEqual(etat["live_t"], 1000 + 180)

    def test_no_token_means_no_call(self):
        with patch.dict("os.environ", {}, clear=True), patch.object(ab, "_api_github") as api:
            self.assertFalse(ab.publier_live({}, {"GOLD": self._r()}, 1000))
        api.assert_not_called()


class PageLive(unittest.TestCase):
    PAGE = (RACINE / "docs" / "live" / "index.html").read_text(encoding="utf-8")

    def test_page_format_transparency_sources(self):
        self.assertIn("width: 1080px; height: 1920px", self.PAGE)
        self.assertIn("background: transparent", self.PAGE)
        self.assertIn("raw.githubusercontent.com/adelkhatra-bit/trading-align-/live-data/live.json", self.PAGE)
        self.assertIn("Thomas", self.PAGE); self.assertIn("Leïla", self.PAGE)
        self.assertIn("Pas un conseil financier", self.PAGE)
        self.assertIn("@align_mtf_adel_bot", self.PAGE)
        self.assertIn("Position en préparation sur", self.PAGE)

    def test_live_page_uses_align_tableau_as_its_only_signal_source(self):
        self.assertIn("Source unique :", self.PAGE)
        self.assertIn("ALIGN_TABLEAU", self.PAGE)
        self.assertNotIn("confirmation MTF", self.PAGE)
        self.assertNotIn("UT alignées", self.PAGE)
        self.assertNotIn("out of 11", self.PAGE)
        self.assertIn("après confirmation de l’indicateur ALIGN TABLEAU", self.PAGE)
        self.assertIn("Les niveaux détaillés seront publiés sur le Telegram gratuit", self.PAGE)
        self.assertIn("après confirmation du signal", self.PAGE)
        self.assertNotIn("les niveaux sont sur le Telegram gratuit", self.PAGE)
        self.assertNotIn("Les niveaux détaillés se trouvent sur le Telegram gratuit", self.PAGE)

    def test_favorite_loader_uses_canonical_align_pages_domain(self):
        favori = (RACINE / "docs" / "live" / "favori.html").read_text(encoding="utf-8")
        self.assertIn("https://adelkhatra-bit.github.io/trading-align-/live/align-bande-live.user.js", favori)
        self.assertNotIn("trading-auto", favori)

    def test_production_bridge_requires_canonical_tableau_events(self):
        workflow = (RACINE / ".github" / "workflows" / "align-bot.yml").read_text(encoding="utf-8")
        preflight = workflow.split("name: Vérifier le bridge canonique ALIGN TABLEAU (BTC + GOLD)", 1)[1].split(
            "      - name: Restaurer le journal des alertes rapides", 1
        )[0]
        postrun = workflow.split("name: Vérifier ALIGN TABLEAU après le worker", 1)[1].split(
            "      - name: Bridge TradingView obligatoire — échec signalé", 1
        )[0]
        for bridge in (preflight, postrun):
            self.assertIn("/bridge/tableau?symbol=", bridge)
            self.assertIn('payload.get("market") != market', bridge)
            self.assertIn('event.get("marche") != market', bridge)
            self.assertIn("events", bridge)
            self.assertNotIn("/bridge/robot-v12/mtf", bridge)
        self.assertIn("TABLEAU_POSTRUN_OK", postrun)
        self.assertIn("signal_freshness=not_proven", postrun)

    def test_no_forbidden_words_or_promises(self):
        mots = re.findall(r"(?i)\b(like|likes|follow|followers?|cadeau|gagn\w*|garanti\w*|profit certain|abonne\w*)\b", self.PAGE)
        self.assertEqual(mots, [])

    def test_page_never_references_vip_levels_or_tokens(self):
        for interdit in ("token", "ghp_", "ghs_", "Authorization", "SL ", "TP1", "entrée à"):
            self.assertNotIn(interdit, self.PAGE)

    def test_enough_distinct_phrases_for_variety(self):
        bank_start = self.PAGE.index("var DIALOGUES = {")
        bank_end = self.PAGE.index("function publierDialogueCoachPair", bank_start)
        banque = self.PAGE[bank_start:bank_end]
        dialogues = re.findall(r'\["([^"]+)", "([^"]+)"\]', banque)
        self.assertGreaterEqual(len({a for a, _ in dialogues}), 20)
        self.assertEqual(len({a for a, _ in dialogues}), len(dialogues))
        # The bilingual state coach is dynamic and tested separately from the phrase bank.
        coach_start = self.PAGE.index("function construireCommentaireEtat(m) {")
        coach_end = self.PAGE.index("function echange()", coach_start)
        coach = self.PAGE[coach_start:coach_end]
        self.assertIn("anglaisPremiere", coach)
        self.assertIn("secondeEN", coach)

    def test_worker_deployment_checks_the_actual_tableau_response_schema(self):
        workflow = (RACINE / ".github" / "workflows" / "align-mailbox-secrets.yml").read_text(encoding="utf-8")
        worker = (RACINE / "cloud" / "align-tv-mailbox" / "worker.js").read_text(encoding="utf-8")
        self.assertIn('sante.get("canonicalSource") == "ALIGN_TABLEAU"', workflow)
        self.assertIn('corps.get("symbol") == symbol', workflow)
        self.assertNotIn('corps.get("market") == market', workflow)
        self.assertIn('return json(200, { ok: true, symbol, events:', worker)

    def test_bot_workflow_may_write_only_for_live_branch(self):
        wf = (RACINE / ".github" / "workflows" / "align-bot.yml").read_text(encoding="utf-8")
        self.assertIn("contents: write", wf)
        self.assertEqual(ab.LIVE_BRANCHE, "live-data")

    def test_production_requires_real_ai_and_tradingview_bridge_for_all_markets(self):
        wf = (RACINE / ".github" / "workflows" / "align-bot.yml").read_text(encoding="utf-8")
        bot = (RACINE / "align-bot" / "align_bot.py").read_text(encoding="utf-8")
        self.assertNotIn("continue-on-error: true", wf.split("Vérifier une connexion IA réelle", 1)[1].split("Vérifier le bridge canonique ALIGN TABLEAU", 1)[0])
        bridge = wf.split("Vérifier le bridge canonique ALIGN TABLEAU", 1)[1].split("Analyse BTC + Gold", 1)[0]
        self.assertNotIn("continue-on-error: true", bridge)
        self.assertIn("raise SystemExit", bridge)
        self.assertIn("ALIGN_TV_API_URL", bridge)
        self.assertIn("ALIGN_TV_READ_TOKEN", bridge)
        self.assertIn('ALIGN_REQUIRE_TV_BRIDGE: "1"', wf)
        # Bridge absent : mode sans signal, puis run remis en échec (panne jamais masquée).
        # Statut transmis par une SORTIE d'étape (GITHUB_OUTPUT), lue par steps.bridge.outputs.
        self.assertIn("id: bridge", bridge)
        self.assertIn('echo "ALIGN_TV_BRIDGE_PRET=0" >> "$GITHUB_OUTPUT"', bridge)
        self.assertIn("ALIGN_TV_BRIDGE_PRET: ${{ steps.bridge.outputs.ALIGN_TV_BRIDGE_PRET == '1' && '1' || '0' }}", wf)
        self.assertNotIn("env.ALIGN_TV_BRIDGE_PRET", wf)
        final = wf.split("Bridge TradingView obligatoire — échec signalé", 1)[1]
        self.assertIn("if: ${{ always() && ((steps.bridge.outputs.ALIGN_TV_BRIDGE_PRET != '1' && steps.bridge.outputs.ALIGN_V25_RETIRE != '1') || steps.bridge_final.outcome != 'success') }}", final)
        self.assertIn("exit 1", final)
        self.assertIn('os.environ.get("ALIGN_REQUIRE_TV_BRIDGE", "1") == "1" and m in MARCHES', bot)
        self.assertIn('os.environ.get("ALIGN_REQUIRE_TV_BRIDGE", "1") == "1" and nom_marche in MARCHES', bot)


if __name__ == "__main__":
    unittest.main()
