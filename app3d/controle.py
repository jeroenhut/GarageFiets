"""Controleronde: map met screenshots en logboek van een automatische ronde langs een route.

De browser (web3d/controle.js) rijdt de route in de demo af, stopt op relevante plekken en stuurt per plek
screenshots. Deze module bewaart ze in <bibliotheek>/controle/<route>-<datum-tijd>/ en pakt de map aan het eind
in als zip, zodat de gebruiker één bestand kan doorsturen ter beoordeling (door een mens of een AI-model).
Er gaan geen persoonlijke gegevens in: geen instellingen, tokens of ritten.
"""

from __future__ import annotations

import base64
import json
import os
import re
import shutil
import subprocess
import sys
import time
from pathlib import Path

from fastapi import APIRouter, HTTPException
from pydantic import BaseModel

from app import config

router = APIRouter(prefix="/api3d/controle")


def _root() -> Path:
    p = config.library() / "controle"
    p.mkdir(parents=True, exist_ok=True)
    return p


def _dir(run: str) -> Path:
    if not re.fullmatch(r"[a-z0-9-]{1,80}", run):
        raise HTTPException(400, "ongeldige naam")
    d = _root() / run
    if not d.is_dir():
        raise HTTPException(404, "controleronde niet gevonden")
    return d


class Start(BaseModel):
    slug: str


class Shot(BaseModel):
    name: str  # bijvoorbeeld 03-vooruit.jpg
    data: str  # data:image/jpeg;base64,...


class Done(BaseModel):
    log: dict  # komt als logboek.json in de map
    text: str  # leesbare samenvatting, komt als LEESMIJ.md in de map


@router.post("/start")
def start(b: Start):
    slug = re.sub(r"[^a-z0-9-]+", "-", b.slug.lower()).strip("-")[:40] or "route"
    cleanup()
    run = f"{slug}-{time.strftime('%Y%m%d-%H%M%S')}"
    (_root() / run).mkdir()
    return {"run": run}


@router.post("/{run}/shot")
def shot(run: str, b: Shot):
    if not re.fullmatch(r"[a-z0-9-]{1,60}\.jpg", b.name):
        raise HTTPException(400, "ongeldige bestandsnaam")
    raw = base64.b64decode(b.data.split(",", 1)[-1])
    (_dir(run) / b.name).write_bytes(raw)
    return {"ok": True, "bytes": len(raw)}


@router.post("/{run}/done")
def done(run: str, b: Done):
    d = _dir(run)
    (d / "logboek.json").write_text(json.dumps(b.log, ensure_ascii=False, indent=1), "utf-8")
    (d / "LEESMIJ.md").write_text(b.text, "utf-8")
    zip_path = shutil.make_archive(str(d), "zip", root_dir=d.parent, base_dir=d.name)
    return {"folder": str(d), "zip": zip_path, "mb": round(Path(zip_path).stat().st_size / 1e6, 1)}


@router.post("/{run}/open")
def open_folder(run: str):
    """Opent de map met de zip in Verkenner (alleen op de computer waar Garagefiets draait)."""
    d = _dir(run)
    z = d.with_suffix(".zip")
    try:
        if sys.platform == "win32":
            subprocess.Popen(["explorer", "/select,", str(z if z.exists() else d)])
        elif sys.platform == "darwin":
            subprocess.Popen(["open", "-R", str(z if z.exists() else d)])
        else:
            subprocess.Popen(["xdg-open", str(d.parent)])
    except OSError as e:
        raise HTTPException(500, f"kan de map niet openen: {e}") from e
    return {"ok": True, "folder": str(d)}


def cleanup(keep: int = 10) -> None:
    """Houd alleen de laatste rondes (mappen en zips), zodat de bibliotheek niet volloopt."""
    items = sorted((p for p in _root().iterdir() if p.is_dir()), key=os.path.getmtime, reverse=True)
    for p in items[keep:]:
        shutil.rmtree(p, ignore_errors=True)
        p.with_suffix(".zip").unlink(missing_ok=True)
