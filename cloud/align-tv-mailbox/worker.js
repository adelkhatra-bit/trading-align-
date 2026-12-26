// ALIGN — transport des événements ALIGN_TABLEAU et MICROPULSE_SIMPLE (Cloudflare Worker + Durable Object).
// ALIGN_TABLEAU est la source canonique des plans et événements envoyés au BOT.
// Le Worker valide l'identité du marché et le schéma de transport ; le bridge Python valide les événements.
// L'ancien flux Pine v25 est retiré et n'est plus accepté.
//
// Stockage : un Durable Object isolé par source et marché, un emplacement par événement.
// Les objectifs, plans et événements de contexte ne s'écrasent pas entre eux.
//
// Routes :
//   POST /ingest/tradingview                  ← webhook TradingView, SANS jeton dans l'URL, IP officielles uniquement
//   POST /ingest/<ALIGN_TV_INGEST_TOKEN>      ← envoi manuel / tests (jeton)
//   GET  /tableau?symbol=BTCUSD               ← événements ALIGN_TABLEAU (Bearer ALIGN_TV_MAILBOX_TOKEN)
//   GET  /micropulse?symbol=BTCUSD            ← événements MICROPULSE_SIMPLE (même jeton, boîte séparée)
//   GET  /health                              ← identité des sources actives, sans secret
// ALIGN_TABLEAU et MICROPULSE_SIMPLE sont isolés par marché et par source ; le tickerid réel est obligatoire.
// Liaison : ALIGN_TV_MAILBOX (Durable Object). Secrets : ALIGN_TV_INGEST_TOKEN, ALIGN_TV_MAILBOX_TOKEN.

const RETIRED_SOURCE = "ALIGN_MTF_PRO_V25";
const MICRO_SOURCE = "MICROPULSE_SIMPLE";
const MICRO_EVENTS = new Set(["ENTRY_LONG", "ENTRY_SHORT", "SORTIE_LONG", "SORTIE_SHORT"]);
const TABLEAU_SOURCE = "ALIGN_TABLEAU"; // indicateur unique du graphique : boîte dédiée (« TABLEAU:<symbole> »)
const TABLEAU_EVENTS = new Set(["PLAN", "PLAN_EFFACE", "TP1", "TP2", "TP3", "STOP_DEPLACE", "CASSURE_HAUT", "CASSURE_BAS", "RETOURNEMENT", "PREPARATION", "OBJECTIF_DEPLACE",
  "TENDANCE", "ZONE", "CASSURE_ZONE",
  "ZONE_APPROCHEE",
]); // même liste que EVENEMENTS dans align_tableau_source.py (contrôlée par un test)
const TABLEAU_NIVEAUX = ["entry", "sl", "tp1", "tp2", "tp3", "stop_suiveur", "niveau", "zone_low", "zone_high"];
const SYMBOLS = new Set(["BTCUSD", "XAUUSD"]);
const MAX_BODY = 32768;
const MICRO_MAX_AGE_MS = 10 * 60 * 1000; // idem pour Micropulse (le bot, lui, n'annonce rien au-delà de 3 min)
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
  // Contexte du contrôle fait par le bot avant d'annoncer une entrée : sens du jour, sens de la 1 h et ATR 15 min.
  if (payload.jour === -1 || payload.jour === 0 || payload.jour === 1) propre.jour = payload.jour;
  if (payload.h1 === -1 || payload.h1 === 0 || payload.h1 === 1) propre.h1 = payload.h1;
  if (typeof payload.atr15 === "number" && Number.isFinite(payload.atr15) && payload.atr15 > 0) propre.atr15 = payload.atr15;
  propre.moteur = String(payload.moteur || "").slice(0, 40);
  propre.bar_time = String(payload.bar_time || "").slice(0, 40);
  propre.texte = String(payload.texte || "").slice(0, 600);
  return propre;
}

// L'alerte reste lisible à l'écran (texte d'abord) : le JSON est alors sa dernière ligne.
export function lireMessage(raw) {
  try { return JSON.parse(raw); } catch { /* texte lisible : on cherche la dernière ligne */ }
  const derniere = String(raw).trim().split("\n").pop().trim();
  if (!derniere.startsWith("{")) return undefined;
  try { return JSON.parse(derniere); } catch { return undefined; }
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
    // Les événements ALIGN TABLEAU sont append-only : deux PLAN ou deux STOP_DEPLACE
    // successifs ne doivent jamais s'écraser avant le prochain passage du feeder.
    if (request.method === "PUT" && chemin.startsWith("/tf/")) {
      const brut = await request.text();
      let ligne;
      try { ligne = JSON.parse(brut); } catch { return new Response("invalid_event", { status: 400 }); }
      if (ligne && ligne.payload && ligne.payload.source === TABLEAU_SOURCE) {
        const payload = ligne.payload;
        const recu = Number(ligne.receivedAt);
        const event = String(payload.event || "UNKNOWN").replace(/[^A-Z0-9_]/g, "").slice(0, 32);
        const bar = String(payload.bar_time || "0").replace(/[^0-9A-Za-z_-]/g, "").slice(0, 40);
        const cle = "evt:" + String(Number.isFinite(recu) ? Math.max(0, Math.trunc(recu)) : Date.now()).padStart(16, "0")
          + ":" + event + ":" + bar;
        await this.state.storage.put(cle, brut);
        const toutes = await this.state.storage.list({ prefix: "evt:" });
        if (toutes.size > 200) {
          const anciennes = [...toutes.keys()].sort().slice(0, toutes.size - 200);
          await Promise.all(anciennes.map((k) => this.state.storage.delete(k)));
        }
      } else {
        // Compatibilité Micropulse : son contrat de boîte reste inchangé.
        await this.state.storage.put("tf:" + chemin.slice("/tf/".length), brut);
      }
      return new Response("ok");
    }
    if (chemin === "/all") {
      // Lire l'historique TABLEAU et les anciennes clés Micropulse, sans mélange des sources.
      const [tableau, autres] = await Promise.all([
        this.state.storage.list({ prefix: "evt:" }),
        this.state.storage.list({ prefix: "tf:" }),
      ]);
      const valeurs = [...tableau.entries(), ...autres.entries()]
        .sort(([a], [b]) => (a < b ? -1 : a > b ? 1 : 0))
        .map(([, valeur]) => valeur);
      return new Response("[" + valeurs.join(",") + "]", { status: 200 });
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
      return json(200, { ok: true, service: "align-tv-mailbox", source: TABLEAU_SOURCE, sources: [TABLEAU_SOURCE, MICRO_SOURCE] });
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
      if (payload && payload.source === TABLEAU_SOURCE) {
        const propre = nettoyerTableau(payload);
        if (!propre) return json(400, { ok: false, error: "invalid_tableau_event" });
        await tableauBox(env, propre.symbol).fetch("https://box/tf/" + propre.event,
          { method: "PUT", body: JSON.stringify({ receivedAt: Date.now(), payload: propre }) });
        return json(200, { ok: true, symbol: propre.symbol, event: propre.event });
      }
      if (payload && payload.source === MICRO_SOURCE) {
        const propre = nettoyerMicropulse(payload);
        if (!propre) return json(400, { ok: false, error: "invalid_micropulse_event" });
        await microBox(env, propre.symbol).fetch("https://box/tf/" + propre.event,
          { method: "PUT", body: JSON.stringify({ receivedAt: Date.now(), payload: propre }) });
        return json(200, { ok: true, symbol: propre.symbol, event: propre.event });
      }
      return json(202, {
        ok: true,
        ignored: true,
        reason: payload && payload.source === RETIRED_SOURCE ? "retired_source" : "unsupported_source",
      });
    }

    if (request.method === "GET" && (url.pathname === "/micropulse" || url.pathname === "/tableau")) {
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
        .filter((e) => e && e.payload && maintenant - Number(e.receivedAt) <= MICRO_MAX_AGE_MS)
        .sort((a, b) => Number(a.receivedAt) - Number(b.receivedAt));
      return json(200, { ok: true, symbol, events: frais.map((e) => ({ receivedAt: e.receivedAt, payload: e.payload })) });
    }

    return json(404, { ok: false, error: "not_found" });
  },
};
