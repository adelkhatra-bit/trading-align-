# ALIGN — configuration canonique ALIGN TABLEAU → Cloudflare → ROBOT V12 / Telegram

## Périmètre et source de vérité

Indicateur actif et unique source des plans : `align-bot/pine/ALIGN_TABLEAU.pine` (`ALIGN TABLEAU`).

Marchés actifs : BTC (`BTCUSD`) et GOLD (`XAUUSD`) uniquement. Le bridge ne place aucun ordre broker.

Les anciens flux Pine v25 / `BridgeStore` MTF ne sont plus des sources de signaux. Le Worker refuse explicitement les payloads `ALIGN_MTF_PRO_V25`. Les fichiers historiques V25 ne doivent pas être remis sur un graphique ni réutilisés pour créer une alerte.

## Chaîne réellement utilisée par le BOT

```
TradingView · ALIGN_TABLEAU.pine
  → une alerte « Any alert() function call » par graphique (BTCUSD et XAUUSD)
  → Worker Cloudflare align-tv-mailbox · POST /ingest/tradingview
  → Durable Object « TABLEAU:<symbole> » · événements ALIGN_TABLEAU
  → align_tv_mailbox_feeder.py · GET /tableau?symbol=... puis POST inchangé
  → align_tv_bridge.py · TableauStore dans le runner GitHub, 127.0.0.1:4100
  → GET /bridge/tableau?symbol=... par align_bot.py
  → validation événement, anti-doublon, suivi et diffusion Telegram
  → @align_mtf_adel_bot + publication live-data/live.json
```

Le bridge Python sur 4100 est **éphémère, dans le même runner que le BOT**. Ce n'est pas le serveur local permanent du PC. Aucun tunnel public vers 4100 n'est requis ; le PC n'a pas besoin de rester allumé pour assurer le relais.

Le workflow de production démarre le bridge et le feeder lorsque le secret `ALIGN_TV_API_URL` externe n'est pas configuré et que le secret Cloudflare est disponible. Il crée alors des jetons aléatoires propres au run, masqués dans les logs. Le feeder lit les boîtes `/tableau` et `/micropulse`, puis transmet les événements sans recalculer les niveaux.

**Cas particulier :** si `ALIGN_TV_API_URL` et `ALIGN_TV_READ_TOKEN` sont configurés comme secrets, le BOT utilise ce bridge HTTPS externe à la place du bridge du runner. Cet endpoint doit fournir les contrats `/bridge/tableau` et `/bridge/micropulse`, avec la même séparation BTC/GOLD, les mêmes règles de fraîcheur et les mêmes validations. Une route `/bridge/robot-v12/mtf` seule n'est plus suffisante. Ne pas renseigner une URL simplement parce qu'elle répond.

## Alertes TradingView

Le script `ALIGN_TABLEAU.pine` est conçu pour une alerte unique par graphique : ses appels `alert()` transportent les événements (PLAN, préparation, objectifs, stop, zones et informations de contexte) avec le JSON correspondant.

Configuration à effectuer manuellement dans TradingView :

1. Ouvrir le graphique BTCUSD réel.
2. Ajouter `ALIGN TABLEAU`.
3. Vérifier que l'envoi JSON vers Telegram/bridge est activé dans les paramètres du tableau.
4. Créer une alerte avec la condition **Any alert() function call**.
5. Utiliser le webhook Cloudflare : `https://align-tv-mailbox.adel-khatra.workers.dev/ingest/tradingview`.
6. Répéter séparément sur le graphique XAUUSD réel.

Le symbole est déduit du ticker réel (`syminfo.tickerid`) ; le Worker et le bridge vérifient indépendamment la cohérence du marché. Aucun marché ne doit être choisi depuis un libellé libre.

Le Worker accepte le webhook sans jeton uniquement depuis les IP officielles TradingView. Aucun jeton d'ingestion n'est à ajouter à l'URL TradingView. Ne pas configurer de webhook direct vers `127.0.0.1:4100`.

**Important :** une alerte TradingView conserve une copie serveur du script et de ses paramètres au moment de sa création. Après validation d'une nouvelle version du script, le propriétaire doit remplacer uniquement l'alerte ALIGN concernée. Cette migration ne crée, ne supprime et ne modifie aucune alerte TradingView.

## Contrat ALIGN_TABLEAU

Le Worker accepte uniquement les sources actives `ALIGN_TABLEAU` et `MICROPULSE_SIMPLE`. Tout ancien payload `ALIGN_MTF_PRO_V25` est ignoré avec le motif `retired_source`.

Pour ALIGN TABLEAU, le transport vérifie notamment :

- l'événement autorisé (`PLAN`, `PLAN_EFFACE`, `TP1`, `TP2`, `TP3`, `STOP_DEPLACE`, `PREPARATION`, `RETOURNEMENT`, événements de zones et de contexte) ;
- l'unité d'émission attendue (`interval = 1`) ;
- le marché déduit de `tickerid`, limité à BTCUSD et XAUUSD ;
- les champs de niveaux connus, leur type et leur taille.

Le bridge `TableauStore` vérifie ensuite l'événement, sa fraîcheur, son marché, sa direction et la géométrie Entry/SL/TP. Un événement `PLAN` incomplet ou incohérent n'est jamais annoncé. Les événements d'information et de préparation ne deviennent jamais des entrées. Aucun niveau n'est inventé ni recalculé par le bot.

Les anciennes douze snapshots MTF V25 ne sont plus un contrat de production. ALIGN TABLEAU calcule son contexte MTF dans l'indicateur et transmet les événements de plan ; l'absence d'événement récent signifie « aucun événement reçu », pas une entrée implicite.

## Serveurs et routes

| Élément | Rôle réel | Route / contrat |
|---|---|---|
| Worker Cloudflare `align-tv-mailbox` | Réception et stockage des événements | `POST /ingest/tradingview` ; boîtes `TABLEAU:<symbole>` et `MICRO:<symbole>` |
| Feeder `align_tv_mailbox_feeder.py` | Lecture et transfert sans recalcul | `GET /tableau` et `GET /micropulse` |
| Bridge Python `align_tv_bridge.py` | Validation et stockage des événements Tableau | `POST /ingest/<jeton>`, `GET /bridge/tableau` |
| Bot `align_bot.py` | Contrôles métier, anti-doublon, diffusion | Lecture `/bridge/tableau`, envoi Telegram |
| Ancienne route `/mailbox` / `/bridge/robot-v12/mtf` | Ancien flux V25 MTF | Retirée du chemin canonique ; ne pas la réactiver |

## Vérifications et critères de fonctionnement

Le diagnostic doit établir, pour BTCUSD et XAUUSD, dans le même run :

- identité Worker = `ALIGN_TABLEAU` et route `/tableau` lisible avec authentification ;
- réception et transfert des événements Tableau vers le bridge local ;
- réponse `/bridge/tableau` avec le bon marché et une liste `events` valide ;
- validation de la géométrie Entry/SL/TP et de la fraîcheur avant diffusion ;
- anti-doublon, séparation BTC/GOLD, déduplication et persistance d'état ;
- message Telegram confirmé par l'API pour le propriétaire et les abonnés autorisés ;
- publication fraîche de `live-data/live.json`.

Une boîte vide est compatible avec une période sans événement ; elle ne prouve pas à elle seule que TradingView envoie toujours des alertes. Il faut distinguer transport joignable, événement reçu, événement validé et message réellement livré.

Un contrôle Telegram `getMe` ou `getWebhookInfo` ne prouve pas le fonctionnement des boutons. Un message Telegram livré n'est pas nécessairement une entrée. Un run de validation vert ne prouve pas le fonctionnement live.

## Sécurité et limites

- Ne jamais afficher ou committer les secrets `CLOUDFLARE_API_TOKEN`, `ALIGN_TV_MAILBOX_TOKEN`, `ALIGN_TV_INGEST_TOKEN`, `ALIGN_TV_READ_TOKEN`, `TELEGRAM_TOKEN` ni les URLs contenant un jeton.
- Ne pas lancer d'ordre broker réel ni activer l'auto-trading.
- Ne jamais reconstituer des niveaux Entry/SL/TP à partir de prix locaux ou de commentaires IA.
- Aucun tunnel vers 4100 n'est requis dans le flux runner.
- Ne pas utiliser l'ancien cache Node 4000 comme preuve du flux ALIGN TABLEAU.
- La CI ne compile pas Pine dans TradingView et ne prouve pas qu'une alerte serveur est créée avec le script courant.
