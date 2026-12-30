// ALIGN — boîte aux lettres TradingView (Cloudflare Worker + Durable Object).
// Rôle : transport isolé des flux TradingView. La source officielle des signaux est ALIGN_TABLEAU.
// Le flux MTF V25 ci-dessous est conservé pour compatibilité historique, sans autorité d'entrée
// en mode ALIGN_TABLEAU_CANONICAL_ONLY. Les événements officiels vont dans la boîte TABLEAU
// séparée, puis dans TableauStore ; le Worker ne recalcule aucun prix.
//
// Stockage : un Durable Object par marché (lecture toujours à jour, contrairement
// à KV dont le cache peut dépasser la fenêtre de fraîcheur de 30 s du bridge).
// Dans chaque marché, un emplacement par timeframe (« tf:<TF> ») : une alerte M1 ou M3 n'écrase
// jamais le dernier plan M15, car les alertes de tous les graphiques partent à la même minute.
//
// Routes :
//   POST /ingest/tradingview                  ← webhook TradingView, SANS jeton dans l'URL :
//                                               accepté seulement depuis les 4 IP officielles de TradingView
//   POST /ingest/<ALIGN_TV_INGEST_TOKEN>      ← envoi manuel / tests (jeton)
//   GET  /mailbox?symbol=BTCUSD               ← lecture (Authorization: Bearer <ALIGN_TV_MAILBOX_TOKEN>) :
//                                               « payloads » = dernier message de CHAQUE timeframe ;
//                                               « payload » = le plus récent (compatibilité)
//   GET  /micropulse?symbol=BTCUSD            ← lecture des événements MICROPULSE_SIMPLE (même jeton que /mailbox)
//   GET  /tableau?symbol=XAUUSD               ← lecture des événements ALIGN_TABLEAU (même jeton)
//   POST /historique                          ← copie durable de l'historique (même jeton) : ajout seul, jamais d'effacement ni de remplacement
//   GET  /historique?apres=<clé>&limite=100   ← relecture page par page (même jeton)
//   GET  /health                              ← santé, sans secret
// Source MICROPULSE_SIMPLE (scalp M1, indicateur indépendant) : boîte SÉPARÉE (« MICRO:<symbole> »), jamais mélangée
// aux boîtes ALIGN ; /mailbox ne la sert pas. Le marché vient du graphique réel (tickerid), jamais d'un libellé libre.
// Liaison : ALIGN_TV_MAILBOX (Durable Object). Secrets : ALIGN_TV_INGEST_TOKEN, ALIGN_TV_MAILBOX_TOKEN.

const SOURCE = "ALIGN_MTF_PRO_V25"; // compatibilité MTF historique, non canonique
const MICRO_SOURCE = "MICROPULSE_SIMPLE";
const MICRO_EVENTS = new Set(["ENTRY_LONG", "ENTRY_SHORT", "SORTIE_LONG", "SORTIE_SHORT"]);
const TABLEAU_SOURCE = "ALIGN_TABLEAU"; // indicateur unique du graphique : boîte SÉPARÉE (« TABLEAU:<symbole> »)
const TABLEAU_EVENTS = new Set(["PLAN", "PLAN_EFFACE", "TP1", "TP2", "TP3", "STOP_DEPLACE", "CASSURE_HAUT", "CASSURE_BAS", "RETOURNEMENT", "PREPARATION", "OBJECTIF_DEPLACE",
  "TENDANCE", "ZONE", "CASSURE_ZONE",
  "ZONE_APPROCHEE", "PROGRESSION", "REFUS",
]); // même liste que EVENEMENTS dans align_tableau_source.py (contrôlée par un test)
// Ce qui ouvre, fait vivre ou ferme une position : gardé 24 h, pour qu'une coupure du robot ou du pont ne perde rien.
// Le reste (informations, pré-alertes) n'a plus de valeur après 10 minutes.
export const TABLEAU_DURABLES = new Set(["PLAN", "PLAN_EFFACE", "TP1", "TP2", "TP3", "STOP_DEPLACE", "RETOURNEMENT", "OBJECTIF_DEPLACE"]);
export const TABLEAU_CONSERVATION_MS = 24 * 60 * 60 * 1000;
const TABLEAU_NIVEAUX = ["entry", "sl", "tp1", "tp2", "tp3", "stop_suiveur", "niveau", "zone_low", "zone_high"];
const SYMBOLS = new Set(["BTCUSD", "XAUUSD"]);
const MAX_BODY = 32768;
const HISTORIQUE_MAX_CORPS = 1024 * 1024;
const HISTORIQUE_MAX_LIGNES = 100;
const HISTORIQUE_CLE = /^[hb]:[A-Za-z0-9_.-]{1,60}$/; // h = alerte ou position, b = bougies d'une journée
const MAX_AGE_MS = 10 * 60 * 1000; // au-delà de 10 min, le message n'est plus servi
const MICRO_MAX_AGE_MS = 10 * 60 * 1000; // idem pour Micropulse (le bot, lui, n'annonce rien au-delà de 3 min)
const SANS_TIMEFRAME = "SANS_TF"; // alerte sans timeframe lisible : rangée à part, jamais écrasée
// Canal séparé pour la scène Thomas/Leïla. Il utilise un ID DO distinct de BTCUSD/XAUUSD.
const SHOW_ORIGIN = "https://adelkhatra-bit.github.io";
const SHOW_MAX_AGE_MS = 60 * 1000;
const SHOW_MIN_INTERVAL_MS = 12 * 1000;
const SHOW_MAX_MESSAGE = 2048;
// IP d'envoi publiées par TradingView (support.tradingview.com, « About webhooks »).
const TRADINGVIEW_IPS = new Set(["52.89.214.238", "34.212.75.30", "54.218.53.128", "52.32.178.7"]);

// Le marché déclaré doit correspondre au graphique réel (syminfo.tickerid) : jamais de mélange
// (18/11 : alertes NAS100/XAUUSD envoyées avec « BTCUSD »). Même règle que align_tv_bridge.py.
const TICKER_MARKERS = {
  BTCUSD: ["BTC", "XBT"],
  XAUUSD: ["XAU", "GOLD"],
};

export function tickerMatchesSymbol(symbol, tickerid) {
  const ticker = String(tickerid || "").trim().slice(0, 64).toUpperCase().split(":").pop();
  if (!ticker) return false;
  const hits = Object.keys(TICKER_MARKERS).filter((m) => TICKER_MARKERS[m].some((k) => ticker.includes(k)));
  return hits.length === 1 && hits[0] === symbol;
}

// Marché d'un graphique : exactement un des deux marchés doit correspondre, sinon null (jamais de devinette).
export function symbolFromTicker(tickerid) {
  const ticker = String(tickerid || "").trim().slice(0, 64).toUpperCase().split(":").pop();
  if (!ticker) return null;
  const hits = Object.keys(TICKER_MARKERS).filter((m) => TICKER_MARKERS[m].some((k) => ticker.includes(k)));
  return hits.length === 1 ? hits[0] : null;
}

// Événement Micropulse : champs connus seulement, rien d'autre n'est conservé.
export function nettoyerMicropulse(payload) {
  if (!payload || payload.source !== MICRO_SOURCE) return null;
  const event = String(payload.event || "").trim().toUpperCase();
  if (!MICRO_EVENTS.has(event)) return null;
  const symbol = symbolFromTicker(payload.tickerid);
  if (!symbol) return null;
  const propre = { source: MICRO_SOURCE, event, symbol, tickerid: String(payload.tickerid).slice(0, 64) };
  // Micropulse est un scalp M1 : toute autre unité de temps (ou une unité absente) est refusée, jamais étiquetée « SCALP ».
  if (String(payload.interval ?? "").trim() !== "1") return null;
  for (const cle of ["entry", "sl", "tp", "close"]) {
    const v = payload[cle];
    // Type contrôlé AVANT toute conversion : Number(true) vaudrait 1 et ferait passer un niveau booléen.
    const nombre = typeof v === "number" ? v : (typeof v === "string" && v.trim() !== "" ? Number(v) : NaN);
    if (Number.isFinite(nombre)) propre[cle] = nombre;
  }
  propre.bar_time = String(payload.bar_time || "").slice(0, 40);
  propre.interval = "1";
  return propre;
}

// Événement ALIGN TABLEAU : champs connus seulement ; le marché vient du graphique réel (tickerid).
export function nettoyerTableau(payload) {
  if (!payload || payload.source !== TABLEAU_SOURCE) return null;
  const event = String(payload.event || "").trim().toUpperCase();
  const symbol = symbolFromTicker(payload.tickerid);
  if (!TABLEAU_EVENTS.has(event) || !symbol || String(payload.interval ?? "").trim() !== "1") return null;
  const propre = { source: TABLEAU_SOURCE, event, symbol, tickerid: String(payload.tickerid).slice(0, 64), interval: "1" };
  for (const cle of TABLEAU_NIVEAUX) {
    if (typeof payload[cle] === "number" && Number.isFinite(payload[cle])) propre[cle] = payload[cle];
  }
  if (payload.sens === "LONG" || payload.sens === "SHORT") propre.sens = payload.sens;
  if (typeof payload.ob === "boolean") propre.ob = payload.ob;
  // Clôture ALIGN : ces faits sont produits par le Pine et nécessaires au résultat Telegram.
  // Ne jamais convertir une chaîne, un booléen ou une valeur hors plage en compteur.
  if (event === "PLAN_EFFACE") {
    for (const cle of ["tp_atteints", "tp_total"]) {
      if (Number.isInteger(payload[cle]) && payload[cle] >= 0 && payload[cle] <= 3) propre[cle] = payload[cle];
    }
    if (typeof payload.stop_est_suiveur === "boolean") propre.stop_est_suiveur = payload.stop_est_suiveur;
  }
  // Contexte du contrôle fait par le bot avant d'annoncer une entrée : sens du jour, sens de la 1 h et ATR 15 min.
  if (payload.jour === -1 || payload.jour === 0 || payload.jour === 1) propre.jour = payload.jour;
  if (payload.h1 === -1 || payload.h1 === 0 || payload.h1 === 1) propre.h1 = payload.h1;
  if (typeof payload.atr15 === "number" && Number.isFinite(payload.atr15) && payload.atr15 > 0) propre.atr15 = payload.atr15;
  // Référence du scénario fabriquée par le graphique : transmise telle quelle, ou omise si mal formée.
  if (typeof payload.scenario === "string" && /^[A-Z]{2,8}-[0-9]{6}-[0-9]{4}$/.test(payload.scenario)) propre.scenario = payload.scenario;
  // Identité de la position : heure d'ouverture donnée par le graphique. Transmise telle quelle, ou omise si mal formée.
  if (typeof payload.position === "string" && /^[0-9]{12,14}$/.test(payload.position)) propre.position = payload.position;
  propre.moteur = String(payload.moteur || "").slice(0, 40);
  propre.bar_time = String(payload.bar_time || "").slice(0, 40);
  propre.texte = String(payload.texte || "").slice(0, 900);      // moteur -28 : RSI et retournement sur quatre durees
  return propre;
}

// L'alerte reste lisible à l'écran (texte d'abord) : le JSON est alors sa dernière ligne.
export function lireMessage(raw) {
  try { return JSON.parse(raw); } catch { /* texte lisible : on cherche la dernière ligne */ }
  const derniere = String(raw).trim().split("\n").pop().trim();
  if (!derniere.startsWith("{")) return undefined;
  try { return JSON.parse(derniere); } catch { return undefined; }
}

// Empreinte courte d'un contenu (FNV-1a) : distingue deux événements de même type sur une même bougie.
function empreinte(texte) {
  let h = 0x811c9dc5;
  for (let i = 0; i < texte.length; i++) h = Math.imul(h ^ texte.charCodeAt(i), 0x01000193) >>> 0;
  return h.toString(16);
}

// Encore à livrer ? Le robot reconnaît ce qu'il a déjà traité (mémoire sauvegardée) : servir deux fois est sans effet.
export function tableauServi(e, maintenant) {
  if (!e || !e.payload) return false;
  return maintenant - Number(e.receivedAt) <= (TABLEAU_DURABLES.has(e.payload.event) ? TABLEAU_CONSERVATION_MS : MICRO_MAX_AGE_MS);
}

function tableauBox(env, symbol) {
  return env.ALIGN_TV_MAILBOX.get(env.ALIGN_TV_MAILBOX.idFromName("TABLEAU:" + symbol));
}

function microBox(env, symbol) {
  // ID dédié : jamais la boîte ALIGN du même symbole.
  return env.ALIGN_TV_MAILBOX.get(env.ALIGN_TV_MAILBOX.idFromName("MICRO:" + symbol));
}

function depuisTradingView(request) {
  return TRADINGVIEW_IPS.has(String(request.headers.get("cf-connecting-ip") || "").trim());
}

function json(status, body, extraHeaders = {}) {
  return new Response(JSON.stringify(body), {
    status,
    headers: { "content-type": "application/json", "cache-control": "no-store", ...extraHeaders },
  });
}

function showCors(request) {
  const origin = String(request.headers.get("origin") || "");
  return origin === SHOW_ORIGIN
    ? { "access-control-allow-origin": origin, "access-control-allow-methods": "GET, OPTIONS",
        "access-control-allow-headers": "content-type", "access-control-max-age": "600", "vary": "Origin" }
    : {};
}

function showBox(env) {
  // ID dédié : ne partage jamais les clés latest des boîtes BTCUSD et XAUUSD.
  return env.ALIGN_TV_MAILBOX.get(env.ALIGN_TV_MAILBOX.idFromName("LIVE_SHOW"));
}

async function lireShow(env) {
  const response = await showBox(env).fetch("https://box/");
  if (response.status !== 200) return { show: null, voice: null, voiceEnabled: false, voiceUpdatedAt: 0 };
  try { return JSON.parse(await response.text()); }
  catch { return { show: null, voice: null, voiceEnabled: false, voiceUpdatedAt: 0 }; }
}

async function lirePresence(env) {
  const response = await showBox(env).fetch("https://box/presence");
  if (response.status !== 200) return null;
  try { return JSON.parse(await response.text()); }
  catch { return null; }
}

async function ecrireShow(env, state) {
  await showBox(env).fetch("https://box/", { method: "PUT", body: JSON.stringify(state) });
}

function parseShowMessage(raw, type) {
  if (typeof raw !== "string" || !raw || raw.length > SHOW_MAX_MESSAGE) return null;
  try {
    const payload = JSON.parse(raw);
    return payload && payload.type === type ? payload : null;
  } catch { return null; }
}

function tableauOnly(env) {
  // Une configuration canonique explicite est prioritaire ; l'exception exige deux drapeaux réservés aux tests locaux.
  if (String(env.ALIGN_TABLEAU_CANONICAL_ONLY ?? "1") !== "0") return true;
  return String(env.ALIGN_TABLEAU_TEST_ALLOW_LEGACY ?? "") !== "1";
}

function sameSecret(a, b) {
  if (typeof a !== "string" || typeof b !== "string" || a.length !== b.length || a.length < 32) return false;
  let diff = 0;
  for (let i = 0; i < a.length; i++) diff |= a.charCodeAt(i) ^ b.charCodeAt(i);
  return diff === 0;
}

// Un objet par marché : écriture et lecture passent par le même objet, donc toujours cohérentes.
export class AlignMailbox {
  constructor(state) { this.state = state; }
  async fetch(request) {
    const chemin = new URL(request.url).pathname;
    if (chemin === "/presence") {
      if (request.method === "POST") {
        await this.state.storage.put("presence", await request.text());
        return new Response("ok");
      }
      const presence = await this.state.storage.get("presence");
      return presence ? new Response(presence, { status: 200 }) : new Response(null, { status: 204 });
    }
    // Historique : ajout seul. Une clé déjà connue garde sa première valeur, rien n'est jamais effacé ici.
    if (chemin === "/historique") {
      if (request.method === "POST") {
        let neuves = 0;
        for (const { cle, ligne } of await request.json()) {
          if (await this.state.storage.get(cle) !== undefined) continue;
          await this.state.storage.put(cle, ligne);
          neuves++;
        }
        const total = Number(await this.state.storage.get("total") || 0) + neuves;
        if (neuves) await this.state.storage.put("total", total);
        return Response.json({ neuves, total });
      }
      const q = new URL(request.url).searchParams, prefixe = q.get("genre") + ":", limite = Number(q.get("limite"));
      const options = { prefix: prefixe, limit: limite };
      if (q.get("apres")) options.startAfter = q.get("apres");
      const page = [...await this.state.storage.list(options)].map(([cle, ligne]) => ({ cle, ligne }));
      return Response.json({ total: Number(await this.state.storage.get("total") || 0), lignes: page });
    }
    // File ALIGN TABLEAU : rien n'est remplacé. Un renvoi du même événement garde la première heure de réception.
    if (request.method === "PUT" && chemin.startsWith("/evt/")) {
      const cle = "tf:" + chemin.slice("/evt/".length);
      if (await this.state.storage.get(cle) === undefined) await this.state.storage.put(cle, await request.text());
      const maintenant = Date.now();
      for (const [k, v] of await this.state.storage.list({ prefix: "tf:" })) {
        if (!tableauServi(JSON.parse(v), maintenant)) await this.state.storage.delete(k);
      }
      return new Response("ok");
    }
    // Boîte d'un marché : un emplacement par timeframe (clé « tf:<TF> »).
    if (request.method === "PUT" && chemin.startsWith("/tf/")) {
      await this.state.storage.put("tf:" + chemin.slice("/tf/".length), await request.text());
      return new Response("ok");
    }
    if (chemin === "/all") {
      // Tous les emplacements en un tableau JSON : chaque valeur stockée est déjà un JSON complet.
      const emplacements = await this.state.storage.list({ prefix: "tf:" });
      return new Response("[" + [...emplacements.values()].join(",") + "]", { status: 200 });
    }
    // Boîte du spectacle (LIVE_SHOW) : un seul emplacement « latest ».
    if (request.method === "PUT") {
      await this.state.storage.put("latest", await request.text());
      return new Response("ok");
    }
    const stored = await this.state.storage.get("latest");
    return stored ? new Response(stored, { status: 200 }) : new Response(null, { status: 204 });
  }
}

function box(env, symbol) {
  return env.ALIGN_TV_MAILBOX.get(env.ALIGN_TV_MAILBOX.idFromName(symbol));
}

// Un emplacement par timeframe : les alertes de tous les graphiques partent à la même minute ;
// une alerte M1 ou M3 ne doit jamais écraser le dernier plan M15 (le bridge en a besoin).
function emplacementTimeframe(payload) {
  const tf = String(payload.timeframe || "").trim().toUpperCase();
  return /^[A-Z0-9]{1,8}$/.test(tf) ? tf : SANS_TIMEFRAME;
}

export default {
  async fetch(request, env) {
    const url = new URL(request.url);

    if (url.pathname.startsWith("/show/")) {
      const cors = showCors(request);
      if (request.method === "OPTIONS") return json(200, { ok: true }, cors);

      if (request.method === "GET" && url.pathname === "/show/state") {
        const state = await lireShow(env);
        const now = Date.now();
        const show = state.show && now - Number(state.show.ts || 0) <= SHOW_MAX_AGE_MS ? state.show : null;
        const voice = state.voice && now - Number(state.voice.ts || 0) <= 30000 ? state.voice : null;
        const presenceBrute = await lirePresence(env);
        const presence = presenceBrute && now - Number(presenceBrute.ts || 0) <= 60000 ? presenceBrute : null;
        return json(200, { ok: true, show, voice, presence, voiceEnabled: state.voiceEnabled === true,
          voiceUpdatedAt: Number(state.voiceUpdatedAt || 0) }, cors);
      }

      // v1 « je suis là » : le bot relaie avec un jeton partagé dans l'en-tête Authorization (jamais dans l'URL).
      // Fail-closed : sans ALIGN_PRESENCE_TOKEN configuré, la route refuse tout.
      if (request.method === "GET" && url.pathname === "/show/presence") {
        const attendu = env.ALIGN_PRESENCE_TOKEN;
        const auth = request.headers.get("authorization") || "";
        const recu = auth.startsWith("Bearer ") ? auth.slice(7) : "";
        if (!attendu || attendu.length < 32 || recu !== attendu) {
          return json(401, { ok: false, error: "unauthorized" }, cors);
        }
        const marche = url.searchParams.has("market") ? url.searchParams.get("market") : "BTC";
        if (marche !== "BTC" && marche !== "GOLD") return json(400, { ok: false, error: "invalid_market" }, cors);
        const brut = url.searchParams.get("name") || "";
        const nom = brut.replace(/[\u0000-\u001f<>]/g, "").replace(/https?:\/\/\S+/gi, "").trim().slice(0, 40);
        if (!nom) return json(400, { ok: false, error: "invalid_name" }, cors);
        const now = Date.now();
        const presence = { type: "ALIGN_PRESENCE", name: nom, ts: now, marche };
        await showBox(env).fetch("https://box/presence", { method: "POST", body: JSON.stringify(presence) });
        return json(200, { ok: true, ts: now }, cors);
      }

      if (request.method === "GET" && url.pathname === "/show/publish") {
        if (request.headers.get("origin") !== SHOW_ORIGIN) return json(403, { ok: false, error: "origin_forbidden" }, cors);
        const payload = parseShowMessage(url.searchParams.get("message"), "ALIGN_SHOW");
        const now = Date.now();
        if (!payload || payload.action !== "PAIR" ||
            !["t", "l"].includes(payload.speaker1) || !["t", "l"].includes(payload.speaker2) ||
            payload.speaker1 === payload.speaker2 ||
            !["BTC", "GOLD"].includes(payload.market) ||
            typeof payload.text1 !== "string" || payload.text1.trim().length < 12 || payload.text1.length > 280 ||
            typeof payload.text2 !== "string" || payload.text2.trim().length < 12 || payload.text2.length > 280 ||
            !["t", "l"].includes(payload.speaker1EN) || !["t", "l"].includes(payload.speaker2EN) ||
            typeof payload.text1EN !== "string" || payload.text1EN.trim().length < 12 || payload.text1EN.length > 280 ||
            typeof payload.text2EN !== "string" || payload.text2EN.trim().length < 12 || payload.text2EN.length > 280 ||
            !Number.isFinite(Number(payload.ts)) || now - Number(payload.ts) > 10000 || Number(payload.ts) > now + 5000 ||
            !Number.isFinite(Number(payload.startAt)) || Number(payload.startAt) < now + 1000 || Number(payload.startAt) > now + 12000 ||
            !Number.isFinite(Number(payload.duration1)) || Number(payload.duration1) < 2500 || Number(payload.duration1) > 12000 ||
            !Number.isFinite(Number(payload.duration2)) || Number(payload.duration2) < 2500 || Number(payload.duration2) > 12000 ||
            !Number.isFinite(Number(payload.duration1EN)) || Number(payload.duration1EN) < 2500 || Number(payload.duration1EN) > 12000 ||
            !Number.isFinite(Number(payload.duration2EN)) || Number(payload.duration2EN) < 2500 || Number(payload.duration2EN) > 12000) {
          return json(400, { ok: false, error: "invalid_show_payload" }, cors);
        }
        const state = await lireShow(env);
        if (state.show && Number(payload.ts) <= Number(state.show.ts || 0)) return json(409, { ok: false, error: "stale_show" }, cors);
        if (state.show && now - Number(state.show.ts || 0) < SHOW_MIN_INTERVAL_MS) return json(429, { ok: false, error: "show_rate_limited" }, cors);
        state.show = payload;
        state.updatedAt = now;
        await ecrireShow(env, state);
        return json(200, { ok: true, id: payload.id || payload.ts }, cors);
      }

      if (request.method === "GET" && url.pathname === "/show/voice") {
        const payload = parseShowMessage(url.searchParams.get("message"), "ALIGN_VOICE");
        const now = Date.now();
        if (!payload || !["START", "STOP"].includes(payload.action) ||
            !["t", "l"].includes(payload.speaker) || !["fr", "en"].includes(payload.lang) ||
            !Number.isFinite(Number(payload.ts)) || now - Number(payload.ts) > 10000 || Number(payload.ts) > now + 5000 ||
            typeof payload.text !== "string" || payload.text.length > 280 ||
            !Number.isFinite(Number(payload.durationMs)) || Number(payload.durationMs) < 0 || Number(payload.durationMs) > 20000) {
          return json(400, { ok: false, error: "invalid_voice_payload" }, cors);
        }
        const state = await lireShow(env);
        if (state.voice && Number(payload.ts) <= Number(state.voice.ts || 0)) return json(409, { ok: false, error: "stale_voice" }, cors);
        state.voice = payload;
        state.updatedAt = now;
        await ecrireShow(env, state);
        return json(200, { ok: true, ts: payload.ts }, cors);
      }

      if (request.method === "GET" && url.pathname === "/show/coach") {
        const enabled = url.searchParams.get("enabled");
        if (enabled !== "1" && enabled !== "0") return json(400, { ok: false, error: "invalid_coach_state" }, cors);
        const state = await lireShow(env);
        state.voiceEnabled = enabled === "1";
        state.voiceUpdatedAt = Date.now();
        if (!state.voiceEnabled) state.voice = null;
        state.updatedAt = Date.now();
        await ecrireShow(env, state);
        return json(200, { ok: true, voiceEnabled: state.voiceEnabled }, cors);
      }
    }

    if (request.method === "GET" && url.pathname === "/health") {
      const canonique = tableauOnly(env);
      return json(200, {
        ok: true,
        service: "align-tv-mailbox",
        source: TABLEAU_SOURCE,
        canonicalSource: TABLEAU_SOURCE,
        sources: canonique ? [TABLEAU_SOURCE] : [SOURCE, MICRO_SOURCE, TABLEAU_SOURCE],
        legacySources: canonique ? [] : [SOURCE, MICRO_SOURCE],
        legacySourcesDisabled: canonique,
      });
    }

    // /stats : âge et nombre de messages par marché et par timeframe — sans exposer les données.
    // Authentification : même jeton que /mailbox.
    if (request.method === "GET" && url.pathname === "/stats") {
      if (tableauOnly(env)) return json(410, { ok: false, error: "source_unique_align_tableau" });
      const auth = request.headers.get("authorization") || "";
      if (!sameSecret(auth.replace(/^Bearer\s+/i, ""), env.ALIGN_TV_MAILBOX_TOKEN)) {
        return json(401, { ok: false, error: "unauthorized" });
      }
      const maintenant = Date.now();
      const stats = {};
      for (const symbol of SYMBOLS) {
        const res = await box(env, symbol).fetch("https://box/all");
        const emplacements = res.status === 200 ? JSON.parse(await res.text()) : [];
        stats[symbol] = {
          count: emplacements.length,
          timeframes: emplacements.map((e) => ({
            tf: e?.payload?.timeframe || "?",
            age_ms: e?.receivedAt ? maintenant - Number(e.receivedAt) : null,
            fresh: e?.receivedAt ? maintenant - Number(e.receivedAt) <= MAX_AGE_MS : false,
          })).sort((a, b) => (a.age_ms ?? Infinity) - (b.age_ms ?? Infinity)),
        };
      }
      return json(200, { ok: true, maintenant, max_age_ms: MAX_AGE_MS, stats });
    }

    // /debug : dump complet de tous les payloads stockés (timeframe + age + contenu).
    // Authentification : même jeton que /mailbox.
    if (request.method === "GET" && url.pathname === "/debug") {
      if (tableauOnly(env)) return json(410, { ok: false, error: "source_unique_align_tableau" });
      const auth = request.headers.get("authorization") || "";
      if (!sameSecret(auth.replace(/^Bearer\s+/i, ""), env.ALIGN_TV_MAILBOX_TOKEN)) {
        return json(401, { ok: false, error: "unauthorized" });
      }
      const symbol = String(url.searchParams.get("symbol") || "").toUpperCase();
      const symbols = symbol && SYMBOLS.has(symbol) ? [symbol] : [...SYMBOLS];
      const maintenant = Date.now();
      const dump = {};
      for (const sym of symbols) {
        const res = await box(env, sym).fetch("https://box/all");
        const emplacements = res.status === 200 ? JSON.parse(await res.text()) : [];
        dump[sym] = emplacements.map((e) => ({
          tf: e?.payload?.timeframe || "?",
          receivedAt: e?.receivedAt,
          age_ms: e?.receivedAt ? maintenant - Number(e.receivedAt) : null,
          fresh: e?.receivedAt ? maintenant - Number(e.receivedAt) <= MAX_AGE_MS : false,
          payload: e?.payload ?? null,
        })).sort((a, b) => (a.age_ms ?? Infinity) - (b.age_ms ?? Infinity));
      }
      return json(200, { ok: true, maintenant, max_age_ms: MAX_AGE_MS, dump });
    }

    if (request.method === "POST" && url.pathname.startsWith("/ingest/")) {
      const viaTradingView = url.pathname === "/ingest/tradingview" && depuisTradingView(request);
      if (!viaTradingView && !sameSecret(url.pathname.slice("/ingest/".length), env.ALIGN_TV_INGEST_TOKEN)) {
        return json(401, { ok: false, error: "unauthorized" });
      }
      const raw = await request.text();
      if (raw.length > MAX_BODY) return json(413, { ok: false, error: "payload_too_large" });
      const payload = lireMessage(raw);
      if (payload === undefined) return json(202, { ok: true, ignored: true, reason: "not_json" });
      if (tableauOnly(env) && (!payload || payload.source !== TABLEAU_SOURCE)) {
        return json(202, { ok: true, ignored: true, reason: "canonical_source_only" });
      }
      if (payload && payload.source === TABLEAU_SOURCE) {
        const propre = nettoyerTableau(payload);
        if (!propre) return json(400, { ok: false, error: "invalid_tableau_event" });
        // Un emplacement par événement, bougie ET contenu : rien n'est remplacé, seul un renvoi identique est reconnu.
        const recu = Date.now();
        const cle = propre.event + ":" + (propre.bar_time.replace(/[^0-9A-Za-z]/g, "") || String(Math.floor(recu / 60000))) + ":" + empreinte(JSON.stringify(propre));
        await tableauBox(env, propre.symbol).fetch("https://box/evt/" + cle,
          { method: "PUT", body: JSON.stringify({ receivedAt: recu, payload: propre }) });
        return json(200, { ok: true, symbol: propre.symbol, event: propre.event });
      }
      if (payload && payload.source === MICRO_SOURCE) {
        const propre = nettoyerMicropulse(payload);
        if (!propre) return json(400, { ok: false, error: "invalid_micropulse_event" });
        await microBox(env, propre.symbol).fetch("https://box/tf/" + propre.event,
          { method: "PUT", body: JSON.stringify({ receivedAt: Date.now(), payload: propre }) });
        return json(200, { ok: true, symbol: propre.symbol, event: propre.event });
      }
      if (!payload || payload.source !== SOURCE) return json(202, { ok: true, ignored: true, reason: "not_an_align_snapshot" });
      const symbol = String(payload.symbol || "").toUpperCase();
      if (!SYMBOLS.has(symbol)) return json(400, { ok: false, error: "unsupported_symbol" });
      if (!tickerMatchesSymbol(symbol, payload.tickerid)) {
        return json(400, { ok: false, error: "symbol_tickerid_mismatch", symbol });
      }
      await box(env, symbol).fetch("https://box/tf/" + emplacementTimeframe(payload),
        { method: "PUT", body: JSON.stringify({ receivedAt: Date.now(), payload }) });
      return json(200, { ok: true, symbol });
    }

    if (url.pathname === "/historique" && (request.method === "GET" || request.method === "POST")) {
      const auth = request.headers.get("authorization") || "";
      if (!sameSecret(auth.replace(/^Bearer\s+/i, ""), env.ALIGN_TV_MAILBOX_TOKEN)) {
        return json(401, { ok: false, error: "unauthorized" });
      }
      const coffre = env.ALIGN_TV_MAILBOX.get(env.ALIGN_TV_MAILBOX.idFromName("HISTORIQUE"));
      if (request.method === "POST") {
        const raw = await request.text();
        if (raw.length > HISTORIQUE_MAX_CORPS) return json(413, { ok: false, error: "payload_too_large" });
        let lignes;
        try { lignes = JSON.parse(raw).lignes; } catch { return json(400, { ok: false, error: "invalid_json" }); }
        if (!Array.isArray(lignes) || !lignes.length || lignes.length > HISTORIQUE_MAX_LIGNES
          || !lignes.every((l) => l && typeof l.cle === "string" && HISTORIQUE_CLE.test(l.cle) && typeof l.ligne === "string" && l.ligne)) {
          return json(400, { ok: false, error: "invalid_lines" });
        }
        const res = await coffre.fetch("https://box/historique", { method: "POST", body: JSON.stringify(lignes) });
        return json(200, { ok: true, ...await res.json() });
      }
      const genre = url.searchParams.get("genre") === "b" ? "b" : "h", apres = url.searchParams.get("apres") || "";
      if (apres && !HISTORIQUE_CLE.test(apres)) return json(400, { ok: false, error: "invalid_cursor" });
      const limite = Math.min(HISTORIQUE_MAX_LIGNES, Math.max(1, Math.floor(Number(url.searchParams.get("limite"))) || HISTORIQUE_MAX_LIGNES));
      const res = await coffre.fetch(`https://box/historique?genre=${genre}&limite=${limite}&apres=${encodeURIComponent(apres)}`);
      return json(200, { ok: true, ...await res.json() });
    }

    if (request.method === "GET" && url.pathname === "/mailbox") {
      if (tableauOnly(env)) return json(410, { ok: false, error: "source_unique_align_tableau" });
      const auth = request.headers.get("authorization") || "";
      if (!sameSecret(auth.replace(/^Bearer\s+/i, ""), env.ALIGN_TV_MAILBOX_TOKEN)) {
        return json(401, { ok: false, error: "unauthorized" });
      }
      const symbol = String(url.searchParams.get("symbol") || "").toUpperCase();
      if (!SYMBOLS.has(symbol)) return json(400, { ok: false, error: "unsupported_symbol" });
      // Un message par timeframe, le plus récent d'abord. Au-delà de MAX_AGE_MS, rien n'est servi.
      const res = await box(env, symbol).fetch("https://box/all");
      const maintenant = Date.now();
      const emplacements = res.status === 200 ? JSON.parse(await res.text()) : [];
      const frais = emplacements
        .filter((e) => e && e.payload && maintenant - Number(e.receivedAt) <= MAX_AGE_MS)
        .sort((a, b) => Number(b.receivedAt) - Number(a.receivedAt));
      if (frais.length === 0) return json(200, { ok: false, symbol, error: "empty" });
      return json(200, { ok: true, symbol, receivedAt: frais[0].receivedAt, payload: frais[0].payload,
        payloads: frais.map((e) => e.payload) });
    }

    if (request.method === "GET" && (url.pathname === "/micropulse" || url.pathname === "/tableau")) {
      if (tableauOnly(env) && url.pathname === "/micropulse") return json(410, { ok: false, error: "source_unique_align_tableau" });
      const auth = request.headers.get("authorization") || "";
      if (!sameSecret(auth.replace(/^Bearer\s+/i, ""), env.ALIGN_TV_MAILBOX_TOKEN)) {
        return json(401, { ok: false, error: "unauthorized" });
      }
      const symbol = String(url.searchParams.get("symbol") || "").toUpperCase();
      if (!SYMBOLS.has(symbol)) return json(400, { ok: false, error: "unsupported_symbol" });
      const boite = url.pathname === "/tableau" ? tableauBox(env, symbol) : microBox(env, symbol);
      const res = await boite.fetch("https://box/all");
      const maintenant = Date.now();
      const emplacements = res.status === 200 ? JSON.parse(await res.text()) : [];
      const frais = emplacements
        .filter((e) => url.pathname === "/tableau" ? tableauServi(e, maintenant) : e && e.payload && maintenant - Number(e.receivedAt) <= MICRO_MAX_AGE_MS)
        .sort((a, b) => Number(a.receivedAt) - Number(b.receivedAt));
      return json(200, { ok: true, symbol, events: frais.map((e) => ({ receivedAt: e.receivedAt, payload: e.payload })) });
    }

    return json(404, { ok: false, error: "not_found" });
  },
};
