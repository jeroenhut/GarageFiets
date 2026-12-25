"""Voortgang van alle bouwen bij elkaar (15.8.2), voor de balk bovenin het scherm (web3d/bouwbalk.js)."""

from __future__ import annotations

import time

from fastapi import APIRouter

from app import config
from app import server as gf

from . import builder, pipeline, rondes

router = APIRouter(prefix="/api3d")


@router.get("/bouw")
def bouw():
    """Wat er nu gebouwd wordt, wat wacht, en wat net klaar is of mislukte. De volgorde is die van de bouwer (builder.py)."""
    nu, uit = time.time(), []
    for r in rondes.RONDES:  # een nieuwe ronde: eerst zoekt de app de route
        w = rondes.WERK.get(r["id"], {})
        if w.get("stand") in ("wacht", "bezig"):
            wacht = w["stand"] == "wacht"
            uit.append(
                dict(
                    slug=rondes.slug_van(r["id"]),
                    naam=r["naam"],
                    stand="wacht" if wacht else "route",
                    stap=w.get("tekst", ""),
                    pct=0,
                )
            )
        elif w.get("stand") == "fout":
            uit.append(
                dict(
                    slug=rondes.slug_van(r["id"]), naam=r["naam"], stand="fout", stap="", pct=0, fout=w.get("tekst", "")
                )
            )
    for d in sorted(pipeline.worlds_dir().iterdir()):
        s = pipeline.status(d.name)
        staat, stil = s.get("state"), max(0.0, nu - s.get("updated", 0))
        if staat not in ("queued", "building", "error", "done"):
            continue
        if (staat == "error" and stil > 86400) or (staat == "done" and nu - (s.get("built") or 0) > 600):
            continue
        uit.append(
            dict(
                slug=d.name,
                naam=gf.read_meta(d.name).get("name") or d.name,
                stand={"queued": "wacht", "building": "bouwt", "error": "fout", "done": "klaar"}[staat],
                stap=s.get("stage") or "",
                pct=s.get("pct") or 0,
                duur=round(nu - s["begonnen"]) if staat == "building" and s.get("begonnen") else None,
                stil=round(stil),
                hapert=staat == "building" and stil > builder.STALE,
                fout=s.get("error") if staat == "error" else None,
                host=s.get("host"),
            )
        )
    volgorde = {"bouwt": 0, "route": 1, "wacht": 2, "fout": 3, "klaar": 4}
    return dict(
        bouwt_hier=bool(config.local().get("render_here")), werk=sorted(uit, key=lambda q: volgorde[q["stand"]])
    )
