"""Garagefiets: één programma (poort 8001) voor fietsen in een 3D-wereld.

De 3D-app is de enige gebruikersomgeving: routes, route maken, ritten en instellingen. De onderdelen
uit het pakket `app` (trainer, hartslag, workouts, wind, wegdek, bochten, rondes, FIT, Strava/intervals.icu)
hangen onder /gf. Deze server levert daarnaast de 3D-app (/static3d) en de werelden (/worlds, /api3d).
Werelden worden gebouwd op de computer waar 'Werelden op deze computer bouwen' aan staat.
"""

from __future__ import annotations

import json
import re
import socket
import time

from fastapi import FastAPI, HTTPException
from fastapi.responses import FileResponse, JSONResponse, RedirectResponse, Response
from fastapi.staticfiles import StaticFiles

from app import config, logboek
from app import server as gf

from . import pipeline, wijzigingen

HOST = socket.gethostname()
WEB = config.ROOT / "web3d"
app = FastAPI(title="Garagefiets")


@app.exception_handler(config.GeenBibliotheek)
def geen_bibliotheek(_vraag, e):
    return JSONResponse({"detail": str(e)}, 503)


logboek.begin()
app.include_router(logboek.router)


@app.get("/gf", include_in_schema=False)
@app.get("/gf/", include_in_schema=False)
def old_ui():
    """De oude videoversie bestaat niet meer: alles zit in de 3D-app."""
    return RedirectResponse("/")


@app.get("/strava/callback", include_in_schema=False)
def strava_callback(code: str = "", error: str = ""):
    """Strava stuurt terug naar /strava/callback (zonder /gf): doorgeven aan de Garagefiets-server."""
    return gf.strava_callback(code, error)


from . import controle, ritdelen  # noqa: E402

app.include_router(ritdelen.router)  # na de rit: logboek en opmerkingen in één zip
app.include_router(controle.router)  # controleronde: screenshots + logboek (web3d/controle.js)

from . import gebied, nacht, rondes, testronde, trainen, voortgang, wegdek  # noqa: E402

app.include_router(rondes.router)  # Vrij fietsen: rondes over bekende klimmen
app.include_router(trainen.router)  # tabblad Trainen: gebieden, advies en ritten bij een workout
app.include_router(testronde.router)  # controleronde langs alle werelden (web3d/testronde.js)
app.include_router(nacht.router)  # alle gebieden en routes achter elkaar bouwen
app.include_router(voortgang.router)  # balk met de voortgang van het bouwen
app.mount("/gf", gf.app)

from . import builder  # noqa: E402


def rijdt() -> bool:
    """Is er een rit bezig op deze computer?"""
    return any(s.rec.samples and not s.rec.uitslag for s in gf.SESSIES.values())


builder.start(rijdt)
gf.opname.start()  # onderbroken ritten opslaan en naar de bibliotheek brengen


@app.get("/api3d/versie")
def versie():
    """Voor app/start.py: welke versie draait hier, en is er een rit bezig?"""
    return {
        "version": gf.system.version(),
        "rit": rijdt(),
    }


@app.get("/api3d/land")
def welk_land(lat: float, lon: float):
    """Landcode (NLD, DEU...) van een plek, voor de vlaggen in de speler. Buiten Europa of op zee: null."""
    from . import europa

    return {"land": europa.land(lat, lon)}


@app.get("/api3d/worlds")
def worlds():
    """Alle routes met de stand van hun wereld, voor de lijst op het beginscherm."""
    import json

    out = []
    for slug, folder in gf.EUROPA_SLUGS.items():
        w = json.loads((config.ROOT / "europa" / folder / "world/world.json").read_text("utf-8"))
        out.append(
            dict(
                gf.read_meta(slug),
                slug=slug,
                builtin=True,
                europe=folder,
                ready=True,
                world={"state": "done", "stats": w["stats"]},
            )
        )
    for r in gf.list_routes():
        if r["slug"] in gf.EUROPA_SLUGS:
            continue
        s = pipeline.status(r.get("rit") or r["slug"])  # een trainingsrit gebruikt de wereld van zijn gebied
        out.append(
            {
                "slug": r["slug"],
                "name": r.get("name"),
                "length": r.get("length"),
                "climb": r.get("climb"),
                "rit": r.get("rit"),
                "ronde": bool(r.get("ronde")),  # een bekende ronde; met rit erbij loopt hij door een trainingsgebied
                "gebied": r.get("gebied"),
                "world": s,
                "verouderd": wijzigingen.nodig(r.get("rit") or r["slug"], s) if s.get("state") == "done" else [],
                "ready": pipeline.heel(r.get("rit") or r["slug"], s),
            }
        )
    for r in out:
        p = omslag_pad(r.get("rit") or r["slug"])
        r["omslag"] = int(p.stat().st_mtime) if p.is_file() else None
    return out


def omslag_pad(slug: str):
    """Foto van de route voor het hoofdmenu. Apart van de wereld, zodat hij blijft staan bij opnieuw bouwen."""
    return config.library() / "omslagen" / f"{gf.safe(slug)}.jpg"


@app.get("/api3d/worlds/{slug}/omslag.jpg")
def omslag(slug: str):
    p = omslag_pad(gf.read_meta(slug).get("rit") or slug)
    if not p.is_file():
        raise HTTPException(404)
    return FileResponse(p, media_type="image/jpeg", headers={"Cache-Control": "max-age=86400"})


@app.post("/api3d/worlds/{slug}/omslag")
def omslag_bewaren(slug: str, body: dict):
    """Bewaart een foto uit de wereld als omslag bij de route. Met `alleen_nieuw` blijft een foto die er al is staan."""
    import base64
    import binascii

    p = omslag_pad(gf.read_meta(slug).get("rit") or slug)
    if not (gf.route_input(slug) / "route.gpx").is_file():
        raise HTTPException(404, "Onbekende route")
    if body.get("alleen_nieuw") and p.is_file():
        return {"ok": False}
    try:
        data = base64.b64decode(str(body.get("data", "")).split(",")[-1], validate=True)
    except (ValueError, binascii.Error) as e:
        raise HTTPException(400, "Geen geldige foto") from e
    if data[:3] != b"\xff\xd8\xff" or len(data) > 6_000_000:
        raise HTTPException(400, "Geen geldige foto")
    p.parent.mkdir(parents=True, exist_ok=True)
    p.write_bytes(data)
    return {"ok": True}


@app.post("/api3d/worlds/{slug}/build")
def build(slug: str):
    """Zet een wereld in de wachtrij. Het bouwen zelf doet builder.py, op deze of op een andere computer."""
    if slug in gf.EUROPA_SLUGS:
        raise HTTPException(409, "Ingebouwde rit, importeer de GPX voor een eigen kopie")
    if gebied.is_rit(slug):
        slug = gf.read_meta(slug)["rit"]
    elif not gebied.is_gebied(slug):
        gf.load_route(slug)
    s = pipeline.status(slug)
    if s.get("state") in ("queued", "building") and time.time() - s.get("updated", 0) < 120:
        return s
    return pipeline.inplannen(slug)  # builder.py pakt het op, hier of op een andere computer


@app.post("/api3d/gebouwen/test")
def test_gebouwen():
    """Antwoorden de bronnen van echte gebouwen vanaf deze computer?"""
    from . import gebouwdata

    return gebouwdata.proef()


def world_root(slug):
    if slug in gf.EUROPA_SLUGS:
        return config.ROOT / "europa" / gf.EUROPA_SLUGS[slug] / "world"
    if gebied.is_rit(gf.safe(slug)):
        slug = gf.read_meta(slug)["rit"]
    return pipeline.worlds_dir() / gf.safe(slug)


@app.get("/worlds/{slug}/world.json")
def world_json(slug: str):
    """De beschrijving van een wereld. Een trainingsrit heeft geen eigen wereld: die krijgt de wereld van zijn gebied,
    met zijn eigen route."""
    p = world_root(slug) / "world.json"
    try:
        pipeline.afmaken(p.parent.name, p.parent, wacht=6)
    except pipeline.WordtVernieuwd as e:
        raise HTTPException(409, str(e)) from e
    if not p.exists():
        raise HTTPException(404, "Wereld nog niet gebouwd")
    _upgrade_far(p)
    if gebied.is_rit(slug):
        try:
            return Response(trainen.wereld_json(slug), media_type="application/json")
        except FileNotFoundError as e:  # het gebied is intussen opnieuw gemeten: de speler laat deze zin zien
            raise HTTPException(409, str(e)) from e
    return FileResponse(p, media_type="application/json")


def _upgrade_far(p):
    """Werelden met luchtbeeld op de bergen van vóór de schaduwcorrectie: eenmalig bijwerken (enkele seconden)."""
    from .far import TONE_VERSION, retone_world

    try:
        W = json.loads(p.read_text("utf-8"))
        if isinstance(W.get("far_ortho"), list) and W.get("far_tone", 0) < TONE_VERSION:
            retone_world(p.parent)
    except Exception as e:  # bijwerken is een extraatje: de wereld laadt ook zonder
        print("schaduwcorrectie bergen overgeslagen:", e)


@app.get("/worlds/{slug}/tiles/{name}")
def world_tile(slug: str, name: str):
    p = world_root(slug) / "tiles" / gf.safe(name)
    if not p.exists():
        raise HTTPException(404)
    return FileResponse(p, media_type=_mime(name), headers={"Cache-Control": "max-age=3600"})


def _mime(name: str) -> str:
    """Bestandstype voor de browser, naar de extensie."""
    return (
        "model/gltf-binary"
        if name.endswith(".glb")
        else "image/jpeg"
        if name.endswith(".jpg")
        else "image/png"
        if name.endswith(".png")
        else "application/octet-stream"
        if name.endswith(".pts")
        else "application/json"
    )


@app.get("/assets/models/{path:path}")
def model_file(path: str):
    """3D-modellen (CC0, Poly Haven): glTF met bijbehorende .bin en texturen."""
    from . import models

    root = models.models_dir().resolve()
    if path == "models.json":
        return models.manifest()
    p = (root / path).resolve()
    if root not in p.parents or not p.is_file():
        raise HTTPException(404)
    return FileResponse(p, headers={"Cache-Control": "max-age=86400"})


@app.get("/assets/{cat}/{name}")
def asset_file(cat: str, name: str):
    """Materialen (CC0) uit de bibliotheek: kleur/reliëf/ruwheid per categorie, en de lucht (HDRI)."""
    from . import assets

    if cat == "_" and name in ("assets.json", "sky.hdr"):
        p = assets.assets_dir() / name
    else:
        p = assets.assets_dir() / gf.safe(cat) / gf.safe(name)
    if not p.exists():
        if name == "assets.json":
            return {}
        raise HTTPException(404)
    return FileResponse(p, headers={"Cache-Control": "max-age=86400"})


@app.get("/worlds/{slug}/map2d.json")
def world_map2d(slug: str):
    """Kaartlaag voor de minimap. Ontbreekt hij (oudere wereld), dan nu maken uit de tegels en bewaren."""
    from . import kaart, osm3d

    root = world_root(slug)
    p = root / "map2d.json"
    stale = False
    if p.exists():  # kaart van 12.10 zonder namen: één keer aanvullen; van voor 15.13: gaten in het water dichten
        try:
            oud = json.loads(p.read_text("utf-8"))
            stale = "labels" not in oud
            if not stale and oud.get("v", 1) < kaart.VERSIE:
                kaart.zonder_gaten(oud)
                try:
                    p.write_text(json.dumps(oud, separators=(",", ":")), "utf-8")
                except OSError:
                    pass
                return oud
        except ValueError:
            stale = True
    if not p.exists() or stale:
        if not (root / "world.json").exists():
            raise HTTPException(404)
        rd = gf.routes_dir() / (gf.read_meta(slug).get("rit") or slug)
        pc = rd / "places.json"
        if rd.exists() and not pc.exists():
            try:
                osm3d.fetch_places(gf.load_route(slug), cache=pc)
            except Exception as exc:
                print("Plaatsnamen voor de kaart overgeslagen:", exc)
        try:
            return kaart.build_map2d(root, osm_cache=rd / "osm3d.json", places_cache=pc)
        except OSError:
            return kaart.build_map2d(root, write=False, osm_cache=rd / "osm3d.json", places_cache=pc)
    return FileResponse(p, media_type="application/json", headers={"Cache-Control": "no-cache"})


@app.get("/worlds/{slug}/dek.json")
def world_dek(slug: str):
    """Waar de weg van de route geen asfalt is (wegdek.py). Voor een trainingsrit: het hele wegennet van het gebied."""
    root = world_root(slug)
    if not (root / "world.json").exists():
        raise HTTPException(404)
    rd = gf.routes_dir() / (gf.read_meta(slug).get("rit") or slug)
    return wegdek.van_wereld(root, rd / "osm3d.json")


@app.get("/worlds/{slug}/{name}")
def world_file(slug: str, name: str):
    """Foto-texturen (road.jpg, grass.jpg) en de verre omgeving (far.glb)."""
    if name == "keuzes.json":
        p = world_root(slug) / name
        if not p.is_file():
            raise HTTPException(404)
        return FileResponse(p, media_type="application/json", headers={"Cache-Control": "no-cache"})
    if name not in (
        "contact.png",
        "road.jpg",
        "grass.jpg",
        "far.glb",
        "verte.pts",
        "far_ortho.jpg",
        "Ombra.png",
    ) and not re.fullmatch(r"far_\d_\d\.jpg", name):
        raise HTTPException(404)
    p = world_root(slug) / name
    if not p.exists():
        raise HTTPException(404)
    return FileResponse(p, media_type=_mime(name), headers={"Cache-Control": "max-age=3600"})


@app.get("/api3d/routes/{slug}")
def route_profile(slug: str):
    return gf.route_detail(slug)


app.mount("/static3d", StaticFiles(directory=WEB), name="static3d")


@app.get("/")
def index():
    return FileResponse(WEB / "index.html")
