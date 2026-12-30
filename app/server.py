"""Kern-API onder /gf: instellingen, routes (GPX, tekenen, generator), wereld-bouwwachtrij, rit via de
trainer (websocket), ritopslag, FIT-export, Strava en intervals.icu. Wordt gemount door app3d.server."""

from __future__ import annotations

import asyncio
import base64
import json
import re
import shutil
import socket
import time
import traceback
from pathlib import Path

import httpx
import numpy as np
from fastapi import FastAPI, File, HTTPException, Request, UploadFile, WebSocket, WebSocketDisconnect
from fastapi.responses import FileResponse, HTMLResponse, JSONResponse, RedirectResponse
from pydantic import BaseModel

from . import config, logboek, opname, strava, system, training
from .bijsturen import Bijsturen
from . import standaard
from . import workout as wo
from .erg import Wacht
from . import generator as gen
from .fitfile import Sample
from .physics import A_BRAKE, TIRES, Bike, corner_profile, lucht_dichtheid, step, tire_factor, wind_watts
from .reserve import Reserve
from .route import Route, route_from_coords, route_from_gpx
from .trainer import FTMSTrainer, HeartRateMonitor, SimTrainer
from .terrain import Shelter, Surface, compute_shelter, compute_surface, fetch_osm
from .weather import Wind

ROOT = config.ROOT
HOST = socket.gethostname()

app = FastAPI(title="Garagefiets")


@app.exception_handler(config.GeenBibliotheek)
def geen_bibliotheek(_vraag, e):
    return JSONResponse({"detail": str(e)}, 503)


def routes_dir() -> Path:
    return config.library() / "routes"


def rides_dir() -> Path:
    return config.library() / "rides"


def safe(name: str) -> str:
    if not re.fullmatch(r"[A-Za-z0-9._-]+", name):
        raise HTTPException(400, "Ongeldige naam")
    return name


def slugify(name: str) -> str:
    s = re.sub(r"[^a-z0-9]+", "-", name.lower()).strip("-")
    return s or f"route-{int(time.time())}"


# Bundled ride is read from the application folder. The NAS library stays separate.
EUROPA_SLUGS = {f"eu-{n}-v1": n for n in ("marktdorp", "veldzoom", "bergweide", "sierra")}


def route_input(slug: str) -> Path:
    """Map met route.gpx en meta.json. De ingebouwde proefritten staan in het programma zelf."""
    if slug in EUROPA_SLUGS:
        return ROOT / "europa" / EUROPA_SLUGS[slug] / "route"
    return routes_dir() / safe(slug)


def read_meta(slug: str) -> dict:
    p = route_input(slug) / "meta.json"
    return config.read_json_retry(p, {})


def write_meta(slug: str, **kw) -> dict:
    m = read_meta(slug)
    m.update(kw)
    config.write_json(routes_dir() / slug / "meta.json", m)
    return m


def load_route(slug: str) -> Route:
    p = route_input(slug) / "route.gpx"
    if not p.exists():
        raise HTTPException(404, "Route niet gevonden")
    return route_from_gpx(p.read_text("utf-8"), read_meta(slug).get("name", slug))


def riding_route(slug):
    """De route zoals je hem fietst: met het hoogteprofiel van de gebouwde 3D-wereld (als die er is)."""
    from app3d import gebied
    from app3d.profiel import for_ride

    if gebied.is_rit(safe(slug)):
        try:
            return gebied.rit_route(slug)
        except FileNotFoundError:  # het gebied is nog niet gebouwd: alleen het profiel uit het wegennet
            return load_route(slug)
    rt = load_route(slug)
    folder = route_input(slug).parent / "world" if slug in EUROPA_SLUGS else config.library() / "worlds" / safe(slug)
    return for_ride(rt, folder / "world.json")


# ------------------------------------------------------------------ instellingen


@app.get("/api/config")
def get_config():
    return config.save()


@app.post("/api/config")
def set_config(body: dict):
    try:
        return config.save(body.get("local"), body.get("shared"))
    except OSError as e:
        raise HTTPException(400, f"Map niet bereikbaar: {e}")


# ------------------------------------------------------------------ routes bouwen


class RouteReq(BaseModel):
    points: list[list[float]]
    profile: str | None = None


@app.post("/api/brouter")
async def brouter(req: RouteReq):
    """Laat BRouter een fietsroute zoeken langs de punten die de gebruiker op de kaart zette."""
    if len(req.points) < 2:
        raise HTTPException(400, "Minstens twee punten nodig")
    profile = req.profile or config.shared()["brouter_profile"]
    lonlats = "|".join(f"{p[0]:.6f},{p[1]:.6f}" for p in req.points)
    async with httpx.AsyncClient(timeout=60) as c:
        r = await c.get(
            "https://brouter.de/brouter",
            params={"lonlats": lonlats, "profile": profile, "alternativeidx": 0, "format": "geojson"},
        )
    if r.status_code != 200:
        raise HTTPException(502, f"BRouter: {r.text[:200]}")
    coords = r.json()["features"][0]["geometry"]["coordinates"]
    rt = route_from_coords(coords)
    climb = float(sum(max(0, b - a) for a, b in zip(rt.ele[:-1], rt.ele[1:])))
    return {"coords": coords, "length": rt.length, "climb": round(climb)}


class GenReq(BaseModel):
    lon: float
    lat: float
    km: float = 40
    profile: str | None = None


@app.post("/api/generate")
async def generate(req: GenReq):
    """Rondjes in 8 richtingen, gesorteerd op lengte en zo weinig mogelijk heen-en-weer."""
    prof = req.profile or config.shared()["brouter_profile"]
    try:
        res = await asyncio.to_thread(gen.generate_loops, req.lat, req.lon, req.km, prof)
    except Exception as e:
        raise HTTPException(502, f"Genereren mislukt: {e}")
    if not res:
        raise HTTPException(502, "Geen rondjes gevonden (BRouter bereikbaar?)")
    return {"candidates": res}


@app.get("/api/climbs")
def climbs():
    return gen.CLIMBS


@app.post("/api/climbs/{cid}")
async def climb(cid: str, profile: str | None = None):
    """Een bekende klim uit de lijst als route, met lengte en gemiddelde helling."""
    c = next((x for x in gen.CLIMBS if x["id"] == cid), None)
    if not c:
        raise HTTPException(404)
    try:
        coords = await asyncio.to_thread(gen.climb_route, c, profile or config.shared()["brouter_profile"])
    except Exception as e:
        raise HTTPException(502, f"Klim opzoeken mislukt: {e}")
    rt = route_from_coords(coords)
    climb_m = float(sum(max(0, b - a) for a, b in zip(rt.ele[:-1], rt.ele[1:])))
    return {
        "name": c["name"],
        "coords": coords,
        "length": rt.length,
        "climb": round(climb_m),
        "grade": round(100 * climb_m / max(rt.length, 1), 1),
    }


class SegReq(BaseModel):
    segment: str


@app.post("/api/strava/segment")
async def strava_segment(req: SegReq):
    """Een Strava-segment als route. Alleen met een gekoppeld Strava-account."""
    if not strava.connected():
        raise HTTPException(400, "Koppel eerst Strava bij Instellingen")
    try:
        seg = await asyncio.to_thread(strava.get_segment, req.segment)
        coords = await asyncio.to_thread(gen.segment_route, seg["polyline"], config.shared()["brouter_profile"])
    except Exception as e:
        raise HTTPException(502, f"Segment ophalen mislukt: {e}")
    rt = route_from_coords(coords)
    return {"name": seg["name"], "coords": coords, "length": rt.length}


class SaveReq(BaseModel):
    name: str
    coords: list[list[float]]


@app.post("/api/routes")
def save_route(req: SaveReq):
    return _store(route_from_coords(req.coords, req.name))


@app.post("/api/routes/import")
async def import_gpx(file: UploadFile = File(...)):
    text = (await file.read()).decode("utf-8", errors="replace")
    try:
        rt = route_from_gpx(text, Path(file.filename or "route").stem)
    except Exception as e:
        raise HTTPException(400, f"GPX niet leesbaar: {e}")
    return _store(rt)


def _store(rt: Route) -> dict:
    """Bewaart een route in de bibliotheek onder een vrije mapnaam (naam, naam-2, ...)."""
    slug = base = slugify(rt.name)
    k = 2
    while (routes_dir() / slug).exists() or slug in EUROPA_SLUGS:
        slug = f"{base}-{k}"
        k += 1
    (routes_dir() / slug).mkdir(parents=True)
    (routes_dir() / slug / "route.gpx").write_text(rt.to_gpx(), "utf-8")
    climb = float(sum(max(0, b - a) for a, b in zip(rt.ele[:-1], rt.ele[1:])))
    write_meta(slug, name=rt.name, length=rt.length, climb=round(climb), created=time.time())
    return {"slug": slug, **read_meta(slug)}


@app.get("/api/routes")
def list_routes():
    """Alle routes in de bibliotheek, de laatst gewijzigde bovenaan."""
    uit = []
    for d in routes_dir().iterdir():
        try:  # een route kan net weggehaald of vernieuwd worden
            if (d / "route.gpx").exists():
                uit.append((d.stat().st_mtime, dict(read_meta(d.name), slug=d.name)))
        except OSError:
            continue
    return [m for _, m in sorted(uit, key=lambda q: q[0], reverse=True)]


@app.get("/api/routes/{slug}")
def route_detail(slug: str):
    rt = riding_route(slug)
    return {"slug": slug, **read_meta(slug), "profile": rt.to_dict(step=10)}


@app.delete("/api/routes/{slug}")
def delete_route(slug: str):
    d = routes_dir() / safe(slug)
    if d.exists():
        shutil.rmtree(d)
    return {"ok": True}


@app.get("/api/routes/{slug}/gpx")
def route_gpx(slug: str):
    return FileResponse(routes_dir() / safe(slug) / "route.gpx", filename=f"{slug}.gpx")


# ------------------------------------------------------------------ beschutting (wind)


def load_shelter(slug: str) -> dict | None:
    p = route_input(slug) / "shelter.json"
    try:
        return json.loads(p.read_text("utf-8"))
    except (FileNotFoundError, json.JSONDecodeError):
        return None


def ensure_shelter(slug: str, rt: Route) -> dict | None:
    """Beschutting uit OpenStreetMap ophalen (eenmalig per route)."""
    d = load_shelter(slug)
    if d is not None and "surface" in d:
        return d
    try:
        from app3d import gebied

        els = gebied.osm_elementen(slug) or fetch_osm(rt)
        d = compute_shelter(rt, els)
        d["surface"] = compute_surface(rt, els)  # wegdek: klinkers, grind, kasseien...
        config.write_json(routes_dir() / slug / "shelter.json", d)
        return d
    except Exception as e:
        print("Beschutting ophalen mislukt:", e)
        return None


# ------------------------------------------------------------------ renderwachtrij


def active_bike(sh: dict, bike_id: str | None = None) -> dict:
    bikes = sh.get("bikes") or []
    b = next((x for x in bikes if x.get("id") == (bike_id or sh.get("bike_id"))), None) or (bikes[0] if bikes else None)
    return b or {"id": "race", "name": "Fiets", "weight": float(sh["bike_kg"]), "cda": float(sh["cda"]), "tire": "race"}


def fiets_kg(sh: dict, b: dict) -> float:
    """De fiets met alles wat je aan en bij je hebt."""
    return float(b["weight"]) + float(sh.get("bagage_kg") or 0)


# ------------------------------------------------------------------ onderhoud


@app.get("/api/system")
def system_info():
    return system.info()


@app.post("/api/system/autostart")
def system_autostart(on: bool = True):
    try:
        return {"autostart": system.set_autostart(on)}
    except Exception as e:
        raise HTTPException(500, f"Automatisch starten instellen mislukt: {e}")


@app.post("/api/system/update")
def system_update():
    up = system.find_update()
    if not up:
        raise HTTPException(400, "Geen nieuwere versie gevonden in de map 'updates' van je bibliotheek")
    v = system.apply_update(up["file"])
    system.restart_later()
    return {"version": v, "restarting": True}


# ------------------------------------------------------------------ 3D-model fietser


# ------------------------------------------------------------------ eigen video


# ------------------------------------------------------------------ workouts


def workouts_dir() -> Path:
    d = config.library() / "workouts"
    d.mkdir(parents=True, exist_ok=True)
    return d


@app.get("/api/workouts")
def list_workouts():
    """Alle trainingen: eigen bestanden, geplande trainingen van intervals.icu en de standaardtrainingen. Eén onleesbaar
    bestand of geen internet houdt de rest niet tegen."""
    ftp = float(config.shared()["athlete"]["ftp"])
    out, err = [], None
    for p in sorted(workouts_dir().iterdir()):
        if p.suffix.lower() in (".zwo", ".erg", ".mrc"):
            try:
                w = wo.parse_file(p.name, p.read_text("utf-8", errors="replace"), ftp)
                out.append({"source": "file", "id": p.name, "name": w.name, "duration": w.duration})
            except Exception as e:
                out.append({"source": "file", "id": p.name, "name": p.name, "error": str(e)})
    icu = config.shared()["intervals"]
    if icu["athlete_id"] and icu["api_key"]:
        try:
            for e in wo.icu_planned(icu["athlete_id"], icu["api_key"]):
                out.insert(
                    0,
                    {
                        "source": "icu",
                        "id": e["id"],
                        "name": e["name"],
                        "date": e["date"],
                        "duration": e.get("moving_time"),
                        "load": e.get("load"),
                    },
                )
        except Exception as e:
            err = f"intervals.icu: {e}"
    weg = config.shared().get("standaard_weg") or []
    out += standaard.lijst(weg)
    return {"workouts": out, "error": err, "standaard_weg": len(weg)}


@app.delete("/api/workouts/{source}/{wid}")
def delete_workout(source: str, wid: str):
    """Eigen bestand wissen, of een standaardtraining verbergen (die is terug te zetten)."""
    if source == "standaard" and standaard.training(wid):
        weg = config.shared().get("standaard_weg") or []
        config.save(None, {"standaard_weg": sorted({*weg, wid})})
    elif source == "file":
        p = workouts_dir() / Path(wid).name
        if not p.is_file():
            raise HTTPException(404, "Training niet gevonden")
        p.unlink()
    else:
        raise HTTPException(400, "Deze training komt uit intervals.icu; verwijder hem daar")
    return {"ok": True}


@app.post("/api/workouts/standaard")
def standaard_terug():
    """Alle verwijderde standaardtrainingen terugzetten."""
    config.save(None, {"standaard_weg": []})
    return {"ok": True}


@app.post("/api/workouts/upload")
async def upload_workout(file: UploadFile = File(...)):
    """Bewaart een workoutbestand, maar pas als het echt te lezen is."""
    name = Path(file.filename or "workout.zwo").name
    text = (await file.read()).decode("utf-8", errors="replace")
    try:
        w = wo.parse_file(name, text, float(config.shared()["athlete"]["ftp"]))
    except Exception as e:
        raise HTTPException(400, f"Workout niet leesbaar: {e}")
    (workouts_dir() / name).write_text(text, "utf-8")
    return {"source": "file", "id": name, "name": w.name, "duration": w.duration}


def load_workout(ref: dict) -> "wo.Workout":
    """Haalt een training op uit de bron die in `ref` staat: intervals.icu, standaard of een bestand."""
    ftp = float(config.shared()["athlete"]["ftp"])
    if ref.get("source") == "icu":
        icu = config.shared()["intervals"]
        return wo.icu_workout(icu["athlete_id"], icu["api_key"], ref["id"])
    if ref.get("source") == "standaard":
        if w := standaard.training(str(ref["id"])):
            return w
        raise HTTPException(404, "Training niet gevonden")
    p = workouts_dir() / Path(str(ref["id"])).name  # namen met spaties en haakjes mogen gewoon
    if not p.is_file():
        raise HTTPException(404, "Workout niet gevonden")
    return wo.parse_file(p.name, p.read_text("utf-8", errors="replace"), ftp)


# ------------------------------------------------------------------ sensoren


class Hub:
    """De verbonden sensoren: trainer en hartslagmeter. Er is er één voor het hele programma, zodat de verbinding blijft
    als je van scherm wisselt."""

    def __init__(self):
        self.trainer = SimTrainer()
        self.hr = HeartRateMonitor()

    async def connect_trainer(self, sim: bool):
        """Verbindt met de trainer. Lukt het niet, dan staat de simulator klaar; de rest van het programma hoeft dan
        niets te controleren."""
        await self.trainer.disconnect()
        if sim:
            self.trainer = SimTrainer()
            return {"ok": True, "status": "simulator"}
        t = FTMSTrainer(config.local()["trainer_name"])
        self.trainer = t
        try:
            ok = await t.connect()
        except Exception as e:
            t.status, ok = f"fout: {e}", False
        status = t.status
        if not ok:
            await t.disconnect()  # half verbonden houdt de trainer bezet voor de volgende poging
            self.trainer = SimTrainer()
        return {"ok": ok, "status": status}

    async def connect_hr(self):
        """Verbindt met de hartslagmeter. Zonder hartslag kun je gewoon rijden."""
        await self.hr.disconnect()
        self.hr = HeartRateMonitor(config.local()["hr_name"])
        try:
            ok = await self.hr.connect()
        except Exception as e:
            await self.hr.disconnect()  # half verbonden houdt de band bezet voor de volgende poging
            self.hr.status, ok = f"fout: {e}", False
        return {"ok": ok, "status": self.hr.status}

    def status(self):
        """Stand van beide sensoren voor het scherm."""
        t = self.trainer
        return {
            "trainer": t.status if not isinstance(t, SimTrainer) else "simulator",
            "sim": isinstance(t, SimTrainer),
            "trainer_kwijt": getattr(t, "kwijt", ""),
            "hr": self.hr.status,
            "hr_ok": self.hr.connected,
        }


HUB = Hub()
VAST = 50, 600  # W, grenzen voor vast vermogen zonder training


@app.post("/api/trainer/connect")
async def trainer_connect(sim: bool = False):
    return await HUB.connect_trainer(sim)


@app.post("/api/trainer/opnieuw")
async def trainer_opnieuw():
    """De knop bij *Trainer kwijt*: nog een kwartier proberen. Anders dan bij connect blijft de simulator hier buiten beeld;
    die zou midden in je rit voor je gaan trappen."""
    if isinstance(HUB.trainer, FTMSTrainer):
        HUB.trainer.zoek_opnieuw()
    return HUB.status()


@app.post("/api/hr/connect")
async def hr_connect():
    return await HUB.connect_hr()


@app.get("/api/sensors")
def sensors():
    return HUB.status()


# ------------------------------------------------------------------ rit opnemen


def _ride_title(name: str) -> str:
    return f"Garagefiets: {name}"


def _ride_desc(s: dict) -> str:
    """Omschrijving onder de rit op Strava en intervals.icu."""
    txt = (
        f"Virtuele rit ({s['distance'] / 1000:.1f} km, NP {s['np']:.0f} W"
        + (f", TSS {s['tss']:.0f}" if s.get("tss") else "")
        + ")."
    )
    if s.get("laps") and len(s["laps"]) > 1:
        txt += " Rondes: " + ", ".join(
            f"R{l['n']} {l['seconds'] // 60}:{l['seconds'] % 60:02d} {l['avg_power']} W" for l in s["laps"][:12]
        )
    return txt + " Gemaakt met Garagefiets."


def _upload_to(d: Path, target: str) -> dict:
    """Zet een rit op Strava of intervals.icu en onthoudt het resultaat bij de rit. De samenvatting wordt na het
    uploaden opnieuw gelezen, omdat een andere upload hem intussen kan hebben veranderd."""
    s = json.loads((d / "summary.json").read_text("utf-8"))
    if target == "strava":
        res = strava.upload(d / "ride.fit", _ride_title(s["name"]), _ride_desc(s))
    else:
        icu = config.shared()["intervals"]
        res = wo.icu_upload(icu["athlete_id"], icu["api_key"], d / "ride.fit", _ride_title(s["name"]), _ride_desc(s))
    s = json.loads((d / "summary.json").read_text("utf-8"))
    s[target] = res
    config.write_json(d / "summary.json", s)
    return res


def auto_upload(d: Path):
    """Na het opslaan automatisch naar Strava en/of intervals.icu (als dat aan staat)."""
    sh = config.shared()
    jobs = []
    if sh["strava"].get("auto_upload") and strava.connected():
        jobs.append("strava")
    if sh["intervals"].get("auto_upload") and sh["intervals"]["athlete_id"] and sh["intervals"]["api_key"]:
        jobs.append("intervals")
    for target in jobs:
        try:
            _upload_to(d, target)
        except Exception as e:
            try:
                s = json.loads((d / "summary.json").read_text("utf-8"))
                s[target] = {"error": str(e)}
                config.write_json(d / "summary.json", s)
            except Exception:
                pass


opname.na_opslaan = auto_upload


@app.post("/api/rides/{rid}/intervals")
def ride_to_intervals(rid: str):
    """Zet een bewaarde rit op intervals.icu."""
    icu = config.shared()["intervals"]
    if not (icu["athlete_id"] and icu["api_key"]):
        raise HTTPException(400, "Vul eerst je intervals.icu Athlete ID en API key in bij Instellingen")
    try:
        return _upload_to(rides_dir() / safe(rid), "intervals")
    except Exception as e:
        raise HTTPException(502, f"intervals.icu: {e}")


@app.get("/api/atleet/intervals")
def atleet_van_intervals():
    """FTP, maximale hartslag en energiereserve uit intervals.icu, als voorstel voor het scherm Instellingen."""
    icu = config.shared()["intervals"]
    if not (icu["athlete_id"] and icu["api_key"]):
        raise HTTPException(400, "Vul eerst je intervals.icu Athlete ID en API key in, en sla ze op")
    try:
        return wo.icu_atleet(icu["athlete_id"], icu["api_key"], float(config.shared()["athlete"]["ftp"]))
    except Exception as e:
        raise HTTPException(502, f"intervals.icu: {e}")


@app.get("/api/rides/{rid}")
def ride_summary(rid: str):
    return json.loads((rides_dir() / safe(rid) / "summary.json").read_text("utf-8"))


@app.get("/api/rides")
def list_rides():
    """Alle ritten in de bibliotheek, de nieuwste bovenaan."""
    out = []
    for d in sorted(rides_dir().iterdir(), reverse=True):
        p = d / "summary.json"
        if p.exists():
            s = json.loads(p.read_text("utf-8"))
            s["shots"] = sorted(x.name for x in (d / "shots").glob("*.jpg")) if (d / "shots").exists() else []
            out.append(s)
    return out


@app.get("/api/rides/{rid}/fit")
def ride_fit(rid: str):
    return FileResponse(rides_dir() / safe(rid) / "ride.fit", filename=f"{rid}.fit")


@app.get("/api/rides/{rid}/shots/{name}")
def ride_shot(rid: str, name: str):
    return FileResponse(rides_dir() / safe(rid) / "shots" / safe(name), media_type="image/jpeg")


class Shot(BaseModel):
    data: str  # data-URL van JPEG
    label: str = ""


@app.post("/api/rides/{rid}/shot")
def add_shot(rid: str, shot: Shot):
    """Bewaart een schermafbeelding bij een rit."""
    try:
        d = rides_dir() / safe(rid) / "shots"
        d.mkdir(parents=True, exist_ok=True)
    except OSError:  # NAS weg: bij de rit op deze computer, hij gaat straks mee
        d = opname.hier() / safe(rid) / "shots"
        d.mkdir(parents=True, exist_ok=True)
    raw = base64.b64decode(shot.data.split(",", 1)[-1])
    name = f"{len(list(d.glob('*.jpg'))) + 1:02d}_{re.sub(r'[^A-Za-z0-9]+', '-', shot.label)[:30] or 'shot'}.jpg"
    (d / name).write_bytes(raw)
    return {"name": name}


@app.delete("/api/rides/{rid}")
def delete_ride(rid: str):
    shutil.rmtree(rides_dir() / safe(rid), ignore_errors=True)
    return {"ok": True}


@app.post("/api/rides/{rid}/strava")
def ride_to_strava(rid: str):
    if not strava.connected():
        raise HTTPException(400, "Koppel eerst Strava bij Instellingen")
    try:
        return _upload_to(rides_dir() / safe(rid), "strava")
    except Exception as e:
        raise HTTPException(502, f"Strava: {e}")


@app.get("/strava/login")
def strava_login(request: Request):
    if not config.shared()["strava"]["client_id"]:
        raise HTTPException(400, "Vul eerst Strava Client ID en Secret in")
    return RedirectResponse(strava.login_url(f"{request.base_url}strava/callback"))


@app.get("/strava/callback")
def strava_callback(code: str = "", error: str = ""):
    if error or not code:
        return HTMLResponse(f"<p>Strava koppelen mislukt: {error}</p>")
    strava.exchange(code)
    return HTMLResponse(
        "<p>Strava gekoppeld. Je kunt dit tabblad sluiten.</p><script>setTimeout(()=>location='/#settings',1500)</script>"
    )


@app.get("/api/strava")
def strava_status():
    return {"connected": strava.connected()}


# ------------------------------------------------------------------ rijden


def workout_state(W: dict, target, ftp: float, d: float = 0.0):
    """De training zoals het scherm hem laat zien: huidige stap, resterende tijd, doelvermogen en wat er hierna komt.
    Het hele profiel gaat maar één keer mee, bij het eerste bericht."""
    wk = W["wk"]
    if not wk:
        return {"error": W["err"]} if W["err"] else None
    out = {
        "name": wk.name,
        "n": len(wk.steps),
        "intensity": W["int"],
        "done": W["done"],
        "elapsed": round(W["t"]),
        "total": round(wk.duration),
        "target": round(target) if target else None,
    }
    if not W["done"]:
        i, x, _ = wk.at(W["t"])
        s = wk.steps[i]
        nxt = wk.steps[i + 1] if i + 1 < len(wk.steps) else None
        out.update(
            i=i,
            label=s.label,
            left=round(s.duration - x),
            dur=round(s.duration),
            free=s.free,
            cadence=s.cadence,
            text=next((m for off, m in s.texts if 0 <= x - off < 10), None),
            next=None
            if not nxt
            else {
                "dur": round(nxt.duration),
                "free": nxt.free,
                "w": round(nxt.start * ftp * W["int"]),
                "label": nxt.label,
            },
        )
    if W.get("plan") and not W["done"]:  # training op de weg: afstand tot de top of tot de volgende voet
        out["plan"] = W["plan"].stand(d, ftp, W["int"])
        out["next"] = None
    if not W["sent_profile"]:
        W["sent_profile"] = True
        out["profile"] = [[round(s.duration), s.start, s.end, s.free] for s in wk.steps]
    return out


def zone_index(val, ref, bounds) -> int:
    """In welke zone valt deze waarde? `bounds` = bovengrenzen in % van `ref` (FTP of maximale hartslag). 0 is zone
    1."""
    if not ref or val is None:
        return 0
    pct = val / ref * 100
    for i, b in enumerate(bounds):
        if pct <= b:
            return i
    return len(bounds)


class Sessie:
    """Een rit die openstaat. Hij hoort niet bij de verbinding met de browser: valt die weg, dan pauzeert de rit en rijd
    je na opnieuw verbinden (of na herladen van de pagina) verder waar je was."""

    def __init__(self, slug: str, rec: opname.Recorder):
        self.slug, self.rec, self.ws = slug, rec, None
        self.post: asyncio.Queue = asyncio.Queue()
        self.over = asyncio.Event()
        self.weg_sinds = time.perf_counter()
        self.stop = False  # de renner is klaar met deze rit
        self.hervat = False  # net opnieuw verbonden: vertel het scherm waar je bent
        self.loopt = False
        self.vers = False  # een pagina die deze rit nog niet kende
        self.herstart = False  # het programma heeft uitgestaan: de trainer is ook los

    async def bedien(self, ws: WebSocket):
        """Berichten van deze browser doorgeven tot hij weg is of de rit voorbij is."""
        self.ws, self.hervat = ws, True
        klaar = asyncio.create_task(self.over.wait())
        try:
            while not self.over.is_set():
                lees = asyncio.create_task(ws.receive_text())
                await asyncio.wait({lees, klaar}, return_when=asyncio.FIRST_COMPLETED)
                if not lees.done():
                    lees.cancel()
                    break
                msg = json.loads(lees.result())
                if self.ws is not ws:  # een nieuwere verbinding heeft het overgenomen
                    break
                if msg.get("cmd") in ("weg", "opnieuw"):
                    self.stop = True
                    await self.over.wait()
                else:
                    self.post.put_nowait(msg)
        except (WebSocketDisconnect, RuntimeError, ValueError):
            pass
        finally:
            klaar.cancel()
            self.los(ws)

    def los(self, ws):
        if self.ws is ws:
            self.ws, self.weg_sinds = None, time.perf_counter()

    async def stuur(self, msg: dict) -> bool:
        """Stuurt een bericht naar de browser. False als er niemand luistert; de rit loopt dan gewoon door."""
        ws = self.ws
        if ws is None:
            return False
        try:
            await ws.send_text(json.dumps(msg))
            return True
        except (WebSocketDisconnect, RuntimeError):
            self.los(ws)
            return False


GAT = 5  # s zonder tik: dan heeft de computer geslapen
SESSIES: dict[str, Sessie] = {}
_taken: set[asyncio.Task] = set()  # anders ruimt Python een lopende taak op


def kan_verder(rec: opname.Recorder) -> bool:
    """Weten we genoeg om deze onderbroken rit te hervatten? Is de route onderweg aangepast, dan alleen als het wegennet nog
    hetzelfde is: de nummers van de wegen kloppen alleen daarbij."""
    if not rec.samples or not rec.stand:
        return False
    if not rec.route:
        return not rec.stand.get("anders")  # klad van voor 15.18.2: de nieuwe route staat er niet in
    from app3d import gebied

    net = gebied.net_van(rec.route["rit"]["gebied"]) or {}
    return net.get("gemaakt", 0) == rec.route["net"]


async def _sessie_voor(slug: str, rit: str) -> Sessie:
    """De rit die nog openstaat, anders een nieuwe. rit: het nummer dat deze browser al had."""
    s = SESSIES.get(rit)
    if s is None or s.slug != slug or s.stop:
        s = next((x for x in SESSIES.values() if x.slug == slug and x.ws is None and not x.stop), None)
    if s and not s.over.is_set():
        return s
    for x in list(SESSIES.values()):
        if x.ws is None:  # je bent aan iets anders begonnen: die rit is klaar
            x.stop = True
    rec = None
    for rid in await asyncio.to_thread(opname.onderbroken, slug):
        if rec is None and not opname.oud(rid):
            rec = await asyncio.to_thread(opname.Recorder.uit_klad, rid)
            if rec and not await asyncio.to_thread(kan_verder, rec):
                rec.sluit()  # niet genoeg om verder te rijden: gewoon opslaan
                rec = None
    asyncio.create_task(asyncio.to_thread(opname.ruim_op, True))
    herstart = rec is not None
    if rec is None:
        rec = await asyncio.to_thread(opname.Recorder, slug, read_meta(slug).get("name", slug))
    s = SESSIES[rec.id] = Sessie(slug, rec)
    s.herstart = herstart
    return s


@app.websocket("/ws/ride/{slug}")
async def ride(ws: WebSocket, slug: str, rit: str = ""):
    """De verbinding tussen browser en rit. Een browser die opnieuw verbindt met een rit die al loopt, haakt aan in
    plaats van een nieuwe te beginnen."""
    await ws.accept()
    s = await _sessie_voor(slug, rit)
    if not s.loopt:
        s.loopt, s.ws = True, ws
        taak = asyncio.create_task(rijden(s))
        _taken.add(taak)
        taak.add_done_callback(_taken.discard)
    s.vers = rit != s.rec.id
    await s.bedien(ws)
    try:
        await ws.close()
    except (RuntimeError, WebSocketDisconnect):  # de browser was al weg
        pass


async def rijden(ses: Sessie):
    """Voert een rit uit en ruimt altijd op, ook na een fout."""
    try:
        await _rijden(ses)
    except Exception:
        traceback.print_exc()
    finally:
        SESSIES.pop(ses.rec.id, None)
        ses.rec.sluit()
        ses.over.set()


async def _rijden(ses: Sessie):
    """De rit zelf: tien keer per seconde trainer lezen, rijden, wind, workout en opnemen. Loopt door zonder browser."""
    slug, rec = ses.slug, ses.rec
    rt = riding_route(slug)
    start, end = 0.0, rt.length
    sh = config.shared()
    ath = sh["athlete"]
    bk = active_bike(sh)
    bike = Bike(rider_kg=float(ath["weight"]), bike_kg=fiets_kg(sh, bk), cda=float(bk["cda"]))
    cd, cv = corner_profile(rt) if sh.get("corners", True) else (None, None)
    opt = {"wind": bool(sh["wind"]["enabled"])}
    st = {
        "d": start,
        "v": 0.0,
        "running": False,
        "elapsed": 0.0,
        "kj": 0.0,
        "saved": None,
        "pz": [0.0] * (len(ath["power_zones"]) + 1),
        "hz": [0.0] * (len(ath["hr_zones"]) + 1),
        "asc": 0.0,
        "prev_ele": None,
        "vam_hist": [],
        "lap": {"n": 1, "el": 0.0, "kj": 0.0, "d": start, "asc": 0.0},
        "last_lap": None,
        "demo": False,
    }
    reserve = Reserve(ath["ftp"], ath.get("w_kj"))
    auto_lap = float(sh.get("auto_lap_km", 0) or 0) * 1000
    W = {"wk": None, "t": 0.0, "i": -1, "int": 1.0, "done": False, "err": None, "sent_profile": False, "plan": None}
    W |= {
        "laatste": None,
        "ref": None,
        "anders": False,
        "bij": None,
        "watt": [],
        "keek": 0.0,
        "kijkt": None,
        "nieuw": None,
    }
    opt["bijsturen"] = True  # de route past zich aan je tempo aan (app/bijsturen.py)
    opt["vast"] = None  # vast vermogen in watt, zonder training (toets E)
    opt["helling"] = False  # True: de trainer volgt de echte helling, ook tijdens een workout

    from app3d import gebied

    if gebied.is_rit(slug):  # trainingsrit: de workout hoort bij de weg (zie training.Plan)
        try:
            rit, _, lijn_, delen = gebied.rit_data(slug)
            if rit.get("workout"):  # een bekende ronde door een gebied heeft geen training, die rijd je vrij
                W["lijn"], W["wk"] = lijn_, wo.Workout.from_dict(rit["workout"])
                W["plan"] = training.Plan(W["wk"], delen)
                stuur = Bijsturen(
                    training.Net(gebied.net_van(rit["gebied"])), rit, float(ath["ftp"]), Bike(**vars(bike))
                )
                W["bij"] = stuur if stuur.kan else None
                opt["helling"] = rit.get("sturing") == "helling"
        except (OSError, ValueError, KeyError) as e:
            W["err"] = f"Training laden mislukt: {e}"

    def new_lap(kind: str, naam: str | None = None):
        """Sluit de lopende ronde af en begin een nieuwe."""
        if not rec.lap(kind):
            return
        L = st["lap"]
        sec = st["elapsed"] - L["el"]
        st["last_lap"] = {
            "n": L["n"],
            "time": round(sec),
            "avg_power": round((st["kj"] - L["kj"]) * 1000 / max(sec, 1)),
            "dist": round(st["d"] - L["d"]),
            "kmh": round((st["d"] - L["d"]) / max(sec, 1) * 3.6, 1),
            "kind": kind,
            "naam": naam,
            "kj": round(st["kj"] - L["kj"]),
            "vam": round((st["asc"] - L["asc"]) / max(sec, 1) * 3600),
        }
        st["lap"] = {"n": L["n"] + 1, "el": st["elapsed"], "kj": st["kj"], "d": st["d"], "asc": st["asc"]}

    terr = load_shelter(slug) or {}
    wind = Wind(rt, start, end, Shelter(terr if "left" in terr else None))
    surface = Surface(terr.get("surface"))
    prof_d = rt.to_dict(step=10)["dist"]
    sent_version = -1
    erg = Wacht()
    if opt["wind"]:
        asyncio.create_task(wind.refresh(force=True))
    if "surface" not in terr:  # oudere route: beschutting en wegdek alsnog ophalen
        asyncio.create_task(asyncio.to_thread(ensure_shelter, slug, rt))

    def wind_summary():
        if not (opt["wind"] and wind.points):
            return None
        p = wind.points[0]
        return {"speed_10m": round(p[1], 1), "gusts_10m": round(p[2], 1), "from": p[3], "temp": wind.temp}

    def zet_vast(msg: dict):
        """Vast vermogen aan (`value` in watt), uit (`value` leeg) of een stap erbij of eraf (`delta`). Een training gaat voor."""
        if W["wk"] and not W["done"]:
            return
        w = msg.get("value")
        if "delta" in msg:
            if opt["vast"] is None:
                return
            w = opt["vast"] + float(msg["delta"])
        opt["vast"] = None if w is None else round(min(VAST[1], max(VAST[0], float(w))))

    async def opdracht(msg: dict):
        cmd = msg.get("cmd")
        now = time.time()
        if cmd == "start" and not st["running"] and st["d"] < end:
            if rec.samples:
                rec.resume(now)
            else:
                logboek.regel("rit", f"begin {rec.id}")  # hieraan ziet Rit delen waar een andere rit begint
            st["running"] = True
        elif cmd == "pause" and st["running"]:
            st["running"] = False
            rec.pause(now)
        elif cmd == "stop":
            st["running"] = False
            st["saved"] = {"error": "Demo: niet opgeslagen"} if st["demo"] else await opslaan()
        elif cmd == "demo" and isinstance(HUB.trainer, SimTrainer):
            st["demo"] = rec.demo = True  # demo: niet opslaan, vooruit/achteruit springen mag
        elif cmd == "seek" and st["demo"]:
            st["d"] = max(start, min(end - 1, st["d"] + float(msg.get("delta", 0))))
            st["prev_ele"] = None
        elif cmd == "power" and isinstance(HUB.trainer, SimTrainer):
            HUB.trainer.adjust_power(float(msg.get("delta", 0)))
        elif cmd == "cadence" and isinstance(HUB.trainer, SimTrainer):
            HUB.trainer.data.cadence = max(0, min(130, HUB.trainer.data.cadence + float(msg.get("delta", 0))))
        elif cmd == "bike":
            nb = active_bike(config.shared(), msg.get("id"))
            bk.clear()
            bk.update(nb)
            bike.bike_kg, bike.cda = fiets_kg(sh, nb), float(nb["cda"])
        elif cmd == "lap" and st["running"]:
            new_lap("manual")
        elif cmd == "sturing":
            opt["helling"] = msg.get("value") == "helling"
        elif cmd == "vast":
            zet_vast(msg)
        elif cmd == "bijsturen":
            opt["bijsturen"] = bool(msg.get("value"))
        elif cmd == "workout" and (W["plan"] or (msg.get("begin") and rec.samples)):
            pass  # een trainingsrit heeft zijn eigen workout, en na opnieuw verbinden loopt de oude door
        elif cmd == "workout":
            opt["vast"] = None
            try:
                W.update(
                    ref=msg.get("ref"),
                    wk=await asyncio.to_thread(load_workout, msg["ref"]) if msg.get("ref") else None,
                    t=0.0,
                    i=-1,
                    done=False,
                    err=None,
                    sent_profile=False,
                )
            except Exception as e:
                W.update(wk=None, err=f"Workout laden mislukt: {e}")
            if W["wk"] is None:
                await HUB.trainer.set_target_power(None)
        elif cmd == "intensity" and W["wk"]:
            W["int"] = round(min(1.5, max(0.5, W["int"] + float(msg.get("delta", 0)))), 2)
        elif cmd == "skip" and W["wk"] and not W["done"] and not W["plan"]:
            W["t"] = W["wk"].step_start(max(W["i"], 0) + 1)
        elif cmd == "wind":
            opt["wind"] = bool(msg["value"])
            if opt["wind"]:
                asyncio.create_task(wind.refresh(force=not wind.points))

    async def receiver():
        while True:
            msg = await ses.post.get()
            try:
                await opdracht(msg)
                if msg.get("cmd") in ("vast", "intensity", "workout", "skip"):
                    rec.bewaar_stand(stand, direct=True)  # na een klap mag een oud doelvermogen niet terugkomen
            except Exception:  # één kapotte opdracht mag de bediening niet stilleggen
                traceback.print_exc()

    async def opslaan():
        logboek.regel("rit", f"einde {rec.id}")
        uit = await asyncio.to_thread(rec.save, wind_summary(), zones(), reserve.uitslag())
        return uit or {"error": "Te kort om op te slaan (< 1 minuut)"}

    def stand():
        """Alles om na een herstart van het programma verder te rijden."""
        P = W["plan"]
        return {
            **{k: st[k] for k in ("d", "v", "elapsed", "kj", "pz", "hz", "asc", "prev_ele", "lap", "last_lap")},
            "workout": {k: W.get(k) for k in ("ref", "t", "i", "int", "done")},
            "plan": {"k": P.k, "x": P.x, "delen": P.delen} if P else None,
            "anders": W["anders"],
            "vast": opt["vast"],
            "nu": rec.samples[-1].t,
            "wind": wind_summary(),
            "zones": zones(),
            "reserve": reserve.bewaar(),
        }

    async def herstel(oud: dict):
        if rec.route and W["plan"]:
            r = rec.route
            net = W["bij"].net.data if W["bij"] else await asyncio.to_thread(gebied.net_van, r["rit"]["gebied"])
            wereld, lijn, delen = await asyncio.to_thread(gebied.uitlijnen, r["rit"], net)
            andere_route(r["rit"], wereld, lijn, delen, r["tekst"], r["vanaf"])
            if W["bij"]:
                W["bij"].rit = r["rit"]
        for k in ("d", "elapsed", "kj", "asc", "prev_ele", "lap", "last_lap"):
            st[k] = oud.get(k, st[k])
        # het klad heeft elke seconde een punt, de volledige stand is hooguit een paar seconden ouder
        st["d"] = min(max(st["d"], start + rec.samples[-1].dist), end)
        st["elapsed"] += min(max(0.0, rec.samples[-1].t - oud.get("nu", 0)), opname.STAND + 1)
        for k in ("pz", "hz"):
            if len(oud.get(k) or []) == len(st[k]):
                st[k] = oud[k]
        reserve.herstel(oud.get("reserve"))
        reserve.tik(0, max(0.0, time.time() - (oud.get("nu") or time.time())))  # ook met de app uit rust je uit
        if W["plan"] and oud.get("plan"):
            W["plan"].k, W["plan"].x = oud["plan"]["k"], oud["plan"]["x"]
            if not rec.route:  # anders staan de blokken hierboven al goed, ook als de stand net iets ouder is
                W["plan"].ander(oud["plan"]["delen"])
        if oud.get("vast"):
            zet_vast({"value": oud["vast"]})
        wo_ = oud.get("workout") or {}
        if not W["plan"] and wo_.get("ref"):
            try:
                W["wk"] = await asyncio.to_thread(load_workout, wo_["ref"])
            except Exception as e:
                W["err"] = f"Workout laden mislukt: {e}"
        W.update({k: wo_[k] for k in ("ref", "t", "i", "int", "done") if wo_.get(k) is not None})

    def zones():
        return {
            "power": [round(x) for x in st["pz"]],
            "hr": [round(x) for x in st["hz"]],
            "ftp": ath["ftp"],
            "max_hr": ath["max_hr"],
        }

    def andere_route(rit2: dict, wereld: dict, lijn: dict, delen: list, tekst: str, vanaf: float):
        """Vanaf nu geldt deze lijn: voor de fysica, de wind, de blokken en het scherm."""
        nonlocal rt, end, cd, cv, prof_d
        W["lijn"] = lijn
        rt = gebied.lijn_als_route(rit2, wereld, lijn)
        end = rt.length
        wind.route, wind.end = rt, end
        if cd is not None:
            cd, cv = corner_profile(rt)
        W["plan"].ander(delen)
        W["anders"] = True
        prof = rt.to_dict(step=10)
        prof_d = prof["dist"]
        W["nieuw"] = W["laatste"] = dict(
            rit=gebied.voor_speler(rit2, lijn, delen), profile=prof, tekst=tekst, vanaf=vanaf
        )

    async def stuur_bij():
        """Kom je te vroeg of te laat bij het volgende blok, dan krijgt de rest van de route een andere lijn."""
        voorstel = await asyncio.to_thread(
            W["bij"].kijk, W["plan"], st["d"], st["v"], float(np.mean(W["watt"] or [0])), st["elapsed"]
        )
        if not voorstel:
            return
        rit2 = voorstel["rit"]
        wereld, lijn, delen = await asyncio.to_thread(gebied.uitlijnen, rit2, W["bij"].net.data)
        gebied.aansluiten(W["lijn"], lijn, st["d"])
        vanaf = round(st["d"] + voorstel["over"] * 0.95 - 25)
        andere_route(rit2, wereld, lijn, delen, voorstel["tekst"], vanaf)
        # meteen bewaren: stopt het programma hierna, dan rijd je op deze route verder
        net = W["bij"].net.data.get("gemaakt", 0)
        rec.bewaar_route(dict(rit=rit2, net=net, tekst="Je rijdt verder op je aangepaste route", vanaf=vanaf))
        rec.bewaar_stand(stand, direct=True)

    if ses.herstart:
        await herstel(rec.stand)
    recv = asyncio.create_task(receiver())
    onbeheerd = False  # niemand kijkt: trainer één keer loslaten, niet tien keer per seconde
    last = time.perf_counter()
    last_sec = 0
    calm = {"speed": 0, "head": 0, "cross": 0, "rel": 0, "from": 0, "exposure": 0, "where": "", "u10": 0}
    try:
        while True:
            await asyncio.sleep(0.1)
            now = time.perf_counter()
            dt, last = now - last, now
            if dt > GAT:  # de computer sliep of stond stil: die tijd is pauze, en je schiet niet vooruit
                if st["running"] and rec.samples:
                    rec.pause(time.time() - dt)
                    rec.resume(time.time())
                reserve.tik(0, dt)
                dt = 0.1
            if ses.stop or (ses.ws is None and (klaar_met(rec, st) or now - ses.weg_sinds > opname.WACHT)):
                ses.stop = True  # vanaf nu kan niemand hier nog bij aansluiten
                break
            if ses.ws is None:
                if st["running"]:
                    st["running"] = False
                    rec.pause(time.time())
                    rec.bewaar_stand(stand, direct=True)
                if not onbeheerd:
                    onbeheerd = True
                    await HUB.trainer.laat_los()
                st["v"] = 0.0
                reserve.tik(0, dt)
                continue
            onbeheerd = False
            if ses.hervat:  # een browser die net binnenkomt weet nog niets
                sent_version, W["sent_profile"] = -1, False
                if ses.vers and W["laatste"]:
                    W["nieuw"] = W["laatste"]
            t = HUB.trainer
            data = t.data
            power, cadans = data.vers(time.time())
            hr = HUB.hr.value or data.heart_rate
            la, lo, ele, heading, grade = rt.at(st["d"])
            crr, rough, surf_label = surface.at(st["d"])
            crr = crr * tire_factor(bk.get("tire", "race"), rough)  # gravelbanden: sneller op grind, trager op asfalt
            bike.crr = crr
            bike.rho = lucht_dichtheid(ele, wind.temp if opt["wind"] else None)  # koud of hoog: andere luchtweerstand
            if opt["wind"]:
                asyncio.create_task(wind.refresh())
                wind.tick(dt)
                w = {**calm, **wind.at(st["d"], heading)}  # ontbrekende velden nooit fataal
            else:
                w = calm
            if st["running"]:
                st["v"] = step(st["v"], power, grade, dt, bike, head=w["head"], cross=w["cross"])
                braking = False
                if cd is not None:  # bocht in zicht: afremmen tot een veilige snelheid
                    v_ok = float(np.interp(st["d"], cd, cv))
                    if st["v"] > v_ok:
                        st["v"] = max(v_ok, st["v"] - A_BRAKE * 1.3 * dt)
                        braking = True
                st["braking"] = braking
                st["d"] = min(end, st["d"] + st["v"] * dt)
                st["elapsed"] += dt
                st["kj"] += power * dt / 1000
                W["watt"] = (W["watt"] + [power])[-300:]  # halve minuut
                if st["prev_ele"] is not None and ele > st["prev_ele"]:
                    st["asc"] += ele - st["prev_ele"]
                st["prev_ele"] = ele
                if auto_lap and st["d"] - st["lap"]["d"] >= auto_lap:
                    new_lap("distance")
                st["pz"][zone_index(power, ath["ftp"], ath["power_zones"])] += dt
                if hr:
                    st["hz"][zone_index(hr, ath["max_hr"], ath["hr_zones"])] += dt
                sec = int(time.time())
                if sec != last_sec:
                    last_sec = sec
                    st["vam_hist"].append((st["elapsed"], st["asc"]))
                    st["vam_hist"] = st["vam_hist"][-61:]
                    rec.add(Sample(sec, la, lo, ele, st["d"] - start, st["v"], int(power), int(cadans or 0), hr, grade))
                    rec.bewaar_stand(stand)
                if st["d"] >= end:
                    st["running"] = False
                    st["saved"] = await opslaan()
                    last = time.perf_counter()
            reserve.tik(power if st["running"] else 0.0, dt)
            # workout (ERG): doelvermogen naar de trainer; anders echte helling en wind (realisme 100%)
            target = None
            wk = W["wk"]
            if wk and not W["done"]:
                if W["plan"]:
                    vorig = W["plan"].deel
                    if W["plan"].tik(st["d"], dt if st["running"] else 0.0) and st["running"]:
                        if sh.get("workout_laps", True):
                            new_lap("workout", vorig.get("naam"))
                    W["t"] = W["plan"].tijd(st["d"])
                    if W.get("bij") and opt["bijsturen"] and st["running"] and time.time() - W["keek"] > 3:
                        W["keek"] = time.time()
                        if W["kijkt"] is None or W["kijkt"].done():
                            W["kijkt"] = asyncio.create_task(stuur_bij())
                elif st["running"]:
                    W["t"] += dt
                i, x, frac = wk.at(W["t"])
                if i >= len(wk.steps):
                    W["done"] = True
                    if st["running"]:
                        new_lap("workout")
                else:
                    if i != W["i"]:
                        if W["i"] >= 0 and st["running"] and sh.get("workout_laps", True) and not W["plan"]:
                            new_lap("workout")
                        W["i"] = i
                    if frac is not None:
                        target = frac * float(ath["ftp"]) * W["int"]
            vast = opt["vast"] if not wk or W["done"] else None
            doel = vast if vast is not None else None if opt["helling"] else target
            houd = erg.tik(doel if st["running"] else None, cadans, power, time.time() - data.updated, dt)
            if houd is not None:
                await t.set_target_power(houd)
            else:
                await t.set_target_power(None)
                buiten = (
                    st["running"] and not erg.los
                )  # stilgevallen bij ERG: vlak, dan kom je ook op een klim weer op gang
                await t.set_grade(
                    grade if buiten else 0.0,
                    wind=w["head"] if buiten else 0.0,
                    crr=crr if st["running"] else 0.004,
                    cw=bike.rho
                    * bike.cda,  # de trainer rekent met jouw luchtweerstand, niet met een gemiddelde fietser
                )
            v_ref = max(st["v"], 1.0)
            # VAM: stijgsnelheid nu (m/uur), licht gedempt over ±4 s zodat hij vlot meebeweegt
            if st["running"]:
                inst = st["v"] * grade * 3600
                st["vam_s"] = st.get("vam_s", 0.0) + (inst - st.get("vam_s", 0.0)) * min(1.0, dt / 4.0)
            vam = max(0, round(st.get("vam_s", 0.0)))
            L = st["lap"]
            lap_sec = st["elapsed"] - L["el"]
            training_nu = workout_state(W, target, float(ath["ftp"]), st["d"])
            msg = {
                "d": round(st["d"], 2),
                "v": round(st["v"], 3),
                "power": round(power),
                "cadence": round(cadans or 0),
                "hr": hr,
                "grade": round(grade, 4),
                "ele": round(ele, 1),
                "running": st["running"],
                "elapsed": round(st["elapsed"]),
                "kj": round(st["kj"]),
                "avg_power": round(st["kj"] * 1000 / st["elapsed"]) if st["elapsed"] > 1 else 0,
                "finished": st["d"] >= end,
                "ride_id": rec.id,
                "recording": len(rec.samples),
                "lap": {
                    "n": L["n"],
                    "time": round(lap_sec),
                    "dist": round(st["d"] - L["d"]),
                    "avg_power": round((st["kj"] - L["kj"]) * 1000 / lap_sec) if lap_sec > 1 else 0,
                    "kmh": round((st["d"] - L["d"]) / lap_sec * 3.6, 1) if lap_sec > 1 else 0,
                },
                "last_lap": st["last_lap"],
                "auto_lap_km": auto_lap / 1000,
                "workout": training_nu,
                "reserve": reserve.stand(target, (training_nu or {}).get("left")),
                "vast": vast,
                "erg_los": erg.los,
                "sturing": "helling" if opt["helling"] else "vermogen",
                "surface": {"label": surf_label, "rough": rough, "crr": crr},
                "braking": st.get("braking", False) and st["running"],
                "bike": {
                    "id": bk.get("id"),
                    "name": bk.get("name"),
                    "tire": TIRES.get(bk.get("tire"), TIRES["race"])[2],
                },
                "env": {"rough": wind.shelter.at(st["d"])[2]},  # bos/bebouwing: voor het geluid
                "ride": {
                    "avg_kmh": round((st["d"] - start) / st["elapsed"] * 3.6, 1) if st["elapsed"] > 1 else 0,
                    "vam": vam,
                    "ascent": round(st["asc"]),
                },
                "saved": st["saved"],
                "zones": zones(),
                "wind": {
                    "on": opt["wind"],
                    "speed": round(w["speed"], 2),
                    "head": round(w["head"], 2),
                    "cross": round(w["cross"], 2),
                    "rel": round(w["rel"]),
                    "u10": round(w["u10"], 1),
                    "exposure": round(w["exposure"], 2),
                    "where": w["where"],
                    "watts": round(wind_watts(v_ref, bike, w["head"], w["cross"])) if opt["wind"] else 0,
                    "error": wind.error if opt["wind"] else None,
                },
                "sensors": HUB.status(),
            }
            if opt["wind"] and wind.version != sent_version and wind.points:
                sent_version = wind.version
                msg["wind_profile"] = wind.profile(prof_d)
            if W["nieuw"]:
                msg["nieuwe_rit"] = W["nieuw"]
            if ses.hervat:
                msg["verder"] = {"d": round(st["d"]), "herstart": ses.herstart}
            if await ses.stuur(msg):
                st["saved"], ses.hervat, ses.herstart = None, False, False  # eenmalig meegestuurd
                if msg.get("nieuwe_rit") is W["nieuw"]:
                    W["nieuw"] = None
        # klaar met deze rit, of te lang niemand gezien
        if await asyncio.to_thread(rec.save, wind_summary(), zones(), reserve.uitslag()) is None:
            rec.weg()
    finally:
        # Bij een fout of als het programma stopt blijft het klad staan: opname.py maakt er later een rit van.
        recv.cancel()
        await HUB.trainer.laat_los()


def klaar_met(rec: opname.Recorder, st: dict) -> bool:
    """Is er niets om op te wachten als de browser weg is?"""
    return not rec.samples or st["demo"] or rec.uitslag is not None


# ------------------------------------------------------------------ statisch


@app.get("/")
def index():
    # Garagefiets is één programma geworden: de gebruikersomgeving draait in app3d.server (poort 8001).
    return RedirectResponse("http://127.0.0.1:8001/")
