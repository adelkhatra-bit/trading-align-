# ALIGN — source de vérité GitHub Actions

État : 29 novembre 2026  
Dépôt : `adelkhatra-bit/trading-align-`  
Branche de référence : `main`  
SHA de référence : `9ecec87ed7259dcbca69bb3722146e9bea383cb8`

Ce document complète `docs/ALIGN_SOURCE_DE_VERITE.md` et définit les rôles et règles anti-doublons de GitHub Actions.

## Inventaire de `.github/workflows` sur main

Douze fichiers YAML actifs ont été relevés :

| Fichier | Nom affiché | Déclencheur vérifié |
|---|---|---|
| `ai-check.yml` | ALIGN contrôle IA (manuel) | `workflow_dispatch` |
| `align-auto-repair.yml` | ALIGN Coordinateur de réparation automatique | `workflow_run: completed` |
| `align-bot-rollover.yml` | ALIGN worker rollover | `workflow_dispatch` |
| `align-bot-validation.yml` | ALIGN MTF validation | `workflow_call`, push filtré, PR vers main |
| `align-bot.yml` | ALIGN MTF BOT (signaux BTC + Gold Telegram) | calendrier toutes les 6 h, `workflow_dispatch` |
| `align-fast-healthcheck.yml` | ALIGN Fast Healthcheck | workflow de contrôle rapide (déclencheurs à confirmer sur le fichier complet) |
| `align-mailbox-secrets.yml` | ALIGN boîte aux lettres — pose du jeton de lecture | `workflow_dispatch`, push filtré |
| `align-workflow-watchdog.yml` | ALIGN Workflow Watchdog | `workflow_run: completed`, `workflow_dispatch` |
| `audit-messages.yml` | ALIGN audit des messages envoyés (manuel) | `workflow_dispatch` |
| `metaapi-check.yml` | ALIGN MetaApi vérification | `workflow_dispatch`, push filtré |
| `sniper-replay.yml` | ALIGN rejeu entrée sniper (manuel) | `workflow_dispatch` |
| `topstep-check.yml` | ALIGN Topstep vérification | `workflow_dispatch`, push filtré |

Les fichiers `align-watchdog-branch-validation.yml` et `align-watchdog-branch-validation-2.yml` ne sont pas présents dans l'arbre `main` contrôlé. Les entrées visibles dans Actions ne justifient pas de supprimer un fichier actif de `main` : leur provenance doit être retrouvée (branche, ancien nom, historique ou cache UI).

L'API Actions a renvoyé `total_count=15259` pour l'historique du dépôt. Les 500 exécutions des cinq premières pages ont été échantillonnées ; elles montrent surtout les répétitions de `align-auto-repair.yml`, `align-workflow-watchdog.yml`, `align-bot-validation.yml` et `align-bot.yml`. Les 15 259 exécutions n'ont pas été ouvertes individuellement : ce document ne prétend pas à un audit individuel exhaustif.

## Cause identifiée de la multiplication

Deux superviseurs écoutent les fins de workflows via `workflow_run` :

- `align-workflow-watchdog.yml` écoute les fins de plusieurs workflows de contrôle, du BOT et de Pages.
- `align-auto-repair.yml` écoute lui aussi les fins de plusieurs workflows de contrôle et du BOT.

GitHub crée un run du superviseur pour chaque événement correspondant, même si le job est ensuite ignoré par une condition `if`. En particulier, le coordinateur auto-repair filtre les échecs au niveau du job, pas du déclencheur : les fins réussies peuvent aussi créer une entrée de run avec job ignoré.

C'est une duplication de supervision et du bruit dans Actions, pas la preuve de 15 259 copies du code du bot. Les répétitions du BOT sont aussi expliquées en partie par son calendrier volontaire de six heures et les validations associées.

## Source de vérité fonctionnelle

| Fonction | Source unique |
|---|---|
| Validation code, PR et push | `align-bot-validation.yml` |
| Worker production Telegram et publication | `align-bot.yml` |
| Rollover contrôlé | `align-bot-rollover.yml` |
| Transport mailbox et pose du jeton | `align-mailbox-secrets.yml` |
| Santé rapide | `align-fast-healthcheck.yml` |
| Supervision événementielle des fins | Un seul propriétaire à conserver après consolidation |
| Audits et replays manuels | Workflow spécialisé correspondant |

Règles :
1. Un seul workflow de production BOT ; aucun superviseur ne démarre le poller Telegram.
2. Un seul validateur MTF canonique ; les autres workflows peuvent l'appeler via `workflow_call`, sans recopier la suite de tests.
3. Un seul propriétaire de la supervision événementielle. L'autre mécanisme doit être intégré au propriétaire ou rendu manuel après tests.
4. Aucun run de validation supplémentaire pour tester un nettoyage qui ne touche pas un chemin validé.
5. Les workflows de diagnostic ne publient pas sur `live-data`, ne modifient pas la mémoire de production et n'envoient pas de message Telegram.
6. Ne jamais annuler un worker BOT actif pour nettoyer l'historique ; sa mémoire doit être sauvegardée et son arrêt gracieux.
7. L'historique des runs est une trace d'audit : ne pas effacer des succès/échecs pour donner artificiellement une liste verte. Supprimer une définition seulement après preuve de redondance, inventaire de ses consommateurs, diff revu et validation.
8. Aucun merge sans diff complet, contrôles verts sur le SHA exact et autorisation explicite.

## Plan de correction

1. Consolider watchdog et auto-repair pour qu'un seul workflow soit abonné aux événements de fin ; préserver le rapport d'incident par SHA, le fingerprint de blocage et le retry transitoire autorisé.
2. Retirer le déclenchement événementiel redondant uniquement après déplacement et tests des fonctions qu'il possède.
3. Tester qu'un succès ne crée pas de run de réparation inutile, qu'un échec éligible crée un seul incident, qu'un échec transitoire reçoit un seul retry et que le BOT n'est jamais relancé par un superviseur.
4. Inventorier les anciens noms/branches avant suppression.
5. Exécuter actionlint, compilation, tests ciblés et suite MTF complète sur la PR et son SHA.
6. Contrôler réellement Telegram, bridge et snapshots Pine ; une CI verte ne suffit pas pour déclarer la production saine.

## État

Document créé sur une branche documentaire dédiée. Il ne modifie ni `main`, ni `live-data`, ni les workflows actifs. Aucun run historique, fichier workflow ou worker n'a été supprimé ou arrêté.
