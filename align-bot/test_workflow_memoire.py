"""La mémoire du bot (state.json) ne doit plus se perdre à chaque déploiement : attente de l'ancien worker, sauvegarde à clé unique."""
import pathlib
import unittest

WF = pathlib.Path(__file__).resolve().parent.parent / ".github" / "workflows" / "align-bot.yml"


class MemoireDuBot(unittest.TestCase):
    def setUp(self):
        self.t = WF.read_text(encoding="utf-8")

    def test_sauvegarde_a_cles_uniques_jamais_la_cle_fixe(self):
        start = self.t.index("Clé unique de sauvegarde de la mémoire")
        end = self.t.index("Sanitiser le journal du relais TradingView", start)
        save = self.t[start:end]
        self.assertNotIn("key: align-etat-${{ github.run_id }}\n", save)                 # clé fixe refusée à l'arrêt (cache immuable)
        self.assertIn("steps.cle_sauvegarde.outputs.a", save)
        self.assertIn("steps.cle_sauvegarde.outputs.b", save)                           # deuxième exemplaire
        self.assertEqual(save.count("actions/cache/save@v5"), 2)
        self.assertEqual(save.count("if: always()"), 3)                                 # clé + 2 sauvegardes, même sur annulation

    def test_relay_log_is_not_uploaded_as_a_post_job_artifact(self):
        # Keep diagnostics in the job output; avoid artifact finalization after GitHub
        # marks the job completed (403 "job is completed").
        self.assertNotIn("Archiver le journal du relais TradingView", self.t)
        self.assertNotIn("align-tv-relay-log-", self.t)
        self.assertIn("Sanitiser le journal du relais TradingView", self.t)

    def test_restauration_par_prefixe_et_attente_de_l_ancien_worker_avant(self):
        self.assertIn("restore-keys: align-etat-", self.t)                              # les nouvelles clés commencent par ce préfixe
        self.assertLess(self.t.index("Attendre la fin de l'ancien worker"), self.t.index("Récupérer la mémoire du robot"))

    def test_attente_bornee_et_fail_closed(self):
        bloc = self.t[self.t.index("Attendre la fin de l'ancien worker"):self.t.index("Récupérer la mémoire du robot")]
        # L'incertitude sur l'ancien worker ne doit jamais autoriser une mémoire potentiellement périmée.
        self.assertNotIn("continue-on-error: true", bloc)
        self.assertIn("< 900", bloc)                                                    # attente plafonnée à 4 minutes
        self.assertIn('x["id"] < me', bloc)                                           # n'attend que les workers plus anciens
        self.assertIn("except Exception as ex:", bloc)
        self.assertIn("raise SystemExit", bloc)                                      # erreur API = arrêt
        self.assertIn("time.time() - debut < 900", bloc)
        self.assertIn("délai de 900 s atteint", bloc)                                # expiration = arrêt

    def test_worker_checkout_exactement_le_commit_valide(self):
        checkout = self.t[self.t.index("uses: actions/checkout@v7"):self.t.index("name: Attendre la fin de l'ancien worker")]
        self.assertIn("ref: ${{ github.sha }}", checkout)
        self.assertNotIn("github.event.workflow_run", checkout)
        self.assertIn("WORKER_CHECKOUT_SHA=$ACTUAL_SHA", checkout)
        self.assertIn("EXPECTED_SHA", checkout)

    def test_signaux_utilise_des_actions_node_24(self):
        # Node 20 : GitHub affiche un warning de dépréciation à chaque run du worker. Aucune épingle v4 ne doit revenir.
        for ancienne in ("actions/checkout@v4", "actions/cache/restore@v4", "actions/cache/save@v4", "actions/upload-artifact@v4"):
            self.assertNotIn(ancienne, self.t)
        self.assertIn("uses: actions/checkout@v7", self.t)
        self.assertIn("uses: actions/cache/restore@v5", self.t)
        self.assertIn("uses: actions/cache/save@v5", self.t)
        self.assertIn("uses: actions/upload-artifact@v6", self.t)

    def test_lancement_manuel_garde_telegram_actif_par_defaut(self):
        # Un lancement manuel doit garder le poller actif jusqu’au prochain run planifié.
        bloc = self.t[self.t.index("workflow_dispatch:"):self.t.index("permissions:")]
        self.assertIn("duree_longue:", bloc)
        self.assertIn("default: true", bloc)
        self.assertIn("github.event_name == 'workflow_dispatch' && '300'", self.t)
        self.assertIn("inputs.duree_longue && '21000'", self.t)

    def test_worker_actif_jamais_annule_avant_sauvegarde(self):
        self.assertEqual(self.t.count("concurrency:"), 1)
        self.assertLess(self.t.index("  signaux:"), self.t.index("concurrency:"))      # 28 décembre : les contrôles du nouveau tournent pendant que l'ancien envoie
        bloc = self.t[self.t.index("concurrency:"):self.t.index("timeout-minutes: 355")]
        self.assertIn("group: align-bot", bloc)
        self.assertIn("cancel-in-progress: false", bloc)
        self.assertNotIn("cancel-in-progress: true", bloc)

    def test_le_suivant_est_toujours_lance_avant_la_fin_du_robot(self):
        import re
        crons = re.findall(r'- cron: "(\d+) \*/(\d+) \* \* \*"', self.t)
        self.assertEqual(len(crons), 1)
        minute, heures = map(int, crons[0])
        self.assertEqual(24 % heures, 0)      # intervalle constant, minuit compris
        duree = 21000
        self.assertIn(f"|| '{duree}' }}}}", self.t)
        retard_max, controles = 30 * 60, 10 * 60      # 14 min au plus mesurées ; validation plafonnée à 10 min
        self.assertLess(heures * 3600 + retard_max + controles, duree)

    def test_permissions_minimales(self):
        entete = self.t[self.t.index("permissions:"):self.t.index("jobs:")]
        self.assertIn("actions: read", entete)
        self.assertIn("contents: write", entete)                                         # uniquement la branche live-data (test_live_securite)
        self.assertNotIn("actions: write", entete)


if __name__ == "__main__":
    unittest.main()
