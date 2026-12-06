'use strict';
/*
 * Harnais du survol du tableau (v12.2.45) — ALIGN Live.
 *
 * Exécute dans un contexte vm isolé le VRAI code de docs/live/align-bande-live.user.js : sansPrix, plateforme, montrer et
 * le bloc TABLEAU_SURVOL. Des infobulles réalistes (gabarit du Pine ALIGN_MTF_PRO_v25) sont lues par explicationTableau,
 * expliquées par tsExpliquer, puis la file d'attente réelle (file) est relevée comme la bande la lirait.
 * Le fichier source n'est jamais modifié. Sortie : un objet JSON sur stdout, lu par align-bot/test_survol_tableau_unites.py.
 *
 * Usage : node align-bot/survol_tableau_harness.cjs docs/live/align-bande-live.user.js
 */
const fs = require('fs');
const vm = require('vm');

// Gabarit Pine v25 : tip d'une unité (nom — clôture : sens, formation, tendance, RSI, compression, rôle, compte à rebours, plan).
function tooltipUnite(o) {
  const lignes = [
    o.nom + ' — clôture : ' + o.sens,
    'Bougie en formation : ' + o.sens + ' • cohérente avec la clôture',
    '━━━━━━━━━━━━',
    "Tendance : prix au-dessus de l'EMA 20, EMA 20 au-dessus de l'EMA 50",
    'RSI clôturé : 62 — acheteurs plus forts',
    'Compression en formation : ' + (o.sq ? 'OUI ⚡ (information provisoire)' : 'non'),
    'Rôle : pré-alerte • déclencheur SCALP'
  ];
  if (o.compte) lignes.push('Clôture dans : ' + o.compte);
  lignes.push('━━━━━━━━━━━━', o.plan);
  if (o.voyant) lignes.push('↩ VOYANT RETOURNEMENT allumé : 3/5 petites unités (1 à 15 min) ont tourné contre le plan', '3/5 = alerte de divergence micro, pas une confirmation • retournement confirmé par au moins 2/3 micro UT M1/M3/M5 et les clôtures M5 + M15 dans le nouveau sens');
  return lignes.join('\n');
}
// Gabarit Pine v25 : titre + plan du statut (score non probabiliste, compte des unités, plan confirmé, objectif atteint).
function tooltipStatut(o) {
  const lignes = ['ATTENDRE', 'STRATÉGIE : aucune — aucun plan exécutable'];
  if (o.objectif) lignes.push('⛔ TP1 ATTEINT : le mouvement a déjà atteint le premier objectif. Ne pas ouvrir une nouvelle position sur ce plan.');
  if (o.plan) lignes.push('PLAN CONFIRMÉ ' + (o.plan === 'LONG' ? 'ACHAT' : 'VENTE'), 'Entrée 65 432 (16:05)', 'Stop 65 210');
  lignes.push('SCORE DIRECTIONNEL INDICATIF (NON PROBABILISTE) : ' + o.sens + ' ' + o.pct + '/100 hausse • ' + (100 - o.pct) + '/100 baisse');
  lignes.push(o.bull + ' UT en hausse • ' + o.bear + ' en baisse • ' + o.comp + ' comprimées');
  lignes.push('RSI : 2 UT en surachat (>70) • 1 en survente (<30)');
  return lignes.join('\n');
}

const PLAN_LONG = '✅ va dans le sens du plan LONG';
const PLAN_CONTRE_LONG = "⛔ contre le plan LONG : attendre qu'elle se retourne";
const PLAN_NEUTRE = '⏳ neutre : pas encore de confirmation';
const SCENARIOS = [
  { id: 'statut_cent_baisse', txt: tooltipStatut({ sens: 'BAISSE', pct: 0, bull: 0, bear: 11, comp: 0 }) },
  { id: 'statut_cent_hausse', txt: tooltipStatut({ sens: 'HAUSSE', pct: 100, bull: 11, bear: 0, comp: 0 }) },
  { id: 'statut_tout_baisse', txt: tooltipStatut({ sens: 'BAISSE', pct: 22, bull: 0, bear: 11, comp: 0 }) },
  { id: 'statut_tout_baisse_comprime', txt: tooltipStatut({ sens: 'BAISSE', pct: 24, bull: 0, bear: 11, comp: 3 }) },
  { id: 'statut_tout_hausse', txt: tooltipStatut({ sens: 'HAUSSE', pct: 78, bull: 11, bear: 0, comp: 0 }) },
  { id: 'statut_mixte', txt: tooltipStatut({ sens: 'HAUSSE', pct: 61, bull: 6, bear: 4, comp: 1 }) },
  { id: 'statut_plan_short_confirme', txt: tooltipStatut({ sens: 'BAISSE', pct: 20, bull: 1, bear: 9, comp: 0, plan: 'SHORT' }) },
  { id: 'statut_plan_oppose', txt: tooltipStatut({ sens: 'BAISSE', pct: 20, bull: 1, bear: 9, comp: 0, plan: 'LONG' }) },
  { id: 'statut_objectif_atteint', txt: tooltipStatut({ sens: 'HAUSSE', pct: 70, bull: 8, bear: 2, comp: 0, plan: 'LONG', objectif: true }) },
  { id: 'statut_indecis', txt: tooltipStatut({ sens: 'INDÉCIS', pct: 50, bull: 5, bear: 5, comp: 1 }) },
  { id: 'statut_incoherent', txt: tooltipStatut({ sens: 'BAISSE', pct: 60, bull: 2, bear: 9, comp: 0 }) },
  { id: 'unite_hausse_plan_long', txt: tooltipUnite({ nom: '1 min', sens: 'HAUSSE ▲', sq: false, plan: PLAN_LONG, compte: '00:45' }) },
  { id: 'unite_compression_contre', txt: tooltipUnite({ nom: '15 min', sens: 'BAISSE ▼', sq: true, plan: PLAN_CONTRE_LONG, compte: '11:02', voyant: true }) },
  { id: 'unite_neutre_sans_plan', txt: tooltipUnite({ nom: '4 heures', sens: 'NEUTRE —', sq: false, plan: 'pas de plan en cours', compte: '1:12:03' }) },
  { id: 'unite_attente_neutre', txt: tooltipUnite({ nom: '30 min', sens: 'BAISSE ▼', sq: false, plan: PLAN_NEUTRE }) },
  { id: 'unite_1W', txt: "1W — clôture : BAISSE ▼\nBougie hebdomadaire en formation : BAISSE ▼ • cohérente\nRSI hebdomadaire clôturé : 48 — équilibré\nRôle : contexte hebdomadaire et filtre SWING ; hors score d'alignement des 11 UT." },
  { id: 'unite_nom_suspect', txt: tooltipUnite({ nom: '65 432 USD', sens: 'HAUSSE ▲', sq: false, plan: PLAN_LONG, compte: '00:45' }) },
  { id: 'illisible', txt: 'xyz — clôture : ???' },
  { id: 'hors_tableau', txt: 'ENTRÉE 65 432 • SL 65 210 • TP1 65 800' }
];

function extraire(src, depart, fin) {
  const i = src.indexOf(depart);
  if (i < 0) throw new Error('marqueur absent : ' + depart);
  const j = src.indexOf(fin, i + depart.length);
  if (j < 0) throw new Error('fin absente : ' + fin);
  return src.slice(i, j);
}

function principal(chemin) {
  const src = fs.readFileSync(chemin, 'utf8');
  const plat = src.match(/^\s*let PLATEFORME = '([^']+)';/m);
  if (!plat) throw new Error('PLATEFORME absent');
  const ligneMasque = src.split('\n').find(l => /^\s*const prix = \/.*\/gu;/.test(l));
  if (!ligneMasque) throw new Error('règle de masquage des prix absente');
  const regexMasque = ligneMasque.match(/(\/.*\/gu);/)[1];
  const bloc = extraire(src, '  // TABLEAU_SURVOL_BEGIN', '  // TABLEAU_SURVOL_END');
  const sansPrix = extraire(src, '  function sansPrix(t) {', '  function montrer(');
  const plateforme = extraire(src, '  function plateforme(t) {', '  function remplir() {');
  const montrer = extraire(src, '  function montrer(', '  let animCur = null, timerCur = null;');

  // Seules la file (file) et les fonctions d'affichage (suivant, couper) sont remplacées ; tout le reste est le code réel.
  const contexte = { window: {}, console, file: [], genre: () => 'proche', enAnglais: t => t, codeMarche: () => 'BTC', couper: () => {}, suivant: () => {}, EN: [] };
  vm.createContext(contexte);
  vm.runInContext("let PLATEFORME = '" + plat[1] + "';\n" + sansPrix + '\n' + plateforme + '\n' + montrer + '\n' + bloc +
    '\n;globalThis.__api = { explicationTableau, tsExpliquer, tsLignesSurvol, sansPrix, montrer };', contexte);
  const api = contexte.__api;
  const regexMasqueVm = vm.runInContext('(' + regexMasque + ')', contexte);

  const reinitialiser = () => {
    vm.runInContext('for (const k of Object.keys(vuTableau)) delete vuTableau[k];', contexte);
    contexte.file.length = 0;
  };
  // Relève la file comme la bande la lirait : une ligne FR et sa ligne EN (chacune passe 2 fois dans la file).
  const lignesFile = () => {
    const fr = [], en = [];
    for (const m of contexte.file) {
      const pref = m.en ? '🇬🇧 ' : '🇫🇷 ';
      const t = m.texte.slice(pref.length);
      const liste = m.en ? en : fr;
      if (!liste.includes(t)) liste.push(t);
    }
    return { fr, en, items: contexte.file.length };
  };

  const scenarios = {};
  for (const sc of SCENARIOS) {
    reinitialiser();
    const info = api.explicationTableau(sc.txt);
    if (info) api.tsExpliquer(info);
    const r = lignesFile();
    scenarios[sc.id] = { type: info ? info.type : 'hors_tableau', fr: r.fr, en: r.en, items: r.items };
  }

  // Déduplication : la même lecture ne se répète pas dans la fenêtre de 45 s.
  const A = SCENARIOS.find(s => s.id === 'statut_cent_baisse').txt;
  const B = SCENARIOS.find(s => s.id === 'statut_cent_hausse').txt;
  reinitialiser();
  api.tsExpliquer(api.explicationTableau(A));
  const itemsPremiere = contexte.file.length;
  contexte.file.length = 0;
  api.tsExpliquer(api.explicationTableau(A));
  const itemsMemeLecture = contexte.file.length;

  // Remplacement : une lecture différente remplace la précédente dans la file (une seule explication à lire).
  reinitialiser();
  api.tsExpliquer(api.explicationTableau(A));
  api.tsExpliquer(api.explicationTableau(B));
  const itemsApresB = contexte.file.length;

  // Masquage : les prix sont masqués, les pourcentages 0 à 100 et les unités (1 min, TP1) ne le sont pas.
  const masquage = {
    statut_100_preserve: 'BAISSE 0/100 hausse • 100/100 baisse'.replace(regexMasqueVm, '❓') === 'BAISSE 0/100 hausse • 100/100 baisse',
    pourcentage_67_preserve: '67/100 hausse'.replace(regexMasqueVm, '❓') === '67/100 hausse',
    prix_masque: '107 450 USD'.replace(regexMasqueVm, '❓') !== '107 450 USD',
    minute_preservee: '1 min'.replace(regexMasqueVm, '❓') === '1 min',
    tp1_preserve: 'TP1 ATTEINT'.replace(regexMasqueVm, '❓') === 'TP1 ATTEINT',
    score_100_preserve: 'Score : 100 / 100'.replace(regexMasqueVm, '❓') === 'Score : 100 / 100'
  };

  // Les autres messages de la bande gardent leur filtre sansPrix : un prix hors tableau reste masqué.
  reinitialiser();
  api.montrer('Prix 107 450 USD ici', false, 1, 'proche', false, 'live');
  const masqueDefaut = contexte.file.length > 0 && contexte.file.every(m => !/107/.test(m.texte));

  const tsT = JSON.parse(vm.runInContext('JSON.stringify(TS_T)', contexte));

  return {
    scenarios,
    dedoublonnage: { itemsPremiere, itemsMemeLecture, lignesB: scenarios.statut_cent_hausse.fr.length, itemsApresB },
    masquage,
    defaut: { masqueDefaut },
    ts_t: tsT
  };
}

const chemin = process.argv[2];
if (!chemin) { process.stderr.write('usage : node survol_tableau_harness.cjs <userscript>\n'); process.exit(2); }
try {
  process.stdout.write(JSON.stringify(principal(chemin)));
} catch (e) {
  process.stderr.write(String((e && e.stack) || e) + '\n');
  process.exit(1);
}
