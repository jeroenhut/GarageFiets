"""Wereld bouwen voor een route uit de Garagefiets-bibliotheek (draait op de pc)."""

from __future__ import annotations

import json
import shutil
import subprocess
import time
import traceback
from pathlib import Path


from app import config, logboek

from . import elevation, klok, osm3d
from .dem import DEM, Hoogtemodel
from .world import build_world


def worlds_dir() -> Path:
    d = config.library() / "worlds"
    d.mkdir(parents=True, exist_ok=True)
    return d


_LAST_STATUS: dict[str, dict] = {}


def status(slug: str) -> dict:
    """Voortgang lezen. Op de NAS kan het bestand heel even op slot zitten terwijl de bouw het
    vervangt (Windows: Toegang geweigerd): dan kort opnieuw proberen, anders de vorige stand."""
    p = worlds_dir() / slug / "status.json"
    for i in range(4):
        try:
            st = json.loads(p.read_text("utf-8"))
            _LAST_STATUS[slug] = st
            return st
        except FileNotFoundError:
            return {}
        except (PermissionError, json.JSONDecodeError, OSError):
            time.sleep(0.05 * (i + 1))
    return dict(_LAST_STATUS.get(slug, {}))


def set_status(slug: str, **kw):
    """Voortgang bijwerken. Mag de bouw nooit laten mislukken (netwerkschijf even bezet, enz.)."""
    # de stand in het geheugen is leidend: ook als het bestand op de NAS op slot zit, loopt de voortgang door
    s = dict(_LAST_STATUS.get(slug) or status(slug))
    s.update(kw, updated=time.time())
    _LAST_STATUS[slug] = s
    logboek.bouw(slug, s)
    p = worlds_dir() / slug / "status.json"
    try:
        config.write_json(p, s)
    except Exception as e:
        try:  # bestand blijft op slot (NAS): weghalen en opnieuw schrijven
            p.unlink(missing_ok=True)
            p.write_text(json.dumps(s, ensure_ascii=False), "utf-8")
        except Exception:
            if not _LAST_STATUS.get("_warned"):
                print("Voortgang kan even niet naar de NAS (de bouw gaat gewoon door):", e)
                _LAST_STATUS["_warned"] = True


def improve_elevation(slug: str, route, routes_dir: Path, dem, elements):
    """Beter hoogteprofiel en terugschrijven naar de route: dan rijdt ook de videoversie ermee."""
    d = routes_dir / slug
    meta_p = d / "meta.json"
    meta = json.loads(meta_p.read_text("utf-8")) if meta_p.exists() else {}
    if meta.get("elevation", {}).get("versie") == elevation.VERSION:
        return route
    if not (d / "route.orig.gpx").exists() and (d / "route.gpx").exists():
        (d / "route.orig.gpx").write_bytes((d / "route.gpx").read_bytes())
    local = elevation.LocalDTM(config.library() / "dem")
    new, rep = elevation.refine(route, dem=dem, local=local, elements=elements)
    (d / "route.gpx").write_text(new.to_gpx(), "utf-8")
    meta.update(climb=rep["klim_na"], elevation={**rep, "versie": elevation.VERSION})
    config.write_json(meta_p, meta)
    print("Hoogteprofiel:", rep)
    return new


def route_punten(route, stap=60.0):
    """Punten langs de route, dicht genoeg om geen gebouwen te missen."""
    r = route.resample(stap)
    return r.lat, r.lon


def build(slug: str, route, routes_dir: Path, host: str, should_stop=lambda: False) -> dict:
    sh = config.shared()
    out = worlds_dir() / slug

    klok.begin()

    def prog(stage, f):
        klok.stap(stage)
        set_status(slug, state="building", host=host, stage=stage, pct=round(100 * f, 1))

    try:
        prog("OpenStreetMap ophalen", 0.0)
        elements = osm3d.fetch_corridor(
            route,
            cache=routes_dir / slug / "osm3d.json",
            progress=lambda i, n, tekst: prog(
                tekst or f"OpenStreetMap ophalen ({min(i + 1, n)} van {n})", 0.1 * i / max(n, 1)
            ),
        )
        gebouwen, verslag = [], {}
        if sh.get("world3d", {}).get("gebouwen3d", True):
            from . import gebouwdata

            try:
                gebouwen, verslag = gebouwdata.verzamel(
                    *route_punten(route),
                    cache=config.image_cache() / "gebouwen",
                    map_=config.library() / "gebouwen",
                    voortgang=lambda tekst, f: prog(tekst, 0.1 + 0.2 * f),
                    stop=should_stop,
                )
            except Exception as e:
                traceback.print_exc()
                verslag = {"bronnen": [], "fouten": {"algemeen": str(e)[:200]}}
        dem = Hoogtemodel(config.image_cache() / "dem")
        prog("Hoogteprofiel verbeteren", 0.3)
        try:
            if not getattr(route, "vast", False):  # een trainingsgebied heeft zijn hoogtes al (gebied.py)
                route = improve_elevation(slug, route, routes_dir, dem, elements)
        except Exception as e:
            print("Hoogteprofiel verbeteren mislukt, houd het oude:", e)
        prog("Materialen (eenmalig)", 0.44)
        try:
            from . import assets

            assets.ensure(progress=lambda i, n: prog(f"Materialen downloaden ({i}/{n}, eenmalig)", 0.44))
            from . import models

            models.ensure(progress=lambda i, n: prog(f"3D-modellen downloaden ({i}/{n}, eenmalig)", 0.44))
        except Exception as e:
            print("Materialen downloaden mislukt (getekende versie blijft):", e)
        far_dem = DEM(config.image_cache() / "dem", z=11)
        w3 = sh.get("world3d", {})
        ortho = None
        if w3.get("ortho", True):
            from .ortho import Ortho

            ortho = Ortho(config.image_cache() / "ortho")
        stats = build_world(
            route,
            out,
            dem=dem,
            elements=elements,
            far_dem=far_dem,
            ortho=ortho,
            gebouwen=gebouwen,
            progress=lambda st, f: prog(st, 0.45 + 0.55 * f),
        )
        stats["gebouwbronnen"] = verslag
        stats["hoogtebron"] = dem.bron + (
            f" (AHN niet bereikt: {dem.ahn.fout})" if dem.ahn.fout and not dem.fijn else ""
        )
        try:  # kaartlaag voor de ronde minimap
            prog("Kaart voor de minimap", 0.99)
            from . import kaart

            pc = routes_dir / slug / "places.json"
            try:
                osm3d.fetch_places(route, cache=pc)
            except Exception as exc:
                print("Plaatsnamen voor de kaart overgeslagen:", exc)
            kaart.build_map2d(out, osm_cache=routes_dir / slug / "osm3d.json", places_cache=pc)
        except Exception as exc:
            print("Minimapkaart overgeslagen:", exc)
        # Tegels comprimeren (meshopt) als Node.js er is; de speler kan ook de gewone GLB-tegels lezen.
        node = shutil.which("node")
        if node and w3.get("meshopt", True):
            try:
                prog("Kaarttegels comprimeren", 0.995)
                subprocess.run([node, str(config.ROOT / "tools" / "compress.mjs"), str(out)], check=True, timeout=900)
                stats["meshopt"] = True
            except (OSError, subprocess.SubprocessError) as exc:
                print("Compressie overgeslagen, gebruik de gewone GLB-tegels", exc)
        stats["tijden"] = klok.overzicht()
        for regel in klok.tekst(stats["tijden"]):
            print(regel)
        set_status(slug, state="done", stage="klaar", pct=100, stats=stats, built=time.time(), error=None)
    except Exception as e:
        traceback.print_exc()
        set_status(slug, state="error", stage="fout", error=str(e))
        raise
    return stats
