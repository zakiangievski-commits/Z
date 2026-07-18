# FastAPI server for CardVault — adds a /value endpoint that aggregates market prices using eBay

from typing import List, Optional
import os
import asyncio

from fastapi import FastAPI, HTTPException
from pydantic import BaseModel
from fastapi.middleware.cors import CORSMiddleware

from . import ebay as ebay_module

app = FastAPI(title="CardVault Server (pricing prototype)")

app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)


class ValueRequest(BaseModel):
    name: str
    year: Optional[int] = None
    set_name: Optional[str] = None
    card_number: Optional[str] = None
    grade: Optional[float] = None
    # images can be base64 strings or URLs (optional for enrichment)
    images: Optional[List[str]] = None


class ValueResponse(BaseModel):
    suggested_price: Optional[float]
    currency: str
    median_sold: Optional[float]
    mean_listed: Optional[float]
    top_sale: Optional[float]
    samples: int
    sources: list
    confidence: float


@app.post("/value", response_model=ValueResponse)
async def get_value(req: ValueRequest):
    """Estimate market value for a card using eBay Browse API. Falls back to mocked data if keys are missing."""
    # Build query variants
    queries = []
    if req.name:
        queries.append(req.name)
    if req.name and req.year:
        queries.append(f"{req.name} {req.year}")
    if req.name and req.set_name:
        queries.append(f"{req.name} {req.set_name}")
    if req.name and req.card_number:
        queries.append(f"{req.name} #{req.card_number}")
    if req.name and req.grade is not None:
        queries.append(f"{req.name} PSA {int(req.grade)}")

    # dedupe and limit
    queries = list(dict.fromkeys([q for q in queries if q]))[:6]

    client_id = os.getenv("EBAY_CLIENT_ID")
    client_secret = os.getenv("EBAY_CLIENT_SECRET")

    try:
        result = await ebay_module.aggregate_queries(queries, client_id, client_secret)
    except Exception as e:
        # If the eBay integration fails, return a mocked response rather than a 500 so the app can still function.
        result = await ebay_module.aggregate_queries([], None, None)

    resp = {
        "suggested_price": result.get("suggested_price"),
        "currency": result.get("currency", os.getenv("DEFAULT_CURRENCY", "USD")),
        "median_sold": result.get("median_sold"),
        "mean_listed": result.get("mean_listed"),
        "top_sale": result.get("top_sale"),
        "samples": int(result.get("samples") or 0),
        "sources": result.get("sources", []),
        "confidence": float(result.get("confidence") or 0.0),
    }
    return resp


@app.get("/health")
async def health():
    return {"status": "ok"}
