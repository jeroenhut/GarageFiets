"""Instellingen.

- Lokaal (per computer, data/local.json): waar de bibliotheek staat, welke trainer
  en hartslagmeter, of deze computer werelden bouwt.
- Gedeeld (in de bibliotheek, settings.json): FTP, zones, gewicht, fietsen, wind, Strava,
  intervals.icu en de bouwopties. Pc en laptop zien zo dezelfde instellingen.
Onbekende sleutels (van oudere versies) worden bij het lezen genegeerd.
"""

from __future__ import annotations

import copy
import json
import os
import socket
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]


def _data_dir() -> Path:
    """Lokale gegevens (instellingen, beeldcache) op een vaste plek buiten de app-map,
    zodat een nieuwe versie in een andere map ze meteen terugvindt (GF_DATA, gezet door gfenv.bat)."""
    env = os.environ.get("GF_DATA")
    if not env:
        return ROOT / "data"
    d = Path(env)
    if not (d / "local.json").exists():
        # eenmalig overnemen: uit deze map, anders uit de nieuwste oudere Garagefiets-map ernaast
        cands = [ROOT / "data" / "local.json"]
        try:
            cands += sorted(
                (
                    q / "data" / "local.json"
                    for q in ROOT.parent.iterdir()
                    if q != ROOT and (q / "app" / "server.py").exists()
                ),
                key=lambda f: f.stat().st_mtime if f.exists() else 0,
                reverse=True,
            )
        except OSError:
            pass
        for f in cands:
            if f.exists():
                try:
                    d.mkdir(parents=True, exist_ok=True)
                    (d / "local.json").write_bytes(f.read_bytes())
                    print(f"Instellingen overgenomen uit {f}")
                except OSError:
                    pass
                break
    return d


DATA = _data_dir()
LOCAL_FILE = DATA / "local.json"

LOCAL_DEFAULT = {
    "library_dir": "",  # leeg = data/library; bijv. Z:\\garagefiets op de NAS
    "image_cache": "",  # leeg = data/image_cache (hoogtemodel- en luchtfototegels; lokaal is sneller)
    "trainer_name": "KICKR",
    "hr_name": "",  # leeg = eerste hartslagmeter die gevonden wordt
    "render_here": True,  # werelden op deze computer bouwen (pc aan, laptop uit)
    "auto_render": False,  # zelfde betekenis; de app zet beide tegelijk (oudere versies kenden twee knoppen)
}


SHARED_DEFAULT = {
    "athlete": {
        "weight": 75.0,
        "ftp": 250,
        "w_kj": 20.0,  # energiereserve W′: arbeid boven FTP (kJ), zie app/reserve.py
        "max_hr": 185,
        # bovengrenzen in % FTP voor Z1..Z6 (Z7 = alles daarboven), Coggan
        "power_zones": [55, 75, 90, 105, 120, 150],
        # bovengrenzen in % max-hartslag voor Z1..Z4 (Z5 daarboven)
        "hr_zones": [60, 70, 80, 90],
    },
    "bike_kg": 8.5,  # reserve als 'bikes' leeg is
    "cda": 0.32,
    "bagage_kg": 3.0,  # kleding, schoenen, helm, bidons en gereedschap: dat weegt ook mee
    # fietsen: gewicht (kg), CdA (luchtweerstand) en banden (race/allroad/gravel)
    "bikes": [
        {"id": "race", "name": "Racefiets", "weight": 8.0, "cda": 0.32, "tire": "race"},
        {"id": "gravel", "name": "Gravelfiets", "weight": 9.8, "cda": 0.36, "tire": "gravel"},
    ],
    "bike_id": "race",
    "corners": True,  # afremmen voor bochten
    "wind": {"enabled": True},
    # fietser in de 3D-app: man of vrouw, helm en brillenglazen
    "avatar": {"rider": "man", "shell": "vent", "lens": "ice"},
    "brouter_profile": "fastbike",
    "screenshot_every_km": 5,
    "auto_lap_km": 0,  # automatisch een nieuwe ronde om de zoveel km (0 = alleen handmatig, toets L)
    "strava": {"client_id": "", "client_secret": "", "auto_upload": False},
    "intervals": {"athlete_id": "", "api_key": "", "auto_upload": False},
    "sound": {"enabled": True, "volume": 0.6},
    "standaard_weg": [],  # standaardtrainingen die de gebruiker uit de lijst heeft gehaald
    "workout_laps": True,  # elke workoutstap wordt een ronde
    # bouwopties: luchtfoto's (ortho; met Cesium ion-token scherper), meshopt-compressie van de tegels
    "world3d": {"ortho": True, "gebouwen3d": True, "meshopt": True, "ion_token": ""},
    "unreal": {"ion_token": ""},  # oude plek van het Cesium ion-token (≤ 12.11); wordt nog gelezen
}


def _deep_update(base: dict, upd: dict, template: dict):
    """Neemt waarden over uit `upd`, ook in geneste blokken. Alleen sleutels die in `template` staan: een onbekende
    sleutel van de browser komt zo nooit in de instellingen."""
    for k, v in upd.items():
        if k not in template:
            continue
        if isinstance(template[k], dict) and isinstance(v, dict):
            _deep_update(base.setdefault(k, {}), v, template[k])
        else:
            base[k] = v


def read_json_retry(p: Path, default=None):
    """JSON lezen dat op de NAS net vervangen kan worden: bij 'Toegang geweigerd' of een half
    geschreven bestand even wachten en opnieuw proberen."""
    for i in range(6):
        try:
            return json.loads(p.read_text("utf-8"))
        except FileNotFoundError:
            return {} if default is None else default
        except (PermissionError, json.JSONDecodeError):
            if i == 5:
                if default is not None:
                    return default
                raise
            time.sleep(0.05 * (i + 1))


def _read(p: Path) -> dict:
    try:
        return read_json_retry(p)
    except json.JSONDecodeError:
        return {}


def bewaar_heel(p: Path, data: bytes):
    """Zet iets in een cache die meer programma's tegelijk gebruiken. Een lezer ziet het hele bestand of niets, en twee
    schrijvers met hetzelfde bestand zitten elkaar niet in de weg."""
    import threading

    p.parent.mkdir(parents=True, exist_ok=True)
    tmp = p.with_name(f"{p.name}.{socket.gethostname()}.{os.getpid()}.{threading.get_ident()}")
    tmp.write_bytes(data)
    try:
        os.replace(tmp, p)
    except PermissionError:  # Windows: een ander leest het net, dus het staat er al
        tmp.unlink(missing_ok=True)
        if not p.exists():
            raise


def write_json(p: Path, data):
    """Schrijft via een tijdelijk bestand, zodat een gelijktijdige lezer (andere pc) nooit half bestand ziet."""
    import threading

    p.parent.mkdir(parents=True, exist_ok=True)
    tmp = p.with_name(f".{p.name}.{socket.gethostname()}.{os.getpid()}.{threading.get_ident()}.tmp")
    text = json.dumps(data, ensure_ascii=False, indent=1)
    tmp.write_text(text, "utf-8")
    # Windows/netwerkschijf: vervangen mislukt even ('Toegang geweigerd') als iemand het bestand net leest
    for attempt in range(12):
        try:
            os.replace(tmp, p)
            return
        except PermissionError:
            time.sleep(0.05 * (attempt + 1))
    try:  # laatste redmiddel: direct overschrijven
        p.write_text(text, "utf-8")
    finally:
        try:
            tmp.unlink()
        except OSError:
            pass


def local() -> dict:
    c = copy.deepcopy(LOCAL_DEFAULT)
    _deep_update(c, _read(LOCAL_FILE), LOCAL_DEFAULT)
    return c


class GeenBibliotheek(OSError):
    """De map met routes en ritten is er niet, bijvoorbeeld omdat de NAS uit staat."""


_gezien: dict[Path, float] = {}


def zorg_voor(p: Path) -> Path:
    """Maakt een map als hij er nog niet is, en controleert dat hooguit eens per drie seconden. Op een NAS kost elke controle
    een ritje over het netwerk, en het scherm Trainen vraagt dezelfde map honderden keren achter elkaar op."""
    if time.monotonic() - _gezien.get(p, -9.0) >= 3:
        p.mkdir(parents=True, exist_ok=True)
        _gezien[p] = time.monotonic()
    return p


def library() -> Path:
    """De map met routes, werelden, ritten en gedeelde instellingen. Staat vaak op een NAS; is die weg, dan komt er een
    GeenBibliotheek met een uitleg voor de gebruiker."""
    d = local()["library_dir"].strip()
    p = Path(d) if d else (ROOT / "data" / "library" if (ROOT / "data" / "library").exists() else DATA / "library")
    try:
        zorg_voor(p / "routes")
        zorg_voor(p / "rides")
    except OSError as e:
        raise GeenBibliotheek(
            f"De map {p} met je routes is niet bereikbaar. Staat de NAS aan en is de schijf verbonden? Herlaad daarna de pagina."
        ) from e
    return p


def image_cache() -> Path:
    d = local()["image_cache"].strip()
    return Path(d) if d else DATA / "image_cache"


def shared() -> dict:
    c = copy.deepcopy(SHARED_DEFAULT)
    _deep_update(c, _read(library() / "settings.json"), SHARED_DEFAULT)
    return c


def save(local_upd: dict | None = None, shared_upd: dict | None = None):
    """Slaat instellingen op: `local_upd` voor deze computer, `shared_upd` voor de bibliotheek (alle computers). Geeft
    meteen de nieuwe stand terug."""
    if local_upd:
        c = local()
        _deep_update(c, local_upd, LOCAL_DEFAULT)
        if c["library_dir"]:
            Path(c["library_dir"]).mkdir(parents=True, exist_ok=True)  # faalt netjes als de share niet bereikbaar is
        write_json(LOCAL_FILE, c)
    if shared_upd:
        c = shared()
        _deep_update(c, shared_upd, SHARED_DEFAULT)
        write_json(library() / "settings.json", c)
    return {"local": local(), "shared": shared(), "host": socket.gethostname(), "library": str(library())}
