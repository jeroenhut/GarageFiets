"""Controleronde: map met screenshots en logboek van een automatische ronde langs een route.

De browser (web3d/controle.js) rijdt de route in de demo af, stopt op relevante plekken en stuurt per plek
screenshots. Deze module bewaart ze in <bibliotheek>/controle/<route>-<datum-tijd>/ en pakt de map aan het eind
in als zip, zodat de gebruiker één bestand kan doorsturen ter beoordeling (door een mens of een AI-model).
Er gaan geen persoonlijke gegevens in: geen instellingen, tokens of ritten.

Onderweg op O drukken bewaart een opmerking (beeld, plek, metingen) in <bibliotheek>/controle/opmerkingen/. Die gaan mee in
de eerstvolgende zip, van een controleronde of van de knop Opmerkingen, en daarna is de lijst weer leeg.
"""

from __future__ import annotations

import base64
import hashlib
import json
import os
import re
import shutil
import subprocess
import sys
import time
from pathlib import Path

from fastapi import APIRouter, HTTPException
from fastapi.responses import FileResponse
from pydantic import BaseModel

from app import config

router = APIRouter(prefix="/api3d/controle")


gehoord = -1e9  # wanneer kwam het laatste beeld binnen (testronde.meet)


def _root() -> Path:
    p = config.library() / "controle"
    p.mkdir(parents=True, exist_ok=True)
    return p


def veilig(run: str) -> str:
    """De naam van een ronde, als dat echt een naam is en geen pad."""
    if not re.fullmatch(r"[a-z0-9-]{1,80}", str(run)):
        raise HTTPException(400, "ongeldige naam")
    return run


def _dir(run: str) -> Path:
    d = _root() / veilig(run)
    if not d.is_dir():
        raise HTTPException(404, "controleronde niet gevonden")
    return d


class Start(BaseModel):
    slug: str
    systeem: dict = {}  # videokaart, profiel en beeld: we vergelijken alleen met dezelfde computer
    testronde: dict | None = None  # {ronde, slug, poging} als er niemand bij zit (testronde.py)


class Shot(BaseModel):
    name: str  # bijvoorbeeld 03-vooruit.jpg
    data: str  # data:image/jpeg;base64,...


class Done(BaseModel):
    log: dict  # komt als logboek.json in de map
    text: str  # leesbare samenvatting, komt als LEESMIJ.md in de map


class Opmerking(BaseModel):
    data: str  # data:image/jpeg;base64,...
    meta: dict


class Oordeel(BaseModel):
    soort: list[str] = []
    tekst: str = ""


# ------------------------------------------------------------------ opmerkingen onderweg


def _open() -> Path:
    p = _root() / "opmerkingen"
    p.mkdir(exist_ok=True)
    return p


def _opmerking(oid: str) -> Path:
    if not re.fullmatch(r"[0-9]{8}-[0-9]{6}-[0-9]{1,3}", oid):
        raise HTTPException(400, "ongeldige naam")
    p = _open() / f"{oid}.json"
    if not p.is_file():
        raise HTTPException(404, "opmerking niet gevonden")
    return p


@router.post("/opmerking")
def opmerking(b: Opmerking):
    d, t = _open(), time.strftime("%Y%m%d-%H%M%S")
    nr = next(i for i in range(1000) if not (d / f"{t}-{i}.json").exists())
    (d / f"{t}-{nr}.jpg").write_bytes(base64.b64decode(b.data.split(",", 1)[-1]))
    q = dict(id=f"{t}-{nr}", tijd=time.strftime("%Y-%m-%d %H:%M"), soort=[], tekst="", meta=b.meta)
    (d / f"{t}-{nr}.json").write_text(json.dumps(q, ensure_ascii=False, indent=1), "utf-8")
    return {"id": q["id"], "aantal": len(list(d.glob("*.json")))}


@router.get("/opmerkingen")
def opmerkingen():
    return [json.loads(p.read_text("utf-8")) for p in sorted(_open().glob("*.json"))]


@router.get("/opmerkingen/{oid}.jpg")
def opmerking_beeld(oid: str):
    return FileResponse(_opmerking(oid).with_suffix(".jpg"), media_type="image/jpeg")


@router.post("/opmerkingen/zip")
def opmerkingen_zip():
    """Alleen de opmerkingen van onderweg in een zip, zonder controleronde."""
    rij = opmerkingen()
    if not rij:
        raise HTTPException(409, "er zijn geen opmerkingen")
    run = f"opmerkingen-{time.strftime('%Y%m%d-%H%M%S')}"
    (_root() / run).mkdir(exist_ok=True)
    return done(run, Done(log=dict(soort="Garagefiets opmerkingen"), text="# Opmerkingen onderweg\n"))


@router.post("/opmerkingen/{oid}")
def opmerking_wijzig(oid: str, b: Oordeel):
    p = _opmerking(oid)
    q = json.loads(p.read_text("utf-8")) | dict(soort=b.soort[:9], tekst=b.tekst[:2000])
    p.write_text(json.dumps(q, ensure_ascii=False, indent=1), "utf-8")
    return {"ok": True}


@router.delete("/opmerkingen/{oid}")
def opmerking_weg(oid: str):
    p = _opmerking(oid)
    p.with_suffix(".jpg").unlink(missing_ok=True)
    p.unlink()
    return {"ok": True}


def _meenemen(d: Path, hoort=lambda q: True) -> str:
    """Open opmerkingen in deze map zetten. Geeft de tekst voor LEESMIJ.md. `hoort` kiest welke; de rest blijft openstaan."""
    for q in opmerkingen():
        if hoort(q):
            (d / "opmerkingen").mkdir(exist_ok=True)
            for soort in (".jpg", ".json"):
                p = _open() / f"{q['id']}{soort}"
                if p.is_file():
                    shutil.move(str(p), str(d / "opmerkingen" / p.name))
    return opmerkingen_tekst(d)


def opmerkingen_tekst(d: Path) -> str:
    """De opmerkingen die al in deze map staan, voor LEESMIJ.md."""
    alles = [json.loads(p.read_text("utf-8")) for p in sorted((d / "opmerkingen").glob("*.json"))]
    if not alles:
        return ""
    regels = [
        f"- `opmerkingen/{q['id']}.jpg`, {q['meta'].get('slug')} km {q['meta'].get('km')}: "
        + "; ".join(x for x in [*q["soort"], q["tekst"]] if x)
        for q in alles
    ]
    return "\n## Opmerkingen van onderweg\n\n" + "\n".join(regels) + "\n"


# ------------------------------------------------------------------ controleronde


def bestandsnaam(slug: str) -> str:
    """Naam voor de bestanden van een route: kort, en voor elke route anders. Past de route er niet helemaal in, dan komt er een
    code achter; anders krijgen twee lange namen met hetzelfde begin hetzelfde bestand."""
    kort = re.sub(r"[^a-z0-9-]+", "-", slug.lower()).strip("-")[:40] or "route"
    if kort == slug:
        return kort
    return f"{kort[:33].strip('-')}-{hashlib.sha1(slug.encode()).hexdigest()[:6]}"


def _vorige(slug: str, systeem: dict | None = None) -> dict:
    """Meetwaarden van de vorige ronde over deze route, om mee te vergelijken: {versie, punten: [[km, fps, p95]]}. Met
    `systeem` alleen van een computer met dezelfde videokaart, hetzelfde profiel en hetzelfde beeld."""
    naam = bestandsnaam(slug)
    los = [d / "logboek.json" for d in _root().glob(f"{naam}-2*") if (d / "logboek.json").is_file()]
    for p in sorted([*los, *_root().glob(f"testronde-*/logboeken/{naam}.json")], key=os.path.getmtime, reverse=True):
        try:
            q = json.loads(p.read_text("utf-8"))
            if (q.get("route") or {}).get("slug", slug) != slug:  # 'domaso' is niet 'domaso-2'
                continue
            toen = q.get("systeem") or {}
            if any(toen.get(k) != v for k, v in (systeem or {}).items() if k in GELIJK):
                continue
            punten = [[p["km"], p["beeld"]["fps"], p["beeld"]["ms_p95"]] for p in q["punten"]]
        except (OSError, ValueError, KeyError, TypeError):
            continue
        if punten:
            return dict(versie=q.get("versie"), punten=punten)
    return {}


GELIJK = ("renderer", "beeld", "gpu", "profiel")  # hierin moet een vorige meting overeenkomen
MERK = "ronde.json"  # staat in de map van een automatische ronde: bij welke testronde, wereld en poging hoort dit


def nieuwe_map(naam: str) -> Path:
    """Een map die er nog niet was, ook als twee computers in dezelfde seconde beginnen."""
    for i in range(100):
        d = _root() / f"{naam}-{time.strftime('%Y%m%d-%H%M%S')}{f'-{i + 1}' if i else ''}"
        try:
            d.mkdir()
            return d
        except FileExistsError:
            continue
    raise HTTPException(500, "kan geen map maken voor deze ronde")


@router.post("/start")
def start(b: Start):
    cleanup()
    d = nieuwe_map(bestandsnaam(b.slug))
    if b.testronde:
        (d / MERK).write_text(json.dumps({k: b.testronde.get(k) for k in ("ronde", "slug", "poging")}), "utf-8")
    return {"run": d.name, "vorige": _vorige(b.slug, b.systeem)}


def merk(d: Path) -> dict | None:
    """Bij welke testronde hoort deze map? None bij een gewone Controleronde."""
    try:
        return json.loads((d / MERK).read_text("utf-8"))
    except (OSError, ValueError):
        return None


@router.post("/{run}/shot")
def shot(run: str, b: Shot):
    global gehoord
    gehoord = time.monotonic()
    if not re.fullmatch(r"[a-z0-9-]{1,60}\.jpg", b.name):
        raise HTTPException(400, "ongeldige bestandsnaam")
    raw = base64.b64decode(b.data.split(",", 1)[-1])
    (_dir(run) / b.name).write_bytes(raw)
    return {"ok": True, "bytes": len(raw)}


@router.post("/{run}/done")
def done(run: str, b: Done):
    d = _dir(run)
    (d / "logboek.json").write_text(json.dumps(b.log, ensure_ascii=False, indent=1), "utf-8")
    # Opmerkingen van onderweg kunnen over elke rit gaan. Ze gaan alleen mee als er iemand bij zit die de zip zelf maakt.
    prive = (d / MERK).is_file()
    (d / "LEESMIJ.md").write_text(b.text + ("" if prive else _meenemen(d)), "utf-8")
    zip_path = shutil.make_archive(str(d), "zip", root_dir=d.parent, base_dir=d.name)
    return {"run": run, "folder": str(d), "zip": zip_path, "mb": round(Path(zip_path).stat().st_size / 1e6, 1)}


@router.post("/{run}/open")
def open_folder(run: str):
    """Opent de map met de zip in Verkenner (alleen op de computer waar Garagefiets draait)."""
    d = _dir(run)
    z = d.with_suffix(".zip")
    toon_map(z if z.exists() else d)
    return {"ok": True, "folder": str(d)}


def toon_map(p: Path):
    """Opent Verkenner met dit bestand of deze map aangewezen."""
    try:
        if sys.platform == "win32":
            subprocess.Popen(["explorer", "/select,", str(p)])
        elif sys.platform == "darwin":
            subprocess.Popen(["open", "-R", str(p)])
        else:
            subprocess.Popen(["xdg-open", str(p.parent)])
    except OSError as e:
        raise HTTPException(500, f"kan de map niet openen: {e}") from e


def cleanup(keep: int = 10) -> None:
    """Houd alleen de laatste rondes (mappen en zips), zodat de bibliotheek niet volloopt."""
    items = sorted(
        (
            p
            for p in _root().iterdir()
            if p.is_dir() and p.name != "opmerkingen" and not p.name.startswith("testronde-")
        ),
        key=os.path.getmtime,
        reverse=True,
    )
    for p in items[keep:]:
        shutil.rmtree(p, ignore_errors=True)
        p.with_suffix(".zip").unlink(missing_ok=True)
