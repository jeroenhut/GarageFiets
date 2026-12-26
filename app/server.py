"""Kern-API onder /gf: instellingen, routes (GPX, tekenen, generator), wereld-bouwwachtrij, rit via de
trainer (websocket), ritopslag, FIT-export, Strava en intervals.icu. Wordt gemount door app3d.server."""

from __future__ import annotations

import asyncio
import base64
import json
import re
import shutil
import socket
import threading
import time
from datetime import datetime
from pathlib import Path

import httpx
import numpy as np
from fastapi import FastAPI, File, HTTPException, Request, UploadFile, WebSocket, WebSocketDisconnect
from fastapi.responses import FileResponse, HTMLResponse, JSONResponse, RedirectResponse
from pydantic import BaseModel

from . import config, strava, system, training
from .bijsturen import Bijsturen
from . import standaard
from . import workout as wo
from . import generator as gen
from .fitfile import Sample, summarize, write_activity
from .physics import A_BRAKE, TIRES, Bike, corner_profile, lucht_dichtheid, step, tire_factor, wind_watts
from .route import Route, route_from_coords, route_from_gpx
from .trainer import FTMSTrainer, HeartRateMonitor, SimTrainer
from .terrain import Shelter, Surface, compute_shelter, compute_surface, fetch_osm
from .weather import Wind

ROOT = config.ROOT
HOST = socket.gethostname()
MIN_SAMPLES = 60  # minimaal 1 minuut rijden voordat een rit wordt opgeslagen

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
    out = []
    for d in sorted(routes_dir().iterdir(), key=lambda p: p.stat().st_mtime, reverse=True):
        if (d / "route.gpx").exists():
            m = read_meta(d.name)
            m["slug"] = d.name
            out.append(m)
    return out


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
    name = Path(file.filename or "workout.zwo").name
    text = (await file.read()).decode("utf-8", errors="replace")
    try:
        w = wo.parse_file(name, text, float(config.shared()["athlete"]["ftp"]))
    except Exception as e:
        raise HTTPException(400, f"Workout niet leesbaar: {e}")
    (workouts_dir() / name).write_text(text, "utf-8")
    return {"source": "file", "id": name, "name": w.name, "duration": w.duration}


def load_workout(ref: dict) -> "wo.Workout":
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
    def __init__(self):
        self.trainer = SimTrainer()
        self.hr = HeartRateMonitor()

    async def connect_trainer(self, sim: bool):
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
        if not ok:
            self.trainer = SimTrainer()
        return {"ok": ok, "status": t.status}

    async def connect_hr(self):
        await self.hr.disconnect()
        self.hr = HeartRateMonitor(config.local()["hr_name"])
        try:
            ok = await self.hr.connect()
        except Exception as e:
            self.hr.status, ok = f"fout: {e}", False
        return {"ok": ok, "status": self.hr.status}

    def status(self):
        t = self.trainer
        return {
            "trainer": t.status if not isinstance(t, SimTrainer) else "simulator",
            "sim": isinstance(t, SimTrainer),
            "hr": self.hr.status,
            "hr_ok": self.hr.connected,
        }


HUB = Hub()


@app.post("/api/trainer/connect")
async def trainer_connect(sim: bool = False):
    return await HUB.connect_trainer(sim)


@app.post("/api/hr/connect")
async def hr_connect():
    return await HUB.connect_hr()


@app.get("/api/sensors")
def sensors():
    return HUB.status()


# ------------------------------------------------------------------ rit opnemen


class Recorder:
    def __init__(self, slug: str, name: str):
        self.slug, self.name = slug, name
        stamp = datetime.now().strftime("%Y-%m-%d_%H%M")
        self.id = f"{stamp}_{slug}"[:80]
        self.dir = rides_dir() / self.id
        self.samples: list[Sample] = []
        self.pauses: list[list[float]] = []
        self.lap_marks: list[tuple[int, str]] = []  # (index eerste sample van nieuwe ronde, oorzaak)
        self.saved = False

    def lap(self, kind: str):
        i = len(self.samples)
        min_len = 5 if kind == "manual" else 1  # per ongeluk dubbel drukken telt niet
        if i and (not self.lap_marks or i - self.lap_marks[-1][0] >= min_len):
            self.lap_marks.append((i, kind))
            return True
        return False

    def lap_ranges(self) -> list[tuple[int, int, str]]:
        starts = [0] + [i for i, _ in self.lap_marks]
        kinds = [k for _, k in self.lap_marks] + ["end"]
        ends = [i - 1 for i, _ in self.lap_marks] + [len(self.samples) - 1]
        return [(a, b, k) for a, b, k in zip(starts, ends, kinds) if b >= a]

    def add(self, s: Sample):
        self.samples.append(s)

    def pause(self, t):
        self.pauses.append([t, t])

    def resume(self, t):
        if self.pauses and self.pauses[-1][0] == self.pauses[-1][1]:
            self.pauses[-1][1] = t

    def save(self, wind_info: dict | None = None, zones: dict | None = None) -> dict | None:
        if len(self.samples) < MIN_SAMPLES or self.saved:
            return None
        sh = config.shared()
        ftp = float(sh["athlete"]["ftp"]) or None
        self.dir.mkdir(parents=True, exist_ok=True)
        pauses = [tuple(p) for p in self.pauses if p[1] > p[0]]
        laps = self.lap_ranges()
        (self.dir / "ride.fit").write_bytes(write_activity(self.samples, pauses, ftp, laps=laps))
        S = summarize(self.samples, ftp)
        lap_rows = []
        for n, (a, b, kind) in enumerate(laps, 1):
            L = summarize(self.samples[a : b + 1], ftp)
            d0 = self.samples[a - 1].dist if a else self.samples[0].dist
            lap_rows.append(
                {
                    "n": n,
                    "seconds": L["seconds"],
                    "distance": round(self.samples[b].dist - d0, 1),
                    "avg_power": round(L["avg_power"]),
                    "np": round(L["np"]),
                    "max_power": L["max_power"],
                    "avg_hr": round(L["avg_hr"]) if L["avg_hr"] else None,
                    "ascent": round(L["ascent"]),
                    "avg_kmh": round((self.samples[b].dist - d0) / max(L["seconds"], 1) * 3.6, 1),
                    "kind": kind,
                }
            )
        summary = {
            "id": self.id,
            "route": self.slug,
            "name": self.name,
            "date": self.samples[0].t,
            **S,
            "wind": wind_info,
            "zones": zones,
            "laps": lap_rows,
        }
        config.write_json(self.dir / "summary.json", summary)
        self.saved = True
        threading.Thread(target=auto_upload, args=(self.dir,), daemon=True).start()
        return summary


def _ride_title(name: str) -> str:
    return f"Garagefiets: {name}"


def _ride_desc(s: dict) -> str:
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


@app.post("/api/rides/{rid}/intervals")
def ride_to_intervals(rid: str):
    icu = config.shared()["intervals"]
    if not (icu["athlete_id"] and icu["api_key"]):
        raise HTTPException(400, "Vul eerst je intervals.icu Athlete ID en API key in bij Instellingen")
    try:
        return _upload_to(rides_dir() / safe(rid), "intervals")
    except Exception as e:
        raise HTTPException(502, f"intervals.icu: {e}")


@app.get("/api/rides/{rid}")
def ride_summary(rid: str):
    return json.loads((rides_dir() / safe(rid) / "summary.json").read_text("utf-8"))


@app.get("/api/rides")
def list_rides():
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
    d = rides_dir() / safe(rid) / "shots"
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
    if not ref or val is None:
        return 0
    pct = val / ref * 100
    for i, b in enumerate(bounds):
        if pct <= b:
            return i
    return len(bounds)


@app.websocket("/ws/ride/{slug}")
async def ride(ws: WebSocket, slug: str):
    await ws.accept()
    rt = riding_route(slug)
    meta = read_meta(slug)
    start, end = 0.0, rt.length
    sh = config.shared()
    ath = sh["athlete"]
    bk = active_bike(sh)
    bike = Bike(rider_kg=float(ath["weight"]), bike_kg=float(bk["weight"]), cda=float(bk["cda"]))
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
    auto_lap = float(sh.get("auto_lap_km", 0) or 0) * 1000
    W = {"wk": None, "t": 0.0, "i": -1, "int": 1.0, "done": False, "err": None, "sent_profile": False, "plan": None}
    W |= {"bij": None, "watt": [], "keek": 0.0, "kijkt": None, "nieuw": None}
    opt["bijsturen"] = True  # de route past zich aan je tempo aan (app/bijsturen.py)
    opt["helling"] = False  # True: de trainer volgt de echte helling, ook tijdens een workout

    from app3d import gebied

    if gebied.is_rit(slug):  # trainingsrit: de workout hoort bij de weg (zie training.Plan)
        try:
            rit, _, W["lijn"], delen = gebied.rit_data(slug)
            W["wk"] = wo.Workout.from_dict(rit["workout"])
            W["plan"] = training.Plan(W["wk"], delen)
            stuur = Bijsturen(training.Net(gebied.net_van(rit["gebied"])), rit, float(ath["ftp"]), Bike(**vars(bike)))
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

    rec = Recorder(slug, meta.get("name", slug))
    terr = load_shelter(slug) or {}
    wind = Wind(rt, start, end, Shelter(terr if "left" in terr else None))
    surface = Surface(terr.get("surface"))
    prof_d = rt.to_dict(step=10)["dist"]
    sent_version = -1
    if opt["wind"]:
        asyncio.create_task(wind.refresh(force=True))
    if "surface" not in terr:  # oudere route: beschutting en wegdek alsnog ophalen
        asyncio.create_task(asyncio.to_thread(ensure_shelter, slug, rt))

    def wind_summary():
        if not (opt["wind"] and wind.points):
            return None
        p = wind.points[0]
        return {"speed_10m": round(p[1], 1), "gusts_10m": round(p[2], 1), "from": p[3], "temp": wind.temp}

    async def receiver():
        while True:
            msg = json.loads(await ws.receive_text())
            cmd = msg.get("cmd")
            now = time.time()
            if cmd == "start" and not st["running"] and st["d"] < end:
                if rec.samples:
                    rec.resume(now)
                st["running"] = True
            elif cmd == "pause" and st["running"]:
                st["running"] = False
                rec.pause(now)
            elif cmd == "stop":
                st["running"] = False
                st["saved"] = (
                    {"error": "Demo: niet opgeslagen"}
                    if st["demo"]
                    else rec.save(wind_summary(), zones()) or {"error": "Te kort om op te slaan (< 1 minuut)"}
                )
            elif cmd == "demo" and isinstance(HUB.trainer, SimTrainer):
                st["demo"] = True  # demo: niet opslaan, vooruit/achteruit springen mag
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
                bike.bike_kg, bike.cda = float(nb["weight"]), float(nb["cda"])
            elif cmd == "lap" and st["running"]:
                new_lap("manual")
            elif cmd == "sturing":
                opt["helling"] = msg.get("value") == "helling"
            elif cmd == "bijsturen":
                opt["bijsturen"] = bool(msg.get("value"))
            elif cmd == "workout" and W["plan"]:
                pass  # een trainingsrit heeft zijn eigen workout
            elif cmd == "workout":
                try:
                    W.update(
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

    def zones():
        return {
            "power": [round(x) for x in st["pz"]],
            "hr": [round(x) for x in st["hz"]],
            "ftp": ath["ftp"],
            "max_hr": ath["max_hr"],
        }

    async def stuur_bij():
        """Kom je te vroeg of te laat bij het volgende blok, dan krijgt de rest van de route een andere lijn."""
        nonlocal rt, end, cd, cv, prof_d
        voorstel = await asyncio.to_thread(
            W["bij"].kijk, W["plan"], st["d"], st["v"], float(np.mean(W["watt"] or [0])), st["elapsed"]
        )
        if not voorstel:
            return
        rit2 = voorstel["rit"]
        wereld, lijn, delen = await asyncio.to_thread(gebied.uitlijnen, rit2, W["bij"].net.data)
        gebied.aansluiten(W["lijn"], lijn, st["d"])
        W["lijn"] = lijn
        rt = gebied.lijn_als_route(rit2, wereld, lijn)
        end = rt.length
        wind.route, wind.end = rt, end
        if cd is not None:
            cd, cv = corner_profile(rt)
        W["plan"].ander(delen)
        prof = rt.to_dict(step=10)
        prof_d = prof["dist"]
        W["nieuw"] = dict(
            rit=gebied.voor_speler(rit2, lijn, delen),
            profile=prof,
            tekst=voorstel["tekst"],
            vanaf=round(st["d"] + voorstel["over"] * 0.95 - 25),
        )

    recv = asyncio.create_task(receiver())
    last = time.perf_counter()
    last_sec = 0
    calm = {"speed": 0, "head": 0, "cross": 0, "rel": 0, "from": 0, "exposure": 0, "where": "", "u10": 0}
    try:
        while True:
            await asyncio.sleep(0.1)
            now = time.perf_counter()
            dt, last = now - last, now
            t = HUB.trainer
            data = t.data
            power = 0.0 if time.time() - data.updated > 3 else float(data.power)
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
                    rec.add(
                        Sample(sec, la, lo, ele, st["d"] - start, st["v"], int(power), int(data.cadence), hr, grade)
                    )
                if st["d"] >= end:
                    st["running"] = False
                    st["saved"] = rec.save(wind_summary(), zones()) or {"error": "Te kort om op te slaan"}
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
            if target is not None and st["running"] and not opt["helling"]:
                await t.set_target_power(target)
            else:
                await t.set_target_power(None)
                await t.set_grade(
                    grade if st["running"] else 0.0,
                    wind=w["head"] if st["running"] else 0.0,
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
            msg = {
                "d": round(st["d"], 2),
                "v": round(st["v"], 3),
                "power": round(power),
                "cadence": round(data.cadence),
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
                "workout": workout_state(W, target, float(ath["ftp"]), st["d"]),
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
                msg["nieuwe_rit"], W["nieuw"] = W["nieuw"], None
            await ws.send_text(json.dumps(msg))
            st["saved"] = None  # eenmalig meegestuurd
    except (WebSocketDisconnect, RuntimeError):
        pass
    finally:
        recv.cancel()
        rec.save(wind_summary(), zones())  # rit nooit kwijt bij wegklikken of crash van de browser
        await HUB.trainer.set_grade(0.0)


# ------------------------------------------------------------------ statisch


@app.get("/")
def index():
    # Garagefiets is één programma geworden: de gebruikersomgeving draait in app3d.server (poort 8001).
    return RedirectResponse("http://127.0.0.1:8001/")
