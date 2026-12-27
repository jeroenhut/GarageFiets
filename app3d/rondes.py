"""Kant-en-klare rondes over bekende klimmen: Zuid-Limburg, Vlaanderen en de Ardennen (15.5). Staan bij Vrij fietsen.

rondes.json   klimmen (wegnaam, plek van de top, lengte, hoogte) en rondes (start, volgorde van de klimmen, omtrek)
maak(...)     wegen (OpenStreetMap) + hoogte -> de klimmen opzoeken in het echte wegennet en er een ronde van maken
klaarzetten   een gekozen ronde wordt een gewone route in de bibliotheek, en daarna een gewone 3D-wereld

Ligt een ronde in een trainingsgebied, dan loopt hij door de wereld van dat gebied (rondenet.py, 15.14). Alleen wat daarbuiten
valt, krijgt nog een eigen wereld: Hoei, de Kemmelberg, La Roche en Esneux.

De lijn staat niet in de app: hij wordt bij de eerste keer uit de kaart gehaald, zodat hij precies op de weg ligt. Een klim
die niet terug te vinden is, wordt overgeslagen en genoemd in het verslag (meta.json, veld `ronde`)."""

from __future__ import annotations

import json
import math
import queue
import re
import threading
import time
import traceback
import unicodedata
from pathlib import Path

import numpy as np

from fastapi import APIRouter, HTTPException

from app import config
from app.route import Route, haversine

from . import gebied, pipeline, rondenet
from .gebied import Graaf, _pad, _punten, wegen_ophalen, zoek_klimmen

DATA = json.loads((Path(__file__).parent / "rondes.json").read_text("utf-8"))
KLIMMEN, RONDES = DATA["klimmen"], DATA["rondes"]


def ronde(rid: str) -> dict | None:
    return next((r for r in RONDES if r["id"] == rid), None)


def slug_van(rid: str) -> str:
    return "ronde-" + rid


def _kaal(s: str) -> str:
    """Kleine letters zonder accenten."""
    return "".join(c for c in unicodedata.normalize("NFD", s.lower()) if not unicodedata.combining(c))


def vind_klim(G: Graaf, naam: str) -> dict | None:
    """De klim in het echte wegennet: op wegnaam, plek van de top, lengte en hoogte. -> {bogen, voet, top, L, m} of None"""
    k = KLIMMEN[naam]
    zoek = re.compile(_kaal(k["weg"]))
    lon, lat = (np.array(q) for q in zip(*(G.lonlat(*G.xy[t]) for t in G.h)))
    ver = dict(zip(G.h, haversine(lat, lon, k["top"][0], k["top"][1])))
    heet = {e for e, r in enumerate(G.randen) if r["naam"] and zoek.search(_kaal(r["naam"]))}
    heet = {e for e in heet if min(ver[G.randen[e]["a"]], ver[G.randen[e]["b"]]) < (1500 if k["zeker"] else 3000)}
    # toppen die in aanmerking komen: vlak bij de opgegeven plek, of in de buurt van een weg met die naam
    dicht = {t for t, d in ver.items() if d < (700 if k["zeker"] else 350)}
    if heet:
        P = np.array([G.xy[q] for e in heet for q in (G.randen[e]["a"], G.randen[e]["b"])])
        T = np.array([G.xy[t] for t in G.h])
        bij = np.min(np.hypot(T[:, None, 0] - P[None, :, 0], T[:, None, 1] - P[None, :, 1]), 1)
        dicht |= {t for t, d in zip(G.h, bij) if d < 0.6 * k["L"] + 300}
    beste = None
    for q in zoek_klimmen(G, min_hoogte=0.45 * k["m"], min_pct=2.0, toppen=dicht):
        op_naam = sum(G.randen[b // 2]["L"] for b in q["bogen"] if b // 2 in heet) / q["L"]
        d = ver[q["top"]]
        score = (
            2.0 * min(1.0, op_naam / 0.6)
            + 1.4 * math.exp(-((d / 500) ** 2))
            - 1.0 * abs(math.log(q["m"] / k["m"]))
            - 0.6 * abs(math.log(q["L"] / k["L"]))
        )
        if op_naam < 0.15 and not (k["zeker"] and d < 450):
            continue
        if beste is None or score > beste[0]:
            beste = (score, q)
    return beste[1] if beste and beste[0] > 0.7 else None


def maak(r: dict, els: list[dict], dem, voortgang=lambda t, f: None) -> tuple[Route, dict]:
    """De ronde over de echte wegen: van de start langs elke klim (voet naar top) en terug, zo min mogelijk dubbel."""
    G = Graaf.uit_osm(els, *r["midden"]).grootste()
    voortgang(f"Hoogte van {len(G.randen)} wegen", 0.35)
    G = G.hoogtes(dem).knikken(dem)
    voortgang("Klimmen opzoeken", 0.7)
    gevonden, weg = [], []
    for naam in r["klimmen"]:
        q = vind_klim(G, naam)
        (gevonden.append((naam, q)) if q else weg.append(naam))
    if not gevonden:
        raise RuntimeError(f"De klimmen van deze ronde zijn niet teruggevonden op de kaart ({', '.join(weg)})")
    voortgang("Ronde maken", 0.9)
    L = np.array([e["L"] for e in G.randen])
    op = np.array([float(np.maximum(0, np.diff(e["h"])).sum()) for e in G.randen])
    basis = L * (1 + 1.6 * np.array([e["mijd"] for e in G.randen])) + 9 * op + 15
    keer = np.zeros(len(L))
    lon, lat = (np.array(q) for q in zip(*(G.lonlat(*G.xy[t]) for t in G.h)))
    begin = list(G.h)[int(haversine(lat, lon, *r["start"][:2]).argmin())]
    klimt = {b // 2 for _, q in gevonden for b in q["bogen"]}
    bogen, hier = [], begin
    N = G.buren()
    for naam, q in [*gevonden, (None, None)]:
        doel = q["voet"] if q else begin
        kosten = basis * (1 + 2.6 * np.minimum(keer, 2))
        for b in [*bogen[-1:], *(q["bogen"][:1] if q else ())]:  # niet omkeren
            kosten[b // 2] *= 6
        for e in klimt:  # niet alvast een klim oprijden of afdalen die nog komt
            kosten[e] *= 1.8
        if hier != doel:
            _, terug = G.kortste([hier], kosten, tegen=1500.0)
            pad, k = _pad(terug, doel)[::-1], hier
            for e in pad:
                om = next(o for _, x, o in N[k] if x == e)
                bogen.append(2 * e + om)
                k = G.randen[e]["a"] if om else G.randen[e]["b"]
                keer[e] += 1
        if q:
            bogen += q["bogen"]
            for b in q["bogen"]:
                keer[b // 2] += 1
            hier = q["top"]
    lo, la, h = [], [], []
    for b in bogen:
        a, c, z = _punten(G, b)
        s = 1 if lo else 0
        lo, la, h = lo + list(a[s:]), la + list(c[s:]), h + list(z[s:])
    vast = np.r_[True, haversine(np.array(la[:-1]), np.array(lo[:-1]), np.array(la[1:]), np.array(lo[1:])) > 0.3]
    rt = Route(r["naam"], np.array(la)[vast], np.array(lo)[vast], np.array(h)[vast])
    randen = [b // 2 for b in bogen]
    verslag = dict(
        id=r["id"],
        klimmen=[dict(naam=n, L=round(q["L"]), m=round(q["m"])) for n, q in gevonden],
        ontbreekt=weg,
        nieuw=round(100 * float(L[list(set(randen))].sum() / max(1.0, L[randen].sum()))),
        keren=sum(b == a ^ 1 for a, b in zip(bogen, bogen[1:])),
    )
    return rt, verslag


def klaarzetten(rid: str, voortgang=lambda t, f: None, dem=None, els=None) -> str:
    """Van ronde naar route in de bibliotheek. Bestaat hij al, dan blijft hij staan."""
    r = ronde(rid)
    slug = slug_van(rid)
    d = config.library() / "routes" / slug
    if (d / "route.gpx").is_file():
        return slug
    from .dem import Hoogtemodel

    voortgang("Wegen ophalen", 0.0)
    g = dict(lat=r["midden"][0], lon=r["midden"][1], straal=r["straal"])
    els = els if els is not None else wegen_ophalen(g, d / "wegen.json", melding=lambda t: voortgang(t, 0.0))
    dem = dem or Hoogtemodel(config.image_cache() / "dem")
    rt, verslag = maak(r, els, dem, voortgang)
    d.mkdir(parents=True, exist_ok=True)
    (d / "route.gpx").write_text(rt.to_gpx(), "utf-8")
    m = dict(name=r["naam"], length=rt.length, climb=round(float(np.maximum(0, np.diff(rt.ele)).sum())))
    config.write_json(d / "meta.json", m | dict(created=time.time(), ronde=verslag))
    (d / "wegen.json").unlink(missing_ok=True)
    print(f"Ronde {r['naam']}: {rt.length / 1000:.1f} km, {verslag}")
    return slug


# ------------------------------------------------------------------ voor het scherm Vrij fietsen (web3d/rondes.js)

router = APIRouter(prefix="/api3d/rondes")
WERK: dict[str, dict] = {}
_rij: queue.Queue = queue.Queue()
_slot = threading.Lock()
_draad: threading.Thread | None = None


def bouwen(slug: str):
    pipeline.inplannen(slug)


def _werker():
    """Achtergronddraad die rondes één voor één klaarzet en laat bouwen."""
    while True:
        rid = _rij.get()
        w = WERK[rid]
        w.update(stand="bezig", tekst="Wegen ophalen")
        try:
            bouwen(klaarzetten(rid, lambda t, f: w.update(tekst=t)))
            w.update(stand="klaar", tekst="")
            time.sleep(3)  # OpenStreetMap niet overvragen
        except Exception as e:
            traceback.print_exc()
            w.update(stand="fout", tekst=str(e)[:300])


@router.get("")
def lijst():
    """Alle rondes, met hoe ver elke is: leeg, bezig (route maken), fout of route (staat bij Mijn routes)."""
    from . import trainen

    uit, hoe_ver = [], {}
    for r in RONDES:
        slug = slug_van(r["id"])
        w = WERK.get(r["id"], {})
        m = config.read_json_retry(config.library() / "routes" / slug / "meta.json", None)
        g = rondenet.gebied_voor(r)
        door = rondenet.klaar(r, g) if g else None
        if g and g["id"] not in hoe_ver:
            hoe_ver[g["id"]] = trainen.stand(g)
        # een ronde die al een eigen wereld heeft, houdt die tot het gebied gebouwd is
        if door and (not m or hoe_ver[g["id"]]["stand"] == "klaar"):
            slug, w = door, {}
            m = config.read_json_retry(config.library() / "routes" / slug / "meta.json", None)
        elif g and not m and hoe_ver[g["id"]]["stand"] in ("bezig", "bouwt"):
            w = dict(stand="bezig", tekst=f"{g['naam']}, {hoe_ver[g['id']]['bezig']}")
        stand = "route" if m else "bezig" if w.get("stand") in ("wacht", "bezig") else w.get("stand") or "leeg"
        uit.append(
            dict(
                id=r["id"],
                slug=slug,
                streek=r["streek"],
                naam=r["naam"],
                gebied=g["naam"] if g else None,
                start=r["start"][2],
                km=round(m["length"] / 1000) if m else r["km"],
                hm=m["climb"] if m else round(1.15 * sum(KLIMMEN[k]["m"] for k in r["klimmen"])),
                klimmen=[dict(naam=k, L=KLIMMEN[k]["L"], m=KLIMMEN[k]["m"]) for k in r["klimmen"]],
                ontbreekt=(m or {}).get("ronde", {}).get("ontbreekt", []),
                tekst=r["tekst"],
                stand="leeg" if stand == "klaar" else stand,
                bezig=w.get("tekst", ""),
            )
        )
    return uit


def door_gebied(rid: str, g: dict) -> dict:
    """Deze ronde ligt in een trainingsgebied: bouw dat gebied, daarna is de ronde er vanzelf (zie lijst)."""
    from . import trainen

    gslug = gebied.slug_van(g["id"])
    net = gebied.net_van(gslug)
    if net and "bekend" not in (net.get("info") or {}) and not pipeline.bezig(pipeline.status(gslug)):
        # in kaart gebracht door 15.13 of ouder: toen lagen de bekende klimmen er niet vanzelf in
        (gebied._map(gslug) / "net.json").unlink(missing_ok=True)
    if trainen.stand(g)["stand"] not in ("klaar", "bouwt") or not gebied.net_van(gslug):
        trainen.bouw(g["id"])
    return dict(slug=rondenet.klaar(ronde(rid), g) or slug_van(rid), stand="bezig")


@router.post("/{rid}")
def kies(rid: str):
    """Deze ronde maken en de 3D-wereld laten bouwen."""
    global _draad
    if not ronde(rid):
        raise HTTPException(404, "Onbekende ronde")
    slug = slug_van(rid)
    g = rondenet.gebied_voor(ronde(rid))
    if g and not (config.library() / "routes" / slug / "route.gpx").is_file() and rid not in rondenet._mislukt:
        return door_gebied(rid, g)
    if (config.library() / "routes" / slug / "route.gpx").is_file():
        s = pipeline.status(slug)
        if s.get("state") not in ("queued", "building", "done"):
            bouwen(slug)
        return dict(slug=slug, stand="route")
    if WERK.get(rid, {}).get("stand") not in ("wacht", "bezig"):
        WERK[rid] = dict(stand="wacht", tekst="In de wachtrij")
        _rij.put(rid)
        with _slot:
            if _draad is None:
                _draad = threading.Thread(target=_werker, daemon=True)
                _draad.start()
    return dict(slug=slug, stand="bezig")
