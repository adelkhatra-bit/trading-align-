"""Normalisation et provenance des annonces économiques ALIGN.

Le flux Forex Factory/Fair Economy reste un agrégateur de calendrier, pas une source
officielle de publication des statistiques. Les valeurs réelles ne sont affichées
que si le flux les fournit; sinon le rapport le dit explicitement.
"""
from __future__ import annotations

import datetime as dt
import email.utils
import hashlib
import re
from zoneinfo import ZoneInfo

UTC = dt.timezone.utc
PARIS = ZoneInfo("Europe/Paris")

CALENDAR_URL = "https://nfs.faireconomy.media/ff_calendar_thisweek.json"
CALENDAR_SOURCE = "Forex Factory / Fair Economy (flux agrégé)"

_OFFICIAL_SOURCES = (
    {
        "name": "U.S. Bureau of Labor Statistics — Consumer Price Index",
        "url": "https://www.bls.gov/news.release/cpi.toc.htm",
        "keywords": ("consumer price index", "cpi"),
    },
    {
        "name": "U.S. Bureau of Labor Statistics — Producer Price Index",
        "url": "https://www.bls.gov/news.release/ppi.toc.htm",
        "keywords": ("producer price index", "ppi"),
    },
    {
        "name": "U.S. Bureau of Labor Statistics — Employment Situation",
        "url": "https://www.bls.gov/news.release/empsit.toc.htm",
        "keywords": (
            "employment situation", "nonfarm payroll", "payrolls",
            "unemployment rate",
        ),
    },
    {
        "name": "U.S. Bureau of Labor Statistics — JOLTS",
        "url": "https://www.bls.gov/news.release/jolts.toc.htm",
        "keywords": ("jolts", "job openings"),
    },
    {
        "name": "U.S. Department of Labor — Weekly Unemployment Claims",
        "url": "https://www.dol.gov/ui/data.pdf",
        "keywords": ("unemployment claims", "jobless claims", "initial claims"),
    },
    {
        "name": "U.S. Bureau of Economic Analysis (BEA)",
        "url": "https://www.bea.gov/news/schedule",
        "keywords": (
            "gross domestic product", "prelim gdp", "gdp", "core pce",
            "pce", "personal income", "personal spending",
        ),
    },
    {
        "name": "Federal Reserve",
        "url": "https://www.federalreserve.gov/monetarypolicy/fomccalendars.htm",
        "keywords": (
            "fomc", "federal reserve", "fed funds", "rate decision",
            "interest rate", "powell", "fed ", "fed governor", "speaks",
            "beige book",
        ),
    },
    {
        "name": "U.S. Census Bureau",
        "url": "https://www.census.gov/economic-indicators/calendar-listview.html",
        "keywords": (
            "goods trade balance", "trade balance", "international trade",
            "wholesale inventories", "retail inventories",
            "advance economic indicators", "advance wholesale",
            "advance retail", "retail sales", "durable goods", "new home sales",
        ),
    },
)

_LOW_IMPACT_MACRO_KEYWORDS = (
    "goods trade balance", "trade balance", "international trade",
    "wholesale inventories", "retail inventories", "advance economic indicators",
    "advance wholesale", "advance retail", "retail sales", "durable goods",
    "new home sales", "consumer confidence", "unemployment claims",
    "jobless claims", "core pce", "pce", "personal income", "personal spending",
    "prelim gdp", "gdp", "employment situation", "nonfarm payroll", "payrolls",
    "consumer price index", "cpi", "producer price index", "ppi", "jolts",
    "job openings", "fomc", "federal reserve", "fed funds", "rate decision",
    "interest rate", "powell", "fed ", "speaks", "beige book",
)


def _clean(value, limit=240):
    text = re.sub(r"<[^>]*>", " ", "" if value is None else str(value))
    text = re.sub(r"[\x00-\x1f\x7f]+", " ", text)
    return re.sub(r"\s+", " ", text).strip()[:limit]


def _timestamp(value):
    """Convertit uniquement une date avec fuseau explicite; jamais d'heure locale implicite."""
    if value in (None, ""):
        return None
    if isinstance(value, (int, float)):
        number = float(value)
        if number > 10_000_000_000:
            number /= 1000.0
        return int(number)
    raw = str(value).strip()
    parsed = None
    try:
        parsed = dt.datetime.fromisoformat(raw.replace("Z", "+00:00"))
    except (TypeError, ValueError):
        try:
            parsed = email.utils.parsedate_to_datetime(raw)
        except (TypeError, ValueError, OverflowError):
            return None
    if parsed is None or parsed.tzinfo is None:
        return None
    return int(parsed.astimezone(UTC).timestamp())


def _official_source(title):
    lowered = title.lower()
    for source in _OFFICIAL_SOURCES:
        if any(keyword in lowered for keyword in source["keywords"]):
            return {"name": source["name"], "url": source["url"]}
    return None


# Adel, 28 décembre 2026 : « que tous les discours [...] tout ce qui pourrait faire bouger le marché ». Hors États-Unis : seulement les annonces
# fortes et les prises de parole des grandes banques centrales. Information : jamais bloquantes, jamais présentées comme des news USA.
MONDE = {"EUR": "Zone euro (BCE)", "GBP": "Royaume-Uni", "JPY": "Japon", "CNY": "Chine"}


def normaliser_evenement(raw, retrieved_at):
    """Normalise un événement USD, ou une annonce forte / un discours d'une autre grande banque centrale, et conserve les limites de provenance."""
    if not isinstance(raw, dict):
        return None
    currency = _clean(raw.get("country") or raw.get("currency"), 8).upper()
    title = _clean(raw.get("title") or raw.get("name"))
    event_ts = _timestamp(raw.get("date") or raw.get("event_at"))
    if not title or event_ts is None:
        return None

    impact = _clean(raw.get("impact") or "Unknown", 16).title()
    monde = currency in MONDE and (impact == "High" or impact == "Medium" and famille({"titre": title})[0] == "parole")
    if currency != "USD" and not monde:
        return None
    lowered = title.lower()
    macro_match = any(keyword in lowered for keyword in _LOW_IMPACT_MACRO_KEYWORDS)
    if impact not in ("High", "Medium", "Low"):
        return None
    if impact == "Low" and not macro_match:
        relevance = "calendar_low"
    elif impact == "Low":
        relevance = "macro_watch"
    else:
        relevance = "monde" if monde else "calendar_impact"

    official = _official_source(title)
    event_utc = dt.datetime.fromtimestamp(event_ts, UTC)
    event_paris = event_utc.astimezone(PARIS)
    # updated_at décrit la mise à jour de la fiche calendrier, pas la publication économique.
    # Ne jamais le présenter comme l'heure réelle de publication de la statistique.
    published_value = next(
        (raw.get(key) for key in (
            "published_at", "publishedAt", "publication_time", "publicationTime",
            "pubDate", "datePublished",
        ) if raw.get(key) not in (None, "")),
        None,
    )
    published_ts = _timestamp(published_value)
    updated_value = next(
        (raw.get(key) for key in ("updated_at", "updatedAt", "last_updated", "lastUpdated")
         if raw.get(key) not in (None, "")),
        None,
    )
    updated_ts = _timestamp(updated_value)
    actual_raw = next(
        (raw.get(key) for key in ("actual", "actualValue", "result")
         if raw.get(key) not in (None, "")),
        None,
    )
    actual = _clean(actual_raw, 100)
    forecast = _clean(raw.get("forecast"), 100)
    previous = _clean(raw.get("previous"), 100)
    # Les libellés FOMC (décision, taux, projections) peuvent être fournis comme
    # plusieurs lignes au même instant par le calendrier. Ils représentent un seul rendez-vous.
    fomc_alias = not monde and any(term in lowered for term in (
        "fomc", "economic projections", "federal funds rate", "rate decision",
    ))
    identity = "|".join((
        CALENDAR_SOURCE, currency, "FOMC" if fomc_alias else title.casefold(), str(event_ts)
    ))
    event_id = hashlib.sha256(identity.encode("utf-8")).hexdigest()[:20]

    return {
        "id": event_id,
        "titre": title,
        "pays": currency,
        "currency": currency,
        "t": event_ts,
        "event_at_utc": event_utc.isoformat().replace("+00:00", "Z"),
        "event_at_paris": event_paris.isoformat(),
        "impact": impact,
        "importance": impact,
        "importance_source": CALENDAR_SOURCE,
        "relevance": relevance,
        "entry_block": not monde and impact in ("High", "Medium"),
        "prev": forecast,
        "forecast": forecast,
        "avant": previous,
        "previous": previous,
        "actual": actual or None,
        "actual_source": CALENDAR_SOURCE if actual else None,
        "actual_verified_officially": False,
        "actual_first_seen_at": int(retrieved_at) if actual else None,
        "published_at": published_ts,
        "published_at_source": CALENDAR_SOURCE if published_ts is not None else None,
        "published_at_paris": (
            dt.datetime.fromtimestamp(published_ts, PARIS).isoformat()
            if published_ts is not None else None
        ),
        "source_updated_at": updated_ts,
        "source_updated_at_paris": (
            dt.datetime.fromtimestamp(updated_ts, PARIS).isoformat()
            if updated_ts is not None else None
        ),
        "source_name": CALENDAR_SOURCE,
        "source_url": CALENDAR_URL,
        "retrieved_at": int(retrieved_at),
        "official_source_name": official["name"] if official else None,
        "official_source_url": official["url"] if official else None,
    }


def normaliser_evenements(raw_events, retrieved_at):
    """Retourne (événements de veille, tous les événements USD du jour)."""
    daily = {}
    for raw in raw_events if isinstance(raw_events, list) else []:
        event = normaliser_evenement(raw, retrieved_at)
        if event is not None:
            existing = daily.get(event["id"])
            if existing is None:
                daily[event["id"]] = event
            else:
                # Garder le libellé le plus précis (notamment Economic Projections)
                # et compléter les champs manquants sans écraser une valeur déjà reçue.
                def score(item):
                    name = str(item.get("titre") or "").casefold()
                    impact_score = {"High": 3, "Medium": 2, "Low": 1}.get(item.get("impact"), 0)
                    return ("economic projections" in name, "fomc" in name, len(name), impact_score)
                preferred = dict(max((existing, event), key=score))
                for field in (
                    "actual", "forecast", "previous", "published_at", "published_at_paris",
                    "actual_source", "actual_first_seen_at", "source_updated_at",
                    "source_updated_at_paris", "official_source_name", "official_source_url",
                ):
                    if preferred.get(field) in (None, ""):
                        preferred[field] = existing.get(field) or event.get(field)
                impact_rank = {"High": 3, "Medium": 2, "Low": 1}
                impact = max(
                    (existing.get("impact"), event.get("impact")),
                    key=lambda value: impact_rank.get(value, 0),
                )
                preferred["impact"] = preferred["importance"] = impact
                preferred["entry_block"] = preferred["relevance"] != "monde" and impact in ("High", "Medium")
                daily[event["id"]] = preferred
    tous = sorted(daily.values(), key=lambda event: (event["t"], event["id"]))
    all_usd = [event for event in tous if event["relevance"] != "monde"]
    blocking = [event for event in all_usd if event["impact"] in ("High", "Medium")]
    watch = [
        event for event in tous
        if event["relevance"] == "monde" or event["impact"] == "Low" and event["relevance"] == "macro_watch"
    ]
    return blocking, watch, all_usd


def event_key(event):
    return str(event.get("id") or f'{event.get("t", 0)}:{event.get("titre", "")}')


def intervalle_rafraichissement(events, now):
    """Rafraîchit plus souvent avant/après une publication pour capter son résultat."""
    distances = []
    for event in events or []:
        try:
            distances.append(int(event["t"]) - int(now))
        except (KeyError, TypeError, ValueError):
            continue
    if any(-45 * 60 <= distance <= 120 * 60 for distance in distances):
        return 300
    if any(-6 * 3600 <= distance <= 6 * 3600 for distance in distances):
        return 900
    return 3600


def source_line(event):
    parts = [
        f"Calendrier: {event.get('source_name') or CALENDAR_SOURCE}",
        event.get("source_url") or CALENDAR_URL,
    ]
    if event.get("official_source_name") and event.get("official_source_url"):
        parts.extend((
            f"Référence officielle: {event['official_source_name']}",
            event["official_source_url"],
        ))
    return " • ".join(parts)


def facts_line(event):
    """Sépare les valeurs du flux agrégé des données officielles et de la réaction prix."""
    actual = _clean(event.get("actual"), 100)
    forecast_raw = event.get("forecast") if event.get("forecast") not in (None, "") else event.get("prev")
    previous_raw = event.get("previous") if event.get("previous") not in (None, "") else event.get("avant")
    forecast = _clean(forecast_raw, 100)
    previous = _clean(previous_raw, 100)
    if actual:
        line = f"📌 Valeur reçue du calendrier agrégé (non vérifiée directement auprès de l’organisme): {actual}"
    else:
        line = "📌 Valeur publiée: non reçue dans le flux au moment du contrôle; aucun chiffre n'est inventé."
    if forecast:
        line += f" • Prévision: {forecast}"
    if previous:
        line += f" • Précédent: {previous}"
    published = event.get("published_at_paris")
    if published:
        line += f"\n🕒 Publication déclarée par le flux: {published}"
    else:
        line += "\n🕒 Heure de publication distincte: non fournie par le flux."
    if actual:
        line += f"\nSource de la valeur: {event.get('actual_source') or CALENDAR_SOURCE}"
    official_name = event.get("official_source_name")
    official_url = event.get("official_source_url")
    if official_name and official_url:
        line += f"\n🔗 Référence officielle: {official_name} — {official_url}"
    else:
        line += f"\n🔗 Source du calendrier: {event.get('source_url') or CALENDAR_URL}"
    return line


# ───────────────────────── impact probable, sans IA (Adel, 27 décembre 2026) ─────────────────────────
# « qui donne bien le rapport, si ça impacte pour la baisse ou la hausse du marché, pour le Gold ou le BTC ». Mécanisme habituel par le dollar
# et les taux : un chiffre qui pousse les taux vers le haut pèse sur l'or et souvent sur le BTC. Un repère, jamais une certitude.
_CHOMAGE = ("unemployment", "jobless", "claims")
_PRIX = ("cpi", "consumer price", "ppi", "producer price", "pce", "price index", "prices", "hourly earnings", "inflation expectations")
_TAUX = ("fed funds", "federal funds", "rate decision", "interest rate")
_ACTIVITE = ("nonfarm", "non-farm", "payroll", "employment change", "jolts", "job openings", "gdp", "retail sales", "pmi", "ism ", "durable goods",
             "consumer confidence", "consumer sentiment", "personal spending", "personal income", "home sales", "industrial production")
_PAROLE = ("speaks", "speech", "monetary policy report hearings", "monetary policy statement", "monetary policy summary", "testifies", "press conference", "fomc statement", "meeting minutes", "economic projections", "beige book", "powell")


def famille(event):
    """(famille, sens) : sens = -1 si un chiffre plus HAUT que prévu pèse en général sur BTC et Gold, +1 s'il les soutient."""
    titre = " " + str(event.get("titre") or event.get("title") or "").lower() + " "
    if any(k in titre for k in _PAROLE):
        return "parole", 0
    if any(k in titre for k in _CHOMAGE):
        return "chomage", 1
    if any(k in titre for k in _TAUX):
        return "taux", -1
    if any(k in titre for k in _PRIX):
        return "prix", -1
    if any(k in titre for k in _ACTIVITE):
        return "activite", -1
    return "autre", 0


def _valeur(texte):
    m = re.fullmatch(r"\s*([<>]?)\s*([+-]?\d+(?:[.,]\d+)?)\s*([%KMBT]?)\s*", str(texte or ""), re.I)
    if not m or m.group(1):
        return None
    return float(m.group(2).replace(",", ".")) * {"K": 1e3, "M": 1e6, "B": 1e9, "T": 1e12}.get(m.group(3).upper(), 1)


def impact_lines(event):
    """Ce que l'annonce veut dire pour BTC et Gold : les deux scénarios avant, le résultat après publication."""
    fam, sens = famille(event)
    garde = "⚠️ Repère habituel, pas une certitude : attends la réaction du prix."
    if event.get("relevance") == "monde":
        return [f"📊 {MONDE.get(event.get('currency'), 'Hors USA')} : effet indirect sur BTC et Gold, surtout par le dollar.", "Pas de sens habituel fiable : regarde la réaction du prix."]
    if fam == "parole":
        return ["📊 Impact possible sur BTC et Gold :", "🔴 Ton ferme (taux hauts plus longtemps) → plutôt BAISSE",
                "🟢 Ton souple (baisse des taux) → plutôt HAUSSE", "Le sens dépend des mots : inconnu avant le discours.", garde]
    if not sens:
        return ["📊 Impact sur BTC et Gold : pas de sens habituel pour cette annonce, prudence."]
    prevu_txt = _clean(event.get("forecast") or event.get("prev"), 40)
    reel_txt = _clean(event.get("actual"), 40)
    prevu, reel = _valeur(prevu_txt), _valeur(reel_txt)
    haut, bas = ("HAUSSE", "BAISSE") if sens == 1 else ("BAISSE", "HAUSSE")
    pastille = {"HAUSSE": "🟢", "BAISSE": "🔴"}
    if reel is not None and prevu is not None:
        if reel == prevu:
            return [f"📊 Résultat {reel_txt}, comme prévu : impact limité sur BTC et Gold.", garde]
        mouvement = haut if reel > prevu else bas
        return [f"📊 Résultat {reel_txt}, plus {'HAUT' if reel > prevu else 'BAS'} que prévu ({prevu_txt}) :",
                f"🟠 BTC : {pastille[mouvement]} plutôt {mouvement}", f"🥇 GOLD : {pastille[mouvement]} plutôt {mouvement}", garde]
    repere = f" ({prevu_txt})" if prevu_txt else ""
    return ["📊 Impact possible sur BTC et Gold :", f"{pastille[haut]} Plus HAUT que prévu{repere} → plutôt {haut}",
            f"{pastille[bas]} Plus BAS que prévu{repere} → plutôt {bas}", garde]


def zone(event):
    """« USD » ou le nom de la zone, pour les titres."""
    return MONDE.get(event.get("currency"), "USD") if event.get("relevance") == "monde" else "USD"


MOUVEMENT_MINI = {"BTC": 100.0, "GOLD": 4.0}


def reaction(marche, bougies, depuis):
    """« 🟢 HAUSSE (+120.0) » : ce que le PRIX a fait depuis le début d'un discours. Un fait observé, jamais une prévision. None sans bougie."""
    apres = [x for x in bougies or [] if x.get("t", 0) >= depuis]
    if not apres:
        return None
    ecart, ampleur = apres[-1]["c"] - apres[0]["o"], max(x["h"] for x in apres) - min(x["l"] for x in apres)
    net = abs(ecart) >= MOUVEMENT_MINI.get(marche, 0) and abs(ecart) >= 0.35 * ampleur
    return f"{('🟢 HAUSSE' if ecart > 0 else '🔴 BAISSE') if net else '⚪ sans direction nette'} ({ecart:+.1f} en {len(apres)} min)"


def proche(evenements, maintenant, avant=15 * 60, apres=15 * 60):
    """L'annonce High / Medium la plus proche dans la fenêtre, ou None."""
    proches = [e for e in evenements or [] if e.get("impact") in ("High", "Medium") and -apres <= int(e.get("t") or 0) - maintenant <= avant]
    return min(proches, key=lambda e: abs(int(e["t"]) - maintenant)) if proches else None
