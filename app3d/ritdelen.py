"""Rit delen (15.20): na het fietsen één zip met alles waar een mens of AI-model van kan leren hoe de rit verliep.

Erin: het logboek van de laatste dagen (app/logboek.py), een korte samenvatting, de opmerkingen van onderweg (toets O) en wat
de fietser zelf opschrijft. Vermogen en hartslag alleen als hij dat aanvinkt; dan gaan ook het FIT-bestand en de cijfers per
ronde mee. De zip komt in <bibliotheek>/controle, naast de controlerondes, en gaat naar de downloads van de browser.
"""

from __future__ import annotations

import json
import re
import time
from datetime import datetime
from pathlib import Path

from fastapi import APIRouter, HTTPException
from fastapi.responses import FileResponse
from pydantic import BaseModel

from app import config, logboek, opname
from app import server as gf

from . import controle

router = APIRouter(prefix="/api3d/delen")
# '18:03:12.123 scherm  18:03:12 rit: k_tour op 512 m (riding): 30 beelden/s (scherm 60), traagste 41 ms, 0 haperingen, ...'
_METING = re.compile(
    r" op (\d+) m \(\w+\): (\d+) beelden/s .*?traagste (\d+) ms, (\d+) haperingen.*?schaal ([\d.]+).*?trager gezet: (\[.*?\])"
)


class Delen(BaseModel):
    rid: str
    tekst: str = ""  # hoe het ging, in eigen woorden
    cijfers: bool = False  # vermogen en hartslag mee?
    run: str = ""  # nog een keer inpakken: dezelfde map, zodat de opmerkingen erin blijven


def _rit(rid: str) -> Path:
    """De map van een rit: in de bibliotheek, of nog op deze computer als de NAS weg is."""
    for d in (opname.hier() / gf.safe(rid), gf.rides_dir() / gf.safe(rid)):
        if (d / "summary.json").is_file():
            return d
    raise HTTPException(404, "Deze rit is niet gevonden")


def lees_logboek(teksten: dict[str, str], van: float, tot: float) -> dict:
    """Haalt uit de logboeken wat er tijdens de rit gebeurde: metingen per 15 seconden, sensoren en fouten."""
    metingen, sensoren, fouten = [], [], []
    for naam, tekst in sorted(teksten.items()):
        dag = re.fullmatch(r"logboek-(\d{4}-\d\d-\d\d)\.txt", naam)
        if not dag:
            continue
        for r in tekst.splitlines():
            try:
                t = datetime.strptime(f"{dag[1]} {r[:8]}", "%Y-%m-%d %H:%M:%S").timestamp()
            except ValueError:
                continue
            if not van - 60 <= t <= tot:
                continue
            soort, rest = r[13:20].strip(), r[21:]
            m = _METING.search(rest) if soort == "scherm" else None
            if m:
                metingen.append((int(m[1]), int(m[2]), int(m[3]), int(m[4]), float(m[5]), m[6]))
            elif soort == "sensor":
                sensoren.append(f"{r[:8]} {rest}")
            elif "FOUT" in rest or "Traceback" in rest:
                fouten.append(f"{r[:8]} {rest[:300]}")
    return dict(metingen=metingen, sensoren=sensoren, fouten=fouten)


def _verslag(s: dict, L: dict, tekst: str, cijfers: bool, versie: str) -> str:
    """De leesbare samenvatting, LEESMIJ.md."""
    M = L["metingen"]
    uit = [
        f"# Rit: {s.get('name')}\n",
        f"- Garagefiets {versie}, {time.strftime('%Y-%m-%d %H:%M', time.localtime(s['date']))}",
        f"- Route: {s.get('route')}, {s['distance'] / 1000:.1f} km in {s['seconds'] // 60:.0f} minuten",
        "- Vermogen en hartslag: " + ("in `ride.fit` en `rit.json`" if cijfers else "niet meegestuurd"),
    ]
    if tekst.strip():
        uit += ["\n## Hoe het ging, volgens de fietser\n", tekst.strip()[:4000]]
    uit.append("\n## Soepelheid\n")
    if M:
        fps = sorted(m[1] for m in M)
        uit += [
            f"- Beelden per seconde: mediaan {fps[len(fps) // 2]}, laagste {fps[0]} ({len(M)} metingen van 15 seconden)",
            f"- Haperingen: {sum(m[3] for m in M)}, traagste beeld {max(m[2] for m in M)} ms",
            f"- Laagste scherpte: {min(m[4] for m in M):.0%}, aan het eind trager gezet: {M[-1][5]}",
            "- Traagste plekken: "
            + ", ".join(f"km {m[0] / 1000:.2f} ({m[1]})" for m in sorted(M, key=lambda m: m[1])[:5]),
        ]
    else:
        uit.append("- Geen metingen gevonden in het logboek.")
    for kop, regels in (("Trainer en hartslagmeter", L["sensoren"]), ("Fouten", L["fouten"])):
        uit.append(f"\n## {kop}\n")
        uit += [f"- {r}" for r in regels[:40]] or ["- Niets bijzonders."]
    return "\n".join(uit) + "\n"


@router.post("")
def maak(b: Delen):
    """Maakt de zip van een rit. Geeft de naam, waarmee de browser hem ophaalt."""
    rit = _rit(b.rid)
    s = json.loads((rit / "summary.json").read_text("utf-8"))
    run = b.run or f"rit-{time.strftime('%Y%m%d-%H%M%S')}"
    if not re.fullmatch(r"rit-\d{8}-\d{6}", run):
        raise HTTPException(400, "ongeldige naam")
    d = controle._root() / run
    d.mkdir(exist_ok=True)
    teksten = dict(logboek.inhoud())
    for naam, t in teksten.items():
        (d / naam).write_text(t, "utf-8")
    for naam in ("ride.fit", "rit.json"):
        (d / naam).unlink(missing_ok=True)
    if b.cijfers:
        (d / "ride.fit").write_bytes((rit / "ride.fit").read_bytes())
        config.write_json(d / "rit.json", s)
    L = lees_logboek(teksten, s["date"], time.time())
    versie = (config.ROOT / "VERSION").read_text("utf-8").strip()
    kort = dict(soort="Garagefiets rit", versie=versie, route=s.get("route"), afstand_m=s["distance"], **L)
    r = controle.done(run, controle.Done(log=kort, text=_verslag(s, L, b.tekst, b.cijfers, versie)))
    controle.cleanup()
    return {k: r[k] for k in ("run", "mb")}


@router.get("/{run}.zip")
def haal(run: str):
    z = controle._dir(run).with_suffix(".zip")
    if not z.is_file():
        raise HTTPException(404, "zip niet gevonden")
    return FileResponse(z, media_type="application/zip", filename=f"garagefiets-{run}.zip")
