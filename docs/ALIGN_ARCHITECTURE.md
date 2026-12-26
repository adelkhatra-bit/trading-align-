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

Un écart de version **avertit, il ne bloque pas** : il remplit `avis`, jamais `refus`. Une
entrée confirmée part donc même si le graphique est périmé.

---

## 5. Ce qui porte encore le nom v25, et pourquoi ça trompe

L'ancien moteur `ALIGN_MTF_PRO_v25` est abandonné. Mais **le système s'annonce toujours
comme lui** :

| endroit | ce qu'il dit | réalité |
|---|---|---|
| `worker.js:25` | `const SOURCE = "ALIGN_MTF_PRO_V25"` | le vrai tuyau est `TABLEAU_SOURCE` ligne 28 |
| `worker.js` · `/health` | annonce `source: SOURCE` donc v25 | — |
| `align-mailbox-secrets.yml:67` | **exige** que `/health` réponde v25 | corriger le Worker casserait la CI |
| `align_tv_bridge.py:25` | `SOURCE = "ALIGN_MTF_PRO_V25"` | — |
| `test_align_garde_fous.py:130` | verrouille cette constante | — |

### Le bridge contient trois magasins

| magasin | sert | reçoit quelque chose ? |
|---|---|---|
| `BridgeStore` (v25) | `/health`, `/bridge/robot-v12/mtf` | **jamais** |
| `TableauStore` | `/bridge/tableau` | **oui — le seul vrai** |
| `MicropulseStore` | `/bridge/micropulse` | source séparée |

À l'entrée, `do_POST` dirige une alerte `ALIGN_TABLEAU` vers `tableau`, **jamais** vers
`store`. `BridgeStore` ne peut donc mathématiquement jamais se remplir — et c'est pourtant
lui qui calcule `connected` dans `/health`. **Ce drapeau est faux en permanence.**

---

## 6. Les alertes TradingView

Trois alertes existent. **Aucune ne doit être créée, modifiée ou supprimée sans l'accord
explicite d'Adel.**

| alerte | symbole | état au 26 décembre |
|---|---|---|
| TABLEAU | BTCUSD 1 min | vivante |
| TABLEAU | XAUUSD 1 min | sans déclenchement récent — à vérifier |
| TABLEAU DOLLAR 4H | DXY 1 min | dormante depuis le 24 décembre |

**DXY** : le Worker n'accepte que BTCUSD et XAUUSD, donc ses messages sont refusés
(`marche_inconnu`). Le contexte dollar du bot vient d'ailleurs (`macro_confluence()`,
`dxy_info()`, via `etat["macro"]`), pas de cette alerte. Elle est inoffensive : c'est la
moitié orpheline d'une fonction jamais terminée. Adel a demandé de la conserver.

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
