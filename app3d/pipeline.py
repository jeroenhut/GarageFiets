"""Wereld bouwen voor een route uit de Garagefiets-bibliotheek (draait op de pc)."""

from __future__ import annotations

import json
import math
import os
import shutil
import socket
import subprocess
import threading
import time
import traceback
from contextlib import contextmanager
from contextvars import ContextVar
from pathlib import Path

import numpy as np

from app import config, logboek

from . import elevation, hergebruik, klok, osm3d, poort, wegdek
from .dem import DEM, Hoogtemodel
from .world import build_world


def worlds_dir() -> Path:
    return config.zorg_voor(config.library() / "worlds")


_LAST_STATUS: dict[str, dict] = {}


_overzicht: ContextVar[dict | None] = ContextVar("overzicht", default=None)


@contextmanager
def overzicht():
    """Binnen dit blok wordt elk bestand op de NAS hooguit één keer bekeken. Voor schermen die alle gebieden tegelijk laten
    zien; elke nieuwe vraag begint weer met verse gegevens."""
    oud = _overzicht.set({})
    try:
        yield
    finally:
        _overzicht.reset(oud)


def eenmaal(sleutel, haal):
    """Uitkomst van `haal()`, binnen een overzicht maar één keer opgevraagd."""
    k = _overzicht.get()
    if k is None:
        return haal()
    if sleutel not in k:
        k[sleutel] = haal()
    return k[sleutel]


def status(slug: str) -> dict:
    """Voortgang van de bouw van een wereld; leeg als er nooit gebouwd is."""
    return dict(eenmaal(("status", slug), lambda: _status(slug)))


def _status(slug: str) -> dict:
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


def bezig(s: dict) -> bool:
    """Staat deze wereld in de wachtrij, of wordt hij nu gebouwd?"""
    return s.get("state") == "queued" or (s.get("state") == "building" and time.time() - s.get("updated", 0) < 120)


def heel(slug: str, s: dict | None = None) -> bool:
    """Kun je in deze wereld rijden? Ja als hij klaar is, en ook als hij opnieuw gebouwd wordt terwijl hij al klaar was: de
    nieuwe komt pas op zijn plek als hij af is (zie neerzetten)."""
    s = status(slug) if s is None else s
    if s.get("state") != "done" and not s.get("heel"):
        return False
    return eenmaal(("wereld", slug), (worlds_dir() / slug / "world.json").is_file)


def inplannen(slug: str) -> dict:
    """In de wachtrij; builder.py pakt hem op, op deze computer of op een andere."""
    s = status(slug)
    set_status(
        slug,
        state="queued",
        host=None,
        error=None,
        pct=0,
        stage="in wachtrij" if config.local()["render_here"] else "wacht op de pc",
        heel=s.get("state") == "done" or bool(s.get("heel")),
        gepland=time.time(),
    )
    return status(slug)


def _volhouden(doe, *a):
    """Op een netwerkschijf is een bestand soms even bezet (iemand leest het net). Dan kort wachten en nog eens."""
    for i in range(12):
        try:
            return doe(*a)
        except PermissionError:
            if i == 11:
                raise
            time.sleep(0.25 * (i + 1))


MERK = ".wissel"  # staat in de map van een wereld zolang de oude en de nieuwe versie omwisselen
VERS = 180  # s: zo lang geldt een wissel als bezig; daarna mag een ander hem afmaken
_wissel_slot = threading.RLock()


class WordtVernieuwd(FileNotFoundError):
    """Een andere computer zet net een nieuwe versie van deze wereld neer."""


def neerzetten(van: Path, naar: Path):
    """De gebouwde wereld van deze computer naar de bibliotheek. Eerst alles ernaast, dan omwisselen. Tot dat moment staat
    de vorige wereld er nog en kun je erin rijden.

    Omwisselen is een rij kleine stappen. Valt de NAS daar tussenin weg, of gaat de pc uit, dan zou de helft oud en de helft
    nieuw zijn. Daarom komt er eerst een merkteken te staan: vanaf dan is de nieuwe versie compleet aanwezig, en maakt
    `afmaken` de wissel later af. Alles wat een wereld opent, roept dat eerst aan (15.18.2)."""
    from concurrent.futures import ThreadPoolExecutor

    from app import system

    with _wissel_slot:
        afmaken(
            naar.name, naar, wacht=VERS + 10
        )  # is een vorige keer blijven steken? Dan eerst dat, anders gooien we de helft weg
        nieuw, oud = naar / ".nieuw", naar / ".oud"
        for d in (nieuw, oud):
            shutil.rmtree(d, ignore_errors=True)
        codes = hergebruik.vingers(van)
        verwijs = hergebruik.Verwijzer(naar, codes)
        (van / hergebruik.VINGERS).write_text(json.dumps(codes, separators=(",", ":")), "utf-8")
        paren = []
        for p in van.rglob("*"):
            doel = nieuw / p.relative_to(van)
            if p.is_dir():
                doel.mkdir(parents=True, exist_ok=True)
            else:
                doel.parent.mkdir(parents=True, exist_ok=True)
                paren.append((p, doel))
        with ThreadPoolExecutor(8) as pool:
            list(pool.map(lambda q: verwijs(*q) or _volhouden(shutil.copyfile, *q), paren))
        if verwijs.aantal:
            print(f"{naar.name}: {verwijs.aantal} van de {len(codes)} tegelbestanden waren gelijk gebleven")
        config.write_json(naar / MERK, dict(host=socket.gethostname(), app=system.version(), tijd=time.time()))
        for keer in range(3):  # een NAS die even hapert
            try:
                return _wissel(naar)
            except OSError:
                if keer == 2:
                    try:
                        os.utime(naar / MERK, (0, 0))  # we geven het op: wie de wereld opent, mag het meteen afmaken
                    except OSError:
                        pass
                    raise
                time.sleep(5)


def _wissel(naar: Path):
    """Zet alles uit .nieuw op zijn plek. Kan op elk punt afbreken en later gewoon opnieuw beginnen."""
    nieuw, oud, merk = naar / ".nieuw", naar / ".oud", naar / MERK
    oud.mkdir(parents=True, exist_ok=True)
    laatst = ("net.json", "world.json")  # die twee horen bij elkaar en gaan vlak na elkaar om
    over = (
        sorted(nieuw.iterdir(), key=lambda p: laatst.index(p.name) if p.name in laatst else -1)
        if nieuw.is_dir()
        else []
    )
    for p in over:
        os.utime(merk, (time.time(),) * 2)  # nog bezig
        doel = naar / p.name
        if p.is_dir() and doel.exists():
            try:
                _volhouden(doel.rename, oud / p.name)
            except OSError:  # de oude map blijft bezet: dan bestand voor bestand eroverheen
                shutil.copytree(p, doel, dirs_exist_ok=True, copy_function=hergebruik.kopieer)
                continue
        _volhouden(p.replace, doel)
    merk.unlink(missing_ok=True)
    for d in (nieuw, oud):
        shutil.rmtree(d, ignore_errors=True)


def afmaken(slug: str, map_: Path | None = None, wacht: float = 0.0) -> bool:
    """Maakt een blijven steken wissel van een wereld af. Geeft True als er iets te doen was. Is een andere computer of het
    bouwprogramma er net mee bezig, dan wachten we hooguit `wacht` seconden, en volgt WordtVernieuwd."""
    naar = map_ or worlds_dir() / slug
    merk = naar / MERK
    if not merk.is_file():
        return False
    eind = time.monotonic() + wacht
    with _wissel_slot:
        while True:
            try:
                bezig_ = abs(time.time() - merk.stat().st_mtime) < VERS
            except FileNotFoundError:  # de ander is klaar
                return False
            if not bezig_:
                break
            if time.monotonic() >= eind:
                raise WordtVernieuwd("Deze wereld wordt net vernieuwd. Probeer het over een paar minuten nog eens.")
            time.sleep(0.5)
        info = config.read_json_retry(merk, {})
        _wissel(naar)
    print(f"{slug}: het neerzetten van de nieuwe wereld was onderbroken en is nu afgemaakt")
    s = status(slug)
    if s and s.get("state") != "done" and s.get("state") != "queued":
        set_status(
            slug, state="done", stage="klaar", pct=100, error=None, heel=True, app=info.get("app"), built=time.time()
        )
    return True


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


def _vooruit(route, dem, ortho):
    """Hoogtes en luchtfoto's langs de route alvast ophalen, zodat het rekenen straks niet op internet wacht. Lukt iets niet,
    dan haalt de bouw het later zelf."""
    from .world import CORRIDOR, TILE

    lat, lon = (np.asarray(v, float) for v in route_punten(route, 100.0))
    m, k = 111320.0, 111320.0 * math.cos(math.radians(float(lat[0])))
    dz, dx = (v.ravel() for v in np.meshgrid(*[np.linspace(-CORRIDOR, CORRIDOR, 7)] * 2))
    dem.sample((lat[:, None] + dz / m).ravel(), (lon[:, None] + dx / k).ravel())
    if ortho is not None:
        x, z = ((lon[:, None] - lon[0]) * k + dx).ravel(), ((lat[:, None] - lat[0]) * m + dz).ravel()
        vak = np.unique(np.floor(np.stack([x, z], 1) / TILE), axis=0) * TILE
        hoek = lambda x, z: (lat[0] + z / m, lon[0] + x / k)
        draad = ortho.vooruit([(hoek(x, z), hoek(x + TILE, z + TILE)) for x, z in vak.tolist()], TILE / 1024)
        if draad:
            draad.join(900)
        ortho.vooraf = True


def _ophalen(slug: str, route, routes_dir: Path, w3: dict, prog, should_stop) -> dict:
    """Alles wat van internet komt. Wat er al is, komt van de eigen schijf en is zo klaar."""
    prog("OpenStreetMap ophalen", 0.0)
    elements = osm3d.fetch_corridor(
        route,
        cache=routes_dir / slug / "osm3d.json",
        progress=lambda i, n, tekst: prog(
            tekst or f"OpenStreetMap ophalen ({min(i + 1, n)} van {n})", 0.1 * i / max(n, 1)
        ),
    )
    gebouwen, verslag = [], {}
    if w3.get("gebouwen3d", True):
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
    ortho = None
    if w3.get("ortho", True):
        from .ortho import Ortho

        ortho = Ortho(config.image_cache() / "ortho")
    if not (worlds_dir() / slug / hergebruik.FOTOS).is_file():  # anders is alles er al, van de vorige keer
        prog("Hoogtes en luchtfoto's ophalen", 0.35)
        try:
            _vooruit(route, dem, ortho)
        except Exception as e:
            print("Vooruit ophalen lukte niet helemaal, het bouwen haalt de rest:", e)
    prog("Materialen (eenmalig)", 0.44)
    try:
        from . import assets, models

        with poort.door("materialen", 1):
            assets.ensure(progress=lambda i, n: prog(f"Materialen downloaden ({i}/{n}, eenmalig)", 0.44))
            models.ensure(progress=lambda i, n: prog(f"3D-modellen downloaden ({i}/{n}, eenmalig)", 0.44))
    except Exception as e:
        print("Materialen downloaden mislukt (getekende versie blijft):", e)
    pc = routes_dir / slug / "places.json"
    try:
        osm3d.fetch_places(route, cache=pc)
    except Exception as exc:
        print("Plaatsnamen voor de kaart overgeslagen:", exc)
    return dict(route=route, elements=elements, gebouwen=gebouwen, verslag=verslag, dem=dem, ortho=ortho)


def build(slug: str, route, routes_dir: Path, host: str, should_stop=lambda: False) -> dict:
    """Eén bouw van begin tot eind; de stappen staan in docs/ARCHITECTUUR.md §3. Bouwt op de eigen schijf en zet de
    wereld pas in de bibliotheek als alles af is, zodat een afgebroken bouw de oude wereld niet stukmaakt. Er kunnen meer
    bouwen tegelijk lopen; poort.py verdeelt het ophalen en het rekenen."""
    # Bouwen op de eigen schijf; pas als alles af is naar de bibliotheek (die vaak op een netwerkschijf staat).
    out = config.LOCAL_FILE.parent / "bouwen" / slug
    shutil.rmtree(out, ignore_errors=True)
    out.mkdir(parents=True, exist_ok=True)
    if (worlds_dir() / slug / "cache").is_dir():
        shutil.copytree(worlds_dir() / slug / "cache", out / "cache", dirs_exist_ok=True)
    if (
        routes_dir / slug / "net.json"
    ).is_file():  # trainingsgebied: dit wegennet hoort bij deze wereld (gebied.net_pad)
        shutil.copyfile(routes_dir / slug / "net.json", out / "net.json")

    klok.begin()
    w3 = config.shared().get("world3d", {})

    def prog(stage, f):
        klok.stap(stage)
        set_status(slug, state="building", host=host, stage=stage, pct=round(100 * f, 1))

    def wacht(op, f):
        klok.stap(None)  # wachten telt niet als bouwtijd
        set_status(slug, state="building", host=host, stage=f"wacht op {op}", pct=round(100 * f, 1))

    try:
        with poort.door("ophalen", poort.OPHALEN, wacht=lambda: wacht("zijn beurt om gegevens op te halen", 0)):
            q = _ophalen(slug, route, routes_dir, w3, prog, should_stop)
        with poort.door(
            "rekenen", poort.rekenen(), poort.PER_BOUW, lambda: wacht("rekenruimte, alles is opgehaald", 0.44)
        ):
            stats = _rekenen(slug, routes_dir, out, q, w3, prog)
        stats["tijden"] = klok.overzicht()
        for regel in klok.tekst(stats["tijden"]):
            print(regel)
        from app import system

        klaar = dict(stats=stats, built=time.time(), error=None, heel=True, app=system.version())
        set_status(slug, state="done", stage="klaar", pct=100, **klaar)
    except Exception as e:
        traceback.print_exc()
        set_status(slug, state="error", stage="fout", error=str(e))
        raise
    finally:
        shutil.rmtree(out, ignore_errors=True)
    return stats


def _rekenen(slug: str, routes_dir: Path, out: Path, q: dict, w3: dict, prog) -> dict:
    """Van opgehaalde gegevens (_ophalen) naar een wereld in de bibliotheek. Geeft de tellingen terug."""
    dem = q["dem"]
    stats = build_world(
        q["route"],
        out,
        dem=dem,
        elements=q["elements"],
        far_dem=DEM(config.image_cache() / "dem", z=11),
        ortho=q["ortho"],
        gebouwen=q["gebouwen"],
        vorige=worlds_dir() / slug,
        progress=lambda st, f: prog(st, 0.45 + 0.55 * f),
    )
    stats["gebouwbronnen"] = q["verslag"]
    stats["hoogtebron"] = dem.bron + (f" (AHN niet bereikt: {dem.ahn.fout})" if dem.ahn.fout and not dem.fijn else "")
    try:  # kaartlaag voor de ronde minimap
        prog("Kaart voor de minimap", 0.99)
        from . import kaart

        d = routes_dir / slug
        kaart.build_map2d(out, osm_cache=d / "osm3d.json", places_cache=d / "places.json")
    except Exception as exc:
        print("Minimapkaart overgeslagen:", exc)
    try:
        wegdek.van_wereld(out, routes_dir / slug / "osm3d.json", vers=True)
    except Exception as exc:
        print("Wegdek van de route overgeslagen:", exc)
    # Tegels comprimeren (meshopt) als Node.js er is; de speler kan ook de gewone GLB-tegels lezen.
    node = shutil.which("node")
    if node and w3.get("meshopt", True):
        try:
            prog("Kaarttegels comprimeren", 0.995)
            subprocess.run([node, str(config.ROOT / "tools" / "compress.mjs"), str(out)], check=True, timeout=900)
            stats["meshopt"] = True
        except (OSError, subprocess.SubprocessError) as exc:
            print("Compressie overgeslagen, gebruik de gewone GLB-tegels", exc)
    prog("Wereld klaarzetten", 0.998)
    neerzetten(out, worlds_dir() / slug)
    return stats
