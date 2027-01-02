#!/usr/bin/env python3
"""ALIGN — textes du parcours public (accueil, menus, compte financé), en français et en anglais.

Décision d'Adel (24 déc. 2026) : le Telegram est 100 % gratuit, il n'y a plus de VIP payant ; les partenaires
(comptes financés) récompensent ALIGN. Le lien commercial est toujours dit clairement.
Chaque texte français a sa version anglaise ici, ligne par ligne : un test refuse toute ligne restée en français.
"""

BOUTON_STATS = "🏆 Statistiques"
BOUTON_COMPTE = "🏦 Compte financé"
BOUTON_COMMENTATEUR = "🎙 Commentateur en direct"
BOUTON_ALERTES = "🔕 Alertes ON / OFF"
OUVRIR_COMMENTATEUR = {"GOLD": "🥇 Ouvrir le commentateur Or", "BTC": "🟠 Ouvrir le commentateur BTC"}

PARTENAIRE = "🤝 Publicité : liens de parrainage. ALIGN peut recevoir un avantage si tu utilises nos codes."

ACCUEIL = ("👋 Bienvenue sur ALIGN\n"
           "🎁 100 % gratuit • 🟠 BTC • 🥇 Or\n\n"
           "📍 TROIS ENDROITS, PAS PLUS\n"
           "🥇 Commentateur Or : le marché en direct\n"
           "🟠 Commentateur BTC : la même chose pour le Bitcoin\n"
           "🤖 Ce bot : statistiques, analyses, compte financé\n\n"
           "🔔 Pré-alertes, entrées, stops et TP arrivent chez les commentateurs\n"
           "🔕 Tu peux tout arrêter quand tu veux\n\n"
           "🧭 PAR OÙ COMMENCER ?\n"
           "1️⃣ Ouvre un commentateur avec les boutons ci-dessous 👇\n"
           "2️⃣ Regarde nos statistiques : gains ET pertes\n"
           "3️⃣ Entraîne-toi sur un compte démo, avec de l'argent fictif\n"
           "4️⃣ Tu es régulier ? Passe l'évaluation d'un compte financé\n\n"
           + PARTENAIRE + "\n")

COMMENTATEUR = ("🎙 LE COMMENTATEUR EN DIRECT\n"
                "Il te raconte le marché, dans une chaîne gratuite par marché.\n\n"
                "🕯 Un commentaire à chaque clôture 15 min\n"
                "🔔 Pré-alertes, entrées, stops et TP : avec son\n"
                "🔕 Commentaires : sans son\n\n"
                "👇 Ouvre la chaîne, puis appuie sur Rejoindre\n"
                "🚪 Trop de messages ? Coupe le son ou quitte la chaîne quand tu veux")

RAPPEL = ("🎙 TU CONNAIS LE COMMENTATEUR ?\n"
          "Il surveille le BTC et l'Or à ta place, gratuitement\n\n"
          "1️⃣ 👀 Pré-alerte : tiens-toi prêt\n"
          "2️⃣ ✅ Entrée confirmée : prix, SL et TP déjà écrits\n"
          "3️⃣ 🎙 En direct : il te parle jusqu'à la sortie\n\n"
          "👇 Ouvre la chaîne, puis appuie sur Rejoindre\n"
          "🔕 Plus de rappel ? Bouton « Alertes ON / OFF »\n"
          "⚠️ Risque de perte. Ceci n'est pas un conseil en investissement (DYOR)")

GRATUIT = ("🎁 ALIGN EST 100 % GRATUIT\n"
           "✅ Rien à payer, aucun abonnement\n"
           "🏆 Statistiques, analyses et chaînes ouvertes à tous\n"
           "🏦 Pour nous soutenir : utilise nos codes partenaires 👇")

DESCRIPTION_COURTE = {
    "fr": "🎁 100 % gratuit • Bitcoin et Or • Statistiques ouvertes à tous, gains et pertes",
    "en": "🎁 100% free • Bitcoin and Gold • Statistics open to everyone, wins and losses",
}
DESCRIPTION = {
    "fr": ("👋 ALIGN — Bitcoin et Or, 100 % gratuit\n\n"
           "🏆 Nos statistiques : gains ET pertes, visibles par tous\n"
           "🔎 Une analyse quand tu la demandes\n"
           "🔔 Pré-alertes, entrées, stops et TP en direct dans la chaîne de chaque marché\n"
           "🏦 Comptes financés : codes partenaires (publicité)\n\n"
           "⚠️ Contenu éducatif, pas un conseil en investissement. Le trading peut faire perdre tout le capital."),
    "en": ("👋 ALIGN — Bitcoin and Gold, 100% free\n\n"
           "🏆 Our statistics: wins AND losses, visible to everyone\n"
           "🔎 An analysis whenever you ask\n"
           "🔔 Pre-alerts, entries, stops and TPs live in each market's channel\n"
           "🏦 Funded accounts: partner codes (advertising)\n\n"
           "⚠️ Educational content, not investment advice. Trading can lose all your capital."),
}

# Lignes entières : traduites avant les expressions courtes du dictionnaire général.
EN = {
    BOUTON_STATS: "🏆 Statistics",
    BOUTON_COMPTE: "🏦 Funded account",
    PARTENAIRE: "🤝 Advertising: referral links. ALIGN may receive a benefit if you use our codes.",
    "⌨️ Tes boutons sont en bas 👇": "⌨️ Your buttons are at the bottom 👇",
    "🎁 100 % gratuit : statistiques, analyses et chaînes": "🎁 100% free: statistics, analyses and channels",
    "🤖 Les abonnés au suivi sont enregistrés automatiquement à l'ouverture du signal.":
        "🤖 If you follow a market, your tracking starts automatically when a signal opens.",
    "👋 Bienvenue sur ALIGN": "👋 Welcome to ALIGN",
    "🎁 100 % gratuit • 🟠 BTC • 🥇 Or": "🎁 100% free • 🟠 BTC • 🥇 Gold",
    "🏆 Nos statistiques : gains ET pertes, visibles par tous": "🏆 Our statistics: wins AND losses, visible to everyone",
    "🔎 Une analyse BTC ou Or quand tu la demandes": "🔎 A BTC or Gold analysis whenever you ask",
    "🔔 Pré-alertes, entrées, stops et TP en direct dans la chaîne de chaque marché": "🔔 Pre-alerts, entries, stops and TPs live in each market's channel",
    "🧭 PAR OÙ COMMENCER ?": "🧭 WHERE TO START?",
    BOUTON_COMMENTATEUR: "🎙 Live commentator",
    BOUTON_ALERTES: "🔕 Alerts ON / OFF",
    OUVRIR_COMMENTATEUR["GOLD"]: "🥇 Open the Gold commentator",
    OUVRIR_COMMENTATEUR["BTC"]: "🟠 Open the BTC commentator",
    "📍 TROIS ENDROITS, PAS PLUS": "📍 THREE PLACES, NO MORE",
    "🥇 Commentateur Or : le marché en direct": "🥇 Gold commentator: the market live",
    "🟠 Commentateur BTC : la même chose pour le Bitcoin": "🟠 BTC commentator: the same for Bitcoin",
    "🤖 Ce bot : statistiques, analyses, compte financé": "🤖 This bot: statistics, analyses, funded account",
    "🔔 Pré-alertes, entrées, stops et TP arrivent chez les commentateurs": "🔔 Pre-alerts, entries, stops and TPs arrive in the commentator channels",
    "🔕 Tu peux tout arrêter quand tu veux": "🔕 You can stop everything whenever you want",
    "1️⃣ Ouvre un commentateur avec les boutons ci-dessous 👇": "1️⃣ Open a commentator with the buttons below 👇",
    "2️⃣ Regarde nos statistiques : gains ET pertes": "2️⃣ Look at our statistics: wins AND losses",
    "3️⃣ Entraîne-toi sur un compte démo, avec de l'argent fictif": "3️⃣ Practise on a demo account, with virtual money",
    "4️⃣ Tu es régulier ? Passe l'évaluation d'un compte financé": "4️⃣ Consistent? Take a funded account evaluation",
    "🎙 LE COMMENTATEUR EN DIRECT": "🎙 THE LIVE COMMENTATOR",
    "Il te raconte le marché, dans une chaîne gratuite par marché.": "It walks you through the market, in one free channel per market.",
    "🕯 Un commentaire à chaque clôture 15 min": "🕯 One comment at every 15-min close",
    "🔔 Pré-alertes, entrées, stops et TP : avec son": "🔔 Pre-alerts, entries, stops and TPs: with sound",
    "🔕 Commentaires : sans son": "🔕 Comments: silent",
    "👇 Ouvre la chaîne, puis appuie sur Rejoindre": "👇 Open the channel, then tap Join",
    "🚪 Trop de messages ? Coupe le son ou quitte la chaîne quand tu veux": "🚪 Too many messages? Mute or leave the channel whenever you want",
    "🤖 Le bot ALIGN": "🤖 The ALIGN bot", "📺 Le live": "📺 The live",
    "👉 Suis-les en direct dans ta chaîne : bouton 🎙 Commentateur en direct": "👉 Follow them live in your channel: 🎙 Live commentator button",
    "🎁 ALIGN EST 100 % GRATUIT": "🎁 ALIGN IS 100% FREE",
    "🎁 ALIGN est 100 % gratuit": "🎁 ALIGN is 100% free",
    "✅ Rien à payer, aucun abonnement": "✅ Nothing to pay, no subscription",
    "🏆 Statistiques, analyses et chaînes ouvertes à tous": "🏆 Statistics, analyses and channels open to everyone",
    "🏦 Pour nous soutenir : utilise nos codes partenaires 👇": "🏦 To support us: use our partner codes 👇",
    "👇 Quel marché veux-tu suivre ?": "👇 Which market do you want to follow?",
    "🔥 Les 2": "🔥 Both",
    "🥇 Gold": "🥇 Gold",
    "🎯 Trouve-moi une position": "🎯 Find me a position",
    "📊 Demander une analyse": "📊 Ask for an analysis",
    "Tu as déjà reçu le message d'accueil. Voici ton menu ; tu peux aussi utiliser /boutons.":
        "Welcome back! Here is your menu; you can also use /boutons.",
    "Choisis une action :": "Choose an action:",
    "📡 Marchés : 🟠 BTC (BTCUSD) • 🥇 GOLD (XAUUSD)": "📡 Markets: 🟠 BTC (BTCUSD) • 🥇 GOLD (XAUUSD)",
    "🎁 Tout est gratuit : statistiques, analyses et chaînes": "🎁 Everything is free: statistics, analyses and channels",
    "🎙 TU CONNAIS LE COMMENTATEUR ?": "🎙 HAVE YOU MET THE COMMENTATOR?",
    "Il surveille le BTC et l'Or à ta place, gratuitement": "It watches BTC and Gold for you, for free",
    "1️⃣ 👀 Pré-alerte : tiens-toi prêt": "1️⃣ 👀 Pre-alert: get ready",
    "2️⃣ ✅ Entrée confirmée : prix, SL et TP déjà écrits": "2️⃣ ✅ Confirmed entry: price, SL and TPs already written",
    "3️⃣ 🎙 En direct : il te parle jusqu'à la sortie": "3️⃣ 🎙 Live: it talks you through to the exit",
    "🔕 Plus de rappel ? Bouton « Alertes ON / OFF »": "🔕 No more reminders? Use the “Alerts ON / OFF” button",
    # Compte financé
    "🏦 COMPTE FINANCÉ : TRADER AVEC LE CAPITAL D'UNE SOCIÉTÉ": "🏦 FUNDED ACCOUNT: TRADE WITH A FIRM'S CAPITAL",
    "💸 Ce que tu gagnes : -15 % sur ta 1re évaluation Topstep (100 $ → 85 $)": "💸 What you get: 15% off your 1st Topstep evaluation ($100 → $85)",
    "💸 Ce que tu gagnes : -50 % sur ta 1re évaluation Topstep (100 $ → 50 $), jusqu'au 31/01/2027": "💸 What you get: 50% off your 1st Topstep evaluation ($100 → $50), until 31/01/2027",
    "🏦 Topstep -50 %": "🏦 Topstep: 50% off",
    "🏦 Compte financé -50 %": "🏦 Funded account: 50% off",
    "🎟 -50 % sur ta 1re évaluation Topstep (Trading Combine) avec le code :": "🎟 50% off your 1st Topstep evaluation (Trading Combine) with code:",
    "⏳ Réservé aux nouveaux traders • offre valable jusqu'au": "⏳ New traders only • offer valid until",
    "⏳ Réservé aux nouveaux traders": "⏳ New traders only",
    "🎟 Topstep : ton code 👉": "🎟 Topstep: your code 👉",
    "(à coller au moment de payer)": "(paste it at checkout)",
    "🎟 FundedNext : -5 % avec le code 👉": "🎟 FundedNext: 5% off with code 👉",
    "🏦 Topstep -15 %": "🏦 Topstep: 15% off",
    "🟢 FundedNext -5 %": "🟢 FundedNext: 5% off",
    "📖 En savoir plus": "📖 Learn more",
    "🆓 Commence par le COMPTE DÉMO gratuit pour t'entraîner": "🆓 Start with the free DEMO account to practise",
    "⚠️ Risque de perte. Ceci n'est pas un conseil en investissement (DYOR)": "⚠️ Risk of loss. This is not investment advice (DYOR)",
    "💡 Comment ça marche ? Tu paies une évaluation. Si tu respectes les règles et atteins l'objectif, "
    "la société te confie un compte et partage les gains avec toi.":
        "💡 How does it work? You pay for an evaluation. If you follow the rules and reach the target, "
        "the firm gives you an account and shares the profits with you.",
    "❗ Beaucoup de candidats échouent : le prix de l'évaluation peut être perdu.":
        "❗ Many candidates fail: the evaluation fee can be lost.",
    "🎟 -15 % sur ta 1re évaluation Topstep (Trading Combine) avec le code :":
        "🎟 15% off your 1st Topstep evaluation (Trading Combine) with code:",
    "⏳ Réservé aux nouveaux traders • valable jusqu'au": "⏳ New traders only • valid until",
    "🎟 -5 % chez FundedNext avec le code :": "🎟 5% off at FundedNext with code:",
    "🆓 Pas prêt ? Commence par l'essai gratuit ou le compte démo : argent fictif, aucun risque.":
        "🆓 Not ready? Start with the free trial or demo account: virtual money, no risk.",
    "🧠 LEQUEL CHOISIR ?": "🧠 WHICH ONE SHOULD YOU CHOOSE?",
    "🟢 Débutant → CFD (FundedNext, FTMO) : tu choisis une très petite taille, c'est plus doux pour apprendre":
        "🟢 Beginner → CFDs (FundedNext, FTMO): you can pick a very small size, gentler for learning",
    "🔴 Confirmé → Futures (Topstep) : un seul contrat bouge déjà vite, il faut de la maîtrise":
        "🔴 Experienced → Futures (Topstep): a single contract already moves fast, you need control",
    "🧭 LA MÉTHODE ALIGN POUR BIEN DÉMARRER": "🧭 THE ALIGN METHOD FOR A GOOD START",
    "1️⃣ Regarde d'abord plusieurs positions aller au bout, gagnantes comme perdantes":
        "1️⃣ First watch several positions run to the end, winners and losers alike",
    "2️⃣ Toujours un stop, posé dès l'entrée": "2️⃣ Always use a stop, placed as soon as you enter",
    "3️⃣ Prix déjà parti ? On ne court pas après, on attend la suivante":
        "3️⃣ Price already gone? Don't chase it, wait for the next one",
    "4️⃣ Petite taille et une seule position à la fois": "4️⃣ Small size and only one position at a time",
    "5️⃣ Le prix peut différer selon ta plateforme : vérifie-le avant d'entrer":
        "5️⃣ Prices can differ between platforms: check yours before entering",
    "6️⃣ N'ajoute jamais à une position déjà ouverte": "6️⃣ Never add to a position that is already open",
    "7️⃣ Respecte la perte maximale du jour de ta société": "7️⃣ Respect your firm's maximum daily loss",
    "⚠️ Ceci n'est pas un conseil en investissement. Le trading comporte un risque de perte en capital. "
    "Fais tes propres recherches (DYOR).":
        "⚠️ This is not investment advice. Trading carries a risk of capital loss. Do your own research (DYOR).",
    # Accueil par marché
    "👋 BIENVENUE DANS ALIGN": "👋 WELCOME TO ALIGN",
    "🎙 Une chaîne par marché : BTC • Gold": "🎙 One channel per market: BTC • Gold",
    "🧑‍🏫 Ici : ton coach perso (entrées, ta position)": "🧑‍🏫 Here: your personal coach (your position)",
    "🔴 Et le live du graphique": "🔴 And the live chart",
    "🎓 Ton niveau en trading ?": "🎓 Your trading level?",
    "🌱 Débutant": "🌱 Beginner", "📈 Intermédiaire": "📈 Intermediate", "🏆 Confirmé": "🏆 Experienced",
    "🎙 MES CHAÎNES": "🎙 MY CHANNELS",
    "📊 Quel marché veux-tu suivre ?": "📊 Which market do you want to follow?",
    "🎙 Chaque marché a sa chaîne : commentateur en direct": "🎙 Each market has its own channel with live commentary",
    "✅ C'EST PARTI": "✅ LET'S GO",
    " : suivi activé": ": now followed",
    "👇 Rejoins ta chaîne commentateur": "👇 Join your commentary channel",
    "🔔 Active la cloche de la chaîne : tu ne rates rien": "🔔 Turn on the channel bell so you miss nothing",
    "🎙 Chaîne = commentateur en direct": "🎙 Channel = live commentary",
    "🧑‍🏫 Ici = ton coach perso, positions, live": "🧑‍🏫 Here = your personal coach, statistics, live",
    "🧑‍🏫 Ici = ton coach perso, statistiques, live": "🧑‍🏫 Here = your personal coach, statistics, live",
    "Rejoindre ALIGN": "Join ALIGN", "Coach BTC : préviens-moi": "BTC coach: alert me", "Coach GOLD : préviens-moi": "GOLD coach: alert me",
    "🔴 Le live": "🔴 The live", "👋 Je suis là": "👋 I'm here",
    "👋 Je regarde le live": "👋 I'm watching the live", "🧑‍🏫 Mon coach (gratuit)": "🧑‍🏫 My coach (free)",
    "🧑‍🏫 Mon coach perso (gratuit)": "🧑‍🏫 My personal coach (free)",
    "FTMO / FundedNext / TopStep : aucune connexion ni préparation d'ordre.": "FTMO / FundedNext / TopStep: no connection and no order preparation.",
    "Le bot Telegram ALIGN continue ses signaux BTC / GOLD et le suivi des positions sur les prix TradingView.":
        "The ALIGN Telegram bot keeps following BTC / GOLD on TradingView prices.",
    "🏦 Compte financé -15 %": "🏦 Funded account: 15% off", "🏆 Gagnantes": "🏆 Winners", "❌ Perdantes": "❌ Losers",
    "🏦 PLATEFORMES EXTERNES TEMPORAIREMENT EN PAUSE": "🏦 EXTERNAL PLATFORMS TEMPORARILY PAUSED",
    # Mon bot
    "ALERTES ON": "ALERTS ON", "ALERTES OFF": "ALERTS OFF",
    "🔔 Alertes automatiques activées sur les marchés cochés": "🔔 Automatic alerts are on for the ticked markets",
    "📩 Tu peux les suspendre à tout moment et consulter sur demande": "📩 You can pause them at any time and still ask for an analysis",
    "🔕 Plus de nouvelles alertes automatiques": "🔕 No new automatic alerts",
    "📊 Tu peux demander une analyse à tout moment avec « Faire une analyse »": "📊 You can ask for an analysis at any time with “Run an analysis”",
    "🤖 Positions suivies": "🤖 Positions followed",
    "🔕 Suspendre les alertes": "🔕 Pause alerts", "🔔 Réactiver les alertes": "🔔 Turn alerts back on",
    "📡 Choisir mes marchés": "📡 Choose my markets", "🔔 Son pièce": "🔔 Coin sound",
    "🏦 Plateformes externes : EN PAUSE": "🏦 External platforms: PAUSED",
    "⚫ PAS DE LIVE EN CE MOMENT": "⚫ NO LIVE RIGHT NOW", "🔔 Je te préviens dès que le live commence": "🔔 I'll tell you as soon as the live starts",
}
