"""Testronde langs alle werelden (15.22): de Controleronde (controle.py) voor elke wereld die klaar is, achter elkaar en zonder
dat er iemand bij zit. Het scherm (web3d/testronde.js) opent de werelden en rijdt; dit houdt bij wat er nog moet en ruimt op.

Alles staat bij elkaar in <bibliotheek>/controle/testronde-<datum-tijd>/:
    <wereld>.zip     de hele controleronde van één wereld
    OVERZICHT.md     per wereld de belangrijkste cijfers en wat er opviel
    overzicht.zip    dat overzicht, met van elke wereld de meetwaarden en één blad met alle beelden: klein genoeg om te delen
    stand.json       wat er klaar is; na een storing gaat de testronde daar verder

Zolang de testronde rijdt, begint deze computer niet aan een nieuwe wereld. Anders meet je het bouwen mee."""

from __future__ import annotations

import json
import os
import shutil
import threading
import time
import zipfile
from pathlib import Path

from fastapi import APIRouter, HTTPException

from app import config
from app import server as gf

from . import builder, controle, pipeline

router = APIRouter(prefix="/api3d/testronde")
STIL = 420  # s: zo lang niets gehoord, dan is het venster dicht en mag het bouwen weer verder
POGINGEN = 2  # valt het beeld tijdens een wereld weg, dan nog één keer; daarna slaan we hem over
BEWAAR = 3  # zo veel testrondes blijven staan
_gehoord = -1e9
_slot = threading.Lock()


def _map() -> Path | None:
    """De map van de laatste testronde."""
    return max(
        (p for p in controle._root().glob("testronde-*") if (p / "stand.json").is_file()),
        key=lambda p: p.name,
        default=None,
    )


def _lees() -> dict | None:
    d = _map()
    return config.read_json_retry(d / "stand.json", None) if d else None


def _schrijf(s: dict):
    config.write_json(controle._root() / s["map"] / "stand.json", s)


def meet() -> bool:
    """Wordt er nu gemeten op deze computer? Dan wacht het bouwen."""
    return time.monotonic() - max(_gehoord, controle.gehoord) < STIL if _gehoord > 0 else False


def werelden() -> list[dict]:
    """Alles waar je nu in kunt rijden: [{slug, naam, km}]. Ritten door een gebied niet: die gebruiken dezelfde wereld."""
    uit = []
    for r in gf.list_routes():
        if r["slug"] in gf.EUROPA_SLUGS or r.get("rit") or not pipeline.heel(r["slug"]):
            continue
        uit.append(dict(slug=r["slug"], naam=r.get("name") or r["slug"], km=round((r.get("length") or 0) / 1000, 1)))
    return sorted(uit, key=lambda q: q["naam"].lower())


def _wachten() -> str:
    """Waarop moet de testronde wachten? Leeg = niets. Alleen het bouwen op deze computer telt."""
    from . import nacht

    if not (config.local().get("render_here") or config.local().get("auto_render")):
        return ""
    s = nacht.lees()
    if s["aan"] and s["wijze"] != "nacht":
        return "Alle gebieden worden nog gebouwd. De testronde begint als dat klaar is."
    if any(d.is_alive() for d in builder._lopend.values()):
        return "Er wordt nog een wereld gebouwd. De testronde begint als die klaar is."
    return ""


@router.get("")
def stand():
    """Voor het venster: welke werelden er zijn, en hoe ver de laatste testronde is."""
    with pipeline.overzicht():
        return dict(werelden=werelden(), ronde=_lees(), wacht=_wachten())


@router.post("/start")
def start(body: dict):
    """{slugs: [...], alles: bool, kort: bool}. alles: ook wat er klaarkomt tot de eerste wereld aan de beurt is."""
    global _gehoord
    kies, alles = set(body.get("slugs") or ()), bool(body.get("alles"))
    lijst = [q for q in werelden() if alles or q["slug"] in kies]
    if not lijst and not (alles and _wachten()):
        raise HTTPException(400, "Kies minstens één wereld")
    naam = f"testronde-{time.strftime('%Y%m%d-%H%M%S')}"
    (controle._root() / naam / "logboeken").mkdir(parents=True, exist_ok=True)
    s = dict(map=naam, aan=True, alles=alles, kort=bool(body.get("kort")), versie=gf.system.version())
    s["lijst"] = [q | dict(stand="open", keer=0) for q in lijst]
    with _slot:
        _schrijf(s)
        _gehoord = -1e9
        for oud in sorted(controle._root().glob("testronde-*"), key=lambda p: p.name)[:-BEWAAR]:
            shutil.rmtree(oud, ignore_errors=True)
    return s


@router.post("/volgende")
def volgende():
    """De wereld die nu aan de beurt is: {slug, naam, nr, van, kort}, of {wacht: waarom}, of {klaar: True}."""
    global _gehoord
    with _slot:
        s = _lees()
        if not s or not s["aan"]:
            _gehoord = -1e9
            return dict(klaar=True)
        if waarom := _wachten():
            _gehoord = -1e9  # anders wacht het bouwen op ons, en wij op het bouwen
            return dict(wacht=waarom)
        if s["alles"]:
            weet = {q["slug"] for q in s["lijst"]}
            s["lijst"] += [q | dict(stand="open", keer=0) for q in werelden() if q["slug"] not in weet]
        for q in s["lijst"]:
            if q["stand"] == "bezig" and q["keer"] >= POGINGEN:
                q.update(stand="fout", fout="Het beeld viel tijdens deze wereld weg.")
            if q["stand"] in ("open", "bezig"):
                break
        else:
            s["aan"] = False
            _schrijf(s)
            _overzicht(s)
            _gehoord = -1e9
            return dict(klaar=True)
        q.update(stand="bezig", keer=q["keer"] + 1)
        s["alles"] = False  # vanaf nu ligt de lijst vast
        _schrijf(s)
        _gehoord = time.monotonic()
        af = sum(w["stand"] in ("klaar", "fout") for w in s["lijst"])
        return dict(slug=q["slug"], naam=q["naam"], nr=af + 1, van=len(s["lijst"]), kort=s["kort"])


@router.post("/af")
def af(body: dict):
    """{slug, run} als de controleronde klaar is, of {slug, fout}. Verhuist de zip en werkt het overzicht bij."""
    global _gehoord
    with _slot:
        s = _lees()
        q = next((w for w in (s or {}).get("lijst", ()) if w["slug"] == body.get("slug")), None)
        if not q:
            raise HTTPException(404, "Deze wereld hoort niet bij de testronde")
        _gehoord = time.monotonic()
        if body.get("run"):
            _verhuis(controle._dir(body["run"]), controle._root() / s["map"], q)
        else:
            q.update(stand="fout", fout=str(body.get("fout") or "onbekende fout")[:300])
        _schrijf(s)
        _overzicht(s)
    return s


@router.post("/zet")
def zet(body: dict):
    """{aan: false} stopt, {aan: true} gaat verder waar het was."""
    global _gehoord
    with _slot:
        s = _lees()
        if not s:
            raise HTTPException(404, "Er is geen testronde")
        s["aan"] = bool(body.get("aan"))
        for q in s["lijst"]:
            if q["stand"] == "bezig":  # stoppen is geen fout
                q.update(stand="open", keer=0)
        _schrijf(s)
        _overzicht(s)
        if not s["aan"]:
            _gehoord = -1e9
    return s


@router.post("/open")
def openen():
    """De map met alle zips in Verkenner laten zien."""
    d = _map()
    if not d:
        raise HTTPException(404, "Er is geen testronde")
    controle.toon_map(d / "overzicht.zip" if (d / "overzicht.zip").is_file() else d)
    return dict(map=str(d))


def _verhuis(van: Path, naar: Path, q: dict):
    """De zip van één wereld bij de rest zetten. De losse beelden mogen weg; meetwaarden en overzichtsblad blijven apart."""
    log = json.loads((van / "logboek.json").read_text("utf-8"))
    naam = van.name.rsplit("-", 2)[0]  # zonder datum en tijd
    for bron, doel in (("logboek.json", f"{naam}.json"), ("overzicht.jpg", f"{naam}.jpg")):
        if (van / bron).is_file():
            shutil.copyfile(van / bron, naar / "logboeken" / doel)
    zip_ = van.with_suffix(".zip")
    if zip_.is_file():
        shutil.move(str(zip_), str(naar / f"{naam}.zip"))
    shutil.rmtree(van, ignore_errors=True)
    P = log.get("punten") or []
    fps = sorted(p["beeld"]["fps"] for p in P)
    rit = [p["rijden"] for p in P if p.get("rijden")]
    q.update(
        stand="klaar",
        fout=None,
        zip=f"{naam}.zip",
        plekken=len(P),
        app=((log.get("wereld") or {}).get("built") or {}).get("app"),
        midden=fps[len(fps) // 2] if fps else None,
        laagst=fps[0] if fps else None,
        tempo=round(100 * sum(r["op_tijd"] for r in rit) / len(rit)) if rit else None,
        haperingen=sum(r["haperingen"] for r in rit),
        fouten=sum(len(p.get("fouten") or ()) for p in P),
        verdacht=log.get("verdacht") or [],
    )


def _overzicht(s: dict):
    """OVERZICHT.md en overzicht.zip, na elke wereld opnieuw: dan heb je ook iets als het halverwege stopt."""
    d = controle._root() / s["map"]
    klaar = [q for q in s["lijst"] if q["stand"] == "klaar"]
    if not klaar and not any(q["stand"] == "fout" for q in s["lijst"]):
        return
    v = lambda x, na="": "?" if x is None else f"{x}{na}"
    tabel = [
        f"| {q['naam']} | {v(q['app'])} | {q['plekken']} | {v(q['midden'])} | {v(q['laagst'])} | {v(q['tempo'], '%')} "
        f"| {q['haperingen']} | {q['fouten']} | {len(q['verdacht'])} | {q['zip']} |"
        for q in sorted(klaar, key=lambda q: q["laagst"] or 0)
    ]
    op = [
        f"### {q['naam']}\n\n" + "\n".join(f"- punt {nr}: {', '.join(w)}" for nr, w in q["verdacht"]) + "\n"
        for q in klaar
        if q["verdacht"]
    ]
    mis = [f"- **{q['naam']}**: {q['fout']}" for q in s["lijst"] if q["stand"] == "fout"]
    open_ = [q["naam"] for q in s["lijst"] if q["stand"] in ("open", "bezig")]
    tekst = f"""# Testronde langs {len(s["lijst"])} werelden

Garagefiets {s["versie"]}, {len(klaar)} klaar. In `logboeken` staan per wereld de meetwaarden en een blad met alle beelden. De beelden op ware grootte zitten in de zip van die wereld.

De traagste wereld staat bovenaan. *Midden* en *laagste* zijn beelden per seconde zonder grens; *op tempo* is het deel van de tijd dat het rijden vloeiend was.

| Wereld | Gebouwd met | Plekken | Midden | Laagste | Op tempo | Haperingen | Fouten | Verdacht | Bestand |
|---|---|---:|---:|---:|---:|---:|---:|---:|---|
{chr(10).join(tabel)}
{chr(10) + "## Niet gelukt" + chr(10) + chr(10) + chr(10).join(mis) + chr(10) if mis else ""}{chr(10) + "Nog niet gereden: " + ", ".join(open_) + "." + chr(10) if open_ else ""}
{"## Valt vanzelf op" + chr(10) + chr(10) + chr(10).join(op) if op else ""}"""
    (d / "OVERZICHT.md").write_text(tekst, "utf-8")
    tijdelijk = d / "overzicht.zip.deel"
    with zipfile.ZipFile(tijdelijk, "w", zipfile.ZIP_DEFLATED) as z:
        z.write(d / "OVERZICHT.md", f"{s['map']}/OVERZICHT.md")
        for p in sorted((d / "logboeken").iterdir()):
            z.write(p, f"{s['map']}/logboeken/{p.name}")
    os.replace(tijdelijk, d / "overzicht.zip")
