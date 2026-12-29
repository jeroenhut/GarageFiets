"""Logboek (15.8.2): één tekstbestand per dag met alles wat helpt om een fout te vinden.

Wat erin komt: alles wat de server op het scherm zet (ook van de bouwer), mislukte aanvragen, de stappen van elke bouw met
hun duur, trainer en hartslagmeter (alleen verbonden of niet), en wat het scherm doorgeeft (web3d/logboek.js): fouten, en
tijdens het fietsen elke 15 seconden hoe soepel het loopt. Geen vermogen, hartslag, gewicht of instellingen.
Sleutels en de gebruikersnaam van Windows worden bij het schrijven al weggehaald.
De bestanden staan op deze computer (data/logboek), niet op de NAS, en blijven zeven dagen bewaard.
"""

from __future__ import annotations

import atexit
import faulthandler
import io
import json
import logging
import platform
import re
import sys
import threading
import time
import zipfile
from pathlib import Path

from fastapi import APIRouter
from fastapi.responses import Response
from pydantic import BaseModel

from . import config

DAGEN, MAX = 7, 12_000_000  # per dag hooguit 12 MB
router = APIRouter(prefix="/api3d/logboek")
_slot = threading.RLock()
_geheim: tuple[str, ...] = ()
_aan = False


def map_() -> Path:
    p = config.DATA / "logboek"
    p.mkdir(parents=True, exist_ok=True)
    return p


_VORMEN = [
    # eerst tot de volgende schuine streep (een gebruikersnaam kan spaties hebben), dan pas tot de eerste spatie
    (re.compile(r"(?i)([a-z]:[\\/]+users[\\/]+)[^\\/\"':*?<>|\n]+(?=[\\/])"), r"\1..."),
    (re.compile(r"[\w.+-]+@[\w-]+(\.[\w-]+)+"), "[e-mail]"),
    (re.compile(r"(?i)([a-z]:[\\/]+users[\\/]+|/home/|/Users/)[^\\/\s\"']+"), r"\1..."),
    (re.compile(r"eyJ[\w-]{10,}(\.[\w-]+)*"), "[sleutel]"),
    (re.compile(r"(?i)(bearer\s+)[\w.~+/=-]+"), r"\1[sleutel]"),
    (
        re.compile(
            r"(?i)((?:access_|refresh_|client_)?(?:token|secret|api_?key|password|code|key)[\"']?\s*[=:]\s*[\"']?)[\w.~+/-]{6,}"
        ),
        r"\1[sleutel]",
    ),
]


def geheimen():
    """Sleutels uit de instellingen onthouden, zodat ze nooit in het logboek komen."""
    global _geheim
    uit = set()

    def zoek(x, naam=""):
        if isinstance(x, dict):
            for k, v in x.items():
                zoek(v, str(k))
        elif isinstance(x, list):
            for v in x:
                zoek(v, naam)
        elif isinstance(x, str) and len(x) >= 6 and re.search(r"(?i)token|secret|key|pass", naam):
            uit.add(x)

    try:
        zoek(config.shared())
        _geheim = tuple(uit)
    except Exception:  # bibliotheek even niet bereikbaar: houd wat we hadden
        pass


def schoon(t: str) -> str:
    for g in _geheim:
        t = t.replace(g, "[sleutel]")
    for vorm, door in _VORMEN:
        t = vorm.sub(door, t)
    return t


def regel(soort: str, tekst: str):
    """Eén regel erbij. Mag nooit iets laten mislukken."""
    try:
        nu = time.time()
        kop = time.strftime("%H:%M:%S", time.localtime(nu)) + f".{int(nu % 1 * 1000):03d} {soort:<7}"
        tekst = schoon(str(tekst)).rstrip()
        with _slot:
            p = map_() / time.strftime("logboek-%Y-%m-%d.txt", time.localtime(nu))
            if p.exists() and p.stat().st_size > MAX:
                return
            with p.open("a", encoding="utf-8") as f:
                for r in tekst.splitlines() or [""]:
                    f.write(f"{kop} {r[:2000]}\n")
    except Exception:
        pass


class _Mee(io.TextIOBase):
    """Alles wat naar het zwarte venster gaat, ook in het logboek."""

    def __init__(self, echt):
        self.echt, self.rest = echt, threading.local()

    def write(self, s):
        """Geeft tekst door aan het venster en schrijft elke hele regel ook in het logboek. Een halve regel wacht tot de
        rest komt, per thread apart."""
        try:
            self.echt.write(s)
        except Exception:  # geen venster, of een teken dat het venster niet kent
            pass
        t = getattr(self.rest, "t", "") + s
        *af, self.rest.t = t.split("\n")
        if af:
            regel("server", "\n".join(af))
        return len(s)

    def flush(self):
        try:
            self.echt.flush()
        except Exception:
            pass

    def isatty(self):
        return bool(getattr(self.echt, "isatty", lambda: False)())

    def fileno(self):
        return self.echt.fileno()

    @property
    def encoding(self):
        return getattr(self.echt, "encoding", "utf-8")


class _Rustig(logging.Filter):
    """Gelukte opvragingen weglaten (het menu vraagt tijdens een bouw elke paar tellen de stand)."""

    def filter(self, r):
        """Houdt gewone geslaagde GET-verzoeken uit het logboek. Anders verdwijnt een fout tussen duizenden opgevraagde
        tegels."""
        try:
            _, methode, pad, _, code = r.args
        except (TypeError, ValueError):
            return True
        if "/logboek/" in pad or "favicon" in pad:
            return code >= 500
        return code >= 400 or methode != "GET"


class _Naar(logging.Handler):
    def emit(self, r):
        regel("server", self.format(r))


def _omgeving():
    versie = (config.ROOT / "VERSION").read_text("utf-8").strip()
    regel("start", f"Garagefiets {versie}, Python {platform.python_version()}, {platform.platform()}")


def _sensoren():
    """Alleen verbonden, zoeken of kwijt; niet hoe de meter heet."""
    vorig = {}
    while True:
        time.sleep(3)
        try:
            from .server import HUB

            for naam in ("trainer", "hr"):
                s = str(getattr(getattr(HUB, naam, None), "status", ""))
                s = re.sub(r"(verbonden|verbinden) met .*?(?=\s\(|…|$)", r"\1", s)
                if s and vorig.get(naam) != s:
                    vorig[naam] = s
                    regel("sensor", f"{'trainer' if naam == 'trainer' else 'hartslag'}: {s}")
        except Exception:
            pass


def begin():
    """Aanzetten, één keer, door app3d.server."""
    global _aan
    if _aan:
        return
    _aan = True
    geheimen()
    for p in sorted(map_().glob("logboek-*.txt"))[:-DAGEN]:
        p.unlink(missing_ok=True)
    _omgeving()
    sys.stdout, sys.stderr = _Mee(sys.stdout), _Mee(sys.stderr)
    logging.getLogger("uvicorn.access").addFilter(_Rustig())
    for naam in ("uvicorn.error", "uvicorn.access"):
        logging.getLogger(naam).addHandler(_Naar())
    try:  # een harde klap in een onderdeel laat anders niets achter
        faulthandler.enable((map_() / "crash.txt").open("a", encoding="utf-8"))
    except Exception:
        pass
    atexit.register(lambda: regel("start", "Netjes afgesloten"))
    threading.Thread(target=_sensoren, daemon=True).start()


# ------------------------------------------------------------------ bouwen
_stap: dict[str, tuple[str, str, float]] = {}


def bouw(slug: str, s: dict):
    """Van pipeline.set_status: elke nieuwe stap van een bouw één regel, met hoe lang de vorige duurde."""
    staat = str(s.get("state") or "")
    kern = re.sub(r"\d+([.,]\d+)?", "#", str(s.get("stage") or ""))
    vorig = _stap.get(slug)
    if not staat or (vorig and vorig[:2] == (staat, kern)):
        return
    _stap[slug] = (staat, kern, time.time())
    duur = f" (vorige stap {time.time() - vorig[2]:.0f} s)" if vorig else ""
    fout = f" FOUT: {s.get('error')}" if staat == "error" else ""
    regel("bouw", f"{slug}: {staat}, {s.get('stage')}, {s.get('pct', 0)}%{duur}{fout}")


# ------------------------------------------------------------------ voor het scherm
class Regels(BaseModel):
    regels: list[str]


@router.post("/regels")
def regels(b: Regels):
    for r in b.regels[:400]:
        regel("scherm", r[:4000])
    return {"ok": True}


def _werelden() -> dict:
    """Bouwstatus van alle werelden, voor in de zip met het logboek."""
    uit = {}
    for p in sorted((config.library() / "worlds").glob("*/status.json")):
        try:
            s = json.loads(p.read_text("utf-8"))
            uit[p.parent.name] = {k: s.get(k) for k in ("state", "stage", "pct", "error", "updated", "built", "stats")}
        except Exception as e:
            uit[p.parent.name] = {"state": "onleesbaar", "error": str(e)}
    return uit


def tussen(van: float, tot: float) -> str:
    """Alleen de regels van dit stuk tijd, met de dag ervoor. Voor het delen van één rit."""
    geheimen()
    uit = []
    with _slot:
        for p in sorted(map_().glob("logboek-*.txt")):
            dag = p.stem[8:]
            if (
                not time.strftime("%Y-%m-%d", time.localtime(van))
                <= dag
                <= time.strftime("%Y-%m-%d", time.localtime(tot))
            ):
                continue
            for r in p.read_text("utf-8", errors="replace").splitlines():
                try:
                    t = time.mktime(time.strptime(f"{dag} {r[:8]}", "%Y-%m-%d %H:%M:%S"))
                except ValueError:
                    continue
                if van <= t <= tot:
                    uit.append(f"{dag} {r}")
    return schoon("\n".join(uit))


def inhoud():
    """De bestanden om op te sturen, als (naam, tekst): het logboek van de laatste dagen en de stand van de werelden."""
    geheimen()
    with _slot:
        for p in [*sorted(map_().glob("logboek-*.txt"))[-3:], map_() / "crash.txt"]:
            if p.is_file() and p.stat().st_size:
                # nog een keer schoonmaken: een sleutel kan later zijn ingesteld
                yield p.name, schoon(p.read_text("utf-8", errors="replace"))
        info = dict(
            versie=(config.ROOT / "VERSION").read_text("utf-8").strip(),
            gemaakt=time.strftime("%Y-%m-%d %H:%M"),
            python=platform.python_version(),
            systeem=platform.platform(),
            bouwt_hier=bool(config.local().get("render_here")),
        )
        try:
            info["werelden"] = _werelden()
        except Exception as e:
            info["werelden"] = f"niet te lezen: {e}"
        yield "stand.json", schoon(json.dumps(info, ensure_ascii=False, indent=1))


@router.get("/zip")
def zip_():
    """Het logboek van de laatste dagen in één bestand."""
    b = io.BytesIO()
    with zipfile.ZipFile(b, "w", zipfile.ZIP_DEFLATED) as z:
        for naam, tekst in inhoud():
            z.writestr(naam, tekst)
    naam = time.strftime("garagefiets-logboek-%Y%m%d-%H%M.zip")
    return Response(
        b.getvalue(), media_type="application/zip", headers={"Content-Disposition": f'attachment; filename="{naam}"'}
    )
