# Cahier des charges — ALIGN

Document de référence du système. Écrit le 25 décembre 2026 à la demande d'Adel :
« un putain de cahier des charges, qu'on n'ait plus jamais ces problèmes dans tout le système ».

Toute valeur citée ici a été relevée dans le code, pas inventée. Les chiffres de mesure
portent leur périmètre : sans périmètre, un chiffre ne vaut rien.

---

## 1. Les règles qui ne se discutent pas

1. **Une seule source de vérité : TradingView.** Pas de Yahoo, pas de Bybit, pas de Binance,
   pas de Bitfinex. Si la source réelle est indisponible, le système échoue — il n'invente pas
   de repli.
2. **Aucune régression.** Une modification qui casse un comportement existant est refusée,
   même si elle améliore autre chose.
3. **Aucun doublon.** Avant d'écrire une fonction, vérifier qu'aucune du même rôle n'existe.
   Avant d'ouvrir une branche ou une PR, vérifier ce qui existe déjà.
4. **Aucun prix écrit en dur.** Un objectif, un niveau, une zone se calculent. Le jour où le
   marché change, un prix gravé dans le code devient faux et personne ne le voit.
5. **Rien ne part vers Telegram sans autorisation explicite.** Le robot tourne en mode pull :
   tout message spontané doit avoir sa clause dans `_telegram_sortant_autorise`. Sans elle, le
   message est avalé en silence et le journal affiche quand même « envoyé ».
6. **Mesurer avant de changer une règle de trading.** Une intuition n'est pas une mesure.
   Une mesure sans son périmètre n'est pas une mesure.
7. **Une mesure se fait à UNE SEULE POSITION À LA FOIS.** Le 25 décembre, une mesure qui
   laissait les positions se chevaucher a annoncé +33 195 points là où la réalité donne
   +3 886 : un facteur 8,5. Le chevauchement suppose qu'on tient 40 positions en même temps,
   ce qu'aucun compte ne fait. Toute mesure doit aussi donner son **pire creux**, parce qu'un
   compte à limite de perte se ferme sur le creux, pas sur le total.

---

## 2. La stratégie, étape par étape

### 2.1 Les zones
Sommets et creux relevés sur 30 min, 1 h, 4 h et jour (+ semaine sur BTC) deviennent des
**supports** et **résistances**. Le nombre de rebonds mesure la solidité.

### 2.2 Le sens des unités de temps
5 min, 15 min, 1 h, 4 h, jour, semaine → HAUSSE / BAISSE / NEUTRE, par moyennes mobiles 20 et 50.

**Lues en direct**, sur la bougie en cours, sans `lookahead`. Avant le 25 décembre elles lisaient
la dernière bougie **clôturée** : le biais 4 h avait jusqu'à 4 heures de retard et le biais du
jour jusqu'à 24 heures, ce qui bloquait des entrées pour rien.

Ce qui reste volontairement sur bougies terminées : **l'ATR qui calcule le stop**. Un sens est un
filtre, un stop est un prix — les deux n'ont pas les mêmes exigences.

### 2.3 ZONE APPROCHÉE — le radar
Quand le prix se dirige vers une zone intacte d'au moins **3 rebonds**, hors position et hors plan :
annonce de la zone, du sens, et des niveaux **PRÉVUS** (entrée, stop, objectifs), tracés en blanc.

- Les niveaux sont calculés **une seule fois** et relus par le message ET par le tracé.
- Ils sont marqués PRÉVU : le moteur n'a rien validé, c'est Adel qui décide.
- **Prix pris entre deux zones sérieuses → MARCHÉ INDÉCIS** : aucun sens annoncé, aucun niveau,
  « il faut patienter ». Annoncer tantôt un achat tantôt une vente selon la zone la plus proche
  est interdit.

### 2.4 Le déclencheur — 8 conditions
Pour une vente (symétrique pour un achat) :
le pic date d'au moins 2 bougies · c'est le plus haut sur 8 · il est à moins d'un ATR du plus haut
sur 20 · l'amplitude atteint 2,5 ATR · la clôture passe sous le creux de la bougie du pic ·
bougie rouge · au moins 2 rouges · repli réel depuis le pic.

### 2.5 L'accord — ce qui annule un plan
- stop du mauvais côté de l'entrée
- stop trop serré
- **la 4 h est contre le sens**
- (BTC) pas de retournement confirmé sur le déclencheur
- (Or) la 1 h est contre, ou la 15 min ne confirme pas
- stop qui tombe au milieu d'une zone
- (BTC) le pic doit être dans une zone **de la couleur du sens** : pas de vente dans un support

### 2.6 Pré-alerte, puis entrée
Pré-alerte quand le plan est formé et valide. Entrée sur la zone, stop derrière la structure,
objectifs sur les zones suivantes.

### 2.7 Feu vert, retest et anti-retard — contrat obligatoire

- **SHORT PRÉVU / LONG PRÉVU** signifie uniquement qu'un niveau candidat est calculé. Ce n'est
  jamais une autorisation d'entrer.
- **ENTRY READY** ne peut être envoyé que lorsque le plan est encore frais, que le sens et les
  confirmations M1/M3/M5 sont alignés, que les filtres propres au marché sont validés, que le
  stop est du bon côté et dans le gabarit, et que le premier objectif offre au moins 1R.
- Pour un OB vendeur, le prix limite prévu est à 75 % de la hauteur du bloc (quart supérieur).
  Pour un OB acheteur, il est à 25 % (quart inférieur). Le SL est hors du bord invalide :
  au-dessus du bord haut pour un SHORT, sous le bord bas pour un LONG, avec la marge validée
  par le moteur.
- Un retest SHORT est recevable uniquement si la clôture précédente est sous le prix limite
  et si la bougie courante revient toucher ce prix. Pour un LONG, la clôture précédente doit
  être au-dessus et la bougie courante revenir toucher le prix par le bas.
- Si le prix a déjà traversé le niveau dans le mauvais sens, si TP1 est atteint sans retest,
  ou si la durée de vie du plan expire, le plan est annulé. **Aucune entrée au marché pour
  rattraper un mouvement déjà parti.** Le message doit rester lié au prix limite calculé,
  jamais au dernier cours par défaut.
- Invalidation structurelle : LONG seulement après clôture M1 sous le bord inférieur de sa
  zone ; SHORT seulement après clôture M1 au-dessus du bord supérieur de sa résistance/OB.
  Une clôture à l'intérieur de la zone ne suffit pas.
- L'affichage, le moteur et le JSON Telegram doivent porter le même sens, la même entrée,
  le même SL et le même seuil d'invalidation. « Prévu », « en attente du retest » et
  « ENTRY READY » doivent rester trois états distincts.

**Blocage de validation au 31 décembre 2026 :** le détecteur visuel OB M1 existe dans le Pine
v71, mais le chemin d'entrée OB M1 est conditionné par `not solide`, alors que BTC et GOLD
sont définis comme `solide`. Il n'est donc pas prouvé actif pour ces deux marchés. Ne pas
déclarer le routage OB M1 → entrée/SL opérationnel avant correction de ce verrou, tests
M1/M3/M5 dédiés, compilation réelle dans TradingView et contrôle du retest sur les deux marchés.

---

## 3. Verrous par marché

Ces valeurs sont **imposées par le code**, quoi que disent les réglages affichés. Adel ne doit
jamais avoir à les régler à la main.

| Réglage | BTC | Or |
|---|---|---|
| Source du sens | M15 + M5 | H1 + H4 |
| Entrée au bord de la zone | oui | oui |
| Stop collé à la structure | non | non |
| Pivots gardés | 600 | 150 |
| Semaine dans les zones | oui | non |
| Unité du déclencheur | 5 min | 1 min |
| Plafond du stop (`capStop`) | 3,0 ATR | 2,0 ATR |
| Objectif de secours (`gainCible`) | 5× le risque | réglage d'Adel |
| Couleur de zone exigée | oui | non |

Communs : fraîcheur 3 bougies de 5 min · radar à 2,0 ATR · 20 zones dessinées au maximum,
les plus proches du prix · budget `request.security` 40, dont 40 utilisés (DXY H4 en confirmation).
· BTC : seulement les zones solides 4 h, 1 h et 15 min (6 au maximum), règle et mesure écrites dans l'indicateur.
· L'or suit la même stratégie que le BTC : mêmes zones solides, même pré-alerte (à 6 points), même confirmation 1 min.
· BTC et or, entrée : cassure en 1 min dans la zone, sortie de la zone, retour au bord. L'ancien déclencheur 5 min n'ouvre plus de position.

---

## 4. Telegram

1. **Le commentateur ne parle que lorsqu'il y a une position.** Pas de « recherche en cours »,
   pas de flash, pas de bilan de bougie hors position. L'annonce de la position qui s'ouvre, elle,
   doit passer : c'est le seul moment où il doit parler sans qu'on le lui demande.
   Appliqué le 25 décembre dans `notifier_coach_live` par une porte unique (`if not trade: continue`)
   et verrouillé par un test qui exige le silence. Attention au piège : `commentaire_autorise` ne
   couvre que la veille de clôture et le radar — ce n'est **pas** la porte du commentateur.
2. **Aucun niveau exécutable dans une pré-alerte.** Les niveaux PRÉVUS sont affichés, mais ne
   partent pas comme un ordre.
3. **Prix TradingView et prix TopStep sont toujours étiquetés.** Adel a déjà comparé les deux
   sans savoir lequel était lequel.
4. **Le nom de la source n'apparaît jamais dans un message.** L'abonné n'a pas à le savoir.
5. **Battement de cœur** : une fois par heure au propriétaire, muet quand tout va bien, sonnant
   quand ça cloche. Il ne porte aucun signal. Hors séance CME, l'or n'est pas jugé.

---

## 5. Ce qui est mesuré

**Sorties — 30 jours de BTC en 5 min, mêmes signaux, frais 30 points,
une seule position à la fois :**

| stop | objectif | trades | résultat | gagnants | pire creux |
|---|---|---|---|---|---|
| 0,6 ATR | 1,1 ATR | 375 | −14 085 | 33 % | −14 291 |
| 1,0 ATR | 3,0 ATR | 303 | −10 342 | 25 % | −11 661 |
| 2,0 ATR | 10 ATR | 110 | −3 544 | 19 % | −10 864 |
| **3,0 ATR** | **15 ATR** | 67 | **+3 886** | 22 % | **−5 633** |
| 4,0 ATR | 20 ATR | 51 | +4 120 | 25 % | −9 546 |

Le signal n'était pas le problème : les sorties l'étaient. 3 ATR / 15 ATR est retenu parce
qu'il gagne **et** parce qu'il a le plus petit creux — ce qui compte le plus sur un compte à
limite de perte. 4 ATR / 20 ATR gagne à peine plus mais creuse presque deux fois plus.

Une première version de cette mesure, faite avec des positions qui se chevauchaient,
annonçait +33 195 au lieu de +3 886. Chiffres corrigés le 25 décembre.

**Autres mesures du 25 décembre, mêmes données :**
- Le prix revient toucher l'entrée dans **98 %** des cas → un stop serré est touché presque à coup sûr.
- Plus une zone a de rebonds, **pire** est le résultat (5+ rebonds : 31 % de gagnants, le plus mauvais groupe).
- Retirer le veto « la 4 h est contre » **empire** le résultat avec des sorties serrées
  (−25 838 contre −17 449) et n'aide qu'avec des sorties larges.
- Biais 4 h en direct contre biais à la clôture : −33 contre −35 points par trade. Du bruit.
  Le gain du direct n'est pas dans le résultat, il est qu'un biais périmé ne bloque plus d'entrées.

**Mesure historique sur l'or, 70 jours (infobulle `gainMini`) :** objectif ×10 rapporte plus
(+14 900 €) mais enchaîne **31 pertes d'affilée et 3 100 € de creux**, « ce qui ferme un compte à
limite de perte ». C'est pourquoi les sorties larges sont verrouillées **sur le BTC seul** tant que
l'or n'a pas été mesuré à son tour.

**Limites à dire à chaque fois :** 30 jours, un seul marché, données qui ne viennent pas de
TradingView. À revalider sur un an de bougies TradingView.

---

## 6. Ce qui manque, au 25 décembre

1. **Aucun déclencheur de continuation.** Le moteur sait attraper les retournements, puis le
   filtre de tendance les refuse. Il n'a aucune façon d'entrer **dans le sens** de la tendance.
   Le 25 décembre, 1 265 points de hausse sans une seule position, 4 signaux de vente sur 5
   pendant une hausse.
   **Un premier essai a été mesuré et REFUSÉ** : repli puis reprise dans le sens de la 4 h donne
   +796 points pour un creux de −10 272, bien pire que le retournement seul (+3 886, creux
   −5 633). Les deux déclencheurs ensemble donnent +11 673 avec un creux de −7 376, ce qui est
   prometteur mais repose sur 67 trades — trop peu pour conclure. À reprendre quand l'archive
   des bougies sera fournie.
2. **Les objectifs ne visent pas la liquidité.** Le moteur calcule déjà les creux jamais cassés
   et les trous non comblés, mais ne s'en sert que pour dessiner.
3. **L'or n'est pas mesuré** sur les sorties larges, et il a reçu le 25 décembre un changement
   qui n'a été mesuré que sur le BTC : le sens des grosses unités de temps lu **en direct**.
   Ce point compte pour les deux marchés depuis le 26 décembre, car **le BTC entre désormais
   au bord de la zone** lui aussi, sans attendre la bougie de confirmation : un biais 1 h qui
   bascule en cours de bougie peut donc déclencher une entrée que l'ancien calcul aurait refusée.
   À mesurer avant de conclure.
4. **L'entrée au bord du BTC est mesurée ; son interaction avec le reste ne l'est pas.** Mesure du
   26 décembre, 34,7 jours de BTC en 5 min, stop 3 ATR / objectif 15 ATR, frais 30 points, une seule
   position à la fois : **+16 481 points contre +1 174**, pire creux **−3 196 contre −12 885**, et
   par quart +2 670 / +2 186 / −316 / +566, donc aucune période vraiment perdante. Attention : le
   stop est alors calculé sur les bougies déjà terminées, puisque la bougie en cours n'est pas finie.
5. **Les mesures ne portent pas encore sur les bougies d'Adel.** TradingView refuse l'export
   sur l'abonnement Essential (« Upgrade your plan »), verifie le 25 decembre. Depuis ce jour,
   le robot **archive lui-meme** les bougies qu'il recoit, deja recalees sur la reference
   TradingView, dans `bougies/<marche>_<ut>.jsonl` (m1, m5, m15, h1, h4, jour), et chaque alerte avec son entrée, son SL, ses TP et son résultat dans `historique/`. L'archive se
   remplit a partir du 25 decembre : elle ne remonte pas dans le passe. Tant qu'elle est
   courte, chaque mesure doit continuer a porter sa limite.

---

## 7. Comment on change quelque chose

1. Lire ce document.
2. Vérifier qu'aucun doublon n'existe (`grep -c`).
3. Mesurer, avec le périmètre.
4. Écrire le test **avant** ou **avec** le changement.
5. Suite complète verte, zéro régression.
6. PR avec la mesure et sa limite écrites dedans.
7. Mettre ce document à jour dans la même PR.
