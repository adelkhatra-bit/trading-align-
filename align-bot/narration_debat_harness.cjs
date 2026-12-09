'use strict';
/*
 * Harnais du débat de narration v12.2.45 (Thomas et Leïla) — ALIGN Live. Version 2.
 *
 * Exécute le VRAI moteur « narration v12.2.45 » de docs/live/align-bande-live.user.js (du marqueur de narration
 * jusqu'à demarrerDialogue) dans un contexte vm isolé, avec le VRAI voixAvancer de la bande.
 * Seule la synthèse vocale est remplacée : une réplique dure la durée que la bande estime (même formule),
 * et sa fin reproduit suite() (apres, dialogueWorkerFini, puis voixAvancer).
 *   - horloge simulée sur 40 minutes, pas de 100 ms, tick du moteur toutes les 1,5 s ;
 *   - marché synthétique (bougies [t, o, h, l, c, v], la dernière est en cours) : tendances, retournements, mèches ;
 *   - tableau des unités synthétique (une pause est injectée) ;
 *   - états du bot scénarisés : absence d'état, préparation, entrée, annulation explicite ;
 *   - une news envoyée deux fois (la seconde doit être ignorée) ;
 *   - hasard du moteur figé : deux exécutions donnent exactement les mêmes répliques.
 *
 * Contrôles statiques : variantes distinctes, gardes, accolades, LONG ou SHORT, verdicts sans attente,
 * phrases qui parlent d'une clôture classées (référence ATTENTE_REF, indépendante de la bande).
 * Contrôles dynamiques : chaque verdict est lu, chaque attente lue reçoit son résultat à la clôture,
 * aucune réplique n'est coupée en cours de lecture, aucune répétition dans les 30 minutes.
 * Micro-scénarios : placement des urgences dans la file (narrPlacerUrgent), news sans bougies, un fil par bougie et par sorte, repère de mèche,
 * attente lue qui ouvre son fil, attente tardive (verdict dû tout de suite, une seule fois par bougie).
 *
 * Sortie : un objet JSON de mesures sur stdout, lu par align-bot/test_narration_debat_v12_2_45.py.
 * Ce fichier ne modifie jamais la bande.
 *
 * Usage : node align-bot/narration_debat_harness.cjs docs/live/align-bande-live.user.js
 */
const fs = require('fs');
const vm = require('vm');

const MINUTE = 60000;
const DUREE_MIN = 40;
const T0 = 1764892800000;            // multiple de 60 s (5 décembre 2025, 00:00 UTC)
const FIN = T0 + DUREE_MIN * MINUTE;
const PAS = 100;                     // pas de simulation (ms) : une fin de réplique est vue à 100 ms près
const TICK_MS = 1500;                // tick du moteur (convTick) : setInterval de 1500 ms dans la bande
const FENETRE_RESULTAT_MS = 10000;   // un résultat est attendu au plus 10 s après la clôture
const MORCEAU_MAX_CAR = 110;         // longueur maximale d'un morceau mis en file (plan v12.2.45)

const src = fs.readFileSync(process.argv[2], 'utf8');

function debutLigne(sous) {
  const i = src.indexOf(sous);
  if (i < 0) throw new Error('repère introuvable : ' + sous);
  return src.lastIndexOf('\n', i) + 1;
}
function valeurConst(nom) {
  const m = src.match(new RegExp('^  (?:const|let) ' + nom + ' = (.+?);\\s*(?:\\/\\/.*)?$', 'm'));
  if (!m) throw new Error('constante introuvable : ' + nom);
  return m[1];
}
// Fonction de premier niveau (indentée de 2 espaces) : de sa ligne à l'accolade fermante du même niveau.
function extraireFonction(nom) {
  const debut = src.indexOf('\n  function ' + nom + '(');
  if (debut < 0) throw new Error('fonction introuvable : ' + nom);
  const fin = src.indexOf('\n  }\n', debut);
  if (fin < 0) throw new Error('fermeture introuvable : ' + nom);
  return src.slice(debut + 1, fin + 4);
}

// Moteur + banques : du marqueur de narration jusqu'à demarrerDialogue().
const moteur = src.slice(debutLigne('───── narration v12.2.45 : Thomas'), debutLigne('function demarrerDialogue() {'));
const VOIX_AVANCER_SRC = extraireFonction('voixAvancer');   // le VRAI voixAvancer de la bande
const NON_MARCHE_SRC = valeurConst('NON_MARCHE');

// Hasard du moteur figé : deux exécutions donnent exactement les mêmes répliques.
const hasardFige = (() => { let s = 4242; return () => { s = (s * 1664525 + 1013904223) >>> 0; return s / 4294967296; }; })();
const MathFige = Object.create(Math, { random: { value: hasardFige } });

// Une tendance, un retournement, une pause ou un sens doit dire LONG ou SHORT en toutes lettres.
const DIRECTION = /(^|[^a-zà-ÿ])(sens|s[ée]rie|penche|retourn|renvers|pause|tendance|bascul|flip|reprend|essouffl|gagne du terrain|s[’']installe|direction|leans|bias|trend|reversal|run|turn|grimp|glisse|mont(?:e|ent|ée)(?![a-zà-ÿ])|descend|remont|recul|sombr|hausse|baiss|rebond|rise|drop|climb|slid|sink|rebound)/i;
const AVEC_SENS = /(^|[^a-zà-ÿ])(long|short)(?![a-zà-ÿ])/i;

// Référence de mesure, indépendante de la bande : une phrase annonce une attente quand elle parle d'une clôture à venir.
// La bande doit s'y accorder quand elle définit NARR_ATTENTE (contrôle d'équivalence). Jamais utilisée comme oracle circulaire.
const ATTENTE_REF = new RegExp([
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
  // Correction de référence (baseline v12.2.45) : « il faut la clôture pour le valider » et « we need the close to validate it »
  // sont des attentes de clôture (une clôture future doit trancher), absentes des premiers motifs.
  /\bil\s+faut\s+(?:encore\s+)?(?:la\s+|une\s+)?cl[ôo]ture\b/,
  /\bwe\s+(?:still\s+)?need\s+(?:the\s+|a\s+|another\s+|one\s+more\s+)?close\b/,
].map(r => r.source).join('|'), 'i');
// Phrases qui parlent d'une clôture : toute phrase de ce type doit être une attente classée, ou un constat autorisé.
// « closer to the zone » (plus proche de la zone) n'est pas une clôture de bougie.
const CLOTURE_MOT = /cl[ôo]ture|\bcloses?\b|\bcloser\b(?!\s+to\b)|bougie\s+finir|candle\s+finish/i;
// Constat du résultat de la bougie (« the candle finishes green », « finishes below the open ») : ce n'est pas une attente.
const CONSTAT_BOUGIE = /\bfinish(?:es)?\s+(?:green|red|below|above)\b/i;
const CONSTAT_AUTORISE = new Set([
  'Pas de clôture nette depuis un moment : on arrête d’attendre celle-là.',          // expire : constat, l'attente est close
  'No clean close for a while: we stop waiting for that one.',                       // expire : constat, l'attente est close
  'Une série de clôtures plus hautes se dessine vers le long.',                      // rm3 : constat de série, aucune attente
  'A run of higher closes is taking shape towards the long side.',                   // rm3 : constat de série, aucune attente
  'Une série de clôtures plus basses se dessine vers le short.',                     // rd3 : constat de série, aucune attente
  'A run of lower closes is taking shape towards the short side.',                   // rd3 : constat de série, aucune attente
]);

// Titres de la news scénarisée (FR et EN) : la même chaîne sert à compter les répétitions.
const NEWS_FR = 'La banque centrale annonce une réunion exceptionnelle';
const NEWS_EN = 'The central bank announces an emergency meeting';

// ── État simulé ────────────────────────────────────────────────────────────────
let T = T0;
let marche = 'BTC';
const bougies = [];                 // [t, o, h, l, c, v] ; la dernière est en cours
const botEtat = {};                 // état du bot par marché : vide au départ
const parle = [];                   // répliques lues (début de lecture)
const pousses = [];                 // répliques mises en file par le moteur
const intentions = [];              // prises de parole (narrPousser), dans l'ordre
const dialogues = [];               // une entrée par intention traitée par narrDialogue : { id, type, kind, ts, lignes }
let enCours = null;                 // { s, fin } : réplique en cours de lecture

const sandbox = {
  console,
  Math: MathFige, Number, String, Array, Object, Set, Map, JSON, Infinity, NaN, Boolean, RegExp, Error,
  isFinite, parseFloat, parseInt,
  Date: class extends Date {
    constructor(...a) { if (a.length) super(...a); else super(T); }
    static now() { return T; }
  },
  performance: { now: () => T },
  setTimeout: () => 0, clearTimeout: () => {}, setInterval: () => 0, clearInterval: () => {},
  document: { visibilityState: 'visible' },
  window: { speechSynthesis: {}, SpeechSynthesisUtterance: function SpeechSynthesisUtterance() {} },
  codeMarche: () => marche,
  barres: n => bougies.slice(-(n || 60)).map(b => b.slice()),
  chart: () => ({ resolution: () => '1' }),
  botEtat,
  voixActive: true,
  vivant: true,
  estProprietaireEcran: () => true,
  VOIX_FILE: [],
  voixEnCours: false,
  voixSegCourant: null,
  dialogueWorkerFini: 0,
  iaVues: new Set(),
  plateforme: s => s,
  enAnglais: s => s,
  montrer: () => {}, coeurs: () => {}, lueur: () => {}, parlerLive: () => {}, voixSegments: s => [s],
  VOIX_TTL: Number(valeurConst('VOIX_TTL')),
  NARR_TTL_MS: Number(valeurConst('NARR_TTL_MS')),
  NON_MARCHE: null,
  __unites: [],
  __intentions: intentions,
  __dialogues: dialogues,
  __pieces: [],                     // morceaux découpés, en attente d'être mis en file
  __ligneSeq: 0,
  __dialogueCourant: null,
  __lire: null,
};

// ── Chargement du vrai moteur, voix simulée, journaux ─────────────────────────
const ctx = vm.createContext(sandbox);

// Voix : seule la synthèse est remplacée. La réplique dure la durée que la bande estime (même formule).
sandbox.__lire = function (seg) {
  const duree = Math.max(3000, Math.ceil(seg.texte.length * 75 + 500));
  enCours = { s: seg, fin: T + duree };
  parle.push({ t: T, texte: seg.texte, en: !!seg.en, speaker: seg.speaker, fin: !!seg.fin, narratif: !!seg.narratif, ts: seg.ts, marche: seg.marche, ligne: seg.__ligne, id: seg.__id });
};
// Comme la bande (v12.2.45) : la réplique lue devient voixSegCourant, et une attente lue ouvre son fil.
vm.runInContext('function voixLire(seg, essai) { voixEnCours = true; voixSegCourant = seg; try { narrAttenteLue(seg); } catch (e) {} __lire(seg); }', ctx);
vm.runInContext(VOIX_AVANCER_SRC, ctx, { filename: 'voixAvancer_bande.js' });

vm.runInContext(moteur, ctx, { filename: 'narration_v12_2_45.js' });
sandbox.NON_MARCHE = vm.runInContext('(' + NON_MARCHE_SRC + ')', ctx);
vm.runInContext('lireTableau = () => __unites.map(u => ({ sens: u.sens }));', ctx);

// Journaux : prises de parole, répliques par intention, morceaux découpés (numéro de ligne), tick du moteur.
vm.runInContext(`(function () {
  const origPousser = narrPousser;
  narrPousser = function (type, donnees) {
    __intentions.push({ t: Date.now(), type, kind: donnees && donnees.kind, sujet: donnees && donnees.sujet, m: donnees && donnees.m, cote: donnees && donnees.cote, repere: donnees && donnees.repere });
    return origPousser(type, donnees);
  };
  const origDialogue = narrDialogue;
  narrDialogue = function (it) {
    const d = origDialogue(it);
    const rec = { id: __dialogues.length + 1, type: it.type, kind: it.donnees && it.donnees.kind, ts: it.ts, lignes: d ? d.fr.length : 0 };
    __dialogues.push(rec);
    __dialogueCourant = rec;
    return d;
  };
  const origDecouper = narrDecouper;
  narrDecouper = function (texte) {
    const morceaux = origDecouper(texte);
    __ligneSeq++;
    morceaux.forEach(t => __pieces.push({ ligne: __ligneSeq, texte: t, id: __dialogueCourant ? __dialogueCourant.id : null }));
    return morceaux;
  };
  const origConv = convTick;
  convTick = function () {
    __pieces.length = 0; __dialogueCourant = null;
    try { return origConv(); } finally { __pieces.length = 0; __dialogueCourant = null; }
  };
})();`, ctx, { filename: 'journaux_harnais.js' });

// Mise en file : chaque morceau reçoit le numéro de sa ligne et l'identifiant de son dialogue (mesure indépendante).
// Deux voies d'entrée dans la file sont mesurées : push (dialogue normal) et splice (urgence placée après la phrase en cours).
function mettreEnFile(items) {
  for (const it of items) {
    const k = sandbox.__pieces.findIndex(p => p.texte === it.texte);
    const p = k >= 0 ? sandbox.__pieces.splice(k, 1)[0] : null;
    it.__ligne = p ? p.ligne : undefined;
    it.__id = p ? p.id : null;
    pousses.push({ pushT: T, ts: it.ts, texte: it.texte, en: !!it.en, speaker: it.speaker, fin: !!it.fin, narratif: !!it.narratif, ligne: it.__ligne, id: it.__id });
  }
}
sandbox.VOIX_FILE.push = function (...items) {
  mettreEnFile(items);
  return Array.prototype.push.apply(sandbox.VOIX_FILE, items);
};
// Un retrait (voixAvancer) n'a aucun élément à mesurer ; seule une insertion (à partir du troisième argument) est mise en file.
sandbox.VOIX_FILE.splice = function (debut, nombre, ...items) {
  mettreEnFile(items);
  return Array.prototype.splice.call(this, debut, nombre, ...items);
};

// Référence du classifieur de la bande, s'il existe (NARR_ATTENTE). Sinon le contrôle d'équivalence est signalé absent.
let attenteBande = null;
try {
  const a = vm.runInContext('NARR_ATTENTE', ctx);
  if (Object.prototype.toString.call(a) === '[object RegExp]') attenteBande = a;
} catch (e) { attenteBande = null; }

// Avance la voix : fin de réplique (onend simulé = suite()), puis le VRAI voixAvancer de la bande.
function avancerVoix() {
  if (enCours && T >= enCours.fin) {
    const s = enCours.s;
    enCours = null;
    sandbox.voixEnCours = false;
    sandbox.voixSegCourant = null;   // fin de la réplique : cloturer() de la bande
    if (s.fin) sandbox.dialogueWorkerFini = T;
    if (typeof s.apres === 'function') { const f = s.apres; s.apres = null; try { f(); } catch (e) {} }
  }
  vm.runInContext('voixAvancer()', ctx);
}

// ── Marché synthétique ─────────────────────────────────────────────────────────
const R = (() => { let s = 20261205; return () => { s = (s * 1664525 + 1013904223) >>> 0; return s / 4294967296; }; })();
let prix = 67000, regime = 1, regimeRestant = 0;
function genererBougie(debut) {
  if (regimeRestant-- <= 0) {
    regime = [1, -1, 0, 1, -1, 0.35, -0.35][Math.floor(R() * 7)];
    regimeRestant = 5 + Math.floor(R() * 8);
  }
  const amp = 45 + R() * 35;
  const o = prix;
  const cF = o + regime * amp * (0.5 + R()) + (R() - 0.5) * amp * 0.6;
  let hF = Math.max(o, cF) + R() * amp * 0.25;
  let lF = Math.min(o, cF) - R() * amp * 0.25;
  if (R() < 0.14) hF += amp * (1 + R());   // mèche haute
  if (R() < 0.12) lF -= amp * (1 + R());   // mèche basse
  prix = cF;
  return { debut, o, cF, hF, lF, v: 100 + R() * 60 };
}
let pend = null;
function ouvrirBougie(debut) {
  pend = genererBougie(debut);
  bougies.push([debut, pend.o, pend.o, pend.o, pend.o, pend.v]);
}
function progresser(tNow) {
  const frac = Math.min(1, (tNow - pend.debut) / MINUTE);
  const c = pend.o + (pend.cF - pend.o) * frac;
  const bar = bougies[bougies.length - 1];
  bar[4] = c;
  bar[2] = Math.max(pend.o, c, pend.o + (pend.hF - pend.o) * frac);
  bar[3] = Math.min(pend.o, c, pend.o + (pend.lF - pend.o) * frac);
}
function fermerBougie() {
  const bar = bougies[bougies.length - 1];
  bar[4] = pend.cF;
  bar[2] = Math.max(pend.o, pend.cF, pend.hF);
  bar[3] = Math.min(pend.o, pend.cF, pend.lF);
}
function unitesSynthetiques(mode) {
  const sens = mode === 'pause' ? ['haut', 'haut', 'haut', 'haut', 'bas', 'bas', 'bas', 'bas'] : Array(8).fill(mode);
  return sens.map(s => ({ sens: s }));
}

// Scénario minute par minute (k = minutes écoulées depuis T0).
function scenario(k) {
  if (k === 10) vm.runInContext(`narrNouvelleNews(${JSON.stringify(NEWS_FR)}, ${JSON.stringify(NEWS_EN)})`, ctx);
  if (k === 11) vm.runInContext(`narrNouvelleNews(${JSON.stringify(NEWS_FR)}, ${JSON.stringify(NEWS_EN)})`, ctx);   // même news : ignorée
  if (k === 15) botEtat[marche] = 'preparation';
  if (k === 18) delete botEtat[marche];                                   // absence d'état : jamais une annulation
  if (k === 20) botEtat[marche] = 'entree';
  if (k === 27) botEtat[marche] = 'preparation';
  if (k === 29) botEtat[marche] = 'calme';                                // annulation explicite : contrôle positif
  if (k < 22 || k >= 26) sandbox.__unites = unitesSynthetiques(regime > 0 ? 'haut' : 'bas');
  if (k === 22) sandbox.__unites = unitesSynthetiques('pause');           // pause : petites unités haut, grosses bas
}

// Historique de 60 bougies fermées, puis la bougie en cours.
for (let i = 60; i >= 1; i--) {
  const g = genererBougie(T0 - i * MINUTE);
  bougies.push([g.debut, g.o, Math.max(g.o, g.cF, g.hF), Math.min(g.o, g.cF, g.lF), g.cF, g.v]);
}
ouvrirBougie(T0);
scenario(0);

// ── Boucle de simulation ───────────────────────────────────────────────────────
let erreurMoteur = null;
try {
  for (T = T0 + PAS; T <= FIN; T += PAS) {
    if (T % MINUTE === 0) {
      fermerBougie();
      ouvrirBougie(T);
      scenario((T - T0) / MINUTE);
    } else if (T % 2000 === 0) {
      progresser(T);
    }
    if (T % TICK_MS === 0) vm.runInContext('convTick()', ctx);
    avancerVoix();
  }
} catch (e) {
  erreurMoteur = String(e && e.stack || e).split('\n').slice(0, 4).join(' | ');
}

// ── Contrôle statique (hors simulation) ────────────────────────────────────────
// Rend toutes les variantes de chaque banque, pour chaque côté et chaque couleur. Compte les variantes distinctes
// (texte complet), les tendances sans LONG ni SHORT, les accolades non remplies et les variantes rejetées par une garde.
const STATIQUE_SRC = `function (DIRECTION, AVEC_SENS, TITRE_FR, TITRE_EN) {
  const cotes = ['haut', 'bas', 'sur'];
  const sansSens = [], accolades = [];
  const controle = (texte, ou) => {
    if (/[{}]/.test(texte)) accolades.push(ou + ' : ' + texte);
    if (DIRECTION.test(texte) && !AVEC_SENS.test(texte)) sansSens.push(ou + ' : ' + texte);
  };
  const ctxDe = (cote, verte, kind) => narrContexte({
    kind, cote, verte, tEn: 1764892860,
    titre: TITRE_FR, titre_en: TITRE_EN,
    petit: verte ? 'haut' : 'bas', gros: verte ? 'bas' : 'haut', meche: 'haut', sujet: 'flip', tresGrande: false
  });
  const thomas = {}, leila = {}, groupes = {};
  let thomasRejetees = 0;
  for (const cote of cotes) {
    for (const verte of [true, false]) {
      const ctx = ctxDe(cote, verte, 'flip_vert');
      const brutes = NARR_GROUPES.res_t || [];
      const rendues = brutes.map(v => narrRendre(v, ctx)).filter(Boolean);
      thomasRejetees += brutes.length - rendues.length;
      rendues.forEach(r => { r.fr.forEach(l => controle(l[1], 'res_t ' + cote)); r.en.forEach(l => controle(l[1], 'res_t ' + cote)); });
      thomas[cote + (verte ? '_verte' : '_rouge')] = {
        variantes: brutes.length, rendues: rendues.length,
        distinctes: new Set(rendues.map(r => r.fr.map(l => l[1]).join(' '))).size
      };
    }
    const ouv = NARR_VERDICT_OUV[cote], rai = NARR_VERDICT_RAISON[cote];
    let dirsTotal = 0, dirsRejetees = 0;
    ouv.fr.forEach((o, a) => rai.fr.forEach((r, b) => {
      dirsTotal++;
      const fr = o + ' : ' + r + '.', en = ouv.en[a] + ': ' + rai.en[b] + '.';
      if (NARR_GARDE.test(fr) || NON_MARCHE.test(fr) || NARR_GARDE.test(en) || NON_MARCHE.test(en)) dirsRejetees++;
    }));
    const cands = narrLeila('flip_vert', cote);
    cands.forEach(c => { controle(c.fr[0][1], 'leila ' + cote); controle(c.en[0][1], 'leila ' + cote); });
    leila[cote] = {
      candidats: cands.length,
      directions: new Set(cands.map(c => narrPhrases(c.fr[0][1])[0])).size,
      directionsTotal: dirsTotal, directionsRejetees: dirsRejetees
    };
  }
  for (const g of Object.keys(NARR_GROUPES)) {
    let rendues = 0;
    for (const cote of cotes) for (const verte of [true, false]) {
      const ctx = ctxDe(cote, verte, 'pause');
      for (const v of NARR_GROUPES[g]) {
        const r = narrRendre(v, ctx);
        if (r) { rendues++; r.fr.forEach(l => controle(l[1], g)); r.en.forEach(l => controle(l[1], g)); }
      }
    }
    groupes[g] = { variantes: NARR_GROUPES[g].length, rendues };
  }
  return {
    thomas, leila, groupes, thomasRejetees,
    sansSens: sansSens.length, sansSensDetail: [...new Set(sansSens)].slice(0, 8),
    accolades: accolades.length, accoladesDetail: accolades.slice(0, 8)
  };
}`;
let statique;
try {
  statique = vm.runInContext('(' + STATIQUE_SRC + ')', ctx)(DIRECTION, AVEC_SENS, NEWS_FR, NEWS_EN);
} catch (e) {
  statique = { erreur: String(e && e.message || e) };
}

// Attentes de clôture (statique) : verdicts sans attente, phrases classées, équivalence avec la bande.
function statiqueAttentes() {
  const narrRendre = vm.runInContext('narrRendre', ctx);
  const narrContexte = vm.runInContext('narrContexte', ctx);
  const narrLeila = vm.runInContext('narrLeila', ctx);
  const GROUPES = vm.runInContext('NARR_GROUPES', ctx);
  const RES = vm.runInContext('NARR_RES', ctx);
  const cotes = ['haut', 'bas', 'sur'];
  const ctxDe = (cote, verte, kind) => narrContexte({
    kind, cote, verte, tEn: 1764892860,
    titre: NEWS_FR, titre_en: NEWS_EN,
    petit: verte ? 'haut' : 'bas', gros: verte ? 'bas' : 'haut', meche: 'haut', sujet: 'flip', tresGrande: false
  });
  const verdicts = [], textesVerdict = [], textesAutres = [], nonClasses = new Set();
  const verifierVerdict = (t, ou) => { textesVerdict.push(t); if (ATTENTE_REF.test(t)) verdicts.push(ou + ' : ' + t); };
  // 1. Verdicts : annonce de Thomas et candidats de Leïla. Aucun ne doit ouvrir une attente.
  for (const cote of cotes) for (const verte of [true, false]) {
    const c2 = ctxDe(cote, verte, 'flip_vert');
    for (const v of GROUPES.res_t) {
      const r = narrRendre(v, c2);
      if (r) for (const l of [...r.fr, ...r.en]) verifierVerdict(l[1], 'res_t ' + cote);
    }
  }
  for (const kind of Object.keys(RES)) for (const cote of cotes) for (const c of narrLeila(kind, cote)) {
    verifierVerdict(c.fr[0][1], 'verdict ' + kind + ' ' + cote);
    verifierVerdict(c.en[0][1], 'verdict ' + kind + ' ' + cote);
  }
  // 2. Autres répliques : chaque phrase qui parle d'une clôture est une attente classée, ou un constat autorisé.
  for (const g of Object.keys(GROUPES)) {
    if (g === 'res_t') continue;
    for (const verte of [true, false]) {
      const c2 = ctxDe('haut', verte, 'pause');
      for (const v of GROUPES[g]) {
        const r = narrRendre(v, c2);
        if (!r) continue;
        for (const l of [...r.fr, ...r.en]) {
          textesAutres.push(l[1]);
          if (CLOTURE_MOT.test(l[1]) && !ATTENTE_REF.test(l[1]) && !CONSTAT_AUTORISE.has(l[1]) && !CONSTAT_BOUGIE.test(l[1])) nonClasses.add(g + ' : ' + l[1]);
        }
      }
    }
  }
  // 3. Équivalence : quand la bande définit NARR_ATTENTE, elle classe comme la référence chaque phrase rendue.
  let equivalence = 0;
  if (attenteBande) for (const t of [...textesVerdict, ...textesAutres]) if (attenteBande.test(t) !== ATTENTE_REF.test(t)) equivalence++;
  return {
    verdictsAvecAttente: verdicts.length,
    verdictsAvecAttenteDetail: verdicts.slice(0, 8),
    attenteNonClassee: [...nonClasses].slice(0, 60),
    attenteAbsente: !attenteBande,
    attenteEquivalence: equivalence
  };
}
try {
  Object.assign(statique, statiqueAttentes());
} catch (e) {
  statique.erreurAttentes = String(e && e.message || e);
}

// ── Mesures de la simulation ───────────────────────────────────────────────────
const NARR_GARDE = vm.runInContext('NARR_GARDE', ctx);
const minutes = t => Math.round((t - T0) / MINUTE);
const mmss = t => { const s = Math.round((t - T0) / 1000); return String(Math.floor(s / 60)).padStart(2, '0') + ':' + String(s % 60).padStart(2, '0'); };
const norm = s => String(s).toLowerCase().replace(/\s+/g, ' ').trim();

// Lignes lues : les morceaux d'une même réplique (même numéro de ligne) sont recollés, dans l'ordre de lecture.
const lignesMap = new Map();
for (const p of parle) {
  if (p.ligne === undefined) continue;
  const l = lignesMap.get(p.ligne);
  if (l) { l.texte += ' ' + p.texte; l.morceaux++; }
  else lignesMap.set(p.ligne, { t: p.t, ts: p.ts, en: p.en, id: p.id, speaker: p.speaker, texte: p.texte, morceaux: 1 });
}
const lignesLues = [...lignesMap.values()];

// 1. Répétition d'une réplique entière dans les 30 minutes (FR et EN séparés).
const derniereLigne = new Map(), repetitions = [];
for (const l of lignesLues) {
  const cle = (l.en ? 'en|' : 'fr|') + norm(l.texte);
  if (derniereLigne.has(cle) && l.t - derniereLigne.get(cle) < 30 * MINUTE) repetitions.push({ min: minutes(l.t), texte: l.texte });
  derniereLigne.set(cle, l.t);
}
// 1b. Répétition d'une phrase (25 caractères ou plus) dans les 30 minutes.
const phrasesDe = t => (String(t).match(/[^.!?]+[.!?]*/g) || []).map(s => norm(s)).filter(s => s.length >= 25);
const dernierePhrase = new Map(), repetitionsPhrase = [];
for (const l of lignesLues) for (const s of phrasesDe(l.texte)) {
  if (dernierePhrase.has(s) && l.t - dernierePhrase.get(s) < 30 * MINUTE) repetitionsPhrase.push({ min: minutes(l.t), texte: s });
  dernierePhrase.set(s, l.t);
}
// 2. Gardes : aucune réplique lue ne contient un mot interdit ni un chiffre.
const gardes = lignesLues.filter(l => sandbox.NON_MARCHE.test(l.texte) || NARR_GARDE.test(l.texte)).map(l => ({ min: minutes(l.t), texte: l.texte }));
// 3. Tendance, retournement ou pause : LONG ou SHORT en toutes lettres, dans la même réplique.
const sansSens = lignesLues.filter(l => DIRECTION.test(l.texte) && !AVEC_SENS.test(l.texte)).map(l => ({ min: minutes(l.t), texte: l.texte }));
// 4. Latence : délai entre la mise en file et la lecture, par morceau.
const latences = parle.map(p => p.t - p.ts).sort((a, b) => a - b);
const pct = q => latences.length ? latences[Math.min(latences.length - 1, Math.floor(q * latences.length))] : null;
// 5. Intentions par type ; annulations de préparation.
const parType = {};
for (const i of intentions) parType[i.type] = (parType[i.type] || 0) + 1;
const annulations = intentions.filter(i => /annul/i.test(String(i.kind || '') + String(i.sujet || '') + String(i.type || '')));

// 6. Chaque intention d'un type donné est traitée, et sa réplique est lue. Délai intention → première lecture.
function sansParole(type) {
  const liste = [], utilises = new Set(), delais = [];
  for (const i of intentions.filter(x => x.type === type && x.t <= FIN - 60000)) {
    const d = dialogues.find(x => x.type === type && x.ts === i.t && !utilises.has(x.id));
    if (!d) { liste.push({ min: minutes(i.t), motif: 'jamais traité' }); continue; }
    utilises.add(d.id);
    const lues = parle.filter(p => p.id === d.id);
    if (!lues.length) { liste.push({ min: minutes(i.t), motif: d.lignes ? 'non lu' : 'aucune réplique' }); continue; }
    delais.push(Math.min(...lues.map(p => p.t)) - i.t);
  }
  return { liste, delais: delais.sort((a, b) => a - b) };
}
const verdictsMesure = sansParole('resultat');
const newsMesure = sansParole('news');
const resultats = intentions.filter(i => i.type === 'resultat' && i.t <= FIN - 60000);
const newsIntentions = intentions.filter(i => i.type === 'news');
// 7. News : une seule fois en français, une seule fois en anglais.
const newsLuesFR = lignesLues.filter(l => !l.en && /réunion exceptionnelle/i.test(l.texte)).length;
const newsLuesEN = lignesLues.filter(l => l.en && /emergency meeting/i.test(l.texte)).length;
// 8. Pause du tableau : dans les 15 minutes qui suivent, LONG et SHORT sont dits.
const pauses = intentions.filter(i => i.type === 'pause');
let pauseLongEtShort = null;
if (pauses.length) {
  const debut = pauses[0].t;
  const texte = lignesLues.filter(l => l.t >= debut && l.t <= debut + 15 * MINUTE).map(l => l.texte).join(' ');
  pauseLongEtShort = /\blong\b/i.test(texte) && /\bshort\b/i.test(texte);
}
// 9. Débit : une réplique lue dans chacune des quatre fenêtres de 10 minutes.
const lectureParFenetre10min = [0, 10, 20, 30].map(a => parle.filter(p => p.t >= T0 + a * MINUTE && p.t < T0 + (a + 10) * MINUTE).length);
// 10. Attentes de clôture : une attente lue (FR) reçoit son résultat à la clôture suivante, dans les 10 s.
const attentesSansResultat = [];
let attentesEvaluees = 0;
for (const l of lignesLues) {
  if (l.en || !ATTENTE_REF.test(l.texte)) continue;
  // La clôture visée est celle de la bougie où l'attente a été écrite (ts), pas celle de sa lecture : une lecture en file
  // peut arriver après cette clôture, et le verdict sort alors à l'heure de la lecture (v12.2.45).
  const cloture = Math.floor((l.ts ?? l.t) / MINUTE) * MINUTE + MINUTE;
  if (cloture + FENETRE_RESULTAT_MS > FIN) continue;
  attentesEvaluees++;
  const fin = Math.max(cloture, l.t) + FENETRE_RESULTAT_MS;
  if (!intentions.some(i => i.type === 'resultat' && i.t >= cloture && i.t <= fin)) {
    attentesSansResultat.push({ lue: mmss(l.t), cloture: mmss(cloture), texte: l.texte });
  }
}
// 11. Répliques coupées : une ligne commencée doit être lue en entier (aucun morceau retiré de la file).
const poussesParLigne = new Map(), lusParLigne = new Map();
for (const p of pousses) if (p.ligne !== undefined && p.pushT <= FIN - 60000) poussesParLigne.set(p.ligne, (poussesParLigne.get(p.ligne) || 0) + 1);
for (const p of parle) if (p.ligne !== undefined) lusParLigne.set(p.ligne, (lusParLigne.get(p.ligne) || 0) + 1);
const phrasesCoupees = [];
for (const [ligne, n] of poussesParLigne) {
  const lus = lusParLigne.get(ligne) || 0;
  if (lus > 0 && lus < n) phrasesCoupees.push({ ligne, lues: lus, poussees: n });
}
// 12. Longueur des morceaux mis en file (plafond de 110 caractères).
const morceauMaxCar = pousses.reduce((m, p) => Math.max(m, p.texte.length), 0);
const morceauxTropLongs = pousses.filter(p => p.texte.length > MORCEAU_MAX_CAR).length;

// ── Micro-scénarios (après les mesures : ils écrivent dans les journaux) ───────
function microScenarios() {
  const out = {};
  const essai = (nom, f) => { try { out[nom] = f(); } catch (e) { out[nom] = { ok: false, erreur: String(e && e.message || e) }; } };
  // Chaque micro-scénario repart d'un moteur vide, y compris la mémoire des verdicts (un verdict par bougie) : il ne voit pas les bougies de la simulation.
  const vide = () => { vm.runInContext('narrIntentions = []; narrFils = []; narrVerdictsBougie.clear();', ctx); sandbox.VOIX_FILE.length = 0; };
  const rA = (t, c) => ({ en: { t, o: 100, h: 102, l: 99, c, etendue: 3, corps: 1, haut: 1, bas: 1, verte: c >= 100 }, ferme: [] });

  // Urgence (news, résultat) : elle passe après la fin de la phrase en cours (narrPlacerUrgent), sans rien retirer de la file.
  essai('urgence_placee_apres_la_phrase_sans_rien_retirer', () => {
    const R = (texte, ligne) => ({ texte, narratif: true, ligne, ts: T, marche: 'BTC' });
    const U = (texte, ligne) => ({ texte, narratif: true, ligne, ts: T, marche: 'BTC', urgence: true });
    const placer = (courant, initiale, urgente) => {
      vide();
      sandbox.voixSegCourant = courant;
      sandbox.VOIX_FILE.push(...initiale);
      sandbox.__bloc = urgente;
      vm.runInContext('narrPlacerUrgent(__bloc)', ctx);
      const apres = sandbox.VOIX_FILE.map(i => i.texte);
      const sansUrgence = apres.filter(t => !urgente.some(u => u.texte === t));
      const intact = sansUrgence.join('|') === initiale.map(i => i.texte).join('|') && apres.length === initiale.length + urgente.length;
      return { apres: apres.join(' | '), intact };
    };
    // 1. Phrase en cours (« début de la phrase ») : l'urgence se place après « suite de la phrase. », avant la suite de la réplique.
    const enCours = placer({ ligne: 7, texte: 'début de la phrase', narratif: true },
      [R('suite de la phrase.', 7), R('phrase suivante, même réplique.', 7), R('autre réplique', 8)], [U('NEWS URGENTE.', 90)]);
    // 2. Aucune réplique en cours : l'urgence va en tête, après les urgences déjà en file (ordre conservé).
    const sansCourant = placer(null, [U('urgence précédente.', 50), R('réplique normale', 8)], [U('NEWS URGENTE.', 90)]);
    // 3. Phrase en cours déjà finie (« phrase finie. ») : l'urgence passe tout de suite, en tête.
    const finie = placer({ ligne: 7, texte: 'phrase finie.', narratif: true },
      [R('reste de la réplique', 7), R('autre réplique', 8)], [U('NEWS URGENTE.', 90)]);
    const ok = enCours.intact && sansCourant.intact && finie.intact
      && enCours.apres === 'suite de la phrase. | NEWS URGENTE. | phrase suivante, même réplique. | autre réplique'
      && sansCourant.apres === 'urgence précédente. | NEWS URGENTE. | réplique normale'
      && finie.apres === 'NEWS URGENTE. | reste de la réplique | autre réplique';
    vide();
    sandbox.voixSegCourant = null;
    return { ok, enCours: enCours.apres, sansCourant: sansCourant.apres, finie: finie.apres };
  });

  essai('news_sans_bougies_reste_en_file', () => {
    vide();
    const barresOrig = sandbox.barres;
    sandbox.barres = () => [];
    vm.runInContext('narrNouvelleNews("Une annonce de test sans bougies", "A test announcement without candles")', ctx);
    const attendue = vm.runInContext('narrIntentions.filter(i => i.type === "news").length', ctx);
    vm.runInContext('convTick()', ctx);
    const gardee = vm.runInContext('narrIntentions.filter(i => i.type === "news").length', ctx);
    sandbox.barres = barresOrig;
    const avant = pousses.length;
    vm.runInContext('convTick()', ctx);
    const consommee = vm.runInContext('narrIntentions.filter(i => i.type === "news").length', ctx) === 0;
    const miseEnFile = pousses.slice(avant).some(p => /annonce de test sans bougies/i.test(p.texte));
    vide();
    return { ok: attendue === 1 && gardee === 1 && consommee && miseEnFile, attendue, gardee, consommee, miseEnFile };
  });

  essai('retracement_baissier_dans_fond_haussier', () => {
    vide();
    sandbox.__unites = [
      ...Array.from({ length: 4 }, (_, i) => ({ nom: 'M' + (i + 1), sens: 'bas' })),
      ...Array.from({ length: 3 }, (_, i) => ({ nom: 'M' + (i + 5), sens: 'neutre' })),
      ...Array.from({ length: 4 }, (_, i) => ({ nom: 'H' + (i + 1), sens: 'haut' })),
    ];
    sandbox.__dTendance = { m: 'BTC', sujet: 'grande', verte: false, dernier: { verte: false } };
    const contexte = vm.runInContext('narrContexte(__dTendance)', ctx);
    const dialogue = vm.runInContext('narrDialogue({ type: "debat", donnees: __dTendance })', ctx);
    const fr = dialogue ? dialogue.fr.map(x => x[1]).join(' ') : '';
    const en = dialogue ? dialogue.en.map(x => x[1]).join(' ') : '';
    const ok = contexte.structure && contexte.structure.etat === 'retracement'
      && contexte.structure.biais_fond === 'haussier'
      && contexte.structure.mouvement_local === 'baissier'
      && /retracement/i.test(fr) && /short/i.test(fr)
      && /bullish/i.test(en)
      && !/short bias/i.test(en);
    vide();
    return { ok, biais_fond: contexte.structure && contexte.structure.biais_fond,
      mouvement_local: contexte.structure && contexte.structure.mouvement_local, fr, en };
  });

  essai('rebond_haussier_dans_fond_baissier', () => {
    vide();
    sandbox.__unites = [
      ...Array.from({ length: 4 }, (_, i) => ({ nom: 'M' + (i + 1), sens: 'haut' })),
      ...Array.from({ length: 3 }, (_, i) => ({ nom: 'M' + (i + 5), sens: 'neutre' })),
      ...Array.from({ length: 4 }, (_, i) => ({ nom: 'H' + (i + 1), sens: 'bas' })),
    ];
    sandbox.__dTendance = { m: 'GOLD', sujet: 'grande', verte: true, dernier: { verte: true } };
    const contexte = vm.runInContext('narrContexte(__dTendance)', ctx);
    const dialogue = vm.runInContext('narrDialogue({ type: "debat", donnees: __dTendance })', ctx);
    const fr = dialogue ? dialogue.fr.map(x => x[1]).join(' ') : '';
    const en = dialogue ? dialogue.en.map(x => x[1]).join(' ') : '';
    const ok = contexte.structure && contexte.structure.etat === 'rebond'
      && contexte.structure.biais_fond === 'baissier'
      && contexte.structure.mouvement_local === 'haussier'
      && /rebond/i.test(fr) && /long/i.test(fr)
      && /bearish/i.test(en)
      && !/long bias/i.test(en);
    vide();
    return { ok, biais_fond: contexte.structure && contexte.structure.biais_fond,
      mouvement_local: contexte.structure && contexte.structure.mouvement_local, fr, en };
  });

  essai('biais_macro_ambigu_ne_devient_pas_un_retracement', () => {
    vide();
    sandbox.__unites = [
      ...Array.from({ length: 4 }, (_, i) => ({ nom: 'M' + (i + 1), sens: 'bas' })),
      ...Array.from({ length: 3 }, (_, i) => ({ nom: 'M' + (i + 5), sens: 'neutre' })),
      { nom: 'H1', sens: 'haut' }, { nom: 'H2', sens: 'haut' },
      { nom: 'H4', sens: 'neutre' }, { nom: 'D1', sens: 'neutre' },
    ];
    sandbox.__dTendance = { m: 'BTC', sujet: 'grande', verte: false, dernier: { verte: false } };
    const contexte = vm.runInContext('narrContexte(__dTendance)', ctx);
    const ok = contexte.structure === null;
    vide();
    return { ok, structure: contexte.structure };
  });

  essai('news_classee_par_marche', () => {
    vide();
    sandbox.__unites = Array.from({ length: 11 }, (_, i) => ({ nom: 'U' + i, sens: 'haut' }));
    vm.runInContext('narrNouvelleNews("Décision de la banque centrale", "Central bank decision", "HIGH", ["BTC", "GOLD"], { BTC: "BULLISH", GOLD: "BEARISH" })', ctx);
    sandbox.__newsIntent = vm.runInContext('narrIntentions.find(x => x.type === "news")', ctx);
    const it = sandbox.__newsIntent;
    const dialogue = vm.runInContext('narrDialogue(__newsIntent)', ctx);
    const fr = dialogue ? dialogue.fr.map(x => x[1]).join(' ') : '';
    const en = dialogue ? dialogue.en.map(x => x[1]).join(' ') : '';
    const ok = !!it && /impact élevé/i.test(fr) && /BTC/i.test(fr) && /haussier/i.test(fr)
      && /Gold/i.test(fr) && /baissier/i.test(fr) && /high impact/i.test(en)
      && /bullish/i.test(en) && /bearish/i.test(en);
    vide();
    return { ok, fr, en };
  });

  essai('un_seul_fil_par_bougie_et_par_sorte', () => {
    vide();
    sandbox.__r1 = rA(T0 + 10 * MINUTE, 101);
    sandbox.__r2 = rA(T0 + 11 * MINUTE, 102);
    const compte = () => vm.runInContext('narrFils.filter(f => f.kind === "manip_haut").length', ctx);
    vm.runInContext('narrOuvrirUnique("manip_haut", "BTC", __r1, 100, "meche_haut")', ctx); const a = compte();
    vm.runInContext('narrOuvrirUnique("manip_haut", "BTC", __r1, 100, "meche_haut")', ctx); const b = compte();
    vm.runInContext('narrOuvrirUnique("manip_haut", "BTC", __r2, 101, "meche_haut")', ctx); const c = compte();
    vide();
    return { ok: a === 1 && b === 1 && c === 2, fils: [a, b, c] };
  });

  essai('repere_de_meche_du_manip', () => {
    const m = vm.runInContext('narrManip({ haut: 10, bas: 0, corps: 1, h: 100, l: 90, etendue: 10 }, 5)', ctx);
    return { ok: !!m && m.kind === 'manip_haut' && m.repere === 'meche_haut', kind: m && m.kind, repere: m && m.repere };
  });

  essai('repere_repris_par_le_resultat', () => {
    vide();
    sandbox.__r1 = rA(T0 + 10 * MINUTE, 101);
    vm.runInContext('narrOuvrir("manip_haut", "BTC", __r1, 100, "meche_haut")', ctx);
    const avantRes = intentions.length;
    vm.runInContext('narrResoudre("BTC", { t: __r1.en.t, c: 101, verte: true })', ctx);
    const res = intentions.slice(avantRes).filter(i => i.type === 'resultat');
    vide();
    return { ok: res.length === 1 && res[0].repere === 'meche_haut' && res[0].cote === 'haut', resultats: res.map(i => ({ repere: i.repere, cote: i.cote })) };
  });

  essai('attente_lue_ouvre_son_fil', () => {
    vide();
    const r = vm.runInContext('narrMarche()', ctx);
    const tEn = r.en.t;
    sandbox.__seg = { texte: 'On attend la clôture pour confirmer le sens.', narratif: true, marche: 'BTC', en: false, speaker: 't', ligne: 99999, ts: T };
    vm.runInContext('narrAttenteLue(__seg)', ctx);
    const ouvert = vm.runInContext(`narrFils.some(f => f.kind === "debat" && f.tEn === ${tEn})`, ctx);
    vm.runInContext('narrFils = []', ctx);
    sandbox.__seg2 = { texte: 'Rien d’autre : pas de cassure, pas de mèche.', narratif: true, marche: 'BTC', en: false, speaker: 'l', ligne: 99998, ts: T };
    vm.runInContext('narrAttenteLue(__seg2)', ctx);
    const sansAttente = vm.runInContext('narrFils.length', ctx) === 0;
    vide();
    return { ok: ouvert && sansAttente, ouvert, sansAttente };
  });

  // Attente tardive : lue après la clôture de la bougie où elle a été écrite (tEn), son verdict est dû tout de suite, une seule fois pour cette bougie.
  essai('attente_tardive_donne_son_verdict_une_seule_fois', () => {
    vide();
    const tClose = T0 + 300 * MINUTE;                        // bougie hors de la simulation
    const bougiesTard = [];
    for (let i = 8; i >= 1; i--) bougiesTard.push([tClose - i * MINUTE, 100, 101, 99, 100, 1]);
    bougiesTard.push([tClose, 100, 103, 99, 102, 1]);         // clôturée : haut (102 > 100)
    bougiesTard.push([tClose + MINUTE, 102, 103, 101, 102, 1]);   // bougie en cours au moment de la lecture
    const barresOrig = sandbox.barres;
    sandbox.barres = () => bougiesTard.map(b => b.slice());
    sandbox.__segTard = { texte: 'On attend la clôture pour confirmer le sens.', narratif: true, marche: 'BTC', en: false, speaker: 't', ligne: 99997, ts: T, tEn: tClose };
    const avantRes = intentions.length;
    vm.runInContext('narrAttenteLue(__segTard)', ctx);        // première lecture : verdict dû tout de suite
    vm.runInContext('narrAttenteLue(__segTard)', ctx);        // seconde lecture de la même bougie : pas de second verdict
    const res = intentions.slice(avantRes).filter(i => i.type === 'resultat');
    const fils = vm.runInContext('narrFils.length', ctx);
    sandbox.barres = barresOrig;
    vide();
    return { ok: res.length === 1 && res[0].kind === 'debat' && res[0].cote === 'haut' && fils === 0, resultats: res.map(i => ({ kind: i.kind, cote: i.cote })), fils };
  });

  return out;
}

const sortie = {
  ok: erreurMoteur === null,
  erreurMoteur,
  minutesSimulees: DUREE_MIN,
  pasMs: PAS,
  phrasesMises: pousses.length,
  phrasesLues: parle.length,
  lignesLues: lignesLues.length,
  phrasesDistinctes: new Set(lignesLues.map(l => norm(l.texte))).size,
  repetitions30min: repetitions.length,
  repetitionsDetail: repetitions.slice(0, 8),
  repetitionsPhrase30min: repetitionsPhrase.length,
  repetitionsPhraseDetail: repetitionsPhrase.slice(0, 8),
  gardes: gardes.length,
  gardesDetail: gardes.slice(0, 8),
  sansSens: sansSens.length,
  sansSensDetail: sansSens.slice(0, 8),
  latenceMaxMs: latences.length ? latences[latences.length - 1] : null,
  latenceP90Ms: pct(0.9),
  delaiVerdictMaxMs: verdictsMesure.delais.length ? verdictsMesure.delais[verdictsMesure.delais.length - 1] : null,
  delaiVerdictMedianeMs: verdictsMesure.delais.length ? verdictsMesure.delais[Math.floor(verdictsMesure.delais.length / 2)] : null,
  verdicts: resultats.length,
  resultatsSansParole: verdictsMesure.liste.length,
  resultatsSansParoleDetail: verdictsMesure.liste.slice(0, 8),
  intentionsParType: parType,
  annulations: annulations.map(a => ({ min: minutes(a.t), kind: a.kind, sujet: a.sujet, type: a.type })),
  newsIntentions: newsIntentions.length,
  newsLuesFR,
  newsLuesEN,
  newsSansParole: newsMesure.liste.length,
  newsSansParoleDetail: newsMesure.liste.slice(0, 8),
  pauses: pauses.length,
  pauseLongEtShort,
  lectureParFenetre10min,
  attentesEvaluees,
  attentesSansResultat: attentesSansResultat.length,
  attentesSansResultatDetail: attentesSansResultat.slice(0, 8),
  phrasesCoupees: phrasesCoupees.length,
  phrasesCoupeesDetail: phrasesCoupees.slice(0, 8),
  morceauMaxCar,
  morceauxTropLongs,
  statique,
  echantillon: lignesLues.slice(0, 40).map(l => ({ min: mmss(l.t), sp: l.speaker, en: l.en, texte: l.texte })),
};
try {
  sortie.micro = microScenarios();
} catch (e) {
  sortie.micro = { erreur: String(e && e.message || e) };
}
process.stdout.write(JSON.stringify(sortie) + '\n');
