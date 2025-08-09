#!/usr/bin/env python3
"""
FastAPI backend exposing calculation endpoints for the Svelte frontend.

Security model:
- No IBKR credentials are ever accepted from the frontend.
- Backend talks to IBeam (localhost 5500) which the user authenticated to in-browser.
- CORS restricted to localhost dev ports by default.
"""

from typing import Optional, Any, Dict

import asyncio
import logging
import os

from fastapi import FastAPI, HTTPException
from fastapi.responses import ORJSONResponse
from fastapi.middleware.cors import CORSMiddleware
from pydantic import BaseModel

from portfolio_leverage.data_providers import IBeamDataProvider
from portfolio_leverage.calculators.leverage_calculator import LeverageCalculator, LeverageAnalysis


logger = logging.getLogger("backend_api")

app = FastAPI(title="Portfolio Leverage API", default_response_class=ORJSONResponse)


# CORS: allow local dev frontends only
allowed_origins = [
    "http://localhost:5173",
    "http://127.0.0.1:5173",
    "http://localhost:8080",
    "http://127.0.0.1:8080",
    "http://frontend",
]

app.add_middleware(
    CORSMiddleware,
    allow_origins=allowed_origins,
    allow_credentials=True,
    allow_methods=["GET"],
    allow_headers=["*"],
)


class LeverageResponse(BaseModel):
    leverage_ratio: float
    total_exposure: float
    net_liquidation: float
    positions: list
    risk_metrics: Dict[str, Any]


def get_provider() -> IBeamDataProvider:
    base_url = os.getenv("IBEAM_BASE_URL", "https://localhost:5500")
    timeout = int(os.getenv("IBEAM_TIMEOUT", "30"))
    provider = IBeamDataProvider(base_url=base_url, timeout=timeout)
    # Ensure IBKR Client Portal sees localhost host header (required by CP API)
    try:
        provider.session.headers.update({"Host": "localhost"})
    except Exception:
        pass
    return provider


@app.get("/api/health")
async def health() -> Dict[str, str]:
    return {"status": "ok"}


@app.get("/api/auth-status")
async def auth_status() -> Dict[str, Any]:
    provider = get_provider()
    try:
        # direct call to IBeam auth endpoint via provider session
        resp = provider.session.get(f"{provider.base_url}/v1/api/iserver/auth/status", timeout=provider.timeout)
        if resp.status_code != 200:
            raise HTTPException(status_code=502, detail="IBeam auth status unavailable")
        return resp.json()
    except Exception as exc:
        logger.exception("auth-status error")
        raise HTTPException(status_code=502, detail=str(exc))


@app.get("/api/leverage", response_model=LeverageResponse)
async def calc_leverage() -> LeverageResponse:
    provider = get_provider()
    calculator = LeverageCalculator(provider)

    # run calculation
    df, leverage_ratio = await calculator.calculate_leverage()
    if df is None or leverage_ratio is None:
        raise HTTPException(status_code=502, detail="Calculation failed (not authenticated or no data)")

    # collect account info again (net liq) via provider.get_account_info
    account_info = await provider.get_account_info()
    if not account_info:
        raise HTTPException(status_code=502, detail="Account info unavailable")

    total_exposure = float(df["E"].sum())
    risk_metrics = LeverageAnalysis.calculate_risk_metrics(df, leverage_ratio)

    # serialize minimal positions for the UI
    positions = []
    for _, row in df.iterrows():
        positions.append({
            "symbol": row.get("symbol"),
            "secType": row.get("secType"),
            "quantity": float(row.get("quantity", 0)),
            "price": float(row.get("S", 0)),
            "delta": float(row.get("delta", 0)),
            "exposure": float(row.get("E", 0)),
            "pct": float((row.get("E", 0) / total_exposure) * 100) if total_exposure else 0.0,
        })

    return LeverageResponse(
        leverage_ratio=float(leverage_ratio),
        total_exposure=total_exposure,
        net_liquidation=float(account_info.net_liquidation),
        positions=positions,
        risk_metrics=risk_metrics,
    )


if __name__ == "__main__":
    import uvicorn
    uvicorn.run("backend_api:app", host="127.0.0.1", port=8000, reload=True)


