"""Strava: koppelen (OAuth) en een FIT-bestand uploaden.

Maak eenmalig een eigen API-app op strava.com/settings/api:
  Authorization Callback Domain = 127.0.0.1
Vul Client ID en Client Secret in bij Instellingen en klik 'Koppel Strava'.
Let op: Strava's API kan geen foto's uploaden; screenshots voeg je zelf toe.
"""

from __future__ import annotations

import json
import time
from pathlib import Path

import httpx

from . import config

AUTH = "https://www.strava.com/oauth/authorize"
TOKEN = "https://www.strava.com/oauth/token"
API = "https://www.strava.com/api/v3"


def _token_file() -> Path:
    return config.library() / "strava_tokens.json"


def connected() -> bool:
    return _token_file().exists()


def login_url(redirect: str) -> str:
    cid = config.shared()["strava"]["client_id"]
    return (
        f"{AUTH}?client_id={cid}&response_type=code&redirect_uri={redirect}"
        f"&approval_prompt=auto&scope=activity:write,read"
    )


def exchange(code: str):
    s = config.shared()["strava"]
    r = httpx.post(
        TOKEN,
        data={
            "client_id": s["client_id"],
            "client_secret": s["client_secret"],
            "code": code,
            "grant_type": "authorization_code",
        },
        timeout=30,
    )
    r.raise_for_status()
    config.write_json(_token_file(), r.json())


def _access() -> str:
    """Geldig toegangsbewijs voor Strava. Verloopt het binnen twee minuten, dan wordt het eerst vernieuwd en bewaard."""
    tok = json.loads(_token_file().read_text("utf-8"))
    if tok.get("expires_at", 0) < time.time() + 120:
        s = config.shared()["strava"]
        r = httpx.post(
            TOKEN,
            data={
                "client_id": s["client_id"],
                "client_secret": s["client_secret"],
                "grant_type": "refresh_token",
                "refresh_token": tok["refresh_token"],
            },
            timeout=30,
        )
        r.raise_for_status()
        tok.update(r.json())
        config.write_json(_token_file(), tok)
    return tok["access_token"]


def upload(fit: Path, name: str, description: str = "") -> dict:
    """Zet een FIT-bestand op Strava. `external_id` is de naam van de ritmap, zodat terug te vinden is bij welke rit de
    upload hoort."""
    h = {"Authorization": f"Bearer {_access()}"}
    with fit.open("rb") as f:
        r = httpx.post(
            f"{API}/uploads",
            headers=h,
            timeout=60,
            data={"data_type": "fit", "name": name, "description": description, "external_id": fit.parent.name},
            files={"file": (fit.name, f, "application/octet-stream")},
        )
    r.raise_for_status()
    up = r.json()
    for _ in range(15):  # Strava verwerkt het bestand asynchroon
        if up.get("activity_id") or up.get("error"):
            break
        time.sleep(2)
        up = httpx.get(f"{API}/uploads/{up['id']}", headers=h, timeout=30).json()
    if up.get("error"):
        raise RuntimeError(up["error"])
    return {
        "activity_id": up.get("activity_id"),
        "url": f"https://www.strava.com/activities/{up['activity_id']}" if up.get("activity_id") else None,
    }


def get_segment(seg: str) -> dict:
    """Segment-id of -link -> naam en polyline."""
    import re

    m = re.search(r"(\d{3,})", seg)
    if not m:
        raise ValueError("Geen segment-id gevonden")
    r = httpx.get(f"{API}/segments/{m[1]}", headers={"Authorization": f"Bearer {_access()}"}, timeout=30)
    r.raise_for_status()
    js = r.json()
    return {
        "name": js.get("name", f"Segment {m[1]}"),
        "polyline": js["map"]["polyline"],
        "distance": js.get("distance"),
        "grade": js.get("average_grade"),
    }
