from __future__ import annotations

from typing import Any
from urllib.parse import quote

import feedparser
import httpx

from app.models.schemas import CompanyProfile, EvidenceItem, MarketQuote, ResearchOutput


USER_AGENT = "Mozilla/5.0 (compatible; AIInvestmentMemoCopilot/1.0; +https://github.com/)"
TIMEOUT = 20.0
WIKI_API = "https://en.wikipedia.org/w/api.php"


def _get_json(url: str, params: dict[str, Any] | None = None) -> dict[str, Any]:
    with httpx.Client(timeout=TIMEOUT, headers={"User-Agent": USER_AGENT}) as client:
        response = client.get(url, params=params)
        response.raise_for_status()
        return response.json()


def _try_get_json(url: str, params: dict[str, Any] | None = None) -> dict[str, Any] | None:
    try:
        return _get_json(url, params=params)
    except Exception:
        return None


def _safe_float(value: Any) -> float | None:
    if isinstance(value, (int, float)):
        return float(value)
    if isinstance(value, dict):
        raw = value.get("raw")
        if isinstance(raw, (int, float)):
            return float(raw)
        fmt = value.get("fmt")
        try:
            return float(fmt)
        except Exception:
            return None
    return None


def _extract_fmt(value: Any) -> Any:
    if isinstance(value, dict):
        if "fmt" in value:
            return value.get("fmt")
        if "raw" in value:
            return value.get("raw")
    return value


def _search_company(query: str) -> dict[str, Any]:
    url = f"https://query2.finance.yahoo.com/v1/finance/search?q={quote(query)}&quotesCount=8&newsCount=0"
    data = _get_json(url)
    quotes = data.get("quotes") or []
    for item in quotes:
        quote_type = str(item.get("quoteType", "")).upper()
        if quote_type == "EQUITY":
            return item
    return quotes[0] if quotes else {}


def _fetch_quote_summary(symbol: str) -> dict[str, Any] | None:
    modules = "price,assetProfile,financialData,defaultKeyStatistics,summaryDetail"
    url = f"https://query1.finance.yahoo.com/v10/finance/quoteSummary/{quote(symbol)}?modules={modules}"
    data = _try_get_json(url)
    if not data:
        return None
    result = (((data.get("quoteSummary") or {}).get("result") or [{}])[0])
    return result or None


def _fetch_yahoo_chart(symbol: str) -> dict[str, Any] | None:
    url = f"https://query1.finance.yahoo.com/v8/finance/chart/{quote(symbol)}"
    params = {"range": "5d", "interval": "1d", "includePrePost": "false", "events": "div,splits"}
    data = _try_get_json(url, params=params)
    if not data:
        return None
    result = (((data.get("chart") or {}).get("result") or [{}])[0])
    return result or None


def _fetch_wikipedia_page(query: str) -> dict[str, Any] | None:
    search_data = _try_get_json(
        WIKI_API,
        params={
            "action": "query",
            "list": "search",
            "srsearch": query,
            "format": "json",
            "srlimit": 1,
        },
    )
    hits = ((search_data or {}).get("query") or {}).get("search") or []
    if not hits:
        return None
    title = hits[0].get("title")
    if not title:
        return None
    summary = _try_get_json(
        f"https://en.wikipedia.org/api/rest_v1/page/summary/{quote(title.replace(' ', '_'))}"
    )
    if not summary:
        return None
    return {
        "title": summary.get("title") or title,
        "extract": summary.get("extract"),
        "url": ((summary.get("content_urls") or {}).get("desktop") or {}).get("page"),
        "wikibase_item": summary.get("wikibase_item"),
    }


def _wikidata_label(entity_id: str) -> str | None:
    entity = _try_get_json(f"https://www.wikidata.org/wiki/Special:EntityData/{entity_id}.json")
    if not entity:
        return None
    obj = ((entity.get("entities") or {}).get(entity_id) or {})
    labels = obj.get("labels") or {}
    return ((labels.get("en") or {}).get("value") or None)


def _first_claim_value(claims: dict[str, Any], prop: str) -> Any:
    values = claims.get(prop) or []
    for value in values:
        mainsnak = value.get("mainsnak") or {}
        datavalue = mainsnak.get("datavalue") or {}
        val = datavalue.get("value")
        if val is not None:
            return val
    return None


def _fetch_wikidata_details(entity_id: str) -> dict[str, Any]:
    data = _try_get_json(f"https://www.wikidata.org/wiki/Special:EntityData/{entity_id}.json")
    if not data:
        return {}
    entity = ((data.get("entities") or {}).get(entity_id) or {})
    claims = entity.get("claims") or {}

    website = _first_claim_value(claims, "P856")
    country_claim = _first_claim_value(claims, "P17")
    industry_claim = _first_claim_value(claims, "P452")
    exchange_claim = _first_claim_value(claims, "P414")

    def label_from_claim(claim: Any) -> str | None:
        if isinstance(claim, dict) and claim.get("id"):
            return _wikidata_label(claim["id"])
        return None

    return {
        "website": website if isinstance(website, str) else None,
        "country": label_from_claim(country_claim),
        "industry": label_from_claim(industry_claim),
        "exchange": label_from_claim(exchange_claim),
    }


def _infer_sector(industry: str | None, description: str | None) -> str | None:
    text = f"{industry or ''} {description or ''}".lower()
    mapping = [
        ("technology", ["software", "semiconductor", "cloud", "artificial intelligence", "hardware", "technology"]),
        ("financial services", ["bank", "asset management", "insurance", "financial"]),
        ("healthcare", ["biotech", "pharmaceutical", "medical", "healthcare"]),
        ("consumer", ["retail", "apparel", "consumer", "food", "beverage"]),
        ("industrial", ["industrial", "manufacturing", "aerospace", "logistics"]),
        ("energy", ["oil", "gas", "energy", "renewable", "utility"]),
        ("communication services", ["media", "telecom", "streaming", "advertising"]),
    ]
    for sector, keywords in mapping:
        if any(keyword in text for keyword in keywords):
            return sector.title()
    return None


def _fetch_news(company_name: str, ticker: str) -> list[EvidenceItem]:
    search_term = quote(f'"{company_name}" OR {ticker} when:30d')
    rss_url = f"https://news.google.com/rss/search?q={search_term}&hl=en-US&gl=US&ceid=US:en"
    feed = feedparser.parse(rss_url)
    items: list[EvidenceItem] = []
    for entry in feed.entries[:6]:
        summary = getattr(entry, "summary", "") or ""
        items.append(
            EvidenceItem(
                title=getattr(entry, "title", "Untitled article"),
                source="Google News",
                url=getattr(entry, "link", ""),
                snippet=summary[:260].replace("<b>", "").replace("</b>", ""),
                published_at=getattr(entry, "published", None),
            )
        )
    return items


def _build_summary(company_name: str, description: str | None, warnings: list[str]) -> str:
    base = description or f"{company_name} is under diligence review."
    if warnings:
        return f"{base} Some live data sources were unavailable, so the system filled missing fields from fallback public sources where possible."
    return base


def research_agent(query: str) -> ResearchOutput:
    warnings: list[str] = []
    symbol = query.upper().strip()
    company_name = query.title()
    search_hit: dict[str, Any] = {}

    try:
        search_hit = _search_company(query)
        symbol = search_hit.get("symbol") or symbol
        company_name = search_hit.get("longname") or search_hit.get("shortname") or company_name
    except Exception:
        warnings.append("Ticker lookup used a fallback because the primary search source was unavailable.")

    quote_summary = _fetch_quote_summary(symbol)
    if not quote_summary:
        warnings.append("Primary company profile source was unavailable, so fallback profile enrichment was used.")
    chart = _fetch_yahoo_chart(symbol)
    if not chart:
        warnings.append("Live market quote source was unavailable for the current request.")

    wiki_page = _fetch_wikipedia_page(company_name) or _fetch_wikipedia_page(query)
    wikidata = _fetch_wikidata_details(wiki_page["wikibase_item"]) if wiki_page and wiki_page.get("wikibase_item") else {}

    price = (quote_summary or {}).get("price") or {}
    asset_profile = (quote_summary or {}).get("assetProfile") or {}
    financial_data = (quote_summary or {}).get("financialData") or {}
    summary_detail = (quote_summary or {}).get("summaryDetail") or {}
    chart_meta = (chart or {}).get("meta") or {}

    current_price = _safe_float(chart_meta.get("regularMarketPrice")) or _safe_float(price.get("regularMarketPrice"))
    previous_close = _safe_float(chart_meta.get("previousClose")) or _safe_float(price.get("regularMarketPreviousClose"))
    change = round(current_price - previous_close, 2) if current_price is not None and previous_close not in (None, 0) else None
    change_percent = round((change / previous_close) * 100, 2) if change is not None and previous_close not in (None, 0) else None

    description = (
        asset_profile.get("longBusinessSummary")
        or (wiki_page or {}).get("extract")
    )
    industry = asset_profile.get("industry") or wikidata.get("industry")
    sector = asset_profile.get("sector") or search_hit.get("sectorDisp") or _infer_sector(industry, description) or "Unknown"
    exchange = price.get("exchangeName") or chart_meta.get("exchangeName") or search_hit.get("exchDisp") or wikidata.get("exchange")
    website = asset_profile.get("website") or wikidata.get("website") or (wiki_page or {}).get("url")
    country = asset_profile.get("country") or wikidata.get("country")
    market_cap = _safe_float(price.get("marketCap")) or _safe_float(summary_detail.get("marketCap"))
    currency = price.get("currency") or chart_meta.get("currency")

    evidence = _fetch_news(company_name, symbol)
    if not evidence:
        warnings.append("Recent public news discovery returned no recent articles for this request.")

    profile = CompanyProfile(
        company_name=company_name,
        ticker=symbol,
        exchange=exchange,
        sector=sector,
        industry=industry,
        website=website,
        country=country,
        current_price=current_price,
        market_cap=market_cap,
        currency=currency,
    )

    market_quote = MarketQuote(
        current_price=current_price,
        currency=currency,
        change=change,
        change_percent=change_percent,
        previous_close=previous_close,
        market_cap=market_cap,
        exchange=exchange,
        as_of=str(chart_meta.get("regularMarketTime") or "") or None,
    )

    raw_context = {
        "price": {k: _extract_fmt(v) for k, v in price.items()},
        "assetProfile": {k: _extract_fmt(v) for k, v in asset_profile.items()},
        "financialData": {k: _extract_fmt(v) for k, v in financial_data.items()},
        "summaryDetail": {k: _extract_fmt(v) for k, v in summary_detail.items()},
        "chartMeta": chart_meta,
        "searchHit": search_hit,
        "wikidata": wikidata,
    }

    return ResearchOutput(
        company_name=company_name,
        ticker=symbol,
        sector=sector,
        summary=_build_summary(company_name, description, warnings)[:1200],
        company_profile=profile,
        market_quote=market_quote,
        evidence=evidence,
        warnings=warnings,
        raw_context=raw_context,
    )
