# eBay integration helper for CardVault server
# Provides token exchange and simple search/aggregation using eBay Browse API

import os
import base64
import statistics
from typing import List, Dict, Any, Optional
from urllib.parse import quote

import httpx

EBAY_ENV = os.getenv("EBAY_ENV", "PRODUCTION").upper()
IDENTITY_HOST = "https://api.sandbox.ebay.com" if EBAY_ENV == "SANDBOX" else "https://api.ebay.com"
BROWSE_HOST = "https://api.sandbox.ebay.com" if EBAY_ENV == "SANDBOX" else "https://api.ebay.com"

async def get_app_token(client_id: str, client_secret: str) -> str:
    """Exchange client credentials for an App OAuth token (client_credentials flow)."""
    url = f"{IDENTITY_HOST}/identity/v1/oauth2/token"
    auth = base64.b64encode(f"{client_id}:{client_secret}".encode()).decode()
    headers = {
        "Content-Type": "application/x-www-form-urlencoded",
        "Authorization": f"Basic {auth}",
    }
    data = {
        "grant_type": "client_credentials",
        # use the generic scope for browse API access; you may need to adjust scopes for other endpoints
        "scope": "https://api.ebay.com/oauth/api_scope",
    }
    async with httpx.AsyncClient(timeout=30.0) as client:
        r = await client.post(url, data=data, headers=headers)
        r.raise_for_status()
        j = r.json()
        return j.get("access_token")


async def search_items(query: str, token: str, limit: int = 50) -> List[Dict[str, Any]]:
    """Search eBay Browse API for item summaries matching the query."""
    q = quote(query)
    url = f"{BROWSE_HOST}/buy/browse/v1/item_summary/search?q={q}&limit={limit}"
    headers = {"Authorization": f"Bearer {token}", "Content-Type": "application/json"}
    async with httpx.AsyncClient(timeout=30.0) as client:
        r = await client.get(url, headers=headers)
        r.raise_for_status()
        j = r.json()
        items = j.get("itemSummaries") or j.get("itemSummaries", [])
        results = []
        for it in items:
            price = None
            currency = None
            try:
                pr = it.get("price") or {}
                price = float(pr.get("value")) if pr.get("value") is not None else None
                currency = pr.get("currency")
            except Exception:
                price = None
            results.append({
                "title": it.get("title"),
                "price": price,
                "currency": currency,
                "itemUrl": it.get("itemWebUrl"),
                "condition": it.get("condition"),
                "listingType": it.get("listingMarketplace"),
            })
        return results


def aggregate_results_from_items(items: List[Dict[str, Any]], market: str = "ebay") -> Dict[str, Any]:
    """Compute basic aggregates (median, mean, max, count) from a list of item dicts."""
    prices = [it["price"] for it in items if it.get("price") is not None]
    if not prices:
        return {
            "market": market,
            "sample_count": 0,
            "median": None,
            "mean": None,
            "top_sale": None,
            "examples": [],
        }
    median = statistics.median(prices)
    mean = statistics.mean(prices)
    top = max(prices)
    examples = sorted([{"price": p, "url": it.get("itemUrl"), "title": it.get("title")} for it in items if it.get("price") is not None], key=lambda x: x["price"], reverse=True)[:5]
    return {
        "market": market,
        "sample_count": len(prices),
        "median": median,
        "mean": mean,
        "top_sale": top,
        "examples": examples,
    }


async def aggregate_queries(queries: List[str], client_id: Optional[str], client_secret: Optional[str]) -> Dict[str, Any]:
    """Run multiple queries and aggregate combined results.

    If client_id/secret are missing, return mocked deterministic data for UI testing.
    """
    if not client_id or not client_secret:
        # mocked deterministic fallback
        mocked = {
            "suggested_price": 249.0,
            "currency": os.getenv("DEFAULT_CURRENCY", "USD"),
            "median_sold": 245.0,
            "mean_listed": 279.5,
            "top_sale": 340.0,
            "samples": 27,
            "sources": [
                {"market": "ebay", "type": "sold", "price": 245.0, "url": "https://www.ebay.com/example-sold"},
                {"market": "ebay", "type": "listed", "price": 279.5, "url": "https://www.ebay.com/example-listing"},
            ],
            "confidence": 0.78,
        }
        return mocked

    token = await get_app_token(client_id, client_secret)
    combined_items: List[Dict[str, Any]] = []
    async with httpx.AsyncClient(timeout=30.0) as client:
        # Use the token to search for each query
        for q in queries:
            try:
                items = await search_items(q, token, limit=20)
                combined_items.extend(items)
            except Exception:
                # continue on errors for individual queries
                continue

    agg = aggregate_results_from_items(combined_items, market="ebay")
    suggested_price = agg["median"] if agg["median"] is not None else None
    samples = agg["sample_count"]
    result = {
        "suggested_price": suggested_price,
        "currency": os.getenv("DEFAULT_CURRENCY", "USD"),
        "median_sold": agg.get("median"),
        "mean_listed": agg.get("mean"),
        "top_sale": agg.get("top_sale"),
        "samples": samples,
        "sources": agg.get("examples", []),
        "confidence": min(0.99, 0.3 + min(1.0, samples / 50.0)),
    }
    return result
