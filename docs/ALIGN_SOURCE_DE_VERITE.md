> ## ⚠️ ARCHIVE HISTORIQUE — NON AUTORITATIVE
>
> Ce fichier conserve des décisions et descriptions anciennes, parfois contradictoires avec l'état actuel.
> **Il ne constitue plus la source de vérité et aucune instruction opérationnelle ci-dessous ne doit être appliquée telle quelle.**
>
> **Référence canonique unique : [docs/ALIGN_ARCHITECTURE.md](ALIGN_ARCHITECTURE.md)** — architecture, indicateur actif, règles de signal, chaîne TradingView → bridge → bot → Telegram/live.
> **Procédure de maintenance : [AGENTS.md](../AGENTS.md)** — branche, tests, PR, garde-fous et limites de production.
>
> Le dépôt, la branche et le SHA doivent être vérifiés à chaque intervention. Les notes historiques ne remplacent jamais le code actif ni les validations runtime.

# ALIGN — notes historiques de source de vérité

Ce fichier est un historique de décisions. Il ne prévaut pas sur les sources canoniques actuelles.
En cas de contradiction, **docs/ALIGN_ARCHITECTURE.md et le code actif de main font foi**.
# ALIGN — notes historiques de source de vérité

Ce fichier conserve des notes historiques pour les mainteneurs. Il ne définit pas le système actuel et ne gagne jamais contre l'architecture active. Pour les flux, composants, branches et règles de production, lire `docs/ALIGN_ARCHITECTURE.md` et `AGENTS.md`. Une note historique doit être revalidée dans le code et les PR avant d'être réutilisée.

## 1. Identité du projet

**Un seul projet, deux appellations historiques :** `ALIGN TRADING` est le nom canonique du produit et `Trading Auto` / `trading-auto` est un ancien nom technique du même projet. Ce n'est ni un second dépôt, ni un second serveur à maintenir, ni une version concurrente. Toute demande ou trace mentionnant Trading Auto doit être rattachée à ce dépôt canonique après vérification de la branche et du SHA. Pour toute nouvelle mise à jour, utiliser exclusivement ce dépôt et une PR vers `main`. Ne jamais créer de copie parallèle ni supprimer de code historique sans inventaire de provenance et comparaison.

| Élément | Valeur canonique | Pièges connus (NE PAS utiliser) |
|---|---|---|
| Projet | **ALIGN TRADING** | Loki / KEEP, Inside Dombes, Nino & Luciole : autres projets |
| Dépôt | `adelkhatra-bit/trading-align-` | `trading-dashboard-4000` (autre projet) |
| Branche du code | `main` | — |
| Branche des données publiées | `live-data` (racine : `live.json` et, si créé, `fermes.json` uniquement) | Aucun code/HTML/docs/workflow/Pine/JS ; ne jamais la fusionner dans `main` |
| Indicateur de données/bridge (unique) | `align-bot/pine/ALIGN_MTF_PRO_v25.pine` | Tout autre script ne peut alimenter le BOT ou le bridge |
| Compagnon visuel (clôtures de bougies) | `align-bot/pine/ALIGN_MTF_PRO_v24.pine` | Visuel uniquement : aucune alerte sortante, aucun bridge, aucune donnée consommée par ROBOT V12 ; autres `v24*`, propositions et diffs = historique |
| Titre TradingView | `ALIGN MTF PRO v25 (Inside)` (court : `ALIGN MTF v25`), Pine `//@version=6` | Tout autre titre = mauvais script |
| Marchés actifs | BTC, GOLD (`BTCUSD`, `XAUUSD`) uniquement | Aucun autre marché ne peut être analysé, suivi, routé ou publié ; toute ancienne donnée hors périmètre est purgée de l'état persistant et n'est jamais restaurée |
| Bot Telegram | `@align_mtf_adel_bot` | — |
| Bande live | `docs/live/align-bande-live.user.js` (Tampermonkey) | Copies locales anciennes (12.2.3, 12.2.4…) |
| Bridge TradingView canonique | Worker mailbox Cloudflare → `align_tv_mailbox_feeder.py` → `align-bot/align_tv_bridge.py` dans le runner GitHub (`127.0.0.1:4100`) | Ancien serveur Node/extension/MT5 : retiré de `main` par la PR #960 fusionnée ; snapshot de référence conservé dans `archive/pre-align-scope-cleanup-20261125` |

### Périmètre strict de `live-data`

La branche `live-data` ne transporte que les données générées à la racine : `live.json` et `fermes.json` (ce dernier est créé par le BOT au besoin). Elle ne contient aucun code, page HTML, workflow, documentation ou indicateur. Le code et la page live restent exclusivement dans `main`. Le snapshot `archive/live-data-full-tree-20261125` est une sauvegarde historique de l'ancien arbre complet : il n'est ni une branche de développement ni une source de déploiement. Le contrôle CI vérifie automatiquement le contenu distant de `live-data`.

## 2. Chaîne de données de production

```
TradingView · Pine v25 · 2 alertes (BTCUSD et XAUUSD)
  → Cloudflare Worker `align-tv-mailbox` · POST /ingest/tradingview
  → Durable Object · dernier payload brut par symbole (pas de validation MTF)
  → `align_tv_mailbox_feeder.py` · GET /mailbox puis POST inchangé
  → `align_tv_bridge.py` · runner GitHub, 127.0.0.1:4100 (unique validation)
  → `align-bot.yml` · GET /bridge/robot-v12/mtf
  → `align-bot/align_bot.py` · filtres news / R:R / risque / mémoire
  → Telegram (@align_mtf_adel_bot) + publication live-data/live.json
  → bande live (texte, animations, voix)
```

Le script compagnon `ALIGN_MTF_PRO_v24.pine` peut rester chargé sur le graphique pour ses visuels de clôture de bougie. Il ne fait pas partie de la chaîne de données : aucune alerte sortante, aucun webhook, aucun bridge et aucune lecture par ROBOT V12. Son tableau MTF reprend les directions clôturées du v25 et signale séparément les divergences en formation. Ses niveaux Entry/SL/TP, zones Fibonacci et signaux indépendants sont désactivés par défaut pour éviter un second plan concurrent. Le v25 reste l'unique source des snapshots et décisions transmises au BOT.

Le bridge Python est éphémère dans le runner du workflow : **4100 n'est pas un service permanent du PC** et ne doit pas être exposé par un tunnel public. Le Worker ne remplace pas le bridge : il transporte et conserve le JSON brut. Le feeder le transmet sans compléter ni réécrire ses champs ; `BridgeStore` dans `align_tv_bridge.py` est l'unique validateur MTF.

### Zone M15 « veille » (décision du propriétaire, 13/12/2026)

- Quand le plan Pine M15 est valide mais NON confirmé et sans plan candidat (score < 60, retournement non confirmé…), le bridge publie `robotV12.zoneWatch` : uniquement la zone d'entrée (`entryZoneLow/High`), le sens déduit de la géométrie du plan Pine et `confirmed: false`. Jamais Entry, SL ni TP.
- Fail-closed : aucune zone si le plan est invalidé, TP1 atteint, risque/gain insuffisant, prix hors plan (sous le SL ou au-delà du TP1), géométrie incohérente ou unité de validation incohérente avec la stratégie. Aucun seuil de confirmation n'est modifié.
- Verrou du plan gelé (indicateurs or et BTC, identique) : un plan publié reste figé 30 minutes minimum (entrée, SL, TP et zone). Une clôture 15 min sans confirmation ne l'efface pas pendant le verrou. Une bougie 1 min qui clôture au-delà du stop invalide le plan immédiatement, sans attendre une seconde clôture. Un nouveau plan n'apparaît qu'après invalidation ou TP1 atteint, à la clôture 15 min suivante.
- Le détecteur rapide ne la lit que si le snapshot M15 est frais et son âge borné (`Plan.watch_zone_now`) ; elle n'entre pas dans la signature des événements (pas de doublon).
- Telegram : une ligne « 📍 Zone M15 : bas → haut • plan <sens> non confirmé » (FR/EN) remplace « Pas de plan confirmé » dans la carte « ÇA MONTE/BAISSE FORT », est insérée en 3e ligne de la préalerte et figure dans « Savoir plus ». Texte identique d'un tick à l'autre ; BTC et GOLD restent séparés.

### Source séparée MICROPULSE_SIMPLE (décision du propriétaire, 13/12/2026)

Micropulse Simple (scalp M1 : ligne blanche = entrée, rouge = SL, verte = TP) est un indicateur TradingView **indépendant**. Ses alertes suivent un chemin **parallèle** qui ne touche ni `BridgeStore`, ni ROBOT V12, ni le coach, ni « Je prends cette position ». **Mise à jour 21/12/2026 (décision du propriétaire, « pour le max de profit et pour que ça soit clair ») :** une ENTRÉE Micropulse n'est annoncée qu'aux niveaux du plan visuel ALIGN confirmé (Pine v25 / `plan_indicateur`) : entrée, SL du plan, TP = cible la plus loin parmi TP2 puis TP1 ; sens identique au plan, prix dans la zone, R:R ≥ 2, sinon rien n'est annoncé. Les SORTIES ne sont jamais filtrées. Pour l'or, une entrée exige en plus la confirmation du dollar (DXY 1 h : SHORT si > +0,03 %, LONG si < -0,03 %, DXY absent ou périmé = refus). Le reste du chemin est inchangé :

```
TradingView · Micropulse (ENTRY/SORTIE LONG/SHORT) → Worker · POST /ingest/tradingview (source MICROPULSE_SIMPLE)
  → Durable Object « MICRO:<symbole> » (boîte distincte des boîtes ALIGN)
  → `align_tv_mailbox_feeder.py` · GET /micropulse (jamais compté dans le verdict du relais ALIGN)
  → `align_tv_bridge.py` · MicropulseStore (align_micropulse.py), GET /bridge/micropulse
  → `align_bot.py` · diffuser_micropulse → chaîne Telegram de SON marché uniquement
```

- Le marché vient du graphique réel (`tickerid`), jamais d'un libellé libre ; BTC et GOLD ne se mélangent jamais ; aucun repli sur une autre chaîne.
- Les niveaux d'ENTRÉE viennent du plan visuel ALIGN confirmé (voir la mise à jour ci-dessus) ; les SORTIES gardent les niveaux Micropulse reçus. Aucun niveau fabriqué ; géométrie, fraîcheur (3 min), cours présent et écart entrée/cours ≤ 1 % sont vérifiés, sinon rien n'est annoncé (fail-closed).
- Le message est épuré (demande d'Adel, 13 déc.) : titre en couleur « 🟢/🔴 ENTRÉE LONG/SHORT » (ou « 🏁 SORTIE LONG/SHORT »), « ⚡ SCALP · marché », ENTRY / SL / TP en majuscules (gras), R:R et l'étiquette courte « 📡 Micropulse ». Le « ce n'est pas le plan ALIGN », le risque élevé et les explications sont derrière le bouton « 🧠 Savoir plus » placé au-dessus des autres boutons. Il n'est jamais une entrée ALIGN (le titre « ENTRÉE SHORT » ne déclenche ni son, ni coach, ni position suivie : `est_entree` reste faux), n'ouvre aucune position suivie par le coach et ne porte pas le bouton « Je prends cette position ».
- Contexte de zone (demande d'Adel, 13 déc. : « avertir seulement ») : si l'ENTRY tombe dans une FVG non comblée H4/H1/M15 (même calcul `structure_fvg` que l'indicateur, bougies du bot du MÊME marché, ignorées si elles s'écartent de plus de 1 % de l'ENTRY), le message ajoute UNE ligne « ⚠️ Dans une FVG H4 » ; le détail (bornes de la FVG, dernier plus haut/bas M15/M5 situé entre l'ENTRY et le TP) est dans « Savoir plus ». Strictement informatif : le signal, ses niveaux et sa livraison ne changent pas, aucun niveau d'entrée n'est créé, ALIGN et le coach ne l'utilisent pas. Données absentes ou erreur de calcul : message identique à avant.
- Position dans le range (demande d'Adel, 13 déc.) : le message Micropulse indique où l'ENTRY se situe entre le dernier plus bas et le dernier plus haut M15 (`structure_fvg`) : « ✅ Bas du range (22 %) » / « ⚠️ Haut du range (75 %) » / « ➖ Milieu du range (50 %) » (✅ = LONG en bas ou SHORT en haut ; ⚠️ = LONG en haut ou SHORT en bas ; seuils 33 % / 67 %). « Savoir plus » donne la place restante jusqu'au bord du range. Information seulement : jamais bloquant, aucun niveau ajouté ; rien si l'ENTRY est hors du range (cassure) ou si le range est trop étroit.
- Zéro doublon : événement marqué « vu » avant l'envoi ; anti-rafale 5 min par marché et sens ; une SORTIE n'est annoncée que si l'entrée de MÊME sens a été livrée sur Telegram (une entrée refusée n'ouvre rien ; LONG et SHORT ne s'écrasent jamais).
- Micropulse = scalp M1 uniquement : toute unité de temps autre que « 1 » est refusée (Worker et bot) ; un niveau booléen ou non numérique est supprimé avant toute conversion.
- Mise en file Telegram (429) : l'entrée garde son autorisation Micropulse à la reprise, n'est plus livrée après 3 min (prix périmé), n'ouvre le scalp qu'une fois livrée et est annulée si sa SORTIE arrive avant la reprise.
- Limite connue : le relais Micropulse vit avec le relais « boîte aux lettres » du workflow (pont local, mode par défaut). Si `ALIGN_TV_API_URL` pointe vers un pont EXTERNE, le feeder n'est pas lancé et la source Micropulse reste simplement inactive (aucun message, aucune erreur) : le pont externe devrait relayer `/micropulse` lui-même.
- Retour arrière : retirer l'alerte Micropulse dans TradingView (plus aucun message), ou revenir sur la PR.

### Canal de présentation ALIGN LIVE (séparé des décisions)

La scène `docs/live/index.html` lit uniquement le résumé public `live-data/live.json`, publié par le BOT à partir du bridge TradingView/Pine v25. Le duo Thomas/Leïla ne lit aucun prix ni niveau Entry/SL/TP et ne décide d'aucun signal.

Pour synchroniser les répliques et les voix sans dépendre du quota ntfy, le Worker expose un canal de présentation dans un Durable Object séparé nommé `LIVE_SHOW` :
- la page ALIGN LIVE publie une paire de répliques via `GET /show/publish` ;
- le userscript TradingView lit cette paire via `GET /show/state` et la prononce uniquement si **COACH VOCAL ON** ;
- les événements vocaux (locuteur, langue, texte, durée) et l'état ON/OFF sont relayés vers la scène, qui anime la bouche de Thomas ou de Leïla ;
- l'ID `LIVE_SHOW` est distinct des boîtes `BTCUSD` et `XAUUSD` ; aucune donnée de présentation n'entre dans `BridgeStore`, le calcul MTF ou le moteur de signaux.

Ce canal ne remplace pas ntfy pour les autres usages du bot et ne change pas la chaîne de données Pine v25 → BridgeStore → ROBOT V12.

Le BOT peut aussi être configuré pour lire un bridge HTTPS externe via les secrets `ALIGN_TV_API_URL` et `ALIGN_TV_READ_TOKEN`. Cette voie remplace la voie mailbox dans le workflow ; elle ne doit être activée que si l'URL et le stockage visés ont été explicitement vérifiés. Ne jamais déduire l'identité du serveur à partir du seul chemin HTTP.

### Ancien chemin local — retiré de main, archive historique conservée

Le serveur Node historique sur le port 4000, son cache MTF, l'extension `tradingview-analyzer`, les outils MT5 et l'ancienne interface locale ont été retirés de l'arbre actif `main` par la PR #960, fusionnée le 25/11/2026 (merge commit `f0d2d59a92a0512451e7b87bd9c733edad10688c`). Le snapshot intégral antérieur est conservé dans `archive/pre-align-scope-cleanup-20261125`, à partir du commit `d6c342ef3e779aa17aa2cab0b6fd4ea22d05e853`. Ces fichiers historiques ne sont ni des composants de production ni des sources autorisées pour le BOT ; ne pas les restaurer dans `main`.

Le bridge exige les 12 UT du contrat Python. L'UT active du graphique peut être l'une des 9 UT acceptées par le BOT (M1, M5, M15, M30, H1, H2, H4, D1, W1) ; cela ne dispense jamais le payload de contenir M3, M10 et M45.

Règle : quand `ALIGN_REQUIRE_TV_BRIDGE=1`, **aucun repli** sur des niveaux calculés ailleurs. Si une UT manque ou est périmée, le BOT reste en `WAIT` et n'émet aucun signal.

### Telegram : chemin applicatif unique

- **Bot applicatif** : `align-bot/align_bot.py` (`@align_mtf_adel_bot`).
- **Réception** : un seul thread `boucle_polling_telegram_tracee` appelle `getUpdates` et acquitte rapidement l'interface des callbacks. Il conserve toutefois un seul lot en vol : l'offset Telegram n'avance qu'après le dispatch complet par `recevoir_updates_telegram` / `traiter` et la sauvegarde de `state.json`. Un arrêt avant cette confirmation laisse les updates redélivrables par Telegram. La boucle principale ne lance pas un second `getUpdates`.
- **Sortie** : les appels applicatifs passent par `telegram()` puis `_telegram_sortant_autorise`; un blocage `TELEGRAM_PULL_BLOCK` n'est pas une livraison et ne doit jamais être compté comme telle.
- **Commandes de diagnostic** : `/statut` et `/audit` restent sur le chemin rapide; `/diag` est traité par `traiter`, uniquement en chat privé, avec expéditeur = chat = propriétaire. Il interroge en lecture la même route MTF que le bot pour BTC et GOLD, affiche l'UT active et le nombre d'UT fraîches, inspecte le plan Pine M15 (Entry/SL/TP1/TP2, géométrie, R/R et déclencheur clôturé), indique l'état du détecteur rapide (thread, événements reçus/routés/rejetés/perdus et file), puis les compteurs de livraison Telegram réellement acceptés par l'API et les erreurs/blocages. Il lit aussi `RUNNER_TEMP/align_diag.json` pour les compteurs STALE. Aucune écriture, aucun payload, identifiant privé ni secret n'est exposé. Le compteur « plans Entry/SL/TP acceptés par Telegram » n'augmente qu'après une réponse Telegram `ok=true` pour un message contenant les quatre niveaux.
- **Périmètre applicatif** : le seul bot applicatif est `align-bot/align_bot.py`. L'ancien serveur Node, son bus d'agents et l'extension locale ont été retirés de `main` par la PR #960 fusionnée. L'archive historique n'est pas un runtime et ne doit pas être rebranchée au bot Telegram.
- Les contrôles `getMe` / `getWebhookInfo` des workflows sont des précontrôles d'identité et de réception; ils ne remplacent pas le chemin applicatif du bot ni un test de livraison.

## 2 bis. Séparation entre IA de marché et agents de code

- L'IA runtime du BOT sert uniquement aux commentaires de marché à partir des données ALIGN. Elle ne reçoit aucun rôle de maintenance GitHub et ne doit créer ni modifier de code, de branche, de PR, de workflow, de secret ou de publication.
- Les workflows de watchdog et d'auto-réparation produisent des diagnostics destinés à un mainteneur humain. Ils ne délèguent pas de tâche à Copilot ou à un autre agent de code.
- Aucun relais Copilot CLI/cloud-agent, profil d'agent personnalisé ou mécanisme d'assignation automatique d'agent de code n'est autorisé dans le runtime actif.
- Un outil externe peut lire un dépôt public ; ces règles de dépôt ne remplacent pas les permissions GitHub. Toute modification de visibilité, de collaborateur ou d'accès d'application doit être contrôlée dans les paramètres GitHub.

## 3. Règles d'unité de temps (confusion connue)

- Le **plan** (Entry / SL / TP1 / TP2) est calculé sur **M15 clôturé**.
- Le **déclencheur** dépend de la stratégie : SCALPING = M1, DAY = M5, SWING = H1.
- **Suivi en direct après un TP** (bridge Pine obligatoire) : quand le dernier TP est touché, le coach ne calcule aucun niveau local. Il lit le plan Pine M15 frais, confirmé et de même sens ; si ce plan donne un TP1/TP2 au moins 25 % plus loin que le TP touché, il annonce « Nouveau SL » (au TP précédent) et le TP suivant (jamais plus de 5 TP). Plan absent, périmé, opposé ou sans niveau plus loin : le coach conclut « OBJECTIF FINAL ATTEINT » comme avant. Hors bridge, le calcul local historique est inchangé.
- Un même timeframe ne doit avoir **qu'une seule** direction dans un message.
  Correctif en PR #1131 : le tableau v25 affiche les directions des 11 dernières bougies clôturées
  et indique séparément le sens de la bougie en formation. Les 12 directions du payload bridge,
  leurs horodatages de clôture et les compteurs macro sont calculés sur les dernières clôtures ;
  aucune direction MTF en formation n'est présentée comme une confirmation Telegram.
- Un TP déjà touché ne redevient jamais un objectif ; un signal dont le SL est dépassé n'est jamais réémis.

## 4. Fusion : qui peut fusionner quoi

- Le ruleset GitHub `ALIGN main - aucune fusion sans tests verts` est actif sur la branche par défaut. Son état vérifié le 20/11/2026 bloque la suppression et les mises à jour non-fast-forward, exige le contrôle `validate` et ne déclare aucun acteur de contournement. Recontrôler le ruleset dans GitHub avant chaque release.
- **Fusion manuelle uniquement.** Aucun workflow, bot ou agent ne fusionne une PR automatiquement. Toute fusion exige l'approbation explicite du propriétaire, après revue complète du diff, validation des contrôles requis sur le SHA exact et vérification du fonctionnement réel concerné.
- Le contrôle `validate` vert est nécessaire, mais ne prouve pas à lui seul les connexions live ni le bon fonctionnement en production.
- Une PR = un sujet. Partir de `main` à jour ; ne jamais réutiliser une branche appartenant à une autre PR.
## 5. Secrets (noms et rôles uniquement — jamais les valeurs ni leur état)

| Secret | Rôle |
|---|---|
| `TELEGRAM_TOKEN` | Bot Telegram |
| `GROQ_API_KEY`, `ANTHROPIC_API_KEY` | Fournisseurs IA |
| `GEMINI_API_KEY`, `OPENAI_API_KEY` | Fournisseurs IA de secours |
| `METAAPI_TOKEN`, `TOPSTEP_API_KEY`, `TOPSTEP_USERNAME` | Intégrations de compte, mode test |
| `ALIGN_TV_API_URL`, `ALIGN_TV_READ_TOKEN` | Bridge TradingView |

Ne jamais publier dans ce dépôt, les issues, les commentaires ou les logs publics la présence, l'absence, la validité ou la valeur d'un secret. Vérifier sa configuration uniquement dans l'environnement sécurisé prévu ; ne rapporter que le résultat strictement nécessaire, sans exposer sa valeur.
## 6. Interdits absolus

- **Aucune donnée inventée, simulée ou de remplacement** à la place d'une vraie donnée de l'indicateur v25.
  Si la vraie donnée manque ou est périmée : on n'émet rien (`WAIT`) et on signale la panne, on ne comble jamais le trou.
  Appliqué par les tests : `test_align_tv_bot_gate.py` (le bot exige le bridge TradingView par défaut)
  et `test_align_tv_bridge.py::test_rejects_missing_required_timeframe_instead_of_fabricating_it`.
- Aucun ordre broker réel ; `AUTO_TRADE` et `TOPSTEP_REEL` restent à `0` tant que le propriétaire ne dit pas « réel ».
- Ne jamais afficher, copier ou committer la valeur d'un secret.
- Ne jamais modifier le design, les animations ou l'indicateur sans demande explicite.
- Ne jamais supprimer un fichier, une branche ou une PR contenant du travail non intégré ou dont la provenance n'est pas établie.

## 7. Accès et automatisation de code

- Les relais Copilot CLI/cloud-agent, les profils GitHub Copilot personnalisés et l'assignation automatique d'agents de code sont retirés du périmètre actif ALIGN. Les signalements de panne restent des rapports destinés à un mainteneur humain.
- Les clés GROQ/ANTHROPIC/GEMINI/OPENAI restent des fournisseurs IA runtime du BOT pour les commentaires de marché, avec plafond journalier et repli interne. Elles ne donnent aucun accès d'écriture au dépôt.
- Le dépôt étant public, les fichiers restent lisibles par des services IA externes. Le code du dépôt ne peut pas interdire cette lecture ; cela nécessite de rendre le dépôt privé et de contrôler séparément les permissions GitHub. Ce changement de visibilité n'est pas effectué ici car il peut impacter Pages et la publication publique `live-data`.
- Le secret historique COPILOT_GITHUB_TOKEN n'est plus référencé par les workflows ALIGN. Sa suppression des paramètres GitHub Actions reste à effectuer par un propriétaire du dépôt.
- Le ruleset actif de `main` exige `validate` et aucun acteur ne peut le contourner ; les merges restent soumis à la revue humaine et à l'autorisation du propriétaire.


## 8. Branches, rôles, lecteurs et écrivains — proposition documentaire (23/11/2026)

| Branche | Rôle | Lecteurs / consommateurs | Écrivains |
|---|---|---|---|
| `main` | Code, workflows et validation canoniques | Workflow validation; worker `align-bot.yml` après validation push main; CI PR main | Mainteneurs via PR/merge; worker bot publie l'état sur `live-data` |
| `live-data` | Données publiques/live (`live.json`) | Pages et consommateurs externes (configuration exacte Pages/Cloudflare NON VÉRIFIÉE) | Worker `align-bot.yml` via publication data; aucun code |
| `audit/chatgpt-pilotage` | Rapports de vérification, audit, notes | Mainteneurs humains | Documentation audit seulement; aucun runtime |
| `fix/ci-triggers` | Correctif E1 désormais intégré (historique) | — | — |

**Précision:** Le code du Worker `align-tv-mailbox` et sa liaison à la mailbox sont présents dans le dépôt. Les journaux du BOT #1075 (24/11/2026) confirment une lecture mailbox réussie et un relais jusqu'au bridge runner ; cette preuve ne valide pas les alertes TradingView, dont les payloads ont ensuite été rejetés pour `missing_mtf_timeframe:tf=M3`. Les lecteurs externes de `live-data` et la configuration complète de GitHub Pages restent à inventorier.


## 9. GitHub Actions — inventaire canonique et anti-doublons (30/11/2026)

Référence contrôlée : `main` SHA `ff6b559d6c740ac83a611c052b7923e20a793511` (après les merges #1275, #1278 et #1267). Ce chapitre complète la source de vérité existante ; il n'existe pas de second document canonique Actions.

### Inventaire des définitions actives

Douze fichiers YAML ont été relevés dans `.github/workflows` :

| Fichier | Nom affiché | Déclencheur vérifié |
|---|---|---|
| `ai-check.yml` | ALIGN contrôle IA (manuel) | `workflow_dispatch` |
| `align-repair-enrichment.yml` | ALIGN Enrichissement manuel des incidents | `workflow_dispatch` avec `run_id` |
| `align-bot-rollover.yml` | ALIGN worker rollover | `workflow_dispatch` |
| `align-bot-validation.yml` | ALIGN MTF validation | `workflow_call`, push filtré, PR vers main |
| `align-bot.yml` | ALIGN MTF BOT (signaux BTC + Gold Telegram) | calendrier toutes les 6 h, `workflow_dispatch` |
| `align-bot-relance-auto.yml` | ALIGN relance automatique après fusion | push sur `main` filtré sur le code du bot (hors tests et `.md`), attente de 3 min puis `workflow_dispatch` de `align-bot.yml` en « Run long » ; l'ancien worker passe la main de lui-même (`surveiller_releve`) |
| `align-fast-healthcheck.yml` | ALIGN FAST HEALTHCHECK (Telegram + IA + TradingView) | `workflow_dispatch` |
| `align-mailbox-secrets.yml` | ALIGN boîte aux lettres — pose du jeton de lecture | `workflow_dispatch`, push filtré |
| `align-workflow-watchdog.yml` | ALIGN Workflow Watchdog | `workflow_run: completed`, `workflow_dispatch` |
| `audit-messages.yml` | ALIGN audit des messages envoyés (manuel) | `workflow_dispatch` |
| `metaapi-check.yml` | ALIGN MetaApi vérification | `workflow_dispatch`, push filtré |
| `sniper-replay.yml` | ALIGN rejeu entrée sniper (manuel) | `workflow_dispatch` |
| `topstep-check.yml` | ALIGN Topstep vérification | `workflow_dispatch`, push filtré |

Les fichiers `align-watchdog-branch-validation.yml` et `align-watchdog-branch-validation-2.yml` ne sont pas présents dans l'arbre `main` contrôlé. Les entrées visibles dans Actions ne justifient pas de supprimer un fichier actif de `main` : leur provenance doit être retrouvée (branche, ancien nom, historique ou cache de l'interface).

### Cause identifiée de la multiplication des runs (état avant consolidation)

Avant consolidation, deux superviseurs écoutaient les fins de workflows via `workflow_run` :

- `align-workflow-watchdog.yml` est l'unique propriétaire des événements `workflow_run` : détection des échecs, annulations BOT inattendues, runs périmés et retry limité aux erreurs réseau transitoires de validation.
- `align-repair-enrichment.yml` est désormais manuel : il enrichit, à la demande, le rapport watchdog d'un run sélectionné par son ID. Il ne crée plus de run à chaque fin de workflow.

Cette séparation supprime le double abonnement événementiel sans perdre la détection automatique. Le rapport watchdog est créé automatiquement ; le coordinateur manuel peut ensuite y rattacher les détails de réparation sur le même SHA, sans ouvrir un deuxième ticket.

L'API Actions avait précédemment renvoyé `total_count=15259`. Ce total est un relevé historique distinct et ne doit pas être confondu avec le contrôle du 30/11/2026 ci-dessous. Les runs historiques sont des traces d'audit, pas des définitions de workflow à supprimer.

Inventaire exhaustif des métadonnées des runs Actions le 30/11/2026, snapshot arrêté à 23:57 UTC : l'API renvoie `total_count=15315`. Les 154 pages (100 éléments par page, 15 éléments sur la dernière) ont toutes été récupérées, sans erreur de pagination : 15 315 enregistrements de runs ont été parcourus individuellement au niveau des métadonnées (ID, workflow, branche, SHA, horodatage et état). Limite explicite : cet inventaire n'ouvre pas les 15 315 journaux de jobs individuellement ; les journaux détaillés sont contrôlés séparément pour les runs qui présentent un risque ou un échec pertinent.

Répartition des principaux noms historiques observés : `ALIGN Coordinateur de réparation automatique` 3 596 et `ALIGN Auto Repair Coordinator` 550 (4 146 exécutions historiques sous les deux noms) ; `ALIGN Workflow Watchdog` 3 593 ; `ALIGN MTF validation` 3 222 ; `ALIGN Copilot Issue Relay` 911 ; BOT BTC+GOLD 958 ; ancien BOT multi-marché 188 ; Pages 539 ; `ALIGN fusion automatique contrôlée` 498 ; rollover 464. Ces noms et volumes décrivent l'historique des exécutions, pas les définitions actives actuelles. Les anciens workflows de coordinateur, de fusion automatique, de relais Copilot et l'ancien workflow multi-marché ne figurent pas dans les 12 fichiers YAML actifs de `main`.

États lors du relevé initial : 8 209 succès, 4 260 ignorés, 1 500 annulés, 1 345 échecs et 1 run en cours. Le run BOT `46293236161`, seul run alors actif, a terminé ensuite avec succès à 23:57:35 UTC : distribution actualisée, 8 210 succès, 4 260 ignorés, 1 500 annulés et 1 345 échecs. Les échecs sont répartis sur des branches et révisions historiques ; ils ne prouvent pas un échec du SHA courant. L'historique n'est pas effacé pour fabriquer une liste verte.

Vérification après le merge #1275 (merge SHA `957240869d680f504a27ddb6637006f9f97a1200`, le 29/11/2026 à 23:14:58 UTC) : dans les 12 runs observés après cette consolidation, aucun run du workflow historique `ALIGN Coordinateur de réparation automatique` et aucun run du workflow manuel `ALIGN Enrichissement manuel des incidents` n'a été créé automatiquement. Les 4 runs `ALIGN Workflow Watchdog` observés après le merge sont tous en succès. Cela confirme que le double abonnement a cessé de générer des runs dans cette fenêtre ; cela ne supprime pas l'historique antérieur.

Validation MTF de la PR documentaire #1279 : run `46324501891` terminé avec succès sur le SHA `79f6ba4dfc3d35fde8e66ab2454310eb59fbbdfb` (compilation Python, identité/live-data, JS de la bande, Worker Cloudflare, actionlint, tests ciblés et suite MTF complète). La PR #1279 a ensuite été fusionnée dans `main` par le merge commit `6d149c40daa11fe52822e3bbfe88e295a00ee24e` ; son seul fichier modifié est ce document. Le déploiement Pages `46325190163` sur ce merge SHA est terminé avec succès.

Worker BOT `46293236161` : terminé avec succès sur son SHA de démarrage `a2614ab4c519e347709fa6aa75670b41441f8cfe` (antérieur aux merges de fin de soirée). Les précontrôles Telegram, IA réelle et bridge TradingView BTC/GOLD sont verts ; l'analyse du worker, l'audit de mémoire après migration, la génération de clé de sauvegarde, les deux sauvegardes mémoire, le contrôle du bridge après worker et la sanitisation des logs sont terminés avec succès. Le contrôle final « bridge obligatoire — échec signalé » a été ignoré parce que le bridge était prêt. Cela confirme ce cycle sur son ancien SHA, pas une validation live de chaque changement ultérieur. `AUTO_TRADE=0` et `TOPSTEP_REEL=0` restent imposés par le workflow ; aucun ordre broker réel n'est autorisé.

### Source de vérité fonctionnelle

| Fonction | Source unique |
|---|---|
| Validation code, PR et push | `align-bot-validation.yml` |
| Worker production Telegram et publication | `align-bot.yml` |
| Rollover contrôlé | `align-bot-rollover.yml` |
| Transport mailbox et pose du jeton | `align-mailbox-secrets.yml` |
| Santé rapide | `align-fast-healthcheck.yml` |
| Supervision événementielle des fins | `align-workflow-watchdog.yml` |
| Enrichissement manuel d'un incident existant | `align-repair-enrichment.yml` |
| Audits et replays manuels | Workflow spécialisé correspondant |

Règles :
1. Un seul workflow de production BOT ; aucun superviseur ne démarre le poller Telegram.
2. Un seul validateur MTF canonique ; les autres workflows peuvent l'appeler via `workflow_call`, sans recopier la suite de tests.
3. Un seul propriétaire de la supervision événementielle. L'autre mécanisme doit être intégré au propriétaire ou rendu manuel après tests.
4. Les workflows de diagnostic ne publient pas sur `live-data`, ne modifient pas la mémoire de production et n'envoient pas de message Telegram.
5. Ne jamais annuler un worker BOT actif pour nettoyer l'historique ; sa mémoire doit être sauvegardée et son arrêt gracieux.
6. L'historique des runs est une trace d'audit : ne pas effacer les succès/échecs pour donner artificiellement une liste verte. Supprimer une définition seulement après preuve de redondance, inventaire de ses consommateurs, diff revu et validation.
7. Aucun merge sans diff complet, contrôles verts sur le SHA exact et autorisation explicite.

### Contrôles de consolidation

1. Vérifier que le watchdog est le seul abonné aux événements de fin et que le coordinateur manuel enrichit le même rapport par SHA.
2. Vérifier que les déclencheurs des workflows actifs correspondent chacun à une fonction distincte.
3. Vérifier qu'un succès ne crée aucun incident, qu'un échec éligible crée un seul rapport, qu'un échec transitoire reçoit au plus un retry et que le BOT n'est jamais relancé par un superviseur. Le coordinateur manuel doit enrichir le rapport existant par SHA sans doublon.
4. Inventorier les anciens noms/branches avant suppression.
5. Exécuter actionlint, compilation, tests ciblés et suite MTF complète sur la PR et son SHA.
6. Contrôler réellement Telegram, bridge et snapshots Pine ; une CI verte ne suffit pas pour déclarer la production saine.

État de cette consolidation : branche dédiée `fix/align-single-workflow-supervisor-20261130`, issue de `main` SHA `4395709174766b9748e840e7445c55fb526cc706`. Un seul workflow conserve `workflow_run`; l'enrichissement auto-repair devient manuel et ciblé par ID. Aucun run historique, worker, `main` ou `live-data` n'est supprimé ou modifié.
