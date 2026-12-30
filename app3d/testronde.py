"""Testronde langs alle werelden (15.22): de Controleronde (controle.py) voor elke wereld die klaar is, achter elkaar en zonder
dat er iemand bij zit. Het scherm (web3d/testronde.js) opent de werelden en rijdt; dit houdt bij wat er nog moet en ruimt op.

Alles staat bij elkaar in <bibliotheek>/controle/testronde-<datum-tijd>/ (die naam is het nummer van de ronde):
    <wereld>.zip     de hele controleronde van één wereld
    OVERZICHT.md     per wereld de belangrijkste cijfers en wat er opviel
    overzicht.zip    dat overzicht, met van elke wereld de meetwaarden en één blad met alle beelden: klein genoeg om te delen
    stand.json       wat er klaar is; na een storing gaat de testronde daar verder

Zolang de testronde rijdt, begint deze computer niet aan een nieuwe wereld. Anders meet je het bouwen mee."""

from __future__ import annotations

import json
import os
import re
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
LOOPT = 2 * 86400  # s: een ronde die aan staat en zo kort geleden nog bezig was, ruimen we niet op
_gehoord: dict[str, float] = {}  # ronde -> wanneer we er voor het laatst iets van hoorden
_slot = threading.Lock()


def _pad(ronde) -> Path:
    """De map van deze testronde. Elke ronde heeft een eigen nummer: de pc en de laptop delen één bibliotheek en kunnen
    allebei bezig zijn."""
    if not re.fullmatch(r"testronde-[a-z0-9-]{1,60}", str(ronde or "")):
        raise HTTPException(400, "Zeg er bij om welke testronde het gaat")
    return controle._root() / ronde


def _lees(ronde) -> dict:
    s = config.read_json_retry(_pad(ronde) / "stand.json", None)
    if not s:
        raise HTTPException(404, "Deze testronde bestaat niet meer")
    return s


def _laatste() -> dict | None:
    """De laatste testronde van deze computer."""
    for p in sorted(controle._root().glob("testronde-*/stand.json"), key=lambda p: p.parent.name, reverse=True):
        s = config.read_json_retry(p, None)
        if s and s.get("host", builder.HOST) == builder.HOST:
            return s
    return None


def _schrijf(s: dict):
    config.write_json(controle._root() / s["map"] / "stand.json", s)


def meet() -> bool:
    """Wordt er nu gemeten op deze computer? Dan wacht het bouwen."""
    if not _gehoord:
        return False
    return time.monotonic() - max(*_gehoord.values(), controle.gehoord) < STIL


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
def stand(ronde: str = ""):
    """Voor het venster: welke werelden er zijn, en hoe ver deze testronde is, of anders de laatste van deze computer."""
    with pipeline.overzicht():
        return dict(werelden=werelden(), ronde=_lees(ronde) if ronde else _laatste(), wacht=_wachten())


@router.post("/start")
def start(body: dict):
    """{slugs: [...], alles: bool, kort: bool} -> de nieuwe ronde; `map` is zijn nummer. alles: ook wat er klaarkomt tot de
    eerste wereld aan de beurt is."""
    kies, alles = set(body.get("slugs") or ()), bool(body.get("alles"))
    lijst = [q for q in werelden() if alles or q["slug"] in kies]
    if not lijst and not (alles and _wachten()):
        raise HTTPException(400, "Kies minstens één wereld")
    d = controle.nieuwe_map("testronde")
    (d / "logboeken").mkdir()
    s = dict(map=d.name, host=builder.HOST, aan=True, alles=alles, kort=bool(body.get("kort")))
    s |= dict(versie=gf.system.version(), lijst=[q | dict(stand="open", keer=0, poging=0) for q in lijst])
    with _slot:
        _schrijf(s)
        _opruimen()
    return s


def _opruimen():
    """Per computer blijven de laatste paar staan. Wat nog loopt, blijft altijd."""
    van: dict[str, int] = {}
    for p in sorted(controle._root().glob("testronde-*/stand.json"), key=lambda p: p.parent.name, reverse=True):
        s = config.read_json_retry(p, None)
        if not s:  # nu even niet te lezen: afblijven
            continue
        host = s.get("host") or ""
        van[host] = van.get(host, 0) + 1
        loopt = s.get("aan") and time.time() - p.stat().st_mtime < LOOPT
        if van[host] > BEWAAR and not loopt:
            shutil.rmtree(p.parent, ignore_errors=True)


@router.post("/volgende")
def volgende(body: dict):
    """{ronde} -> de wereld die nu aan de beurt is: {ronde, slug, poging, naam, nr, van, kort}, of {wacht: waarom}, of
    {klaar: True}."""
    ronde = body.get("ronde")
    with _slot:
        s = _lees(ronde)
        if not s["aan"]:
            _gehoord.pop(ronde, None)
            return dict(klaar=True)
        if waarom := _wachten():
            _gehoord.pop(ronde, None)  # anders wacht het bouwen op ons, en wij op het bouwen
            return dict(wacht=waarom)
        if s["alles"]:
            weet = {q["slug"] for q in s["lijst"]}
            s["lijst"] += [q | dict(stand="open", keer=0, poging=0) for q in werelden() if q["slug"] not in weet]
        for q in s["lijst"]:
            if q["stand"] == "bezig" and not _herstel(s, q) and q["keer"] >= POGINGEN:
                q.update(stand="fout", fout="Het beeld viel tijdens deze wereld weg.")
            if q["stand"] in ("open", "bezig"):
                break
        else:
            s["aan"] = False
            _schrijf(s)
            _overzicht(s)
            for q in s["lijst"]:
                if q.get("run"):
                    _bron_weg(q["run"])
            _gehoord.pop(ronde, None)
            return dict(klaar=True)
        q.update(stand="bezig", keer=q["keer"] + 1, poging=q.get("poging", 0) + 1)
        s["alles"] = False  # vanaf nu ligt de lijst vast
        _schrijf(s)
        _gehoord[ronde] = time.monotonic()
        af = sum(w["stand"] in ("klaar", "fout") for w in s["lijst"])
        uit = dict(ronde=ronde, slug=q["slug"], poging=q["poging"], naam=q["naam"])
        return uit | dict(nr=af + 1, van=len(s["lijst"]), kort=s["kort"])


@router.post("/af")
def af(body: dict):
    """{ronde, slug, poging, run} als de controleronde klaar is, of {ronde, slug, poging, fout}. Mag vaker gevraagd worden: het
    antwoord en de uitkomst blijven gelijk. 409: dit resultaat hoort hier niet (meer) bij, opnieuw proberen helpt niet."""
    ronde, run = body.get("ronde"), body.get("run")
    with _slot:
        s = _lees(ronde)
        q = next((w for w in s["lijst"] if w["slug"] == body.get("slug")), None)
        if not q:
            raise HTTPException(409, "Deze wereld hoort niet bij de testronde")
        if body.get("poging") != q.get("poging"):
            raise HTTPException(409, "Dit is het resultaat van een eerdere poging")
        _gehoord[ronde] = time.monotonic()
        if run and q["stand"] != "klaar":
            d = controle._root() / controle.veilig(run)
            if not _herstel(s, q, d):
                raise HTTPException(409, "Er is geen compleet resultaat van deze wereld")
        elif not run and q["stand"] == "bezig":
            q.update(stand="fout", fout=str(body.get("fout") or "onbekende fout")[:300])
        _schrijf(s)
        _overzicht(s)
        if run and q.get("run") == run:
            _bron_weg(run)
    return s


@router.post("/zet")
def zet(body: dict):
    """{ronde, aan: false} stopt, {ronde, aan: true} gaat verder waar het was."""
    ronde = body.get("ronde")
    with _slot:
        s = _lees(ronde)
        s["aan"] = bool(body.get("aan"))
        for q in s["lijst"]:
            if q["stand"] == "bezig":  # stoppen is geen fout; het nummer van de poging telt wel door
                q.update(stand="open", keer=0)
        _schrijf(s)
        _overzicht(s)
        if not s["aan"]:
            _gehoord.pop(ronde, None)
    return s


@router.post("/open")
def openen(body: dict):
    """De map met alle zips in Verkenner laten zien."""
    d = _pad(body.get("ronde"))
    if not d.is_dir():
        raise HTTPException(404, "Deze testronde bestaat niet meer")
    controle.toon_map(d / "overzicht.zip" if (d / "overzicht.zip").is_file() else d)
    return dict(map=str(d))


def heel(p: Path) -> dict | None:
    """Het logboek uit een complete zip van een controleronde, met in `merk` bij welke testronde, wereld en poging hij hoort.
    None als de zip er niet is, half is, of beelden mist."""
    try:
        with zipfile.ZipFile(p) as z:
            if z.testzip():
                return None
            namen = {Path(n).name: n for n in z.namelist() if "/opmerkingen/" not in n}
            log = json.loads(z.read(namen["logboek.json"]))
            nodig = {b for q in log["punten"] for b in q.get("bestanden") or ()}
            if not log["punten"] or log.get("afgebroken") or not nodig <= namen.keys():
                return None
            return log | dict(merk=json.loads(z.read(namen[controle.MERK])))
    except (OSError, ValueError, KeyError, TypeError, zipfile.BadZipFile):
        return None


def _herstel(s: dict, q: dict, van: Path | None = None) -> bool:
    """Is deze poging al gemeten? Dan het resultaat erbij zetten en `q` op klaar. van: map van de controleronde; zonder map
    zoeken we zelf. Zo hoeft een wereld niet opnieuw als alleen het opslaan misging.

    Alles komt uit de zip, en die staat eerst compleet op zijn plek. Gaat het halverwege mis, dan kan dit gewoon nog eens."""
    mijn = dict(ronde=s["map"], slug=q["slug"], poging=q.get("poging"))
    d, naam = controle._root() / s["map"], controle.bestandsnaam(q["slug"])
    doel = d / f"{naam}.zip"
    log = heel(doel) if doel.is_file() else None
    if not log or log["merk"] != mijn:
        bronnen = [van] if van else sorted(controle._root().glob(f"{naam}-2*[0-9]"))
        van = next((b for b in bronnen if controle.merk(b) == mijn), None)
        zip_ = van and van.with_name(van.name + ".zip")
        log = heel(zip_) if zip_ else None
        if not log or log["merk"] != mijn:
            return False
        deel = d / f"{naam}.zip.deel"
        shutil.copyfile(zip_, deel)
        os.replace(deel, doel)
    with zipfile.ZipFile(doel) as z:
        for n in z.namelist():
            if "/opmerkingen/" in n:
                continue
            soort = {"logboek.json": ".json", "overzicht.jpg": ".jpg"}.get(Path(n).name)
            if soort:
                (d / "logboeken" / f"{naam}{soort}").write_bytes(z.read(n))
                if soort == ".json":
                    run = n.split("/")[0]
    P = log["punten"]
    fps = sorted(p["beeld"]["fps"] for p in P)
    rit = [p["rijden"] for p in P if p.get("rijden")]
    q.update(
        stand="klaar",
        fout=None,
        run=run,
        zip=doel.name,
        plekken=len(P),
        app=((log.get("wereld") or {}).get("built") or {}).get("app"),
        midden=fps[len(fps) // 2],
        laagst=fps[0],
        tempo=round(100 * sum(r["op_tijd"] for r in rit) / len(rit)) if rit else None,
        haperingen=sum(r["haperingen"] for r in rit),
        fouten=sum(len(p.get("fouten") or ()) for p in P),
        verdacht=log.get("verdacht") or [],
    )
    sys_ = log.get("systeem") or {}
    s["computer"] = ", ".join(str(sys_[k]) for k in ("gpu", "profiel", "beeld", "renderer") if sys_.get(k))
    return True


def _bron_weg(run: str):
    """De losse beelden en de zip van de controleronde, als alles bij de testronde staat en genoteerd is."""
    d = controle._root() / run
    shutil.rmtree(d, ignore_errors=True)
    try:
        d.with_name(run + ".zip").unlink(missing_ok=True)
    except OSError:  # nog even in gebruik; controle.cleanup ruimt hem later op
        pass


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

Garagefiets {s["versie"]}, {len(klaar)} klaar. Computer: {s.get("computer") or "onbekend"}. In `logboeken` staan per wereld de meetwaarden en een blad met alle beelden. De beelden op ware grootte zitten in de zip van die wereld.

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
