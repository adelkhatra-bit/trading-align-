// ==UserScript==
// @name         ALIGN Bande Live
// @namespace    align-live
// @version      12.2.46
// @description  Bande du live ALIGN sur TradingView : messages Telegram, bulles, télécommande 15 s, infobulles roses
// @match        https://*.tradingview.com/chart/*
// @updateURL    https://raw.githubusercontent.com/adelkhatra-bit/trading-align-/main/docs/live/align-bande-live.user.js
// @downloadURL  https://raw.githubusercontent.com/adelkhatra-bit/trading-align-/main/docs/live/align-bande-live.user.js
// @run-at       document-idle
// @grant        GM_xmlhttpRequest
// @grant        GM_getValue
// @grant        GM_setValue
// @grant        GM_registerMenuCommand
// @grant        unsafeWindow
// @connect      ntfy.sh
// @connect      align-tv-mailbox.adel-khatra.workers.dev
// ==/UserScript==
(function () {
  'use strict';
  if (window.__ALIGN_BANDE__) { try { window.__ALIGN_BANDE__.stop(); } catch (e) {} }
  const VERSION = '12.2.46';  // v12.2.46 : lecture de la tendance de fond par les unités supérieures, retracements et rebonds explicitement distingués d'un retournement confirmé ; impact et biais IA par marché transmis aux dialogues news. v12.2.45 : narration en débat bougie par bougie (Thomas et Leïla décrivent, objectent ou nuancent à chaque bougie, puis annoncent le verdict après chaque clôture, avec LONG ou SHORT dits en toutes lettres) ; news dites une seule fois par les coachs ; narration de marché affichée sans voix ; chaque commentaire IA est montré et lu une seule fois ; une réplique déjà lue n'est pas relue (scène et voix) ; tableau : pause lue avec le sens de chaque groupe d'unités ; attente de clôture lue = fil ouvert sur la bougie qui la prononce (verdict immédiat si elle est déjà close), jamais un verdict d'attente, un verdict par bougie, repère de mèche repris au verdict, urgence placée après la phrase en cours (rien n'est retiré), morceaux de 110 caractères. v12.2.44 : Thomas et Leïla remontent AU-DESSUS du tableau des unités (dans le tableau de bord), jamais en dessous ; sans place au-dessus, ils sont masqués ; vrais portraits SVG (deux présentateurs qui discutent) à la place des émoticônes. v12.2.43 : Thomas et Leïla descendent SOUS le tableau des unités (bas du graphique), plus au-dessus ; sans place dessous, ils se posent au bas de la fenêtre. v12.2.42 : voix SANS porte (file de lecture, plus de délai de 12 s, plus de verrou, plus de coupure à 220 caractères : morceaux de 150) ; un échec du Worker ne coupe plus jamais la voix et n'écrit plus « 0 » ; repli de voix à 4 niveaux (« voix de secours » affiché) ; Thomas et Leïla posés AU-DESSUS du tableau des unités (1 min et 1 jour), plus sur la bande ; dialogue continu FR puis EN qui lit les flèches et couleurs réelles du tableau (aucun prix, aucun sens d'entrée) ; événements de la bande et état du bot comme sujets ; etatVoix() pour le diagnostic. v12.2.41 : relecture continue fondée sur l'activité réelle de la synthèse (plus d'empilement de paires FR+EN), duo retiré sous 520 px de large, seuls Thomas et Leïla restent sur la bande (animations du duo, en alternance à chaque commentaire, visibles seulement quand le coach vocal est ON) ; les petites fenêtres animées sont masquées ; les caches de prix ne bougent pas. v12.2.40 : voix coach sans coupure (le keep-alive ne met plus la synthèse en pause), relecture continue qui n'empile plus la phrase en cours, phrase GOLD FR+EN, duo Thomas/Leïla dans la bande. v12.2.39 : bulles et pré-impulsion M1 : une bulle [BTC] ou [GOLD] ne passe que sur le marché affiché, et la pré-impulsion M1 est traduite en anglais. v12.2.38 : le bouton coach ne reste plus bloqué sur « SYNCHRONISATION » : chien de garde de 8 s qui force l'état final. v12.2.37 : l'attente d'entrée cite la règle 1 min + 3 min (clôtures dans le sens du plan). v12.2.36 : le coach vocal relit un commentaire IA toutes les 15 s (FR puis EN), sans bulle. v12.2.35 : survol = explication de la ligne (ENTRÉE, SL, TP, zone), sans prix. v12.2.34 : infobulles survol réactivées (prix masqués) — version bumpée pour que Tampermonkey recharge le script. v12.2.33 : les nouvelles narrations attendent leur tour sans couper la phrase en cours ; une erreur TTS arrête proprement le dialogue. v12.2.28 : duo Thomas/Leïla en français puis anglais, mêmes locuteurs et marché, séquencement sur fin réelle de chaque lecture. v12.2.27 : initialise vivant avant le premier poll coach. v12.2.26 : duo séquencé sur fin réelle et filtré par marché.  v12.2.25 : arrêt propre des reconnexions SSE, écouteurs et rafraîchissement de vue. v12.2.24 : breaking news narrées en français puis en anglais, sans changement visuel. v12.2.14 : relecture vocale du dernier commentaire IA visible, en français puis en anglais.  // v12.2.13 : synchronisation bouche ALIGN LIVE avec le coach vocal. v12.2.12 : voix naturelle retentée quand les voix navigateur arrivent, ON réinitialisé après rechargement et listener nettoyé. v12.2.11 : heartbeat écran via GM_xmlhttpRequest (hors page, sans blocage CORS/réseau). v12.2.10 : la voix garde sa phrase en mémoire jusqu'à la fin (plus de coupure après 2-3 mots). v12.2.9 : libellé « COACH VOCAL OFF » (plus « ACTIVER LE COMMENTATEUR »). v12.2.8 : une seule voix (naturelle), off = silence total, plus de phrase d'accueil. v12.2.7 : la voix parle en français PUIS en anglais (chaque info), voix naturelle si disponible, jamais « risque »  // v12.2.6 : la voix ne lit ni disclaimer ni appel « lien en bio », ni phrase coupée  // v12.2.5 : la voix suit uniquement le commentaire IA visible ; commandes déplacées en bas à gauche  // v12.0 : les commentaires IA du live déclenchent immédiatement bulle, ping prix et lueur neutre  // v11.8 : narration marché calée à 55 s, au plus près du cooldown d'affichage de 52 s  // v11.7 : narration technique factuelle toutes les ~75 s, horloges séparées et activation vocale explicite  // v10.8 : commentaires IA ancrés sur les données réelles du marché affiché  // v10.7 : « ÇA PLONGE 🌊 » quand ça coule (en plus de la fusée) ; v10.6 : NEWS DE DERNIÈRE MINUTE prioritaire (coupe la bande) ; v10.5 : fusée 🚀 + sourire quand le bot entre / quand ça accélère ; v10.4 : bot en position = blagues taquines (je suis dedans avec vous, qui est rentré ? tapote, partage) ; v10.3 : blagues quand le marché dort (petit film, café, ouvertures, tapote MDR) ; v10.2 : « prépare-toi ≠ vas-y 😝 » ; v10.1 : l'animateur remet gentiment les petits malins à leur place (feu vert, discipline 😝) ; v10.0 : après un TP → « une rose ou un like » + « crée ton compte démo » ; v9.9 : fenêtre « 💰 ALIGN EN DIRECT » (gain réel en cours, après la moitié du chemin vers le TP1) ; v9.8 : « active ton coach en temps réel » + « un clic sur Mon bot pour arrêter » ; v9.7 : texte de la ligne du bas plus gros (taille des %) ; v9.6 : ligne du bas qui clignote vert ▲ LONG ? / rouge ▼ SHORT ? (plus vite quand une entrée approche) ; v9.5 : ligne du bas du tableau rouge ↔ vert en boucle + « LONG OU SHORT ? » (le sens ne se voit plus) ; v9.4 : « crée ton compte démo, teste gratuitement » + codes prop firms (lien en bio) ; v9.3 : titres de bulle drôles liés au marché (fin de « LE GRAPH BALANCE ») ; v9.2 : plus de spectacle quand le marché hésite (l'animateur parle toutes les ~40 s, discussion avis → merci → lien en bio), bulle « 🤫 PSST… LE GRAPH BALANCE » ; v9.1 : plus aucune flèche ni sens (monter / baisser) sur la bande ; v9.0 : « tu préfères BTC, Gold ou NASDAQ ? une autre unité de temps ? lien en bio » ; v8.9 : « ALIGN est dedans depuis le début… trop tard pour rentrer, on ne court jamais après le prix » ; v8.8  // v8.8 : l'animateur parle toutes les ~90 s (humour, nouveaux arrivants, commentaires), feu d'artifice « objectif de likes atteint » ; v8.7  // v8.7 : « je t'avais prévenu » après le chrono de grosse distribution / accumulation ; v8.6  // v8.6 : marché calme → l'animateur (vrai trader) parle aux spectateurs : questions rebond / cassure, pression pour taper et commenter ; v8.5  // v8.5 : phrases IA gratuites toujours nouvelles (FR/EN), chrono « une position arrive » + agenda (discours, annonces, ouvertures) venant du bot, chrono posé AU-DESSUS des colonnes 1 min / 3 min / 5 min ; v8.4   // v8.4 : ligne du bas du tableau revenue à sa couleur d'origine (v8.2), texte 13 px ; v8.3  // v8.3 : (étiquettes posées par-dessus désactivées, à faire dans le Pine), ligne du bas du tableau en couleur neutre, plus grosse, « tu peux rentrer ? 👍 » ; v8.2  // v8.2 : prix cachés dans la ligne du bas du tableau (❓ + lien en bio) ; v8.1  // v8.1 : les pastilles de motivation descendent juste au-dessus du tableau des unités (petit écran TikTok), les infos du marché restent collées au prix ; v8.0  // v8.0 : boost du live tout de suite + feu d'artifice, « t'as envie de rentrer là ? », on fait commenter (ça monte ou ça descend ?) ; v7.9  // v7.9 : une fenêtre TradingView ouverte passe DEVANT la bande (on peut toujours la fermer) + la pub « sans publicité » se ferme toute seule ; v7.8  // v7.8 : la pastille suit la langue de la bande (FR/EN) ; v7.7  // v7.7 : pastilles sur 2 lignes collées au prix, animations +12 %, « tapote au lieu de regarder », plus de doublons après réinjection ; v7.6  // v7.6 : le marché PARLE (bulle près du prix, ping sur le prix, texte qui s'écrit), plus de « péter / explosion / branche » ; v7.5 : zones cliquables, plus de contre-sens, pastilles côté prix (haut si ça baisse, bas si ça monte), « connecté depuis ton portable »
  // v7.2 : bandes du haut un peu plus grosses (86 px, texte 40 px)
  const SUJET = 'align-live-2a4bccafd9548d93';
  const WORKER_SHOW_URL = 'https://align-tv-mailbox.adel-khatra.workers.dev';
  const BASE = [
    '🟢 LIVE ALIGN 24/7 • BTC • GOLD',
    '👉 ABONNE-TOI • PARTAGE • TAPOTE L\'ÉCRAN',
    '🔗 LIEN EN BIO : COACH EN DIRECT',
    '📲 CONNECTÉ AU MARCHÉ EN TEMPS RÉEL DEPUIS TON PORTABLE • chaque bougie expliquée en direct • lien en bio 🎁',
    '🧭 CHEZ ALIGN ON NE VA JAMAIS CONTRE LA TENDANCE • on suit le marché, on ne le combat pas 💪',
    '⚠️ CECI N\'EST PAS UN CONSEIL EN INVESTISSEMENT • fais tes propres recherches (DYOR)',
    '⚠️ NOT FINANCIAL ADVICE • do your own research (DYOR)',
    '📲 Le coach ALIGN en direct • lien en bio 🎁 gratuit',
    '📲 RESTE CONNECTÉ • CONNECTE-TOI : LIEN EN BIO 🎁',
    '🎁 TOUTES LES POSITIONS SONT GRATUITES • les annonces arrivent en temps réel sur ton portable • lien en bio',   // v7.6 (demande d'Adel)
    '📢 ANNONCE À VENIR… 😏 tu veux savoir avant que ça parte ? • lien en bio 🎁',
    '⚡ UNE ENTRÉE SE PRÉPARE • attends le feu vert, ne cours pas après le prix • lien en bio',
    '🔔 ACTIVE TES NOTIFICATIONS • lien en bio : on te prévient dès que le marché se prépare 🎁',
    '📩 VA DANS LE LIEN EN BIO • tu reçois l\'alerte en temps réel sur le marché, avec les détails et les news 🎁',   // v7.3 : l'avantage de venir chez nous
    '🤖 ACTIVE TON COACH EN TEMPS RÉEL • il entre avec le bot, te suit jusqu\'au TP et t\'envoie toutes les news • gratuit • lien en bio 🎁',   // v9.8 (demande d'Adel)
    '⏸ PLUS ENVIE DE POSITIONS ? UN SEUL CLIC SUR « MON BOT » ET TU ARRÊTES • tu reprends quand tu veux • lien en bio',
    '🆓 CRÉE TON COMPTE DÉMO ET TESTE GRATUITEMENT • zéro risque pour te faire la main 😉 • positions gratuites • lien en bio • ce n\'est pas un conseil en investissement (DYOR)',   // v9.4 (demande d'Adel)
    '🏦 ENVIE DE TRADER AVEC LE CAPITAL D\'UNE PROP FIRM ? codes promo Topstep / FundedNext dans le lien en bio 🎟 • commence par la démo 😉 • ce n\'est pas un conseil en investissement',
    '⚠️ Le trading comporte un risque élevé de perte en capital • Contenu à caractère informatif et éducatif uniquement, qui ne constitue ni un conseil en investissement ni une recommandation personnalisée • Les performances passées ne préjugent pas des performances futures',
    // v6.4 : la même bande en anglais (FR + EN pour toucher tout le monde)
    '👉 FOLLOW • SHARE • TAP THE SCREEN',
    '🔗 LINK IN BIO: LIVE COACH',
    '📲 STAY CONNECTED • CONNECT: LINK IN BIO 🎁',
    '🎁 ALL POSITIONS ARE FREE • announcements land in real time on your phone • link in bio',
    '📢 ANNOUNCEMENT COMING… 😏 want to know before it moves? • link in bio 🎁',
    '⚡ A SETUP IS FORMING • wait for confirmation, never chase price • link in bio',
    '📩 GO TO THE LINK IN BIO • get real-time market alerts with the details and the news 🎁',
    '🔔 TURN ON YOUR NOTIFICATIONS • link in bio: we\'ll tell you as soon as the market gets ready 🎁',
    '📲 CONNECTED TO THE MARKET IN REAL TIME FROM YOUR PHONE • every candle explained live • link in bio 🎁',
    '🧭 AT ALIGN WE NEVER TRADE AGAINST THE TREND • we follow the market, we don\'t fight it 💪',
    '⚠️ Trading involves a high risk of capital loss • Informational and educational content only, it is neither investment advice nor a personalised recommendation • Past performance is not indicative of future results'
  ];
  // v6.4 : traduction anglaise des messages de la bande (chaque info passe en FR puis en EN)
  const EN = [
    ['Pré-impulsion M1 haussière détectée ; confirmation M3/M5/M15 attendue, aucune position.', 'Early bullish M1 impulse detected; M3/M5/M15 confirmation pending, no position.'],
    ['Pré-impulsion M1 baissière détectée ; confirmation M3/M5/M15 attendue, aucune position.', 'Early bearish M1 impulse detected; M3/M5/M15 confirmation pending, no position.'],
    ['La tendance récente reste orientée à la hausse, mais les dernières bougies corrigent. Les acheteurs doivent défendre leur mouvement ; on attend une clôture avant de conclure.', 'The recent trend still points higher, but the latest candles are pulling back. Buyers need to defend the move; we wait for a candle close before drawing conclusions.'],
    ['Le mouvement de fond reste orienté à la baisse, mais le marché tente un rebond. Les vendeurs doivent encore montrer s’ils gardent la main ; aucune anticipation.', 'The broader move remains lower, but the market is attempting a rebound. Sellers still need to show whether they remain in control; no guessing ahead.'],
    ['Les acheteurs gardent l’avantage sur les dernières bougies. Je surveille si l’impulsion se prolonge ou si le marché commence à souffler.', 'Buyers have the edge in the latest candles. I’m watching whether momentum continues or the market starts to cool off.'],
    ['Les vendeurs gardent la pression sur les dernières bougies. Je surveille si la baisse continue ou si les acheteurs commencent à réagir.', 'Sellers are applying pressure in the latest candles. I’m watching whether the decline continues or buyers begin to respond.'],
    ['Le marché se resserre : les bougies perdent de l’amplitude et les deux camps attendent. La prochaine clôture aidera à départager acheteurs et vendeurs.', 'The market is tightening: candle ranges are shrinking and both sides are waiting. The next close should help show whether buyers or sellers take control.'],
    ['Le marché évolue en range : acheteurs et vendeurs se neutralisent pour le moment. Je surveille une sortie confirmée plutôt que de deviner le prochain mouvement.', 'The market is ranging: buyers and sellers are balanced for now. I’m watching for a confirmed breakout instead of guessing the next move.'],
    ['Le prix travaille le haut de sa zone récente : attention à une réaction ou à une cassure confirmée.', 'Price is testing the top of its recent range: watch for a reaction or a confirmed breakout.'],
    ['Le prix travaille le bas de sa zone récente : attention à une réaction ou à une cassure confirmée.', 'Price is testing the bottom of its recent range: watch for a reaction or a confirmed breakdown.'],
    ['Le volume est nettement supérieur à sa moyenne récente.', 'Volume is clearly above its recent average.'],
    ['pas de panique • le marché respire, il est comme vous 😅 • patience, la suite en temps réel', 'don\'t panic • the market is breathing, just like you 😅 • patience, what\'s next live'],
    ['le marché prépare quelque chose', 'the market is preparing something'], ['la suite en temps réel', 'what\'s next, live'],
    ['infos en temps réel', 'live info'], ['plus d\'infos en temps réel', 'more live info'], ['plus d\'infos', 'more info'],
    ['connecte-toi au marché depuis ton portable', 'connect to the market from your phone'], ['branche-toi au marché', 'plug into the market'],
    ['Ton portable connecté au marché en temps réel : chaque bougie expliquée en direct', 'Your phone connected to the market in real time: every candle explained live'],
    ['Connecté au marché depuis ton portable : le coach lit chaque bougie avec toi', 'Connected to the market from your phone: the coach reads every candle with you'],
    ['CHANGEMENT DE PROGRAMME', 'CHANGE OF PLAN'], ['le marché a changé d\'avis', 'the market changed its mind'], ['on suit le marché, on ne le combat pas', 'we follow the market, we don\'t fight it'], ['lien en bio', 'link in bio'], ['abonne-toi, partage', 'follow, share'],
    ['abonne-toi', 'follow'], ['partage', 'share'], ['la team', 'team'], ['pas de panique', 'don\'t panic'], ['pourquoi ?', 'why?'],
    ['COMPTE À REBOURS sur', 'COUNTDOWN on'], ['GROSSE DISTRIBUTION', 'BIG SELL-OFF'], ['GROSSE ACCUMULATION', 'BIG ACCUMULATION'],
    ['min max', 'min max'], ['dans', 'in'], ['ÇA ACCÉLÈRE', 'IT\'S SPEEDING UP'], ['jusqu\'où ?', 'how far?'], ['ÇA CASSE', 'BREAKOUT'],
    ['dernier plus bas cassé', 'last low broken'], ['dernier plus haut cassé', 'last high broken'], ['ça peut couler encore…', 'it can drop further…'],
    ['ça peut décoller…', 'it can take off…'], ['LES BALEINES BOUGENT sur', 'WHALES ARE MOVING on'], ['gros volume', 'big volume'],
    ['quelque chose se prépare', 'something is brewing'], ['LA PRESSION MONTE sur', 'PRESSURE IS BUILDING on'], ['MANIPULATION sur', 'MANIPULATION on'],
    ['les gros piègent les acheteurs… la belle distribution', 'big players trap the buyers… the sell-off'],
    ['les gros piègent les vendeurs… le rechargement', 'big players trap the sellers… the reload'],
    ['ANNONCÉ !', 'CALLED IT!'], [' a coulé ', ' dropped '], [' a décollé ', ' took off '], ['la team ALIGN l\'a vu venir', 'team ALIGN saw it coming'],
    ['REBOND sur une ligne clé', 'BOUNCE on a key level'], ['arrive sur une zone clé', 'reaches a key zone'], ['Zone clé du marché', 'Key market zone'],
    ['ce qu\'elle annonce', 'what it means'],
    ['À toi de jouer :', 'Your turn:'], ['va MONTER 📈 ou DESCENDRE 📉 ? Écris-le en commentaire, on verra qui a raison 😏', 'going UP 📈 or DOWN 📉? Write it in the comments, we\'ll see who\'s right 😏'],
    ['Sondage express :', 'Quick poll:'], ['⬆️ ou ⬇️ dans 15 min ? Commente « haut » ou « bas »', '⬆️ or ⬇️ in 15 min? Comment "up" or "down"'],
    ['Les meilleurs pronostics en commentaire…', 'Best predictions in the comments…'], ['continue ou retrace ? Montre que t\'as le flair', 'keeps going or pulls back? Show your instinct'],
    ['Celui qui devine la prochaine bougie de', 'Whoever guesses the next candle of'], ['gagne… notre respect éternel', 'wins… our eternal respect'], ['commente !', 'comment!'],
    ['touche son dernier plus haut', 'hits its last high'], ['touche son dernier plus bas', 'hits its last low'], ['t\'as envie de rentrer là ?', 'tempted to jump in here?'],
    ['Ça continue ou ça retrace ?', 'Keeps going or pulls back?'], ['dis-le en commentaire', 'say it in the comments'], ['le scénario complet est déjà prêt', 'the full scenario is already set'],
    ['MERCI', 'THANKS'], ['BOOSTE LE LIVE', 'BOOSTS THE LIVE'], ['ABONNE-TOI • PARTAGE', 'FOLLOW • SHARE'],
    ['Au lieu de regarder sans rien faire… le marché n\'a pas encore de point d\'entrée 😅 tapote l\'écran pour le réveiller', 'Instead of just watching… the market has no entry point yet 😅 tap the screen to wake it up'],
    ['Pas d\'entrée pour l\'instant : la team patiente… toi tu tapotes, nous on surveille', 'No entry for now: the team waits… you tap, we watch'], ['Zone clé : le marché pourrait y souffler… ce qu\'il prépare', 'Key zone: the market may pause here… what\'s next'],
    ['Zone clé : le marché teste la patience de tout le monde…', 'Key zone: the market is testing everyone\'s patience…'],
    ['BOUGIE 15 MIN CLÔTURÉE', '15 MIN CANDLE CLOSED'], ['Clôture 15 min dans', '15 min close in'], ['c\'est elle qui décide', 'it decides everything'],
    ['veut remonter… jusqu\'où ? le coach le sait', 'wants to bounce… how far? the coach knows'], ['reprend des forces', 'is regaining strength'],
    ['le marché pourrait remonter', 'the market could go up'], ['Les acheteurs reviennent sur', 'Buyers are back on'],
    ['sous pression… va-t-il couler ? réponse en temps réel', 'under pressure… will it drop? live answer'],
    ['Les vendeurs tiennent', 'Sellers are holding'], ['ça peut encore descendre', 'it can still go down'],
    ['glisse… le coach surveille chaque bougie', 'is sliding… the coach watches every candle'],
    ['se compresse… avant le gros mouvement ? ⚡ tiens-toi prêt', 'is squeezing… before the big move? ⚡ get ready'],
    ['hésite… la prochaine clôture peut tout décider', 'hesitates… the next close can decide everything'],
    ['est posé sur une zone clé en bas', 'sits on a key zone below'], ['rebond ou cassure ?', 'bounce or break?'],
    ['teste le bas de sa zone… les acheteurs vont-ils tenir ?', 'tests the bottom of its zone… will buyers hold?'],
    ['touche le haut de sa zone', 'touches the top of its zone'], ['cassure ou rejet ?', 'break or rejection?'],
    ['bute sous un plafond… les vendeurs vont-ils frapper ?', 'is stuck under a ceiling… will sellers strike?'],
    ['au milieu de sa zone : il cherche sa direction… le coach te dit quand ça part', 'in the middle of its zone: looking for direction… the coach tells you when it moves'],
    ['en équilibre : acheteurs et vendeurs se regardent… qui va craquer ?', 'in balance: buyers and sellers stare each other down… who breaks first?'],
    ['Le lien en bio = ton câble branché sur le marché : chaque bougie expliquée en direct', 'The link in bio = your cable plugged into the market: every candle explained live'],
    ['Comme si tu étais connecté au marché : le coach lit chaque bougie avec toi', 'Like being wired to the market: the coach reads every candle with you'],
    ['Tu vois les bougies, le coach te dit ce qu\'elles préparent', 'You see the candles, the coach tells you what they\'re preparing'],
    ['Ressens le marché en direct : pression, pièges, accélérations… tout est dans le', 'Feel the market live: pressure, traps, accelerations… it\'s all in the'],
    ['objectif TOUCHÉ', 'target HIT'], ['On protège', 'We protect'], ['risque zéro', 'zero risk'], ['ÇA ENCAISSE', 'CASHING IN'],
    ['PASSE À L\'ACTION sur', 'TAKES ACTION on'], ['rejoint la team ALIGN, viens nous rejoindre', 'joined team ALIGN, come join us'],
    ['prépare-toi', 'get ready'], ['ça peut couler', 'it may drop'], ['ça peut décoller', 'it may take off'], ['verdict dans', 'verdict in'],
    ['Astuce', 'Tip'], ['Le trading comporte un risque de perte', 'Trading involves a risk of loss'], ['gratuit', 'free'], ['en direct', 'live'],
    ['Bravo à ceux qui ont suivi', 'Well done to everyone who followed'], ['Abonne-toi', 'Follow'], ['ABONNE-TOI', 'FOLLOW'],
    ['protection touché', 'protection hit'], ['on coupe petit, on va se refaire', 'we cut small, we\'ll bounce back'],
    ['objectif frôlé à un cheveu', 'target missed by a hair'], ['petit recul, on garde le cap', 'small pullback, we stay on course'],
    ['ça devrait reprendre', 'it should resume'], ['clôture dans', 'close in'], ['le coach l\'a déjà annoncé', 'the coach already called it'],
    ['JEU : tapote l\'écran si tu penses que', 'GAME: tap the screen if you think'], ['va couler', 'will drop'], ['va monter', 'will rise'],
    ['réponse dans', 'answer in'], ['les niveaux en privé', 'levels in private'], ['Le coach ALIGN', 'The ALIGN coach'],
    ['risque de perte, pas un conseil', 'risk of loss, not advice'],
    ['Ceci n\'est pas un conseil en investissement, fais tes propres recherches (DYOR)', 'This is not financial advice, do your own research (DYOR)'],
    ['WAOUH, ÇA ACCÉLÈRE sur', 'WOW, IT\'S SPEEDING UP on'], ['WAOUH, ÇA PLONGE sur', 'WOW, IT\'S DIVING on'], ['le marché dévale la pente', 'the market is sliding down the slope'], ['le marché prend de la vitesse', 'the market is picking up speed'], ['prochaine clôture dans', 'next close in'],
    ['on encaisse TOUT, le gain est dans la poche', 'we cash out EVERYTHING, the profit is in the pocket'], ['le marché veut revenir… on l\'attend au tournant', 'the market wants to come back… we\'re waiting for it'],
    ['il est revenu, comme prévu', 'it came back, as planned'], ['deuxième service, on reprend la même', 'second round, we take the same one again'],
    ['🌹 LA TEAM VIENT D\'ENCAISSER ! si t\'as kiffé, une petite rose ou un like ❤️ ça motive le coach • merci à ceux qui gâtent le live 🎁', '🌹 THE TEAM JUST CASHED IN! if you loved it, a little rose or a like ❤️ keeps the coach going • thanks to everyone spoiling the live 🎁'],
    ['🆓 TOI AUSSI TU VEUX ENCAISSER AVEC LA TEAM ? crée ton compte démo GRATUIT et active ton coach • lien en bio • ce n\'est pas un conseil en investissement', '🆓 WANT TO CASH IN WITH THE TEAM TOO? open a FREE demo account and turn on your coach • link in bio • not financial advice'],
    ['🤖 ACTIVE TON COACH EN TEMPS RÉEL • il entre avec le bot, te suit jusqu\'au TP et t\'envoie toutes les news • gratuit • lien en bio 🎁', '🤖 TURN ON YOUR REAL-TIME COACH • it enters with the bot, follows you to TP and sends you all the news • free • link in bio 🎁'],
    ['⏸ PLUS ENVIE DE POSITIONS ? UN SEUL CLIC SUR « MON BOT » ET TU ARRÊTES • tu reprends quand tu veux • lien en bio', '⏸ NO MORE POSITIONS WANTED? ONE CLICK ON « MY BOT » AND YOU STOP • restart anytime • link in bio'],
    ['🆓 CRÉE TON COMPTE DÉMO ET TESTE GRATUITEMENT • zéro risque pour te faire la main 😉 • positions gratuites • lien en bio • ce n\'est pas un conseil en investissement (DYOR)', '🆓 OPEN A DEMO ACCOUNT AND TEST FOR FREE • zero risk to practise 😉 • free positions • link in bio • not financial advice (DYOR)'],
    ['🏦 ENVIE DE TRADER AVEC LE CAPITAL D\'UNE PROP FIRM ? codes promo Topstep / FundedNext dans le lien en bio 🎟 • commence par la démo 😉 • ce n\'est pas un conseil en investissement', '🏦 WANT TO TRADE WITH A PROP FIRM\'S CAPITAL? Topstep / FundedNext promo codes in the link in bio 🎟 • start with the demo 😉 • not financial advice'],
    ['risque de perte', 'risk of loss'],
    ['ATTENTION LA FEINTE sur', 'WATCH THE FAKE-OUT on'],
    ['le marché fait semblant de remonter… beaucoup vont acheter trop tôt et y laisser des plumes', 'the market is faking a bounce… many will buy too early and lose feathers'],
    ['le marché fait semblant de chuter… beaucoup vont vendre trop tôt et y laisser des plumes', 'the market is faking a drop… many will sell too early and lose feathers'],
    ['Ne te fais pas piéger', 'Don\'t get trapped'], ['ne cours pas après la bougie', 'don\'t chase the candle'],
    ['les gros adorent ce genre de piège', 'big players love this kind of trap'], ['qui va mordre à l\'hameçon ?', 'who\'s going to take the bait?'],
    ['Pfff… on s\'ennuie,', 'Ugh… so boring,'], ['est trop calme', 'is way too calm'], ['pense à tapoter l\'écran', 'remember to tap the screen'],
    ['et à t\'abonner', 'and follow'], ['Marché ennuyant sur', 'Boring market on'], ['allez, tapote l\'écran pour le réveiller', 'come on, tap the screen to wake it up'],
    ['et abonne-toi', 'and follow'],
    ['est tout calme… va te faire un café tranquille, on te prévient quand ça bouge', 'is super calm… go grab a coffee, we\'ll ping you when it moves'],
    ['Petit-déj time :', 'Breakfast time:'], ['se réveille doucement… le coach veille pour toi', 'is slowly waking up… the coach is watching for you'],
    ['fait la sieste… va manger un bout, le coach surveille pour toi', 'is napping… go grab a bite, the coach is watching for you'],
    ['Pause déj :', 'Lunch break:'], ['bouge pas d\'un poil… on te ping dès que ça part', 'isn\'t moving an inch… we\'ll ping you when it goes'],
    ['chill grave… prends une pause, le marché te fera signe', 'is chilling hard… take a break, the market will let you know'],
    ['Café de l\'aprèm ?', 'Afternoon coffee?'], ['est en mode tranquille… le coach reste connecté', 'is in chill mode… the coach stays connected'],
    ['est calme ce soir… va dîner, le coach garde un œil', 'is calm tonight… go have dinner, the coach keeps an eye on it'],
    ['Soirée chill :', 'Chill evening:'], ['ne fait rien de fou… on te prévient si ça s\'énerve', 'isn\'t doing anything crazy… we\'ll tell you if it heats up'],
    ['Il est tard et', 'It\'s late and'], ['dort à moitié… va te reposer, le coach veille', 'is half asleep… go get some rest, the coach is on watch'],
    ['roupille… recharge les batteries, le marché sera encore là demain', 'is snoozing… recharge your batteries, the market will still be here tomorrow'],
    ['sur ', 'on ']
  ].sort((a, b) => b[0].length - a[0].length);
  function enAnglais(t) { let x = String(t); for (const [fr, en] of EN) x = x.split(fr).join(en); return x; }
  const DUREE_MAIN = 15000, DUREE_MSG = 8000;

  // ───── style ─────
  const css = document.createElement('style');
  css.id = 'align-bande-css';
  css.textContent = `
  #align-bande{position:fixed;z-index:9999;height:86px;overflow:hidden;pointer-events:none;
    background:linear-gradient(90deg,#ff2d95,#8a2be2 50%,#1e90ff);border-radius:0 0 10px 10px;
    box-shadow:0 4px 14px rgba(0,0,0,.5);font:900 40px/86px system-ui,Segoe UI,Arial,sans-serif;color:#fff;
    text-shadow:0 2px 3px rgba(0,0,0,.45);transition:opacity .2s}
  #align-bande .piste{position:absolute;white-space:nowrap;will-change:transform}
  #align-bande .piste span{margin-right:70px}
  #align-bande .zone{position:absolute;top:0;bottom:0;left:0;right:0;overflow:hidden}
  #align-bande .flash{position:absolute;inset:0;display:none;align-items:center;justify-content:flex-start;
    padding:0;white-space:nowrap;overflow:hidden;font:900 40px/86px system-ui,Segoe UI,Arial,sans-serif;
    background:linear-gradient(90deg,#ff4fa3,#ffd400);color:#000;text-shadow:none;text-transform:uppercase}   /* v7.4 : même rendu que la bande d'accueil (majuscules, 86 px, 40 px) */
  /* v5.4 : même taille d'écriture que la bande normale, une couleur par type d'info (plus de bande blanche) */
  #align-bande .flash.bulle{background:linear-gradient(90deg,#ff7ab8,#ffb3d6);color:#000}
  #align-bande .flash.tp{background:linear-gradient(90deg,#00c853,#ffd400);color:#000}
  #align-bande .flash.sl{background:linear-gradient(90deg,#ff1744,#ff8a65);color:#fff;text-shadow:0 2px 3px rgba(0,0,0,.45)}
  #align-bande .flash.membre{background:linear-gradient(90deg,#8a2be2,#ff2d95);color:#fff;text-shadow:0 2px 3px rgba(0,0,0,.45)}
  #align-bande .flash.proche{background:linear-gradient(90deg,#1e90ff,#00e5ff);color:#000}
  #align-bande .flash.bas{background:linear-gradient(90deg,#ff1744,#ff6d00);color:#fff;text-shadow:0 2px 3px rgba(0,0,0,.45)}
  #align-bande .flash.haut{background:linear-gradient(90deg,#00c853,#00e5ff);color:#000}
  #align-bande .flash.alerte{background:linear-gradient(90deg,#ff9100,#ffd400);color:#000}
  #align-bande .flash span{display:inline-block;will-change:transform}
  /* v12.2.44 : Thomas et Leïla sont posés AU-DESSUS du tableau des unités (#align-duo), dans le tableau de bord ; vrais portraits SVG (yeux qui clignent, bouche qui parle) */
  #align-duo{position:fixed;left:0;top:0;z-index:140;pointer-events:none;display:none;width:0;height:0}
  #align-duo.actif{display:block}
  #align-duo .align-av{position:absolute;top:0;width:64px;height:64px;border-radius:50%;z-index:3;pointer-events:none;box-shadow:0 4px 14px rgba(0,0,0,.55);animation:alignFlotte 3.2s ease-in-out infinite}
  #align-duo .align-av.t{left:0;--alignCap:4deg;background:linear-gradient(145deg,#4d7cff,#243b8a)}
  #align-duo .align-av.l{left:0;--alignCap:-4deg;background:linear-gradient(145deg,#ff6fb1,#8a2455);animation-delay:-1.6s}
  #align-duo .align-av svg{position:absolute;left:0;top:0;width:64px;height:64px;clip-path:circle(50%)}
  #align-duo .align-av .cligne{transform-box:fill-box;transform-origin:50% 50%;animation:alignCligne 5s infinite}
  #align-duo .align-av .bouche{transform-box:fill-box;transform-origin:50% 50%}
  #align-duo .align-av.parle{animation:alignFlotte 3.2s ease-in-out infinite,alignPulse 1.2s ease-in-out infinite}
  #align-duo .align-av.parle svg{animation:alignLeve 1.4s ease-in-out infinite alternate}
  #align-duo .align-av.parle .bouche{animation:alignParle .35s infinite alternate}
  #align-duo .align-av span{position:absolute;top:100%;left:50%;transform:translateX(-50%);width:max-content;padding:0 6px;border-radius:6px;background:rgba(15,15,25,.82);font:800 11px/13px system-ui,Segoe UI,Arial,sans-serif;color:#fff;white-space:nowrap}
  @keyframes alignFlotte{50%{transform:translateY(-4px)}}
  @keyframes alignPulse{50%{filter:brightness(1.35)}}
  @keyframes alignCligne{0%,94%,100%{transform:scaleY(1)}97%{transform:scaleY(.1)}}
  @keyframes alignParle{to{transform:scaleY(2.1)}}
  @keyframes alignLeve{to{transform:rotate(var(--alignCap))}}
  #align-bande.on .piste{visibility:hidden} #align-bande.on .flash{display:flex}
  [class*="common-tooltip__body"]{background:#ffc0dc!important;color:#000!important;max-width:330px!important;
    width:330px!important;font-weight:600!important;border:2px solid #ff4fa3!important;border-radius:10px!important}
  [class*="common-tooltip__body"] *{color:#000!important}`;
  document.head.appendChild(css);
  // v12.2.41 (demande d'Adel) : seules les deux animations (Thomas et Leïla) restent. Les petites fenêtres animées qui
  // s'ouvraient une à une sont masquées. Les caches de prix (align-masque, align-etiq) ne figurent PAS ici : ce sont des
  // règles produit (prix cachés, « lien en bio »), jamais retirées par un réglage d'affichage.
  const SEULS_PRESENTATEURS = true;
  const cssSeuls = document.createElement('style');
  cssSeuls.id = 'align-seuls-presentateurs-css';
  cssSeuls.textContent = 'html.align-seuls-presentateurs #align-feu,html.align-seuls-presentateurs .align-billet,html.align-seuls-presentateurs .align-argent,html.align-seuls-presentateurs #align-flash-or,html.align-seuls-presentateurs #align-pnl,html.align-seuls-presentateurs #align-show,html.align-seuls-presentateurs #align-cadre,html.align-seuls-presentateurs #align-chrono,html.align-seuls-presentateurs .align-coeur,html.align-seuls-presentateurs .align-punch,html.align-seuls-presentateurs .align-ping,html.align-seuls-presentateurs #align-ennui{display:none!important}';
  document.head.appendChild(cssSeuls);
  if (SEULS_PRESENTATEURS) document.documentElement.classList.add('align-seuls-presentateurs');

  // ───── bande ─────
  const bande = document.createElement('div');
  bande.id = 'align-bande';
  bande.innerHTML = '<div class="zone"><div class="piste"></div></div><div class="flash"></div>';
  document.body.appendChild(bande);
  const piste = bande.querySelector('.piste'), flash = bande.querySelector('.flash');
  // ───── présentateurs (v12.2.44) ─────
  // Thomas et Leïla sont posés AU-DESSUS du tableau des unités, dans le tableau de bord (demande d'Adel), jamais en dessous :
  // Thomas au-dessus de la colonne 1 min, Leïla au-dessus de la colonne 1 jour. Ce sont les seules animations du coach.
  // Portraits SVG de deux présentateurs (plus d'émoticônes) : les yeux clignent, la bouche bouge quand ils parlent.
  const duo = document.createElement('div');
  duo.id = 'align-duo';
  duo.setAttribute('aria-hidden', 'true');
  const PORTRAIT_THOMAS = '<svg viewBox="0 0 64 64" aria-hidden="true" focusable="false">' +
    '<defs><linearGradient id="alignFondT" x1="0" y1="0" x2="0" y2="1"><stop offset="0" stop-color="#6b93ff"/><stop offset="1" stop-color="#1c2b6b"/></linearGradient>' +
    '<linearGradient id="alignPeauT" x1="0" y1="0" x2="1" y2="1"><stop offset="0" stop-color="#e7b08a"/><stop offset="1" stop-color="#b9764f"/></linearGradient></defs>' +
    '<rect width="64" height="64" fill="url(#alignFondT)"/>' +
    '<path d="M4 66c1.6-11.2 9.8-17 28-17s26.4 5.8 28 17z" fill="#1f2c52"/>' +
    '<path d="M26.4 49.2 32 58.5l5.6-9.3z" fill="#eef3ff"/>' +
    '<path d="M27.4 37.5h9.2v8.9c-1.2 1.9-2.8 2.9-4.6 2.9s-3.4-1-4.6-2.9z" fill="#b06d4a"/>' +
    '<ellipse cx="20.7" cy="29.6" rx="2.3" ry="3.6" fill="#c07d56"/><ellipse cx="43.3" cy="29.6" rx="2.3" ry="3.6" fill="#c07d56"/>' +
    '<ellipse cx="32" cy="28.6" rx="11.3" ry="13.4" fill="url(#alignPeauT)"/>' +
    '<path d="M20.5 28.2c-1.4-10.5 3.5-15.2 11.6-15.2 8.4 0 13.2 4.8 11.8 15.2-1.2-4.6-4.2-7.6-9.4-8-5.5.4-9.6 3.2-14 8z" fill="#2a1c14"/>' +
    '<path d="M19.8 28.5C19 13.4 24.3 10 32 10s13 3.4 12.2 18.5" fill="none" stroke="#dfe8fb" stroke-width="2" stroke-linecap="round"/>' +
    '<rect x="17.6" y="27" width="4.6" height="8" rx="2.2" fill="#1d2741" stroke="#dfe8fb" stroke-width=".9"/>' +
    '<rect x="41.8" y="27" width="4.6" height="8" rx="2.2" fill="#1d2741" stroke="#dfe8fb" stroke-width=".9"/>' +
    '<path d="M44 34.6c.2 5.6-2.4 8.2-7.2 8.6" fill="none" stroke="#dfe8fb" stroke-width="1.1" stroke-linecap="round"/>' +
    '<circle cx="36.4" cy="43.4" r="1.6" fill="#dfe8fb"/>' +
    '<g class="cligne"><ellipse cx="27.4" cy="28.4" rx="2.1" ry="1.6" fill="#f3eee9"/><circle cx="27.6" cy="28.4" r="1.1" fill="#2a1a12"/><circle cx="28" cy="27.9" r=".35" fill="#fff"/></g>' +
    '<g class="cligne"><ellipse cx="36.6" cy="28.4" rx="2.1" ry="1.6" fill="#f3eee9"/><circle cx="36.8" cy="28.4" r="1.1" fill="#2a1a12"/><circle cx="37.2" cy="27.9" r=".35" fill="#fff"/></g>' +
    '<path d="M24.3 24.3q2.8-1.6 5.6-.2M34.1 24.1q2.8-1.4 5.6.2" fill="none" stroke="#2a1c14" stroke-width="1.2" stroke-linecap="round"/>' +
    '<path d="M32.3 30.2c-.9 2.1-1 3.1.5 3.5" fill="none" stroke="#8a5236" stroke-width=".9" stroke-linecap="round"/>' +
    '<path d="M22.8 33.2c1.5 6.1 5 9 9.2 9s7.7-2.9 9.2-9c-1.4 2.4-3.1 3.3-5.1 3.4-2.7-.3-6.6-.3-8.2 0-2-.1-3.8-1-5.1-3.4z" fill="#2a1c14" opacity=".3"/>' +
    '<circle cx="24.2" cy="33.6" r="2" fill="#e0654d" opacity=".2"/><circle cx="39.8" cy="33.6" r="2" fill="#e0654d" opacity=".2"/>' +
    '<ellipse class="bouche" cx="32" cy="37.6" rx="3.2" ry="1.1" fill="#7c2f2c"/></svg>';
  const PORTRAIT_LEILA = '<svg viewBox="0 0 64 64" aria-hidden="true" focusable="false">' +
    '<defs><linearGradient id="alignFondL" x1="0" y1="0" x2="0" y2="1"><stop offset="0" stop-color="#ff8cc4"/><stop offset="1" stop-color="#7d1d4f"/></linearGradient>' +
    '<linearGradient id="alignPeauL" x1="0" y1="0" x2="1" y2="1"><stop offset="0" stop-color="#b98260"/><stop offset="1" stop-color="#83503a"/></linearGradient></defs>' +
    '<rect width="64" height="64" fill="url(#alignFondL)"/>' +
    '<path d="M18.6 31.5c-1.8-14.2 3.6-19.4 13.4-19.4s15.2 5.2 13.4 19.4l1.9 18.3C44.8 53 38.8 54.6 32 54.6s-12.8-1.6-15.3-4.8z" fill="#130b0d"/>' +
    '<path d="M5 66c1.6-10.6 9.6-15.6 27-15.6S56.4 55.4 58 66z" fill="#f6eef8"/>' +
    '<path d="M26.6 49.6q5.4 6 10.8 0" fill="none" stroke="#e3d3e6" stroke-width="1" stroke-linecap="round"/>' +
    '<path d="M27.6 37.4h8.8v9.6c-1.1 1.4-2.6 2.1-4.4 2.1s-3.3-.7-4.4-2.1z" fill="#8c5840"/>' +
    '<ellipse cx="32" cy="28.8" rx="10.6" ry="12.8" fill="url(#alignPeauL)"/>' +
    '<circle cx="21.6" cy="36.4" r="1.3" fill="#f5c64a"/><circle cx="42.4" cy="36.4" r="1.3" fill="#f5c64a"/>' +
    '<path d="M21.3 25.8c-.4-8.6 3.6-13.2 11.1-13.5 8.2-.3 11.8 4.6 11.3 13.5-2.1-3.6-5.4-5.8-9.8-6.3-4.6 1.3-8.1 3.1-12.6 6.3z" fill="#130b0d"/>' +
    '<g class="cligne"><ellipse cx="27.5" cy="28.9" rx="2" ry="1.6" fill="#f3eee9"/><circle cx="27.7" cy="28.9" r="1.1" fill="#140c0b"/><circle cx="28.1" cy="28.4" r=".35" fill="#fff"/></g>' +
    '<g class="cligne"><ellipse cx="36.5" cy="28.9" rx="2" ry="1.6" fill="#f3eee9"/><circle cx="36.7" cy="28.9" r="1.1" fill="#140c0b"/><circle cx="37.1" cy="28.4" r=".35" fill="#fff"/></g>' +
    '<path d="M25 25.2q2.5-1.2 5.1-.3M33.9 24.9q2.6-.9 5.1.3" fill="none" stroke="#140c0b" stroke-width=".95" stroke-linecap="round"/>' +
    '<path d="M25.7 27.3q1.8-1.2 3.6-.2M34.7 27.1q1.8-1 3.6.2" fill="none" stroke="#140c0b" stroke-width=".6" stroke-linecap="round"/>' +
    '<path d="M32.4 30.6c-.7 1.7-.8 2.6.5 2.9" fill="none" stroke="#6e4029" stroke-width=".8" stroke-linecap="round"/>' +
    '<circle cx="24.6" cy="34" r="2" fill="#f0708f" opacity=".2"/><circle cx="39.4" cy="34" r="2" fill="#f0708f" opacity=".2"/>' +
    '<ellipse class="bouche" cx="32" cy="37.8" rx="3.4" ry="1.2" fill="#b33f57"/></svg>';
  duo.innerHTML = '<div class="align-av t" id="align-av-t">' + PORTRAIT_THOMAS + '<span>Thomas</span></div>' +
    '<div class="align-av l" id="align-av-l">' + PORTRAIT_LEILA + '<span>Leïla</span></div>';
  document.body.appendChild(duo);
  const presentateurs = { t: duo.querySelector('#align-av-t'), l: duo.querySelector('#align-av-l') };
  function animerLocuteur(speaker, actif) {
    const av = presentateurs[speaker === 'l' ? 'l' : 't'];
    if (av) av.classList.toggle('parle', !!actif);
  }
  // Pose le duo AU-DESSUS du tableau des unités : 11 colonnes égales ; Thomas sur la première (1 min), Leïla sur la dernière (1 jour).
  // Le haut du tableau est DECALAGE_TABLEAU_PX au-dessus de la ligne du plan (masque) : le duo se pose juste au-dessus, avec un écart.
  // Jamais en dessous du tableau : sans place au-dessus, il reste masqué. Masqué aussi quand le coach est OFF, les animations OFF,
  // le graphique caché, le tableau absent, trop étroit ou hors écran.
  const DECALAGE_TABLEAU_PX = 102;   // mesuré : le haut du tableau des unités est 102 px au-dessus du masque du plan (ligne du bas). Lu par le chronomètre (v8.5) et par le duo.
  const DUO_TAILLE_PX = 64, DUO_ETIQUETTE_PX = 18, DUO_ECART_PX = 6;   // avatar, nom sous l'avatar, écart avec le tableau
  function poserDuo() {
    const racine = document.documentElement;
    const mq = document.getElementById('align-masque');
    const r = mq && mq.style.display === 'flex' ? mq.getBoundingClientRect() : null;
    const encombrement = DUO_TAILLE_PX + DUO_ETIQUETTE_PX;
    const hautTableau = r ? r.top - DECALAGE_TABLEAU_PX : -1;
    const haut = r ? hautTableau - DUO_ECART_PX - encombrement : -1;
    const visible = !!voixActive && animationsActives && !racine.classList.contains('align-cache') &&
      !racine.classList.contains('align-animations-off') && innerWidth > 700 && !!r && r.width >= 440 &&
      haut >= 0 && hautTableau < innerHeight;
    if (!visible) {
      duo.classList.remove('actif');
      animerLocuteur('t', false);
      animerLocuteur('l', false);
      return;
    }
    const colonne = r.width / 11;
    presentateurs.t.style.left = Math.round(r.left + colonne / 2 - 32) + 'px';
    presentateurs.l.style.left = Math.round(r.left + colonne * 10.5 - 32) + 'px';
    presentateurs.t.style.top = Math.round(haut) + 'px';
    presentateurs.l.style.top = Math.round(haut) + 'px';
    duo.classList.add('actif');
  }
  // Alternance du duo : chaque NOUVEAU commentaire FR passe à l'autre présentateur. Sa version EN (replayEN) parle avec lui,
  // et une relecture du même objet garde le même présentateur. Une réplique de la scène ALIGN LIVE (source 'coach') porte son locuteur.
  let duoDernierLocuteur = 'l';   // le premier commentaire est dit par Thomas
  function locuteurPour(item) {
    if (item.speaker !== 't' && item.speaker !== 'l') {
      if (!item.en) duoDernierLocuteur = duoDernierLocuteur === 't' ? 'l' : 't';
      item.speaker = duoDernierLocuteur;
      if (!item.en && item.replayEN) item.replayEN.speaker = item.speaker;
    } else if (item.source === 'coach') {
      duoDernierLocuteur = item.speaker;
    }
    return item.speaker;
  }
  // Voix optionnelle : une nouvelle page exige un clic explicite (politique audio du navigateur).
  // Une préférence « ON » persistée ne vaut pas autorisation de lecture après rechargement.
  let voixEtatInitial = false;
  try { localStorage.removeItem('alignVoixActive'); } catch (e) {}   // réinitialise un ancien ON qui ne peut pas déverrouiller l'audio
  const voixBtn = document.createElement('button');
  voixBtn.id = 'align-live-voice';
  voixBtn.type = 'button';
  voixBtn.textContent = voixEtatInitial ? '🔊 COACH VOCAL ON' : '🔇 COACH VOCAL OFF';
  voixBtn.setAttribute('aria-pressed', voixEtatInitial ? 'true' : 'false');
  voixBtn.title = 'Activer le commentateur vocal du live';
  voixBtn.style.cssText = 'position:fixed;left:18px;bottom:20px;z-index:10001;padding:11px 15px;border:2px solid #35d07f;border-radius:22px;background:linear-gradient(135deg,#123b2b,#10251f);color:#fff;font:800 13px system-ui;cursor:pointer;pointer-events:auto;box-shadow:0 0 18px rgba(53,208,127,.35)';
  document.body.appendChild(voixBtn);
  const voixLangueBtn = document.createElement('button');
  voixLangueBtn.type = 'button';
  let voixLangue = 'fr';
  try { voixLangue = localStorage.getItem('alignVoixLangue') === 'en' ? 'en' : 'fr'; } catch (e) {}
  voixLangueBtn.textContent = '🇫🇷 → 🇬🇧 Voix';
  voixLangueBtn.title = 'La voix parle en français puis en anglais';
  voixLangueBtn.style.cssText = 'position:fixed;right:18px;left:auto;bottom:20px;z-index:10001;padding:7px 10px;border:1px solid rgba(255,255,255,.55);border-radius:18px;background:rgba(18,18,28,.82);color:#fff;font:700 12px system-ui;cursor:pointer;pointer-events:auto';
  document.body.appendChild(voixLangueBtn);

  // Commande VISUELLE indépendante de la synthèse vocale : active/coupe les animations du live.
  let animationsActives = true;
  try { animationsActives = localStorage.getItem('alignAnimationsEnabled') !== '0'; } catch (e) {}
  const animationsBtn = document.createElement('button');
  animationsBtn.id = 'align-live-animations';
  animationsBtn.type = 'button';
  animationsBtn.setAttribute('aria-pressed', String(animationsActives));
  animationsBtn.title = 'Activer ou désactiver les animations visuelles ALIGN (sans modifier les voix)';
  animationsBtn.style.cssText = 'position:fixed;left:18px;bottom:72px;z-index:10002;padding:11px 15px;border:2px solid #ffd400;border-radius:22px;background:linear-gradient(135deg,#28200a,#171717);color:#fff;font:900 13px system-ui;cursor:pointer;pointer-events:auto;box-shadow:0 0 18px rgba(255,212,0,.28)';
  function appliquerAnimations() {
    // OFF masque uniquement le spectacle visuel. Les timers, flux, calculs,
    // commentaires, synthèse vocale et animations internes continuent en arrière-plan.
    document.documentElement.classList.toggle('align-animations-off', !animationsActives);
    animationsBtn.textContent = animationsActives ? '✨ ANIMATIONS ON' : '⏸ ANIMATIONS OFF';
    animationsBtn.setAttribute('aria-pressed', String(animationsActives));
  }
  document.body.appendChild(animationsBtn);
  animationsBtn.addEventListener('click', () => {
    animationsActives = !animationsActives;
    try { localStorage.setItem('alignAnimationsEnabled', animationsActives ? '1' : '0'); } catch (e) {}
    appliquerAnimations();
    poserDuo();
  });
  // Dock unique des commandes ALIGN : toujours en bas, repliable, sans recouvrir l'en-tête TradingView.
  document.getElementById('align-live-controls-dock')?.remove();
  const controlsDock = document.createElement('div');
  controlsDock.id = 'align-live-controls-dock';
  controlsDock.setAttribute('role', 'group');
  controlsDock.setAttribute('aria-label', 'Commandes ALIGN');
  controlsDock.style.cssText = 'position:fixed!important;left:16px!important;right:auto!important;top:auto!important;bottom:16px!important;z-index:2147483000!important;display:flex!important;align-items:flex-end!important;justify-content:flex-start!important;gap:8px!important;max-width:calc(100vw - 32px)!important;pointer-events:auto!important;';
  const controlsDockItems = document.createElement('div');
  controlsDockItems.id = 'align-live-controls-items';
  controlsDockItems.style.cssText = 'display:flex;align-items:center;justify-content:flex-start;flex-wrap:wrap;gap:8px;max-width:calc(100vw - 90px);pointer-events:auto;';
  [voixBtn, voixLangueBtn, animationsBtn].forEach(button => {
    button.style.setProperty('position', 'relative', 'important');
    button.style.setProperty('left', 'auto', 'important');
    button.style.setProperty('right', 'auto', 'important');
    button.style.setProperty('top', 'auto', 'important');
    button.style.setProperty('bottom', 'auto', 'important');
    button.style.setProperty('z-index', 'auto', 'important');
    button.style.setProperty('margin', '0', 'important');
    controlsDockItems.appendChild(button);
  });
  const controlsDockToggle = document.createElement('button');
  controlsDockToggle.id = 'align-live-controls-toggle';
  controlsDockToggle.type = 'button';
  controlsDockToggle.style.cssText = 'position:relative!important;min-width:42px;padding:9px 12px;border:1px solid rgba(255,255,255,.55);border-radius:18px;background:#18212b;color:#fff;font:800 13px system-ui;cursor:pointer;pointer-events:auto;box-shadow:0 2px 12px rgba(0,0,0,.35);';
  let controlsDockCollapsed = false;
  try { controlsDockCollapsed = localStorage.getItem('alignControlsDockCollapsed') === '1'; } catch (e) {}
  function appliquerDockCommandes() {
    controlsDockItems.style.display = controlsDockCollapsed ? 'none' : 'flex';
    controlsDockToggle.textContent = controlsDockCollapsed ? 'ALIGN +' : '−';
    controlsDockToggle.title = controlsDockCollapsed ? 'Afficher les commandes ALIGN' : 'Réduire les commandes ALIGN';
    controlsDockToggle.setAttribute('aria-expanded', String(!controlsDockCollapsed));
  }
  controlsDockToggle.addEventListener('click', () => {
    controlsDockCollapsed = !controlsDockCollapsed;
    try { localStorage.setItem('alignControlsDockCollapsed', controlsDockCollapsed ? '1' : '0'); } catch (e) {}
    appliquerDockCommandes();
  });
  controlsDock.append(controlsDockItems, controlsDockToggle);
  document.body.appendChild(controlsDock);
  appliquerDockCommandes();
  const cssAnimationsToggle = document.createElement('style');
  cssAnimationsToggle.textContent = 'html.align-animations-off #align-bande,html.align-animations-off #align-pnl,html.align-animations-off .align-punch,html.align-animations-off .align-ping,html.align-animations-off .align-coeur,html.align-animations-off .align-billet,html.align-animations-off .align-argent,html.align-animations-off #align-feu,html.align-animations-off #align-flash-or,html.align-animations-off #align-show,html.align-animations-off #align-cadre,html.align-animations-off #align-ennui,html.align-animations-off #align-chrono,html.align-animations-off #align-etiq,html.align-animations-off #align-masque{visibility:hidden!important;opacity:0!important;pointer-events:none!important}';
  document.head.appendChild(cssAnimationsToggle);
  appliquerAnimations();
  voixLangueBtn.addEventListener('click', () => {
    voixLangue = 'fr';   // v12.2.7 (règle d'Adel) : toujours français PUIS anglais, la langue n'est plus à choisir
    voixLangueBtn.textContent = '🇫🇷 → 🇬🇧 Voix';
    try { localStorage.setItem('alignVoixLangue', voixLangue); } catch (e) {}
    try { window.speechSynthesis && window.speechSynthesis.cancel(); } catch (e) {}
  });
  let voixActive = voixEtatInitial, voixDerniere = 0, voixTexte = '', voixDerniereFR = 0, voixTexteEN = '';
  poserDuo();   // présentateurs : visibles seulement quand le coach vocal est ON et les animations ON
  let voixWorkerConfirmee = false, voixSyncSeq = 0;
  let dernierCommentaireIA = null;  // dernier commentaire IA effectivement affiché, avec sa paire FR/EN
  let dernierDialogueCoach = null;  // dernier dialogue Thomas/Leïla reçu de la scène ALIGN LIVE
  // Voix système naturelles disponibles : Thomas (Paul/David), Leïla (Hortense/Zira).
  const VOIX_NATURELLES = /natural|neural|online|premium|enhanced|google|denise|vivienne|henri|eloise|remy|amélie|amelie|hortense|audrey|julie|charlotte|pierre|paul|thomas|jenny|aria|guy|samantha|ava|david|mark|hazel|zira/i;
  const VOIX_PAR_ROLE = {
    // Alias Windows / Chrome fréquents ; chaque rôle garde sa propre famille de voix.
    t: { fr: /\b(?:paul|henri|pierre|david|thomas|remy|rémy|male)\b/i, en: /\b(?:david|mark|guy|alex|daniel|james|male)\b/i },
    l: { fr: /\b(?:hortense|julie|audrey|charlotte|amelie|amélie|denise|eloise|éloïse|female)\b/i, en: /\b(?:zira|samantha|ava|jenny|aria|hazel|susan|victoria|female)\b/i }
  };
  // ───── voix (v12.2.42) : une file, aucune porte de synchronisation ─────
  // Une phrase n'est jamais bloquée par l'état du Worker, par un délai ou par un verrou. Le Worker ne sert qu'à signaler
  // l'état aux autres écrans (START / STOP, coach ON / OFF). Un échec du Worker ne coupe jamais la voix locale, et ne
  // remet jamais « alignVoixActive » à 0 (demande d'Adel : le coach ne doit plus se couper en silence).
  let vivant = true;
  let dernierDialogueCoachTs = 0;
  let coachPollTimer = null, coachPollEnCours = false;
  let voixUtterance = null;
  let voixDerniereActivite = 0;
  const voixUtterances = new Set();   // garde une référence vivante à chaque phrase (Chrome coupe sinon)
  const VOIX_FILE = [];               // phrases en attente : { texte, en, speaker, prio, marche, ts, source, apres, fin }
  let voixEnCours = false, voixGeneration = 0, dialogueWorkerFini = 0;
  let voixSegCourant = null;   // réplique lue en ce moment (v12.2.45) : une urgence se place après la fin de sa phrase
  const voixVus = new Map();          // anti-répétition : phrase -> date de la dernière lecture (commentaires et bulles)
  const VOIX_TTL = 90000;             // une phrase plus vieille que 90 s n'est plus lue (le live a déjà avancé)
  const VOIX_DEDOUBLE = 6 * 3600000;  // la même phrase n'est pas relue dans les 6 heures (v12.2.45 : plus de répétition)
  const NARR_TTL_MS = 180000;         // un verdict ou un débat de Thomas / Leïla plus vieux que 3 min n'est plus lu
  let keepAliveVoixTimer = null;
  let resyncTimers = [];
  // Phrases qui ne se disent jamais à l'oral : disclaimers, appels au public, sens, prix, ordres, protection.
  const NON_MARCHE = /lien (en|dans la) bio|link in (the )?bio|spectacle|tapote|tap the screen|tap on the screen|partage|share (the|this) (live|stream|video)|share it|DYOR|do your own research|fais tes propres recherches|conseil en investissement|conseil financier|not financial advice|not investment advice|financial advice|investment advice|risque (élevé |eleve )?de perte|high risk of (capital )?loss|risk of loss|\brisques?\b|\brisks?\b|perte en capital|capital loss/i;
  const INTERDIT_VOIX = /\b(long|short|achat|achats|vente|ventes|entrée|entree|sl|tp)\b/i;
  const PRIX_VOIX = /\d{3,}|\d+[.,]\d{2,}/;
  // Voix système naturelles disponibles : Thomas (Paul/David), Leïla (Hortense/Zira).
  function rafraichirVoix() { try { return window.speechSynthesis.getVoices() || []; } catch (e) { return []; } }
  // Quatre niveaux de repli, jamais de silence :
  // 1 = voix naturelle du bon rôle ; 2 = voix du bon rôle ; 3 = autre voix naturelle de la langue (ton ajusté) ;
  // 4 = voix par défaut du navigateur, avec la langue demandée.
  function voixPourLocuteur(lang, speaker = 't') {
    try {
      const toutes = rafraichirVoix();
      const role = speaker === 'l' ? 'l' : 't';
      const langue = lang === 'en' ? 'en' : 'fr';
      const dansLangue = toutes.filter(v => String(v.lang || '').toLowerCase().startsWith(langue));
      const filtreRole = VOIX_PAR_ROLE[role][langue];
      const naturelle = dansLangue.find(v => VOIX_NATURELLES.test(v.name) && filtreRole.test(v.name));
      if (naturelle) return { voice: naturelle, secours: false, niveau: 1 };
      const parRole = dansLangue.find(v => filtreRole.test(v.name));
      if (parRole) return { voice: parRole, secours: false, niveau: 2 };
      const autreNaturelle = dansLangue.find(v => VOIX_NATURELLES.test(v.name)) || dansLangue[0];
      if (autreNaturelle) return { voice: autreNaturelle, secours: true, niveau: 3 };
      return { voice: null, secours: true, niveau: 4 };
    } catch (e) { return { voice: null, secours: true, niveau: 4 }; }
  }
  function choisirVoix(lang, speaker = 't') {
    return voixPourLocuteur(lang, speaker).voice;
  }
  // Keep-alive : ne fait que reprendre une synthèse restée en pause ; s'arrête seul quand plus rien n'est lu.
  function demarrerKeepAliveVoix() {
    if (keepAliveVoixTimer) return;
    keepAliveVoixTimer = setInterval(() => {
      try {
        const s = window.speechSynthesis;
        if (!s) return;
        if (s.speaking && s.paused) { s.resume(); }
        else if (!s.speaking) { clearInterval(keepAliveVoixTimer); keepAliveVoixTimer = null; }
      } catch (e) {}
    }, 10000);
  }
  function etatVoix() {
    let s = null;
    try { s = window.speechSynthesis; } catch (e) {}
    return {
      version: VERSION,
      coachActif: !!voixActive,
      animations: !!animationsActives,
      ecranProprietaire: !!estProprietaireEcran(),
      workerConfirme: !!voixWorkerConfirmee,
      voixDisponibles: rafraichirVoix().length,
      enCours: !!voixEnCours,
      fileEnAttente: VOIX_FILE.length,
      synthese: !!(s && s.speaking),
      derniereActiviteIl: voixDerniereActivite ? Math.round((Date.now() - voixDerniereActivite) / 1000) : null,
      marche: codeMarche()
    };
  }
  function mettreEtatVoix() {
    if (!voixBtn || !voixActive) return;
    const frThomas = choisirVoix('fr', 't'), frLeila = choisirVoix('fr', 'l');
    const enThomas = choisirVoix('en', 't'), enLeila = choisirVoix('en', 'l');
    const manquantes = [];
    if (!frThomas) manquantes.push('Thomas FR');
    if (!frLeila) manquantes.push('Leïla FR');
    if (!enThomas) manquantes.push('Thomas EN');
    if (!enLeila) manquantes.push('Leïla EN');
    voixBtn.title = (manquantes.length
      ? 'Voix navigateur absentes (lecture de secours) : ' + manquantes.join(', ') + '. '
      : 'Voix navigateur prêtes : Thomas et Leïla en français et en anglais. ') +
      (voixWorkerConfirmee ? 'Worker confirmé.' : 'Worker non confirmé : la voix locale reste active.');
    voixBtn.textContent = manquantes.length ? '🔊 COACH VOCAL ON (voix de secours)' : '🔊 COACH VOCAL ON';
    voixBtn.setAttribute('aria-pressed', 'true');
  }
  function indicateurVoix(choix, langue) {
    if (!voixBtn) return;
    voixBtn.title = 'Synthèse démarrée : ' + (choix.voice ? choix.voice.name : 'voix par défaut du navigateur') +
      ' (' + (langue === 'en' ? 'en-US' : 'fr-FR') + ')' + (choix.secours ? ' — voix de secours' : '');
    if (voixActive) voixBtn.textContent = choix.secours ? '🔊 COACH VOCAL ON (voix de secours)' : '🔊 COACH VOCAL ON';
  }
  // Découpe une réplique en morceaux lisibles : jamais de prix, d'ordre, de sens ni de mention légale à l'oral,
  // et jamais plus de 150 caractères par morceau (Chrome coupe les longues phrases).
  function voixSegments(texte) {
    const propre = String(texte || '').replace(/^🇫🇷\s*|^🇬🇧\s*/, '')
      .replace(/⚠️ Ceci n'est pas un conseil en investissement[^•]*/gi, '')
      .replace(/https?:\/\/\S+/g, '')
      .replace(/[\p{Extended_Pictographic}️]/gu, ' ')
      .replace(/\s+/g, ' ').trim();
    const sortie = [];
    propre.split(/\s*•\s*/).forEach(morceau => {
      let reste = morceau.trim();
      if (reste.length < 12 || NON_MARCHE.test(reste) || INTERDIT_VOIX.test(reste) || PRIX_VOIX.test(reste)) return;
      while (reste.length > 150) {
        const phrase = reste.slice(0, 150).match(/^.*[.!?…;:,]\s/);
        const espace = reste.lastIndexOf(' ', 150);
        const pos = phrase && phrase[0].length > 40 ? phrase[0].length : (espace > 40 ? espace : 150);
        sortie.push(reste.slice(0, pos).trim());
        reste = reste.slice(pos).trim();
      }
      if (reste.length >= 12) sortie.push(reste);
    });
    return sortie;
  }
  function voixVider() {
    voixGeneration++;               // invalide les rappels des phrases en cours
    voixSegCourant = null;
    VOIX_FILE.length = 0;
    voixEnCours = false;
    voixUtterances.clear(); voixUtterance = null;
    try { window.speechSynthesis && window.speechSynthesis.cancel(); } catch (e) {}
  }
  // Lit la prochaine phrase : priorité la plus basse d'abord, puis ordre d'arrivée (les paires FR puis EN restent contiguës).
  function voixAvancer() {
    if (voixEnCours || !voixActive || !vivant) return;
    if (!('speechSynthesis' in window) || !('SpeechSynthesisUtterance' in window)) return;
    if (!estProprietaireEcran()) { VOIX_FILE.length = 0; return; }
    if (!VOIX_FILE.length) return;
    let k = 0;
    for (let i = 1; i < VOIX_FILE.length; i++) { if (VOIX_FILE[i].prio < VOIX_FILE[k].prio) k = i; }
    const seg = VOIX_FILE.splice(k, 1)[0];
    if (Date.now() - seg.ts > (seg.narratif ? NARR_TTL_MS : VOIX_TTL)) { voixAvancer(); return; }
    if (seg.marche && seg.marche !== codeMarche()) { voixAvancer(); return; }
    narrMarquerEntendue(seg);
    voixLire(seg, 0);
  }
  // Une phrase : démarrage, fin, relance unique si rien ne démarre, et arrêt forcé si Chrome ne renvoie jamais la fin.
  function voixLire(seg, essai) {
    const generation = voixGeneration;
    voixSegCourant = seg;
    try { narrAttenteLue(seg); } catch (e) {}   // une attente lue ouvre son fil de verdict (v12.2.45)
    const langue = seg.en ? 'en' : 'fr';
    const choix = voixPourLocuteur(langue, seg.speaker);
    const duree = Math.max(3000, Math.ceil(seg.texte.length * 75 + 500));
    let u = null, demarre = false, fini = false, chien = null;
    const armer = ms => { clearTimeout(chien); chien = setTimeout(surChien, ms); };
    const cloturer = () => {
      fini = true; clearTimeout(chien);
      voixSegCourant = null;
      if (u) { voixUtterances.delete(u); if (voixUtterance === u) voixUtterance = null; }
      animerLocuteur(seg.speaker, false);
      voixDerniereActivite = Date.now();
      voixEnCours = false;
    };
    const suite = () => {
      if (seg.fin) dialogueWorkerFini = Date.now();
      if (typeof seg.apres === 'function') { const f = seg.apres; seg.apres = null; try { f(); } catch (e) {} }
      voixAvancer();
    };
    const surChien = () => {
      if (fini || generation !== voixGeneration) return;
      if (!demarre) {
        cloturer();
        try { window.speechSynthesis.cancel(); } catch (e) {}
        if (essai === 0) { voixLire(seg, 1); return; }
        suite(); return;
      }
      cloturer(); signalVoix('STOP', langue, seg.speaker); suite();   // démarrée mais jamais terminée (bug Chrome)
    };
    try {
      u = new SpeechSynthesisUtterance(seg.texte);
      u.lang = langue === 'en' ? 'en-US' : 'fr-FR';
      if (choix.voice) u.voice = choix.voice;
      u.rate = 1.04;
      u.pitch = choix.secours ? (seg.speaker === 'l' ? 1.12 : 0.95) : 1.08;
      voixUtterances.add(u); voixUtterance = u;
      u.onstart = () => {
        if (fini || generation !== voixGeneration) return;
        demarre = true; voixDerniereActivite = Date.now();
        animerLocuteur(seg.speaker, true);
        indicateurVoix(choix, langue);
        signalVoix('START', langue, seg.speaker, seg.texte, duree);
        armer(duree + 4000);
      };
      u.onend = () => {
        if (fini || generation !== voixGeneration) return;
        cloturer(); signalVoix('STOP', langue, seg.speaker); suite();
      };
      u.onerror = ev => {
        if (fini || generation !== voixGeneration) return;
        const erreur = String(ev && ev.error || 'erreur').toLowerCase();
        if (['canceled', 'interrupted'].includes(erreur)) { cloturer(); suite(); return; }
        if (!demarre && essai === 0) { cloturer(); voixLire(seg, 1); return; }
        if (voixBtn) voixBtn.title = 'Erreur de synthèse vocale : ' + erreur;
        cloturer(); signalVoix('STOP', langue, seg.speaker); suite();
      };
      armer(2500);
      voixEnCours = true;
      window.speechSynthesis.speak(u);
      demarrerKeepAliveVoix();
    } catch (e) {
      cloturer();
      if (voixBtn) voixBtn.title = 'Impossible de démarrer la synthèse vocale : ' + String(e && e.message || e);
      suite();
    }
  }
  // Ajoute une réplique (commentaire IA, bulle de marché, dialogue) à la file. Retourne la durée estimée (0 = rien à dire).
  function parlerLive(item, forcer = false, apresLecture = null) {
    if (!vivant || !item || !voixActive || !estProprietaireEcran() || !['ia', 'marche', 'coach'].includes(item.source) || !('speechSynthesis' in window)) return 0;
    const anglais = !!item.en;
    if (anglais && item.source === 'marche' && !item.anglaisTraduit) return 0;   // une bulle non traduite reste silencieuse en EN
    const maintenant = Date.now();
    const segments = voixSegments(item.texte);
    if (!segments.length) return 0;
    const cle = (anglais ? 'en|' : 'fr|') + segments.join('|');
    if (item.source !== 'coach') {
      const vu = voixVus.get(cle);
      if (!forcer && vu && maintenant - vu < VOIX_DEDOUBLE) return 0;
      voixVus.set(cle, maintenant);
    }
    const speaker = locuteurPour(item);   // Thomas ou Leïla : celui qui dit cette réplique
    const prio = item.source === 'coach' ? 0 : 1;
    let duree = 0;
    segments.forEach((texte, i) => {
      VOIX_FILE.push({ texte, en: anglais, speaker, prio, marche: item.market || '', ts: maintenant, source: item.source, apres: i === segments.length - 1 ? apresLecture : null, fin: false });
      duree += Math.max(3000, Math.ceil(texte.length * 75 + 500));
    });
    voixAvancer();
    return duree;
  }
  function annulerReprisesVoix() {
    resyncTimers.forEach(timer => clearTimeout(timer));
    resyncTimers = [];
  }
  // Le Worker n'a pas encore confirmé ? On le relance à 3, 8, 20, 45 et 90 s. La voix, elle, ne dépend jamais de ce délai.
  function resynchroniserCoach() {
    annulerReprisesVoix();
    [3000, 8000, 20000, 45000, 90000].forEach(ms => resyncTimers.push(setTimeout(() => {
      if (!voixActive || voixWorkerConfirmee || !vivant) return;
      publierEtatCoach(true, false, ok => { voixWorkerConfirmee = !!ok; if (voixActive) mettreEtatVoix(); });
    }, ms)));
  }
  // Une voix qui arrive en retard (voiceschanged) met seulement le libellé à jour. Déclaré hors du bloc if pour que stop() puisse le retirer.
  const voixSurVoixChangees = () => { if (voixActive) mettreEtatVoix(); };
  if ('speechSynthesis' in window) {
    try { window.speechSynthesis.addEventListener('voiceschanged', voixSurVoixChangees); } catch (e) {}
  }
  voixBtn.addEventListener('click', () => {
    if (!('speechSynthesis' in window) || !('SpeechSynthesisUtterance' in window)) {
      voixBtn.textContent = '⚠️ Voix indisponible'; return;
    }
    if (!voixActive && !estProprietaireEcran() && !prendreLeaseHeartbeat()) {
      voixBtn.textContent = '🔊 COACH VOCAL SUR AUTRE ONGLET';
      voixBtn.setAttribute('aria-pressed', 'false');
      voixBtn.title = 'Le coach vocal est déjà contrôlé par un autre onglet TradingView.';
      return;
    }
    voixActive = !voixActive;
    poserDuo();
    try { localStorage.setItem('alignVoixActive', voixActive ? '1' : '0'); } catch (e) {}
    if (voixActive) {
      voixVider();
      try { window.speechSynthesis.resume(); } catch (e) {}
      voixWorkerConfirmee = false;
      if (!es) { ecouter(); pingEcran(); }
      dernierDialogueCoach = null; dernierDialogueCoachTs = Date.now();
      voixBtn.textContent = '🔊 COACH VOCAL ON';   // la voix démarre tout de suite, sans attendre le Worker
      voixBtn.setAttribute('aria-pressed', 'true');
      mettreEtatVoix();
      publierEtatCoach(true, false, ok => { voixWorkerConfirmee = !!ok; if (voixActive) mettreEtatVoix(); });
      resynchroniserCoach();
      ecouterDialoguesCoach();
      demarrerDialogue();
      voixAvancer();
    } else {
      voixVider();
      annulerReprisesVoix();
      voixWorkerConfirmee = false;
      arreterEcouteDialoguesCoach();
      poserDuo();
      voixBtn.textContent = '🔇 COACH VOCAL OFF';
      voixBtn.setAttribute('aria-pressed', 'false');
      voixBtn.title = 'Coach vocal désactivé.';
      publierEtatCoach(false, false, ok => {
        voixBtn.title = ok ? 'Coach vocal désactivé et arrêt confirmé par le Worker.' : "Coach vocal désactivé localement ; l'arrêt n'a pas été confirmé par le Worker.";
      });
    }
  });
  // Relais Cloudflare dédié à la scène live : aucune consommation du quota ntfy.
  function requeteWorkerShow(path, callback) {
    const done = typeof callback === 'function' ? callback : function () {};
    const url = WORKER_SHOW_URL + path;
    try {
      if (typeof GM_xmlhttpRequest === 'function') {
        GM_xmlhttpRequest({
          method: 'GET', url, timeout: 5000,
          onload: r => {
            if (r.status < 200 || r.status >= 300) { done(null); return; }
            try { done(JSON.parse(r.responseText || '{}')); } catch (e) { done(null); }
          },
          onerror: () => done(null), ontimeout: () => done(null)
        });
      } else {
        fetch(url, { cache: 'no-store' }).then(r => r.ok ? r.json() : null).then(done).catch(() => done(null));
      }
    } catch (e) { done(null); }
  }
  // Signale l'état au Worker. Un échec n'arrête JAMAIS la voix locale et n'écrit jamais « 0 » dans le navigateur.
  function publierEtatCoach(enabled, forceOwner = false, callback = null) {
    const sequence = ++voixSyncSeq;
    voixWorkerConfirmee = false;
    const owner = enabled ? prendreLeaseHeartbeat() : (forceOwner || estProprietaireEcran());
    let termine = false;
    const terminer = ok => {
      if (termine) return;
      termine = true;
      clearTimeout(chienDeGarde);
      if (sequence !== voixSyncSeq) return;
      voixWorkerConfirmee = !!ok && enabled;
      if (typeof callback === 'function') callback(!!ok);
    };
    const chienDeGarde = setTimeout(() => terminer(false), 8000);
    if (!owner) { terminer(false); return false; }
    requeteWorkerShow('/show/coach?enabled=' + (enabled ? '1' : '0'), result => {
      terminer(!!result && result.ok === true && result.voiceEnabled === enabled);
    });
    return true;
  }
  function signalVoix(action, lang, speaker = 't', text = '', durationMs = 0) {
    if (!estProprietaireEcran()) return;
    const payload = {
      type: 'ALIGN_VOICE', action, speaker: speaker === 'l' ? 'l' : 't',
      lang: lang || 'fr', ts: Date.now(), text: String(text || '').slice(0, 280),
      durationMs: Math.max(0, Math.min(20000, Number(durationMs) || 0))
    };
    requeteWorkerShow('/show/voice?message=' + encodeURIComponent(JSON.stringify(payload)));
  }
  // Dialogue reçu de la scène ALIGN LIVE : priorité 0, FR puis EN, contrôlé au moment de la lecture (marché affiché).
  function jouerDialogueCoach(show) {
    if (!show || !voixActive || !vivant || !estProprietaireEcran()) return;
    const marche = String(show.market || '').toUpperCase();
    if (!['BTC', 'GOLD'].includes(marche) || marche !== codeMarche()) return;
    const repliques = [
      { texte: show.text1, speaker: show.speaker1, en: false },
      { texte: show.text2, speaker: show.speaker2, en: false },
      { texte: show.text1EN, speaker: show.speaker1EN || show.speaker1, en: true },
      { texte: show.text2EN, speaker: show.speaker2EN || show.speaker2, en: true }
    ];
    if (repliques.some(r => typeof r.texte !== 'string' || r.texte.trim().length < 12 || !['t', 'l'].includes(r.speaker))) return;
    const maintenant = Date.now();
    // v12.2.45 : une réplique déjà lue n'est pas relue (la scène renvoie la même ligne à chaque changement d'état).
    const nouvelles = repliques.filter(r => {
      const cle = (r.en ? 'en|' : 'fr|') + r.texte.trim().toLowerCase();
      const vue = voixVus.get(cle);
      if (vue && maintenant - vue < VOIX_DEDOUBLE) return false;
      voixVus.set(cle, maintenant);
      return true;
    });
    nouvelles.forEach((r, i) => {
      const segments = voixSegments(r.texte);
      segments.forEach((texte, j) => VOIX_FILE.push({
        texte, en: r.en, speaker: r.speaker, prio: 0, marche, ts: maintenant, source: 'coach', apres: null,
        fin: i === nouvelles.length - 1 && j === segments.length - 1
      }));
    });
    voixAvancer();
  }
  // Polling du relais Cloudflare : le dialogue de la scène est lu depuis le même événement que la scène affiche.
  function ecouterDialoguesCoach() {
    if (!vivant || document.visibilityState !== 'visible' || !estProprietaireEcran() || coachPollTimer) return;
    const poll = () => {
      if (!vivant || document.visibilityState !== 'visible' || !estProprietaireEcran() || coachPollEnCours) return;
      coachPollEnCours = true;
      requeteWorkerShow('/show/state', state => {
        coachPollEnCours = false;
        if (!state || state.ok !== true || !state.show) return;
        const show = state.show, ts = Number(show.ts) || 0;
        if (!ts || ts <= dernierDialogueCoachTs || Date.now() - ts > 30000) return;
        if (!['t', 'l'].includes(show.speaker1) || !['t', 'l'].includes(show.speaker2) ||
            show.speaker1 === show.speaker2 || !show.text1 || !show.text2) return;
        dernierDialogueCoachTs = ts;
        dernierDialogueCoach = show;
        if (voixActive) jouerDialogueCoach(show);
      });
    };
    poll();
    coachPollTimer = setInterval(poll, 3000);
  }
  function arreterEcouteDialoguesCoach() {
    if (coachPollTimer) clearInterval(coachPollTimer);
    coachPollTimer = null;
    coachPollEnCours = false;
  }
  // Le polling LIVE_SHOW démarre uniquement après acquisition du bail du graphique visible.
  let extra = [];
  // v4.8 : la bande dit toujours ce qu'on regarde (marché + unité), mise à jour dès que la vue change
  function vueTxt() {
    // TradingView peut exposer activeChart() avant que son modèle interne soit prêt.
    // La lecture du symbole / timeframe ne doit jamais interrompre le démarrage de la bande.
    try {
      const c = chart();
      if (!c || typeof c.symbol !== 'function' || typeof c.resolution !== 'function') return '';
      const s = String(c.symbol() || ''), r = String(c.resolution() || '');
      if (!s || !r) return '';
      const m = /BTC/i.test(s) ? '🟠 BTC' : /XAU|GOLD/i.test(s) ? '🥇 GOLD' : s.split(':').pop();
      const u = /^\d+$/.test(r) ? (+r >= 60 ? (+r / 60) + 'H' : r + ' MIN') : r === 'D' || r === '1D' ? '1 JOUR' : r;
      return '📺 VUE : ' + m + ' • ' + u;
    } catch (e) {
      return '';
    }
  }
  let vueVue = '';
  const vueT = setInterval(() => { if (!vivant) return; const v = vueTxt(); if (v !== vueVue) { vueVue = v; remplir(); } }, 2000);
  // v6.7 : TikTok ≠ YouTube. TikTok = « tapote l'écran », « lien en bio » ; YouTube = « like 👍 », « active la cloche 🔔 »,
  // « lien en description ». Réglage gardé dans le navigateur ; « les deux » = un texte qui marche partout (un seul écran filmé).
  let PLATEFORME = 'tiktok';
  try { PLATEFORME = localStorage.getItem('alignPlateforme') || 'tiktok'; } catch (e) {}
  function plateforme(t) {
    t = String(t);
    if (PLATEFORME === 'youtube') return t
      .replace(/TAPOTE L'ÉCRAN/g, 'LIKE 👍 • ACTIVE LA CLOCHE 🔔').replace(/tapote(r)? (sur )?l'écran/gi, 'mettre un like 👍')
      .replace(/TAP THE SCREEN/g, 'LIKE 👍 • TURN ON THE BELL 🔔').replace(/tap the screen/gi, 'hit like 👍')
      .replace(/LIEN EN BIO/g, 'LIEN EN DESCRIPTION').replace(/lien en bio/gi, 'lien en description')
      .replace(/LINK IN BIO/g, 'LINK IN DESCRIPTION').replace(/link in bio/gi, 'link in description');
    if (PLATEFORME === 'les2') return t
      .replace(/TAPOTE L'ÉCRAN/g, 'TAPOTE / LIKE 👍').replace(/tapote(r)? (sur )?l'écran/gi, 'tapoter / liker 👍')
      .replace(/TAP THE SCREEN/g, 'TAP / LIKE 👍').replace(/tap the screen/gi, 'tap / like 👍')
      .replace(/LIEN EN BIO/g, 'LIEN EN BIO / DESCRIPTION').replace(/lien en bio/gi, 'lien en bio / description')
      .replace(/LINK IN BIO/g, 'LINK IN BIO / DESCRIPTION').replace(/link in bio/gi, 'link in bio / description');
    return t;
  }
  function remplir() {
    const v = vueTxt();
    const iEN = BASE.indexOf('👉 FOLLOW • SHARE • TAP THE SCREEN');   // v7.8 : on repère les phrases anglaises de la bande d'accueil
    const items = (v ? [[v, 0]] : []).concat(BASE.map((t, i) => [t, iEN >= 0 && i >= iEN]), extra.slice(-3).map(t => [t, 0]));
    const html = items.map(([t, en]) => '<span' + (en ? ' class="en"' : '') + '>' + esc(plateforme(t)) + '</span>').join('');
    piste.innerHTML = html + html;
  }
  function esc(s) { return String(s).replace(/[&<>]/g, c => ({ '&': '&amp;', '<': '&lt;', '>': '&gt;' }[c])); }
  remplir();

  function zoneGraphique() {
    const c = document.querySelector('.chart-markup-table') || document.querySelector('.chart-container');
    return c ? c.getBoundingClientRect() : { left: 0, top: 0, width: innerWidth };
  }
  let x = 0, last = performance.now(), raf;
  function anim(now) {
    const r = zoneGraphique();
    const axe = 0;     // v7.6 (demande d'Adel) : la bande couvre aussi l'échelle de prix en haut (plus propre)
    const marge = 40;  // à gauche : un peu plus large (v5.2) tout en restant dans la zone filmée par TikTok
    bande.style.left = (r.left + marge) + 'px';
    bande.style.top = r.top + 'px';
    const largeur = Math.max(200, r.width - axe - marge);
    bande.style.width = largeur + 'px';
    const dt = Math.min(64, now - last); last = now;
    x -= dt * 0.09;
    const demi = piste.scrollWidth / 2;
    if (demi > 0 && -x >= demi) x += demi;
    piste.style.transform = 'translateX(' + x + 'px)';
    // v7.9 (demande d'Adel : « je n'arrive pas à fermer la fenêtre à cause de la bande ») : toutes les 0,4 s,
    // si une fenêtre / un menu TradingView est ouvert, la bande et les pastilles se cachent ; la pub « Go Pro » est fermée toute seule
    if (now - (anim.vu || 0) > 400) { anim.vu = now; try {
      const pub = document.querySelector('[data-dialog-name="gopro"] button[aria-label="Fermeture"]'); if (pub) pub.click();
      // Le bandeau reste visible sur le graphique et dans les menus non modaux.
      // Seule une vraie fenêtre modale TradingView peut le masquer.
      const overlayVisible = el => {
        if (!el || !el.isConnected || el.closest('[aria-hidden="true"]')) return false;
        if (!el.matches('[role="dialog"][aria-modal="true"], [data-dialog-name][aria-modal="true"]')) return false;
        const st = getComputedStyle(el), r = el.getBoundingClientRect();
        return st.display !== 'none' && st.visibility !== 'hidden' && Number(st.opacity || 1) > 0.01
          && r.width > 0 && r.height > 0 && r.bottom > 0 && r.right > 0 && r.top < innerHeight && r.left < innerWidth;
      };
      const overlayOuvert = Array.from(document.querySelectorAll('[role="dialog"], [data-dialog-name], [data-name="menu-inner"]')).some(overlayVisible);
      document.documentElement.classList.toggle('align-cache', overlayOuvert);
    } catch (e) {} }
    raf = requestAnimationFrame(anim);
  }
  raf = requestAnimationFrame(anim);

  // ───── messages (dans la bande, plus de fenêtre au centre) ─────
  const file = []; let occupe = false;
  // v5.1 : chaque info du bot (TP, SL, entrée, zone, pulsion…) passe 2 fois de suite dans la bande puis disparaît
  // (plus rien n'est ajouté pour toujours à la bande qui défile)
  // v5.4 : une couleur par type, et les infos importantes (TP, SL, entrée, nouvel abonné, prépare-toi) passent DEVANT la file
  function genre(t) {
    if (/TP\d? TOUCH|OBJECTIF FINAL|BRAVO/i.test(t)) return 'tp';
    if (/stop touch|SL TOUCH/i.test(t)) return 'sl';
    if (/REJOINT LA TEAM|BIENVENUE|nouvel abonn/i.test(t)) return 'membre';
    if (/FRÔLÉ|FROLE|DIRECTION TP|approche du TP|vers le TP/i.test(t)) return 'proche';
    if (/prépare-toi|ENTRE EN POSITION|POSITION ALIGN CONFIRMÉE|zone clé|pas de panique|revient vers l'entrée|NEWS/i.test(t)) return 'alerte';
    return '';
  }
  // v6.3 (règle d'Adel) : AUCUN chiffre de prix sur la bande — on intrigue, le détail est dans le lien en bio
  // v6.3 : ni prix, ni ENTRÉE / SL / TP / stop sur la bande (risque TikTok + on garde le détail pour le lien en bio)
  // v9.1 (règle d'Adel) : la bande donne une INFO, jamais un SENS : aucune flèche ni « ça va monter / baisser »
  function sansPrix(t) { return String(t)
    .replace(/[↑↓⬆⬇▲▼△▽↗↘↖↙⤴⤵🔼🔽📈📉]\uFE0F?/gu, '').replace(/\b(va|vont|devrait|devraient)\s+(monter|baisser|descendre|chuter|grimper|remonter|rebondir)\b/gi, '$1 se décider').replace(/\b(will|should)\s+(go up|go down|rise|fall|drop|bounce)\b/gi, '$1 decide')
    .replace(/ENTRE EN POSITION/gi, 'PASSE À L\'ACTION').replace(/SL (à|a) l['’]entrée/gi, 'risque zéro').replace(/l['’]entrée/gi, 'la zone').replace(/\bTP\s?\d?\b/g, 'objectif').replace(/\bSL\b|\bstop\b/gi, 'protection')
    .replace(/\bENTRÉE\b|\bentrée\b/g, 'zone').replace(/\(ligne (bleue|rouge|jaune)\)/gi, '').replace(/\d{1,3}(?:[\s\u202f\u00a0]\d{3})+(?:[.,]\d+)?|\d{3,}(?:[.,]\d+)?/g, '').replace(/\(\s*\)|:\s*(?=•)/g, '').replace(/\btelegram\b/gi, ' ').replace(/\s{2,}/g, ' ').trim(); }
  function montrer(texte, bulle, fois, couleur, devant, source, texteEN, texteVerifie) {
    const g = couleur || genre(texte);
    texte = texteVerifie ? texte : sansPrix(texte);   // texteVerifie : cases du tableau contrôlées par l'appelant (nombres 0 à 100, jamais de prix)
    const urgent = g && g !== 'proche' ? 1 : 0;
    // v6.4 : chaque info passe en français PUIS en anglais (au moins 2 passages)
    // v12.2.8 : plus de « risque de perte » ajouté à chaque info : la mention légale reste seulement dans le pied de bande
    // v7.3 (règle d'Adel, 15/11) : chaque info passe 2 fois en français PUIS 2 fois en anglais
    const traductionEN = texteEN ? (texteVerifie ? texteEN : sansPrix(texteEN)) : enAnglais(texte), anglaisTraduit = traductionEN !== texte;   // v12.2.45 : texte EN fourni (cases du tableau) ou traduction par paires
    const nPass = Math.max(4, 2 * (fois || 1)), items = [];
    for (let i = 0; i < nPass; i++) items.push({ texte: (i >= nPass / 2 ? '🇬🇧 ' : '🇫🇷 ') + plateforme(i >= nPass / 2 ? traductionEN : texte), bulle, g, en: i >= nPass / 2, anglaisTraduit, source: source || 'live', market: (source === 'ia' || source === 'marche') ? codeMarche() : '', voiceOnce: source === 'marche' && (bulle || g === 'danger') && i === 0 });
    if (source === 'marche' && (bulle || g === 'danger') && anglaisTraduit) items[0].replayEN = items[nPass / 2];
    if (source === 'ia') {
      const commentaireEN = anglaisTraduit ? items[nPass / 2] : null;
      for (let i = 0; i < nPass / 2; i++) items[i].replayEN = commentaireEN;
    }
    if (devant) { file.splice(0, file.length, ...items, ...file.filter(m => m.g && m.g !== 'proche')); couper(); }   // v7.5 : clic sur une zone = la bande en parle TOUT DE SUITE
    else if (urgent) { let k = 0; while (k < file.length && file[k].g && file[k].g !== 'proche') k++; file.splice(k, 0, ...items); }
    else file.push(...items);
    suivant();
  }
  let animCur = null, timerCur = null;
  function couper() { if (!occupe) return; try { animCur && animCur.cancel(); } catch (e) {} clearTimeout(timerCur); bande.classList.remove('on'); occupe = false; }
  function suivant() {
    if (occupe || !file.length) return;
    occupe = true;
    const m = file.shift();
    if (m.source === 'ia' && !m.en) {
      dernierCommentaireIA = { fr: m, en: m.replayEN || null, market: m.market || '' };
    }
    flash.innerHTML = '<span>' + esc(m.texte) + '</span>';   // le message défile vite (lisible sur téléphone, même si TikTok coupe les bords)
    flash.className = 'flash' + (m.g ? ' ' + m.g : m.bulle ? ' bulle' : '') + (m.en ? ' en' : '');
    bande.classList.add('on');
    const voixDuree = m.voiceOnce ? parlerLive(m) : 0; // Les bulles de marché sont narrées une fois, à leur première apparition ; la bande reste muette.
    if (voixDuree > 0 && m.replayEN && m.replayEN.anglaisTraduit) {
      setTimeout(() => { if (voixActive && m.market === codeMarche()) parlerLive(m.replayEN, true); }, voixDuree);
    }
    const sp = flash.firstChild, W = bande.clientWidth, w = sp.offsetWidth;
    const dur = Math.max(4000, (W + w) / 0.38, voixDuree);      // v5.4 : plus rapide (info en temps réel), toujours lisible
    animCur = sp.animate([{ transform: 'translateX(' + W + 'px)' }, { transform: 'translateX(' + (-w) + 'px)' }], { duration: dur, easing: 'linear' });
    timerCur = setTimeout(() => { bande.classList.remove('on'); occupe = false; if (!file.length) x = 0; suivant(); }, dur);   // v7.4 : après les infos, la bande d'accueil repart du DÉBUT (en français)
  }

  // v5.3 : de temps en temps une astuce (2 passages) pour apprendre à lire le graphique, sans aucun prix ni sens
  // (les prix diffèrent d'un broker à l'autre : on montre OÙ regarder, la suite est « lien en bio »)
  const ASTUCES = [
    "👀 Astuce : mets-toi en vue 15 min et repère le dernier plus haut • c'est souvent là que le prix réagit • les infos en temps réel : lien en bio 🎁",
    "📉 Astuce : en vue 15 min, repère le dernier plus bas • s'il casse en CLÔTURE, le mouvement peut continuer • lien en bio 🎁",
    "🎯 Astuce : l'étiquette ENTRÉE = la zone que le coach surveille • on attend la clôture 15 min • lien en bio 🎁",
    "🕯 Astuce : une mèche seule ne suffit pas • c'est la CLÔTURE de la bougie 15 min qui décide • lien en bio 🎁",
    "🔵 Astuce : ligne bleue = TP • ligne rouge = SL • le coach te dit quand ça s'approche • lien en bio 🎁",
    "🔎 Pour l'analyse complète de BTC et GOLD, ouvre le lien dans la bio • le LIVE continue ici 🎙"
  ];
  EN.push(["Pour l'analyse complète de BTC et GOLD, ouvre le lien dans la bio", "For the full BTC and GOLD analysis, open the link in the bio"],
          ["Tu veux savoir si le feu vert est confirmé ? Ouvre le lien dans la bio pour voir le plan complet.", "Want to know if the green light is confirmed? Open the link in the bio to see the full plan."]);
  // v8.5 (demande d'Adel) : phrases inventées par l'IA gratuite du bot (FR | EN), toujours nouvelles, jamais de prix
  // v8.5 (constat d'Adel) : la bande ne dit « ça encaisse / vous êtes rentrés ? » QUE si le bot a vraiment donné la position (Telegram)
  const botPos = {};
  function cleMarche(t) { const x = String(t || '').match(/BTC|GOLD|XAU/i); return x ? x[0].toUpperCase().replace('XAU', 'GOLD') : ''; }
  function botSuivi(t) {
    const k = cleMarche(t); if (!k) return;
    if (/ENTRE EN POSITION|POSITION ALIGN CONFIRMÉE/i.test(t)) botPos[k] = Date.now();
    else if (/TP2 TOUCH|OBJECTIF FINAL|SL TOUCH|STOP TOUCH|POSITION (FERMÉE|CLÔTURÉE)/i.test(t)) delete botPos[k];
  }
  // Le flux ntfy annonce les nouvelles entrées, mais un live ouvert après le bot peut manquer l'événement.
  // Le JSON public expose seulement l'état (entree/preparation), jamais la direction ni les niveaux.
  const BOT_STATE_URL = 'https://raw.githubusercontent.com/adelkhatra-bit/trading-align-/live-data/live.json';
    let botEtatSyncT = null;
  // v12.2.8 : état officiel du bot par marché (calme / preparation / entree). Sans état confirmé, la bande ne promet rien.
  const botEtat = {};
  function botAConfirme() { const k = codeMarche(); return !!k && (botEtat[k] === 'preparation' || botEtat[k] === 'entree'); }
  async function synchroniserEtatBot() {
    try {
      const rep = await fetch(BOT_STATE_URL + '?t=' + Date.now(), { cache: 'no-store' });
      if (!rep.ok) return;
      const data = await rep.json();
      const maj = Number(data && data.maj || 0) * 1000;
      if (!maj || Date.now() - maj > 10 * 60 * 1000 || maj > Date.now() + 60000) { for (const k in botEtat) delete botEtat[k]; return; }
      for (const item of (Array.isArray(data.marches) ? data.marches : [])) {
        const k = cleMarche(item && item.m);
        if (!k) continue;
        botEtat[k] = item.etat;
        if (item.etat === 'entree') {
          const dejaAnnonce = !!botPos[k] && Date.now() - botPos[k] < 12 * 3600 * 1000;
          botPos[k] = Date.now();
          // Si la page LIVE a raté l'événement ntfy d'entrée ou s'ouvre après le bot,
          // elle annonce l'état réellement ouvert une seule fois et relance le coach d'ambiance.
          if (!dejaAnnonce) montrer('🎯 POSITION ALIGN ACTIVE SUR ' + k + ' • le coach suit le trade avec la team • lien en bio', true, 1, 'proche', false);
        } else {
          delete botPos[k];
        }
      }
    } catch (e) {}
  }
  synchroniserEtatBot();
  botEtatSyncT = setInterval(synchroniserEtatBot, 15000);
  EN.push([' a touché l\'objectif du graphique • pas de position du coach cette fois ⏳ • attends le prochain cycle : lien en bio', ' touched the chart target • no coach trade this time ⏳ • wait for the next cycle: link in bio']);
  function botDedans(m) { const t = botPos[cleMarche(m)]; return !!t && Date.now() - t < 12 * 3600 * 1000; }
  // v8.6 : l'animateur du live (trader pro qui connaît le marché par cœur) — jamais de prix
  const COACH = { anim: ["🎙 {m} respire… et moi je sais déjà où il va 😏 • 50 taps et je lâche un indice 👆", "🤔 {m} fait le calme avant la tempête… TOI tu dis quoi : ça monte ou ça descend ? écris-le 👇", "😤 {m} attend que VOUS tapiez… personne tape = je garde l'info pour moi 🤫", "👀 {m} : les gros joueurs se placent en silence… toi t'es prêt ou tu dors ? 👆 tapote si t'es là", "🧠 {m} : un vrai trader n'attend pas le mouvement, il l'ANTICIPE • tu veux savoir comment ? lien en bio 😏", "🔥 {m} : je compte jusqu'à cent taps et je vous dis ce que je vois 👀 • allez la team !", "💬 {m} : écris « LONG » ou « SHORT » en commentaire… on verra qui avait raison 😎", "⏳ {m} : le marché s'endort, mais moi non 😏 • partage le live, quand ça part tu me remercieras", "🎯 {m} : je connais ce marché par cœur… et là il prépare un coup 👀 • t'es dedans ou tu regardes ? 👇", "🙋 {m} : tu viens d'arriver ? bienvenue 👋 regarde d'abord le spectacle, ne rentre pas tout de suite • partage le live 🙏 • lien en bio",
    // v10.1 (demande d'Adel) : on remet gentiment à leur place les petits malins, toujours avec le sourire
    "😝 {m} : y'en a qui rentrent sans attendre le feu vert… et après ils pleurent dans les commentaires 😭 • ici on attend le ✅, on est disciplinés 😎",
    "🚦 {m} : pas de feu vert = pas d'entrée • les petits malins qui rentrent avant, on se retrouve dans les commentaires… pour les mouchoirs 🤧😝",
    "😎 {m} : au lieu de dire des bêtises en commentaire, tapote et partage 👆 • ou va voir un live d'amateurs, nous on est disciplinés 😉",
    "🧘 {m} : la patience paie, la précipitation coûte • les pros attendent le signal, les autres attendent un miracle 😝",
    "😝 {m} : c'est pas parce que je dis « prépare-toi » que je t'ai dit d'y aller… reste concentré, attends le feu vert 🚦",
    "🍿 {m} : le marché fait la sieste… perso je me mets un petit film, repasse dans une heure 😝 • les fans, tapotez MDR 👆",
    "😴 {m} coincé dans sa zone… va boire un café, le coach te prévient quand ça se réveille ☕ • connecte-toi : lien en bio",
    "⏰ {m} : les vrais mouvements arrivent aux ouvertures (Londres, New York)… d'ici là, tapote MDR si t'es encore là 😂",
    "🤫 {m} : chez ALIGN on ne devine pas, on CONFIRME • tu veux le feu vert en temps réel ? active ton coach, lien en bio 🎁"],
    rebond: ["📉 {m} est en bas de sa zone… tu penses qu'il va REBONDIR ou CASSER ? dis-le en commentaire 👇", "🤔 {m} touche le plancher… rebond ou chute ? 👆 tapote si tu crois au rebond"],
    cassure: ["📈 {m} est en haut de sa zone… CASSURE ou REJET ? écris ton pronostic 👇", "😏 {m} tape le plafond… ça passe ou ça repart en bas ? 👆 tapote si tu dis que ça passe"] };
  EN.push([" respire… et moi je sais déjà où il va 😏 • 50 taps et je lâche un indice 👆", " breathes… and I already know where it's going 😏 • 50 taps and I drop a hint 👆"], [" fait le calme avant la tempête… TOI tu dis quoi : ça monte ou ça descend ? écris-le 👇", " is the calm before the storm… YOU tell me: up or down? write it 👇"], [" attend que VOUS tapiez… personne tape = je garde l'info pour moi 🤫", " is waiting for YOU to tap… nobody taps = I keep the info to myself 🤫"], [" : les gros joueurs se placent en silence… toi t'es prêt ou tu dors ? 👆 tapote si t'es là", " : big players are positioning quietly… are you ready or sleeping? 👆 tap if you are here"], [" : un vrai trader n'attend pas le mouvement, il l'ANTICIPE • tu veux savoir comment ? lien en bio 😏", " : a real trader doesn't wait for the move, he ANTICIPATES it • want to know how? link in bio 😏"], [" : je compte jusqu'à cent taps et je vous dis ce que je vois 👀 • allez la team !", " I count to a hundred taps and I tell you what I see 👀 • come on team!"], [" : écris « LONG » ou « SHORT » en commentaire… on verra qui avait raison 😎", " write « LONG » or « SHORT » in the comments… we'll see who was right 😎"], [" : le marché s'endort, mais moi non 😏 • partage le live, quand ça part tu me remercieras", " the market falls asleep, but I don't 😏 • share the live, when it moves you'll thank me"], [" : je connais ce marché par cœur… et là il prépare un coup 👀 • t'es dedans ou tu regardes ? 👇", " I know this market by heart… and it's preparing a move 👀 • are you in or just watching? 👇"], [" : tu viens d'arriver ? bienvenue 👋 regarde d'abord le spectacle, ne rentre pas tout de suite • partage le live 🙏 • lien en bio", " just arrived? welcome 👋 watch the show first, don't jump in right away • share the live 🙏 • link in bio"], [" est en bas de sa zone… tu penses qu'il va REBONDIR ou CASSER ? dis-le en commentaire 👇", " is at the bottom of its range… do you think it will BOUNCE or BREAK? tell us in the comments 👇"], [" touche le plancher… rebond ou chute ? 👆 tapote si tu crois au rebond", " touches the floor… bounce or drop? 👆 tap if you believe in the bounce"], [" est en haut de sa zone… CASSURE ou REJET ? écris ton pronostic 👇", " is at the top of its range… BREAKOUT or REJECTION? write your call 👇"], [" tape le plafond… ça passe ou ça repart en bas ? 👆 tapote si tu dis que ça passe", " hits the ceiling… does it break or drop back? 👆 tap if you say it breaks"]);
  EN.push([" : y'en a qui rentrent sans attendre le feu vert… et après ils pleurent dans les commentaires 😭 • ici on attend le ✅, on est disciplinés 😎", ": some jump in without the green light… then cry in the comments 😭 • here we wait for the ✅, we're disciplined 😎"],
    [" : pas de feu vert = pas d'entrée • les petits malins qui rentrent avant, on se retrouve dans les commentaires… pour les mouchoirs 🤧😝", ": no green light = no entry • smart guys who jump in early, see you in the comments… with tissues 🤧😝"],
    [" : au lieu de dire des bêtises en commentaire, tapote et partage 👆 • ou va voir un live d'amateurs, nous on est disciplinés 😉", ": instead of talking nonsense in the comments, tap and share 👆 • or go watch an amateur live, we're disciplined 😉"],
    [" : la patience paie, la précipitation coûte • les pros attendent le signal, les autres attendent un miracle 😝", ": patience pays, rushing costs • pros wait for the signal, others wait for a miracle 😝"],
    [" : c'est pas parce que je dis « prépare-toi » que je t'ai dit d'y aller… reste concentré, attends le feu vert 🚦", ": just because I say « get ready » doesn't mean I said go… stay focused, wait for the green light 🚦"],
    [" : le marché fait la sieste… perso je me mets un petit film, repasse dans une heure 😝 • les fans, tapotez MDR 👆", ": the market is napping… I'm putting a movie on, come back in an hour 😝 • fans, tap LOL 👆"],
    [" coincé dans sa zone… va boire un café, le coach te prévient quand ça se réveille ☕ • connecte-toi : lien en bio", " stuck in its range… go grab a coffee, the coach warns you when it wakes up ☕ • connect: link in bio"],
    [" : les vrais mouvements arrivent aux ouvertures (Londres, New York)… d'ici là, tapote MDR si t'es encore là 😂", ": real moves come at the opens (London, New York)… until then, tap LOL if you're still here 😂"],
    [" : chez ALIGN on ne devine pas, on CONFIRME • tu veux le feu vert en temps réel ? active ton coach, lien en bio 🎁", ": at ALIGN we don't guess, we CONFIRM • want the green light in real time? turn on your coach, link in bio 🎁"]);   // v10.1
  const PREVENU = ' • tu as vu le chrono ? pourquoi t\'es pas encore inscrit ? 👉 viens dans le lien en bio';
  EN.push(['😏 JE T\'AVAIS PRÉVENU ! ', '😏 I TOLD YOU SO! '], [PREVENU, ' • did you see the timer? why aren\'t you signed up yet? 👉 come to the link in bio']);
  // v8.8 (demande d'Adel) : un humain derrière l'écran — l'animateur parle toutes les ~90 s quand rien d'autre ne passe, avec humour
  // v8.8 (demande d'Adel) : « mets le graphique sur ta télé / ton PC / ton mobile, le coach est avec toi »
  COACH.anim.push('📺 {m} : mets le graphique sur ta télé, ton PC ou ton mobile et patiente 😌 • le coach est avec toi • regarde le spectacle, partage • lien en bio la team 🙏', '🍿 {m} : installe-toi bien, le spectacle continue 🎬 • tapote, commente, partage • les infos avant tout le monde : lien en bio');
  EN.push([' : mets le graphique sur ta télé, ton PC ou ton mobile et patiente 😌 • le coach est avec toi • regarde le spectacle, partage • lien en bio la team 🙏', ': put the chart on your TV, PC or phone and be patient 😌 • the coach is with you • enjoy the show, share • link in bio team 🙏'], [' : installe-toi bien, le spectacle continue 🎬 • tapote, commente, partage • les infos avant tout le monde : lien en bio', ': get comfy, the show goes on 🎬 • tap, comment, share • the info before everyone: link in bio']);
  // v9.0 (demande d'Adel) : le spectateur voit la stratégie un moment, puis on l'invite à changer de marché / d'unité de temps (payant) : jamais de prix
  COACH.anim.push('🔁 {m} : tu préfères regarder le BTC ou le GOLD ? une autre unité de temps ? 👉 connecte-toi : lien en bio 😉', '👀 {m} : regarde bien la stratégie en entier… tu veux l\'autre marché ou une autre unité de temps ? 🔓 c\'est dans le lien en bio');
  EN.push([' : tu préfères regarder le BTC ou le GOLD ? une autre unité de temps ? 👉 connecte-toi : lien en bio 😉', ': would you rather watch BTC or GOLD? another timeframe? 👉 log in: link in bio 😉'], [' : regarde bien la stratégie en entier… tu veux l\'autre marché ou une autre unité de temps ? 🔓 c\'est dans le lien en bio', ': watch the whole strategy… want the other market or another timeframe? 🔓 it\'s in the link in bio']);
  COACH.humour = ["😂 {m} bouge moins que mon prof de maths le lundi matin… mais attention, ça va se réveiller 👀", "🤣 {m} : si tu tapotes pas, je mets la musique encore plus fort 🔊😄", "😎 {m} : moi je bois mon café, le marché prépare son coup… et toi tu fais quoi ? dis-le en commentaire 👇", "🫡 {m} : salut aux nouveaux qui arrivent ! installe-toi, regarde le spectacle, et tapote pour dire bonjour 👋", "🧐 {m} : je vois quelque chose se préparer… mais je le dis qu'à ceux qui sont dans la bio 😏", "💪 {m} : la team est là ? écris « PRÉSENT » en commentaire, je compte 👀"];
  EN.push([" bouge moins que mon prof de maths le lundi matin… mais attention, ça va se réveiller 👀", " moves less than my maths teacher on Monday morning… but careful, it's about to wake up 👀"], [" : si tu tapotes pas, je mets la musique encore plus fort 🔊😄", " if you don't tap, I turn the music up even louder 🔊😄"], [" : moi je bois mon café, le marché prépare son coup… et toi tu fais quoi ? dis-le en commentaire 👇", " I'm sipping my coffee, the market is plotting… what are you doing? tell me in the comments 👇"], [" : salut aux nouveaux qui arrivent ! installe-toi, regarde le spectacle, et tapote pour dire bonjour 👋", " hi to the newcomers! sit back, enjoy the show, and tap to say hello 👋"], [" : je vois quelque chose se préparer… mais je le dis qu'à ceux qui sont dans la bio 😏", " I can see something brewing… but I only tell those in the bio 😏"], [" : la team est là ? écris « PRÉSENT » en commentaire, je compte 👀", " is the team here? write « PRESENT » in the comments, I'm counting 👀"]);
  // v9.2 (demande d'Adel) : un vrai animateur qui prend le temps de parler aux abonnés quand le marché hésite
  COACH.conv = ['💬 {m} hésite… donnez-moi vos avis en commentaire : ça monte ou ça descend ? votre avis m\'intéresse 👇', '🙏 {m} : merci pour les tapotements la team ! continuez 👆 je lis tous vos commentaires 👀', '🔗 {m} : dites-moi maintenant… envoyez vos avis dans le lien en bio, je vous réponds 😉 • et là-bas tout arrive en temps réel ⚡'];
  EN.push([' hésite… donnez-moi vos avis en commentaire : ça monte ou ça descend ? votre avis m\'intéresse 👇', ' is hesitating… give me your opinion in the comments: up or down? I want to know 👇'], [' : merci pour les tapotements la team ! continuez 👆 je lis tous vos commentaires 👀', ': thanks for the taps team! keep going 👆 I read all your comments 👀'], [' : dites-moi maintenant… envoyez vos avis dans le lien en bio, je vous réponds 😉 • et là-bas tout arrive en temps réel ⚡', ': tell me now… send your opinion via the link in bio, I\'ll answer you 😉 • and there everything comes in real time ⚡']);
  let coachN = 0, convN = 0;
  const coachT = setInterval(() => {
    if (occupe || file.length || retour || Date.now() - derniereTend < 40000 || Date.now() - derniereCoach < 120000) return;   // v9.2 (demande d'Adel) : marché mou = on a le temps de parler, ~40 s   // les vraies infos du marché passent toujours avant
    const k3 = coachN % 3, P = k3 === 2 ? COACH.conv : k3 === 1 ? COACH.humour : COACH.anim;   // v9.2 : la discussion avec les abonnés suit son ordre (avis → merci → lien en bio)
    montrer((k3 === 2 ? P[convN++ % P.length] : P[Math.floor(coachN / 3) % P.length]).replace('{m}', nomMarche()), false, 1);
    coachN++; derniereCoach = Date.now();
  }, 15000);
  let iaPool = [], iaPools = {}, iaN = 0;
  const iaVues = new Set();   // v12.2.45 : chaque commentaire IA est montré et lu une seule fois (plus de répétition toutes les 10 min)
  EN.push(['⚡ UNE POSITION SE PRÉPARE • attends la confirmation, ne cours pas après le prix • lien en bio', '⚡ A TRADE IS GETTING READY • wait for confirmation, never chase price • link in bio']);
  // Une analyse IA doit être visible ET animée sur le graphique, sans recouvrir une annonce prioritaire.
  // La bulle, le ping sur le prix et la lueur neutre signalent un commentaire du coach, pas un signal d'entrée.
  function afficherIA(texte) {
    const phrase = String(texte || '').trim();
    if (!phrase) return false; // Le vocal et la petite bulle IA sont indépendants de la file de la bande.
    if (iaVues.has(phrase)) return false; // v12.2.45 : déjà montré et lu
    iaVues.add(phrase);
    const anglais = enAnglais(phrase), marche = codeMarche();
    const fr = { texte: '🇫🇷 ' + plateforme(phrase), source: 'ia', en: false, market: marche };
    const en = { texte: '🇬🇧 ' + plateforme(anglais), source: 'ia', en: true, anglaisTraduit: anglais !== phrase, market: marche };
    fr.replayEN = en; // Si la voix FR arrive après voiceschanged, la lecture EN reste attachée au même commentaire.
    dernierCommentaireIA = { fr, en: en.anglaisTraduit ? en : null, market: marche };
    // Le commentaire IA apparaît dans la petite bulle et déclenche son vocal, jamais la bande défilante.
    coeurs(1, ['🧠', '📡'], undefined, phrase, anglais);
    const dureeFR = parlerLive(fr);
    if (dureeFR > 0 && en.anglaisTraduit) parlerLive(en);
    lueur(0);
    return true;
  }
  function recuIA(json) {
    try {
      const donnees = JSON.parse(json);
      const propres = paires => (Array.isArray(paires) ? paires : [])
        .filter(p => Array.isArray(p) && p.length === 2 && typeof p[0] === 'string' && typeof p[1] === 'string' && !/\\d|telegram/i.test(p[0] + p[1]))
        .map(([fr, en]) => { const f = sansPrix(fr); if (!EN.some(e => e[0] === f)) EN.push([f, en]); return f; });
      if (Array.isArray(donnees)) {
        iaPools = {};
        iaPool = propres(donnees);
      } else if (donnees && typeof donnees === 'object') {
        iaPools = {};
        ['BTC', 'GOLD'].forEach(m => { iaPools[m] = propres(donnees[m]); });
        iaPool = iaPools[codeMarche()] || [];
      } else return;
      iaN = 0;
      // Affichage immédiat du premier commentaire pour le marché ouvert ; la suite reste espacée.
      const marche = codeMarche();
      const pool = Object.keys(iaPools).length ? (iaPools[marche] || []) : iaPool;
      const suivant = pool.find(p => !iaVues.has(String(p || '').trim()));
      if (suivant && afficherIA(suivant)) iaN = 1;
    } catch (e) {}
  }
  const iaT = setInterval(() => {
    if (occupe || file.length) return;   // jamais par-dessus une vraie info
    const m = codeMarche();
    const pool = Object.keys(iaPools).length ? (iaPools[m] || []) : iaPool;  // commentaires du marché affiché uniquement
    const suivant = pool.find(p => !iaVues.has(String(p || '').trim()));   // le premier commentaire jamais montré du marché affiché
    if (suivant) afficherIA(suivant);
  }, 75 * 1000);
  // ───── narration v12.2.45 : Thomas et Leïla débattent des bougies en temps réel ─────
  // Thomas décrit ce qui vient de se passer sur le graphique ; Leïla nuance, objecte ou pose une question ; Thomas répond.
  // Le format s'inspire des émissions crypto à deux voix (décrire, objecter, attendre la clôture, annoncer le verdict),
  // réécrit en phrases neuves : aucune transcription n'est reprise.
  // Chaque réplique vient d'un fait réel : bougie fermée, mèche, série de couleurs, tableau des unités, état officiel du bot.
  // Dès qu'une réplique parle de retournement, de pause ou de tendance, elle dit le sens : LONG (haussier) ou SHORT (baissier).
  // Aucun prix, aucun chiffre, aucun ordre, aucun stop ni objectif, aucun « lien en bio » n'est prononcé.
  let convT = null;
  let narrIntentions = [], narrFils = [];
  const narrVues = new Map(), narrCles = new Map(), narrInit = {};
  const narrLot = new Set();   // phrases choisies pendant le lot de parole en cours, pas encore en file (v12.2.45)
  const narrVerdictsBougie = new Set();   // « m|t » des bougies déjà tranchées : un seul verdict par bougie (v12.2.45)
  const narrEtatVu = {}, narrTFerme = {}, narrVerteVue = {}, narrRegime = {}, narrPauseVue = {}, narrCompVue = {};
  let narrDernierRegime = 0, narrDerniereIntention = 0, narrTableau = 0;
  const NARR_REPOS_MS = 30 * 60 * 1000;          // une même phrase n'est pas redite avant 30 min
  const NARR_FIL_MIN_MS = 20 * 60 * 1000;        // un fil sans clôture est clos au plus tôt après 20 min
  const NARR_REGIME_MIN_MS = 4 * 60 * 1000;      // au plus un constat de régime toutes les 4 min
  const NARR_INTERVALLE_MS = 25 * 1000;          // deux prises de parole espacées d'au moins 25 s
  const NARR_INTENTION_MAX_MS = 5 * 60 * 1000;   // une réaction vieille de plus de 5 min n'est plus dite
  const NARR_FOND_MAX = 6;                       // au plus 6 réactions de fond en attente
  // Garde finale : ni chiffre, ni prix, ni ordre, ni entrée, ni stop, ni cible, ni risque, ni appel au lien.
  // LONG et SHORT sont permis : ils disent le sens d'un retournement, d'une pause ou d'une tendance (demande d'Adel, 05/12).
  const NARR_GARDE = /(^|[^a-zà-ÿ])(achats?|ventes?|entrée|entree|risques?|risk|sl|tp|tp1|tp2|lien|bio|link)(?![a-zà-ÿ])|\d|[$€%]/i;
  // Attente de clôture (v12.2.45) : une phrase qui parle d'une clôture à venir (« on attend la clôture », « il faut la clôture », « the next close »).
  // Même liste que la référence du harnais (ATTENTE_REF). Une attente lue ouvre son fil ; un verdict n'en contient jamais.
  const NARR_ATTENTE = new RegExp([
    /attend\w*\s+(?:[^\s.:;,!?]+\s+){0,6}cl[ôo]ture/,
    /cl[ôo]ture\s+(?:[^\s.:;,!?]+\s+){0,9}(?:suivante|prochaine|tranch|montrera|dira|diront|r[ée]pondra|confirme|confirmer|prouve|suivent|pourrait|pourra|suffit|d[ée]cidera|contredit|bascule|revient|parle)/,
    /(?:prochaine|suivante|nouvelle)\s+cl[ôo]ture/,
    /tant\s+qu[e’'][^.:;!?]{0,50}?(?:cl[ôo]tures?|se\s+referme)/,
    /avant\s+(?:la\s+|une\s+|toute\s+)?cl[ôo]ture/,
    /jusqu[’'][àa]\s+(?:la\s+)?cl[ôo]ture/,
    /chaque\s+cl[ôo]ture/,
    /(?:lit|pr[ée]f[èe]re|voir|regarde|regardons|lisons)\s+(?:ce\s+(?:que|qui)\s+)?(?:la\s+)?cl[ôo]ture/,
    /plus\s+vite\s+que\s+(?:la\s+)?cl[ôo]ture/,
    /viendra\s+(?:de\s+)?(?:la\s+)?cl[ôo]ture/,
    /laisse\s+la\s+bougie\s+(?:[^\s.:;,!?]+\s+){0,2}finir/,
    /se\s+cl[ôo]ture/,
    /\bwait\w*\s+(?:for\s+)?(?:[^\s.:;,!?]+\s+){0,4}(?:close|candle)\b/,
    /\b(?:next|following|one\s+more|one)\s+close\b/,
    /\buntil\s+[^.:;,!?]{0,40}?\bcloses?\b/,
    /\bbefore\s+(?:any\s+|the\s+)?(?:next\s+)?(?:close|comment)\b/,
    /\bwhile\s+(?:the\s+)?closes?\b/,
    /\b(?:every|each)\s+close\b/,
    /\bas\s+long\s+as\s+(?:the\s+)?(?:next\s+)?close\b/,
    /\bclose\s+(?:[^\s.:;,!?]+\s+){0,6}back\s+(?:above|below)\b/,
    /\bclose\s+(?:[^\s.:;,!?]+\s+){0,6}?(?:decides?|will|shows?|tells?|settles?|answers?|confirms?|says?)\b/,
    /\bfrom\s+the\s+close\b/,
    /\blet\s+the\s+(?:[^\s.:;,!?]+\s+){0,2}candle\s+finish\b/,
    /\b(?:closes|comes)\s+in\b/,
    /\bsee\s+the\s+close\b|\bread\s+the\s+close\b|\bprefer\s+the\s+close\b|\bfaster\s+than\s+the\s+close\b/,
    /\b(?:a|another)\s+close\s+(?:[^\s.:;,!?]+\s+){0,6}(?:under|above|below|back)\b/,
    /\bil\s+faut\s+(?:encore\s+)?(?:la\s+|une\s+)?cl[ôo]ture\b/,
    /\bwe\s+(?:still\s+)?need\s+(?:the\s+|a\s+|another\s+|one\s+more\s+)?close\b/,
  ].map(r => r.source).join('|'), 'i');
  const NARR_TF = { '1': 'd’une minute', '3': 'de trois minutes', '5': 'de cinq minutes', '10': 'de dix minutes', '15': 'de quinze minutes', '30': 'de trente minutes', '60': 'd’une heure', '240': 'de quatre heures', 'D': 'journalière', 'W': 'hebdomadaire' };
  const NARR_TF_EN = { '1': 'one-minute', '3': 'three-minute', '5': 'five-minute', '10': 'ten-minute', '15': 'fifteen-minute', '30': 'thirty-minute', '60': 'one-hour', '240': 'four-hour', 'D': 'daily', 'W': 'weekly' };
  // Nom de la bougie fermée dans une attente (« la clôture de quinze minutes », « the close of the fifteen-minute candle ») : chaque unité a son nom, FR et EN.
  const NARR_TFC = { '1': ['d’une minute', 'of the one-minute candle'], '3': ['de trois minutes', 'of the three-minute candle'], '5': ['de cinq minutes', 'of the five-minute candle'], '10': ['de dix minutes', 'of the ten-minute candle'], '15': ['de quinze minutes', 'of the fifteen-minute candle'], '30': ['de trente minutes', 'of the thirty-minute candle'], '60': ['d’une heure', 'of the one-hour candle'], '240': ['de quatre heures', 'of the four-hour candle'], 'D': ['journalière', 'of the daily candle'], 'W': ['hebdomadaire', 'of the weekly candle'] };
  const NARR_COTE = {
    haut: { fr: 'au-dessus du niveau de départ', en: 'above the starting level' },
    bas: { fr: 'sous le niveau de départ', en: 'below the starting level' },
    sur: { fr: 'pile sur le niveau de départ', en: 'right on the starting level' }
  };
  // Repère d'un verdict de mèche : la clôture suivante est comparée au haut ou au bas de la mèche, pas au niveau de départ.
  const NARR_REPERE_MECHE = {
    meche_haut: {
      haut: { fr: 'au-dessus du haut de la mèche', en: 'above the top of the wick' },
      bas: { fr: 'sous le haut de la mèche', en: 'below the top of the wick' },
      sur: { fr: 'pile sur le haut de la mèche', en: 'right on the top of the wick' }
    },
    meche_bas: {
      haut: { fr: 'au-dessus du bas de la mèche', en: 'above the bottom of the wick' },
      bas: { fr: 'sous le bas de la mèche', en: 'below the bottom of the wick' },
      sur: { fr: 'pile sur le bas de la mèche', en: 'right on the bottom of the wick' }
    }
  };
  const narrCap = s => String(s || '').charAt(0).toUpperCase() + String(s || '').slice(1);
  // Sens : une hausse est le LONG (haussier), une baisse le SHORT (baissier). Les mots sont les mêmes en FR et en EN.
  function narrSens(haut) {
    return haut
      ? { sens: 'long', sens_en: 'long', vers: 'vers le long', vers_en: 'towards the long side' }
      : { sens: 'short', sens_en: 'short', vers: 'vers le short', vers_en: 'towards the short side' };
  }
  // Bougies : [temps, ouverture, haut, bas, clôture, volume] → grandeurs utiles.
  function narrBougie(v) {
    const o = Number(v[1]), h = Number(v[2]), l = Number(v[3]), c = Number(v[4]);
    const corps = Math.abs(c - o), etendue = Math.max(h - l, 0);
    return { t: v[0], o, h, l, c, corps, etendue, haut: h - Math.max(o, c), bas: Math.min(o, c) - l, verte: c >= o };
  }
  // Bougies fermées (toutes sauf la dernière, en cours) et amplitude moyenne des 15 dernières bougies fermées.
  function narrMarche() {
    const b = barres(60);
    if (!b || b.length < 8) return null;
    const ferme = b.slice(0, -1).map(narrBougie);
    const en = narrBougie(b[b.length - 1]);
    const ref = ferme.slice(-15);
    const moy = ref.reduce((s, x) => s + x.etendue, 0) / Math.max(1, ref.length);
    return { ferme, en, moy };
  }
  function narrTf() {
    let res = '1';
    try { res = String(chart().resolution() || '1').toUpperCase(); } catch (e) {}
    if (res === '1D') res = 'D';
    if (res === '1W') res = 'W';
    const minutes = /^\d+$/.test(res) ? Number(res) : res === 'D' ? 1440 : res === 'W' ? 10080 : 1;
    const cle = NARR_TF[res] ? res : String(minutes);
    const tfc = NARR_TFC[cle] || ['de la bougie en cours', 'of the current candle'];
    return { secondes: minutes * 60, mots: NARR_TF[res] || NARR_TF[String(minutes)] || 'en cours', mots_en: NARR_TF_EN[res] || NARR_TF_EN[String(minutes)] || 'current', tfc: tfc[0], tfc_en: tfc[1] };
  }
  // Temps restant avant la clôture de la bougie en cours, en mots (jamais de chiffre à l'oral).
  function narrTemps(tEn, secondes) {
    const debut = !tEn ? 0 : tEn > 1e12 ? tEn : tEn * 1000;
    const reste = debut ? (debut + secondes * 1000 - Date.now()) / 1000 : 0;
    if (!(reste > 0)) return ['dans un instant', 'in a moment'];
    if (reste < 60) return ['dans moins d’une minute', 'in less than a minute'];
    if (reste < 150) return ['dans environ une minute', 'in about a minute'];
    if (reste < 600) return ['dans quelques minutes', 'in a few minutes'];
    if (reste < 3600) return ['dans plusieurs minutes', 'in several minutes'];
    return ['dans plus d’une heure', 'in more than an hour'];
  }
  // Une même raison ne déclenche pas deux fois la même réplique (clé gardée 2 h).
  function narrCle(cle) {
    const maintenant = Date.now();
    if (narrCles.has(cle) && maintenant - narrCles.get(cle) < 2 * 3600000) return false;
    narrCles.set(cle, maintenant);
    return true;
  }
  // Un résultat de clôture et une news passent avant les réactions de fond.
  function narrUrgent(it) { return it.type === 'resultat' || it.type === 'news'; }
  function narrPousser(type, donnees) {
    narrIntentions.push({ type, donnees, ts: Date.now() });
    const fond = narrIntentions.filter(i => !narrUrgent(i));
    while (fond.length > NARR_FOND_MAX) narrIntentions.splice(narrIntentions.indexOf(fond.shift()), 1);
  }
  // Ouvre un fil : la clôture de la bougie en cours (tEn) dira si le niveau (et son repère) est tenu.
  function narrOuvrir(kind, m, r, niveau, repere) {
    const tf = narrTf();
    narrFils.push({ kind, m, tEn: r.en.t, niveau, repere: repere || 'depart', cree: Date.now(), tf, max: Math.max(NARR_FIL_MIN_MS, 2 * tf.secondes * 1000 + 60000) });
  }
  // News de dernière minute : impact et biais IA distincts par marché, sans présenter une estimation comme une certitude.
  function narrNouvelleNews(fr, en, impact, markets, directions) {
    const m = codeMarche();
    if (!m) return;
    const nettoyer = s => String(s || '')
      .replace(/^\s*(actualité|news|breaking news)\s*:\s*/i, '')
      .replace(/lien (en|dans la) bio|link in (the )?bio/gi, '')
      .replace(/(^|[^a-zà-ÿ])(achats?|ventes?|sl|tp\d?|entrée|entree|risques?|bio|link)(?![a-zà-ÿ])/gi, '$1')
      .replace(/[|]/g, '/')
      .replace(/\d+|[$€%]/g, '')
      .replace(/\s+/g, ' ').trim();
    const court = s => {
      const t = nettoyer(s);
      if (t.length <= 110) return t;
      const coupe = t.slice(0, 110), espace = coupe.lastIndexOf(' ');
      return (espace > 40 ? coupe.slice(0, espace) : coupe).trim();
    };
    const titre = court(fr), titreEn = court(en) || titre;
    if (!titre || !narrCle('news|' + titre.toLowerCase().slice(0, 60))) return;
    const actifs = Array.isArray(markets) ? [...new Set(markets.filter(x => x === 'BTC' || x === 'GOLD'))] : [];
    const directionValide = x => ['BULLISH', 'BEARISH', 'MIXED', 'NEUTRAL'].includes(x);
    const directionsValides = directions && typeof directions === 'object' && !Array.isArray(directions)
      && actifs.length > 0 && Object.keys(directions).length === actifs.length
      && actifs.every(x => directionValide(directions[x]));
    const metaImpact = ['HIGH', 'MEDIUM', 'LOW'].includes(impact) ? impact : null;
    const biais = directionsValides && metaImpact
      ? Object.fromEntries(actifs.map(x => [x, directions[x]]))
      : null;
    const r = narrMarche();
    if (r) narrOuvrir('news', m, r, r.en.c);
    narrPousser('news', {
      m, titre, titre_en: titreEn,
      impact: metaImpact && biais ? metaImpact : null,
      markets: metaImpact && biais ? actifs : [],
      directions: metaImpact && biais ? biais : {}
    });
  }
  // Une réplique longue est coupée en morceaux de 110 caractères au plus : la synthèse vocale coupe les phrases trop longues (v12.2.45).
  const NARR_MORCEAU_MAX = 110;
  // Une phrase finie se termine par un point, un point d’interrogation ou d’exclamation (guillemet ou parenthèse de fermeture admis).
  function narrFinPhrase(texte) { return /[.!?]["»”)]*\s*$/.test(String(texte || '').trim()); }
  // L’attente de clôture qui chevauche la coupure (début avant, fin après) : elle n’est jamais coupée en deux.
  function narrAttenteQui(texte, coupe) {
    const re = new RegExp(NARR_ATTENTE.source, 'gi');
    let m;
    while ((m = re.exec(texte)) !== null && m.index < coupe) {
      if (!m[0].length) { re.lastIndex++; continue; }
      if (m.index + m[0].length > coupe) return { debut: m.index, fin: m.index + m[0].length };
    }
    return null;
  }
  function narrDecouper(texte) {
    let reste = String(texte || '').replace(/\s+/g, ' ').trim();
    const morceaux = [];
    while (reste.length > NARR_MORCEAU_MAX) {
      const fenetre = reste.slice(0, NARR_MORCEAU_MAX + 1);
      const ponctuation = /[.;,!?](?=\s)/g;
      let coupe = -1, m;
      while ((m = ponctuation.exec(fenetre)) !== null) coupe = m.index + 1;
      if (coupe < 40) coupe = fenetre.lastIndexOf(' ');
      if (coupe < 40) coupe = NARR_MORCEAU_MAX;
      const attente = narrAttenteQui(reste, coupe);
      if (attente) {
        if (attente.debut >= 40) coupe = attente.debut;
        else if (attente.fin <= NARR_MORCEAU_MAX) coupe = attente.fin;
      }
      morceaux.push(reste.slice(0, coupe).trim());
      reste = reste.slice(coupe).trim();
    }
    if (reste) morceaux.push(reste);
    return morceaux.filter(Boolean);
  }
  // Répliques d'événements, FR puis EN. Chaque variante : fr / en = liste de [locuteur, texte]. {clé} est rempli depuis le contexte réel.
  const NARR_BANQUE = {
    manip_haut: [
      { id: 'mh1', fr: [['t', 'Belle mèche du haut sur la bougie {tf} : le prix a touché le haut, puis il est redescendu dans le corps.'], ['l', 'Piège possible : la mèche penche vers le short. On attend la clôture {tfc} avant de croire la cassure.']], en: [['t', 'Nice upper wick on the {tf_en} candle: price touched the top, then fell back into the body.'], ['l', 'A trap is possible: the wick leans short. We wait for the close {tfc_en} before believing a breakout.']] },
      { id: 'mh2', fr: [['t', 'Mèche haute marquée, petit corps : les vendeurs repoussent le prix.'], ['l', 'Oui, le sens penche short tant que la clôture {tfc} ne prouve pas le contraire. On suit la clôture {tfc}, pas la mèche.']], en: [['t', 'Big upper wick, small body: sellers push the price back.'], ['l', 'Yes, it leans short until the close {tfc_en} proves otherwise. We follow the close {tfc_en}, not the wick.']] },
      { id: 'mh3', fr: [['t', 'Le haut a été testé puis rejeté sur la bougie {tf}.'], ['l', 'La vraie question : le short tient tant que la prochaine clôture {tfc} reste sous le haut. Si elle revient au-dessus, le long reprend.']], en: [['t', 'The top was tested, then rejected on the {tf_en} candle.'], ['l', 'The real question: short holds while the next close {tfc_en} stays below the top. If it comes back above, long takes over.']] }
    ],
    manip_bas: [
      { id: 'mb1', fr: [['t', 'Belle mèche du bas sur la bougie {tf} : le prix a touché le bas, puis il est revenu dans le corps.'], ['l', 'Donc ça peut être un balayage vers le long. On attend la clôture {tfc} avant de le croire.']], en: [['t', 'Nice lower wick on the {tf_en} candle: price touched the low, then came back into the body.'], ['l', 'So it could be a sweep towards long. We wait for the close {tfc_en} before believing it.']] },
      { id: 'mb2', fr: [['t', 'Mèche basse marquée, petit corps : les acheteurs défendent le bas.'], ['l', 'Le sens penche vers le long, mais rien n’est confirmé. On ne va pas plus vite que la clôture {tfc}.']], en: [['t', 'Big lower wick, small body: buyers defend the low.'], ['l', 'Long leans that way, but nothing is confirmed. We won’t go faster than the close {tfc_en}.']] },
      { id: 'mb3', fr: [['t', 'Le bas a été testé puis défendu sur la bougie {tf}.'], ['l', 'La vraie question : le long tient tant que la prochaine clôture {tfc} reste au-dessus du bas. Si elle repasse dessous, le short revient.']], en: [['t', 'The low was tested, then defended on the {tf_en} candle.'], ['l', 'The real question: long holds while the next close {tfc_en} stays above the low. If it drops below, short returns.']] }
    ],
    pulsion_haut: [
      { id: 'ph1', fr: [['t', 'Grosse pulsion vers le haut, d’un coup : le sens est long pour cette bougie.'], ['l', 'Ce genre de mouvement attire tout le monde. On ne court pas après le prix : on attend la clôture {tfc}.']], en: [['t', 'Big push upwards, all at once: the long side for this candle.'], ['l', 'This move pulls everyone in. We don’t chase the price: we wait for the close {tfc_en}.']] },
      { id: 'ph2', fr: [['t', 'La bougie {tf} s’envole vers le haut.'], ['l', 'On laisse la bougie {tf} finir. La clôture {tfc} dira si l’envolée tient ou si le long s’essouffle.']], en: [['t', 'The {tf_en} candle is shooting up.'], ['l', 'We let the {tf_en} candle finish. The close {tfc_en} will tell whether the rise holds or the long runs out of steam.']] },
      { id: 'ph3', fr: [['t', 'Un coup d’accélération vers le haut sur la bougie {tf}.'], ['l', 'Une accélération ne dit pas la suite : le sens est long pour l’instant, on attend la clôture {tfc}.']], en: [['t', 'An acceleration upwards on the {tf_en} candle.'], ['l', 'An acceleration does not tell us what comes next: for now long is the direction; we wait for the close {tfc_en}.']] }
    ],
    pulsion_bas: [
      { id: 'pb1', fr: [['t', 'Grosse pulsion vers le bas, la bougie pique : le sens est short pour cette bougie.'], ['l', 'Les vendeurs frappent fort. On laisse la bougie {tf} finir avant tout commentaire.']], en: [['t', 'Big push downwards, the candle is stinging: the short side for this candle.'], ['l', 'Sellers are hitting hard. We let the {tf_en} candle finish before any comment.']] },
      { id: 'pb2', fr: [['t', 'La bougie {tf} plonge d’un coup.'], ['l', 'Ni panique ni précipitation : la clôture {tfc} dira si la chute tient, ou si le short s’essouffle.']], en: [['t', 'The {tf_en} candle dives all at once.'], ['l', 'No panic, no rush: the close {tfc_en} will tell whether the drop holds or short runs out of steam.']] },
      { id: 'pb3', fr: [['t', 'Un coup d’accélération vers le bas sur la bougie {tf}.'], ['l', 'Une accélération ne dit pas la suite : le sens est short pour l’instant, on attend la clôture {tfc}.']], en: [['t', 'An acceleration downwards on the {tf_en} candle.'], ['l', 'An acceleration does not tell us what comes next: for now short is the direction; we wait for the close {tfc_en}.']] }
    ],
    prep: [
      { id: 'pr1', fr: [['t', 'Le bot a préparé un plan sur ce marché : il n’est pas encore déclenché.'], ['l', 'Donc on ne bouge pas tant que la bougie en cours ne se referme pas : elle se clôture {temps}.']], en: [['t', 'The bot has prepared a plan on this market: it is not triggered yet.'], ['l', 'So we don’t move until the current candle closes: it closes {temps_en}.']] },
      { id: 'pr2', fr: [['t', 'Le marché se rapproche de la zone surveillée.'], ['l', 'On attend la clôture {tfc} qui tranche : elle arrive {temps}.']], en: [['t', 'The market is getting closer to the zone we are watching.'], ['l', 'We wait for the close {tfc_en} that decides: it comes {temps_en}.']] },
      { id: 'pr3', fr: [['t', 'Le plan est prêt côté bot, mais rien n’est encore confirmé.'], ['l', 'Il faut que le prix confirme dans la zone. Tu en penses quoi ? La bougie se clôture {temps}.']], en: [['t', 'The plan is ready on the bot side, but nothing is confirmed yet.'], ['l', 'The price has to confirm inside the zone. What do you think? The {tf_en} candle closes {temps_en}.']] }
    ],
    entree: [
      { id: 'en1', fr: [['t', 'Le bot vient de déclencher son plan sur ce marché.'], ['l', 'Rappel : on ne court jamais après le prix. On lit le plan en entier avant toute réaction.']], en: [['t', 'The bot has just triggered its plan on this market.'], ['l', 'Reminder: we never chase the price. We read the whole plan before any reaction.']] },
      { id: 'en2', fr: [['t', 'Le bot confirme son déclenchement sur ce marché.'], ['l', 'Tu le notes ? Aucune décision sans avoir lu le plan complet. On reste discipliné.']], en: [['t', 'The bot confirms its trigger on this market.'], ['l', 'Are you noting that? No decision without reading the full plan. We stay disciplined.']] }
    ],
    fin_entree: [
      { id: 'fe1', fr: [['t', 'Le bot ne suit plus de plan déclenché sur ce marché.'], ['l', 'On range le plan et on reste attentif au prochain mouvement.']], en: [['t', 'The bot is no longer tracking a triggered plan on this market.'], ['l', 'We put the plan away and stay alert for the next move.']] },
      { id: 'fe2', fr: [['t', 'Fin du suivi côté bot : le plan n’est plus actif.'], ['l', 'Rien n’est acquis. On revient au graphique et on reste neutre.']], en: [['t', 'End of tracking on the bot side: the plan is no longer active.'], ['l', 'Nothing is settled. We go back to the chart and stay neutral.']] }
    ],
    prep_annulee: [
      { id: 'pa1', fr: [['t', 'Le plan préparé n’a pas été déclenché.'], ['l', 'On passe à autre chose : rien n’est acquis tant que la clôture {tfc} ne tranche pas.']], en: [['t', 'The prepared plan was not triggered.'], ['l', 'We move on: nothing is settled until a close {tfc_en} decides it.']] },
      { id: 'pa2', fr: [['t', 'Le bot a abandonné la préparation : le scénario n’est plus d’actualité.'], ['l', 'On reste neutre et on attend un nouveau mouvement franc.']], en: [['t', 'The bot cancelled the preparation: the scenario is no longer current.'], ['l', 'We stay neutral and wait for a new clear move.']] }
    ],
    news: [
      { id: 'nw1', fr: [['t', 'News de dernière minute : {titre}. Le marché peut bouger fort.'], ['l', 'On n’agit pas sur le premier mouvement : on attend la clôture {tfc}. Tu l’as vue ?']], en: [['t', 'Breaking news: {titre_en}. The market can move hard.'], ['l', 'We don’t act on the first move: we wait for the close {tfc_en}. Did you see it?']] },
      { id: 'nw2', fr: [['t', 'Attention, news de dernière minute : {titre}.'], ['l', 'Le marché peut partir vite, puis revenir : ni long ni short avant la clôture {tfc}.']], en: [['t', 'Careful, breaking news: {titre_en}.'], ['l', 'The market can run fast, then come back: neither long nor short before the close {tfc_en}.']] },
      { id: 'nw3', fr: [['t', 'Une news vient de tomber : {titre}.'], ['l', 'Premier réflexe : ne pas courir. La clôture {tfc} montrera comment le marché l’encaisse.']], en: [['t', 'A news item just came out: {titre_en}.'], ['l', 'First reflex: don’t rush. The close {tfc_en} will show how the market takes it.']] }
    ],
    pause: [
      { id: 'ps1', fr: [['t', 'Les petites unités pointent {vers_petit}, les grosses {vers_gros} : c’est une pause.'], ['l', 'Donc on attend la clôture {tfc} qui tranche avant de conclure.']], en: [['t', 'The small timeframes point {vers_petit_en}, the large ones {vers_gros_en}: it is a pause.'], ['l', 'So we wait for the close {tfc_en} that settles it before concluding.']] },
      { id: 'ps2', fr: [['t', 'Pause visible dans le tableau : les petites unités pointent {vers_petit}, les grosses {vers_gros}.'], ['l', 'Le long ou le short se décidera à la prochaine clôture {tfc}, pas dans notre hâte.']], en: [['t', 'Visible pause in the table: the small timeframes point {vers_petit_en}, the large ones {vers_gros_en}.'], ['l', 'The long or the short will be decided by the next close {tfc_en}, not in our rush.']] },
      { id: 'ps3', fr: [['t', 'Le tableau hésite entre les petites et les grosses unités.'], ['l', 'Une pause, pas un retournement : petites unités {sens_petit}, grosses {sens_gros}. On attend la clôture {tfc}.']], en: [['t', 'The table is torn between the small and the large timeframes.'], ['l', 'A pause, not a reversal: small units {sens_petit_en}, large ones {sens_gros_en}. We wait for the close {tfc_en}.']] }
    ],
    compression: [
      { id: 'cp1', fr: [['t', 'Les unités se resserrent : une compression annonce souvent un mouvement fort.'], ['l', 'Oui, mais le sens viendra de la clôture {tfc} : ni long ni short pour l’instant. On ne force rien.']], en: [['t', 'The timeframes are tightening: a squeeze often announces a strong move.'], ['l', 'Yes, but the direction comes from the close {tfc_en}: neither long nor short yet. We force nothing.']] },
      { id: 'cp2', fr: [['t', 'Compression dans le tableau : le marché se resserre.'], ['l', 'On ne devine pas entre le long et le short. On attend la clôture {tfc}.']], en: [['t', 'Compression in the table: the market is tightening.'], ['l', 'We don’t guess between the long and the short. We wait for the close {tfc_en}.']] },
      { id: 'cp3', fr: [['t', 'Le marché se resserre sur ses unités : un mouvement se prépare.'], ['l', 'Un resserrement n’indique pas le sens : ni long ni short tant que la clôture {tfc} ne tranche pas.']], en: [['t', 'The market is tightening across its timeframes: a move is being prepared.'], ['l', 'A squeeze shows no direction: neither long nor short until the close {tfc_en} decides.']] }
    ],
    regime_monte: [
      { id: 'rm1', fr: [['t', 'Les dernières bougies montent doucement : le sens penche vers le long.'], ['l', 'Une hausse calme vers le long vaut mieux qu’une hausse en force.']], en: [['t', 'The last candles are rising gently: the long side leans.'], ['l', 'A calm rise towards the long side is better than a forced one.']] },
      { id: 'rm2', fr: [['t', 'Le marché grimpe par petites touches depuis un moment, vers le long.'], ['l', 'Tant que les clôtures suivent, le long reste le sens à surveiller, sans courir après le prix.']], en: [['t', 'The market has been climbing in small steps for a while, towards the long side.'], ['l', 'While the closes keep following, the long side stays the one to watch, without chasing the price.']] },
      { id: 'rm3', fr: [['t', 'Une série de clôtures plus hautes se dessine vers le long.'], ['l', 'On ne s’emballe pas : on vérifie chaque clôture {tfc}. Le sens long doit tenir.']], en: [['t', 'A run of higher closes is taking shape towards the long side.'], ['l', 'We don’t get carried away: we check every close {tfc_en}. The long side has to hold.']] }
    ],
    regime_descend: [
      { id: 'rd1', fr: [['t', 'Les dernières bougies descendent doucement : le sens penche vers le short.'], ['l', 'Une baisse calme vers le short demande autant de prudence qu’une baisse en force.']], en: [['t', 'The last candles are sinking gently: the short side leans.'], ['l', 'A calm drop towards the short side deserves as much care as a forced one.']] },
      { id: 'rd2', fr: [['t', 'Le marché glisse par petites touches depuis un moment, vers le short.'], ['l', 'Tant que les clôtures suivent, le short reste le sens à surveiller. On ne devine pas le fond.']], en: [['t', 'The market has been sliding in small steps for a while, towards the short side.'], ['l', 'While the closes keep following, the short side stays the one to watch. We don’t guess the bottom.']] },
      { id: 'rd3', fr: [['t', 'Une série de clôtures plus basses se dessine vers le short.'], ['l', 'Le sens short doit tenir. On ne s’emballe pas : on vérifie chaque clôture {tfc}.']], en: [['t', 'A run of lower closes is taking shape towards the short side.'], ['l', 'The short side has to hold. We don’t get carried away: we check every close {tfc_en}.']] }
    ],
    regime_plat: [
      { id: 'rp1', fr: [['t', 'Le marché tourne en rond : ni long ni short net pour l’instant.'], ['l', 'Un marché plat prépare souvent un mouvement : ni long ni short pour l’instant. On reste patient.']], en: [['t', 'The market is going round in circles: neither a clear long nor a clear short.'], ['l', 'A flat market often prepares a move: neither long nor short for now. We stay patient.']] },
      { id: 'rp2', fr: [['t', 'Petites bougies, pas de long ni de short franc depuis un moment.'], ['l', 'On ne force rien : on laisse le marché choisir entre le long et le short.']], en: [['t', 'Small candles, no clear long or short for a while.'], ['l', 'We force nothing: we let the market choose between the long and the short.']] }
    ],
    expire: [
      { id: 'ex1', fr: [['t', 'Pas de clôture nette depuis un moment : on arrête d’attendre celle-là.'], ['l', 'On repartira du graphique au prochain mouvement franc.']], en: [['t', 'No clean close for a while: we stop waiting for that one.'], ['l', 'We restart from the chart on the next clear move.']] },
      { id: 'ex2', fr: [['t', 'Le marché ne tranche plus : on lâche cette attente.'], ['l', 'Rien n’est acquis. On reste neutre jusqu’au prochain mouvement franc.']], en: [['t', 'The market is no longer deciding: we let go of this wait.'], ['l', 'Nothing is settled. We stay neutral until the next clear move.']] }
    ]
  };
  // Débat bougie par bougie (FR puis EN). Chaque variante : [locuteur, texte] ; t = Thomas, l = Leïla.
  // Règle : toute réplique qui parle de retournement, de pause, de tendance ou d'hésitation dit LONG ou SHORT.
  const NARR_DEBAT = {
    desc_flip: [
      { id: 'df1', fr: [['t', 'La bougie {tf} vient de devenir {couleur} : le sens penche {vers} pour cette bougie.']], en: [['t', 'The {tf_en} candle has just turned {couleur_en}: the bias leans {vers_en} for this candle.']] },
      { id: 'df2', fr: [['t', 'Changement de couleur sur la bougie {tf}, qui devient {couleur}. Le sens bascule {vers}.']], en: [['t', 'Colour change on the {tf_en} candle, which turns {couleur_en}. The direction flips {vers_en}.']] },
      { id: 'df3', fr: [['t', 'Retournement de couleur : la bougie {tf} finit {couleur}, donc le sens se déplace {vers}.']], en: [['t', 'Colour reversal: the {tf_en} candle finishes {couleur_en}, so the direction moves {vers_en}.']] },
      { id: 'df4', fr: [['t', 'La bougie {tf} change de camp et devient {couleur}. Pour cette bougie, le sens est {sens}.']], en: [['t', 'The {tf_en} candle switches sides and turns {couleur_en}. For this candle, the direction is {sens_en}.']] }
    ],
    nuance_flip: [
      { id: 'nf1', fr: [['l', 'Une bougie qui change de couleur ne valide ni le long ni le short. Je veux voir la clôture {tfc}.'], ['t', 'D’accord : on attend la clôture {tfc} suivante. Si elle tient, le sens {sens} gagne du terrain.']], en: [['l', 'One candle changing colour validates neither long nor short. I want to see the close {tfc_en}.'], ['t', 'Agreed: we wait for the next close {tfc_en}. If it holds, the direction {vers_en} gains ground.']] },
      { id: 'nf2', fr: [['l', 'Est-ce que la clôture {tfc} confirme, ou c’est une simple mèche ?'], ['t', 'La clôture {tfc} tranche. Tant qu’elle n’est pas là, je ne dis pas que le sens {sens} est acquis.']], en: [['l', 'Does the close {tfc_en} confirm it, or is it just a wick?'], ['t', 'The close {tfc_en} decides. Until then, the direction {vers_en} is not settled.']] },
      { id: 'nf3', fr: [['l', 'Attention à ne pas courir après le prix sur un seul mouvement.'], ['t', 'Tout à fait. On lit la clôture {tfc}, puis on dit si le sens {sens} tient ou non.']], en: [['l', 'Careful not to chase the price on a single move.'], ['t', 'Exactly. We read the close {tfc_en}, then we say whether the direction {vers_en} holds or not.']] },
      { id: 'nf4', fr: [['l', 'Ce changement de couleur, on le garde en tête, mais on ne le joue pas tout de suite.'], ['t', 'Donc on note le sens {sens} et on revient à la prochaine clôture {tfc}.']], en: [['l', 'We keep this colour change in mind, but we do not act on it right away.'], ['t', 'So we note the direction {vers_en} and we come back at the next close {tfc_en}.']] }
    ],
    desc_serie: [
      { id: 'ds1', fr: [['t', 'Plusieurs bougies {couleur_pl} de suite : le sens penche {vers} depuis un moment.']], en: [['t', 'Several {couleur_pl_en} candles in a row: the bias has leaned {vers_en} for a while.']] },
      { id: 'ds2', fr: [['t', 'Série de bougies {couleur_pl} : le sens {sens} s’installe, mais il faut le confirmer.']], en: [['t', 'A run of {couleur_pl_en} candles: the {sens_en} side settles in, but it has to be confirmed.']] },
      { id: 'ds3', fr: [['t', 'Les bougies {couleur_pl} s’enchaînent, le sens penche {vers} sur ce mouvement.']], en: [['t', 'The {couleur_pl_en} candles keep coming, the bias leans {vers_en} on this move.']] }
    ],
    nuance_serie: [
      { id: 'ns1', fr: [['l', 'Une série penche vers le {sens}, mais elle peut s’essouffler sur une seule mèche.'], ['t', 'Oui. Donc on attend la prochaine clôture {tfc} avant de dire que la série continue vers le {sens}.']], en: [['l', 'A run leans towards the {sens_en} side, but it can run out of steam on a single wick.'], ['t', 'Yes. We wait for the next close {tfc_en} before saying the run continues {vers_en}.']] },
      { id: 'ns2', fr: [['l', 'Plusieurs bougies du même côté, c’est bien. Reste à savoir si le sens {sens} tient.'], ['t', 'La clôture {tfc} suivante le dira. Je ne vais pas plus vite qu’elle.']], en: [['l', 'Several candles on the same side is good. The question is whether the direction {vers_en} holds.'], ['t', 'The next close {tfc_en} will show it. I am not going faster than that.']] },
      { id: 'ns3', fr: [['l', 'On ne compte pas les bougies, on regarde ce que la clôture {tfc} confirme.'], ['t', 'Exact. Si elle confirme, le sens {sens} est là. Sinon, on reste neutre.']], en: [['l', 'We do not count candles, we look at what the close {tfc_en} confirms.'], ['t', 'Exactly. If it confirms, the {sens_en} side is there. Otherwise, we stay neutral.']] }
    ],
    desc_calme: [
      { id: 'dc1', fr: [['t', 'Bougie {tf} {couleur}, sans mèche marquée : le sens est {sens} pour cette bougie, sans accélération.']], en: [['t', 'The {tf_en} candle closed {couleur_en}, with no big wick: the {sens_en} side for this candle, no acceleration.']] },
      { id: 'dc2', fr: [['t', 'Rien de spectaculaire sur la bougie {tf}, qui finit {couleur}. Le sens {sens} reste léger.']], en: [['t', 'Nothing spectacular on the {tf_en} candle, which finishes {couleur_en}. The {sens_en} side stays light.']] },
      { id: 'dc3', fr: [['t', 'Bougie {tf} tranquille, {couleur}. On lit le sens {sens}, mais sans conviction forte.']], en: [['t', 'Quiet {tf_en} candle, {couleur_en}. We read the {sens_en} side, but without strong conviction.']] }
    ],
    nuance_calme: [
      { id: 'nc1', fr: [['l', 'Une bougie calme ne tranche ni le long ni le short. On attend la clôture {tfc} suivante.'], ['t', 'Exactement. On n’invente pas un mouvement qui n’est pas là.']], en: [['l', 'A quiet candle settles neither the long nor the short. We wait for the next close {tfc_en}.'], ['t', 'Exactly. We do not invent a move that is not there.']] },
      { id: 'nc2', fr: [['l', 'Tu lis quoi dans cette bougie, à part la couleur ?'], ['t', 'Rien d’autre : pas de cassure, pas de mèche. Donc on garde le sens {sens} en tête, sans plus.']], en: [['l', 'What do you read in this candle, apart from the colour?'], ['t', 'Nothing else: no breakout, no wick. So we keep the {sens_en} side in mind, nothing more.']] },
      { id: 'nc3', fr: [['l', 'Pas de grand mouvement, mais c’est déjà une information.'], ['t', 'Oui, on la note. Le marché n’a pas encore dit où il veut aller.']], en: [['l', 'No big move, but that is already information.'], ['t', 'Yes, we note it. The market has not yet said where it wants to go.']] }
    ]
  };
  // Débat bougie par bougie, suite : grandes bougies, mèches, désaccords (FR puis EN). Même règle que debat_a.
  // Une mèche se dit par son côté (haut ou bas) et sa couleur ; le sens est dit en toutes lettres (LONG ou SHORT).
  const NARR_DEBAT2 = {
    desc_grande: [
      { id: 'dg1', fr: [['t', 'Grosse bougie {tf}, {couleur} : le sens {sens} domine pour cette bougie.']], en: [['t', 'Big {tf_en} candle, {couleur_en}: the {sens_en} side dominates this candle.']] },
      { id: 'dg2', fr: [['t', 'La bougie {tf} prend beaucoup de place, et elle finit {couleur}. Le sens {sens} s’impose sur elle.']], en: [['t', 'The {tf_en} candle takes a lot of room, and it finishes {couleur_en}. The {sens_en} side wins this one.']] },
      { id: 'dg3', fr: [['t', 'Gros mouvement sur la bougie {tf} : elle est {couleur}, donc le sens est {sens}.']], en: [['t', 'Big move on the {tf_en} candle: it is {couleur_en}, so the side is {sens_en}.']] },
      { id: 'dg4', fr: [['t', 'Une bougie {tf} large, {couleur}. Le sens {sens} tient la bougie, mais il reste à confirmer.']], en: [['t', 'A wide {tf_en} candle, {couleur_en}. The {sens_en} side holds the candle, but it still has to be confirmed.']] }
    ],
    nuance_grande: [
      { id: 'ng1', fr: [['l', 'Grosse bougie, oui, mais une seule ne suffit pas à installer le sens {sens}.'], ['t', 'Exact. On attend la clôture {tfc} suivante pour voir si le sens {sens} se maintient.']], en: [['l', 'Big candle, yes, but one candle is not enough to set the {sens_en} side in place.'], ['t', 'Exactly. We wait for the next close {tfc_en} to see whether the {sens_en} side holds.']] },
      { id: 'ng2', fr: [['l', 'Pas de précipitation : une grosse bougie peut aussi être une fausse sortie.'], ['t', 'Oui. Donc on ne suit pas l’élan : on lit la clôture {tfc} avant de dire que le sens {sens} est acquis.']], en: [['l', 'No rush: a big candle can also be a false move.'], ['t', 'Yes. We don’t chase momentum: we read the close {tfc_en} before calling {sens_en} settled.']] },
      { id: 'ng3', fr: [['l', 'Tu regardes où, dans cette grosse bougie : le corps ou les mèches ?'], ['t', 'Le corps montre le sens {sens}. Les mèches diront si ça tient. On attend la clôture {tfc}.']], en: [['l', 'Where are you looking in this big candle: the body or the wicks?'], ['t', 'The body shows {sens_en}. The wicks will say whether it holds. We wait for the close {tfc_en}.']] },
      { id: 'ng4', fr: [['l', 'Une grosse bougie attire l’œil, mais le sens {sens} doit être confirmé ensuite.'], ['t', 'D’accord : on note le sens {sens} et on revient à la prochaine clôture {tfc}.']], en: [['l', 'A big candle catches the eye, but the {sens_en} side has to be confirmed afterwards.'], ['t', 'Agreed: we note the {sens_en} side and come back at the next close {tfc_en}.']] }
    ],
    desaccord: [
      { id: 'da1', fr: [['t', 'Cette grosse bougie montre que le sens {sens} est fort.'], ['l', 'Je ne suis pas d’accord : fort, ça ne veut pas dire acquis. On attend la clôture {tfc}.'], ['t', 'Peut-être. On garde le sens {sens} à l’œil, et la clôture {tfc} tranchera.']], en: [['t', 'This big candle shows the {sens_en} side is strong.'], ['l', 'I don’t agree: strong does not mean settled. We wait for the close {tfc_en}.'], ['t', 'Maybe. We keep the {sens_en} side in view, and the close {tfc_en} will decide.']] },
      { id: 'da2', fr: [['t', 'La bougie {tf} est grosse, et le sens {sens} la domine.'], ['l', 'Non, pas sûre : une grosse bougie peut s’inverser vite. Je préfère la clôture {tfc}.'], ['t', 'Ça se défend. On reste sur le sens {sens} tant que la clôture {tfc} ne le contredit pas.']], en: [['t', 'The {tf_en} candle is big, and the {sens_en} side dominates it.'], ['l', 'No, I am not sure: a big candle can reverse fast, long or short. I prefer the close {tfc_en}.'], ['t', 'Fair enough. We stay {sens_en} while the close {tfc_en} does not contradict it.']] },
      { id: 'da3', fr: [['t', 'Une grosse bougie {tf}, {couleur}, et le sens {sens} la porte.'], ['l', 'Ce n’est pas la bougie qui décide, c’est ce qui suit. Donc pas de conclusion maintenant.'], ['t', 'Exact. Le sens {sens} reste la référence jusqu’à la clôture {tfc}.']], en: [['t', 'A big {tf_en} candle, {couleur_en}, and the {sens_en} side carries it.'], ['l', 'It is not the candle that decides, it is what follows. So no conclusion now.'], ['t', 'Exactly. The {sens_en} side stays the reference until the close {tfc_en}.']] }
    ],
    desc_meche: [
      { id: 'dm1', fr: [['t', 'Mèche du {cote_meche} marquée sur la bougie {tf} : le prix a été testé puis repoussé, le corps reste petit.']], en: [['t', 'Wick at the {cote_meche_en} of the {tf_en} candle: price was tested, then pushed back, and the body stays small.']] },
      { id: 'dm2', fr: [['t', 'Belle mèche du {cote_meche} sur la bougie {tf}, avec un petit corps.']], en: [['t', 'Nice wick at the {cote_meche_en} of the {tf_en} candle, with a small body.']] },
      { id: 'dm3', fr: [['t', 'Mèche du {cote_meche} sur la bougie {tf} : le marché a hésité avant de finir {couleur}.']], en: [['t', 'Wick at the {cote_meche_en} of the {tf_en} candle: the market hesitated before finishing {couleur_en}.']] },
      { id: 'dm4', fr: [['t', 'Le {cote_meche} de la bougie {tf} a été testé, avec une mèche bien visible.']], en: [['t', 'The {cote_meche_en} of the {tf_en} candle was tested, with a clearly visible wick.']] }
    ],
    nuance_meche_haute_verte: [
      { id: 'mhv1', fr: [['l', 'Mèche du haut sur une bougie verte : les vendeurs ont repoussé le prix, le sens penche vers le short.'], ['t', 'Oui, mais la bougie finit verte : le long n’est pas mort. On attend la clôture {tfc} pour trancher.']], en: [['l', 'Wick at the top of a green candle: sellers pushed the price back, the short side leans.'], ['t', 'Yes, but the candle closes green: long is not dead. We wait for the close {tfc_en} to decide.']] },
      { id: 'mhv2', fr: [['l', 'Une mèche du haut sur une bougie verte, ça freine le long sans le casser.'], ['t', 'Donc le short gagne du terrain, mais il faut une clôture {tfc} sous le haut pour confirmer.']], en: [['l', 'A wick at the top on a green candle slows the long without breaking it.'], ['t', 'So short gains a little ground, but it takes a close {tfc_en} under the top to confirm.']] },
      { id: 'mhv3', fr: [['l', 'Mèche haute, bougie verte : le long est freiné, mais il n’est pas cassé.'], ['t', 'Pas tout à fait. Le short penche pour l’instant, et la clôture {tfc} suivante dira si le haut tient.']], en: [['l', 'Wick at the top, green candle: the long is slowed, but not broken.'], ['t', 'Not quite. Short leans for now, and the next close {tfc_en} will say whether the top holds.']] }
    ],
    nuance_meche_haute_rouge: [
      { id: 'mhr1', fr: [['l', 'Mèche du haut sur une bougie rouge : le short a repoussé la hausse, le sens reste short.'], ['t', 'Oui, et la bougie finit rouge. Mais une seule clôture {tfc} ne suffit pas pour valider le short.']], en: [['l', 'Wick at the top of a red candle: the short pushed the rise back, the short side stays.'], ['t', 'Yes, and the candle finishes red. But one close {tfc_en} is not enough to validate the short.']] },
      { id: 'mhr2', fr: [['l', 'Une mèche du haut et une bougie rouge, ça pèse sur le long.'], ['t', 'Le sens reste short tant que la prochaine clôture {tfc} ne revient pas au-dessus du haut.']], en: [['l', 'A wick at the top and a red candle weigh on the long.'], ['t', 'The short side stays while the next close {tfc_en} does not come back above the top.']] },
      { id: 'mhr3', fr: [['l', 'Rouge avec une mèche haute : on n’a pas de cassure, donc pas de retournement vers le long.'], ['t', 'Exact. Le sens short reste celui à surveiller, sans conclure avant la clôture {tfc}.']], en: [['l', 'Red with a wick at the top: no breakout, so no reversal towards the long side.'], ['t', 'Exactly. The short side stays the one to watch, with no conclusion before the close {tfc_en}.']] }
    ],
    nuance_meche_basse_verte: [
      { id: 'mbv1', fr: [['l', 'Mèche du bas sur une bougie verte : les acheteurs ont défendu le bas, le sens penche vers le long.'], ['t', 'Oui, c’est un balayage possible. Mais rien n’est confirmé tant que la clôture {tfc} ne tranche pas.']], en: [['l', 'Wick at the bottom of a green candle: buyers defended the low, the long side leans.'], ['t', 'Yes, it could be a sweep. But nothing is confirmed until the close {tfc_en} decides.']] },
      { id: 'mbv2', fr: [['l', 'Une mèche du bas sur une bougie verte, c’est le long qui tient le bas.'], ['t', 'Donc le sens long gagne du terrain, sans être acquis. On attend la clôture {tfc}.']], en: [['l', 'A wick at the bottom on a green candle: the long side is holding the low.'], ['t', 'So the long side gains ground, without being settled. We wait for the close {tfc_en}.']] },
      { id: 'mbv3', fr: [['l', 'Mèche basse, bougie verte : le short a été repoussé, mais on ne court pas après le prix.'], ['t', 'Exact. Le sens penche vers le long, et la prochaine clôture {tfc} confirmera ou non le bas.']], en: [['l', 'Wick at the bottom, green candle: the short was pushed back, but we don’t chase the price.'], ['t', 'Exactly. The long side leans, and the next close {tfc_en} will confirm or not the low.']] }
    ],
    nuance_meche_basse_rouge: [
      { id: 'mbr1', fr: [['l', 'Mèche du bas sur une bougie rouge : le bas a été défendu, mais la bougie finit sous l’ouverture.'], ['t', 'Donc le short reste, bas testé. Une clôture {tfc} au-dessus du bas pourrait faire basculer vers le long.']], en: [['l', 'Wick at the bottom of a red candle: the low was defended, but the candle finishes below the open.'], ['t', 'So short stays, low tested. A close {tfc_en} back above the low could flip it to long.']] },
      { id: 'mbr2', fr: [['l', 'Une mèche basse sur une bougie rouge : le short est toujours là, mais le bas tient.'], ['t', 'Oui. Le sens short reste à surveiller, et la clôture {tfc} suivante dira si le bas cède vraiment.']], en: [['l', 'A wick at the bottom on a red candle: the short is still there, but the low holds.'], ['t', 'Yes. Short stays to watch, and the next close {tfc_en} will say whether the low gives way.']] },
      { id: 'mbr3', fr: [['l', 'Rouge, avec une mèche du bas : on ne voit pas encore de retournement vers le long.'], ['t', 'Exact. Le sens short domine, et on attend la clôture {tfc} pour le confirmer.']], en: [['l', 'Red, with a wick at the bottom: no reversal towards the long side is visible yet.'], ['t', 'Exactly. The short side dominates, and we wait for the close {tfc_en} to confirm it.']] }
    ]
  };
  // Variantes supplémentaires des groupes de débat (fusionnées par nom de groupe, sans écraser debat_a).
  const NARR_DEBAT_PLUS = {
    desc_flip: [
      { id: 'df5', fr: [['t', 'Bougie {tf} qui vire {couleur} : le sens bascule {vers}.']], en: [['t', 'The {tf_en} candle turns {couleur_en}: the direction switches {vers_en}.']] }
    ],
    nuance_flip: [
      { id: 'nf5', fr: [['l', 'Je ne sais pas encore si c’est un vrai changement {vers}.'], ['t', 'Moi non plus. La clôture {tfc} suivante répondra : elle confirme le sens {sens} ou elle le casse.']], en: [['l', 'I don’t know yet whether this is a real change {vers_en}.'], ['t', 'Me neither. The next close {tfc_en} will answer: it confirms {vers_en} or breaks it.']] }
    ],
    desc_serie: [
      { id: 'ds4', fr: [['t', 'Bougies {couleur_pl} qui se suivent : le sens {sens} gagne du terrain.']], en: [['t', 'Several {couleur_pl_en} candles in a row, and the {sens_en} side gains ground.']] },
      { id: 'ds5', fr: [['t', 'Encore une bougie {couleur} dans la série : le sens {sens} reste en place.']], en: [['t', 'One more {couleur_en} candle in the run: the direction {vers_en} stays in place.']] }
    ],
    nuance_serie: [
      { id: 'ns4', fr: [['l', 'Une série vers le {sens}, c’est bien, mais elle peut se casser vite sur une mèche.'], ['t', 'D’accord : on regarde la prochaine clôture {tfc} avant de dire que la série tient vers le {sens}.']], en: [['l', 'A run towards the {sens_en} side is good, but it can break fast on a single wick.'], ['t', 'Agreed: we check the next close {tfc_en} before saying the run holds {sens_en}.']] },
      { id: 'ns5', fr: [['l', 'Plusieurs bougies vers le {sens} ne garantissent rien pour la suivante.'], ['t', 'Non. Le sens {sens} est là, mais il faut la clôture {tfc} pour le valider.']], en: [['l', 'Several candles towards the {sens_en} side guarantee nothing for the next one.'], ['t', 'No. The {sens_en} side is there, but we need the close {tfc_en} to validate it.']] }
    ],
    desc_calme: [
      { id: 'dc4', fr: [['t', 'Bougie {tf} sans histoire, {couleur}, petite amplitude.']], en: [['t', 'Uneventful {tf_en} candle, {couleur_en}, small range.']] },
      { id: 'dc5', fr: [['t', 'Le marché respire sur la bougie {tf}, {couleur}, sans élan.']], en: [['t', 'The market is breathing on the {tf_en} candle, {couleur_en}, with no momentum.']] }
    ],
    nuance_calme: [
      { id: 'nc4', fr: [['l', 'Petite bougie : peut-on en tirer un côté, long ou short ?'], ['t', 'Un petit sens {sens}, oui, mais pas de quoi agir. On attend la clôture {tfc} suivante.']], en: [['l', 'Small candle: can we draw a long or short lean from it?'], ['t', 'A small {sens_en} lean, yes, but nothing to act on. We wait for the next close {tfc_en}.']] },
      { id: 'nc5', fr: [['l', 'On ne va pas inventer un mouvement sur une bougie aussi calme.'], ['t', 'Non. Le sens {sens} reste léger, on attend.']], en: [['l', 'We are not going to invent a move from a candle this quiet.'], ['t', 'No. The {sens_en} lean stays light, we wait.']] }
    ]
  };
  // Verdict de Thomas : une annonce de la bougie fermée, puis un constat. 7 annonces × 4 constats + 4 annonces directes = 32 phrases, FR et EN alignés.
  // Une même phrase n’est pas redite avant 30 min (narrChoisirParmi). Le niveau, la couleur et la durée viennent du contexte réel.
  const NARR_RESULTAT = {
    res_t: (() => {
      const annonces = [
        { fr: 'Clôture de la bougie {tf} :', en: 'Close of the {tf_en} candle:' },
        { fr: 'Bougie {tf} fermée :', en: 'Closed {tf_en} candle:' },
        { fr: 'Verdict de la bougie {tf} :', en: 'Verdict on the {tf_en} candle:' },
        { fr: 'Résultat de la bougie {tf} :', en: 'Result of the {tf_en} candle:' },
        { fr: 'Fin de la bougie {tf} :', en: 'End of the {tf_en} candle:' },
        { fr: 'Bougie {tf} close :', en: 'The {tf_en} candle is shut:' },
        { fr: 'La bougie {tf} est fermée :', en: 'The {tf_en} candle is closed:' }
      ];
      const constats = [
        { fr: 'elle est {cote}.', en: 'it is {cote_en}.' },
        { fr: 'elle clôture {cote}.', en: 'it closes {cote_en}.' },
        { fr: 'elle finit {couleur}, {cote}.', en: 'it finishes {couleur_en}, {cote_en}.' },
        { fr: 'elle se ferme {cote}, et elle est {couleur}.', en: 'it shuts {cote_en}, and it is {couleur_en}.' }
      ];
      const directes = [
        { fr: 'La bougie {tf} vient de clôturer {cote}.', en: 'The {tf_en} candle has just closed {cote_en}.' },
        { fr: 'La bougie {tf} se referme {cote}.', en: 'The {tf_en} candle closes {cote_en}.' },
        { fr: 'La bougie {tf} vient de se fermer {cote}.', en: 'The {tf_en} candle has just shut {cote_en}.' },
        { fr: 'La bougie {tf} se referme {cote}, et elle est {couleur}.', en: 'The {tf_en} candle closes {cote_en}, and it is {couleur_en}.' }
      ];
      const v = [];
      annonces.forEach(a => constats.forEach(c => v.push({ fr: [['t', a.fr + ' ' + c.fr]], en: [['t', a.en + ' ' + c.en]] })));
      directes.forEach(d => v.push({ fr: [['t', d.fr]], en: [['t', d.en]] }));
      return v;
    })(),
    // Explosion sur la bougie fermée : nommée à voix haute, haussière ou baissière.
    res_explosion: [
      { fr: [['t', 'Explosion {explosion} sur la bougie {tf} : le prix a bougé fort, d’un coup.']], en: [['t', 'A {explosion_en} explosion on the {tf_en} candle: the price moved hard, all at once.']] },
      { fr: [['t', 'Une {explosion} : la bougie {tf} a bougé fort. On ne court pas après, on lit la clôture {tfc}.']], en: [['t', 'A {explosion_en} move: the {tf_en} candle moved hard. We don’t chase; we read the close {tfc_en}.']] }
    ]
  };
  // Lecture du verdict par sorte de fil et par côté de clôture : [lecture FR, suite FR, lecture EN, suite EN].
  // haut = clôture au-dessus du niveau de départ ; bas = dessous ; sur = pile dessus. Chaque sens haussier ou baissier est dit en toutes lettres.
  const NARR_RES = {
    flip_vert: {
      haut: ['le sens long tient : la clôture reste au-dessus du niveau de départ.', 'On garde le long à surveiller, sans courir après le prix.', 'the long side holds: the close stays above the starting level.', 'We keep the long to watch, without chasing the price.'],
      bas: ['le sens long ne tient pas : la clôture repasse sous le niveau de départ.', 'Le short reprend la main pour l’instant : on attend la clôture suivante.', 'the long side does not hold: the close drops back below the starting level.', 'The short side takes over for now: we wait for the next close.'],
      sur: ['rien ne tranche : la clôture est pile sur le niveau de départ.', 'Ni long ni short tant que la clôture suivante ne parle pas.', 'nothing is decided: the close sits right on the starting level.', 'Neither long nor short until the next close speaks.']
    },
    flip_rouge: {
      haut: ['le sens short ne tient pas : la clôture repasse au-dessus du niveau de départ.', 'Le long reprend la main pour l’instant : on attend la clôture suivante.', 'the short side does not hold: the close climbs back above the starting level.', 'The long side takes over for now: we wait for the next close.'],
      bas: ['le sens short tient : la clôture reste sous le niveau de départ.', 'On garde le short à surveiller, sans courir après le prix.', 'the short side holds: the close stays below the starting level.', 'We keep the short to watch, without chasing the price.'],
      sur: ['rien ne tranche : la clôture est pile sur le niveau de départ.', 'Ni long ni short tant que la clôture suivante ne parle pas.', 'nothing is decided: the close sits right on the starting level.', 'Neither long nor short until the next close speaks.']
    },
    pulsion_haut: {
      haut: ['la pulsion tient : la clôture reste au-dessus de l’ouverture, le sens penche vers le long.', 'On garde le long à surveiller, sans le confirmer avant la clôture suivante.', 'the push holds: the close stays above the open, the bias leans towards the long side.', 'We keep the long to watch, without confirming it before the next close.'],
      bas: ['la pulsion est rendue : la clôture repasse sous l’ouverture, le sens penche vers le short.', 'On ne suit pas l’envolée : le short devient le sens à surveiller.', 'the push is given back: the close drops below the open, the bias leans towards the short side.', 'We do not follow the surge: the short becomes the side to watch.'],
      sur: ['la pulsion s’arrête pile sur l’ouverture.', 'Ni long ni short pour l’instant.', 'the push stops right on the open.', 'Neither long nor short for now.']
    },
    pulsion_bas: {
      haut: ['la chute est rendue : la clôture repasse au-dessus de l’ouverture, le sens penche vers le long.', 'On ne suit pas la chute : le long devient le sens à surveiller.', 'the drop is given back: the close climbs above the open, the bias leans towards the long side.', 'We do not follow the drop: the long becomes the side to watch.'],
      bas: ['la chute tient : la clôture reste sous l’ouverture, le sens penche vers le short.', 'On garde le short à surveiller, sans le confirmer avant la clôture suivante.', 'the drop holds: the close stays below the open, the bias leans towards the short side.', 'We keep the short to watch, without confirming it before the next close.'],
      sur: ['la chute s’arrête pile sur l’ouverture.', 'Ni long ni short pour l’instant.', 'the drop stops right on the open.', 'Neither long nor short for now.']
    },
    manip_haut: {
      haut: ['la cassure tient : la clôture passe au-dessus du haut de la mèche, le sens penche vers le long.', 'On attend encore une clôture au-dessus pour y croire.', 'the breakout holds: the close moves above the top of the wick, the bias leans towards the long side.', 'We still wait for one more close above before believing it.'],
      bas: ['le rejet tient : la clôture reste sous le haut de la mèche, le sens penche vers le short.', 'Le piège a joué : on garde le short à surveiller.', 'the rejection holds: the close stays below the top of the wick, the bias leans towards the short side.', 'The trap worked: we keep the short to watch.'],
      sur: ['la clôture est pile sur le haut de la mèche.', 'Ni long ni short tant que la prochaine clôture ne tranche pas.', 'the close sits right on the top of the wick.', 'Neither long nor short until the next close decides.']
    },
    manip_bas: {
      haut: ['le bas tient : la clôture reste au-dessus du bas de la mèche, le sens penche vers le long.', 'Le balayage a joué : on garde le long à surveiller.', 'the low holds: the close stays above the bottom of the wick, the bias leans towards the long side.', 'The sweep worked: we keep the long to watch.'],
      bas: ['le bas cède : la clôture passe sous le bas de la mèche, le sens penche vers le short.', 'On attend encore une clôture sous le bas pour le confirmer.', 'the low gives way: the close drops below the bottom of the wick, the bias leans towards the short side.', 'We still wait for one more close below the low to confirm it.'],
      sur: ['la clôture est pile sur le bas de la mèche.', 'Ni long ni short tant que la prochaine clôture ne tranche pas.', 'the close sits right on the bottom of the wick.', 'Neither long nor short until the next close decides.']
    },
    prep: {
      haut: ['le prix clôture au-dessus du niveau surveillé, le sens penche vers le long.', 'Le plan n’est pas encore déclenché : on surveille la prochaine clôture.', 'price closes above the watched level, the bias leans towards the long side.', 'The plan is not triggered yet: we watch the next close.'],
      bas: ['le prix clôture sous le niveau surveillé, le sens penche vers le short.', 'Le plan n’est pas encore déclenché : on surveille la prochaine clôture.', 'price closes below the watched level, the bias leans towards the short side.', 'The plan is not triggered yet: we watch the next close.'],
      sur: ['le prix reste pile sur le niveau surveillé.', 'Ni long ni short pour l’instant : le plan attend.', 'price stays right on the watched level.', 'Neither long nor short for now: the plan waits.']
    },
    entree: {
      haut: ['la bougie clôture au-dessus du niveau du déclenchement, le sens penche vers le long.', 'On lit toujours le plan complet avant toute réaction.', 'the candle closes above the trigger level, the bias leans towards the long side.', 'We still read the full plan before any reaction.'],
      bas: ['la bougie clôture sous le niveau du déclenchement, le sens penche vers le short.', 'On lit toujours le plan complet avant toute réaction.', 'the candle closes below the trigger level, the bias leans towards the short side.', 'We still read the full plan before any reaction.'],
      sur: ['la bougie clôture pile sur le niveau du déclenchement.', 'Ni long ni short tant que la clôture suivante ne parle pas.', 'the candle closes right on the trigger level.', 'Neither long nor short until the next close speaks.']
    },
    news: {
      haut: ['le marché encaisse la news : la clôture reste au-dessus du niveau de départ, le sens penche vers le long.', 'On garde le long à surveiller, sans courir après le prix.', 'the market takes the news well: the close stays above the starting level, the bias leans towards the long side.', 'We keep the long to watch, without chasing the price.'],
      bas: ['le marché ne tient pas la news : la clôture passe sous le niveau de départ, le sens penche vers le short.', 'On garde le short à surveiller, sans courir après le prix.', 'the market does not hold the news: the close drops below the starting level, the bias leans towards the short side.', 'We keep the short to watch, without chasing the price.'],
      sur: ['la news ne se voit pas encore : la clôture est pile sur le niveau de départ.', 'Ni long ni short pour l’instant.', 'the news does not show yet: the close sits right on the starting level.', 'Neither long nor short for now.']
    },
    pause: {
      haut: ['la pause se résout vers le long : la clôture reste au-dessus du niveau de départ.', 'On garde le long à surveiller tant que les grosses unités ne basculent pas.', 'the pause resolves towards the long side: the close stays above the starting level.', 'We keep the long to watch while the large timeframes do not flip.'],
      bas: ['la pause se résout vers le short : la clôture passe sous le niveau de départ.', 'On garde le short à surveiller tant que les grosses unités ne basculent pas.', 'the pause resolves towards the short side: the close drops below the starting level.', 'We keep the short to watch while the large timeframes do not flip.'],
      sur: ['la pause n’est pas résolue : ni long ni short, la clôture est pile sur le niveau de départ.', 'Ni long ni short tant que la clôture suivante ne parle pas.', 'the pause is not resolved: neither long nor short, the close sits right on the starting level.', 'Neither long nor short until the next close speaks.']
    },
    compression: {
      haut: ['la compression se résout vers le long : la clôture reste au-dessus du niveau de départ.', 'On garde le long à surveiller, sans courir après le prix.', 'the squeeze resolves towards the long side: the close stays above the starting level.', 'We keep the long to watch, without chasing the price.'],
      bas: ['la compression se résout vers le short : la clôture passe sous le niveau de départ.', 'On garde le short à surveiller, sans courir après le prix.', 'the squeeze resolves towards the short side: the close drops below the starting level.', 'We keep the short to watch, without chasing the price.'],
      sur: ['la compression ne tranche pas : la clôture est pile sur le niveau de départ.', 'Ni long ni short tant que la clôture suivante ne parle pas.', 'the squeeze does not decide: the close sits right on the starting level.', 'Neither long nor short until the next close speaks.']
    }
  };
  // ───── choix, rendu et débat (v12.2.45) ─────
  // ───── verdict de Leïla (v12.2.45) ─────
  // Leïla dit le sens : une direction (LONG, SHORT, ou ni l’un ni l’autre) suivie d’une raison.
  // La raison ne redit jamais le niveau que Thomas vient d’annoncer. Une consigne (veille) ou la suite du fil (NARR_RES) peut s’ajouter.
  const NARR_VERDICT_OUV = {
    haut: {
      fr: ['Le sens penche vers le long', 'Le sens se place vers le long', 'Le sens est vers le long', 'Le long prend la main', 'Le sens reste vers le long', 'Le sens bascule vers le long', 'Le long reprend le dessus', 'Le sens se range du côté du long'],
      en: ['The bias leans towards the long side', 'The direction sits towards the long side', 'The direction is towards the long side', 'The long side takes the lead', 'The direction stays towards the long side', 'The direction turns towards the long side', 'The long side takes the top spot', 'The direction sides with the long']
    },
    bas: {
      fr: ['Le sens penche vers le short', 'Le sens se place vers le short', 'Le sens est vers le short', 'Le short prend la main', 'Le sens reste vers le short', 'Le sens bascule vers le short', 'Le short reprend le dessus', 'Le sens se range du côté du short'],
      en: ['The bias leans towards the short side', 'The direction sits towards the short side', 'The direction is towards the short side', 'The short side takes the lead', 'The direction stays towards the short side', 'The direction turns towards the short side', 'The short side takes the top spot', 'The direction sides with the short']
    },
    sur: {
      fr: ['Ni long ni short', 'Ni le long ni le short', 'Pas de long ni de short net'],
      en: ['Neither long nor short', 'Neither the long nor the short', 'No clear long or short']
    }
  };
  // Raison de la direction : ce qui se passe sur la bougie, sans redire le niveau de départ.
  const NARR_VERDICT_RAISON = {
    haut: {
      fr: ['les acheteurs gardent la main', 'le prix ne rend pas le terrain', 'la hausse tient sur la bougie', 'le haut de la bougie est tenu', 'le prix garde le dessus'],
      en: ['buyers keep the upper hand', 'price does not give back the ground', 'the rise holds on the candle', 'the top of the candle is held', 'price keeps the upper hand']
    },
    bas: {
      fr: ['les vendeurs gardent la main', 'le prix ne remonte pas du terrain', 'la baisse tient sur la bougie', 'le bas de la bougie n’est pas repris', 'le prix reste sous la pression'],
      en: ['sellers keep the upper hand', 'price does not win back the ground', 'the drop holds on the candle', 'the bottom of the candle is not reclaimed', 'price stays under pressure']
    },
    sur: {
      fr: ['rien ne tranche entre les deux camps', 'le prix n’a pas tranché', 'aucun camp ne prend la main'],
      en: ['nothing separates the two sides', 'price has not decided', 'neither side takes the lead']
    }
  };
  // Consigne facultative de Leïla, par côté : elle n’est ajoutée que si elle n’a pas été dite depuis 30 min.
  const NARR_VEILLE = {
    haut: {
      fr: ['On garde le long à surveiller, sans courir après le prix.', 'On attend la clôture suivante pour confirmer le long.', 'Le long reste à surveiller tant que la clôture ne bascule pas.', 'On ne court pas après le prix : la prochaine clôture tranche.', 'Le long doit tenir à la prochaine clôture pour être confirmé.', 'On reste attentifs au long, sans le suivre à l’aveugle.'],
      en: ['We keep the long to watch, without chasing the price.', 'We wait for the next close to confirm the long.', 'The long stays on watch as long as the close does not flip.', 'We do not chase the price: the next close decides.', 'The long has to hold at the next close to be confirmed.', 'We stay alert on the long, without following it blindly.']
    },
    bas: {
      fr: ['On garde le short à surveiller, sans courir après le prix.', 'On attend la clôture suivante pour confirmer le short.', 'Le short reste à surveiller tant que la clôture ne bascule pas.', 'On ne court pas après le prix : la prochaine clôture tranche.', 'Le short doit tenir à la prochaine clôture pour être confirmé.', 'On reste attentifs au short, sans le suivre à l’aveugle.'],
      en: ['We keep the short to watch, without chasing the price.', 'We wait for the next close to confirm the short.', 'The short stays on watch as long as the close does not flip.', 'We do not chase the price: the next close decides.', 'The short has to hold at the next close to be confirmed.', 'We stay alert on the short, without following it blindly.']
    },
    sur: {
      fr: ['Ni long ni short tant que la clôture suivante ne parle pas.', 'On attend la prochaine clôture avant de choisir entre le long et le short.', 'On ne choisit ni le long ni le short pour l’instant.', 'Le long et le short restent ouverts tant que la clôture ne tranche pas.'],
      en: ['Neither long nor short until the next close speaks.', 'We wait for the next close before choosing between the long and the short.', 'We pick neither the long nor the short for now.', 'The long and the short stay open until the close decides.']
    }
  };
  // Toutes les réponses possibles de Leïla pour un côté et un fil : une direction, seule ou suivie d’une consigne (veille ou suite du fil).
  // Les gardes (chiffre, prix, ordre, lien) sont vérifiées ici. Chaque direction contient LONG ou SHORT.
  function narrLeila(kind, cote) {
    const ouv = NARR_VERDICT_OUV[cote], rai = NARR_VERDICT_RAISON[cote], vei = NARR_VEILLE[cote];
    if (!ouv || !rai || !vei) return [];
    const suite = NARR_RES[kind] && NARR_RES[kind][cote];
    const dirs = [];
    ouv.fr.forEach((o, a) => rai.fr.forEach((r, b) => dirs.push({ fr: o + ' : ' + r + '.', en: ouv.en[a] + ': ' + rai.en[b] + '.' })));
    const consignes = vei.fr.map((f, i) => ({ fr: f, en: vei.en[i] }));
    if (suite) consignes.push({ fr: suite[1], en: suite[3] });
    const candidats = [];
    dirs.forEach(d => {
      candidats.push({ fr: [['l', d.fr]], en: [['l', d.en]] });
      consignes.forEach(c => candidats.push({ fr: [['l', d.fr + ' ' + c.fr]], en: [['l', d.en + ' ' + c.en]] }));
    });
    // Un verdict ne contient jamais une attente de clôture : la clôture a déjà parlé (v12.2.45).
    return candidats.filter(c => [c.fr[0][1], c.en[0][1]].every(t => !NARR_GARDE.test(t) && !NON_MARCHE.test(t) && !NARR_ATTENTE.test(t)));
  }
  // Verdict de Leïla : jamais de silence (obligatoire).
  function narrVerdictLeila(d) { return narrChoisirParmi(narrLeila(d.kind, d.cote), true); }

  // Aucune phrase brute : chaque réplique vient d'une variante de la banque, remplie avec le contexte réel.
  // Une même phrase n'est pas redite avant 30 min. Un verdict ne se tait jamais : à défaut de variante neuve, on prend la moins récente.
  const NARR_GROUPES = {};
  [NARR_BANQUE, NARR_DEBAT, NARR_DEBAT2, NARR_DEBAT_PLUS, NARR_RESULTAT].forEach(source => {
    Object.keys(source).forEach(cle => { NARR_GROUPES[cle] = (NARR_GROUPES[cle] || []).concat(source[cle]); });
  });
  // Remplace chaque {clé} par sa valeur réelle. Une clé absente annule la réplique : on se tait plutôt que de dire un trou.
  function narrRemplir(texte, ctx) {
    let manque = false;
    const sortie = String(texte || '').replace(/\{([A-Za-z_]+)\}/g, (tout, cle) => {
      const valeur = ctx[cle];
      if (valeur === undefined || valeur === null || valeur === '') { manque = true; return tout; }
      return String(valeur);
    });
    return manque ? null : sortie;
  }
  // Rend une variante en FR et en EN. Une garde (chiffre, prix, ordre, risque, lien) ou une clé absente annule la variante.
  function narrRendre(v, ctx) {
    const rendre = lignes => {
      const sortie = [];
      for (const [sp, texte] of lignes) {
        const r = narrRemplir(texte, ctx);
        if (!r || NARR_GARDE.test(r) || NON_MARCHE.test(r)) return null;
        sortie.push([sp, r]);
      }
      return sortie;
    };
    const fr = rendre(v.fr), en = rendre(v.en);
    return fr && en && fr.length && en.length ? { fr, en } : null;
  }
  // Une phrase se découpe au point, au point d’interrogation ou d’exclamation : c’est l’unité de déduplication (FR et EN).
  function narrPhrases(texte) {
    return (String(texte || '').match(/[^.!?]+[.!?]*/g) || []).map(s => s.trim().toLowerCase()).filter(Boolean);
  }
  // Toutes les phrases d’une variante, en FR et en EN.
  function narrClesVariante(v) {
    const cles = [];
    v.fr.forEach(l => narrPhrases(l[1]).forEach(p => cles.push(p)));
    v.en.forEach(l => narrPhrases(l[1]).forEach(p => cles.push(p)));
    return cles;
  }
  // Phrases en file ou en cours de lecture : leur heure de lecture n’est pas encore connue, donc elles ne reviennent pas.
  function narrPhrasesEnAttente() {
    const enAttente = new Set();
    VOIX_FILE.forEach(it => (it.cles || []).forEach(k => enAttente.add(k)));
    if (voixSegCourant) (voixSegCourant.cles || []).forEach(k => enAttente.add(k));
    return enAttente;
  }
  // Une phrase est marquée « entendue » à l’heure où elle commence à être lue, et non à l’heure où elle est choisie (v12.2.45).
  function narrMarquerEntendue(seg) { (seg.cles || []).forEach(k => narrVues.set(k, Date.now())); }
  // Choisit une variante parmi les rendues. Une variante n’est neuve que si aucune de ses phrases n’est en file, ni dans le lot en cours,
  // ni entendue depuis moins de 30 min (heure de lecture).
  // obligatoire = verdict, news, entrée, préparation : si rien n’est neuf, on prend la variante la moins récemment entendue (jamais de silence).
  function narrChoisirParmi(rendues, obligatoire) {
    const maintenant = Date.now();
    if (!rendues.length) return null;
    const enAttente = narrPhrasesEnAttente();
    const occupee = k => enAttente.has(k) || narrLot.has(k);
    const derniere = r => Math.max(0, ...narrClesVariante(r).map(k => (occupee(k) ? Infinity : narrVues.get(k) || 0)));
    const neuves = rendues.filter(r => narrClesVariante(r).every(k => !occupee(k) && (!narrVues.has(k) || maintenant - narrVues.get(k) >= NARR_REPOS_MS)));
    let choix = null;
    if (neuves.length) choix = neuves[Math.floor(Math.random() * neuves.length)];
    else if (obligatoire) choix = rendues.reduce((a, b) => (derniere(b) < derniere(a) ? b : a));
    if (!choix) return null;
    choix.cles = narrClesVariante(choix);
    choix.cles.forEach(k => narrLot.add(k));
    return choix;
  }
  // Choisit une variante de la banque, rendue avec le contexte réel.
  function narrChoisir(groupe, ctx, obligatoire) {
    return narrChoisirParmi((NARR_GROUPES[groupe] || []).map(v => narrRendre(v, ctx)).filter(Boolean), obligatoire);
  }
  // Hiérarchie stricte : le fond et le micro doivent chacun obtenir au moins 3 confirmations sur 4.
  // Une seule bougie opposée ne devient jamais un retournement ni même un retracement confirmé.
  function narrConsensusGroupe(groupe) {
    if (!Array.isArray(groupe) || groupe.length !== 4) return 'indecis';
    const haut = groupe.filter(u => u && u.sens === 'haut').length;
    const bas = groupe.filter(u => u && u.sens === 'bas').length;
    return haut >= 3 ? 'haut' : bas >= 3 ? 'bas' : 'indecis';
  }
  function narrTendanceStructure(d) {
    const unites = lireTableau();
    // Le tableau doit être complet : pas de décalage d'indices si TradingView ne livre qu'une partie des colonnes.
    if (!Array.isArray(unites) || unites.length !== 11) return null;
    const fond = narrConsensusGroupe(unites.slice(-4));
    const micro = narrConsensusGroupe(unites.slice(0, 4));
    if (fond === 'indecis') return null;
    const verte = d.dernier ? d.dernier.verte : d.verte;
    if (verte === undefined || verte === null) return {
      etat: 'tendance',
      biais_fond: fond === 'haut' ? 'haussier' : 'baissier',
      mouvement_local: 'indecis',
      sens_fond: fond,
      sens_local: 'indecis',
      sens_micro: micro
    };
    const local = verte ? 'haut' : 'bas';
    const oppose = local !== fond;
    const microOppose = micro !== 'indecis' && micro !== fond;
    const etat = !oppose ? 'tendance'
      : microOppose ? (fond === 'haut' ? 'retracement' : 'rebond')
      : 'contre_tendance';
    return {
      etat,
      biais_fond: fond === 'haut' ? 'haussier' : 'baissier',
      mouvement_local: local === 'haut' ? 'haussier' : 'baissier',
      sens_fond: fond,
      sens_local: local,
      sens_micro: micro
    };
  }
  function narrDialogueStructure(ctx, phase) {
    const s = ctx.structure;
    if (!s || !['retracement', 'rebond', 'contre_tendance'].includes(s.etat)) return null;
    let variantes;
    if (s.etat === 'retracement') {
      variantes = [
        { fr: [['t', 'Le prix baisse contre le LONG de fond ; les grandes unités restent haussières.'], ['l', 'Retracement baissier vers SHORT : le biais LONG reste valide, pas de retournement confirmé.']], en: [['t', 'Price pulls back against the higher-timeframe LONG; larger timeframes stay bullish.'], ['l', 'Bearish retracement toward SHORT: the higher-timeframe LONG remains valid, no reversal confirmed.']] },
        { fr: [['t', 'Les petites unités corrigent à la baisse contre le LONG des grandes unités.'], ['l', 'C’est un retracement baissier, pas un signal SHORT tant que le LONG de fond tient.']], en: [['t', 'Smaller timeframes are correcting lower against the higher-timeframe LONG.'], ['l', 'This is a bearish retracement, not a SHORT signal while the higher-timeframe LONG holds.']] },
        { fr: [['t', 'Le mouvement local recule, mais le biais supérieur reste LONG et haussier.'], ['l', 'On parle de retracement vers SHORT ; le retournement baissier n’est pas confirmé.']], en: [['t', 'The local move is pulling back, but the higher-timeframe bias remains bullish LONG.'], ['l', 'This is a pullback toward SHORT; a bearish reversal is not confirmed.']] },
        { fr: [['t', 'La baisse locale corrige le mouvement haussier LONG des grandes unités.'], ['l', 'Retracement baissier uniquement : pas de bascule SHORT confirmée contre le LONG.']], en: [['t', 'The local decline is correcting the higher-timeframe bullish LONG move.'], ['l', 'Bearish retracement only: no confirmed SHORT reversal against the LONG bias.']] }
      ];
    } else if (s.etat === 'rebond') {
      variantes = [
        { fr: [['t', 'Le prix remonte contre le SHORT de fond ; les grandes unités restent baissières.'], ['l', 'Rebond haussier vers LONG : le biais SHORT tient, pas de retournement confirmé.']], en: [['t', 'Price bounces against the higher-timeframe SHORT; larger timeframes stay bearish.'], ['l', 'Bullish bounce toward LONG: the higher-timeframe SHORT remains valid, no reversal confirmed.']] },
        { fr: [['t', 'Les petites unités rebondissent contre le SHORT des grandes unités.'], ['l', 'C’est un rebond haussier, pas un signal LONG tant que le SHORT de fond tient.']], en: [['t', 'Smaller timeframes are bouncing against the higher-timeframe SHORT.'], ['l', 'This is a bullish bounce, not a LONG signal while the higher-timeframe SHORT holds.']] },
        { fr: [['t', 'Le mouvement local remonte, mais le biais supérieur reste SHORT et baissier.'], ['l', 'On parle de rebond vers LONG ; le retournement haussier n’est pas confirmé.']], en: [['t', 'The local move is bouncing, but the higher-timeframe bias remains bearish SHORT.'], ['l', 'This is a bounce toward LONG; a bullish reversal is not confirmed.']] },
        { fr: [['t', 'La hausse locale corrige le mouvement baissier SHORT des grandes unités.'], ['l', 'Rebond haussier uniquement : pas de bascule LONG confirmée contre le SHORT.']], en: [['t', 'The local rise is correcting the higher-timeframe bearish SHORT move.'], ['l', 'Bullish bounce only: no confirmed LONG reversal against the SHORT bias.']] }
      ];
    } else {
      const fondHaussier = s.sens_fond === 'haut';
      variantes = fondHaussier ? [
        { fr: [['t', 'La bougie rouge va contre le LONG de fond ; elle ne confirme pas un SHORT.'], ['l', 'Les grandes unités restent haussières : le LONG tient, aucun retournement confirmé.']], en: [['t', 'The red candle moves against the higher-timeframe LONG; it does not confirm SHORT.'], ['l', 'Larger timeframes remain bullish: LONG still holds, no reversal is confirmed.']] },
        { fr: [['t', 'Une baisse locale freine le LONG, sans invalider le biais haussier supérieur.'], ['l', 'Le SHORT reste non confirmé : le LONG de fond garde la priorité.']], en: [['t', 'A local drop slows the LONG, without invalidating the higher-timeframe bullish bias.'], ['l', 'SHORT remains unconfirmed: the higher-timeframe LONG bias still leads.']] },
        { fr: [['t', 'Le mouvement local est rouge contre le LONG des unités supérieures.'], ['l', 'Une bougie contraire ne suffit pas à confirmer un retournement SHORT.']], en: [['t', 'The local candle is red against the higher-timeframe LONG.'], ['l', 'One opposing candle is not enough to confirm a SHORT reversal.']] },
        { fr: [['t', 'Le prix recule ponctuellement contre le LONG des grandes unités.'], ['l', 'On surveille ce repli ; seul un vrai basculement peut invalider le LONG.']], en: [['t', 'Price briefly pulls back against the higher-timeframe LONG.'], ['l', 'We monitor the pullback; only a genuine shift can invalidate LONG.']] }
      ] : [
        { fr: [['t', 'La bougie verte va contre le SHORT de fond ; elle ne confirme pas un LONG.'], ['l', 'Les grandes unités restent baissières : le SHORT tient, aucun retournement confirmé.']], en: [['t', 'The green candle moves against the higher-timeframe SHORT; it does not confirm LONG.'], ['l', 'Larger timeframes remain bearish: SHORT still holds, no reversal is confirmed.']] },
        { fr: [['t', 'Un rebond local freine le SHORT, sans invalider le biais baissier supérieur.'], ['l', 'Le LONG reste non confirmé : le SHORT de fond garde la priorité.']], en: [['t', 'A local bounce slows the SHORT, without invalidating the higher-timeframe bearish bias.'], ['l', 'LONG remains unconfirmed: the higher-timeframe SHORT bias still leads.']] },
        { fr: [['t', 'Le mouvement local est vert contre le SHORT des unités supérieures.'], ['l', 'Une bougie contraire ne suffit pas à confirmer un retournement LONG.']], en: [['t', 'The local candle is green against the higher-timeframe SHORT.'], ['l', 'One opposing candle is not enough to confirm a LONG reversal.']] },
        { fr: [['t', 'Le prix remonte ponctuellement contre le SHORT des grandes unités.'], ['l', 'On surveille ce rebond ; seul un vrai basculement peut invalider le SHORT.']], en: [['t', 'Price briefly bounces against the higher-timeframe SHORT.'], ['l', 'We monitor the bounce; only a genuine shift can invalidate SHORT.']] }
      ];
    }
    const rendues = variantes.map(v => ({
      fr: v.fr.slice(0, phase === 'nuance' ? 1 : 2),
      en: v.en.slice(0, phase === 'nuance' ? 1 : 2)
    }));
    return narrChoisirParmi(rendues, false);
  }
  function narrDialogueNews(d, ctx) {
    if (!d.impact || !d.directions || !Array.isArray(d.markets) || !d.markets.length) return null;
    const impactFr = { HIGH: 'élevé', MEDIUM: 'modéré', LOW: 'faible' }[d.impact];
    const impactEn = { HIGH: 'high', MEDIUM: 'moderate', LOW: 'low' }[d.impact];
    const sensFr = { BULLISH: 'haussier', BEARISH: 'baissier', MIXED: 'mixte', NEUTRAL: 'neutre' };
    const sensEn = { BULLISH: 'bullish', BEARISH: 'bearish', MIXED: 'mixed', NEUTRAL: 'neutral' };
    const libelles = { BTC: 'BTC', GOLD: 'Gold' };
    const valides = d.markets.every(m => libelles[m] && sensFr[d.directions[m]])
      && Object.keys(d.directions).length === d.markets.length;
    if (!valides) return null;
    const marchesFr = d.markets.map(m => libelles[m]).join(' et ');
    const marchesEn = d.markets.map(m => libelles[m]).join(' and ');
    const biaisFr = d.markets.map(m => libelles[m] + ' ' + sensFr[d.directions[m]]).join(', ');
    const biaisEn = d.markets.map(m => libelles[m] + ' ' + sensEn[d.directions[m]]).join(', ');
    return {
      fr: [
        ['t', 'News : ' + d.titre + '. Impact ' + impactFr + ' sur ' + marchesFr + '.'],
        ['l', 'Biais estimé : ' + biaisFr + '. C’est une estimation, pas une certitude.'],
        ['t', 'La réaction réelle des prix doit confirmer ou invalider ce biais.']
      ],
      en: [
        ['t', 'Breaking news: ' + d.titre_en + '. Estimated ' + impactEn + ' impact on ' + marchesEn + '.'],
        ['l', 'Estimated bias: ' + biaisEn + '. This is an estimate, not a certainty.'],
        ['t', 'Actual price action must confirm or invalidate this bias.']
      ]
    };
  }
  // Contexte réel d'une intention : bougie, couleur, sens, tableau, plan du bot, news, délai avant la clôture.
  function narrContexte(d) {
    const tf = narrTf();
    const verte = d.dernier ? d.dernier.verte : (d.verte !== undefined ? d.verte : true);
    const structure = narrTendanceStructure(d);
    const s = narrSens(structure ? structure.sens_fond === 'haut' : verte);
    const ctx = {
      tf: tf.mots, tf_en: tf.mots_en,
      tfc: tf.tfc, tfc_en: tf.tfc_en,
      couleur: verte ? 'verte' : 'rouge', couleur_en: verte ? 'green' : 'red',
      couleur_pl: verte ? 'vertes' : 'rouges', couleur_pl_en: verte ? 'green' : 'red',
      sens: s.sens, sens_en: s.sens_en, vers: s.vers, vers_en: s.vers_en,
      structure
    };
    if (d.tEn) { const t = narrTemps(d.tEn, tf.secondes); ctx.temps = t[0]; ctx.temps_en = t[1]; }
    if (d.titre) { ctx.titre = d.titre; ctx.titre_en = d.titre_en || d.titre; }
    if (d.petit && d.gros) {
      const p = narrSens(d.petit === 'haut'), g = narrSens(d.gros === 'haut');
      ctx.vers_petit = p.vers; ctx.vers_petit_en = p.vers_en;
      ctx.vers_gros = g.vers; ctx.vers_gros_en = g.vers_en;
      ctx.sens_petit = p.sens; ctx.sens_petit_en = p.sens_en; ctx.sens_gros = g.sens; ctx.sens_gros_en = g.sens_en;
    }
    if (d.explosion) { ctx.explosion = d.explosion === 'haut' ? 'haussière' : 'baissière'; ctx.explosion_en = d.explosion === 'haut' ? 'bullish' : 'bearish'; }
    if (d.meche) { ctx.cote_meche = d.meche === 'haut' ? 'haut' : 'bas'; ctx.cote_meche_en = d.meche === 'haut' ? 'top' : 'bottom'; }
    if (d.cote) {
      const c = (NARR_REPERE_MECHE[d.repere] || NARR_COTE)[d.cote], lecture = NARR_RES[d.kind] && NARR_RES[d.kind][d.cote];
      ctx.cote = c.fr; ctx.cote_en = c.en;
      if (lecture) {
        ctx.lecture = lecture[0]; ctx.suite = lecture[1]; ctx.lecture_en = lecture[2]; ctx.suite_en = lecture[3];
        ctx.Lecture = narrCap(lecture[0]); ctx.Lecture_en = narrCap(lecture[2]);
      }
    }
    return ctx;
  }
  // Groupes d'un débat selon ce qui s'est passé sur la bougie fermée.
  function narrGroupesDebat(d) {
    if (d.sujet === 'flip') return ['desc_flip', 'nuance_flip'];
    if (d.sujet === 'meche') return ['desc_meche', 'nuance_meche_' + (d.meche === 'haut' ? 'haute' : 'basse') + '_' + (d.verte ? 'verte' : 'rouge')];
    if (d.sujet === 'grande') return ['desc_grande', d.tresGrande ? 'desaccord' : 'nuance_grande'];
    if (d.sujet === 'serie') return ['desc_serie', 'nuance_serie'];
    return ['desc_calme', 'nuance_calme'];
  }
  // Un débat se sert en deux blocs : la description d'abord, puis la nuance une fois la description lue (fabriquée à son heure, latence de file).
  // Si la description n'a plus de variante neuve, on se tait (jamais de répétition).
  function narrDebat(d, ctx, phase) {
    const fr = [], en = [];
    const groupes = narrGroupesDebat(d);
    const rangs = phase === 'nuance' ? [1] : [0];
    for (const i of rangs) {
      const v = narrChoisir(groupes[i], ctx, false);
      if (!v) { if (i === 0) return null; continue; }
      fr.push(...v.fr); en.push(...v.en);
    }
    return fr.length ? { fr, en } : null;
  }
  // Verdict : Thomas annonce la clôture, Leïla dit le sens (LONG, SHORT, ou ni l'un ni l'autre). Ne se tait jamais.
  function narrResultat(d, ctx) {
    const l = narrVerdictLeila(d);
    const t = l ? narrChoisir('res_t', ctx, true) : null;
    if (!t || !l) return null;
    const ex = d.explosion ? narrChoisir('res_explosion', ctx, false) : null;
    const fr = t.fr.concat(ex ? ex.fr : [], l.fr);
    const en = t.en.concat(ex ? ex.en : [], l.en);
    return { fr, en };
  }
  // Dialogue d'une intention : { fr, en } listes de [locuteur, texte]. null = rien de valable à dire.
  function narrDialogue(it) {
    const d = it.donnees;
    const ctx = narrContexte(d);
    if (it.type === 'news') {
      const news = narrDialogueNews(d, ctx);
      if (news) return news;
    }
    if (ctx.structure && ['retracement', 'rebond', 'contre_tendance'].includes(ctx.structure.etat)
        && ['debat', 'resultat', 'pulsion_haut', 'pulsion_bas', 'regime_monte', 'regime_descend'].includes(it.type)) {
      return narrDialogueStructure(ctx, it.phase);
    }
    if (it.type === 'debat') return narrDebat(d, ctx, it.phase);
    if (it.type === 'resultat') return narrResultat(d, ctx);
    const obligatoire = it.type === 'news' || it.type === 'entree' || it.type === 'prep';
    const v = narrChoisir(it.type, ctx, obligatoire);
    return v ? { fr: v.fr, en: v.en } : null;
  }
  // ───── détection des événements (v12.2.45) ─────
  const NARR_DEBAT_MS = 3 * 60 * 1000;          // au plus un débat par famille de bougies toutes les 3 min
  const NARR_DEBAT_CALME_MS = 10 * 60 * 1000;   // une bougie calme n'est commentée qu'au plus toutes les 10 min
  const NARR_PRIO_FIL = ['news', 'manip_haut', 'manip_bas', 'flip_vert', 'flip_rouge', 'pulsion_haut', 'pulsion_bas', 'entree', 'prep', 'pause', 'compression', 'debat'];
  const narrDebatTs = {};
  // Un seul fil de même sorte par marché et par bougie : une nouvelle bougie ouvre le sien (v12.2.45).
  function narrOuvrirUnique(kind, m, r, niveau, repere) {
    if (narrFils.some(f => f.m === m && f.kind === kind && f.tEn === r.en.t)) return;
    narrOuvrir(kind, m, r, niveau, repere);
  }
  // Une attente de clôture lue à voix haute (FR) ouvre son fil sur la bougie où elle a été écrite (tEn), pas sur celle de la lecture (v12.2.45).
  // Si cette bougie a déjà clôturé au moment de la lecture, son verdict est dû tout de suite.
  function narrAttenteLue(seg) {
    if (!seg || !seg.narratif || seg.en || !NARR_ATTENTE.test(seg.texte || '')) return;
    const m = codeMarche();
    if (!m || seg.marche !== m) return;
    const r = narrMarche();
    if (!r) return;
    const visee = seg.tEn === undefined ? r.en.t : seg.tEn;
    if (visee === r.en.t) { narrOuvrirUnique('debat', m, r, r.en.o, 'depart'); return; }
    const close = r.ferme.find(b => b.t === visee);
    if (!close) return;
    narrOuvrir('debat', m, { en: close }, close.o, 'depart');
    narrResoudre(m, close);
  }
  // Nombre de bougies fermées d'affilée de la même couleur (la dernière).
  function narrSerie(ferme) {
    if (!ferme.length) return 0;
    const verte = ferme[ferme.length - 1].verte;
    let n = 0;
    for (let i = ferme.length - 1; i >= 0 && ferme[i].verte === verte; i--) n++;
    return n;
  }
  // Mèche de rejet : grande mèche face au corps et à l'amplitude habituelle.
  function narrManip(c, moy) {
    if (!(moy > 0)) return null;
    if (c.haut >= 2 * c.corps && c.haut >= 0.5 * moy) return { kind: 'manip_haut', niveau: c.h, repere: 'meche_haut' };
    if (c.bas >= 2 * c.corps && c.bas >= 0.5 * moy) return { kind: 'manip_bas', niveau: c.l, repere: 'meche_bas' };
    return null;
  }
  // Régime sur les 5 dernières bougies fermées : 'monte', 'descend', 'plat' ou null.
  function narrRegimeDe(ferme, moy) {
    const d = ferme.slice(-5);
    if (d.length < 5 || !(moy > 0)) return null;
    const hausses = d.filter(x => x.verte).length;
    const net = d[4].c - d[0].o;
    if (hausses >= 4 && net > 0.8 * moy) return 'monte';
    if (d.length - hausses >= 4 && net < -0.8 * moy) return 'descend';
    if (Math.abs(net) < 0.3 * moy) return 'plat';
    return null;
  }
  // Résout les fils qui attendaient cette clôture : un seul verdict par bougie (le plus prioritaire).
  function narrResoudre(m, dernier) {
    const pour = narrFils.filter(f => f.m === m && f.tEn === dernier.t);
    if (!pour.length) return;
    narrFils = narrFils.filter(f => !pour.includes(f));
    pour.sort((a, b) => NARR_PRIO_FIL.indexOf(a.kind) - NARR_PRIO_FIL.indexOf(b.kind));
    const f = pour[0];
    if (!Number.isFinite(f.niveau) || !Number.isFinite(dernier.c)) return;
    const cle = m + '|' + dernier.t;
    if (narrVerdictsBougie.has(cle)) return;   // une bougie n'a qu'un verdict, même si un fil arrive après sa clôture (v12.2.45)
    narrVerdictsBougie.add(cle);
    const cote = dernier.c > f.niveau ? 'haut' : dernier.c < f.niveau ? 'bas' : 'sur';
    const r = narrMarche();
    const explosion = r && Number.isFinite(dernier.etendue) && dernier.etendue >= 2.2 * r.moy ? (dernier.verte ? 'haut' : 'bas') : null;
    narrPousser('resultat', { m, kind: f.kind, cote, verte: dernier.verte, repere: f.repere, explosion });
  }
  // Débat sur la bougie fermée : le sujet vient de ce qui s'est passé (couleur, mèche, grande bougie, série, calme).
  function narrDebatCandle(m, r, dernier, flip) {
    const serie = narrSerie(r.ferme);
    const k = Math.max(dernier.haut, dernier.bas);
    const meche = k >= 0.3 * r.moy && k >= 1.5 * dernier.corps ? (dernier.haut >= dernier.bas ? 'haut' : 'bas') : null;
    const grande = dernier.etendue >= 1.6 * r.moy;
    const sujet = flip ? 'flip' : meche ? 'meche' : grande ? 'grande' : serie >= 3 ? 'serie' : 'calme';
    const cle = m + '|' + sujet;
    const delai = sujet === 'calme' ? NARR_DEBAT_CALME_MS : NARR_DEBAT_MS;
    const maintenant = Date.now();
    if (narrDebatTs[cle] && maintenant - narrDebatTs[cle] < delai) return;
    if (!narrCle('debat|' + m + '|' + dernier.t)) return;
    narrDebatTs[cle] = maintenant;
    narrIntentions = narrIntentions.filter(i => !(i.type === 'debat' && i.donnees.m === m));
    narrPousser('debat', { m, sujet, dernier, verte: dernier.verte, meche, flip, tresGrande: dernier.etendue >= 2.2 * r.moy });
  }
  // Détecte ce qui vient de se passer (plan du bot, bougie fermée, mèche, pulsion, tableau, régime) et ouvre les fils de verdict.
  function narrEvenements() {
    const m = codeMarche();
    if (!m) return;
    const r = narrMarche();
    if (!r) return;
    const maintenant = Date.now();
    const dernier = r.ferme[r.ferme.length - 1];
    const enc = r.en;
    // Premier passage : on mémorise l'existant sans rien annoncer (rien d'ancien n'est raconté au chargement).
    if (!narrInit[m]) {
      narrInit[m] = true;
      narrTFerme[m] = dernier.t;
      narrVerteVue[m] = dernier.verte;
      narrRegime[m] = narrRegimeDe(r.ferme, r.moy);
      if (botEtat[m]) narrEtatVu[m] = botEtat[m];
      return;
    }
    // 1. Plan du bot : une absence d'état n'est jamais une annulation.
    const etat = botEtat[m];
    if (etat) {
      const avant = narrEtatVu[m];
      narrEtatVu[m] = etat;
      if (avant !== etat) {
        if (etat === 'entree' && narrCle('entree|' + m + '|' + enc.t)) { narrPousser('entree', { m, tEn: enc.t }); narrOuvrirUnique('entree', m, r, enc.c); }
        if (etat === 'preparation' && narrCle('prep|' + m + '|' + enc.t)) { narrPousser('prep', { m, tEn: enc.t }); narrOuvrirUnique('prep', m, r, enc.c); }
        if (avant === 'entree' && etat !== 'entree' && narrCle('fin|' + m + '|' + enc.t)) narrPousser('fin_entree', { m });
        if (avant === 'preparation' && etat === 'calme' && narrCle('annul|' + m + '|' + enc.t)) narrPousser('prep_annulee', { m });
      }
    }
    // 2. Bougie fermée : verdicts, mèche de rejet, débat, régime.
    if (dernier.t !== narrTFerme[m]) {
      narrTFerme[m] = dernier.t;
      const flip = narrVerteVue[m] !== undefined && narrVerteVue[m] !== dernier.verte;
      narrVerteVue[m] = dernier.verte;
      narrResoudre(m, dernier);
      const manip = narrManip(dernier, r.moy);
      if (manip) {
        narrOuvrirUnique(manip.kind, m, r, manip.niveau, manip.repere);
        narrPousser(manip.kind, { m, verte: dernier.verte });
      }
      if (flip) narrOuvrirUnique(dernier.verte ? 'flip_vert' : 'flip_rouge', m, r, dernier.c);
      if (!manip && r.moy > 0) narrDebatCandle(m, r, dernier, flip);
      const regime = narrRegimeDe(r.ferme, r.moy);
      if (regime !== narrRegime[m]) {
        narrRegime[m] = regime;
        if (regime && maintenant - narrDernierRegime >= NARR_REGIME_MIN_MS) {
          narrDernierRegime = maintenant;
          narrPousser('regime_' + regime, { m });
        }
      }
    }
    // 3. Pulsion sur la bougie en cours : un mouvement franc, une fois par bougie et par sens.
    if (r.moy > 0) {
      const poussee = enc.c - enc.o;
      if (Math.abs(poussee) >= 0.8 * r.moy && enc.etendue >= 1.2 * r.moy) {
        const kind = poussee > 0 ? 'pulsion_haut' : 'pulsion_bas';
        if (narrCle(kind + '|' + m + '|' + enc.t)) { narrOuvrirUnique(kind, m, r, enc.o); narrPousser(kind, { m, verte: poussee > 0 }); }
      }
    }
    // 4. Tableau des unités (une lecture par minute) : pause et compression.
    if (maintenant - narrTableau >= 60000) {
      narrTableau = maintenant;
      const unites = lireTableau();
      if (unites) {
        const a = analyserTableau(unites);
        if (a.pause && !narrPauseVue[m]) { narrOuvrirUnique('pause', m, r, enc.c); narrPousser('pause', { m, petit: a.sensPetit, gros: a.sensGros }); }
        narrPauseVue[m] = !!a.pause;
        const comp = a.comp >= 3;
        if (comp && !narrCompVue[m]) { narrOuvrirUnique('compression', m, r, enc.c); narrPousser('compression', { m }); }
        narrCompVue[m] = comp;
      }
    }
    // 5. Fils sans clôture : abandonnés après leur délai.
    narrFils = narrFils.filter(f => {
      if (maintenant - f.cree <= f.max) return true;
      narrPousser('expire', { m: f.m });
      return false;
    });
  }
  // ───── moteur de parole (v12.2.45) ─────
  // Une réplique à la fois, FR puis EN, jamais coupée. Un verdict ou une news (urgence) passe après la phrase en cours, sans rien retirer : le reste du débat est lu ensuite (v12.2.45).
  // Pendant une lecture, ou dans les 4 s qui suivent la fin d'un dialogue, rien de non urgent n'est lancé.
  let narrLigneSeq = 0;   // numéro de chaque réplique mise en file : ses morceaux portent le même numéro
  // Place une urgence après la fin de la phrase en cours, puis après les urgences déjà en file. Aucune réplique n'est retirée.
  function narrPlacerUrgent(bloc) {
    let pos = 0;
    const cur = voixSegCourant;
    if (cur && cur.narratif && cur.ligne !== undefined && !narrFinPhrase(cur.texte)) {
      for (let i = 0; i < VOIX_FILE.length; i++) {
        if (VOIX_FILE[i].ligne !== cur.ligne) continue;
        pos = i + 1;
        if (narrFinPhrase(VOIX_FILE[i].texte)) break;
      }
    }
    while (pos < VOIX_FILE.length && VOIX_FILE[pos].urgence) pos++;
    VOIX_FILE.splice(pos, 0, ...bloc);
  }
  function convTick() {
    if (!vivant || !voixActive || !estProprietaireEcran() || document.visibilityState !== 'visible') return;
    try { narrEvenements(); } catch (e) {}
    const maintenant = Date.now();
    // Sans marché affiché ou sans bougies, rien n'est retiré de la file : la réaction attend. Une réaction d'un autre marché, ou trop vieille, est écartée.
    const marche = codeMarche();
    const rBougie = marche ? narrMarche() : null;   // bougie en cours au moment où la réplique est écrite (v12.2.45)
    if (!rBougie) return;
    narrIntentions = narrIntentions.filter(i => maintenant - i.ts <= NARR_INTENTION_MAX_MS && i.donnees.m === marche);
    const urgente = narrIntentions.find(narrUrgent) || null;
    if (!urgente) {
      if (!narrIntentions.length || VOIX_FILE.length || voixEnCours) return;
      if (dialogueWorkerFini && maintenant - dialogueWorkerFini < 4000) return;
      if (maintenant - narrDerniereIntention < NARR_INTERVALLE_MS) return;
    }
    const it = urgente || narrIntentions[0];
    narrIntentions.splice(narrIntentions.indexOf(it), 1);
    narrLot.clear();                       // un nouveau lot : ses phrases choisies ne sont pas encore en file (v12.2.45)
    let dialogue = null;
    try { dialogue = narrDialogue(it); } catch (e) { dialogue = null; }
    if (!dialogue || !dialogue.fr.length) return;
    const lignes = dialogue.fr.map(([sp, t]) => ({ sp, t, en: false })).concat(dialogue.en.map(([sp, t]) => ({ sp, t, en: true })));
    const morceaux = [];
    lignes.forEach(l => {
      const ligne = ++narrLigneSeq;
      const cles = narrPhrases(l.t);       // phrases de la réplique entière : une coupure en morceaux ne les casse pas (v12.2.45)
      narrDecouper(l.t).forEach(texte => morceaux.push({ texte, en: l.en, speaker: l.sp, ligne, cles }));
    });
    const bloc = morceaux.map((p, i) => ({ texte: p.texte, en: p.en, speaker: p.speaker, prio: 0, marche, ts: maintenant, source: 'coach', narratif: true, apres: null, fin: i === morceaux.length - 1, ligne: p.ligne, urgence: !!urgente, cles: p.cles, tEn: rBougie.en.t }));
    if (urgente) narrPlacerUrgent(bloc); else VOIX_FILE.push(...bloc);
    // La nuance d'un débat est fabriquée quand la description est lue : elle a alors son heure réelle, donc une latence courte (v12.2.45).
    if (!urgente && it.type === 'debat' && it.phase !== 'nuance') narrIntentions.unshift({ type: 'debat', donnees: it.donnees, phase: 'nuance', ts: maintenant });
    narrDerniereIntention = maintenant;
    voixAvancer();
  }
  // Lit les unités du tableau TradingView (ligne 0 = libellés, ligne 1 = flèche et couleur) sans aucune coordonnée pixel.
  function normaliserUnite(texte) {
    const t = String(texte || '').replace(/\s+/g, ' ').trim().toUpperCase();
    let m = t.match(/^(\d+)\s*(M|MIN)\b/); if (m) return 'm' + m[1];
    m = t.match(/^(\d+)\s*H\b/); if (m) return 'h' + m[1];
    if (/\b1?D\b|JOUR/.test(t)) return 'j';
    m = t.match(/^(\d+)/); if (m) return 'm' + m[1];
    return t.slice(0, 6);
  }
  function sensCellule(c) {
    const t = String(c.t || '');
    if (/▲|↑/.test(t)) return 'haut';
    if (/▼|↓/.test(t)) return 'bas';
    const bgc = Number(c.bgc) || 0;
    const R = bgc & 255, G = (bgc >> 8) & 255, B = (bgc >> 16) & 255;
    if (R > 200 && G > 100 && G < 190 && B < 90) return 'compression';   // orange : resserrement
    if (G > R + 40 && G > B) return 'haut';
    if (R > G + 40 && R > B) return 'bas';
    return 'neutre';
  }
  function lireTableau() {
    try {
      const mod = chart()._chartWidget.model().model();
      let cellules = [];
      for (const ds of mod.dataSources()) {
        if (!/ALIGN/.test(String(ds.title && ds.title()))) continue;
        const vu = new Set(), trouvees = [];
        (function walk(o, d, dansData) {
          if (!o || d > 8 || typeof o !== 'object' || vu.has(o)) return;
          vu.add(o);
          if (o instanceof Map) { o.forEach(v => walk(v, d + 1, dansData)); return; }
          if (dansData && typeof o.t === 'string' && typeof o.bgc === 'number' && o.tid !== undefined && o.col !== undefined) { trouvees.push(o); return; }
          for (const k of Object.keys(o)) walk(o[k], d + 1, dansData || k === '_primitivesDataById');
        })(ds.graphics()._primitivesCollection.dwgtablecells, 0, false);
        if (trouvees.length) { cellules = trouvees; break; }
      }
      const parTable = {};
      cellules.forEach(c => { (parTable[c.tid] = parTable[c.tid] || []).push(c); });
      let meilleure = null;
      Object.values(parTable).forEach(liste => { if (!meilleure || liste.length > meilleure.length) meilleure = liste; });
      if (!meilleure) return null;
      const unites = [];
      for (let col = 0; col < 11; col++) {
        const lab = meilleure.find(c => c.row === 0 && c.col === col);
        const val = meilleure.find(c => c.row === 1 && c.col === col);
        if (!lab || !val) continue;
        unites.push({ nom: normaliserUnite(lab.t), sens: sensCellule(val) });
      }
      return unites.length >= 6 ? unites : null;
    } catch (e) { return null; }
  }
  function majorite(liste) {
    const haut = liste.filter(u => u.sens === 'haut').length, bas = liste.filter(u => u.sens === 'bas').length;
    return haut > bas ? 'haut' : bas > haut ? 'bas' : 'indecis';
  }
  function analyserTableau(unites) {
    const haut = unites.filter(u => u.sens === 'haut').length;
    const bas = unites.filter(u => u.sens === 'bas').length;
    const comp = unites.filter(u => u.sens === 'compression').length;
    const dominant = haut >= bas + 3 ? 'haut' : bas >= haut + 3 ? 'bas' : 'indecis';
    const sensPetit = majorite(unites.slice(0, 4)), sensGros = majorite(unites.slice(-4));
    const pause = sensPetit !== 'indecis' && sensGros !== 'indecis' && sensPetit !== sensGros;
    return { haut, bas, comp, dominant, pause, sensPetit, sensGros };
  }
  function demarrerDialogue() {
    if (convT) return;
    convT = setInterval(convTick, 1500);
  }
  function arreterDialogue() {
    if (convT) clearInterval(convT);
    convT = null;
  }
  let astuceN = 0;
  const astuceT = setInterval(() => {
    if (occupe || file.length) return;            // jamais par-dessus une vraie info (TP, SL, news…)
    montrer(ASTUCES[astuceN++ % ASTUCES.length], true, 2);
  }, 20 * 60 * 1000);

  // ───── télécommande 15 s ─────
  let retour = null;
  // zoom lisible sur téléphone (TikTok) : grosses bougies, prix au-dessus du tableau, place pour la bande
  // petites unités (1m à 5m) : prix cadré serré autour du dernier cours pour que ENTRÉE / SL / ZONE ne se chevauchent pas
  const SPAN = {};   // désactivé : le cadrage serré cachait ENTRÉE / SL (v67 : les étiquettes gênantes sont masquées sous 15 min)
  function dernierPrix() {
    const m = document.title.match(/\d[\d\s\u00a0\u202f]*,\d+/);
    return m ? parseFloat(m[0].replace(/[\s\u00a0\u202f]/g, '').replace(',', '.')) : NaN;
  }
  // v5.2 : si Adel change le zoom / la hauteur des prix, c'est retenu (même après rechargement) et le script ne le défait plus
  let PREF = { bar: 18, off: 10, manuelPrix: false };
  try { PREF = Object.assign(PREF, JSON.parse(localStorage.getItem('alignBandePref') || '{}')); } catch (e) {}
  function sauverPref() { try { localStorage.setItem('alignBandePref', JSON.stringify(PREF)); } catch (e) {} }
  function memoriser() { try {
    const c = chart(); if (!c) return;
    const ts = c.getTimeScale(), b = ts.barSpacing(), o = ts.rightOffset();
    if (b > 1 && b < 80) PREF.bar = b;
    if (o >= 0 && o <= 80) PREF.off = o;          // un retour dans l'historique n'est pas une préférence
    PREF.manuelPrix = !c.getPanes()[0].getMainSourcePriceScale().isAutoScale();
    sauverPref();
  } catch (e) {} }
  function cadrerPrix(c) {
    const ps = c.getPanes()[0].getMainSourcePriceScale();
    const k = SPAN[c.resolution()], p = dernierPrix();
    if (k && p > 0) { const e = p * k; ps.setAutoScale(false); ps.setVisiblePriceRange({ from: p - e * 0.55, to: p + e * 0.45 }); }
    else if (!ps.isAutoScale() && !PREF.manuelPrix) ps.setAutoScale(true);
  }
  function zoom(delai) {
    setTimeout(() => { try {
      const c = chart(); if (!c) return;
      c.applyOverrides({ 'scalesProperties.scaleSeriesOnly': false, 'paneProperties.topMargin': 16, 'paneProperties.bottomMargin': 38 });   // v5.0 : SL / TP inclus dans l'échelle, place pour le tableau en bas
      const ts = c.getTimeScale(); ts.setBarSpacing(PREF.bar); ts.setRightOffset(PREF.off);
      cadrerPrix(c);
      // l'indicateur ALIGN toujours DEVANT les bougies (étiquettes lisibles)
      const al = c.getAllStudies().filter(x => /^ALIGN/.test(x.name)).map(x => x.id); if (al.length) c.bringToFront(al);
    } catch (e) {} }, delai || 900);
  }
  zoom(300);
  // suivi automatique : même cadrage sur toutes les unités et marchés, le graphique suit le prix tout seul
  // (si Adel bouge le graphique à la souris, on lui laisse la main 20 s puis on recadre)
  let mainUser = 0;
  ['wheel', 'mousedown', 'touchstart'].forEach(ev => document.addEventListener(ev, e => {
    if (e.target && e.target.closest && (e.target.closest('.chart-markup-table') || e.target.closest('.price-axis') || e.target.closest('.time-axis'))) {
      mainUser = Date.now(); clearTimeout(memoriser.t); memoriser.t = setTimeout(memoriser, 1500);
    }
  }, { passive: true, capture: true }));
  // nouveau marché = autre échelle de prix → prix en automatique ; le zoom des bougies d'Adel est gardé
  try { const c0 = chart(); c0.onIntervalChanged().subscribe(null, () => zoom(1200)); c0.onSymbolChanged().subscribe(null, () => { PREF.manuelPrix = false; sauverPref(); zoom(1200); }); } catch (e) {}
  const suivi = setInterval(() => { try {
    if (Date.now() - mainUser < 20000) return;
    const c = chart(); if (!c) return;
    cadrerPrix(c);
    const ts = c.getTimeScale();
    if (Math.abs(ts.barSpacing() - PREF.bar) > 0.5) ts.setBarSpacing(PREF.bar);
    if (Math.abs(ts.rightOffset() - PREF.off) > 2) { ts.scrollToRealtime(); ts.setRightOffset(PREF.off); }
  } catch (e) {} }, 3000);
  // v12.2.11 : avec @grant, le script tourne isolé : l'API TradingView de la page est lue via unsafeWindow.
  const PAGE = (typeof unsafeWindow !== 'undefined' && unsafeWindow) ? unsafeWindow : window;
  function chart() { try { return PAGE.TradingViewApi.activeChart(); } catch (e) { return null; } }
  function commande(sorte, valeur, prenom) {
    if (sorte === 'animations') {
      if (valeur !== 'on' && valeur !== 'off') return;
      animationsActives = valeur === 'on';
      try { localStorage.setItem('alignAnimationsEnabled', animationsActives ? '1' : '0'); } catch (e) {}
      appliquerAnimations();
      poserDuo();
      return;
    }
    const c = chart(); if (!c) return;
    if (!retour) retour = { tf: c.resolution(), sym: c.symbol() };
    const nom = prenom ? prenom + ' a demandé ' : 'Vue ';
    const fin = ' • ⏳ 15 s • 📸 fais ta capture';
    if (sorte === 'tf') { c.setResolution(valeur); montrer('🎮 ' + nom + (valeur === '60' ? '1 h' : valeur + ' min') + fin, true); }
    else if (sorte === 'sym') { c.setSymbol(valeur); montrer('🎮 ' + nom + valeur.split(':').pop() + fin, true); }
    else return;
    zoom();
    clearTimeout(commande.t);
    commande.t = setTimeout(() => {
      const c2 = chart(); if (c2 && retour) { const r0 = retour; c2.setSymbol(r0.sym, () => { c2.setResolution(r0.tf); zoom(); }); }
      retour = null;
    }, DUREE_MAIN);
  }

  // v4.9 : TP touché = explosion à l'écran (aucune info d'entrée : juste la fête, le coach reste dans le bot)
  const cssFeu = document.createElement('style');
  cssFeu.textContent = `#align-feu{position:fixed;inset:0;z-index:10000;pointer-events:none;display:flex;align-items:center;justify-content:center}
  #align-feu .titre{font:900 78px/1 system-ui,Segoe UI,Arial,sans-serif;color:#fff;text-shadow:0 0 18px #ff2d95,0 0 36px #1e90ff;animation:feuZoom 1.2s ease-out}
  #align-feu .eclat{position:absolute;font-size:46px;animation:feuVol 1.8s ease-out forwards}
  @keyframes feuZoom{0%{transform:scale(.2);opacity:0}60%{transform:scale(1.25);opacity:1}100%{transform:scale(1)}}
  @keyframes feuVol{0%{transform:translate(0,0) scale(.4);opacity:1}100%{transform:translate(var(--dx),var(--dy)) scale(1.3);opacity:0}}`;
  document.head.appendChild(cssFeu);
  function feuArtifice(titre) {
    try {
      document.getElementById('align-feu')?.remove();
      const f = document.createElement('div'); f.id = 'align-feu';
      f.innerHTML = '<div class="titre">' + esc(titre) + '</div>';
      const em = ['🎆', '🎇', '✨', '🔥', '💥', '🥳'];
      for (let i = 0; i < 28; i++) {
        const e = document.createElement('span'); e.className = 'eclat'; e.textContent = em[i % em.length];
        const a = (i / 28) * Math.PI * 2, d = 220 + Math.random() * 260;
        e.style.setProperty('--dx', Math.cos(a) * d + 'px'); e.style.setProperty('--dy', Math.sin(a) * d + 'px');
        e.style.animationDelay = (Math.random() * 0.4) + 's'; f.appendChild(e);
      }
      document.body.appendChild(f);
      setTimeout(() => f.remove(), 4500);
    } catch (e) {}
  }
  window.__ALIGN_FEU__ = feuArtifice;
  // v5.7 : TP touché = pluie de billets et de pièces sur l'écran, « ÇA ENCAISSE 💰 »
  const cssBillet = document.createElement('style');
  cssBillet.textContent = `.align-billet{position:fixed;z-index:10000;pointer-events:none;font-size:44px;top:-60px;animation:billetTombe var(--t) linear forwards}
  @keyframes billetTombe{0%{transform:translate(0,0) rotate(0)}100%{transform:translate(var(--dx),var(--h)) rotate(var(--rot));opacity:.2}}`;
  document.head.appendChild(cssBillet);
  function pluieBillets(n) {
    try {
      const r = zoneGraphique(), H = (r.height || 700) + 120, em = ['💵', '💰', '💸', '🪙', '💶', '🤑'];
      for (let i = 0; i < (n || 40); i++) setTimeout(() => {
        const e = document.createElement('span'); e.className = 'align-billet'; e.textContent = em[(Math.random() * em.length) | 0];
        e.style.left = (r.left + Math.random() * (r.width - 90)) + 'px'; e.style.top = r.top + 'px';
        e.style.setProperty('--t', (2.2 + Math.random() * 1.6) + 's'); e.style.setProperty('--h', H + 'px');
        e.style.setProperty('--dx', (Math.random() * 120 - 60) + 'px'); e.style.setProperty('--rot', (Math.random() * 720 - 360) + 'deg');
        document.body.appendChild(e); setTimeout(() => e.remove(), 4200);
      }, i * 70);
    } catch (e) {}
  }
  window.__ALIGN_BILLETS__ = pluieBillets;
  // v6.8 (demande d'Adel) : prix sur l'objectif = EXPLOSION D'ARGENT dans le sens du marché
  //   marché qui coule (sens -1) → éclat au niveau du prix puis l'argent retombe en pluie ;
  //   marché qui monte (sens +1) → éclat puis l'argent s'envole vers le haut. Jamais de fusée quand ça coule.
  const cssArgent = document.createElement('style');
  cssArgent.textContent = `.align-argent{position:fixed;z-index:10001;pointer-events:none;font-size:46px;animation:argentVole var(--t) cubic-bezier(.15,.8,.3,1) forwards}
  @keyframes argentVole{0%{transform:translate(0,0) scale(.3) rotate(0);opacity:1}25%{transform:translate(var(--ex),var(--ey)) scale(1.2)}
    100%{transform:translate(var(--dx),var(--dy)) scale(1) rotate(var(--rot));opacity:0}}
  #align-flash-or{position:fixed;inset:0;z-index:9999;pointer-events:none;background:radial-gradient(circle at var(--x) var(--y),rgba(255,215,0,.55),rgba(255,215,0,0) 45%);animation:flashOr 1.2s ease-out forwards}
  @keyframes flashOr{from{opacity:1}to{opacity:0}}`;
  document.head.appendChild(cssArgent);
  function explosionArgent(sens) {
    try {
      const r = zoneGraphique(), x0 = r.left + r.width * 0.72, y0 = r.top + (r.height || 700) * 0.55, em = ['💵', '💰', '💸', '🪙', '💶', '🤑', '💎'];
      const f = document.createElement('div'); f.id = 'align-flash-or'; f.style.setProperty('--x', x0 + 'px'); f.style.setProperty('--y', y0 + 'px');
      document.getElementById('align-flash-or')?.remove(); document.body.appendChild(f); setTimeout(() => f.remove(), 1300);
      for (let i = 0; i < 46; i++) {
        const e = document.createElement('span'); e.className = 'align-argent'; e.textContent = em[i % em.length];
        const a = Math.random() * Math.PI * 2, rr = 60 + Math.random() * 140;
        e.style.left = x0 + 'px'; e.style.top = y0 + 'px';
        e.style.setProperty('--ex', Math.cos(a) * rr + 'px'); e.style.setProperty('--ey', Math.sin(a) * rr + 'px');
        e.style.setProperty('--dx', (Math.cos(a) * rr * 1.6) + 'px');
        e.style.setProperty('--dy', (sens === -1 ? 380 + Math.random() * 260 : -(380 + Math.random() * 260)) + 'px');
        e.style.setProperty('--rot', (Math.random() * 540 - 270) + 'deg'); e.style.setProperty('--t', (2.2 + Math.random() * 1.2) + 's');
        e.style.animationDelay = (Math.random() * 0.25) + 's';
        document.body.appendChild(e); setTimeout(() => e.remove(), 3800);
      }
    } catch (e) {}
  }
  window.__ALIGN_ARGENT__ = explosionArgent;

  // v9.9 (demande d'Adel) : fenêtre « 💰 ALIGN EN DIRECT » = gain RÉEL en cours des comptes du bot.
  // Le bot ne l'envoie que lorsque le prix a fait la moitié du chemin vers le TP1 (trop tard pour entrer) et qu'il y a de vraies positions.
  const pnlCss = document.createElement('style'); pnlCss.textContent = `
  #align-pnl{position:fixed;z-index:141;top:96px;right:90px;pointer-events:none;padding:10px 16px;border-radius:14px;color:#fff;
    font:900 22px/1.15 system-ui,Segoe UI,Arial,sans-serif;text-align:center;box-shadow:0 6px 24px rgba(0,0,0,.5);border:2px solid rgba(255,255,255,.35);
    animation:pnlPouls 1.4s ease-in-out infinite alternate}
  #align-pnl small{display:block;font-size:12px;font-weight:800;opacity:.9;letter-spacing:.5px}
  @keyframes pnlPouls{from{transform:scale(1)}to{transform:scale(1.06)}}
  html.align-cache #align-pnl{visibility:hidden!important}`; document.head.appendChild(pnlCss);
  function fenetrePnl(v, m) {
    let b = document.getElementById('align-pnl');
    if (v === 'off' || isNaN(parseFloat(v))) { if (b) b.remove(); return; }
    if (!b) { b = document.createElement('div'); b.id = 'align-pnl'; document.body.appendChild(b); }
    const x = parseFloat(v), en = langueBande() === 'en';
    b.style.background = x >= 0 ? 'linear-gradient(135deg,#0f9d58,#0b7a43)' : 'linear-gradient(135deg,#c62828,#8e1b1b)';
    b.innerHTML = '<small>' + (en ? '💰 ALIGN LIVE • REAL ACCOUNTS • ' : '💰 ALIGN EN DIRECT • VRAIS COMPTES • ') + esc(m || '') + '</small>'
      + (x >= 0 ? '+' : '−') + Math.abs(x).toLocaleString('fr-FR', { minimumFractionDigits: 2, maximumFractionDigits: 2 }) + ' $'
      + '<small>' + (en ? 'Do not enter late • next setup: link in bio' : 'Ne rentre pas en retard • prochaine configuration : lien en bio') + '</small>';
  }
  function recu(txt) {
    txt = String(txt || '').trim(); if (!txt) return;
    botSuivi(txt);                                                               // v8.5 : le bot est-il VRAIMENT en position ?
    if (txt.startsWith('IA:')) { recuIA(txt.slice(3)); return; }
    if (/LIKES ATTEINT/i.test(txt)) { feuArtifice('🎆 BRAVO LA TEAM !'); coeurs(20, ['❤️', '🎉', '🔥']); }   // v8.8 : objectif de likes validé depuis l'admin                 // v8.5 : lot de phrases IA
    if (txt.startsWith('CMD:chrono:')) {                                          // v8.5 : « une position arrive » + chrono
      const sec = Math.min(900, Math.max(30, parseInt(txt.split(':')[2], 10) || 0));
      window.__ALIGN_POS__ = { fin: Date.now() + sec * 1000 };
      montrer('⚡ UNE POSITION SE PRÉPARE • attends la confirmation, ne cours pas après le prix • lien en bio', false, 1, 'proche', true);
      return;
    }
    if (txt.startsWith('NEWS:')) {   // v12.2.46 : impact IA + biais par actif transmis aux coachs FR/EN
      const parts = txt.slice(5).split('|');
      const fr = parts[0] || '', en = parts[1] || fr;
      const impact = ['HIGH', 'MEDIUM', 'LOW'].includes(parts[2]) ? parts[2] : null;
      const markets = [...new Set(String(parts[3] || '').split(',').filter(m => m === 'BTC' || m === 'GOLD'))];
      const directions = {};
      String(parts[4] || '').split(',').forEach(pair => {
        const [market, bias] = pair.split('=');
        if (['BTC', 'GOLD'].includes(market) && ['BULLISH', 'BEARISH', 'MIXED', 'NEUTRAL'].includes(bias)) directions[market] = bias;
      });
      const NEWS_META = !!impact && markets.length > 0
        && markets.every(m => directions[m]) && Object.keys(directions).length === markets.length;
      const labelsFr = { HIGH: 'élevé', MEDIUM: 'modéré', LOW: 'faible' };
      const labelsEn = { HIGH: 'high', MEDIUM: 'moderate', LOW: 'low' };
      const sensFr = { BULLISH: 'haussier', BEARISH: 'baissier', MIXED: 'mixte', NEUTRAL: 'neutre' };
      const sensEn = { BULLISH: 'bullish', BEARISH: 'bearish', MIXED: 'mixed', NEUTRAL: 'neutral' };
      const resumeFr = NEWS_META
        ? ' • impact ' + labelsFr[impact] + ' • ' + markets.map(m => m + ' ' + sensFr[directions[m]]).join(' • ')
        : ' • le marché peut bouger fort';
      const resumeEn = NEWS_META
        ? ' • ' + labelsEn[impact] + ' impact • ' + markets.map(m => (m === 'GOLD' ? 'Gold' : 'BTC') + ' ' + sensEn[directions[m]]).join(' • ')
        : ' • the market can move hard';
      const t = '🚨 NEWS DE DERNIÈRE MINUTE : ' + fr.trim() + resumeFr + ' • détails : lien en bio';
      EN.push([t, '🚨 BREAKING NEWS: ' + en.trim() + resumeEn + ' • details: link in bio']);
      try { narrNouvelleNews(fr, en, NEWS_META ? impact : null, NEWS_META ? markets : [], NEWS_META ? directions : {}); } catch (e) {}
      montrer(t, false, 2, 'danger', true, 'live'); coeurs(1, ['📢']); return;
    }
    if (txt.startsWith('CMD:pnl:')) { fenetrePnl(txt.split(':')[2], txt.split(':')[3]); return; }   // v9.9 : gain réel en cours
    if (txt.startsWith('CMD:plateforme:')) {          // le bot peut basculer la bande : tiktok / youtube / les2
      const v = txt.split(':')[2]; if (['tiktok', 'youtube', 'les2'].includes(v)) choisirPlateforme(v); return;
    }
    if (txt.startsWith('CMD:')) {
      const p = txt.split(':');               // CMD:sorte:valeur(:avec:deux-points):prénom
      const sorte = p[1], prenom = p[p.length - 1], valeur = p.slice(2, -1).join(':');
      commande(sorte, valeur, prenom); return;
    }
    const bulle = txt.startsWith('BULLE:');
    if (bulle) {
      txt = txt.slice(6).trim();
      const marcheBulle = txt.match(/^\[(BTC|GOLD)\]\s*/i);
      if (marcheBulle) {
        if (marcheBulle[1].toUpperCase() !== codeMarche()) return;
        txt = txt.slice(marcheBulle[0].length).trim();
      }
    }
    // v8.0 (demande d'Adel) : un abonné booste le live depuis le bot → son prénom passe TOUT DE SUITE, avec feu d'artifice et merci
    if (/BOOSTE LE LIVE/i.test(txt)) { const pr = ((txt.match(/MERCI\s+([^!]+)!/i) || [])[1] || '').trim(); montrer(txt, false, 1, 'membre', true); feuArtifice('🚀 MERCI ' + pr.toUpperCase() + ' !'); setTimeout(() => coeurs(1, ['🙏']), 2500); return; }
    if (/POSITION ALIGN CONFIRMÉE|ENTRE EN POSITION/i.test(txt)) { feuArtifice('🚀 POSITION CONFIRMÉE !'); coeurs(12, ['🚀', '🔥', '💚']); }
    if (/TP\d? TOUCH|OBJECTIF FINAL|TP2 TOUCH/i.test(txt)) { feuArtifice(/TP2|FINAL/i.test(txt) ? '🏆 ÇA ENCAISSE !' : '💰 ÇA ENCAISSE !'); pluieBillets(45);
      // v10.0 (demande d'Adel) : un TP mérite un petit cadeau → on invite à liker / envoyer une rose, sans jamais forcer
      setTimeout(() => montrer('🌹 LA TEAM VIENT D\'ENCAISSER ! si t\'as kiffé, une petite rose ou un like ❤️ ça motive le coach • merci à ceux qui gâtent le live 🎁', false, 1, 'membre', true), 9000);
      setTimeout(() => montrer('🆓 TOI AUSSI TU VEUX ENCAISSER AVEC LA TEAM ? crée ton compte démo GRATUIT et active ton coach • lien en bio • ce n\'est pas un conseil en investissement', false, 1, 'membre', true), 22000); }
    if (/\bSL\b[^\n]{0,12}TOUCH|STOP TOUCH/i.test(txt)) setTimeout(() => coeurs(1, ['😢']), 3600);
    if (/PLONGE|DIVING/i.test(txt)) { coeurs(1, ['🌊']); setTimeout(() => coeurs(1, ['😄']), 5000); }   // v10.7 : quand ça coule aussi
    else if (/ACCÉLÈRE|SPEEDING UP|DIRECTION TP|ENTRE EN POSITION|POSITION ALIGN CONFIRMÉE/i.test(txt)) { coeurs(1, ['🚀']); setTimeout(() => coeurs(1, ['😄']), 5000); }   // v10.5 (Adel) : fusée quand ça part fort + sourire   // v7.1 : smiley triste, on se refait
    montrer(txt, bulle, 2, '', false, bulle ? 'marche' : 'live');   // Les messages BULLE du marché sont aussi narrés ; messages ordinaires restent muets
    const em = (txt.slice(0, 4).match(/🔮|🧱|🛏/) || [])[0]; if (em) setTimeout(() => coeurs(1, [em]), 1500);   // v7.3 : animation « le graphique parle »
  }

  // ───── écoute du canal ntfy (reconnexion automatique) ─────
  let es;
  let ecouteRetryTimer = null;
  // v12.2.11 : le heartbeat passe par GM_xmlhttpRequest (hors de la page TradingView, sans CORS ni blocage réseau de la page).
  // Repli sur fetch si le gestionnaire de scripts ne fournit pas GM_xmlhttpRequest.
  // v12.2.23 : jeton ntfy local, quota visible et Retry-After complet.
  let ecranRetryTimer = null;
  let ecranInFlight = false;
  let ecranRetryAttempt = 0;
  const ECRAN_OWNER_KEY = '__ALIGN_LIVE_SCREEN_OWNER_V1__';
  const ECRAN_OWNER_TTL_MS = 90000;
  const ecranTabId = Date.now().toString(36) + '-' + Math.random().toString(36).slice(2);
  try { document.documentElement.dataset.alignLiveScreenTabId = ecranTabId; } catch (e) {}
  function prendreLeaseHeartbeat() {
    if (document.visibilityState !== 'visible') {
      try { document.documentElement.dataset.alignLiveScreenOwner = 'hidden'; } catch (e) {}
      libererLeaseHeartbeat();
      return false;
    }
    try {
      const stockage = unsafeWindow.localStorage;
      const now = Date.now();
      let owner = null;
      try { owner = JSON.parse(stockage.getItem(ECRAN_OWNER_KEY) || 'null'); } catch (e) {}
      if (owner && owner.id !== ecranTabId && Number(owner.expireAt) > now) { try { document.documentElement.dataset.alignLiveScreenOwner = '0'; } catch (e) {} return false; }
      stockage.setItem(ECRAN_OWNER_KEY, JSON.stringify({ id: ecranTabId, expireAt: now + ECRAN_OWNER_TTL_MS }));
      try { document.documentElement.dataset.alignLiveScreenOwner = '1'; } catch (e) {}
      return true;
    } catch (e) {
      try { document.documentElement.dataset.alignLiveScreenOwner = 'fallback'; } catch (e) {}
      return document.visibilityState === 'visible';
    }
  }
  function libererLeaseHeartbeat() {
    try {
      const stockage = unsafeWindow.localStorage;
      const owner = JSON.parse(stockage.getItem(ECRAN_OWNER_KEY) || 'null');
      if (owner && owner.id === ecranTabId) stockage.removeItem(ECRAN_OWNER_KEY);
    } catch (e) {}
  }
  function estProprietaireEcran() {
    try {
      const owner = document.documentElement.dataset.alignLiveScreenOwner;
      return owner === '1' || owner === 'fallback';
    } catch (e) { return false; }
  }
  window.addEventListener('pagehide', () => {
    if (estProprietaireEcran()) {
      publierEtatCoach(false, true);
      signalVoix('STOP', 'fr', 't');
    }
    libererLeaseHeartbeat();
  }, { once: true });
  function marquerHeartbeat(etat) {
    try { document.documentElement.dataset.alignLiveScreenHeartbeat = String(etat) + '|' + Date.now(); } catch (e) {}
  }
  function jetonNtfy() {
    try { return String(typeof GM_getValue === 'function' ? (GM_getValue('ALIGN_NTFY_TOKEN', '') || '') : '').trim(); }
    catch (e) { return ''; }
  }
  if (typeof GM_registerMenuCommand === 'function') {
    GM_registerMenuCommand('ALIGN — configurer le jeton ntfy', () => {
      const courant = jetonNtfy();
      const nouveau = prompt('Jeton ntfy du compte avec quota adapté (saisie locale Tampermonkey, ne pas le partager).', courant);
      if (nouveau === null) return;
      try { GM_setValue('ALIGN_NTFY_TOKEN', nouveau.trim()); } catch (e) {}
      ecranRetryAttempt = 0;
      if (ecranRetryTimer) { clearTimeout(ecranRetryTimer); ecranRetryTimer = null; }
      marquerHeartbeat(nouveau.trim() ? 'jeton_configure' : 'jeton_absent');
      pingEcran();
    });
  }
  function delaiRetryNtfy(entetes) {
    const h = String(entetes || '');
    let m = h.match(/^retry-after:\s*(\d+)/im);
    if (m) return Math.min(Number(m[1]) * 1000, 86400000);
    m = h.match(/"?messages"?;r=\d+;t=(\d+)/im);
    if (m) return Math.min(Number(m[1]) * 1000, 86400000);
    return 0;
  }
  function quotaNtfy(entetes) {
    const h = String(entetes || '');
    const p = h.match(/"?messages"?;q=(\d+);w=\d+/im);
    const r = h.match(/"?messages"?;r=(\d+);t=\d+/im);
    return p && r ? (r[1] + '/' + p[1]) : '';
  }
  function envoyerEcran(corps, ok, ko) {
    const url = 'https://ntfy.sh/' + SUJET + '-ecran';
    let settled = false;
    const success = () => { if (settled) return; settled = true; marquerHeartbeat('ok'); if (ok) ok(); };
    const failure = (err, retryAfterMs) => { if (settled) return; settled = true; marquerHeartbeat('error: ' + String(err && err.message || err || 'network error')); if (ko) ko(err || new Error('network error'), retryAfterMs || 0); };
    try {
      const headers = { 'Content-Type': 'text/plain; charset=utf-8' };
      const token = jetonNtfy();
      if (token) headers.Authorization = 'Bearer ' + token;
      if (typeof GM_xmlhttpRequest === 'function') {
        GM_xmlhttpRequest({ method: 'POST', url: url, data: corps, headers: headers, timeout: 8000,
          onload: r => {
            const h = String(r && r.responseHeaders || '');
            const quota = quotaNtfy(h);
            if (r && r.status >= 200 && r.status < 300) {
              success();
              if (quota) marquerHeartbeat('ok;quota=' + quota);
            } else {
              const wait = delaiRetryNtfy(h);
              const info = quota ? '; quota=' + quota : '';
              failure(new Error('HTTP ' + (r && r.status) + info), wait);
            }
          },
          onerror: err => failure(err || new Error('network error')),
          ontimeout: () => failure(new Error('timeout')) });
      } else {
        fetch(url, { method: 'POST', body: corps, headers: headers, keepalive: true }).then(r => {
          if (r.ok) success();
          else failure(new Error('HTTP ' + r.status));
        }).catch(err => failure(err));
      }
    } catch (err) { failure(err); }
  }
  function pingEcran() {
    if (!vivant || ecranInFlight || ecranRetryTimer || !prendreLeaseHeartbeat()) return;
    ecranInFlight = true;
    const message = 'PING|LIVE_SCREEN|' + Date.now();
    envoyerEcran(message, () => {
      ecranInFlight = false;
      ecranRetryAttempt = 0;
      if (ecranRetryTimer) clearTimeout(ecranRetryTimer);
      ecranRetryTimer = null;
    }, (_err, retryAfterMs) => {
      ecranInFlight = false;
      if (!vivant || ecranRetryTimer) return;
      const delais = [15000, 30000, 60000, 120000, 300000, 900000];
      const index = Math.min(ecranRetryAttempt, delais.length - 1);
      const delay = Math.max(delais[index], Math.min(Number(retryAfterMs) || 0, 86400000));
      ecranRetryAttempt = Math.min(ecranRetryAttempt + 1, delais.length - 1);
      ecranRetryTimer = setTimeout(() => { ecranRetryTimer = null; pingEcran(); }, delay);
    });
  }
  function programmerReconnexionEcoute(delai) {
    if (!vivant || document.visibilityState !== 'visible' || ecouteRetryTimer) return;
    ecouteRetryTimer = setTimeout(() => {
      ecouteRetryTimer = null;
      if (vivant && document.visibilityState === 'visible') ecouter();
    }, delai);
  }
  function ecouter() {
    if (!vivant || document.visibilityState !== 'visible') return;
    if (ecouteRetryTimer) { clearTimeout(ecouteRetryTimer); ecouteRetryTimer = null; }
    try { es && es.close(); } catch (e) {}
    es = null;
    if (!prendreLeaseHeartbeat()) { programmerReconnexionEcoute(15000); return; }
    try {
      const source = new EventSource('https://ntfy.sh/' + SUJET + '/sse');
      es = source;
      source.onopen = () => { if (vivant && es === source) pingEcran(); };
      source.onmessage = e => {
        if (!vivant || es !== source) return;
        try { const d = JSON.parse(e.data); if (d.event === 'message') recu(d.message); } catch (er) {}
      };
      source.onerror = () => {
        if (!vivant || es !== source) return;
        try { source.close(); } catch (e) {}
        es = null;
        programmerReconnexionEcoute(30000);
      };
    } catch (e) { es = null; programmerReconnexionEcoute(30000); }
  }
  function gererVisibilite() {
    if (!vivant) return;
    if (document.visibilityState === 'hidden') {
      const etaitProprietaire = estProprietaireEcran();
      if (ecouteRetryTimer) { clearTimeout(ecouteRetryTimer); ecouteRetryTimer = null; }
      if (etaitProprietaire) {
        // Onglet caché : la voix locale s'arrête et le Worker est prévenu. « alignVoixActive » reste à 1 :
        // au retour, la voix repart sans recliquer.
        voixVider();
        voixWorkerConfirmee = false;
        publierEtatCoach(false, true);
        signalVoix('STOP', 'fr', 't');
      }
      try { es && es.close(); } catch (e) {}
      es = null;
      arreterEcouteDialoguesCoach();
      arreterDialogue();
      annulerReprisesVoix();
      libererLeaseHeartbeat();
      try { document.documentElement.dataset.alignLiveScreenOwner = 'hidden'; } catch (e) {}
    } else {
      if (!es) { ecouter(); pingEcran(); }
      if (estProprietaireEcran()) {
        try { voixActive = localStorage.getItem('alignVoixActive') === '1'; } catch (e) {}
        poserDuo();
        voixWorkerConfirmee = false;
        if (voixBtn) {
          voixBtn.disabled = false;
          voixBtn.textContent = voixActive ? '🔊 COACH VOCAL ON' : '🔇 COACH VOCAL OFF';
          voixBtn.setAttribute('aria-pressed', String(voixActive));
        }
        if (voixActive) {
          publierEtatCoach(true, false, ok => { voixWorkerConfirmee = !!ok; if (voixActive) mettreEtatVoix(); });
          resynchroniserCoach();
          ecouterDialoguesCoach();
          demarrerDialogue();
          voixAvancer();
        }
      }
    }
  }
  document.addEventListener('visibilitychange', gererVisibilite);
  // Un autre onglet a changé le coach : on suit, sans jamais écrire « 0 » sur un échec du Worker.
  window.addEventListener('storage', event => {
    if (!event || event.key !== 'alignVoixActive') return;
    voixActive = event.newValue === '1';
    poserDuo();
    if (voixBtn) {
      voixBtn.textContent = voixActive
        ? (estProprietaireEcran() ? '🔊 COACH VOCAL ON' : '🔊 COACH VOCAL SUR AUTRE ONGLET')
        : '🔇 COACH VOCAL OFF';
      voixBtn.setAttribute('aria-pressed', String(voixActive));
    }
    if (!estProprietaireEcran()) return;
    if (voixActive) {
      dernierDialogueCoachTs = Date.now();
      voixVider();
      publierEtatCoach(true, false, ok => { voixWorkerConfirmee = !!ok; if (voixActive) mettreEtatVoix(); });
      resynchroniserCoach();
      ecouterDialoguesCoach();
      demarrerDialogue();
      voixAvancer();
    } else {
      voixVider();
      annulerReprisesVoix();
      arreterEcouteDialoguesCoach();
      publierEtatCoach(false, true);
      signalVoix('STOP', 'fr', 't');
    }
  });
  ecouter();
  pingEcran();
  if (estProprietaireEcran()) {
    publierEtatCoach(voixActive);
    ecouterDialoguesCoach();
  }
  demarrerDialogue();
  const heartbeatT = setInterval(pingEcran, 45000); // 45 s; quota ntfy Supporter 2 500/jour avec marge.

  // ───── infobulles : baissier → en haut, haussier → en bas, collées à gauche ─────
  // v6.2 (demande d'Adel) : plus de petite fenêtre au survol : l'explication de la ligne (ENTRÉE, SL, TP, ZONE…)
  // passe dans la BANDE qui défile, 2 fois, avec la couleur de la ligne (TP vert/or, SL rouge, entrée orange)
  // TABLEAU_SURVOL_BEGIN
  // Survol d'une case du tableau du bas (unité de temps ou case statut) : la bande explique chaque information sur sa propre ligne,
  // en français puis en anglais. Aucun prix, aucun mot ENTRÉE / SL / TP (sansPrix les réécrirait), aucun nombre à 3 chiffres.
  // Chaque ligne porte sa traduction anglaise écrite ici (ligne = [français, anglais]) : aucune paire EN globale,
  // donc aucun autre message de la bande n'est modifié.
  const TS_T = {
    pct: ["🧮 Ces % = score indicatif (directions, RSI, momentum M15), pas une probabilité", "🧮 These % = indicative score (directions, RSI, M15 momentum), not a probability"],
    pressBas: ["🔴 C'est une pression baissière visible sur toutes les unités.", "🔴 It is downward pressure visible across all units."],
    pressHaut: ["🟢 C'est une pression haussière visible sur toutes les unités.", "🟢 It is upward pressure visible across all units."],
    cloture: ["⏳ Seule la clôture de la bougie compte : tant qu'elle n'est pas clôturée, le sens peut encore changer.", "⏳ Only the candle close counts: until it is closed, the direction can still change."],
    sqOui: ["🌀 Compression : oui, case orange, information provisoire", "🌀 Squeeze: yes, orange cell, provisional information"],
    sqNon: ["🌀 Compression : non", "🌀 Squeeze: no"],
    semaine: ["🧭 1W : contexte seulement, hors du score des 11 unités", "🧭 1W: context only, outside the score of the 11 units"],
    legendeUT: ["🎨 Case : 🟥 rouge = baisse clôturée • 🟩 vert = hausse clôturée • 🟧 orange = compression (prioritaire) • gris = neutre", "🎨 Cell: 🟥 red = closed down • 🟩 green = closed up • 🟧 orange = squeeze (priority) • grey = neutral"],
    legendeST: ["🎨 Couleur de la case statut (le % ne la colore pas) : 🟨 jaune = prix sur un support ou une résistance (prioritaire) • 🟥 rouge = plan SHORT confirmé • 🟩 vert = plan LONG confirmé • gris = aucun plan confirmé", "🎨 Status cell colour (the % does not colour it): 🟨 yellow = price on a support or resistance (priority) • 🟥 red = confirmed SHORT plan • 🟩 green = confirmed LONG plan • grey = no confirmed plan"],
    illisible: ["🔎 Lecture de cette case incomplète : on attend la prochaine mise à jour.", "🔎 This cell's reading is incomplete: we wait for the next update."],
    ansObj: ["👉 Réponse : premier objectif déjà atteint : ne pas agir sur ce plan", "👉 Answer: first target already reached: do not act on this plan"],
    ansNul: ["👉 Réponse : ni SHORT ni LONG, score indécis : on attend", "👉 Answer: neither SHORT nor LONG, undecided score: we wait"],
    ansOpp: ["👉 Réponse : lecture et plan opposés : on attend", "👉 Answer: reading and plan are opposite: we wait"],
    ansShortOk: ["👉 Réponse : SHORT, plan confirmé : attendre la clôture de validation", "👉 Answer: SHORT, plan confirmed: wait for the validation close"],
    ansLongOk: ["👉 Réponse : LONG, plan confirmé : attendre la clôture de validation", "👉 Answer: LONG, plan confirmed: wait for the validation close"],
    ansShort: ["👉 Réponse : SHORT en lecture, pas encore le moment d'agir", "👉 Answer: SHORT as a reading, not the time to act yet"],
    ansLong: ["👉 Réponse : LONG en lecture, pas encore le moment d'agir", "👉 Answer: LONG as a reading, not the time to act yet"]
  };
  const TS_NOM_EN = { '1 heure': '1 hour', '2 heures': '2 hours', '4 heures': '4 hours' };
  const TS_SENS_EN = { 'HAUSSE': 'UP', 'BAISSE': 'DOWN', 'NEUTRE': 'NEUTRAL', 'INDÉCIS': 'UNDECIDED' };
  // Seuls les noms d'unités du Pine (nomsL) et 1W sont expliqués : un autre nom n'est jamais affiché (lecture incomplète).
  const NOM_OK = /^(?:\d{1,2} (?:min|heures?)|Daily|1W)$/;
  // Lit une infobulle du tableau. null = ce n'est pas le tableau. { type: 'illisible' } = c'est le tableau mais la lecture
  // est incohérente : on n'affiche alors aucune explication (jamais le teaser ENTRÉE / SL / TP à la place).
  function explicationTableau(txt) {
    const s = String(txt || '');
    if (!/— clôture\s*:|NON PROBABILISTE/.test(s)) return null;
    const st = s.match(/NON PROBABILISTE\)\s*:\s*(HAUSSE|BAISSE|INDÉCIS)\s+(\d{1,3})\s*\/\s*100\s+hausse\s*•\s*(\d{1,3})\s*\/\s*100\s+baisse/);
    if (st) {
      const sens = st[1], nHaut = Number(st[2]), nBas = Number(st[3]);
      const cpt = s.match(/(\d{1,2})\s+UT en hausse\s*•\s*(\d{1,2})\s+en baisse\s*•\s*(\d{1,2})\s+comprimées/);
      const coherent = nHaut + nBas === 100 && !(sens === 'BAISSE' && nBas <= nHaut) && !(sens === 'HAUSSE' && nHaut <= nBas);
      if (!cpt || !coherent) return { type: 'illisible' };
      return {
        type: 'statut', sens, nHaut, nBas,
        uHaut: Number(cpt[1]), uBas: Number(cpt[2]), comp: Number(cpt[3]),
        plan: /PLAN CONFIRMÉ VENTE/.test(s) ? 'SHORT' : /PLAN CONFIRMÉ ACHAT/.test(s) ? 'LONG' : '',
        objectif: /TP1 ATTEINT/.test(s)
      };
    }
    const un = s.match(/^\s*([^\n—]{1,20}?)\s+—\s+clôture\s*:\s*(HAUSSE|BAISSE|NEUTRE)/m);
    if (!un || !NOM_OK.test(un[1].trim())) return { type: 'illisible' };
    const pl = s.match(/^\s*(?:✅ va dans le sens du plan (LONG|SHORT)|⛔ contre le plan (LONG|SHORT)|(⏳ neutre)|(pas de plan en cours))/m);
    let planRel = 'absent', planCote = '';
    if (pl) planRel = pl[1] ? 'meme' : pl[2] ? 'contre' : pl[3] ? 'neutre' : 'aucun';
    if (pl && (pl[1] || pl[2])) planCote = pl[1] || pl[2];
    const compte = (s.match(/Clôture dans\s*:\s*(\d{1,2}:\d{2}(?::\d{2})?)/) || [])[1] || '';
    const nom = un[1].trim();
    return { type: 'unite', nom, sensClot: un[2], sq: /Compression en formation\s*:\s*OUI/.test(s), planRel, planCote, compte, semaine: nom === '1W' };
  }
  // Réponse en clair : SHORT ou LONG, et si c'est le moment d'agir ou non (jamais un ordre).
  function tsReponse(info) {
    if (info.objectif) return TS_T.ansObj;
    if ((info.plan === 'SHORT' && info.sens === 'HAUSSE') || (info.plan === 'LONG' && info.sens === 'BAISSE')) return TS_T.ansOpp;
    if (info.sens === 'INDÉCIS') return TS_T.ansNul;
    if (info.sens === 'BAISSE') return info.plan === 'SHORT' ? TS_T.ansShortOk : TS_T.ansShort;
    return info.plan === 'LONG' ? TS_T.ansLongOk : TS_T.ansLong;
  }
  function tsPlanLigne(info) {
    if (info.planRel === 'meme') return ['🎯 Plan ' + info.planCote + ' : cette unité va dans le même sens', '🎯 ' + info.planCote + ' plan: this unit goes the same way'];
    if (info.planRel === 'contre') return ['🎯 Plan ' + info.planCote + " : cette unité va contre le plan, attendre qu'elle se retourne", '🎯 ' + info.planCote + ' plan: this unit goes against the plan, wait for it to turn'];
    if (info.planRel === 'neutre') return ['🎯 Plan : pas encore de confirmation', '🎯 Plan: no confirmation yet'];
    if (info.planRel === 'aucun') return ['🎯 Plan : aucun plan en cours', '🎯 Plan: no plan in progress'];
    return null;
  }
  // Une information par ligne de la bande : chaque ligne est [français, anglais].
  function tsLignesSurvol(info) {
    if (info.type === 'statut') {
      const lignes = [
        ['🔴 SHORT (baisse) : ' + info.nBas + ' %', '🔴 SHORT (down): ' + info.nBas + ' %'],
        ['🟢 LONG (hausse) : ' + info.nHaut + ' %', '🟢 LONG (up): ' + info.nHaut + ' %'],
        TS_T.pct
      ];
      if (info.uBas === 11) lignes.push(TS_T.pressBas);
      else if (info.uHaut === 11) lignes.push(TS_T.pressHaut);
      else lignes.push(['⚖️ Pression mixte : ' + info.uBas + ' en baisse, ' + info.uHaut + ' en hausse, ' + info.comp + ' en compression', '⚖️ Mixed pressure: ' + info.uBas + ' down, ' + info.uHaut + ' up, ' + info.comp + ' in squeeze']);
      if (info.comp && (info.uBas === 11 || info.uHaut === 11)) lignes.push(['🟧 Compression (orange) sur ' + info.comp + ' unité(s) : information provisoire', '🟧 Squeeze (orange) on ' + info.comp + ' unit(s): provisional information']);
      lignes.push(tsReponse(info), TS_T.legendeST);
      return lignes;
    }
    if (info.type === 'unite') {
      const lignes = [['🕯 ' + info.nom + ' : bougie clôturée ' + info.sensClot, '🕯 ' + (TS_NOM_EN[info.nom] || info.nom) + ': candle closed ' + TS_SENS_EN[info.sensClot]], TS_T.cloture];
      if (info.compte) lignes.push(['⏱ Clôture dans : ' + info.compte, '⏱ Closes in: ' + info.compte]);
      if (info.semaine) lignes.push(TS_T.semaine);
      else {
        lignes.push(info.sq ? TS_T.sqOui : TS_T.sqNon);
        const plan = tsPlanLigne(info);
        if (plan) lignes.push(plan);
      }
      lignes.push(TS_T.legendeUT);
      return lignes;
    }
    return [TS_T.illisible];
  }
  // Clé de déduplication stable : sans compte à rebours ni état « bougie en cours » (qui change chaque seconde).
  function tsCle(info) {
    if (info.type === 'statut') return ['s', info.sens, info.nHaut, info.nBas, info.uHaut, info.uBas, info.comp, info.plan, info.objectif ? 1 : 0].join('|');
    if (info.type === 'unite') return ['u', info.nom, info.sensClot, info.sq ? 1 : 0, info.planRel, info.planCote].join('|');
    return 'i';
  }
  // Retire de la file les explications de survol encore en attente : seule la plus récente reste à lire.
  function tsRetirerSurvolEnAttente(liste) {
    for (let i = liste.length - 1; i >= 0; i--) if (liste[i].source === 'survol') liste.splice(i, 1);
  }
  const vuTableau = {};
  function tsExpliquer(info) {
    const cle = tsCle(info), now = Date.now();
    if (now - (vuTableau[cle] || 0) <= 45000 || now - (window.__alignExpl || 0) <= 5000) return;
    vuTableau[cle] = now;
    tsRetirerSurvolEnAttente(file);
    tsLignesSurvol(info).forEach(l => montrer(l[0], false, 1, 'proche', false, 'survol', l[1], true));   // true : les cases ne contiennent que des nombres 0 à 100 (sansPrix garderait « 100 % » tronqué en « % »)
  }
  // TABLEAU_SURVOL_END
  const vuTT = {};
  // v12.2.35 : explication de la ligne au survol (rôle, zone, condition) — AUCUN prix ni chiffre sur la bande
  function teaserLigne(t) {
    const s = String(t || '').toUpperCase();
    return /\bSL\b|STOP/.test(s) ? '🧱 SL : niveau de protection • si le marché le franchit en clôture, le scénario est invalidé et le coach sort • détails : 📲 lien en bio 🎁'
      : /TP/.test(s) ? '🎯 TP : objectif de gain • le coach prend ses bénéfices quand le marché y arrive • détails : 📲 lien en bio 🎁'
      : /ENTR/.test(s) ? '🔮 ENTRÉE : j\'attends la clôture dans le sens du plan, dans la zone • SCALP : 1 min ET 3 min • DAY : 5 min • SWING : 1 h • pas d\'entrée avant • 📲 lien en bio 🎁'
      : /RETOURN|ZONE/.test(s) ? '🔄 ZONE DE RETOURNEMENT : si le marché clôture de l\'autre côté, le scénario s\'inverse • le coach te prévient • 📲 lien en bio 🎁'
      : '👀 Ligne du plan • explication complète et niveaux précis : 📲 lien en bio 🎁';
  }
  function couleurLigne(t) { const h = String(t).slice(0, 28); return /\bSL\b|STOP/.test(h) ? 'sl' : /TP/.test(h) ? 'tp' : /ENTR/.test(h) ? 'alerte' : 'membre'; }   // la couleur suit le DÉBUT du texte (le nom de la ligne)
  function texteLigne(t) { return String(t || '').replace(/[━─]+/g, ' ').replace(/\s*\n+\s*/g, ' • ').replace(/(\s•\s)+/g, ' • ').replace(/^\s*•\s*|\s*•\s*$/g, '').trim(); }
  function masquerNiveaux(t) {
    const w = document.createTreeWalker(t, NodeFilter.SHOW_TEXT);
    const prix = /(?<![\p{L}\d])\d{1,3}(?:[ \u00a0.,]\d{3})+(?!\d)(?:[.,]\d+)?|(?<![\p{L}\d])\d+[.,]\d+|(?<![\p{L}\d])(?<!\/\s?)\d{3,}(?!\d)(?!\s?\/\s?100(?!\d))/gu;   // prix seulement : jamais TP1, 1 min, 50 %, ni un score 67/100 ou 100/100
    let n;
    while ((n = w.nextNode())) { const v = n.nodeValue; const r = v.replace(prix, '❓'); if (r !== v) n.nodeValue = r; }
  }
  const obs = new MutationObserver(() => {
    document.querySelectorAll('[class*="common-tooltip-"][class*="common-tooltip--"]').forEach(t => {
      const txt = t.innerText || '';
      const tableau = explicationTableau(txt);   // v12.2.45 : cases unités et statut expliquées ligne par ligne
      if (!tableau && !/[━]|ENTRÉE|SL|TP|ZONE|RETOURNEMENT|CONFIRMATION/.test(txt)) return;
      // Infobulle TradingView conservée : l'explication reste visible au survol, mais les prix sont masqués (❓)
      // pour que la capture TikTok ne montre jamais un niveau privé. La bande garde son teaser sans niveau.
      masquerNiveaux(t);
      if (tableau) { tsExpliquer(tableau); return; }   // le tableau n'utilise jamais le teaser ENTRÉE / SL / TP (faux messages sur les cases)
      const ligne = texteLigne(txt), now = Date.now();
      if (ligne && now - (vuTT[ligne] || 0) > 45000 && now - (window.__alignExpl || 0) > 5000) { vuTT[ligne] = now; montrer(teaserLigne(ligne), false, 2, couleurLigne(ligne)); }
    });
  });
  obs.observe(document.body, { childList: true, subtree: true });

  // ───── v5.5 : LE SPECTACLE — la bande regarde l'écran elle-même ─────
  // Elle lit les bougies affichées (marché + unité de la vue) et anime le live : accélération, cassure, gros volume,
  // compte à rebours de clôture, tendance, cœurs qui montent. JAMAIS un prix ni un niveau, jamais le mot Telegram :
  // juste le spectacle + « lien en bio ». Les vraies infos précises restent dans le privé (bot).
  const cssShow = document.createElement('style');
  cssShow.textContent = `
  #align-show{position:fixed;z-index:10001;pointer-events:none;display:none;align-items:center;gap:14px;padding:10px 26px;
    border-radius:18px;font:900 40px/1.1 system-ui,Segoe UI,Arial,sans-serif;color:#fff;white-space:nowrap;
    text-shadow:0 3px 6px rgba(0,0,0,.55);box-shadow:0 8px 30px rgba(0,0,0,.55);transform:translateX(-50%)}
  #align-show.go{display:flex;animation:showPop 2.8s cubic-bezier(.2,1.4,.4,1) forwards}
  #align-show.bas{background:linear-gradient(90deg,#ff1744,#ff6d00)} #align-show.haut{background:linear-gradient(90deg,#00c853,#00e5ff);color:#000;text-shadow:none}
  #align-show.neutre{background:linear-gradient(90deg,#8a2be2,#ff2d95)}
  #align-show .emo{font-size:54px;animation:showBat .5s ease-in-out infinite alternate}
  @keyframes showPop{0%{opacity:0;transform:translateX(-50%) scale(.3)}15%{opacity:1;transform:translateX(-50%) scale(1.12)}
    25%{transform:translateX(-50%) scale(1)}85%{opacity:1}100%{opacity:0;transform:translateX(-50%) scale(.9) translateY(-14px)}}
  @keyframes showBat{from{transform:scale(1)}to{transform:scale(1.25)}}
  #align-cadre{position:fixed;z-index:9998;pointer-events:none;border-radius:8px;opacity:0}
  #align-cadre.go{animation:cadreFlash 1.6s ease-out 2}
  @keyframes cadreFlash{0%{opacity:0}20%{opacity:1}100%{opacity:0}}
  #align-chrono{position:fixed;z-index:10001;pointer-events:none;display:none;flex-direction:column;align-items:center;
    padding:8px 18px;border-radius:16px;background:rgba(0,0,0,.72);border:3px solid #ffd400;color:#ffd400;
    font:900 46px/1 system-ui,Segoe UI,Arial,sans-serif;text-align:center}
  #align-chrono small{font:800 17px/1.3 system-ui,Segoe UI,Arial,sans-serif;color:#fff;animation:chronoClignote .8s steps(2,start) infinite}
  @keyframes chronoClignote{to{visibility:hidden}}
  #align-chrono.urgent{border-color:#ff2d95;color:#ff2d95;animation:showBat .4s ease-in-out infinite alternate}
  .align-coeur{position:fixed;z-index:9997;pointer-events:none;font-size:38px;animation:coeurMonte 3.2s ease-out forwards}
  @keyframes coeurMonte{0%{opacity:0;transform:translate(0,0) scale(.5)}15%{opacity:1}
    100%{opacity:0;transform:translate(var(--dx),-340px) scale(1.3) rotate(var(--rot))}}`;
  document.head.appendChild(cssShow);
  const cadre = document.createElement('div'); cadre.id = 'align-cadre'; document.body.appendChild(cadre);
  const chrono = document.createElement('div'); chrono.id = 'align-chrono'; document.body.appendChild(chrono);

  function nomMarche() {
    const s = String((chart() && chart().symbol()) || '');
    return /BTC/i.test(s) ? '🟠 BTC' : /XAU|GOLD/i.test(s) ? '🥇 GOLD' : '📊 ' + s.split(':').pop();
  }
  function barres(n) {
    try {
      const b = chart()._chartWidget.model().mainSeries().bars(), fin = b.lastIndex(), out = [];
      for (let i = Math.max(b.firstIndex(), fin - (n || 60) + 1); i <= fin; i++) { const v = b.valueAt(i); if (v) out.push(v); }
      return out;                                   // [temps, ouverture, haut, bas, clôture, volume]
    } catch (e) { return []; }
  }
  // v5.5 (demande d'Adel) : le spectacle passe DANS la bande, en défilant comme les autres infos (rouge = ça baisse, vert = ça monte)
  function pop(emo, texte, sens, suite) {
    montrer(emo + ' ' + texte + (suite ? ' • ' + suite : ''), false, 1, sens === -1 ? 'bas' : sens === 1 ? 'haut' : 'membre');
  }
  function lueur(sens) {
    try {
      const r = zoneGraphique(), col = sens === -1 ? '#ff1744' : sens === 1 ? '#00e676' : '#ff2d95';
      Object.assign(cadre.style, { left: r.left + 'px', top: r.top + 'px', width: (r.width - 70) + 'px', height: (r.height || 600) + 'px',
        boxShadow: 'inset 0 0 60px 12px ' + col, border: '4px solid ' + col });
      cadre.classList.remove('go'); void cadre.offsetWidth; cadre.classList.add('go');
    } catch (e) {}
  }
  // v6.9 (demande d'Adel) : plus de petits émojis qui s'envolent (on ne comprend pas ce que c'est) → UNE punchline pro
  // dans une pastille qui monte doucement, en français avec l'anglais dessous. Le contexte choisit la phrase.
  // v7.0 (demande d'Adel) : quand le marché se réveille, on remercie les tapotements avec un petit mot qui fait sourire (jamais 2 fois le même d'affilée) ;
  // quand le prix arrive sur une zone clé : « rentrer ou couper ? » + abonne-toi, lien en bio (jamais de prix ni TP/SL sur la bande).
  const PUNCH = [
    [/🌊/, ['🌊 Ça plonge, accrochez-vous !', '🌊 It\'s diving, hold on tight!'], ['🎢 Descente express, qui est à bord ?', '🎢 Express drop, who\'s on board?'], ['🌊 Ça coule fort, tapote si t\'es dedans 👆', '🌊 Sinking hard, tap if you\'re in 👆']],   // v10.7
    [/🚀/, ['🚀 Ça décolle, accrochez-vous !', '🚀 Lift-off, hold on tight!'], ['🚀 La fusée est partie 😎 qui est à bord ?', '🚀 The rocket took off 😎 who\'s on board?'], ['🚀 Ça part fort, tapote si t\'es dedans 👆', '🚀 It\'s flying, tap if you\'re in 👆']],   // v10.5
    [/😄/, ['😄 Le sourire de ceux qui ont attendu le feu vert', '😄 The smile of those who waited for the green light'], ['😄 Ça fait plaisir à voir, la team !', '😄 Love to see it, team!']],
    [/💥/, ['🎯 Objectif atteint d\'un coup !', '🎯 Target hit in one go!'], ['🚀 Objectif pris, la team encaisse !', '🚀 Target taken, the team cashes in!'], ['🔥 On a encaissé, c\'est le feu', '🔥 Cashed in, it\'s fire']],
    // v7.4 : position en cours dans le bon sens → on fait sourire (sans prix)
    [/😊/, ['😊 Vous êtes contents ? Je vous demande rien…', '😊 Happy? I ask for nothing…'], ['🙏 Juste tapoter l\'écran et partager', '🙏 Just tap the screen and share'], ['😄 Ça roule pour la team ALIGN', '😄 Smooth ride for team ALIGN']],
    [/😏/, ['😏 Je plains ceux en contre-tendance…', '😏 Feeling sorry for the counter-trend crowd…'], ['💪 On continue dans le sens du marché', '💪 We keep riding the trend'], ['🤭 Pendant ce temps, à contre-sens…', '🤭 Meanwhile, the wrong-way crowd…']],
    // v7.3 : le graphique « parle » quand le coach annonce une zone (🔮 approche, 🧱 / 🛏 contact)
    [/🔮/, ['🔮 Ça va tester !', 'Testing soon!'], ['👀 Zone en approche', 'Zone incoming'], ['🎯 Le marché vise une zone', 'Market eyeing a zone']],
    [/🧱|🛏/, ['🧱 Ça bute !', 'Hitting a wall!'], ['🎯 Zone touchée', 'Zone touched'], ['😮 Contact !', 'Contact!']],
    // v7.1 : objectif de protection touché → un smiley triste qui relativise (jamais le mot SL ni de prix sur la bande)
    [/😢/, ['😢 Pas cette fois…', 'Not this time…'], ['😔 Ça arrive, on se refait 💪', 'It happens, we bounce back 💪'],
      ['🥲 Le marché a gagné cette manche', 'The market won this round'], ['🧠 Le bot apprend de chaque trade', 'The bot learns from every trade'],
      ['🙃 C\'est pas grave, on le récupère', 'No big deal, we\'ll get it back']],
    [/⏰/, ['⏰ Vos tapotements ont réveillé le marché 😄', 'Your taps woke up the market'], ['👆 Continuez de tapoter, ça le réveille 😜', 'Keep tapping, it wakes it up'],
      ['😳 Le marché s\'est réveillé !', 'The market just woke up!'], ['⚡ La team ALIGN a remis le courant 😎', 'Team ALIGN turned the power back on'],
      ['🥁 Ça bouge enfin ! Merci les tapoteurs 😁', 'Finally moving! Thanks, tappers'], ['☕ Le marché a bu son café 😅', 'The market had its coffee'],
      ['🔔 Debout là-dedans ! 🤣', 'Wakey wakey! 🤣'], ['😏 Vous l\'avez secoué !', 'You shook it up 😏']],
    [/🤔/, ['🤔 Rentrer ou couper ? 😏', 'In or out? • abonne-toi / follow : lien en bio 🎁'], ['👀 Tu dois couper ta position ? 😬', 'Cut or hold? • abonne-toi / follow : lien en bio 🎁'],
      ['🎯 Rentrer maintenant ou attendre ? 🤫', 'Enter now or wait? • abonne-toi / follow : lien en bio 🎁'], ['😅 Garder ou couper ? Le coach sait 😉', 'Hold or cut? The coach knows • lien en bio 🎁']],
    [/🪤|🎣|🪶/, ['🪤 Piège en cours', 'Trap in progress'], ['🎣 Qui va mordre ?', 'Who takes the bait?']],
    [/🐋|💰/, ['🐋 Les baleines arrivent', 'Whales incoming'], ['👀 Gros volume', 'Big volume']],
    [/📉|🔴|🌊/, ['📉 La pression vend', 'Sellers in control'], ['🔴 Ça pousse en bas', 'Pushing lower']],
    [/🙏/, ['🙏 Merci pour le boost !', '🙏 Thanks for the boost!'], ['🚀 Le live décolle grâce à toi', '🚀 The live takes off thanks to you'], ['💜 Toi t\'es un vrai', '💜 You\'re a real one']],
    // v8.0 : on fait parler le public (commentaires)
    [/💬/, ['💬 Tu rentres ou t\'attends ?', '💬 In or wait?'], ['😏 Envie de rentrer là ?', '😏 Tempted to jump in?'], ['📝 Ça monte ou ça descend ? Commente !', '📝 Up or down? Comment!'], ['🎯 Le plan est déjà prêt 😉', '🎯 The plan is already set 😉']],
    [/📈|🟢|🚀/, ['📈 Les acheteurs poussent', 'Buyers in control'], ['🟢 Ça pousse en haut', 'Pushing higher']],
    [/📲|🔌|📡|🧠/, ['📲 Connecté en temps réel', '📲 Connected in real time'], ['📡 En direct sur ton portable', '📡 Live on your phone']],
    [/🔄/, ['🔄 Changement de programme !', '🔄 Change of plan!'], ['🧭 On suit le marché', '🧭 We follow the market']],
    [/🏦/, ['🏦 Les gros sont là', '🏦 Big players here'], ['👀 Zone des gros', '👀 Smart-money zone']],
    [/🧲/, ['🧲 Le marché comble le trou', '🧲 Filling the gap'], ['👀 Zone aimant', '👀 Magnet zone']],
    // v7.6 (demande d'Adel) : on nargue avec humour quand une annonce se prépare (pro, sûr de lui)
    [/📢/, ['📢 Annonce à venir… 😏', '📢 Announcement coming… 😏'], ['🤫 Le coach sait déjà où ça va', '🤫 The coach already knows'], ['😎 Toi tu regardes, eux ils sont prévenus', '😎 You watch, they get the alert'], ['🧐 Décision prise. Lien en bio', '🧐 Decision made. Link in bio'], ['🧘 Attends le feu vert, ne cours pas après le prix', '🧘 Wait for confirmation, never chase price'], ['⏳ Une entrée arrive peut-être, on attend la confirmation', '⏳ A setup may be coming; wait for confirmation']],
    [/↩️/, ['↩️ Rebond sur zone clé', 'Bounce on key zone'], ['👀 Réaction du marché', 'Market reaction']],
    [/👆/, ['👆 Tapote, le marché dort encore 😴', '👆 Tap, the market is still asleep 😴'], ['😅 Pas d\'entrée ? Tapote en attendant', '😅 No entry yet? Tap meanwhile'], ['🫵 Toi là, tapote un peu 😄', '🫵 Hey you, give it a tap 😄']],
    [/./, ['❤️ Tapote l\'écran', 'Tap the screen'], ['🔔 Abonne-toi', 'Follow'], ['💪 La team ALIGN', 'Team ALIGN'], ['🎯 Reste concentré', 'Stay focused']]
  ];
  const cssPunch = document.createElement('style');
  cssPunch.textContent = `.align-punch{position:fixed;z-index:9997;pointer-events:none;padding:10px 22px;border-radius:999px;text-align:center;white-space:normal;max-width:min(430px,62vw);box-sizing:border-box;
    background:linear-gradient(90deg,#ff2d95,#8a2be2,#1e90ff);color:#fff;font:900 30px/1.15 system-ui,Segoe UI,Arial,sans-serif;
    box-shadow:0 6px 18px rgba(0,0,0,.45);text-shadow:0 2px 3px rgba(0,0,0,.4);animation:punchMonte 7.9s ease-out forwards}
  .align-punch.en{background:linear-gradient(90deg,#0d47a1,#1e88e5,#00bcd4)}
  #align-bande .flash.en{filter:hue-rotate(35deg) saturate(1.15)}
  .align-punch .emo{display:inline-block;animation:emoDanse .45s ease-in-out infinite alternate}
  @keyframes emoDanse{0%{transform:rotate(-14deg) scale(1)}100%{transform:rotate(14deg) scale(1.3)}}
  .align-punch small{display:block;font:700 17px/1.2 system-ui,Segoe UI,Arial,sans-serif;opacity:.9}
  @keyframes punchMonte{0%{opacity:0;transform:translateY(20px) scale(.7)}15%{opacity:1;transform:translateY(0) scale(1.05)}
    25%{transform:scale(1)}80%{opacity:1}100%{opacity:0;transform:translateY(-12px)}}
  /* v7.6 (demande d'Adel) : on a l'impression de PARLER avec le marché : bulle de BD qui pointe vers le prix, le texte s'écrit */
  .align-punch{border-radius:22px;animation:punchMonte 7.9s ease-out forwards,bulleRespire 1.6s ease-in-out .9s infinite alternate}
  .align-punch .qui{display:block;font:900 15px/1.2 system-ui,Segoe UI,Arial,sans-serif;letter-spacing:1px;opacity:.95;margin-bottom:2px}
  .align-punch .txt{display:inline-block;animation:sEcrit 1.1s steps(26,end) both}
  @keyframes sEcrit{from{clip-path:inset(0 100% 0 0)}to{clip-path:inset(0 0 0 0)}}
  @keyframes bulleRespire{from{filter:brightness(1)}to{filter:brightness(1.18)}}
  .align-punch::after{content:'';position:absolute;right:var(--q,60px);border:14px solid transparent}
  .align-punch.dessus::after{top:100%;border-top-color:#1e90ff}
  .align-punch.dessous::after{bottom:100%;border-bottom-color:#1e90ff}
  .align-punch.en.dessus::after{border-top-color:#00bcd4} .align-punch.en.dessous::after{border-bottom-color:#00bcd4}
  .align-ping{position:fixed;z-index:9996;pointer-events:none;width:26px;height:26px;margin:-13px 0 0 -13px;border-radius:50%;
    border:4px solid #ffd400;box-shadow:0 0 18px #ffd400;animation:pingPrix 1.1s ease-out 3 forwards}
  @keyframes pingPrix{0%{transform:scale(.4);opacity:1}100%{transform:scale(2.6);opacity:0}}`;
  cssPunch.textContent += `
  html.align-cache #align-bande,html.align-cache .align-punch,html.align-cache .align-ping,html.align-cache #align-chrono,html.align-cache #align-show,html.align-cache #align-cadre{visibility:hidden!important}`;   // v7.9
  document.head.appendChild(cssPunch);
  let punchN = 0, punchTok = 0;   // v7.5 : l'anglais d'une ancienne pastille n'efface plus la nouvelle
  // v7.5 (demande d'Adel) : sens de la pastille = celui de l'info (📉 baisse → en HAUT, 📈 hausse → en BAS), sinon la pente récente
  function sensPastille(cle) {
    if (/📉|🔴|🌊|😢|🚨/.test(cle)) return -1; if (/📈|🟢|🚀|💥|😊/.test(cle)) return 1;
    try { const B = barres(10); return B[B.length - 1][4] >= B[0][4] ? 1 : -1; } catch (e) { return 1; }
  }
  // v7.6 (demande d'Adel) : la pastille se met DANS la zone du prix (pas sur le côté, coupé sur téléphone) :
  // ça baisse → juste AU-DESSUS du prix (les bougies descendent), ça monte → juste EN DESSOUS ; jamais sur le chrono ni sur une autre info
  function pointPrix() {
    try { const r = zoneGraphique(), ser = chart()._chartWidget.model().mainSeries(), ps = ser.priceScale(), fv = ser.firstValue(), b = ser.bars();
      const last = b.valueAt(b.lastIndex()); let x = null;
      try { x = r.left + chart()._chartWidget.model().timeScale().indexToCoordinate(b.lastIndex()); } catch (er) {}
      return { x: isFinite(x) ? x : r.left + r.width - 220, y: r.top + ps.priceToCoordinate(last[4], fv) }; } catch (e) { return null; }
  }
  function chevauche(a, b) { return a.left < b.right + 8 && a.right > b.left - 8 && a.top < b.bottom + 8 && a.bottom > b.top - 8; }
  function placerPastille(e, sens) {
    const r = zoneGraphique(), H = r.height || 600, w = e.offsetWidth, h = e.offsetHeight, haut = r.top + 96, bas = r.top + H - 250 - h;   // v12.2.9 : réserve 250 px pour le tableau de bord des unités (la bulle ne le recouvre plus)
    const P = pointPrix();
    let left = Math.max(r.left + 10, r.left + r.width - 70 - w - 14);
    if (P && P.x > r.left + 60 && P.x < r.left + r.width - 70) left = Math.max(r.left + 10, Math.min(P.x - w + 70, r.left + r.width - 70 - w - 14));   // la pointe vise la dernière bougie
    let top = P ? (sens < 0 ? P.y - 46 - h : P.y + 46) : (sens < 0 ? haut : bas);
    if (top < haut) top = P ? P.y + 46 : haut; if (top > bas) top = P ? P.y - 46 - h : bas;   // pas de place d'un côté → de l'autre côté du prix
    if (e.dataset.bas) { top = bas; left = Math.max(r.left + 10, r.left + r.width - 70 - w - 14); }   // v8.1 (demande d'Adel) : motivation = en bas, juste au-dessus du tableau des unités, côté prix
    top = Math.max(haut, Math.min(top, bas));
    const obst = [chrono, document.getElementById('align-show')].filter(o => o && getComputedStyle(o).display !== 'none').map(o => o.getBoundingClientRect());
    for (let k = 0; k < 4; k++) { const box = { left, right: left + w, top, bottom: top + h }, o = obst.find(c => chevauche(box, c)); if (!o) break;
      top = sens < 0 ? o.top - h - 10 : o.bottom + 10; if (top < haut || top > bas) { left = Math.max(r.left + 10, o.left - w - 12); top = Math.max(haut, Math.min(top, bas)); } }
    e.style.left = left + 'px'; e.style.top = top + 'px';
    const dessus = P ? top + h / 2 < P.y : sens < 0; e.classList.toggle('dessus', dessus); e.classList.toggle('dessous', !dessus);
    if (P) e.style.setProperty('--q', Math.max(18, Math.min(w - 46, left + w - P.x - 14)) + 'px');
  }
  function ping() {   // v7.6 : un cercle jaune « bat » sur le prix quand le marché parle
    const P = pointPrix(); if (!P) return; document.querySelectorAll('.align-ping').forEach(x => x.remove());
    const d = document.createElement('div'); d.className = 'align-ping'; d.style.left = P.x + 'px'; d.style.top = P.y + 'px'; document.body.appendChild(d); setTimeout(() => d.remove(), 3500);
  }
  // v7.8 : langue de la bande du haut en ce moment (l'info qui défile, sinon la phrase d'accueil au milieu de la bande)
  function langueBande() {
    try { if (bande.classList.contains('on')) return flash.classList.contains('en') ? 'en' : 'fr';
      const b = bande.getBoundingClientRect(), cx = b.left + b.width * 0.35;
      for (const sp of piste.children) { const q = sp.getBoundingClientRect(); if (q.left <= cx && q.right >= cx) return sp.classList.contains('en') ? 'en' : 'fr'; } } catch (e) {}
    return 'fr';
  }
  // v9.3 (demande d'Adel) : « LE GRAPH BALANCE » pas clair → titres drôles et liés au marché, qui changent à chaque bulle (jamais de sens ni de prix)
  const TITRES_PUNCH = [
    ['🕵️ LE GRAPHIQUE A REPÉRÉ UN TRUC', '🕵️ THE CHART SPOTTED SOMETHING'],
    ['🐋 LES BALEINES SE RÉVEILLENT', '🐋 THE WHALES ARE WAKING UP'],
    ['🍿 SORS LE POP-CORN, LE MARCHÉ JOUE', '🍿 GRAB THE POPCORN, THE MARKET IS ON'],
    ['🕯️ LES BOUGIES ONT UN TRUC À TE DIRE', '🕯️ THE CANDLES HAVE SOMETHING TO SAY'],
    ['☕ PAUSE CAFÉ ? PAS POUR LE MARCHÉ', '☕ COFFEE BREAK? NOT FOR THE MARKET'],
    ['🎢 ACCROCHE TA CEINTURE', '🎢 FASTEN YOUR SEATBELT'],
    ['📢 FLASH DU MARCHÉ', '📢 MARKET FLASH'],
    ['🧲 LE PRIX CHERCHE LA LIQUIDITÉ', '🧲 PRICE IS HUNTING LIQUIDITY'],
  ];
  let titreN = 0;
  function coeurs(n, liste, sensForce, commentaireIA, commentaireIAEN) {
    try {
      const cle = (liste || []).join(''), g = PUNCH.find(x => x[0].test(cle)) || PUNCH[PUNCH.length - 1];
      const [fr, en] = g[1 + (punchN++ % (g.length - 1))], tok = ++punchTok;
      const e = document.createElement('div'); e.className = 'align-punch';
      if (g === PUNCH[PUNCH.length - 1] || /😊|😏|⏰|👆|🙏|💬|📢/.test(cle)) e.dataset.bas = '1';   // v8.1 : pastille de motivation → en bas vers le tableau de bord
      // v7.8 (demande d'Adel) : la pastille parle la MÊME langue que la bande du haut (FR avec FR, EN avec EN) pour éviter les confusions
      const parts = (txt, defEmo) => { const m = txt.split(' '); const em = /^\p{Extended_Pictographic}/u.test(m[0]) ? m.shift() : defEmo; return [em, m.join(' ')]; };
      const [emoFr, txtFr] = commentaireIA ? parts(commentaireIA, '🧠') : parts(fr, '💬'), [emoEn, txtEn] = commentaireIAEN ? parts(commentaireIAEN, emoFr) : parts(en, emoFr);
      let lgCour = null; titreN++;
      const affiche = lg => { lgCour = lg; e.classList.toggle('en', lg === 'en'); const [em, tx] = lg === 'en' ? [emoEn, txtEn] : [emoFr, txtFr];
        e.innerHTML = '<span class="qui">' + TITRES_PUNCH[titreN % TITRES_PUNCH.length][lg === 'en' ? 1 : 0] + '</span><span class="emo">' + esc(em) + '</span> <span class="txt">' + esc(tx) + '</span>';
        e.style.animation = 'none'; void e.offsetWidth; e.style.animation = ''; };
      document.querySelectorAll('.align-punch').forEach(x => x.remove());
      affiche(langueBande()); document.body.appendChild(e);
      const sensP = sensForce || sensPastille(cle); placerPastille(e, sensP); ping();
      const debut = Date.now(), veille = setInterval(() => { try {
        if (tok !== punchTok || Date.now() - debut > 16000) { clearInterval(veille); e.remove(); return; }
        const lg = langueBande(); if (lg !== lgCour) { affiche(lg); placerPastille(e, sensP); } } catch (er) { clearInterval(veille); } }, 700);
    } catch (e) {}
  }
  function choisirPlateforme(v) { PLATEFORME = v; try { localStorage.setItem('alignPlateforme', v); } catch (e) {} remplir(); }
  // v6.7 : marché ennuyant → une grosse tête qui bâille traverse l'écran (😴 ↔ 🥱), puis des cœurs
  const cssEnnui = document.createElement('style');
  cssEnnui.textContent = `#align-ennui{position:fixed;z-index:10002;pointer-events:none;font-size:120px;animation:ennuiPasse 6s ease-in-out forwards}
  @keyframes ennuiPasse{0%{transform:translateX(0) rotate(-8deg);opacity:0}10%{opacity:1}50%{transform:translateX(var(--w)) rotate(8deg) scale(1.15)}
    90%{opacity:1}100%{transform:translateX(calc(var(--w) * 2)) rotate(-8deg);opacity:0}}`;
  document.head.appendChild(cssEnnui);
  function teteEnnui() {
    try {
      const r = zoneGraphique(), e = document.createElement('div'); e.id = 'align-ennui'; e.textContent = '🥱';
      e.style.left = (r.left + 20) + 'px'; e.style.top = (r.top + (r.height || 700) * 0.35) + 'px';
      e.style.setProperty('--w', ((r.width - 260) / 2) + 'px');
      document.getElementById('align-ennui')?.remove(); document.body.appendChild(e);
      let n = 0; const t = setInterval(() => { e.textContent = (++n % 2) ? '😴' : '🥱'; }, 700);
      setTimeout(() => { clearInterval(t); e.remove(); coeurs(10, ['❤️', '👆', '💜']); }, 6000);
    } catch (e) {}
  }
  window.__ALIGN_SHOW__ = { ennui: teteEnnui, pop, lueur, coeurs, lignes: () => lignesAlign() };
  // une info du spectacle sur la bande : jamais par-dessus une vraie info du bot, et pas plus d'une par minute
  let dernierShow = 0;
  function bandeShow(txt, source) {
    if (occupe || file.length || Date.now() - dernierShow < 52000) return false;
    dernierShow = Date.now(); montrer(txt, false, 1, undefined, false, source); return true;
  }
  // v5.9 : chaque événement vu à l'écran part aussi au bot → message détaillé dans la chaîne Telegram du marché
  function codeMarche() { const s = String((chart() && chart().symbol()) || ''); return /BTC/i.test(s) ? 'BTC' : /XAU|GOLD/i.test(s) ? 'GOLD' : ''; }
  function versBot(typ, d, minutes, ligne) {
    const mk = codeMarche(); if (!mk) return;
    envoyerEcran(['EVT', mk, typ, d, minutes || '', ligne || ''].join('|'));
  }
  // v6.2 : les lignes ALIGN du graphique (ENTRÉE, SL, TP1, TP2) lues directement dans l'indicateur
  function lignesAlign() {
    const res = {};
    try {
      const mod = chart()._chartWidget.model().model();
      for (const ds of mod.dataSources()) {
        // Entry / SL / TP sont des niveaux d'exécution : seule l'instance canonique v25 fait foi.
        // Le v24 est contextuel et ne doit jamais alimenter le bandeau ni les événements Telegram.
        const titreSource = String(ds.title && ds.title());
        if (!/ALIGN MTF PRO v25/i.test(titreSource)) continue;
        const vu = new Set();
        (function walk(o, d, dansData) {
          if (!o || d > 8 || typeof o !== 'object' || vu.has(o)) return; vu.add(o);
          if (o instanceof Map) { o.forEach(v => walk(v, d + 1, dansData)); return; }
          if (dansData && typeof o.t === 'string' && typeof o.y === 'number') {
            const n = (o.t.match(/^\s*(ENTRÉE|SL|TP1|TP2)\b/) || [])[1];
            if (n && (!res[n] || o.id > res[n].id)) res[n] = { id: o.id, y: o.y, tt: o.tt || o.t };
            return;
          }
          for (const k of Object.keys(o)) walk(o[k], d + 1, dansData || k === '_primitivesDataById');
        })(ds.graphics()._primitivesCollection.dwglabels, 0, false);
      }
    } catch (e) {}
    return res;
  }

  // v7.5 (demande d'Adel) : les ZONES de l'indicateur (FVG, ORDER BLOCK) lues dans le graphique
  function zonesAlign() {
    const res = [];
    try {
      const mod = chart()._chartWidget.model().model();
      for (const ds of mod.dataSources()) {
        if (!/ALIGN/.test(String(ds.title && ds.title()))) continue;
        const vu = new Set();
        (function walk(o, d, dansData) {
          if (!o || d > 8 || typeof o !== 'object' || vu.has(o)) return; vu.add(o);
          if (o instanceof Map) { o.forEach(v => walk(v, d + 1, dansData)); return; }
          if (dansData && typeof o.y1 === 'number' && typeof o.y2 === 'number') { if (o.t) res.push({ id: o.id, t: String(o.t), hi: Math.max(o.y1, o.y2), lo: Math.min(o.y1, o.y2) }); return; }
          for (const k of Object.keys(o)) walk(o[k], d + 1, dansData || k === '_primitivesDataById');
        })(ds.graphics()._primitivesCollection.dwgboxes, 0, false);
      }
    } catch (e) {}
    return res;
  }
  function infosAlign() {   // v7.6 : les marqueurs ⓘ de l'indicateur (le plus récent de chaque sorte)
    const res = {};
    try { const mod = chart()._chartWidget.model().model();
      for (const ds of mod.dataSources()) { if (!/ALIGN/.test(String(ds.title && ds.title()))) continue; const vu = new Set();
        (function walk(o, d, dansData) { if (!o || d > 8 || typeof o !== 'object' || vu.has(o)) return; vu.add(o);
          if (o instanceof Map) { o.forEach(v => walk(v, d + 1, dansData)); return; }
          if (dansData && typeof o.t === 'string' && typeof o.y === 'number') { const e = (o.t.match(/^(✂️|↩️|✅)\s*ⓘ/) || [])[1]; if (e && (!res[e] || o.id > res[e].id)) res[e] = { e, id: o.id, y: o.y }; return; }
          for (const k of Object.keys(o)) walk(o[k], d + 1, dansData || k === '_primitivesDataById');
        })(ds.graphics()._primitivesCollection.dwglabels, 0, false); } } catch (e) {}
    return Object.values(res);
  }
  function texteZone(t, m) {
    const consommation = (String(t).match(/(\d{1,3})\s*%\s*(?:consommée|consommé)/i) || [])[1];
    const etat = consommation == null ? '' : ' • ' + consommation + '% de zone consommée';
    return /FVG/i.test(t) ? '🧲 ' + m + ' • ZONE FVG' + etat + ' : le marché est en train de combler ce déséquilibre 👀 rebond ou cassure ? 📲 en temps réel : lien en bio 🎁'
      : /ORDER|OB\b/i.test(t) ? '🏦 ' + m + ' • ORDER BLOCK' + etat + ' : la zone institutionnelle est en cours de mitigation 👀 📲 en temps réel : lien en bio 🎁'
      : '👀 ' + m + ' • ' + String(t).toUpperCase() + ' : zone clé du marché • ce qu\'elle annonce : 📲 lien en bio 🎁';
  }
  // prix sous le doigt / la souris (coordonnées de la page → prix du graphique)
  function prixA(yPage) {
    try { const r = zoneGraphique(), ser = chart()._chartWidget.model().mainSeries(), ps = ser.priceScale(), fv = ser.firstValue();
      const p = ps.coordinateToPrice(yPage - r.top, fv), p2 = ps.coordinateToPrice(yPage - r.top + 12, fv); return { p, tol: Math.abs(p - p2) }; } catch (e) { return null; }
  }
  // v7.5 : clic / tap (ou souris posée) sur une ligne ALIGN ou une zone → l'explication défile TOUT DE SUITE dans la bande + pastille
  const vuClic = {};
  function expliquerSous(xPage, yPage, clic) {
    const r = zoneGraphique(); if (xPage < r.left || xPage > r.left + r.width - 70 || yPage < r.top + 86 || yPage > r.top + (r.height || 600)) return false;
    const q = prixA(yPage); if (!q || !isFinite(q.p)) return false;
    const m = nomMarche(), LG = lignesAlign(); let cle = null, txt = null, coul = 'alerte', emo = '👀';
    for (const n of ['ENTRÉE', 'SL', 'TP1', 'TP2']) { const l = LG[n]; if (l && Math.abs(l.y - q.p) <= q.tol) { cle = 'l' + n + Math.round(l.y); txt = teaserLigne(n); coul = couleurLigne(n); emo = n.startsWith('TP') ? '🎯' : n === 'SL' ? '🧱' : '🔮'; break; } }
    // v7.6 (demande d'Adel) : les petits ⓘ du graphique (✂️ trait de décision, ↩️ retournement, ✅ confirmation) sont expliqués aussi
    if (!cle) for (const o of infosAlign()) { if (Math.abs(o.y - q.p) <= q.tol * 1.5) { cle = 'i' + o.e + Math.round(o.y); emo = o.e === '↩️' ? '🔄' : o.e === '✂️' ? '🧱' : '🔮';
      txt = o.e === '✂️' ? '✂️ ' + m + ' • TRAIT BLANC = LIGNE DE DÉCISION : c\'est la clôture 15 min de l\'autre côté qui décide du sens 👀 • une mèche ne compte pas • 📲 lien en bio 🎁'
        : o.e === '↩️' ? '↩️ ' + m + ' • LIGNE DE RETOURNEMENT : si une bougie 15 min clôture de l\'autre côté, le plan s\'inverse 🔄 • le coach te prévient • 📲 lien en bio 🎁'
        : '✅ ' + m + ' • CONFIRMATION : les petites unités doivent aller dans le même sens avant d\'entrer 👀 • 📲 lien en bio 🎁'; break; } }
    if (!cle) for (const z of zonesAlign()) { if (q.p <= z.hi + q.tol / 2 && q.p >= z.lo - q.tol / 2) { cle = 'z' + z.id; txt = texteZone(z.t, m); emo = /FVG/i.test(z.t) ? '🧲' : /ORDER/i.test(z.t) ? '🏦' : '👀'; break; } }
    if (!cle) return false;
    const now = Date.now(); window.__alignExpl = now; if (now - (vuClic[cle] || 0) < (clic ? 4000 : 45000)) return true; vuClic[cle] = now;
    montrer(txt, false, 1, coul, true); coeurs(1, [emo]); lueur(0);   // pastille : en haut si le marché baisse, en bas s'il monte
    return true;
  }
  let posDown = null, survolT = null;   // v7.7 : une ancienne bande arrêtée ne réagit plus aux clics (plus de pastilles en double)
  document.addEventListener('pointerdown', e => { posDown = { x: e.clientX, y: e.clientY, t: Date.now() }; }, { passive: true, capture: true });
  document.addEventListener('pointerup', e => { try { if (!vivant) return;
    if (!posDown || Math.hypot(e.clientX - posDown.x, e.clientY - posDown.y) > 8 || Date.now() - posDown.t > 700) return;   // un glisser n'est pas un clic
    if (e.target && e.target.closest && e.target.closest('.chart-markup-table')) expliquerSous(e.clientX, e.clientY, true);
  } catch (er) {} }, { passive: true, capture: true });
  document.addEventListener('pointermove', e => { if (!vivant || e.pointerType !== 'mouse') return; clearTimeout(survolT); const x0 = e.clientX, y0 = e.clientY;
    survolT = setTimeout(() => { try { expliquerSous(x0, y0, false); } catch (er) {} }, 600); }, { passive: true, capture: true });   // souris posée 0,6 s sur ENTRÉE / SL / TP ou une zone
  const deja = {};
  function uneFois(cle) { if (deja[cle]) return false; deja[cle] = 1; return true; }
  const PHRASES = {
        casseBas: [['🚨', 'ÇA CASSE !', ' casse le dernier plus bas 📉 • ça peut couler encore… infos en temps réel : lien en bio 🎁']],
    casseHaut: [['🚀', 'ÇA CASSE !', ' casse le dernier plus haut 📈 • ça peut décoller… infos en temps réel : lien en bio 🎁']],
    volume: [['🐋', 'LES BALEINES BOUGENT', ' : gros volume 👀 quelque chose se prépare • lien en bio 🎁']],
    hausse: ['📈 {m} veut remonter… jusqu\'où ? le coach le sait : lien en bio 🎁',
             '🟢 {m} reprend des forces 💪 le marché pourrait remonter • plus d\'infos : lien en bio 🎁',
             '🚀 Les acheteurs reviennent sur {m} 👀 la suite en temps réel : lien en bio 🎁'],
    baisse: ['📉 {m} sous pression… va-t-il couler ? réponse en temps réel : lien en bio 🎁',
             '🔴 Les vendeurs tiennent {m} 😬 ça peut encore descendre • plus d\'infos : lien en bio 🎁',
             '🌊 {m} glisse… le coach surveille chaque bougie : lien en bio 🎁'],
    // v6.1 : où est le prix (sans le donner) + le lien en bio = être BRANCHÉ au marché
    bas_zone: ['📍 {m} est posé sur une zone clé en bas 👀 rebond ou cassure ? 📲 connecte-toi au marché depuis ton portable : lien en bio 🎁',
               '🧲 {m} teste le bas de sa zone… les acheteurs vont-ils tenir ? 📡 en direct : lien en bio 🎁'],
    haut_zone: ['📍 {m} touche le haut de sa zone 👀 cassure ou rejet ? 📲 connecte-toi au marché depuis ton portable : lien en bio 🎁',
                '🧱 {m} bute sous un plafond… les vendeurs vont-ils frapper ? 📡 en direct : lien en bio 🎁'],
    milieu: ['🧭 {m} au milieu de sa zone : il cherche sa direction… le coach te dit quand ça part 📡 lien en bio 🎁',
             '⚖️ {m} en équilibre : acheteurs et vendeurs se regardent… qui va craquer ? 👀 lien en bio 🎁'],
    branche: ['📲 Ton portable connecté au marché en temps réel : chaque bougie expliquée en direct • lien en bio 🎁',
              '📡 Connecté au marché depuis ton portable : le coach lit chaque bougie avec toi • lien en bio 🎁',
              '🧠 Tu vois les bougies, le coach te dit ce qu\'elles préparent • lien en bio 🎁',
              '⚡ Ressens le marché en direct : pression, pièges, accélérations… tout est dans le lien en bio 🎁'],
    // v6.5 : marché tout calme → on parle comme un pote, selon l'heure
    calme_matin: ['☕ {m} est tout calme… va te faire un café tranquille, on te prévient quand ça bouge 📲 lien en bio 🎁',
                  '🥐 Petit-déj time : {m} se réveille doucement… le coach veille pour toi • lien en bio 🎁'],
    calme_midi: ['🍔 {m} fait la sieste… va manger un bout, le coach surveille pour toi 👀 lien en bio 🎁',
                 '🥗 Pause déj : {m} bouge pas d\'un poil… on te ping dès que ça part • lien en bio 🎁'],
    calme_aprem: ['🧃 {m} chill grave… prends une pause, le marché te fera signe 😎 lien en bio 🎁',
                  '☕ Café de l\'aprèm ? {m} est en mode tranquille… le coach reste connecté • lien en bio 🎁'],
    calme_soir: ['🍕 {m} est calme ce soir… va dîner, le coach garde un œil 👀 lien en bio 🎁',
                 '🎮 Soirée chill : {m} ne fait rien de fou… on te prévient si ça s\'énerve • lien en bio 🎁'],
    calme_nuit: ['😴 Il est tard et {m} dort à moitié… va te reposer, le coach veille 🌙 lien en bio 🎁',
                 '🌙 {m} roupille… recharge les batteries, le marché sera encore là demain 💤 lien en bio 🎁'],
    // v7.7 (demande d'Adel) : marché calme = on taquine poliment, style jeune
    ennui: ['👀 Au lieu de regarder sans rien faire… le marché n\'a pas encore de point d\'entrée 😅 tapote l\'écran pour le réveiller 👆 • lien en bio 🎁',
            '😎 Pas d\'entrée pour l\'instant : la team patiente… toi tu tapotes, nous on surveille 😉 • lien en bio 🎁',
            '🥱 Pfff… on s\'ennuie, {m} est trop calme 😴 pense à tapoter l\'écran ❤️ et à t\'abonner • lien en bio 🎁',
            '😴 Marché ennuyant sur {m}… allez, tapote l\'écran pour le réveiller 👆❤️ et abonne-toi • lien en bio 🎁'],
    // v8.0 (demande d'Adel) : on pousse les gens à commenter, avec des vannes différentes
    commente: ['💬 À toi de jouer : {m} va MONTER 📈 ou DESCENDRE 📉 ? Écris-le en commentaire, on verra qui a raison 😏 • lien en bio 🎁',
               '📝 Sondage express : {m} ⬆️ ou ⬇️ dans 15 min ? Commente « haut » ou « bas » 👇 • lien en bio 🎁',
               '🧠 Les meilleurs pronostics en commentaire… {m} continue ou retrace ? Montre que t\'as le flair 😎 • lien en bio 🎁',
               '😂 Celui qui devine la prochaine bougie de {m} gagne… notre respect éternel 🙏 commente ! • lien en bio 🎁'],
    range: ['😴 {m} se compresse… avant le gros mouvement ? ⚡ tiens-toi prêt • lien en bio 🎁',
            '🧲 {m} hésite… la prochaine clôture peut tout décider ⏱ lien en bio 🎁']
  };
  // Commentaire factuel du graphique : tendance de fond, respiration récente, compression et volume.
  // Aucun prix ni niveau n'est prononcé ; la voix et la bande racontent la même lecture.
  function commentaireMarcheEnDirect(B, moyR, moyV, m) {
    if (!Array.isArray(B) || B.length < 25) return null;
    const c = B.slice(-12).map(x => Number(x[4]));
    const fond = c[c.length - 1] - c[0];
    const recent = c[c.length - 1] - c[c.length - 4];
    const seuil = Math.max(moyR * 0.35, 1e-9);
    const dFond = Math.abs(fond) <= seuil ? 0 : Math.sign(fond);
    const dRecent = Math.abs(recent) <= seuil * 0.45 ? 0 : Math.sign(recent);
    const rangeRecent = B.slice(-4).reduce((a, x) => a + Math.max(0, x[2] - x[3]), 0) / 4;
    const rangeAvant = B.slice(-20, -4).reduce((a, x) => a + Math.max(0, x[2] - x[3]), 0) / 16;
    const hh = Math.max(...B.slice(-20).map(x => x[2]));
    const ll = Math.min(...B.slice(-20).map(x => x[3]));
    const pos = (B[B.length - 1][4] - ll) / Math.max(hh - ll, 1e-9);
    const volume = B[B.length - 1][5] || 0;
    const volumeFort = moyV > 0 && volume >= 1.8 * moyV;
    // Bougie en cours (anticipation provisoire) : définie ici, car cette fonction ne recevait que B.
    const cur = B[B.length - 1], prev = B.slice(-21, -1);
    const niveauBas = Math.min(...prev.map(x => x[3]));
    const niveauHaut = Math.max(...prev.map(x => x[2]));
    const corpsAbs = Math.abs(cur[4] - cur[1]);
    const mecheBasse = Math.min(cur[1], cur[4]) - cur[3];
    const mecheHaute = cur[2] - Math.max(cur[1], cur[4]);
    const seuilSweep = Math.max(moyR * 0.05, 1e-9);
    // Le graphique peut montrer une chasse en cours avant la clôture : on la décrit comme provisoire, jamais comme un signal.
    const chasseSousSupport = cur[3] < niveauBas - seuilSweep && cur[4] > niveauBas && cur[4] > cur[1]
      && mecheBasse >= Math.max(corpsAbs * 0.8, moyR * 0.08);
    const chasseAuDessus = cur[2] > niveauHaut + seuilSweep && cur[4] < niveauHaut && cur[4] < cur[1]
      && mecheHaute >= Math.max(corpsAbs * 0.8, moyR * 0.08);
    // Bougie clôturée (validation) : balayage puis réintégration confirmés sur la dernière bougie terminée.
    // C'est un indice de rejet, jamais une autorisation d'entrée à lui seul (confirmation M5/M15/H1/H4 requise).
    const terminee = B[B.length - 2], avant = B.slice(-22, -2);
    const ancienBas = Math.min(...avant.map(x => Number(x[3])));
    const ancienHaut = Math.max(...avant.map(x => Number(x[2])));
    const corpsT = Math.abs(Number(terminee[4]) - Number(terminee[1]));
    const mecheBasseT = Math.min(Number(terminee[1]), Number(terminee[4])) - Number(terminee[3]);
    const mecheHauteT = Number(terminee[2]) - Math.max(Number(terminee[1]), Number(terminee[4]));
    const balayageBas = Number(terminee[3]) < ancienBas - seuil * 0.08 &&
      Number(terminee[4]) > ancienBas && Number(terminee[4]) >= Number(terminee[1]) &&
      mecheBasseT >= Math.max(corpsT * 1.1, seuil * 0.12);
    const balayageHaut = Number(terminee[2]) > ancienHaut + seuil * 0.08 &&
      Number(terminee[4]) < ancienHaut && Number(terminee[4]) <= Number(terminee[1]) &&
      mecheHauteT >= Math.max(corpsT * 1.1, seuil * 0.12);
    // Priorité : validation clôturée > anticipation en cours > tendance.
    let lecture;
    if (balayageBas) lecture = 'La dernière bougie clôturée est passée sous un ancien creux puis a réintégré la zone avec un rejet acheteur. Possible chasse de liquidité vendeuse ; ce n’est pas encore un signal LONG, on attend la confirmation M5, M15, H1 et H4.';
    else if (balayageHaut) lecture = 'La dernière bougie clôturée est passée au-dessus d’un ancien sommet puis a réintégré la zone avec un rejet vendeur. Possible chasse de liquidité acheteuse ; ce n’est pas encore un signal SHORT, on attend la confirmation M5, M15, H1 et H4.';
    else if (chasseSousSupport) lecture = 'Possible chasse de liquidité sous un support : le prix repasse au-dessus et les acheteurs réagissent. La bougie est encore en formation ; seule sa clôture dira si le piège est confirmé.';
    else if (chasseAuDessus) lecture = 'Possible chasse de liquidité au-dessus d’une résistance : le prix repasse dessous et les vendeurs réagissent. La bougie est encore en formation ; seule sa clôture dira si le piège est confirmé.';
    else if (dFond > 0 && dRecent < 0) lecture = 'La tendance récente reste orientée à la hausse, mais les dernières bougies corrigent. Les acheteurs doivent défendre leur mouvement ; on attend une clôture avant de conclure.';
    else if (dFond < 0 && dRecent > 0) lecture = 'Le mouvement de fond reste orienté à la baisse, mais le marché tente un rebond. Les vendeurs doivent encore montrer s’ils gardent la main ; aucune anticipation.';
    else if (dFond > 0 && dRecent >= 0) lecture = 'Les acheteurs gardent l’avantage sur les dernières bougies. Je surveille si l’impulsion se prolonge ou si le marché commence à souffler.';
    else if (dFond < 0 && dRecent <= 0) lecture = 'Les vendeurs gardent la pression sur les dernières bougies. Je surveille si la baisse continue ou si les acheteurs commencent à réagir.';
    else if (rangeAvant > 0 && rangeRecent < 0.65 * rangeAvant) lecture = 'Le marché se resserre : les bougies perdent de l’amplitude et les deux camps attendent. La prochaine clôture aidera à départager acheteurs et vendeurs.';
    else lecture = 'Le marché évolue en range : acheteurs et vendeurs se neutralisent pour le moment. Je surveille une sortie confirmée plutôt que de deviner le prochain mouvement.';
    if (pos > 0.85) lecture += ' Le prix travaille le haut de sa zone récente : attention à une réaction ou à une cassure confirmée.';
    else if (pos < 0.15) lecture += ' Le prix travaille le bas de sa zone récente : attention à une réaction ou à une cassure confirmée.';
    if (volumeFort) lecture += ' Le volume est nettement supérieur à sa moyenne récente.';
    return '🎙 ' + m + ' : ' + lecture;
  }
  let tendN = 0, derniereTend = Date.now(), derniereCoach = 0, arme = null;   // horloges séparées : l'animateur ne bloque plus le commentaire du marché
  function regarder() {
    try {
      if (arme && !botAConfirme()) arme = null;             // v12.2.8 : pas de « grosse distribution / accumulation » sans confirmation du bot
      if (retour) return;                                   // un abonné a la main : on ne parle pas par-dessus
      const B = barres(40); if (B.length < 25) return;
      const cur = B[B.length - 1], prev = B.slice(-21, -1), m = nomMarche();
      const moyR = prev.reduce((a, x) => a + (x[2] - x[3]), 0) / prev.length || 1;
      const moyV = prev.reduce((a, x) => a + (x[5] || 0), 0) / prev.length || 0;
      const corps = cur[4] - cur[1], sens = corps < 0 ? -1 : 1, id = m + cur[0];
      // v7.5 (constat d'Adel : « il dit que ça va chuter et le marché explose ») : une annonce contredite par le marché est ANNULÉE tout de suite
      if (arme && (cur[4] - arme.p) * arme.d < -0.6 * (arme.r || moyR)) {
        const d = -arme.d, am = arme.m; arme = null;
        montrer('🔄 CHANGEMENT DE PROGRAMME sur ' + am + ' : le marché a changé d\'avis ' + (d === 1 ? '📈' : '📉') + ' • on suit le marché, on ne le combat pas 💪 • la suite en temps réel : lien en bio 🎁', false, 1, d === 1 ? 'haut' : 'bas', true);
        lueur(d); setTimeout(() => coeurs(1, ['🔄'], d), 1500);
        return;
      }
      const pente40 = (cur[4] - B[0][4]) / moyR;   // v7.5 : la tendance de fond (40 bougies) doit être d'accord avant d'annoncer un sens
      // 0) v6.2 : le prix arrive sur une ligne ALIGN → son explication défile dans la bande (2 fois), une fois par quart d'heure
      const LG = lignesAlign(), q15 = Math.floor(Date.now() / 900000);
      for (const n of ['TP2', 'TP1', 'SL', 'ENTRÉE']) {
        const l = LG[n]; if (!l) continue;
        const traverse = B.length > 1 && (B[B.length - 2][4] - l.y) * (cur[4] - l.y) < 0;   // v7.4 : la ligne est traversée d'un coup
        if ((Math.abs(cur[4] - l.y) < 0.3 * moyR || traverse) && uneFois('ligne' + m + n + Math.round(l.y) + q15)) {
          const tete = '👀 ' + m + ' arrive sur une zone clé';
          montrer(tete + ' • le marché prépare quelque chose 👀 pourquoi ? 📲 lien en bio 🎁', false, 2, couleurLigne(n));
          versBot('ligne', cur[4] > l.y ? 1 : -1, '', n);
          setTimeout(() => coeurs(1, ['🤔']), 3600);   // v7.0 : « rentrer ou couper ? » + lien en bio
          if (n.startsWith('TP') && !botDedans(m)) { montrer('👀 ' + m + ' a touché l\'objectif du graphique • pas de position du coach cette fois ⏳ • attends le prochain cycle : lien en bio', false, 1); }
        else if (n.startsWith('TP')) { explosionArgent(cur[4] > l.y ? -1 : 1); feuArtifice(traverse ? '🎯 OBJECTIF ATTEINT D\'UN COUP !' : '🍾 ÇA ENCAISSE !'); pluieBillets(35); setTimeout(() => coeurs(1, ['💥']), 2500); }   // v7.4 : ligne bleue touchée = champagne + billets + explosion   // v7.4 : TP traversé d'un coup = explosion   // objectif atteint : l'argent suit le sens du marché
          return;
        }
      }
      // 0b) v7.5 : le prix entre dans une zone FVG / ORDER BLOCK → explication dans la bande + pastille (une fois par quart d'heure)
      for (const z of zonesAlign()) {
        const dedans = cur[4] <= z.hi && cur[4] >= z.lo, avant = B[B.length - 2][4] > z.hi || B[B.length - 2][4] < z.lo;
        if (dedans && avant && uneFois('zone' + z.id + q15)) { montrer(texteZone(z.t, m), false, 1, 'alerte'); coeurs(1, [/FVG/i.test(z.t) ? '🧲' : '🏦'], cur[4] > B[B.length - 2][4] ? 1 : -1); lueur(0); versBot('ligne', cur[4] > B[B.length - 2][4] ? 1 : -1, '', /FVG/i.test(z.t) ? 'FVG' : 'OB'); return; }
      }
      // 0c) v8.0 (demande d'Adel) : le prix touche son dernier plus haut / plus bas alors que le plan attend ailleurs → on taquine + on fait commenter
      { const hh0 = Math.max(...prev.map(x => x[2])), ll0 = Math.min(...prev.map(x => x[3])), versHaut = (hh0 - cur[4]) < 0.4 * moyR, versBas = (cur[4] - ll0) < 0.4 * moyR;
        if (LG['ENTRÉE'] && (versHaut || versBas) && uneFois('tente' + m + q15)) {
          montrer('🤔 ' + m + (versHaut ? ' touche son dernier plus haut' : ' touche son dernier plus bas') + '… t\'as envie de rentrer là ? 😏 Ça continue ou ça retrace ? 💬 dis-le en commentaire • le scénario complet est déjà prêt : lien en bio 🎁', false, 1, 'alerte');
          setTimeout(() => coeurs(1, ['💬'], versHaut ? 1 : -1), 1500); return; } }
      // 1) bougie qui accélère (corps > 1,6× la taille moyenne) : explosion visuelle + lueur rouge/verte
      if (Math.abs(corps) > 1.6 * moyR && uneFois('acc' + id)) {
        pop(sens === -1 ? '📉' : '📈', 'ÇA ACCÉLÈRE ' + (sens === -1 ? '🔴 ' : '🟢 ') + m, sens, 'jusqu\'où ? la suite en temps réel : lien en bio 🎁'); lueur(sens); versBot('acc', sens); setTimeout(() => coeurs(1, ['⏰']), 3600);
        return;
      }
      // 2) cassure du dernier plus haut / plus bas (20 bougies) : on le montre sans donner le prix
      const hh = Math.max(...prev.map(x => x[2])), ll = Math.min(...prev.map(x => x[3]));
      if (cur[4] < ll && uneFois('cb' + id)) { pop('🚨', 'ÇA CASSE 🔴 ' + m, -1, 'dernier plus bas cassé 📉 ça peut couler encore… infos en temps réel : lien en bio 🎁'); lueur(-1); versBot('casse', -1); setTimeout(() => coeurs(1, ['⏰']), 3600); return; }
      if (cur[4] > hh && uneFois('ch' + id)) { pop('🚀', 'ÇA CASSE 🟢 ' + m, 1, 'dernier plus haut cassé 📈 ça peut décoller… infos en temps réel : lien en bio 🎁'); lueur(1); versBot('casse', 1); setTimeout(() => coeurs(1, ['⏰']), 3600); return; }
      // 3) gros volume
      if (moyV > 0 && (cur[5] || 0) > 2.5 * moyV && uneFois('vol' + id)) { pop('🐋', 'LES BALEINES BOUGENT sur ' + m, 0, 'gros volume 👀 quelque chose se prépare • lien en bio 🎁'); coeurs(8, ['🐋', '💰', '👀']); versBot('volume', sens); return; }
      // 5) v5.6 ANTICIPATION (demande d'Adel) : dire AVANT que ça accélère, avec le chrono jusqu'à la clôture 15 min
      //    pression = tendance nette + bougies qui se compressent ou prix collé au dernier plus bas/haut (la mèche va transpercer)
      const c10b = B.slice(-10).map(x => x[4]), pente10 = (c10b[9] - c10b[0]) / moyR;
      const dirT = pente10 > 0.8 ? 1 : pente10 < -0.8 ? -1 : 0;
      const comp = B.slice(-4).reduce((a, x) => a + (x[2] - x[3]), 0) / 4 < 0.75 * moyR;
      const colle = dirT === -1 ? (cur[4] - ll) < 0.6 * moyR : dirT === 1 ? (hh - cur[4]) < 0.6 * moyR : false;
      const quart = Math.floor(Date.now() / 900000), minRest = Math.max(1, Math.ceil((900 - Math.floor(Date.now() / 1000) % 900) / 60));
      const daccord = dirT && Math.sign(pente40) === dirT && Math.abs(pente40) > 1.5 && corps * dirT > -0.5 * moyR;   // v7.5 : jamais contre la tendance de fond ni contre la bougie en cours
      if (daccord && (comp || colle) && uneFois('pr' + m + quart)) {
        arme = { d: dirT, quart, m, p: cur[4], r: moyR };
        lueur(dirT); coeurs(8, dirT === -1 ? ['📉', '🌊', '⚡'] : ['📈', '🚀', '⚡']);
        pop('⏳', 'COMPTE À REBOURS sur ' + m + ' : ' + (dirT === -1 ? '🔴 GROSSE DISTRIBUTION' : '🟢 GROSSE ACCUMULATION'), dirT,
            'dans ' + minRest + ' min max ⏳ la team : abonne-toi, partage • lien en bio 🎁');
        versBot('pression', dirT, minRest); setTimeout(() => coeurs(1, ['📢'], dirT), 9000);   // v7.6 : « annonce à venir » en pastille, après la punchline
        return;
      }
      // 5b) v6.9 FEINTE : 3 bougies qui repartent contre la tendance → « beaucoup vont y laisser des plumes »
      const c3 = B.slice(-4).map(x => x[4]), contre = dirT ? (c3[3] - c3[0]) * -dirT / moyR : 0;
      if (dirT && contre > 1.0 && uneFois('fe' + m + quart)) {
        const PF = dirT === -1
          ? ['🪤 ATTENTION LA FEINTE sur ' + m + ' : le marché fait semblant de remonter… beaucoup vont acheter trop tôt et y laisser des plumes 🪶 • lien en bio 🎁',
             '🎣 ' + m + ' remonte… qui va mordre à l\'hameçon ? les gros adorent ce genre de piège 😏 • Ne te fais pas piéger : lien en bio 🎁']
          : ['🪤 ATTENTION LA FEINTE sur ' + m + ' : le marché fait semblant de chuter… beaucoup vont vendre trop tôt et y laisser des plumes 🪶 • lien en bio 🎁',
             '🎣 ' + m + ' recule… qui va mordre à l\'hameçon ? les gros adorent ce genre de piège 😏 • ne cours pas après la bougie : lien en bio 🎁'];
        montrer(PF[quart % 2], false, 2, 'alerte'); lueur(0); coeurs(8, ['🪤', '🎣', '🪶']);
        versBot('feinte', dirT, minRest);
        return;
      }
      // 6) manipulation : grosse mèche CONTRE la tendance (les gros piègent) → la vraie direction peut arriver
      const meche = dirT === -1 ? cur[2] - Math.max(cur[1], cur[4]) : dirT === 1 ? Math.min(cur[1], cur[4]) - cur[3] : 0;
      if (daccord && meche > 1.1 * moyR && uneFois('mn' + id)) {
        arme = { d: dirT, quart, m, p: cur[4], r: moyR };
        lueur(dirT);
        pop('🌀', 'MANIPULATION sur ' + m, dirT, (dirT === -1 ? 'les gros piègent les acheteurs… la belle distribution 📉' : 'les gros piègent les vendeurs… le rechargement 📈')
            + ' dans ' + minRest + ' min max ⏳ • abonne-toi, partage • lien en bio 🎁');
        versBot('manip', dirT, minRest);
        return;
      }
      // 4) toutes les ~7 min : la bande dit où le marché a l'air d'aller (sans prix) et renvoie vers le lien en bio
      // v6.1 : marché calme = on parle plus souvent (toutes les ~3 min) : direction, où est le prix, « branche-toi au marché »
      if (Date.now() - derniereTend > 55000) {   // v7.6 : spectacle +10 %
        const c10 = B.slice(-10).map(x => x[4]), pente = (c10[9] - c10[0]) / moyR, larg = (Math.max(...B.slice(-10).map(x => x[2])) - Math.min(...B.slice(-10).map(x => x[3]))) / moyR;
        const pos = (cur[4] - ll) / Math.max(hh - ll, 1e-9), tour = tendN % 4;   // v8.0 : 4e tour = on fait commenter
        // marché très calme (bougies récentes bien plus petites que d'habitude) → message « va te faire un café » selon l'heure
        const r10 = B.slice(-10).reduce((a, x) => a + (x[2] - x[3]), 0) / 10, r40 = B.reduce((a, x) => a + (x[2] - x[3]), 0) / B.length;
        const h = new Date().getHours(), calme = r10 < 0.6 * r40 && tour !== 2;
        const CAL = h < 6 || h >= 23 ? PHRASES.calme_nuit : h < 11 ? PHRASES.calme_matin : h < 14 ? PHRASES.calme_midi : h < 19 ? PHRASES.calme_aprem : PHRASES.calme_soir;
        // v8.6 (demande d'Adel) : marché calme → un VRAI trader anime le live : questions, pression gentille, « tapote », « commente »
    const narration = commentaireMarcheEnDirect(B, moyR, moyV, m);
        const L = (tendN % 4 !== 3 && narration) ? [narration] : calme ? (pos < 0.25 ? COACH.rebond : pos > 0.75 ? COACH.cassure : [COACH.anim, COACH.anim, PHRASES.ennui, CAL][tendN % 4]) : tour === 3 ? PHRASES.commente : tour === 2 ? PHRASES.branche
          : tour === 1 ? (pos < 0.2 ? PHRASES.bas_zone : pos > 0.8 ? PHRASES.haut_zone : PHRASES.milieu)
          : larg < 3.2 ? PHRASES.range : pente > 1.2 ? PHRASES.hausse : pente < -1.2 ? PHRASES.baisse : PHRASES.range;
        if (bandeShow(L[Math.floor(tendN / 3) % L.length].replace('{m}', m), undefined)) {
          if (L === PHRASES.ennui) teteEnnui();
          if (L === PHRASES.bas_zone || L === PHRASES.haut_zone) versBot('zone', L === PHRASES.bas_zone ? -1 : 1);   // la vraie réponse part dans la chaîne du marché
          derniereTend = Date.now(); tendN++;
          coeurs(8, L === PHRASES.commente ? ['💬'] : L === PHRASES.branche ? ['📲', '📡', '⚡', '🧠'] : L === PHRASES.baisse ? ['🔴', '📉', '🌊'] : L === PHRASES.hausse ? ['🟢', '📈', '🚀'] : ['👀', '❤️', '🔥']);
        }
      }
    } catch (e) {}
  }
  setTimeout(() => { barres(40).slice(-1).forEach(b => { const k = nomMarche() + b[0]; ['acc', 'cb', 'ch', 'vol'].forEach(p => deja[p + k] = 1); }); }, 1500);  // rien au démarrage
  const regardT = setInterval(regarder, 5000);

  // compte à rebours de la clôture 15 min : les 45 dernières secondes, gros chrono + « ça va se décider »
  const chronoT = setInterval(() => { try {
    const s = Math.floor(Date.now() / 1000), reste = 900 - (s % 900), r = zoneGraphique();
    const enAttente = !!arme && arme.quart === Math.floor(s / 900) && botAConfirme();   // v12.2.8 : chrono « distribution / accumulation » seulement si le bot confirme
    // v5.8 (demande d'Adel) : le chrono n'est pas là tout le temps : il surgit dans la DERNIÈRE MINUTE puis disparaît à la clôture
    // v8.5 : le bot annonce qu'une position arrive → chrono « attends le feu vert » jusqu'au verdict
    const pa = window.__ALIGN_POS__ && window.__ALIGN_POS__.fin > Date.now() ? window.__ALIGN_POS__ : null;
    if (((reste <= 45 || (enAttente && reste <= 60)) || pa) && !retour) {
      chrono.style.display = 'flex'; chrono.classList.toggle('urgent', reste <= (enAttente ? 30 : 10));
      // v6.6 : le texte clignote jusqu'à l'explosion et alterne français / anglais toutes les 3 s
      const fr = Math.floor(reste / 3) % 2 === 0;
      const lbl = enAttente
        ? (arme.d === -1 ? (fr ? '🔴 GROSSE DISTRIBUTION<br>' : '🔴 BIG SELL-OFF<br>') : (fr ? '🟢 GROSSE ACCUMULATION<br>' : '🟢 BIG ACCUMULATION<br>'))
          + (reste <= 20 ? (fr ? 'CLÔTURE EN COURS' : 'CANDLE CLOSING') : (fr ? 'attends la confirmation • lien en bio' : 'wait for confirmation • link in bio'))
        : (fr ? '⏱ CLÔTURE 15 MIN<br>ça va se décider 👀' : '⏱ 15 MIN CLOSE<br>it\'s about to decide 👀');
      const rr = pa ? Math.max(0, Math.ceil((pa.fin - Date.now()) / 1000)) : reste;
      const lbl2 = pa ? plateforme(fr ? '⚡ UNE POSITION ARRIVE<br>attends le feu vert 👉 lien en bio' : '⚡ A SETUP MAY BE COMING<br>wait for confirmation 👉 link in bio') : lbl;
      chrono.innerHTML = Math.floor(rr / 60) + ':' + String(rr % 60).padStart(2, '0') + '<small>' + lbl2 + '</small>';
      // v5.7 (demande d'Adel) : en bas à droite, côté prix, juste au-dessus du tableau de bord (TikTok coupe le haut gauche)
      // v8.3 (demande d'Adel) : le chrono se met en bas à GAUCHE du tableau, à côté de l'unité 1 min (plus jamais sur un message)
      const mq = masque.style.display === 'flex' ? masque.getBoundingClientRect() : null;
      if (!mq) { chrono.style.width = ''; chrono.style.left = (r.left + r.width - 70 - chrono.offsetWidth - 14) + 'px'; }
      // v5.7 : marché qui baisse → en haut à droite juste sous la bande (les bougies descendent, on ne les cache pas) ;
      //        marché qui monte → en bas à droite, un peu au-dessus du tableau de bord (sans le mordre)
      if (!mq) chrono.style.top = (enAttente && arme.d === -1 ? r.top + 82 : r.top + (r.height || 700) - 205 - chrono.offsetHeight) + 'px';
      // v8.5 (règle d'Adel) : chrono AU-DESSUS des colonnes 1 min / 3 min / 5 min du tableau (3 colonnes sur 11)
      else { const col3 = mq.width * 3 / 11; chrono.style.boxSizing = 'border-box'; chrono.style.width = col3 + 'px'; chrono.style.left = mq.left + 'px'; chrono.style.top = Math.max(r.top + 90, mq.top - DECALAGE_TABLEAU_PX - chrono.offsetHeight - 8) + 'px'; }
      if (reste === 45 && uneFois('cl' + s)) bandeShow('⏱ Clôture 15 min dans 45 s sur ' + nomMarche() + ' • c\'est elle qui décide 👀 • la suite en temps réel : lien en bio 🎁');
    } else if (chrono.style.display !== 'none') {
      chrono.style.display = 'none';
      const b = barres(2)[0];                              // la bougie qui vient de clôturer
      if (b && reste > 880 && arme && arme.quart === Math.floor((s - 60) / 900)) {
        // v6.0 : « ANNONCÉ » seulement si le prix a VRAIMENT bougé dans le sens annoncé depuis l'annonce (au moins ½ bougie moyenne) ;
        // sinon pas de honte : on rassure (« le marché respire, il est comme vous ») et on n'en reparle plus
        const a = arme; arme = null; const pNow = (barres(1)[0] || b)[4]; const mv = (pNow - a.p) * a.d;
        if (mv < 0.5 * (a.r || 1)) {
          versBot('respire', a.d);                 // Telegram : le verdict honnête, pour que personne ne panique
          montrer('😮‍💨 ' + a.m + ' : pas de panique • le marché respire, il est comme vous 😅 • patience, la suite en temps réel : lien en bio 🎁', true, 1, 'proche');
          return;
        }
        { feuArtifice(a.d === -1 ? '📉 ANNONCÉ !' : '📈 ANNONCÉ !'); coeurs(14);
          versBot('annonce', a.d);
      // v8.7 (demande d'Adel) : après le chrono, ça part dans le sens annoncé → « je t'avais prévenu »
      setTimeout(() => montrer('😏 JE T\'AVAIS PRÉVENU ! ' + a.m + (a.d === -1 ? ' 📉' : ' 📈') + PREVENU, false, 1, a.d === -1 ? 'bas' : 'haut', true), 9000);
      pop('✅', 'ANNONCÉ ! ' + a.m + (a.d === -1 ? ' a coulé 📉' : ' a décollé 📈'), a.d, 'la team ALIGN l\'a vu venir • abonne-toi, partage • lien en bio 🎁'); return; }
      }
      if (b && reste > 880) {
        const LG = lignesAlign(), rg = Math.max(b[2] - b[3], 1e-9);
        for (const n of ['TP2', 'TP1', 'SL', 'ENTRÉE']) {
          const l = LG[n]; if (!l || !(b[3] <= l.y && l.y <= b[2]) || Math.abs(b[4] - l.y) < 0.25 * rg) continue;
          const dr = b[4] > l.y ? 1 : -1;            // touchée puis clôture loin de la ligne = rebond / rejet
          pop('↩️', 'REBOND sur une ligne clé ' + nomMarche(), dr, 'le marché prépare quelque chose 👀 pas de panique • pourquoi ? 📲 lien en bio 🎁');
          versBot('rebond', dr, '', n); coeurs(8, ['👀', '↩️', '⚡']);
          return;
        }
      }
      if (b && reste > 880) { const v = b[4] >= b[1] ? 1 : -1; if (!occupe && !file.length) pop(v === 1 ? '🟢' : '🔴', 'BOUGIE 15 MIN CLÔTURÉE ' + (v === 1 ? '⬆️' : '⬇️') + ' ' + nomMarche(), v, 'la suite en temps réel : lien en bio 🎁'); }
    }
  } catch (e) {} }, 1000);
  // de temps en temps des cœurs qui montent : « tapote l'écran »
  const coeurT = setInterval(() => { if (!retour) coeurs(10); }, 80000);   // v7.7 : +12 %

  // v7.4 (demande d'Adel) : position en cours dans le bon sens → petits mots qui font sourire, toutes les 4 min (sans prix)
  let posK = null, posN = 0;
  // v8.9 (demande d'Adel) : pub légère pendant qu'on attend le TP, jamais de prix
  const POS_TXT = ['🔥 LA TEAM, Y\'A DU MONDE DANS LE TRAIN ? 🚂 si t\'es dedans tapote l\'écran et écris OUI 👇 • partage le live pour qu\'il reste tout en haut 🙏',
    '🚀 TU VEUX FAIRE PARTIE DE L\'AVENTURE ? viens tester GRATUITEMENT en compte démo, zéro risque 😉 • tout est dans le lien en bio 👉',
    '😎 ALIGN SUIT SON PLAN… on ne court jamais après un mouvement déjà parti 🚄 • si tu veux suivre la prochaine configuration, consulte le lien en bio',
    '😏 JE SUIS DEDANS AVEC VOUS LA TEAM ! qui est rentré avec moi ? tapote l\'écran 👆 • qui pensait que le marché allait me contredire ? 😝',
    '🍿 ALIGN EST EN POSITION, LE MARCHÉ FAIT LE SPECTACLE… vous, vous tapotez et vous partagez le live 😎 • ceux qui doutaient, on se reparle au TP 😜',
    '😇 TOUT VA BIEN, JE GÈRE… ceux qui sont rentrés sans feu vert, respirez 😂 • tapote si t\'es dans le train avec moi 🚂'];
  EN.push(['😏 JE SUIS DEDANS AVEC VOUS LA TEAM ! qui est rentré avec moi ? tapote l\'écran 👆 • qui pensait que le marché allait me contredire ? 😝', '😏 I\'M IN WITH YOU TEAM! who got in with me? tap the screen 👆 • who thought the market would prove me wrong? 😝'], ['🍿 ALIGN EST EN POSITION, LE MARCHÉ FAIT LE SPECTACLE… vous, vous tapotez et vous partagez le live 😎 • ceux qui doutaient, on se reparle au TP 😜', '🍿 ALIGN IS IN, THE MARKET PUTS ON THE SHOW… you tap and share the live 😎 • doubters, see you at the TP 😜'], ['😇 TOUT VA BIEN, JE GÈRE… ceux qui sont rentrés sans feu vert, respirez 😂 • tapote si t\'es dans le train avec moi 🚂', '😇 ALL GOOD, I\'VE GOT IT… those who jumped in without the green light, breathe 😂 • tap if you\'re on the train with me 🚂']);   // v10.4
  EN.push([POS_TXT[0], '🔥 TEAM, WHO\'S ON THE TRAIN? 🚂 if you\'re in, tap the screen and write YES 👇 • share the live to keep it on top 🙏'],
    [POS_TXT[1], '🚀 WANT TO BE PART OF THE ADVENTURE? try it FOR FREE on a demo account, zero risk 😉 • everything is in the link in bio 👉'],
    [POS_TXT[2], '😎 ALIGN FOLLOWS ITS PLAN… we never chase a move that has already happened 🚄 • to follow the next setup, see the link in bio'],
  );
  const posT = setInterval(() => { try {
    if (retour) return; const LG = lignesAlign(), E = LG['ENTRÉE'], S = LG.SL; if (!E || !S) return;
    const B = barres(3); if (!B.length) return; const p = B[B.length - 1][4], sens = S.y > E.y ? -1 : 1;
    if (sens * (p - E.y) <= 0 || !botDedans(nomMarche())) return;   // v8.5 : seulement si le bot a vraiment donné la position
    // v8.5 (demande d'Adel) : le marché suit le plan → « vous êtes rentrés ? » puis « ça continue, vous êtes contents ? » (jamais de prix)
    const kPos = Math.round(E.y); posN = posK === kPos ? posN + 1 : 0; posK = kPos;
    if (!occupe && !file.length) {
      if (posN === 0) montrer(POS_TXT[0], false, 1);
      else if (posN % 3 === 0) montrer(POS_TXT[2], false, 1);
      else if (posN % 3 === 2) montrer(POS_TXT[1], false, 1);   // v8.9 : pendant qu'on attend le TP → petite pub (sans prix)
      else montrer(POS_TXT[3 + (Math.floor(posN / 3) % 3)], false, 1);   // v10.4 (demande d'Adel) : le bot taquine, fait tapoter et partager
    }
    coeurs(1, ['😊']); setTimeout(() => coeurs(1, ['😏']), 16600);
  } catch (e) {} }, 190000);   // v7.7 : +12 %
  // v8.2 (demande d'Adel) : en live, la ligne du bas du tableau (▼ SHORT E … TP … SL …) ne montre plus les prix :
  // un cache de la même couleur se pose exactement dessus (repéré dans l'image du graphique), sens gardé, prix → « ? » + lien en bio
  const masque = document.createElement('div'); masque.id = 'align-masque'; document.body.appendChild(masque);
  cssPunch.textContent += `
  #align-masque{position:fixed;z-index:140;pointer-events:none;display:none;align-items:center;justify-content:center;gap:10px;color:#fff;
    font:900 13px/1 system-ui,Segoe UI,Arial,sans-serif;   /* v8.4 (Adel) : on garde la couleur d'origine de la ligne, comme en v8.2 (« c'était nickel »), texte un peu plus gros */white-space:nowrap;overflow:hidden;letter-spacing:.3px}
  #align-masque .cle{display:inline-block;animation:emoDanse .6s ease-in-out infinite alternate}
  /* v9.5 (demande d'Adel) : la couleur de la ligne ne doit plus trahir le sens → elle passe du rouge au vert en boucle, avec un reflet en biais */
  #align-masque.mystere{background:linear-gradient(115deg,#c62828 0%,#c62828 40%,#ffd54f 50%,#2e7d32 60%,#2e7d32 100%)!important;background-size:300% 100%!important;
    animation:mystere 2.4s ease-in-out infinite alternate}
  @keyframes mystere{from{background-position:0% 50%}to{background-position:100% 50%}}
  html.align-cache #align-masque{visibility:hidden!important}`;
  let masqueN = 0;
  function celluleSens() {
    try { const mod = chart()._chartWidget.model().model(); let res = null;
      for (const ds of mod.dataSources()) { if (!/ALIGN/.test(String(ds.title && ds.title()))) continue; const vu = new Set();
        (function walk(o, d, dansData) { if (!o || d > 8 || typeof o !== 'object' || vu.has(o) || res) return; vu.add(o);
          if (o instanceof Map) { o.forEach(v => walk(v, d + 1, dansData)); return; }
          if (dansData && typeof o.t === 'string' && typeof o.bgc === 'number') { if (/\b(SHORT|LONG)\b/.test(o.t) && /\d{3,}/.test(o.t)) res = o; return; }
          for (const k of Object.keys(o)) walk(o[k], d + 1, dansData || k === '_primitivesDataById');
        })(ds.graphics()._primitivesCollection.dwgtablecells, 0, false); }
      return res; } catch (e) { return null; }
  }
  function poserMasque() {
    try {
      // Ne jamais révéler le prix sur un raté ponctuel de lecture du canvas : conserver le dernier masque valide.
      // Au premier chargement, le masque reste naturellement caché jusqu'à la première détection fiable.
      const cel = celluleSens(); if (!cel) return;
      const A0 = ((cel.bgc >>> 24) & 255) / 255; let R0 = cel.bgc & 255, G0 = (cel.bgc >> 8) & 255, B0 = (cel.bgc >> 16) & 255;   // v8.4 : couleur parfois transparente
      const cv = document.querySelector('.chart-markup-table .chart-gui-wrapper canvas'); if (!cv) return;
      const R = cv.getBoundingClientRect(), k = cv.width / R.width, W = cv.width, y0 = Math.floor(cv.height * 0.55);
      { const f = cv.getContext('2d').getImageData(3, cv.height - 3, 1, 1).data; R0 = Math.round(A0 * R0 + (1 - A0) * f[0]); G0 = Math.round(A0 * G0 + (1 - A0) * f[1]); B0 = Math.round(A0 * B0 + (1 - A0) * f[2]); }   // mélangée avec le fond
      const d = cv.getContext('2d').getImageData(0, y0, W, cv.height - y0).data; let top = -1, bas = -1, g = 0, dr = 0;
      for (let y = cv.height - y0 - 1; y >= 0; y--) { let n = 0, mi = 1e9, ma = -1;   // v8.3 : on part du BAS (la ligne SHORT/LONG est la dernière du tableau)
        for (let x = 0; x < W; x += 2) { const j = (y * W + x) * 4; if (Math.abs(d[j] - R0) < 8 && Math.abs(d[j + 1] - G0) < 8 && Math.abs(d[j + 2] - B0) < 8) { n++; if (x < mi) mi = x; if (x > ma) ma = x; } }
        if (ma - mi > W * 0.3 && n * 2 > 0.6 * (ma - mi)) { if (bas < 0) { bas = y; g = mi; dr = ma; } top = y; } else if (bas >= 0 && top - y > 1) break; }   // s'arrête au trait entre deux lignes du tableau   // le texte blanc au milieu ne coupe pas la ligne
      // v8.6 (constat d'Adel) : quand la ligne des % est de la même couleur, le cache montait dessus et cachait les % → hauteur limitée à UNE ligne
    if (bas >= 0 && bas - top + 1 > 27 * k) top = bas - Math.round(22 * k);
    if (bas < 0) return;   // v8.4 : si la ligne n'est pas retrouvée un instant, le cache RESTE en place (jamais de prix qui réapparaît)
      Object.assign(masque.style, { display: 'flex', left: (g / k + R.left) + 'px', top: ((top + y0) / k + R.top) + 'px', width: ((dr - g + 2) / k) + 'px',
        height: ((bas - top + 1) / k) + 'px', fontSize: Math.max(13, Math.round((bas - top + 1) / k * 0.8)) + 'px' });   // v9.7 (Adel) : même taille que les % du tableau
      // v9.6 (demande d'Adel) : la ligne CLIGNOTE vert « ▲ LONG ? » / rouge « ▼ SHORT ? » (plus vite quand une entrée approche) → impossible de deviner le sens
      // Correctif : le sens affiché suit le VRAI plan (ligne SHORT/LONG du tableau) ; l'alternance horaire ne sert qu'en secours.
      const vertClignote = Math.floor(Date.now() / (arme ? 600 : 1200)) % 2 === 0;
      const sensReel = ((cel.t || '').match(/\b(SHORT|LONG)\b/) || [])[1];
      const vert = sensReel ? sensReel === 'LONG' : vertClignote;
      masque.classList.remove('mystere'); masque.style.background = !sensReel ? '#4a4a4a' : (vert ? '#1b9e4b' : '#d32f2f');   // sens inconnu : gris neutre, jamais de faux LONG / SHORT
      const en = langueBande() === 'en', sens = (cel.t.match(/[▼▲]?\s*(SHORT|LONG)[^E\d]*/) || [''])[0].trim();
      masque.innerHTML = (masqueN++ % 12 < 8)
        ? (sensReel
          ? '<span class="cle">' + (vert ? '▲' : '▼') + '</span> ' + (vert ? 'LONG ?' : 'SHORT ?') + ' • ' + (en ? 'ENTRY' : 'ENTRÉE') + ' <span class="cle">❓</span> • TP <span class="cle">❓</span> • SL <span class="cle">❓</span>'
          : (en ? 'ENTRY' : 'ENTRÉE') + ' <span class="cle">❓</span> • TP <span class="cle">❓</span> • SL <span class="cle">❓</span>')   // sens inconnu : pas de direction affichée
        : (arme ? '<span class="cle">⏳</span> ' + (en ? 'WAIT FOR CONFIRMATION • VIEW THE PLAN IN BIO' : 'ATTENDS LA CONFIRMATION • VOIR LE PLAN EN BIO')
          : '<span class="cle">🤔</span> ' + (en ? 'WANT TO KNOW IF YOU CAN GET IN? 👍 LINK IN BIO' : 'TU VEUX SAVOIR SI TU PEUX RENTRER ? 👍 LIEN EN BIO'));   // v8.3 : « vite » seulement quand le spectacle a vraiment annoncé un mouvement (pas de fake)
    } catch (e) {}
  }
  // v8.3 (demande d'Adel) : les GROSSES étiquettes ENTRÉE / SL / TP1 / TP2 (à gauche, avec les prix) sont recouvertes
  // et remplacées par des étiquettes courtes « ❓ », toutes de la même taille, alignées sur la colonne du TP2, juste sous leur ligne
  const etiqBox = document.createElement('div'); etiqBox.id = 'align-etiq'; document.body.appendChild(etiqBox);
  cssPunch.textContent += `
  #align-etiq .cache{position:fixed;z-index:139;pointer-events:none;background:rgb(15,15,15);display:flex;align-items:center;justify-content:center;overflow:hidden;
    white-space:nowrap;border-radius:6px;font:900 13px/1 system-ui,Segoe UI,Arial,sans-serif}
  #align-etiq .etq span{display:inline-block;animation:emoDanse .9s ease-in-out infinite alternate}
  #align-etiq .etq.chaud{animation:chaud .6s ease-in-out infinite alternate}
  @keyframes chaud{from{filter:brightness(1)}to{filter:brightness(1.7) saturate(1.4)}}
  #align-etiq .etq{position:fixed;z-index:139;pointer-events:none;box-sizing:border-box;display:flex;align-items:center;justify-content:center;gap:6px;white-space:nowrap;overflow:hidden;padding:0 8px;border-radius:6px;
    font:900 14px/1.15 system-ui,Segoe UI,Arial,sans-serif;box-shadow:0 2px 6px rgba(0,0,0,.45)}
  #align-etiq .etq b{display:inline-block;animation:emoDanse .7s ease-in-out infinite alternate}
  html.align-cache #align-etiq{visibility:hidden!important}`;
  function grossesEtiquettes() {
    const res = [];
    try { const mod = chart()._chartWidget.model().model();
      for (const ds of mod.dataSources()) { if (!/ALIGN/.test(String(ds.title && ds.title()))) continue; const vu = new Set();
        (function walk(o, d, dansData) { if (!o || d > 8 || typeof o !== 'object' || vu.has(o)) return; vu.add(o);
          if (o instanceof Map) { o.forEach(v => walk(v, d + 1, dansData)); return; }
          if (dansData && typeof o.t === 'string' && typeof o.y === 'number') { const n = (o.t.match(/^\s*(ENTRÉE|SL|TP1|TP2)\b/) || [])[1]; if (n && o.st === 'lrg') res.push({ n, o }); return; }
          for (const k of Object.keys(o)) walk(o[k], d + 1, dansData || k === '_primitivesDataById');
        })(ds.graphics()._primitivesCollection.dwglabels, 0, false); } } catch (e) {}
    return res;
  }
  let etiqN = 0;
  const ETIQ_ACTIVES = false;   // v8.3 (décision d'Adel) : PAS d'étiquette posée par-dessus celles du graphique → les étiquettes ENTRÉE/SL/TP se changent dans le script Pine
  function poserEtiquettes() {
    if (!ETIQ_ACTIVES) { etiqBox.innerHTML = ''; return; }
    try {
      const E = grossesEtiquettes(); if (!E.length) { etiqBox.innerHTML = ''; return; }
      const cv = document.querySelector('.chart-markup-table .chart-gui-wrapper canvas'); if (!cv) return;
      const R = cv.getBoundingClientRect(), k = cv.width / R.width, ctx = cv.getContext('2d');
      const ser = chart()._chartWidget.model().mainSeries(), ps = ser.priceScale(), fv = ser.firstValue();
      const boites = [];
      for (const { n, o } of E) {
        const y = ps.priceToCoordinate(o.y, fv); if (!isFinite(y)) continue;
        const fond = ctx.getImageData(Math.round(3 * k), Math.round(y * k), 1, 1).data;   // v8.3 : la vraie couleur de fond de l'écran (plus de tache noire)
        const a = ((o.ci >>> 24) & 255) / 255, col = [o.ci & 255, (o.ci >> 8) & 255, (o.ci >> 16) & 255].map((v, i) => Math.round(a * v + (1 - a) * fond[i]));
        const y0 = Math.max(0, Math.round((y - 18) * k)), hh = Math.round(36 * k), W = Math.round(cv.width * 0.75), d = ctx.getImageData(0, y0, W, hh).data;
        // v8.3 : on mesure le CORPS de l'étiquette (colonnes colorées sur au moins 9 px de haut) : la ligne fine de même couleur ne compte pas
        const ok = j => Math.abs(d[j] - col[0]) < 14 && Math.abs(d[j + 1] - col[1]) < 14 && Math.abs(d[j + 2] - col[2]) < 14;
        const cnt = new Uint16Array(W); for (let yy = 0; yy < hh; yy++) for (let x = 0; x < W; x++) if (ok((yy * W + x) * 4)) cnt[x]++;
        const minH = Math.round(9 * k); let mi = -1, ma = -1;
        for (let x = 0; x < W; x++) { if (cnt[x] >= minH) { if (mi < 0) mi = x; ma = x; } else if (mi >= 0 && x - ma > Math.round(8 * k)) break; }
        let yt = 1e9, yb = -1;
        if (mi >= 0) for (let yy = 0; yy < hh; yy++) { let n = 0; for (let x = mi; x <= ma; x++) if (ok((yy * W + x) * 4)) n++; if (n > (ma - mi + 1) * 0.5) { if (yy < yt) yt = yy; if (yy > yb) yb = yy; } }
        if (mi < 0 || yb < 0) { mi = 1e9; ma = -1; }
        boites.push({ n, o, y, fond: 'rgb(' + fond[0] + ',' + fond[1] + ',' + fond[2] + ')', col: 'rgb(' + col.join(',') + ')', tc: (o.tci & 255) > 128 ? '#fff' : '#111', box: ma > mi + 20 ? { l: mi / k + R.left, t: (y0 + yt) / k + R.top, r: (ma + 1) / k + R.left, b: (y0 + yb + 1) / k + R.top } : null });
      }
      // v8.3 (demande d'Adel : « j'ai l'impression que tu en as mis deux » + « petites bandes noires ») : UNE seule étiquette par ligne,
      // posée exactement sur l'étiquette d'origine (plus de doublon, plus de cache noir), toutes alignées et de la même largeur,
      // le prix remplacé par « ❓ » + un petit défi qui change, qui clignote quand le prix s'approche
      const vis = boites.filter(x => x.box); if (!vis.length) { etiqBox.innerHTML = ''; return; }
      const xCol = Math.min(...vis.map(x => x.box.l)), larg = Math.max(...vis.map(x => x.box.r)) - xCol, en = langueBande() === 'en';
      const pNow = ((barres(1)[0]) || [])[4] || 0; etiqN++;
      const proche = x => pNow && Math.abs(pNow - x.o.y) / pNow < 0.002;
      const defi = x => { const L = proche(x) ? (en ? ['⚡ KEY ZONE APPROACHING', '👉 VIEW THE PLAN'] : ['⚡ ZONE CLÉ EN APPROCHE', '👉 VOIR LE PLAN'])
        : (en ? ['👀 LINK IN BIO', '🤔 WANNA KNOW?', '😏 DARE YOU?'] : ['👀 LIEN EN BIO', '🤔 T\'AS ENVIE DE SAVOIR ?', '😏 CAP OU PAS CAP ?']); return L[Math.floor(etiqN / 12) % L.length]; };
      etiqBox.innerHTML = vis.map(x => '<div class="etq' + (proche(x) ? ' chaud' : '') + '" style="left:' + (xCol - 2) + 'px;top:' + (x.box.t - 2) + 'px;width:' + (larg + 4) + 'px;height:' + (x.box.b - x.box.t + 4) + 'px;background:' + x.col + ';color:' + x.tc + '">'
        + (x.n === 'ENTRÉE' && en ? 'ENTRY' : x.n) + ' <b>❓</b> <span>' + defi(x) + '</span></div>').join('');
    } catch (e) {}
  }
  const etiqT = setInterval(poserEtiquettes, 300);
  // v8.3 (demande d'Adel) : quand tu bouges / zoomes le graphique, les étiquettes et le cache suivent tout de suite
  let suitT = 0;
  const suivreGraphique = e => {
    if (!vivant || (e.type === 'pointermove' && !e.buttons) || suitT) return;
    suitT = requestAnimationFrame(() => { suitT = 0; poserEtiquettes(); poserMasque(); poserDuo(); });
  };
  ['wheel', 'pointermove'].forEach(ev => document.addEventListener(ev, suivreGraphique, { passive: true, capture: true }));   // v8.3 : suit le graphique quand tu bouges la souris poserEtiquettes();
  const masqueT = setInterval(() => { poserMasque(); poserDuo(); }, 300); poserMasque(); poserDuo();   // v12.2.42 : Thomas et Leïla suivent le tableau
  window.__ALIGN_BANDE__ = {
    version: VERSION, recu, punch: c => coeurs(1, [c]), plateforme: v => choisirPlateforme(v), etatVoix, lireTableau,
    stop() {
      vivant = false;
      if (ecouteRetryTimer) { clearTimeout(ecouteRetryTimer); ecouteRetryTimer = null; }
      clearInterval(vueT);
      document.removeEventListener('visibilitychange', gererVisibilite);
      document.removeEventListener('wheel', suivreGraphique, true);
      document.removeEventListener('pointermove', suivreGraphique, true);
      window.removeEventListener('pagehide', libererLeaseHeartbeat);
      if (suitT) { cancelAnimationFrame(suitT); suitT = 0; }
      libererLeaseHeartbeat();
      try { window.speechSynthesis.removeEventListener('voiceschanged', voixSurVoixChangees); } catch (e) {}   // v12.2.42 : pas de listener orphelin après rechargement
      clearTimeout(survolT); cancelAnimationFrame(raf); clearInterval(suivi); clearInterval(coachT); clearInterval(iaT); clearInterval(astuceT); clearInterval(regardT); clearInterval(chronoT); clearInterval(coeurT); clearInterval(posT); clearInterval(botEtatSyncT); clearInterval(heartbeatT); clearTimeout(ecranRetryTimer); clearInterval(masqueT); try { window.speechSynthesis && window.speechSynthesis.cancel(); voixVider(); annulerReprisesVoix(); arreterDialogue(); } catch (e) {} try { duo.remove(); document.getElementById('align-duo-css')?.remove(); } catch (e) {} try { arreterEcouteDialoguesCoach(); publierEtatCoach(false); } catch (e) {} try { controlsDock.remove(); } catch (e) {} try { voixBtn.remove(); } catch (e) {} try { voixLangueBtn.remove(); } catch (e) {} try { animationsBtn.remove(); cssAnimationsToggle.remove(); document.documentElement.classList.remove('align-animations-off'); } catch (e) {} try { cssSeuls.remove(); document.documentElement.classList.remove('align-seuls-presentateurs'); } catch (e) {} masque.remove(); try { cssPunch.remove(); } catch (e) {}   /* v8.4 : plus de vieux styles qui restent après une réinjection */ clearInterval(etiqT); etiqBox.remove(); try { cssEnnui.remove(); document.getElementById('align-ennui')?.remove(); } catch (e) {}
      [cadre, chrono, cssShow].forEach(x => { try { x.remove(); } catch (e) {} }); document.querySelectorAll('.align-coeur,.align-billet,.align-argent,.align-punch,.align-ping').forEach(x => x.remove()); try { cssBillet.remove(); } catch (e) {} obs.disconnect(); try { es && es.close(); es = null; } catch (e) {} bande.remove(); css.remove(); }
  };
})();
