import w from "./worker.js";
import { AlignMailbox } from "./worker.js";
const objets = new Map(), disques = new Map();
const taille = (id) => disques.get(id)?.size ?? 0;
const namespace = {
  idFromName: (n) => n,
  get: (id) => {
    if (!objets.has(id)) { const m = new Map(); disques.set(id, m); objets.set(id, new AlignMailbox({ storage: { put: async (k, v) => m.set(k, v), get: async (k) => m.get(k), delete: async (k) => m.delete(k),
      list: async ({ prefix = "", startAfter = "", limit = Infinity } = {}) => new Map([...m].filter(([k]) => k.startsWith(prefix) && k > startAfter).sort(([a], [b]) => (a < b ? -1 : a > b ? 1 : 0)).slice(0, limit)) } })); }
    const o = objets.get(id);
    return { fetch: (u, init) => o.fetch(new Request(u, init)) };
  },
};
// Compatibilité explicitement activée uniquement dans les tests historiques : les deux drapeaux sont requis.
const env = { ALIGN_TV_INGEST_TOKEN: "i".repeat(40), ALIGN_TV_MAILBOX_TOKEN: "r".repeat(40), ALIGN_PRESENCE_TOKEN: "p".repeat(40), ALIGN_TV_MAILBOX: namespace, ALIGN_TABLEAU_CANONICAL_ONLY: "0", ALIGN_TABLEAU_TEST_ALLOW_LEGACY: "1" };
const callWithEnv = async (targetEnv, m, p, body, h = {}) => { const r = await w.fetch(new Request("https://x" + p, { method: m, body, headers: h }), targetEnv); return [r.status, await r.json()]; };
const call = async (m, p, body, h = {}) => callWithEnv(env, m, p, body, h);
const ok = (c, msg) => { if (!c) { console.log("ÉCHEC", msg); process.exit(1); } console.log("OK  ", msg); };
let [s, b] = await call("GET", "/health"); ok(s === 200 && b.ok && b.canonicalSource === "ALIGN_TABLEAU", "health source canonique TABLEAU");
// En production, le mode TABLEAU est actif par défaut : aucun ancien flux n'entre ni ne se lit.
{
  const prod = { ...env, ALIGN_TABLEAU_CANONICAL_ONLY: "1" };
  [s, b] = await callWithEnv(prod, "GET", "/health");
  ok(s === 200 && b.sources.length === 1 && b.sources[0] === "ALIGN_TABLEAU" && b.legacySourcesDisabled,
    "health production : ALIGN TABLEAU seul");
  [s, b] = await callWithEnv(prod, "POST", "/ingest/" + env.ALIGN_TV_INGEST_TOKEN,
    JSON.stringify({ source: "ALIGN_MTF_PRO_V25", symbol: "BTCUSD", tickerid: "CRYPTO:BTCUSD" }));
  ok(s === 202 && b.ignored && b.reason === "canonical_source_only", "ancien Pine rejeté en production");
  [s, b] = await callWithEnv(prod, "POST", "/ingest/tradingview",
    JSON.stringify({ source: "MICROPULSE_SIMPLE", event: "ENTRY_LONG", tickerid: "COINBASE:BTCUSD", interval: "1" }),
    { "cf-connecting-ip": "52.89.214.238" });
  ok(s === 202 && b.ignored && b.reason === "canonical_source_only", "Micropulse rejeté en production");
  for (const path of ["/mailbox?symbol=BTCUSD", "/micropulse?symbol=BTCUSD", "/stats", "/debug"]) {
    [s, b] = await callWithEnv(prod, "GET", path, undefined, { authorization: "Bearer " + env.ALIGN_TV_MAILBOX_TOKEN });
    ok(s === 410 && b.error === "source_unique_align_tableau", path + " désactivé en production");
  }
}
[s] = await call("POST", "/ingest/" + "x".repeat(40), "{}"); ok(s === 401, "ingest refusé sans bon jeton");
[s, b] = await call("POST", "/ingest/" + env.ALIGN_TV_INGEST_TOKEN, '{"source":"AUTRE"}'); ok(s === 202 && b.ignored, "message non ALIGN ignoré");
[s] = await call("POST", "/ingest/" + env.ALIGN_TV_INGEST_TOKEN, '{"source":"ALIGN_MTF_PRO_V25","symbol":"EURUSD"}'); ok(s === 400, "symbole hors liste refusé");
[s] = await call("POST", "/ingest/" + env.ALIGN_TV_INGEST_TOKEN, '{"source":"ALIGN_MTF_PRO_V25","symbol":"BTCUSD","tickerid":"CRYPTO:BTCUSD","price":64000}'); ok(s === 200, "BTC stocké");
[s] = await call("GET", "/mailbox?symbol=BTCUSD"); ok(s === 401, "lecture refusée sans jeton");
[s, b] = await call("GET", "/mailbox?symbol=BTCUSD", undefined, { authorization: "Bearer " + env.ALIGN_TV_MAILBOX_TOKEN }); ok(s === 200 && b.payload.price === 64000 && b.receivedAt > 0, "lecture BTC avec jeton");
[s, b] = await call("GET", "/mailbox?symbol=NAS100", undefined, { authorization: "Bearer " + env.ALIGN_TV_MAILBOX_TOKEN }); ok(s === 400 && b.error === "unsupported_symbol", "NASDAQ refusé hors périmètre");
// Webhook TradingView sans jeton : accepté UNIQUEMENT depuis les IP officielles TradingView.
[s] = await call("POST", "/ingest/tradingview", '{"source":"ALIGN_MTF_PRO_V25","symbol":"XAUUSD","tickerid":"FOREXCOM:XAUUSD","price":2400}', { "cf-connecting-ip": "1.2.3.4" });
ok(s === 401, "webhook /ingest/tradingview refusé hors IP TradingView");
[s] = await call("POST", "/ingest/tradingview", '{"source":"ALIGN_MTF_PRO_V25","symbol":"XAUUSD","tickerid":"FOREXCOM:XAUUSD","price":2400}');
ok(s === 401, "webhook /ingest/tradingview refusé sans IP");
[s] = await call("POST", "/ingest/tradingview", '{"source":"ALIGN_MTF_PRO_V25","symbol":"XAUUSD","tickerid":"FOREXCOM:XAUUSD","price":2400}', { "cf-connecting-ip": "52.89.214.238" });
ok(s === 200, "webhook TradingView accepté depuis une IP officielle");
[s, b] = await call("GET", "/mailbox?symbol=XAUUSD", undefined, { authorization: "Bearer " + env.ALIGN_TV_MAILBOX_TOKEN });
ok(s === 200 && b.payload.price === 2400, "GOLD lu après webhook TradingView");
// 18/11 : alerte NAS100 envoyée avec « BTCUSD » → refusée, la boîte BTC reste intacte.
[s, b] = await call("POST", "/ingest/" + env.ALIGN_TV_INGEST_TOKEN, '{"source":"ALIGN_MTF_PRO_V25","symbol":"BTCUSD","tickerid":"FX:NAS100","price":27000}');
ok(s === 400 && b.error === "symbol_tickerid_mismatch", "marché mélangé refusé (NAS100 déclaré BTCUSD)");
[s, b] = await call("GET", "/mailbox?symbol=BTCUSD", undefined, { authorization: "Bearer " + env.ALIGN_TV_MAILBOX_TOKEN });
ok(s === 200 && b.payload.price === 64000, "boîte BTC non polluée");
[s, b] = await call("POST", "/ingest/" + env.ALIGN_TV_INGEST_TOKEN, '{"source":"ALIGN_MTF_PRO_V25","symbol":"NAS100","price":27000}');
ok(s === 400 && b.error === "unsupported_symbol", "symbole NASDAQ refusé explicitement");

// ── MICROPULSE_SIMPLE : source séparée, jamais mélangée aux boîtes ALIGN ──────────────────────────────
const TV = { "cf-connecting-ip": "52.89.214.238" };
const AUTH = { authorization: "Bearer " + env.ALIGN_TV_MAILBOX_TOKEN };
const micro = (o) => JSON.stringify({ source: "MICROPULSE_SIMPLE", event: "ENTRY_LONG", tickerid: "COINBASE:BTCUSD", bar_time: "2026-12-13T18:00:00Z",
  interval: "1", close: 47900, entry: 47903.03, sl: 47885.25, tp: 47940.96, ...o });
[s, b] = await call("GET", "/health"); ok(b.canonicalSource === "ALIGN_TABLEAU" && b.legacySources.includes("ALIGN_MTF_PRO_V25") && b.legacySources.includes("MICROPULSE_SIMPLE"), "health distingue TABLEAU canonique des flux historiques");
[s, b] = await call("POST", "/ingest/tradingview", micro({}), TV); ok(s === 200 && b.symbol === "BTCUSD" && b.event === "ENTRY_LONG", "Micropulse BTC accepté depuis une IP TradingView");
[s] = await call("POST", "/ingest/tradingview", micro({}), { "cf-connecting-ip": "1.2.3.4" }); ok(s === 401, "Micropulse refusé hors IP TradingView");
[s, b] = await call("GET", "/micropulse?symbol=BTCUSD"); ok(s === 401, "lecture Micropulse refusée sans jeton");
[s, b] = await call("GET", "/micropulse?symbol=BTCUSD", undefined, AUTH);
ok(s === 200 && b.events.length === 1 && b.events[0].payload.entry === 47903.03 && b.events[0].payload.symbol === "BTCUSD" && b.events[0].receivedAt > 0, "lecture Micropulse BTC");
[s, b] = await call("GET", "/micropulse?symbol=XAUUSD", undefined, AUTH); ok(s === 200 && b.events.length === 0, "boîte GOLD vide : pas de fuite BTC → GOLD");
[s, b] = await call("GET", "/micropulse?symbol=NAS100", undefined, AUTH); ok(s === 400 && b.error === "unsupported_symbol", "NASDAQ refusé sur /micropulse");
[s, b] = await call("GET", "/mailbox?symbol=BTCUSD", undefined, AUTH); ok(s === 200 && b.payload.price === 64000 && !JSON.stringify(b).includes("MICROPULSE"), "boîte ALIGN BTC intacte (aucun Micropulse dedans)");
[s, b] = await call("POST", "/ingest/tradingview", micro({ tickerid: "FOREXCOM:XAUUSD", event: "ENTRY_SHORT", entry: 2400, sl: 2410, tp: 2380, close: 2400 }), TV);
ok(s === 200 && b.symbol === "XAUUSD", "Micropulse GOLD classé par le graphique réel");
[s, b] = await call("GET", "/micropulse?symbol=XAUUSD", undefined, AUTH); ok(b.events.length === 1 && b.events[0].payload.event === "ENTRY_SHORT", "lecture Micropulse GOLD");
[s, b] = await call("GET", "/micropulse?symbol=BTCUSD", undefined, AUTH); ok(b.events.length === 1 && b.events[0].payload.event === "ENTRY_LONG", "BTC non pollué par GOLD");
[s, b] = await call("POST", "/ingest/tradingview", micro({ tickerid: "FX:NAS100" }), TV); ok(s === 400 && b.error === "invalid_micropulse_event", "marché inconnu (NAS100) refusé");
[s, b] = await call("POST", "/ingest/tradingview", micro({ tickerid: "X:BTCXAU" }), TV); ok(s === 400, "ticker ambigu BTC+XAU refusé");
[s, b] = await call("POST", "/ingest/tradingview", micro({ event: "ENTRY_MAYBE" }), TV); ok(s === 400, "événement inconnu refusé");
[s, b] = await call("POST", "/ingest/tradingview", micro({ symbol: "XAUUSD" }), TV);
[s, b] = await call("GET", "/micropulse?symbol=XAUUSD", undefined, AUTH); ok(b.events.length === 1, "le « symbol » libre du message est ignoré : seul le graphique compte");
[s, b] = await call("POST", "/ingest/tradingview", micro({ event: "SORTIE_LONG", entry: null, sl: null, tp: null }), TV); ok(s === 200, "SORTIE sans niveaux acceptée");
[s, b] = await call("GET", "/micropulse?symbol=BTCUSD", undefined, AUTH); ok(b.events.length === 2 && b.events[0].receivedAt <= b.events[1].receivedAt, "un emplacement par événement, du plus ancien au plus récent");
[s, b] = await call("POST", "/ingest/tradingview", micro({ interval: "5" }), TV); ok(s === 400 && b.error === "invalid_micropulse_event", "unité de temps M5 refusée (Micropulse = scalp M1)");
[s, b] = await call("POST", "/ingest/tradingview", micro({ interval: "1M" }), TV); ok(s === 400, "« 1M » (mensuel) refusé : seul « 1 » est une minute");
[s, b] = await call("POST", "/ingest/tradingview", micro({ interval: undefined }), TV); ok(s === 400, "unité de temps absente refusée");
[s, b] = await call("POST", "/ingest/tradingview", micro({ tickerid: "FOREXCOM:XAUUSD", event: "ENTRY_SHORT", entry: true, sl: 0.9, tp: 1.1, close: true }), TV);
ok(s === 200, "message à niveaux booléens reçu (nettoyé, jamais converti en 1)");
[s, b] = await call("GET", "/micropulse?symbol=XAUUSD", undefined, AUTH);
const dernier = b.events.map((e) => e.payload).filter((p) => p.event === "ENTRY_SHORT").pop();
ok(dernier && !("entry" in dernier) && !("close" in dernier) && dernier.sl === 0.9, "niveaux booléens supprimés avant toute conversion (le bot refusera : niveaux absents)");

[s, b] = await call("OPTIONS", "/show/state", undefined, { origin: "https://adelkhatra-bit.github.io" });
ok(s === 200 && b.ok, "prévol CORS de la scène autorisé");
const invalidShow = { type: "ALIGN_SHOW", action: "PAIR", ts: Date.now(), startAt: Date.now() + 5000,
  market: "BTC", speaker1: "x", speaker2: "l", text1: "Texte de test assez long.", text2: "Autre texte assez long.",
  duration1: 4000, duration2: 4000 };
[s, b] = await call("GET", "/show/publish?message=" + encodeURIComponent(JSON.stringify(invalidShow)), undefined,
  { origin: "https://adelkhatra-bit.github.io" });
ok(s === 400 && b.error === "invalid_show_payload", "locuteur invalide refusé");
const showNow = Date.now();
const showPayload = {
  ...invalidShow,
  id: "show-" + showNow,
  market: "BTC",
  speaker1: "t", text1: "Le BTC reste calme pour l'instant.",
  speaker2: "l", text2: "Nous attendons une clôture confirmée.",
  speaker1EN: "t", text1EN: "BTC is quiet for now.",
  speaker2EN: "l", text2EN: "We are waiting for a confirmed close.",
  duration1: 4000, duration2: 4000, duration1EN: 4000, duration2EN: 4000
};
const missingEnglish = { ...showPayload, text2EN: "" };
[s, b] = await call("GET", "/show/publish?message=" + encodeURIComponent(JSON.stringify(missingEnglish)), undefined,
  { origin: "https://adelkhatra-bit.github.io" });
ok(s === 400 && b.error === "invalid_show_payload", "duo incomplet sans traduction refusé");
const missingMarket = { ...showPayload, market: "" };
[s, b] = await call("GET", "/show/publish?message=" + encodeURIComponent(JSON.stringify(missingMarket)), undefined,
  { origin: "https://adelkhatra-bit.github.io" });
ok(s === 400 && b.error === "invalid_show_payload", "duo sans marché identifié refusé");
const showUrl = "/show/publish?message=" + encodeURIComponent(JSON.stringify(showPayload));
[s, b] = await call("GET", showUrl, undefined, { origin: "https://adelkhatra-bit.github.io" });
ok(s === 200 && b.ok, "publication du duo autorisée depuis GitHub Pages");
[s, b] = await call("GET", "/show/state", undefined, { origin: "https://adelkhatra-bit.github.io" });
ok(s === 200 && b.show.id === showPayload.id && b.show.speaker1 === "t" && b.show.speaker2 === "l" &&
  b.show.market === "BTC" && b.show.text1EN === showPayload.text1EN && b.show.text2EN === showPayload.text2EN &&
  b.show.speaker1EN === "t" && b.show.speaker2EN === "l", "lecture du duo bilingue depuis le relais isolé");
[s, b] = await call("GET", showUrl);
ok(s === 403 && b.error === "origin_forbidden", "publication du duo refusée hors origine autorisée");
const tooSoon = { ...showPayload, id: "show-too-soon", ts: showNow + 1000, startAt: Date.now() + 5000 };
[s, b] = await call("GET", "/show/publish?message=" + encodeURIComponent(JSON.stringify(tooSoon)), undefined, { origin: "https://adelkhatra-bit.github.io" });
ok(s === 429 && b.error === "show_rate_limited", "publication du duo limitée en fréquence");

const voicePayload = {
  type: "ALIGN_VOICE", action: "START", speaker: "l", lang: "fr",
  ts: Date.now(), text: "Leïla prend la parole sur le contexte du marché.", durationMs: 5000,
};
[s, b] = await call("GET", "/show/voice?message=" + encodeURIComponent(JSON.stringify(voicePayload)));
ok(s === 200 && b.ok, "événement vocal Leïla accepté");
[s, b] = await call("GET", "/show/coach?enabled=1");
ok(s === 200 && b.voiceEnabled, "activation coach vocal propagée à la scène");
[s, b] = await call("GET", "/show/state", undefined, { origin: "https://adelkhatra-bit.github.io" });
ok(s === 200 && b.voiceEnabled && b.voice.speaker === "l", "état vocal et locuteur lisibles par la scène");
[s, b] = await call("GET", "/show/coach?enabled=0");
ok(s === 200 && !b.voiceEnabled, "désactivation coach vocal propagée à la scène");
[s, b] = await call("GET", "/show/state", undefined, { origin: "https://adelkhatra-bit.github.io" });
ok(s === 200 && !b.voiceEnabled && b.voice === null, "désactivation arrête aussi l'avatar");
[s, b] = await call("GET", "/mailbox?symbol=BTCUSD", undefined, { authorization: "Bearer " + env.ALIGN_TV_MAILBOX_TOKEN });
ok(s === 200 && b.payload.price === 64000, "relais du spectacle isolé de la boîte BTC");
// « je suis là » : jeton en en-tête uniquement, marché validé, présence isolée de l'état d'affichage
{
  const pr = async (q, headers = {}) => { const r = await w.fetch(new Request("https://x/show/presence?" + q, { method: "GET", headers }), env); return [r.status, await r.json()]; };
  const bon = { authorization: "Bearer " + env.ALIGN_PRESENCE_TOKEN };
  let [st] = await pr("name=Adel");
  ok(st === 401, "présence refusée sans jeton");
  [st] = await pr("name=Adel", { authorization: "Bearer " + "x".repeat(40) });
  ok(st === 401, "présence refusée avec mauvais jeton");
  [st] = await pr("name=Adel&token=" + env.ALIGN_PRESENCE_TOKEN);
  ok(st === 401, "présence refusée si le jeton est passé dans l'URL");
  [st] = await pr("name=" + encodeURIComponent("https://evil.example"), bon);
  ok(st === 400, "présence refusée si le nom n'est qu'un lien");
  [st] = await pr("name=Adel&market=FOO", bon);
  ok(st === 400, "présence refusée si le marché est inconnu");
  [st] = await pr("name=Adel&market=", bon);
  ok(st === 400, "présence refusée si le marché est vide (jamais de repli silencieux sur BTC)");
  const r2 = await w.fetch(new Request("https://x/show/presence?name=Adel", { headers: { authorization: "Bearer " } }), { ...env, ALIGN_PRESENCE_TOKEN: "" });
  ok(r2.status === 401, "présence fermée si aucun jeton configuré (fail-closed)");
  let b2;
  [st, b2] = await pr("name=" + encodeURIComponent("Marie<>") + "&market=GOLD", bon);
  ok(st === 200 && b2.ok, "présence acceptée avec jeton en en-tête");
  const d3 = await (await w.fetch(new Request("https://x/show/state"), env)).json();
  ok(d3.presence && d3.presence.name === "Marie" && d3.presence.marche === "GOLD", "présence visible dans /show/state, nom nettoyé");
}
console.log("OK   présence « je suis là » validée");

// Régression 04/12 : une alerte M1 ou M3 reçue dans la même fenêtre de relais ne doit jamais effacer le plan M15.
{
  const alerte = (timeframe, price) => ({ source: "ALIGN_MTF_PRO_V25", symbol: "BTCUSD", tickerid: "CRYPTO:BTCUSD", timeframe, price });
  const envoi = (p) => call("POST", "/ingest/" + env.ALIGN_TV_INGEST_TOKEN, JSON.stringify(p));
  const lire = () => call("GET", "/mailbox?symbol=BTCUSD", undefined, { authorization: "Bearer " + env.ALIGN_TV_MAILBOX_TOKEN });
  const parTf = (b) => Object.fromEntries((b.payloads || []).filter((p) => p.timeframe).map((p) => [p.timeframe, p]));
  let [s] = await envoi(alerte("M15", 64100)); ok(s === 200, "alerte M15 stockée");
  [s] = await envoi(alerte("M1", 64110)); ok(s === 200, "alerte M1 stockée juste après le M15");
  [s] = await envoi(alerte("M3", 64120)); ok(s === 200, "alerte M3 stockée juste après");
  let b;
  [s, b] = await lire();
  ok(s === 200 && parTf(b).M15?.price === 64100 && parTf(b).M1?.price === 64110 && parTf(b).M3?.price === 64120,
    "M15, M1 et M3 coexistent dans la boîte : aucun écrasement");
  ok(b.ok && b.payload && Array.isArray(b.payloads) && b.receivedAt > 0, "forme de réponse compatible : payload + payloads + receivedAt");
  await envoi(alerte("M1", 64130));
  [s, b] = await lire();
  const m1 = (b.payloads || []).filter((p) => p.timeframe === "M1");
  ok(m1.length === 1 && m1[0].price === 64130, "un seul emplacement par timeframe : la plus récente remplace l'ancienne");
  ok(parTf(b).M15?.price === 64100, "le plan M15 reste intact après le nouvel M1");
  await env.ALIGN_TV_MAILBOX.get("BTCUSD").fetch("https://box/tf/H4", { method: "PUT",
    body: JSON.stringify({ receivedAt: Date.now() - 11 * 60 * 1000, payload: alerte("H4", 1) }) });
  [s, b] = await lire();
  ok(s === 200 && !(b.payloads || []).some((p) => p.timeframe === "H4"), "emplacement vieux de plus de 10 min jamais servi");
  const sansTf = await envoi({ source: "ALIGN_MTF_PRO_V25", symbol: "BTCUSD", tickerid: "CRYPTO:BTCUSD", price: 64140 });
  ok(sansTf[0] === 200, "alerte sans timeframe acceptée (rangée à part)");
  [s, b] = await lire();
  ok(s === 200 && (b.payloads || []).some((p) => p.price === 64140 && !p.timeframe) && parTf(b).M15?.price === 64100,
    "alerte sans timeframe ne remplace aucun timeframe");
}
console.log("OK   boîte par timeframe : le plan M15 survit aux alertes M1 et M3");

// ALIGN TABLEAU : boîte séparée, texte lisible + JSON en dernière ligne.
{
  const tab = (x = {}) => JSON.stringify({ source: "ALIGN_TABLEAU", event: "PLAN", tickerid: "FOREXCOM:XAUUSD", interval: "1",
    bar_time: "1", sens: "LONG", entry: 3611.98, sl: 3606.06, tp1: 3619.9, texte: "PLAN", ...x });
  const identite = { position: "1798286400000", scenario: "GOLD-261229-0001", moteur: "M1-20261229-68" };
  let [s, b] = await call("POST", "/ingest/tradingview", "📐 PLAN TRACE — XAUUSD  ACHAT\nEntree  3611.98\n" + tab({ ob: true, ...identite }), TV);
  ok(s === 200 && b.symbol === "XAUUSD" && b.event === "PLAN", "TABLEAU : texte lisible + JSON accepté");
  [s] = await call("GET", "/tableau?symbol=XAUUSD"); ok(s === 401, "lecture TABLEAU refusée sans jeton");
  [s, b] = await call("GET", "/tableau?symbol=XAUUSD", undefined, AUTH);
  const plan = b.events[0]?.payload;
  ok(b.events.length === 1 && plan.entry === 3611.98 && plan.ob === true, "lecture TABLEAU GOLD conserve le marqueur OB");
  ok(plan.tickerid === "FOREXCOM:XAUUSD" && plan.position === identite.position &&
     plan.scenario === identite.scenario && plan.moteur === identite.moteur,
     "TABLEAU : tickerid fournisseur, position, scénario et moteur préservés sans normalisation");
  [s, b] = await call("POST", "/ingest/tradingview", tab({ event: "PLAN_EFFACE", entry: 3611.98, sl: 3606.06,
    stop_suiveur: 3611.98, tp_atteints: 2, tp_total: 3, stop_est_suiveur: true, texte: "STOP TOUCHE" }), TV);
  ok(s === 200 && b.event === "PLAN_EFFACE", "TABLEAU : clôture acceptée");
  [s, b] = await call("GET", "/tableau?symbol=XAUUSD", undefined, AUTH);
  const cloture = b.events.map((e) => e.payload).find((p) => p.event === "PLAN_EFFACE");
  ok(cloture?.tp_atteints === 2 && cloture?.tp_total === 3 && cloture?.stop_est_suiveur === true &&
     cloture?.stop_suiveur === 3611.98 && cloture?.sl === 3606.06,
     "TABLEAU : Worker préserve les TP atteints et la preuve du stop suiveur jusqu'au bridge");
  [s, b] = await call("POST", "/ingest/tradingview", tab({ event: "PLAN_EFFACE", tp_atteints: "2",
    tp_total: 4, stop_est_suiveur: "true" }), TV);
  [s, b] = await call("GET", "/tableau?symbol=XAUUSD", undefined, AUTH);
  const invalide = b.events.map((e) => e.payload).find((p) => p.event === "PLAN_EFFACE" && p.tp_total === undefined);
  ok(invalide && !("tp_atteints" in invalide) && !("stop_est_suiveur" in invalide),
     "TABLEAU : champs de clôture mal typés ou hors plage refusés");
  [s, b] = await call("GET", "/tableau?symbol=BTCUSD", undefined, AUTH); ok(b.events.length === 0, "TABLEAU : pas de fuite GOLD → BTC");
  [s, b] = await call("POST", "/ingest/tradingview", tab({ tickerid: "TVC:DXY" }), TV); ok(s === 400, "TABLEAU : dollar refusé");
  [s, b] = await call("POST", "/ingest/tradingview", tab({ interval: "5" }), TV); ok(s === 400, "TABLEAU : autre unité refusée");
  // 24/12, 11 h 46 : « 400 Bad Request » sur une zone touchée, le message n'arrivait jamais sur Telegram.
  for (const event of ["TENDANCE", "ZONE", "CASSURE_ZONE"]) {
    [s, b] = await call("POST", "/ingest/tradingview", tab({ event, sens: "SHORT", jour: -1, h1: 1, atr15: 5.2 }), TV);
    ok(s === 200 && b.event === event, "TABLEAU : " + event + " accepté");
  }
  [s, b] = await call("GET", "/tableau?symbol=XAUUSD", undefined, AUTH);
  const cassure = b.events.map((e) => e.payload).find((p) => p.event === "CASSURE_ZONE");
  ok(cassure.jour === -1 && cassure.h1 === 1 && cassure.atr15 === 5.2, "TABLEAU : jour, 1 h et ATR transmis au contrôle du bot");
  [s, b] = await call("POST", "/ingest/tradingview", "🔄 RETOURNEMENT\nsimple texte", TV); ok(s === 202 && b.ignored, "texte sans JSON ignoré");
}

// File durable : rien n'est remplacé, un renvoi est reconnu, le ménage respecte la durée utile de chaque événement.
{
  const vraie = Date.now; let t = vraie() + 40 * 3600e3; Date.now = () => t;
  const ev = (event, bar, x = {}) => call("POST", "/ingest/tradingview", JSON.stringify({ source: "ALIGN_TABLEAU", event, tickerid: "CRYPTO:BTCUSD",
    interval: "1", bar_time: String(bar), sens: "LONG", ...x }), TV);
  const file = async () => (await call("GET", "/tableau?symbol=BTCUSD", undefined, AUTH))[1].events;
  const B = 1798286400000;
  for (const [i, e] of ["PLAN", "PLAN_EFFACE", "TP1", "STOP_DEPLACE"].entries()) {
    await ev(e, B + i, { position: String(B) }); t += 1000; await ev(e, B + 600000 + i, { position: String(B + 600000) }); t += 1000;
  }
  let f = await file();
  ok(f.length === 8 && ["PLAN", "PLAN_EFFACE", "TP1", "STOP_DEPLACE"].every((e) => f.filter((x) => x.payload.event === e).length === 2),
    "deux événements du même type : les deux restent en file");
  ok(f[0].payload.position === String(B), "identité de position transmise");
  const premier = f[0].receivedAt; t += 5000; await ev("PLAN", B, { position: String(B) });
  f = await file(); ok(f.length === 8 && f[0].receivedAt === premier, "renvoi TradingView : ni doublon, ni nouvelle heure de réception");
  await ev("ZONE_APPROCHEE", B + 1); await ev("REFUS", B + 2); ok((await file()).length === 10, "informations servies à chaud");
  await ev("STOP_DEPLACE", B + 5, { stop_suiveur: 49000 }); await ev("STOP_DEPLACE", B + 5, { stop_suiveur: 49010 }); await ev("STOP_DEPLACE", B + 5, { stop_suiveur: 49010 });
  ok((await file()).length === 12, "même type, même bougie, contenu différent : les deux gardés ; renvoi identique reconnu");
  t += 11 * 60e3; ok((await file()).length === 10, "information périmée après 10 min, événements de position gardés");
  t += 23 * 3600e3; ok((await file()).length === 10, "événements de position encore là 23 h après");
  t += 3600e3; ok((await file()).length === 0, "rien n'est servi au-delà de 24 h");
  await ev("PLAN", B + 9e9, { position: "pas-une-heure" }); f = await file();
  ok(f.length === 1 && !("position" in f[0].payload), "identité mal formée omise, événement gardé");
  let maxi = 0;
  for (let h = 0; h < 24 * 30; h++) { t += 3600e3; await ev("STOP_DEPLACE", B + 1e10 + h * 3600e3); await ev("ZONE", B + 1e10 + h * 3600e3);
    maxi = Math.max(maxi, taille("TABLEAU:BTCUSD")); }
  ok(maxi <= 27, "30 jours d'événements : le stockage ne grossit pas (maximum " + maxi + ")");
  Date.now = vraie;
}
console.log("OK   file durable ALIGN TABLEAU");

// ── Copie durable de l'historique ─────────────────────────────────────────────
{
  const L = (n, v = n) => ({ cle: "h:" + String(n).padStart(12, "0"), ligne: "ligne " + v });
  const poster = (lignes, h = AUTH) => call("POST", "/historique", JSON.stringify({ lignes }), h);
  [s] = await poster([L(1)], {}); ok(s === 401, "historique : écriture refusée sans jeton");
  [s] = await poster([L(1)], TV); ok(s === 401, "historique : une IP TradingView ne suffit pas");
  [s] = await call("GET", "/historique"); ok(s === 401, "historique : lecture refusée sans jeton");
  [s, b] = await poster([L(2), L(1)]); ok(s === 200 && b.neuves === 2 && b.total === 2, "historique : deux lignes gardées");
  [s, b] = await poster([L(1, "modifiée"), L(3)]); ok(b.neuves === 1 && b.total === 3, "historique : un renvoi ne crée pas de doublon");
  [s, b] = await call("GET", "/historique?limite=2", undefined, AUTH); ok(b.lignes.length === 2 && b.lignes[0].ligne === "ligne 1", "historique : ordre et première valeur gardés");
  [s, b] = await call("GET", "/historique?limite=2&apres=" + b.lignes[1].cle, undefined, AUTH); ok(b.lignes.length === 1 && b.lignes[0].ligne === "ligne 3", "historique : page suivante");
  [s] = await poster([{ cle: "tf:PIRATE", ligne: "x" }]); ok(s === 400, "historique : clé étrangère refusée");
  [s] = await poster(Array.from({ length: 101 }, (_, i) => L(i))); ok(s === 400, "historique : lot trop grand refusé");
  await poster([{ cle: "b:BTC_m1-2026-12-26", ligne: "[[1,2,3,4,5]]" }]);
  [s, b] = await call("GET", "/historique?genre=b", undefined, AUTH); ok(b.lignes.length === 1 && b.total === 4, "historique : bougies rangées à part");
  [s] = await call("DELETE", "/historique", undefined, AUTH); ok(s === 404, "historique : aucun effacement possible");
}
