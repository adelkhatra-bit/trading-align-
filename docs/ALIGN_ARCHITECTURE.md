# ALIGN — l'architecture réelle

**Ce document est la seule référence d'architecture du projet.**
Écrit le 26 décembre 2026, à partir du code vérifié ligne par ligne, pas de mémoire.

Tout autre document qui décrit une architecture différente est périmé. Chacun porte
désormais un bandeau qui renvoie ici.

---

## 1. Il n'y a qu'un seul indicateur

**`ALIGN TABLEAU`** — `align-bot/pine/ALIGN_TABLEAU.pine`

Il remplace à lui seul le bandeau v25, l'ARBITRE et le tableau des ZONES. Il ne lit aucun
autre indicateur : tout est recalculé sur place, ce qui lui permet de tourner sur l'or et
sur le BTC en même temps sans dépendre d'une liaison entre indicateurs.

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

## 3. Les verrous par marché — à lire avant de toucher un réglage

Le code impose ses propres valeurs sur l'or et sur le BTC, **quoi que dise la fenêtre de
réglages** :

```pine
sensSource = estOr ? "H1 + H4" : estBtc ? "M15 + M5 (actuel)" : sensReglage
```

| réglage | BTC | or |
|---|---|---|
| Le sens vient de | M15 + M5 | H1 + H4 |
| Pivots gardés | 600 | 150 |
| Pivots de la semaine | oui | non |
| Entrée au bord de la zone | non | oui |
| Stop collé à la structure | non | non |
| Envoi vers Telegram | toujours | toujours |
| Stop maximum | 3 ATR | 2 ATR |

Ces verrous ont été posés après le 24 décembre, où l'alerte BTC avait tourné pendant neuf
minutes avec les réglages de l'or.

Le 26 décembre, les deux graphiques affichaient **le réglage de l'autre marché**. Le moteur
ne s'était pas trompé — les verrous ont tenu — mais la légende mentait à l'œil humain. Les
réglages verrouillés portent désormais un cadenas 🔒 et ne s'affichent plus dans la légende.

---

## 4. VERSION_MOTEUR — le garde-fou à ne jamais oublier

`VERSION_MOTEUR` est écrit dans le Pine et voyage dans chaque alerte. Le bot lit la valeur
du dépôt (`align_tableau_source.version_attendue()`) et la compare à celle de l'alerte. S'il
y a un écart, il écrit `version_ok=False` et prévient : « Alerte TradingView pas à jour ».

**Il faut l'avancer dès qu'une règle d'entrée change. Sans exception.**

Le 25 décembre, la PR #1638 a corrigé les pré-alertes en rafale **sans avancer le numéro**.
Résultat : le graphique corrigé et le graphique périmé portaient tous les deux
`M1-20261224-13`, et il est devenu impossible de les distinguer. Le graphique d'Adel est
resté sur le code du 24 décembre pendant deux jours sans que rien ne le signale — on l'a
découvert le 26 décembre en constatant des pré-alertes à deux minutes d'intervalle, ce que
la règle des dix minutes de #1638 rend impossible.

Un écart de version moteur **avertit, il ne bloque pas** : il remplit `avis`, jamais `refus`.
La fraîcheur temporelle de l'événement est contrôlée séparément par `decider()` ; elle ne
transforme pas cet avertissement de version en refus.

---

## 5. Ancien moteur : ce qui reste et ce qui est réellement neutralisé

Le nom v25 subsiste dans certains contrôles historiques. Il ne désigne plus l'indicateur
canonique : **ALIGN TABLEAU** (`align-bot/pine/ALIGN_TABLEAU.pine`) produit les
événements officiels consommés par `TableauStore` puis `diffuser_tableau()`.

| Élément | État du code |
|---|---|
| `worker.js` · `TABLEAU_SOURCE` | Source du flux officiel |
| `worker.js` · `SOURCE` / `/health` | Ancienne étiquette v25 conservée pour compatibilité |
| `align-mailbox-secrets.yml` | Vérifie encore cette étiquette, puis teste aussi la route `/tableau` |
| `TableauStore` / `/bridge/tableau` | Magasin utilisé pour les décisions et annonces TABLEAU |
| `BridgeStore` / `/bridge/robot-v12/mtf` | Ancien chemin encore présent et interrogé par `fetch_tv_mtf()` |
| `MicropulseStore` | Flux séparé ; `MICROPULSE_TELEGRAM_ACTIF=False` |

**Limite importante :** `un_tour()` interroge toujours l'ancien endpoint MTF. Le verrou
`ALIGN_TABLEAU_CANONICAL_ONLY=1` ajouté au worker de production empêche l'ancien
`agent()` de créer un nouveau plan quand aucune position historique n'est ouverte.
Les anciennes positions éventuellement présentes dans `cle["trade"]` restent
suivies transitoirement par l'ancien chemin. Elles n'ont pas encore été migrées vers
`agenda_positions` ; supprimer maintenant le `BridgeStore` ou son appel risquerait
de casser leur suivi.

Les anciennes alertes de zones (`prevenir_zone()` et `prevenir_signal_zone()`),
qui lisaient le flux ZONES historique et pouvaient publier un « ESSAI DE ZONE » avec des
objectifs estimés, sont désactivées lorsque le worker tourne en mode TABLEAU canonique.
Les pré-alertes officielles doivent venir des événements `ZONE_APPROCHEE` et
`PREPARATION` du TABLEAU.

Le contrôle de version dans `align_tableau_source.controler()` est un avertissement,
pas un refus. Le Pine du dépôt porte actuellement `VERSION_MOTEUR = M1-20261228-65`.
La version réellement chargée dans une alerte TradingView n'est pas lisible depuis GitHub :
elle reste à vérifier dans TradingView, sans créer ni modifier d'alerte.

---

## 6. Alertes TradingView : état à vérifier en direct

Le dépôt ne permet pas de lire la configuration des alertes actuellement enregistrées
dans le compte TradingView. Les états « vivante », « dormante » ou « sans déclenchement »
mentionnés dans d'anciens audits ne doivent donc pas être considérés comme une vérification
actuelle.

Le script canonique du dépôt est `ALIGN TABLEAU`, version moteur
`M1-20261228-65`. Cela ne prouve pas que les alertes actives utilisent cette version,
ni qu'un webhook récent a été reçu.

**Aucune alerte TradingView ne doit être créée, modifiée ou supprimée sans accord explicite.**
La preuve de fonctionnement exige un événement réel et traçable de bout en bout :
TradingView → Worker → relais → `TableauStore` → `diffuser_tableau()`
→ acceptation Telegram. Un endpoint joignable avec `events=[]` prouve seulement
le transport, pas la réception d'un signal.

**DXY** reste consultatif et ne déclenche jamais une entrée BTC ou GOLD. Le Worker TABLEAU
n'accepte que BTCUSD et XAUUSD.

---

### Pourquoi on ne peut pas « couper les bips » événement par événement

Dans TradingView, `alert()` est **à la fois la sonnerie et le tuyau de données**. Supprimer
le bip d'un événement revient à priver le Worker de cet événement. Et une seule alerte
« Any alert() function call » n'a qu'un seul réglage de notification.

La seule bonne réponse est donc de **réduire les événements à la source** — c'est ce que
fait #1638 avec son minimum de dix minutes entre deux pré-alertes.

---

## 7. Mode démo et mode réel

Le mode démo est une vitrine commerciale : beau, fictif, figé, remis à zéro au
rafraîchissement. **Il n'écrit jamais en base et ne prouve jamais rien.** Seul le mode réel
fait foi : vraies données, vraie sauvegarde, vraie persistance, vrai rendu client.

Un dépôt vert ne prouve pas qu'ALIGN fonctionne. **La seule preuve est le trajet complet,
de TradingView jusqu'à Telegram.**
