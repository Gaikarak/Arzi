"""Sahayak Line: start a Samvaad voice call without giving the browser the key.

The web SDK makes one request that needs the key: a GET for a short-lived, single-use call address. This route
makes it on the server, for our own agent only. After that the browser talks to Samvaad directly.
"""
from __future__ import annotations

import time
from collections import deque

import httpx
from fastapi import APIRouter, HTTPException, Request

from app import limits
from app.config import Settings

UPSTREAM = "https://apps.sarvam.ai/api/app-runtime"
MAX_CALLS, WINDOW = 10, 600  # calls cost credits: at most 10 started in 10 minutes, for everyone together

router = APIRouter()
S = Settings()
transport: httpx.AsyncBaseTransport | None = None  # tests put a fake Samvaad here
recent: deque[float] = deque()


def ready() -> bool:
    return all((S.samvaad_key, S.samvaad_org, S.samvaad_workspace, S.samvaad_app))


@router.get("/api/line-config")
def line_config() -> dict:
    """The IDs the SDK needs. Never the key."""
    if not ready():
        return {"ready": False}
    return {"ready": True, "org_id": S.samvaad_org, "workspace_id": S.samvaad_workspace, "app_id": S.samvaad_app}


@router.get("/api/sarvam/orgs/{org}/workspaces/{workspace}/apps/{agent}/url")
async def call_address(request: Request, org: str, workspace: str, agent: str) -> dict:
    if not ready():
        raise HTTPException(503, "The Sahayak Line is not set up: add the SAMVAAD values to .env.")
    if (org, workspace, agent) != (S.samvaad_org, S.samvaad_workspace, S.samvaad_app):
        raise HTTPException(404)
    limits.spend(request, S, 0)
    now = time.monotonic()
    while recent and now - recent[0] > WINDOW:
        recent.popleft()
    if len(recent) >= MAX_CALLS or not (day := limits.take("call", S.calls_per_day)):
        raise HTTPException(429, "Too many calls right now. Please try again later.")
    recent.append(now)
    url = f"{UPSTREAM}/orgs/{S.samvaad_org}/workspaces/{S.samvaad_workspace}/apps/{S.samvaad_app}/url"
    try:
        async with httpx.AsyncClient(transport=transport, timeout=15) as client:
            r = await client.get(url, params={"interaction_type": "call"}, headers={"X-API-Key": S.samvaad_key})
        data = r.json() if r.status_code == 200 else {}
        return {"url": data["url"], "reference_id": data["reference_id"]}
    except (httpx.HTTPError, ValueError, KeyError, TypeError):
        limits.give_back("call", day)   # a call that never started costs nothing, so the next person still gets it
        if now in recent:
            recent.remove(now)
        raise HTTPException(502, "Samvaad could not start the call.") from None
