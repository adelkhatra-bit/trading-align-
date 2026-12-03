"""Garde-fous ALIGN exécutés par « validate » (contrôle obligatoire de main).

Une PR — humaine ou IA — qui supprime la surveillance, désactive un workflow
critique ou détourne le bridge échoue ici, donc GitHub refuse sa fusion.
Ne couvre QUE ce qui n'était pas déjà testé (ordres réels :
test_broker_execution_safety ; bridge obligatoire : test_align_tv_bot_gate /
test_live_securite ; titre v25 : test_pine_v25_display).
"""
import re
import unittest
from pathlib import Path

import align_tv_bridge as bridge

ROOT = Path(__file__).resolve().parent.parent
WF = ROOT / ".github" / "workflows"

CRITIQUES = {
    "align-bot.yml": "ALIGN MTF BOT (signaux BTC + Gold Telegram)",
    "align-bot-validation.yml": "ALIGN MTF validation",
    "align-workflow-watchdog.yml": "ALIGN Workflow Watchdog",
    "align-repair-enrichment.yml": "ALIGN Enrichissement manuel des incidents",
}


class GardeFousWorkflows(unittest.TestCase):
    def test_workflows_critiques_presents_avec_leur_nom(self):
        for fichier, nom in CRITIQUES.items():
            chemin = WF / fichier
            self.assertTrue(chemin.exists(), f"workflow critique supprimé : {fichier}")
            # Nom EXACT : align-bot.yml écoute « ALIGN MTF validation » par son nom exact (workflow_run).
            self.assertRegex(chemin.read_text(encoding="utf-8"), rf"(?m)^name:\s*{re.escape(nom)}\s*$",
                             f"nom modifié : {fichier}")

    def test_declencheurs_critiques_conserves(self):
        attendus = {
            "align-repair-enrichment.yml": [r"(?m)^  workflow_dispatch:", r"(?m)^    inputs:", r"(?m)^      run_id:"],
            "align-workflow-watchdog.yml": [r"(?m)^  workflow_run:", r"(?m)^  workflow_dispatch:"],
            "align-bot.yml": [r"(?m)^  workflow_dispatch:", r"(?m)^  schedule:"],
            "align-bot-validation.yml": [r"(?m)^  pull_request:", r"(?m)^  push:"],
        }
        # Le worker de production ne doit plus être lancé par la fin d'une validation.
        bot_header = (WF / "align-bot.yml").read_text(encoding="utf-8").split("\njobs:", 1)[0]
        self.assertNotRegex(bot_header, r"(?m)^  workflow_run:")
        rollover_header = (WF / "align-bot-rollover.yml").read_text(encoding="utf-8").split("\njobs:", 1)[0]
        self.assertRegex(rollover_header, r"(?m)^  workflow_dispatch:")
        self.assertNotRegex(rollover_header, r"(?m)^  workflow_run:")
        for fichier, motifs in attendus.items():
            texte = (WF / fichier).read_text(encoding="utf-8")
            entete = texte.split("\njobs:", 1)[0]
            for motif in motifs:
                self.assertRegex(entete, motif, f"déclencheur critique retiré dans {fichier} : {motif}")
        repair_header = (WF / "align-repair-enrichment.yml").read_text(encoding="utf-8").split("\njobs:", 1)[0]
        self.assertNotRegex(repair_header, r"(?m)^  workflow_run:",
                            "le coordinateur manuel ne doit pas redevenir un second superviseur événementiel")

    def test_scripts_lances_par_le_bot_existent(self):
        # Le job « signaux » tourne dans align-bot/ (defaults.run.working-directory) :
        # un « python3 align-bot/x.py » y pointe vers align-bot/align-bot/x.py, absent
        # (panne réelle du 18/11 : bridge local jamais démarré, bot en mode sans signal).
        texte = (WF / "align-bot.yml").read_text(encoding="utf-8")
        self.assertIn("working-directory: align-bot", texte)
        scripts = re.findall(r"python3\s+([\w./-]+\.py)", texte)
        self.assertTrue(scripts, "aucun script python lancé par align-bot.yml ?")
        for script in scripts:
            self.assertTrue((ROOT / "align-bot" / script).exists(),
                            f"align-bot.yml lance {script} introuvable depuis align-bot/")

    def test_aucun_workflow_critique_desactive(self):
        for fichier in CRITIQUES:
            texte = (WF / fichier).read_text(encoding="utf-8")
            # Le commentaire YAML en fin de ligne (« if: false # pause ») ne doit pas masquer la désactivation.
            self.assertIsNone(re.search(r"^\s*if:\s*(false|\$\{\{\s*false\s*\}\})\s*(#.*)?$", texte, re.M),
                              f"job désactivé par « if: false » dans {fichier}")

    def test_watchdog_et_auto_repair_ne_se_declenchent_pas_en_boucle(self):
        watchdog = (WF / "align-workflow-watchdog.yml").read_text(encoding="utf-8")
        repair = (WF / "align-repair-enrichment.yml").read_text(encoding="utf-8")
        watchdog_triggers = watchdog.split("\njobs:", 1)[0]
        repair_triggers = repair.split("\njobs:", 1)[0]
        self.assertNotIn("ALIGN Coordinateur de r\u00e9paration automatique", watchdog_triggers)
        self.assertNotIn("ALIGN Workflow Watchdog", repair_triggers)
        for triggers in (watchdog_triggers, repair_triggers):
            self.assertNotIn("NASDAQ Telegram", triggers)

    def test_external_code_agents_and_relays_are_absent(self):
        forbidden = [
            WF / "align-copilot-issue-relay.yml",
            ROOT / "scripts" / "align_copilot_issue_relay.py",
            ROOT / "align-bot" / "test_align_copilot_issue_relay.py",
            ROOT / ".github" / "copilot-instructions.md",
            ROOT / ".github" / "agents",
        ]
        for path in forbidden:
            self.assertFalse(path.exists(), f"external code-agent entry point remains: {path}")
        coordinator = (ROOT / "scripts" / "align_auto_repair.py").read_text(encoding="utf-8")
        workflow = (WF / "align-repair-enrichment.yml").read_text(encoding="utf-8")
        self.assertNotIn("COPILOT_GITHUB_TOKEN", coordinator)
        self.assertNotIn("COPILOT_GITHUB_TOKEN", workflow)
        self.assertNotIn("assign_copilot_if_available", coordinator)
        self.assertNotIn("suggestedActors", coordinator)
        self.assertIn("human maintainers only", coordinator)

    def test_watchdog_reagit_aux_evenements_et_reste_declenchable_manuellement(self):
        texte = (WF / "align-workflow-watchdog.yml").read_text(encoding="utf-8")
        self.assertRegex(texte, r"(?m)^  workflow_run:", "le watchdog ne réagit plus aux fins de workflow")
        self.assertRegex(texte, r"(?m)^  workflow_dispatch:", "le watchdog n'est plus déclenchable manuellement")
        self.assertNotRegex(texte, r"(?m)^  schedule:", "le polling périodique redondant est réintroduit")

    def test_validate_lance_toute_la_suite(self):
        texte = (WF / "align-bot-validation.yml").read_text(encoding="utf-8")
        self.assertRegex(texte, r"(?m)^  pull_request:", "validate ne se déclenche plus sur les PR")
        job = re.search(r"(?ms)^  validate:\n(.*?)(?=^  \S|\Z)", texte)
        self.assertIsNotNone(job, "le job « validate » (contrôle obligatoire) a disparu")
        corps = job.group(1)
        self.assertNotRegex(corps, r"(?m)^    if:", "le job validate est conditionné (risque d'être sauté sur les PR)")
        self.assertNotRegex(corps, r"(?m)^    continue-on-error:\s*(true|\$\{\{)", "le job validate tolère l'échec")
        self.assertIn('-p "test_*.py"', corps, "le job validate ne lance plus toute la suite de tests")
        # L'étape qui lance la suite ne doit pas pouvoir être sautée (pas de « if: » sur cette étape).
        etapes = re.split(r"(?m)^      - ", corps)
        suite = [e for e in etapes if '-p "test_*.py"' in e]
        self.assertTrue(suite, "étape de la suite complète introuvable")
        for etape in suite:
            self.assertNotRegex(etape, r"(?m)^        if:", "l'étape de la suite complète est conditionnée (peut être sautée)")
            self.assertNotRegex(etape, r"(?m)^        continue-on-error:\s*true", "l'étape de la suite complète tolère l'échec")


class GardeFousBridge(unittest.TestCase):
    def test_source_et_marches_canoniques(self):
        self.assertEqual(bridge.SOURCE, "ALIGN_MTF_PRO_V25")
        self.assertEqual(bridge.ALLOWED_SYMBOLS, {"BTCUSD", "XAUUSD"})

    def test_port_dedie_et_ports_interdits(self):
        self.assertTrue({3000, 4000, 5001} <= bridge.FORBIDDEN_PORTS, "anciens ports réautorisés")
        import inspect
        ecoute = inspect.getsource(bridge.main)
        self.assertIn('os.environ.get("ALIGN_TV_BRIDGE_PORT", "4100")', ecoute,
                      "le port d'écoute réel du bridge (main) n'est plus 4100")

    def test_fraicheur_non_relachee(self):
        self.assertGreater(bridge.ACTIVE_MAX_AGE_MS, 0, "fenêtre de fraîcheur nulle : le bridge rejetterait tout")
        # 150 s : passation du 3 déc. (remplace le 90 s du 19/11). Ne jamais aller au-delà sans nouvelle décision.
        self.assertLessEqual(bridge.ACTIVE_MAX_AGE_MS, 150_000, "fraîcheur du prix relâchée")
        self.assertEqual(bridge.MTF_BAR_GRACE_MS, 150_000, "MTF grace must match documented webhook delivery delay")
        self.assertEqual(bridge.ENTRY_BAR_GRACE_MS, 30_000, "entry trigger freshness must remain strict")
        self.assertEqual(set(bridge.REQUIRED_TIMEFRAMES), {"M1", "M3", "M5", "M10", "M15", "M30", "M45", "H1", "H2", "H4", "D1", "W1"})


if __name__ == "__main__":
    unittest.main()
