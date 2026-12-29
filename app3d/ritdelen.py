"""Rit delen (15.20): na het fietsen één zip met alles waar een mens of AI-model van kan leren hoe de rit verliep.

Erin, en alleen van deze ene rit: het logboek (met de vijf minuten ervoor, voor het laden, maar nooit tot in een andere rit), een
korte samenvatting, de opmerkingen van onderweg (toets O, herkend aan het ritnummer) en wat de fietser zelf opschrijft. Vermogen en hartslag alleen als hij dat aanvinkt; dan gaan
ook het FIT-bestand en de cijfers per ronde mee. Alle tekst gaat door `logboek.schoon`: geen sleutels, e-mail of gebruikersnaam.
De zip staat op deze computer (data/delen), niet op de NAS: die kan net weg zijn. Hij gaat naar de downloads van de browser.
"""

from __future__ import annotations

import json
import re
import secrets
import shutil
import time
from pathlib import Path

from fastapi import APIRouter, HTTPException
from fastapi.responses import FileResponse
from pydantic import BaseModel

from app import config, logboek, opname
from app import server as gf

from . import controle

router = APIRouter(prefix="/api3d/delen")
VOORAF, NA, BEWAAR = 300, 60, 5  # s logboek voor en na de rit; aantal zips dat blijft staan
# '2026-12-29 18:03:12.123 scherm  18:03:12 rit: k_tour op 512 m (riding): 30 beelden/s (scherm 60), traagste 41 ms, ...'
_METING = re.compile(
    r" rit: (\S+) op (\d+) m \(\w+\): (\d+) beelden/s .*?traagste (\d+) ms, (\d+) haperingen.*?schaal ([\d.]+)"
    r".*?trager gezet: (\[.*?\])"
)


class Delen(BaseModel):
    rid: str
    tekst: str = ""  # hoe het ging, in eigen woorden
    cijfers: bool = False  # vermogen en hartslag mee?
    run: str = ""  # nog een keer inpakken: dezelfde map, zodat de opmerkingen erin blijven


def _rit(rid: str) -> tuple[dict, bytes]:
    """Samenvatting en FIT-bestand. Eerst op deze computer kijken, pas daarna op de NAS: die kan weg zijn. Een rit kan net
    onder je handen verhuizen, vandaar dat beide plekken elkaar opvangen."""
    naam = gf.safe(rid)
    for plek in (opname.hier, gf.rides_dir):
        try:
            d = plek() / naam
            return json.loads((d / "summary.json").read_text("utf-8")), (d / "ride.fit").read_bytes()
        except config.GeenBibliotheek:
            raise
        except (OSError, ValueError):
            continue
    raise HTTPException(404, "Deze rit is niet gevonden")


def _map(run: str) -> Path:
    if not re.fullmatch(r"rit-\d{8}-\d{6}-[0-9a-f]{8}", run):
        raise HTTPException(400, "ongeldige naam")
    return config.DATA / "delen" / run


def _stempel(t: float) -> str:
    return time.strftime("%Y-%m-%d %H:%M:%S", time.localtime(t))


def knip(tekst: str, rid: str, van: float, tot: float) -> str:
    """Alles vanaf het einde van de vorige rit tot het begin van de volgende. De ritlus zet daar 'begin' en 'einde' met het
    ritnummer neer (app/server.py). Metingen van buiten deze rit gaan er sowieso uit."""
    uit = []
    begin, einde = _stempel(van), _stempel(tot + 1)
    for r in tekst.splitlines():
        m = re.fullmatch(r"(begin|einde) (\S+)", r[32:]) if r[24:31].strip() == "rit" else None
        if m and m[2] != rid:
            if r[:19] <= begin:
                uit = []
                continue
            break
        if _METING.search(r[32:]) and not begin <= r[:19] <= einde:
            continue
        uit.append(r)
    return "\n".join(uit)


def lees_logboek(tekst: str, slug: str, van: float, tot: float) -> dict:
    """Haalt uit het logboek wat er tijdens de rit gebeurde: metingen per 15 seconden, sensoren en fouten."""
    metingen, sensoren, fouten = [], [], []
    for r in tekst.splitlines():
        if not _stempel(van - 5) <= r[:19] <= _stempel(tot + 5):  # staat wel in logboek.txt, telt niet als deze rit
            continue
        soort, rest = r[24:31].strip(), r[32:]
        m = _METING.search(rest) if soort == "scherm" else None
        if m:
            if m[1] == slug:
                metingen.append((int(m[2]), int(m[3]), int(m[4]), int(m[5]), float(m[6]), m[7]))
        elif soort == "sensor":
            sensoren.append(f"{r[11:19]} {rest}")
        elif "FOUT" in rest or "Traceback" in rest:
            fouten.append(f"{r[11:19]} {rest[:300]}")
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
        uit += ["\n## Hoe het ging, volgens de fietser\n", logboek.schoon(tekst.strip()[:4000])]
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


def _opmerkingen(d: Path, rid: str) -> str:
    """De opmerkingen van deze rit erbij, op ritnummer. Zonder nummer (van voor 15.20.2, of uit de demo) is niet zeker bij welke
    rit hij hoort; die blijft bij Opmerkingen staan. Is de NAS weg, dan zonder."""
    try:
        tekst = controle._meenemen(d, lambda q: q["meta"].get("rit") == rid)
    except OSError as e:
        print(f"Opmerkingen niet meegenomen: {e}")
        tekst = (
            controle.opmerkingen_tekst(d) + "\nNieuwe opmerkingen konden niet mee: de bibliotheek is niet bereikbaar.\n"
        )
    for p in (d / "opmerkingen").glob("*.json"):
        p.write_text(logboek.schoon(p.read_text("utf-8")), "utf-8")
    return logboek.schoon(tekst)


@router.post("")
def maak(b: Delen):
    """Maakt de zip van een rit. Geeft de naam, waarmee de browser hem ophaalt."""
    s, fit = _rit(b.rid)
    run = b.run or f"rit-{time.strftime('%Y%m%d-%H%M%S')}-{secrets.token_hex(4)}"
    d = _map(run)
    if b.run:  # opnieuw inpakken mag alleen voor dezelfde rit
        try:
            zelfde = json.loads((d / "logboek.json").read_text("utf-8"))["rit"] == b.rid
        except (OSError, ValueError, KeyError):
            zelfde = False
        if not zelfde:
            raise HTTPException(409, "deze zip hoort bij een andere rit")
    d.mkdir(parents=True, exist_ok=True)
    # ritten van voor 15.20.1 hebben geen eindtijd. De gereden tijd kan door pauzes te kort zijn, maar nooit te lang
    van, tot = s["date"], s.get("einde") or s["date"] + s["seconds"]
    log = knip(logboek.tussen(van - VOORAF, tot + NA), b.rid, van, tot)
    (d / "logboek.txt").write_text(log, "utf-8")
    for naam in ("ride.fit", "rit.json"):
        (d / naam).unlink(missing_ok=True)
    if b.cijfers:
        (d / "ride.fit").write_bytes(fit)
        config.write_json(d / "rit.json", s)
    L = lees_logboek(log, s.get("route"), van, tot)
    versie = (config.ROOT / "VERSION").read_text("utf-8").strip()
    kort = dict(soort="Garagefiets rit", rit=b.rid, versie=versie, route=s.get("route"), afstand_m=s["distance"], **L)
    (d / "logboek.json").write_text(json.dumps(kort, ensure_ascii=False, indent=1), "utf-8")
    (d / "LEESMIJ.md").write_text(_verslag(s, L, b.tekst, b.cijfers, versie) + _opmerkingen(d, b.rid), "utf-8")
    z = Path(shutil.make_archive(str(d), "zip", root_dir=d.parent, base_dir=d.name))
    for oud in sorted((p for p in d.parent.iterdir() if p.is_dir()), key=lambda p: p.stat().st_mtime)[:-BEWAAR]:
        shutil.rmtree(oud, ignore_errors=True)
        oud.with_suffix(".zip").unlink(missing_ok=True)
    return {"run": run, "mb": round(z.stat().st_size / 1e6, 1)}


@router.get("/{run}.zip")
def haal(run: str):
    z = _map(run).with_suffix(".zip")
    if not z.is_file():
        raise HTTPException(404, "zip niet gevonden")
    return FileResponse(z, media_type="application/zip", filename=f"garagefiets-{run}.zip")
