# ALIGN — l'architecture réelle

**Ce document est la seule référence d'architecture du projet.**
Mis à jour le 29 décembre 2026, à partir du code vérifié ligne par ligne, pas de mémoire.

Tout autre document qui décrit une architecture différente est périmé. Chacun porte
désormais un bandeau qui renvoie ici.

---

## 1. Il n'y a qu'un seul indicateur

**`ALIGN TABLEAU`** — `align-bot/pine/ALIGN_TABLEAU.pine`

Il remplace à lui seul le bandeau v25, l'ARBITRE et le tableau des ZONES. Il ne lit aucun
autre indicateur : tout est recalculé sur place, ce qui lui permet de tourner sur l'or et
sur le BTC en même temps sans dépendre d'une liaison entre indicateurs.

Règle d'entrée de la version M1-20261231-73 : le moteur travaille sur la bougie M1 clôturée.
Les structures clôturées M1, M3 et M5 doivent confirmer le même sens. Le filtre directeur
reste propre au marché : BTC (M15 + M5, sans veto journalier opposé) ; GOLD (H1 + H4,
avec le contrôle journalier prévu par le Pine). GOLD peut sélectionner un OB Daily, H4, H1, M15 ou M5 à partir du filtre directeur H1/H4/M5 déjà validé ; le Daily opposé reste veto, mais un Daily neutre ne supprime plus un OB H1/H4 valide. Les OB touchés sont comparés sur leur entrée au milieu exact (50 %), avec priorité au timeframe supérieur à 0,25 ATR15 près. Avant confirmation M1, un bloc supérieur ou plus favorable peut remplacer le candidat inférieur. BTC conserve son chemin OB5 historique. Pour les zones structurelles non-OB, LONG vise la borne basse du support vert et SHORT la borne haute de la résistance rouge ; les véritables OB conservent le milieu exact, quel que soit leur timeframe. Le classement élimine d'abord les blocs dont le stop hors zone, avec un coussin de 0,10 ATR15 ou 3 ticks, dépasserait 0,75 ATR15 ou serait inférieur au plancher ; un OB invalide ne se substitue pas silencieusement à une autre zone. Un OB touché mais trop large ne déclenche pas de repli vers une zone pivot sur la même bougie. Les confirmations M1/M3/M5 et les filtres directeurs restent obligatoires. Les TP utilisent les prochains niveaux structurels opposés calculés par ALIGN TABLEAU (zones pivot et OB du côté opposé), à au moins 1R. Si l'une de ces structures se trouve entre l'entrée et 1R, le plan OB est refusé au lieu de viser au-delà de l'obstacle ; les multiples de R ne servent que de repli lorsqu'aucune cible structurelle n'existe. Pour les autres zones, le prix de référence reste au bord favorable : bas en LONG, haut en SHORT. bonCotePlan interdit un plan lorsque le prix a déjà traversé le niveau ; le mode strict exige ensuite un retest depuis le bon côté.

Vérifié le 26 décembre sur les deux graphiques d'Adel : **un seul indicateur chargé par
graphique, aucun autre**.

### Ce qu'il calcule et qui décide vraiment

| élément | rôle |
|---|---|
| Direction EMA20 / EMA50 par unité de temps | décide |
| **RSI (5 min et 15 min)** | **décide** — refuse d'acheter au-dessus de 70, de vendre sous 30 |
| Zones : supports, résistances, order blocks | décide (entrées et objectifs s'y posent) |
| Vides de prix (FVG) | informe |
| Liquidité (sommets et creux non pris) | informe |
| Volume | **ne décide pas** — mesuré le 25 décembre, rejeté : il fait perdre |

Le filtre RSI a été mesuré sur 34,7 jours de BTC en 5 min : la règle seule perd
3 341 points, avec le filtre elle en gagne 1 174, et elle fait mieux dans 3 périodes sur 4.
Le volume, mesuré sur les mêmes bougies, fait retomber le résultat à −5 871 points.

---

## 2. Le chemin d'un signal, de bout en bout

```
TradingView · ALIGN TABLEAU
        │  alert()  →  une seule alerte « Any alert() function call » par graphique
        ▼
Cloudflare Worker · cloud/align-tv-mailbox/worker.js
        │  POST /ingest/tradingview     (source attendue : ALIGN_TABLEAU)
        │  GET  /tableau?symbol=…       (jeton ALIGN_TV_MAILBOX_TOKEN)
        ▼
align-bot/align_tv_mailbox_feeder.py   (boucle de 10 s)
        │  POST 127.0.0.1:4100/ingest/<jeton>
        ▼
align-bot/align_tv_bridge.py · TableauStore
        │  GET /bridge/tableau?symbol=…
        ▼
align_bot.lire_tableau  (toutes les 20 s)  →  diffuser_tableau  →  Telegram
```

### Règle absolue du transport

**Aucun maillon ne recalcule un prix.** Entrée, stop et objectifs sont ceux que le
graphique a envoyés, recopiés tels quels jusqu'à Telegram. Un écart entre TradingView et
Telegram est donc toujours un défaut de transport, jamais un désaccord de calcul.

---

## 3. Règles d'entrée par marché

La règle d'entrée est exécutée dans le moteur M1 de ALIGN_TABLEAU.pine.
M1 autorise le déclenchement ; les structures clôturées M1, M3 et M5 doivent être
alignées dans le même sens. Les filtres directeurs restent spécifiques au marché.

| Contrôle | BTC | GOLD |
|---|---|---|
| Filtre directeur | M15 + M5 ; le jour ne doit pas être opposé | H1 + H4 + M5 ; aucune de ces grandes unités ne doit être opposée, y compris le jour |
| Déclencheur | confirmation M1 clôturée | confirmation M1 clôturée |
| Confirmation structurelle | M1 = M3 = M5 | M1 = M3 = M5 |
| Prix du plan | OB structurel : quart intérieur ; autres zones : bord | OB structurel : quart intérieur ; autres zones : bord |
| Protection | prix du bon côté, puis retest depuis le bon côté | prix du bon côté, puis retest depuis le bon côté |
| Pivots gardés | 600 | 150 |
| Pivots de la semaine | oui | non |
| Stop maximum | 3 ATR | 2 ATR |

Le verrou bonCotePlan interdit un plan si le prix a déjà traversé l'entrée.
En mode strict, f_toucheEntree exige que le retour se fasse depuis le bon côté.
Les confirmations M1/M3/M5 sont lues sur des structures clôturées, pas sur des bougies inachevées.

---

## 4. VERSION_MOTEUR — le garde-fou

Le Pine du dépôt porte VERSION_MOTEUR = M1-20261231-73.
Chaque événement transporte cette version jusqu'au bot. Toute version différente
est refusée pour un nouveau PLAN ou une PREPARATION, même si son format historique est lisible.
Le bot envoie un refus explicite au lieu d'annoncer une entrée périmée.

Les versions historiques listées dans VERSIONS_LISIBLES ne servent qu'à reprendre le
suivi d'une position déjà ouverte (TP, déplacement de stop, sortie). Elles ne peuvent
jamais créer un nouveau plan ni une nouvelle pré-alerte. Les versions 65 et 66 sont
admises uniquement pour terminer le suivi des positions qu'elles avaient déjà ouvertes.
En particulier, la version 66 était la version de production avant cette mise à jour :
ses TP, déplacements de stop et sorties restent recevables, mais ses nouveaux plans sont
refusés. Seule la version exacte M1-20261231-73 est autorisée pour les nouveaux PLAN et PREPARATION. Les versions M1-20261231-72, M1-20261230-71, M1-20261230-70, M1-20261230-69 et M1-20261229-68 restent lisibles uniquement pour le suivi des positions déjà ouvertes.

DEBUT_MOTEUR est fixé au 31 décembre 2026 à 15 h 31, heure de Paris, pour empêcher le rejeu des plans antérieurs à la règle d'entrée directionnelle. Avant publication TradingView, cette heure doit être avancée à l'heure réelle de mise en service. La sélection OB multi-unités et les TP structurels ne rejouent donc pas les bougies antérieures comme si ces règles avaient été actives.

---

## 5. Identité des positions, TP et sorties

Chaque événement conserve le `tickerid` exact du graphique, en plus du marché, de la référence de position et du moteur. Les graphiques XAUUSD de fournisseurs différents partagent le marché GOLD dans le relais, mais leurs événements ne doivent jamais être rattachés à la même position. Un événement de suivi doit aussi concorder avec le sens, l'Entry et le niveau du TP concerné. Si l'identité ne concorde pas, l'événement est isolé comme orphelin et n'est pas attribué au trade.

Les webhooks sont traités selon l'heure de la bougie TradingView (`bar_time`), pas selon leur heure d'arrivée HTTP. Cela évite qu'un TP d'une bougie précédente soit traité après un stop simplement parce que son webhook est arrivé plus tard. Sur une même bougie, la fermeture `PLAN_EFFACE` est traitée avant les événements TP : c'est le contrat du Pine, qui donne priorité au stop lorsqu'un stop et un objectif sont touchés sur la même bougie. Le TP tardif de cette bougie n'est accepté que si la fermeture dit explicitement `DERNIER TP ATTEINT`, jamais après `STOP TOUCHE`.

Le moteur porte de un à trois niveaux actifs, selon le réglage du plan : `TP1`, puis éventuellement `TP2` et `TP3`. TP2 peut être repoussé une fois et TP3 jusqu'à cinq fois ; un déplacement de cible n'est pas un nouveau TP. Un TP absent du PLAN ne peut jamais être annoncé, compté ou utilisé comme prix de clôture. Le nombre affiché à la sortie est donc `x/y`, où `y` est le nombre de niveaux présents dans le PLAN initial (au plus 3) et `x` le nombre d'objectifs confirmés avant le SL.

Un `STOP TOUCHE` reste une sortie par SL, même si le résultat est positif. Le message précise s'il s'agit du SL initial ou d'un SL suiveur réellement déplacé, puis affiche le PnL transmis par le graphique et les TP confirmés avant la sortie. Les statistiques séparent SL initiaux et SL suiveurs ; elles comptent les SL suiveurs gagnants, perdants et neutres d'après le prix réel de sortie, sans les reclasser comme des sorties au TP.

---

## 6. Chaîne unique : ALIGN TABLEAU

TradingView ALIGN TABLEAU (Pine)
        → alert() sur M1 uniquement
        → Cloudflare Worker TABLEAU_SOURCE
        → /tableau?symbol=BTCUSD ou XAUUSD
        → align_tv_mailbox_feeder.py
        → align_tv_bridge.py / TableauStore
        → /bridge/tableau?symbol=...
        → align_bot.lire_tableau()
        → diffuser_tableau()
        → agenda_positions (position uniquement après livraison Telegram réussie)
             ├→ Telegram
             └→ construire_live() → live-data/live.json → docs/live/index.html

Le Worker et TableauStore refusent tout intervalle différent de 1. Le endpoint /health
annonce explicitement canonicalSource=ALIGN_TABLEAU ; le workflow de déploiement vérifie
les endpoints /tableau de BTC et GOLD, pas seulement l'ancienne boîte /mailbox.
Le verrou n'est pas seulement une variable du workflow :
- `align_bot.main()`, `align_tv_mailbox_feeder.main()` et `align_tv_bridge.main()` imposent eux-mêmes `ALIGN_TABLEAU_CANONICAL_ONLY=1` avant de démarrer leur boucle/serveur ;
- `wrangler.toml` fixe la même valeur pour le Worker ; le Worker est fermé par défaut si la variable est absente ;
- en production, seuls les événements `ALIGN_TABLEAU` sont acceptés. Les anciennes sources sont ignorées et les routes de lecture MTF/Micropulse retournent HTTP 410 ;
- le feeder ne lit que `/tableau`, et le bot neutralise les décisions locales/MTF ainsi que les scanners concurrents.

Les routes et classes historiques de compatibilité restent présentes dans le code et dans les tests hérités, mais elles ne sont plus exposées par les processus de production. Le mode de compatibilité de test local exige simultanément `ALIGN_TABLEAU_CANONICAL_ONLY=0` et `ALIGN_TABLEAU_TEST_ALLOW_LEGACY=1`. La valeur de production `ALIGN_TABLEAU_CANONICAL_ONLY=1` est prioritaire ; ne jamais définir le drapeau de test dans Cloudflare.

Les anciens enregistrements déjà présents dans les Durable Objects MTF/Micropulse ne sont pas effacés par ce verrou : ils deviennent inaccessibles depuis les routes de production, mais leur purge physique doit être réalisée séparément par le propriétaire après vérification des positions encore ouvertes. La file officielle TABLEAU et le coffre `HISTORIQUE` ne doivent pas être purgés.

diffuser_tableau() est le seul chemin qui valide les événements et écrit l'agenda des
positions et les statistiques officielles. Toute décision négative terminale est
mémorisée et un PLAN refusé est marqué « refusee » : il ne peut pas devenir une position
active. La publication publique exige en plus annoncee=True, après livraison Telegram
réussie. Un PLAN reçu mais non traité, refusé, expiré ou non livré reste absent du live.
Les événements de suivi des positions déjà ouvertes restent préservés.

construire_live() relit exclusivement les événements ALIGN TABLEAU et l'agenda dérivé
de ces événements. Il ne reprend ni le vote MTF local ni les anciens snapshots. Le JSON
public ne contient aucun prix, Entry, SL ou TP ; il expose uniquement l'état, le biais,
le profil et la source ALIGN_TABLEAU. La page live affiche cette même source et conserve
les animations et commentaires, sans afficher de compteur MTF obsolète.

---

## 7. Alertes TradingView : configuration à vérifier en direct

Le dépôt ne permet pas de lire les alertes actuellement enregistrées dans le compte
TradingView. Il ne prouve donc pas que les alertes existantes sont actives ou
qu'elles utilisent le bon instantané de script.

Tous les appels alert() de ALIGN_TABLEAU.pine sont verrouillés par
bonneUT = timeframe.period == "1". Le Worker et TableauStore appliquent le
même verrou côté réception. Il faut une alerte Any alert() function call sur
le graphique M1 de BTC et une sur le graphique M1 de GOLD. Aucune alerte par
unité de temps supplémentaire.

TradingView conserve le code du script au moment de la création de l'alerte.
Une alerte existante peut donc encore exécuter l'ancien moteur 65 après la mise
à jour du graphique. Il faut contrôler la version réellement reçue dans le journal
du bridge. Aucune nouvelle alerte n'est créée par ce dépôt ; toute mise à jour ou
recréation d'une alerte existante reste une action manuelle, après accord explicite.
Un événement réel et traçable est nécessaire pour valider toute la chaîne :
TradingView → Worker → relais → TableauStore → diffuser_tableau() → Telegram.

DXY reste consultatif et ne déclenche jamais une entrée BTC ou GOLD. Le Worker
TABLEAU n'accepte que BTCUSD et XAUUSD.

---

### Pourquoi on ne peut pas couper les bips événement par événement

Dans TradingView, alert() est à la fois la sonnerie et le tuyau de données.
Supprimer le bip d'un événement revient à priver le Worker de cet événement.
La bonne réponse est de réduire les événements à la source : toutes les alertes
sont verrouillées sur M1 et le minimum d'espacement entre pré-alertes reste appliqué
par le Pine.

## 8. Mode démo et mode réel

Le mode démo est une vitrine commerciale : beau, fictif, figé, remis à zéro au
rafraîchissement. **Il n'écrit jamais en base et ne prouve jamais rien.** Seul le mode réel
fait foi : vraies données, vraie sauvegarde, vraie persistance, vrai rendu client.

Un dépôt vert ne prouve pas qu'ALIGN fonctionne. **La seule preuve est le trajet complet,
de TradingView jusqu'à Telegram.**


## 9. IA et commentaires

L'IA runtime peut expliquer l'état du marché et produire des commentaires contextuels ; elle ne décide jamais d'une entrée et ne crée aucun Entry, SL ou TP. Les agents de code et l'IA runtime sont deux rôles séparés. La seule autorité pour un nouveau signal officiel reste ALIGN TABLEAU. Les informations locales ou macroéconomiques peuvent être présentées comme contexte secondaire clairement étiqueté, jamais comme un signal concurrent.

La fusion de toute PR et le déploiement restent des actions manuelles soumises à l'approbation explicite du propriétaire ; aucun agent ne les exécute de sa propre initiative.


## Entrées M1 — OB et zones structurelles (v72)

Le détecteur M1 dédié confirme à la deuxième clôture : la bougie source opposée est franchie par une clôture M1. Il est exécuté dans le moteur M1 unique. Ses quatre bornes sont retournées dans `Etat` et servent aussi aux rectangles affichés : aucun second détecteur et aucune requête MTF supplémentaire. Quand le retournement M1 est cohérent avec un OB acheteur ou vendeur, le bloc devient la zone du plan : entrée au milieu exact à 50 % pour les deux sens ; stop juste hors du bloc avec une marge `max(0,10 × ATR15, 3 ticks)`. Une zone structurelle non-OB utilise le bord favorable : bas du support en LONG, haut de la résistance en SHORT. Le même calcul alimente le plan, le dessin, les préalertes et Telegram. En mode `Nouveau (M1)`, le chemin historique `f_conf` ne peut plus créer un PLAN : seul le retournement M1 autorise l'entrée et les bougies M1/M3/M5 doivent être alignées. Un plan en attente est annulé si le SL est touché avant le retest (mèche sous le SL en LONG, au-dessus en SHORT). Le risque OB est accepté uniquement entre 0,10 et 0,75 ATR15 ; sinon le plan est refusé (fail-closed). Le plan est marqué `vOB` pour que le bridge et Telegram appliquent la même validation. La correction MGC v70 est conservée.

Les lignes de classement et les niveaux de pré-entrée utilisent aussi `f_entreeZone` : le calcul d'approche reste mesuré au bord proche pour prévenir avant le contact, mais le niveau d'entrée et le contrôle de distance au TP partent du vrai prix d'entrée (bas LONG, haut SHORT, milieu des OB). Le dessin des OB M5 ne relance plus un second détecteur `f_ob()` dans `f_reperes` : il consomme `aB5/aH5/vB5/vH5` exportés par l'unique moteur M1 via `Etat`. Ainsi, le rectangle M5 acheteur/vendeur et le moteur utilisent les mêmes bornes, sans ajouter de requête `request.security`. Le texte des alertes de zone GOLD reflète aussi le filtre réel : il nomme H1 neutre/contre, H4 neutre/contre, M5 non aligné ou Daily opposé, au lieu d'affirmer « rien ne bloque » lorsque le moteur refusera le plan.
