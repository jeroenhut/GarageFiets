"""Tabblad Trainen: gebieden in kaart brengen, advies bij een workout, en ritten laten ontwerpen (/api3d/trainen/...).

Het in kaart brengen (wegen, hoogte, klimmen) duurt een minuut of twee per gebied en kan op elke computer. De 3D-wereld
bouwen gebeurt daarna door de bouwer op de pc, net als bij een gewone route. Het ontwerpen zelf staat in app/training.py.
"""

from __future__ import annotations

import json
import queue
import shutil
import threading
import time
import traceback
import uuid
from pathlib import Path

from fastapi import APIRouter, HTTPException
from fastapi.responses import FileResponse

from app import config, training
from app import server as gf

from . import gebied, pipeline
from .dem import GROF

router = APIRouter(prefix="/api3d/trainen")
WATT = {"kort": 1.3, "maximaal": 1.15, "omslag": 1.0, "lang": 0.88}  # deel van FTP waarop we een gebied laten zien

# ------------------------------------------------------------------ gebieden


def eigen_gebieden() -> list[dict]:
    return config.read_json_retry(config.library() / "gebieden.json", []) or []


def alle() -> list[dict]:
    """De catalogus, de kleinere gebieden van voor 15.13 waar al een wereld van staat, en je eigen gebieden."""
    wereld = lambda g: (pipeline.worlds_dir() / gebied.slug_van(g["id"]) / "world.json").is_file()
    oud = [g | dict(streek="Eerder gebouwd, kleiner") for g in gebied.OUD if wereld(g)]
    return [*gebied.GEBIEDEN, *oud, *eigen_gebieden()]


def vind(gid: str) -> dict:
    g = next((g for g in alle() if g["id"] == gid), None)
    if not g:
        raise HTTPException(404, "Onbekend gebied")
    return g


def in_nederland(lat: float, lon: float) -> bool:
    """Grof: genoeg om te weten of het AHN hier hoogtes hoort te hebben."""
    return (
        50.72 < lat < 53.6 and 3.3 < lon < 7.25 and not (lat < 51.2 and lon < 5.5) and not (lat < 51.9 and lon > 6.75)
    )


def soort(g: dict) -> str:
    """Waar is dit gebied voor? Zelfde vier groepen als in de Klimkaart."""
    m = (g["duur"][0] * g["duur"][1]) ** 0.5
    return "kort" if m < 100 else "maximaal" if m < 330 else "omslag" if m < 900 else "lang"


_net: dict = {}


def net_van(slug: str):
    """Wegennet uit het geheugen, opnieuw lezen als het bestand veranderd is."""
    return pipeline.eenmaal(("net", slug), lambda: _net_van(slug))


def _net_van(slug: str):
    p = gebied.net_pad(slug)
    try:
        t = (str(p), p.stat().st_mtime_ns)
    except OSError:
        return None
    if _net.get(slug, (0, None))[0] != t:
        n = gebied.net_van(slug)
        _net[slug] = (t, training.Net(n) if n else None)
    return _net[slug][1]


def stand(g: dict) -> dict:
    """Hoe ver is dit gebied? leeg -> bezig -> kaart -> bouwt -> klaar (of fout)."""
    slug = gebied.slug_van(g["id"])
    w = WERK.get(g["id"])
    if w and w["stand"] in ("wacht", "bezig"):
        return dict(stand="bezig", bezig=w["tekst"], pct=round(100 * w["f"]))
    s = pipeline.status(slug)
    bezig = pipeline.bezig(s)
    if pipeline.heel(slug, s):  # ook terwijl hij opnieuw gebouwd wordt: tot die klaar is, rijd je door de vorige
        return dict(stand="klaar", bezig="", pct=100, bouwt=bezig)
    if bezig:
        wacht = s["state"] == "queued"
        return dict(
            stand="bouwt", bezig="Wacht op de pc" if wacht else s.get("stage") or "bezig", pct=s.get("pct") or 0
        )
    if s.get("state") == "error":
        return dict(stand="fout", bezig="Bouwen is mislukt: " + str(s.get("error"))[:200], pct=0)
    if net_van(slug):
        return dict(stand="kaart", bezig="", pct=0)
    if w and w["stand"] == "fout":
        return dict(stand="fout", bezig=w["tekst"], pct=0)
    return dict(stand="leeg", bezig="", pct=0)


def klimmen_van(g: dict) -> tuple[list[tuple], bool]:
    """[(naam, lengte, stijging)] en of dat gemeten is (gebied in kaart) of uit de catalogus komt."""
    n = net_van(gebied.slug_van(g["id"]))
    if n:
        return [(k["naam"], k["L"], k["m"]) for k in n.klimmen], True
    return [tuple(k[:3]) for k in g["klimmen"]], False


BEELDEN = Path(__file__).resolve().parent.parent / "web3d" / "gebieden"
_teken = threading.Lock()


def beeld_van(g: dict) -> str | None:
    """Adres van het beeld van dit gebied. Meegeleverd, of (eigen gebied, of nog een schets) na het meten zelf getekend."""
    naam = g.get("beeld") or g["id"]  # een nieuw groot gebied leent het beeld van een oud, tot het zelf gemeten is
    mee = (BEELDEN / f"{naam}.jpg").exists()
    net = gebied.net_pad(gebied.slug_van(g["id"]))
    if (g.get("schets") or g.get("beeld") or not mee) and net.exists():
        return f"/api3d/trainen/gebieden/{g['id']}/beeld.jpg?v={int(net.stat().st_mtime)}"
    return f"/static3d/gebieden/{naam}.jpg" if mee else None


@router.get("/gebieden/{gid}/beeld.jpg")
def beeld(gid: str):
    """Plaatje van een gemeten gebied. Wordt getekend bij de eerste keer dat iemand het vraagt en na elke nieuwe
    meting."""
    from . import gebiedsbeeld

    g = vind(gid)
    d = gebied._map(gebied.slug_van(gid))
    net, uit = gebied.net_pad(gebied.slug_van(gid)), d / "beeld.jpg"
    if not net.exists():
        raise HTTPException(404, "Dit gebied is nog niet gemeten")
    with _teken:
        if not uit.exists() or uit.stat().st_mtime < net.stat().st_mtime:
            aard = g.get("aard") or ("stuwwal" if in_nederland(g["lat"], g["lon"]) else "berg")
            gebiedsbeeld.maak(json.loads(net.read_text("utf8")), g, uit, aard)
    return FileResponse(uit, media_type="image/jpeg", headers={"Cache-Control": "max-age=604800"})


def beschrijf(g: dict, ftp: float, bike) -> dict:
    """Alles wat het scherm over een gebied laat zien, met klimtijden voor deze renner."""
    s = soort(g)
    watt = WATT[s] * ftp
    kl, gemeten = klimmen_van(g)
    rij = []
    for naam, L, m in kl:
        t = training.klim_ruw(L, m, watt, bike)
        rij.append(
            dict(
                naam=naam,
                L=round(L),
                m=round(m),
                pct=round(100 * m / max(L, 1), 1),
                tijd=round(t),
                kj=round(watt * t / 1000),
            )
        )
    rij.sort(key=lambda k: -k["tijd"])
    n = net_van(gebied.slug_van(g["id"]))
    return dict(
        id=g["id"],
        slug=gebied.slug_van(g["id"]),
        naam=g["naam"],
        streek=g["streek"],
        lat=g["lat"],
        lon=g["lon"],
        tekst=g["tekst"],
        lang=g.get("lang", ""),
        beeld=beeld_van(g),
        duur=g["duur"],
        soort=s,
        watt=round(watt),
        eigen=g.get("eigen", False),
        gemeten=gemeten,
        klimmen=rij,
        km=round((n.data["lengte"] if n else 1000 * g["km"] * (1.35 if g["straal"] >= gebied.GROOT else 1)) / 1000),
        bron=n.data["bron"] if n else None,
        grof=bool(n and (n.data["bron"] == GROF or ("AHN" not in n.data["bron"] and in_nederland(g["lat"], g["lon"])))),
        oud=bool(n and (n.data.get("info") or {}).get("regels", 1) < gebied.REGELS),
        krom=bool(n and (n.data.get("info") or {}).get("regels", 1) == 2),  # wegen als rechte lijn (15.2 en 15.3)
        **stand(g),
    )


@router.get("/gebieden")
def gebieden():
    """Alle trainingsgebieden met hun stand."""
    ftp, bike = gebied.fietser()
    with pipeline.overzicht():
        return dict(
            ftp=round(ftp),
            gewicht=bike.rider_kg,
            bouwt_hier=bool(config.local().get("render_here")),
            gebieden=[beschrijf(g, ftp, bike) for g in alle()],
        )


MATEN = {  # voor een eigen gebied: straal (km), lengte van het wegennet (km), intervallen (s)
    "kort": (3.0, 14, (45, 130)),
    "maximaal": (4.0, 24, (150, 330)),
    "omslag": (5.5, 34, (330, 900)),
    "lang": (8.0, 48, (900, 1800)),
}


@router.post("/gebieden")
def nieuw(body: dict):
    """Eigen gebied rond een plaats: {zoek, soort}."""
    import httpx

    from app.generator import geocode

    zoek = str(body.get("zoek") or "").strip()
    maat = body.get("soort") if body.get("soort") in MATEN else "maximaal"
    if not zoek:
        raise HTTPException(400, "Vul een plaats of berg in")
    try:
        with httpx.Client(timeout=30) as c:
            lat, lon = geocode(zoek, c)
    except ValueError as e:
        raise HTTPException(404, str(e)) from e
    except httpx.HTTPError as e:
        raise HTTPException(502, "Zoeken lukt nu niet, probeer het straks opnieuw") from e
    straal, km, duur = MATEN[maat]
    gid = basis = "eigen-" + gf.slugify(zoek)
    k = 2
    while any(g["id"] == gid for g in alle()):
        gid = f"{basis}-{k}"
        k += 1
    g = dict(id=gid, naam=zoek[:40], streek="Eigen gebied", lat=lat, lon=lon, straal=straal, km=km, duur=duur)
    g.update(tekst="", klimmen=[], eigen=True)
    config.write_json(config.library() / "gebieden.json", [*eigen_gebieden(), g])
    in_rij(g)
    ftp, bike = gebied.fietser()
    return beschrijf(g, ftp, bike)


@router.delete("/gebieden/{gid}")
def weg(gid: str):
    """Kaart en wereld van een gebied weghalen (een eigen gebied verdwijnt helemaal)."""
    g = vind(gid)
    slug = gebied.slug_van(gid)
    if stand(g)["stand"] == "bezig" or pipeline.bezig(pipeline.status(slug)):
        raise HTTPException(409, "Dit gebied wordt nu gemaakt")
    for d in (gebied._map(slug), pipeline.worlds_dir() / slug):
        shutil.rmtree(d, ignore_errors=True)
    pipeline._LAST_STATUS.pop(slug, None)
    WERK.pop(gid, None)
    if g.get("eigen"):
        config.write_json(config.library() / "gebieden.json", [q for q in eigen_gebieden() if q["id"] != gid])
    return {"ok": True}


# ------------------------------------------------------------------ in kaart brengen (één tegelijk)

WERK: dict[str, dict] = {}
_rij: queue.Queue = queue.Queue()
_start = threading.Lock()
_loopt = False


def _werker():
    """Achtergronddraad die gebieden één voor één in kaart brengt."""
    while True:
        g = _rij.get()
        w = WERK[g["id"]]
        w.update(stand="bezig", tekst="Wegen ophalen")
        try:
            gebied.voorbereiden(gebied.aanmaken(g), lambda t, f: w.update(tekst=t, f=f))
            w.update(stand="klaar", tekst="", f=1.0)
            time.sleep(3)  # OpenStreetMap niet overvragen als er meer in de rij staan
        except Exception as e:
            traceback.print_exc()
            w.update(stand="fout", tekst=str(e)[:300], f=0.0)


def in_rij(g: dict):
    """Zet een gebied in de wachtrij om te meten, als dat nog niet gebeurd is."""
    global _loopt
    if WERK.get(g["id"], {}).get("stand") in ("wacht", "bezig") or gebied.gemeten_net(gebied.slug_van(g["id"])):
        return
    WERK[g["id"]] = dict(stand="wacht", tekst="In de wachtrij", f=0.0)
    _rij.put(g)
    with _start:
        if not _loopt:
            _loopt = True
            threading.Thread(target=_werker, daemon=True).start()


@router.post("/kaart")
def in_kaart(body: dict):
    """{ids: [...]} of {alle: true}: wegen, hoogtes en klimmen ophalen. opnieuw: wat er al was, eerst weg."""
    for g in alle() if body.get("alle") else [vind(i) for i in body.get("ids", [])]:
        slug = gebied.slug_van(g["id"])
        if body.get("opnieuw") and stand(g)["stand"] != "bezig" and not pipeline.bezig(pipeline.status(slug)):
            (gebied._map(slug) / "net.json").unlink(missing_ok=True)
            shutil.rmtree(pipeline.worlds_dir() / slug, ignore_errors=True)
            pipeline._LAST_STATUS.pop(slug, None)
        in_rij(g)
    return {"ok": True}


@router.post("/bouw/{gid}")
def bouw(gid: str):
    """De 3D-wereld van een gebied laten bouwen (op de pc). Is het nog niet in kaart, dan doet de bouwer dat eerst."""
    g = vind(gid)
    slug = gebied.aanmaken(g)
    if not pipeline.bezig(pipeline.status(slug)):
        pipeline.inplannen(slug)
    return stand(g)


# ------------------------------------------------------------------ workout en advies


def _workout(ref: dict):
    try:
        return gf.load_workout(ref)
    except HTTPException:
        raise
    except Exception as e:
        raise HTTPException(400, f"Workout niet leesbaar: {e}") from e


def _overzicht(wk, bl, ftp):
    """Samenvatting van een training voor het scherm: duur, blokken en energie."""
    return dict(
        naam=wk.name,
        duur=round(wk.duration),
        samenvatting=training.samenvatting(bl),
        intervallen=sum(b.soort == "interval" for b in bl),
        kj=round(sum(b.frac * ftp * b.duur for b in bl) / 1000),
        stappen=[[round(s.duration), s.start, s.end, bool(s.free)] for s in wk.steps],
        blokken=[dict(soort=b.soort, kracht=b.kracht, duur=round(b.duur), watt=round(b.frac * ftp)) for b in bl],
    )


@router.post("/advies")
def advies(body: dict):
    """Welke gebieden passen bij deze workout? {ref} -> overzicht van de workout en alle gebieden, beste eerst."""
    wk = _workout(body["ref"])
    bl = training.blokken(wk)
    ftp, bike = gebied.fietser()
    uit = []
    for g in alle():
        kl, gemeten = klimmen_van(g)
        n = net_van(gebied.slug_van(g["id"])) if gemeten else None
        km = n.data["lengte"] / 1000 if n else g["km"]
        vlak = vlakke_weg(n) if n else km * (0.25 if g.get("aard") == "alpen" else 0.6)
        duur = (
            training.Blok("duur", wk.duration, sum(b.frac * b.duur for b in bl) / max(1, wk.duration), 0)
            if bl
            else None
        )
        r = (
            training.raming_duur(kl, km, duur, ftp, bike, vlak)
            if bl and training.rustig(bl)
            else training.raming(kl, bl, ftp, bike, gemeten)
        )
        # bij gelijke score eerst wat al gebouwd of in kaart is
        voor = {"klaar": 4, "bouwt": 3, "kaart": 2}.get(stand(g)["stand"], 0)
        uit.append(dict(id=g["id"], oordeel=training.oordeel(r["score"]), gemeten=gemeten, rang=r["score"] + voor, **r))
    uit.sort(key=lambda r: -r["rang"])
    return dict(workout=_overzicht(wk, bl, ftp), gebieden=uit)


def vlakke_weg(n) -> float:
    """Kilometers weg in dit net die niet of nauwelijks stijgen."""
    kort = lambda r: abs(r["h"][-1] - r["h"][0]) < 0.022 * r["L"]
    return sum(r["L"] for r in n.randen if kort(r)) / 1000


_voorstel: dict[str, dict] = {}


@router.post("/ritten")
def ritten(body: dict):
    """Drie ritten door een gebied voor deze workout: {ref, gebied, zaad}."""
    g = vind(body["gebied"])
    n = net_van(gebied.slug_van(g["id"]))
    if not n:
        raise HTTPException(409, "Dit gebied is nog niet in kaart gebracht")
    wk = _workout(body["ref"])
    bl = training.blokken(wk)
    ftp, bike = gebied.fietser()
    if not bl:
        raise HTTPException(400, "Deze training is leeg")
    rij = training.ontwerp(n, bl, ftp, bike, varianten=3, zaad=int(body.get("zaad") or 1))
    if not rij:
        raise HTTPException(422, training.raming(klimmen_van(g)[0], bl, ftp, bike)["reden"] or "Hier past geen rit")
    sleutel = uuid.uuid4().hex[:12]
    while len(_voorstel) > 20:
        _voorstel.pop(next(iter(_voorstel)))
    _voorstel[sleutel] = dict(
        gebied=g["id"], net=n.data.get("gemaakt"), wk=wk, ritten=rij, ftp=ftp, gewicht=bike.rider_kg
    )
    return dict(
        sleutel=sleutel,
        ritten=[
            {k: v for k, v in r.items() if k != "stukken"}
            | dict(oordeel=training.oordeel(r["score"]), lijn=gebied.rit_kaart(n.data, r["stukken"]))
            for r in rij
        ],
    )


@router.post("/rit")
def rit(body: dict):
    """Een voorstel bewaren als rit: {sleutel, nr, sturing}. Staat de wereld er nog niet, dan wordt hij ingepland."""
    v = _voorstel.get(body.get("sleutel"))
    if not v:
        raise HTTPException(410, "Dit voorstel is verlopen, zoek opnieuw")
    g = vind(v["gebied"])
    n = net_van(gebied.slug_van(g["id"]))
    if not n or n.data.get("gemaakt") != v["net"]:
        raise HTTPException(410, "Dit gebied is intussen opnieuw gemeten, zoek opnieuw")
    r = v["ritten"][int(body.get("nr") or 0)]
    slug = gebied.rit_bewaren(
        gf.slugify(f"training {v['wk'].name} {g['naam']}")[:60].strip("-"),
        dict(
            naam=f"{v['wk'].name}, {g['naam']}",
            gebied=gebied.slug_van(g["id"]),
            workout=v["wk"].to_dict(),
            sturing="helling" if body.get("sturing") == "helling" else "vermogen",
            ftp=v["ftp"],
            gewicht=v["gewicht"],
            **r,
        ),
    )
    s = stand(g)
    if s["stand"] in ("kaart", "leeg", "fout"):
        s = bouw(g["id"])
    return dict(slug=slug, **s)


def wereld_json(slug: str) -> bytes:
    """world.json van het gebied, met de lijn van deze rit erin geplakt."""
    rit, _, lijn, blokken = gebied.rit_data(slug)
    extra = gebied.voor_speler(rit, lijn, blokken)
    ruw = (pipeline.worlds_dir() / rit["gebied"] / "world.json").read_bytes().rstrip()
    return ruw[:-1] + b',"rit":' + json.dumps(extra, separators=(",", ":"), ensure_ascii=False).encode() + b"}"
