"""Een rit opnemen zonder hem kwijt te raken (15.12).

Elke seconde gaat er een regel naar deze computer zelf, naast local.json in ritten/<id>/klad.jsonl. Pas als de rit klaar is
gaat hij naar de bibliotheek (vaak een NAS). Lukt dat niet, dan blijft hij hier staan en probeert `start()` het elke minuut
opnieuw. Stopt de app onderweg, dan staat het klad er nog: binnen WACHT rij je verder, daarna wordt het gewoon een rit."""

from __future__ import annotations

import json
import os
import shutil
import threading
import time
import traceback
from dataclasses import astuple
from datetime import datetime
from pathlib import Path

from . import config
from .fitfile import Sample, summarize, write_activity

MIN_SAMPLES = 60  # minimaal 1 minuut rijden voordat een rit wordt opgeslagen
WACHT = 900  # s dat een onderbroken rit klaar blijft staan om verder te rijden
STAND = 5  # s tussen twee volledige standen in het klad

_slot = threading.RLock()
_bezig: set[str] = set()  # ritten die nu open staan: daar blijft de opruimer af
na_opslaan = None  # functie(map): na aankomst in de bibliotheek (uploaden); gezet door server.py


def hier() -> Path:
    """Ritten op deze computer die nog niet in de bibliotheek staan."""
    return config.LOCAL_FILE.parent / "ritten"


def _vrij(naam: str) -> str:
    """Een naam die hier en in de bibliotheek nog niet bestaat (twee ritten in dezelfde minuut)."""

    def bezet(n):
        if n in _bezig or (hier() / n).exists():
            return True
        try:
            return (config.library() / "rides" / n).exists()
        except OSError:
            return False

    uit, i = naam, 2
    while bezet(uit):
        uit, i = f"{naam}-{i}", i + 1
    return uit


class Recorder:
    """Neemt een rit op. Elke seconde gaat meteen naar een kladbestand op deze computer, zodat een storing of een NAS
    die wegvalt geen rit kost. Pas bij `finish` wordt het een FIT-bestand."""

    def __init__(self, slug: str, name: str, rid: str | None = None):
        self.slug, self.name = slug, name
        with _slot:
            self.id = rid or _vrij(f"{datetime.now():%Y-%m-%d_%H%M}_{slug}"[:76])
            _bezig.add(self.id)
        self.samples: list[Sample] = []
        self.pauses: list[list[float]] = []
        self.lap_marks: list[tuple[int, str]] = []  # (index eerste sample van nieuwe ronde, oorzaak)
        self.demo = False  # demo: niets bewaren
        self.stand: dict = {}  # laatste volledige stand (zie bewaar_stand)
        self.route: dict | None = None  # onderweg aangepaste route (zie bewaar_route)
        self.uitslag: dict | None = None
        self._f = None
        self._stand_op = 0.0
        self._klaar = self._gewaarschuwd = False
        self._bewaar = threading.Lock()

    @property
    def dir(self) -> Path:
        return hier() / self.id

    # -------------------------------------------------------------- opnemen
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
        self._schrijf(["s", *astuple(s)])

    def pause(self, t):
        self.pauses.append([t, t])

    def resume(self, t):
        if self.pauses and self.pauses[-1][0] == self.pauses[-1][1]:
            self.pauses[-1][1] = t

    # -------------------------------------------------------------- klad
    def _schrijf(self, regel):
        """Mag de rit nooit storen: een volle schijf geeft één melding en verder niets."""
        if self.demo or self._klaar:
            return
        try:
            if self._f is None:
                self.dir.mkdir(parents=True, exist_ok=True)
                nieuw = not (self.dir / "klad.jsonl").exists()
                self._f = open(self.dir / "klad.jsonl", "a", encoding="utf-8")
                # na een stroomstoring kan de laatste regel half zijn: begin altijd op een nieuwe
                self._f.write(json.dumps(["rit", self.slug, self.name]) + "\n" if nieuw else "\n")
            self._f.write(json.dumps(regel) + "\n")
            self._f.flush()
            if regel[0] == "stand":
                os.fsync(self._f.fileno())
        except (OSError, ValueError, TypeError) as e:
            if not self._gewaarschuwd:
                self._gewaarschuwd = True
                print("Rit tussentijds bewaren lukt niet:", e)

    def bewaar_stand(self, maak, direct=False):
        """Alles om verder te kunnen rijden. maak() wordt alleen aangeroepen als het weer tijd is."""
        nu = time.monotonic()
        if not self.samples or (not direct and nu - self._stand_op < STAND):
            return
        self._stand_op = nu
        self.stand = {**maak(), "pauzes": self.pauses, "rondes": self.lap_marks}
        self._schrijf(["stand", self.stand])

    def bewaar_route(self, route: dict):
        """De route is tijdens de rit veranderd. Die gaat één keer het klad in, niet elke vijf seconden: hij is groot."""
        self.route = route
        self._schrijf(["route", route])

    @classmethod
    def uit_klad(cls, rid: str) -> Recorder | None:
        """Opent een onderbroken rit opnieuw uit het klad. None als er niets te lezen valt of als de rit al open is."""
        rec = None
        with _slot:  # nooit twee keer dezelfde rit openen (opruimer en verder rijden tegelijk)
            if rid in _bezig:
                return None
            _bezig.add(rid)
        try:
            tekst = (hier() / rid / "klad.jsonl").read_text("utf-8", errors="replace")
        except OSError:
            _bezig.discard(rid)
            return None
        for regel in tekst.splitlines():
            try:
                soort, *w = json.loads(regel)
                if soort == "rit":
                    rec = rec or cls(w[0], w[1], rid)
                elif soort == "s":
                    rec.samples.append(Sample(*w))
                elif soort == "stand":
                    rec.stand = w[0]
                elif soort == "route":
                    rec.route = w[0]
            except (ValueError, TypeError, IndexError, AttributeError):
                continue  # halve regel
        if rec is None:
            _bezig.discard(rid)
            return None
        rec.pauses = [list(p) for p in rec.stand.get("pauzes", [])]
        rec.lap_marks = [tuple(x) for x in rec.stand.get("rondes", [])]
        if rec.samples and not (rec.pauses and rec.pauses[-1][0] == rec.pauses[-1][1]):
            rec.pause(rec.samples[-1].t)  # de tijd dat de app uit stond is pauze
        return rec

    def weg(self):
        """Niet de moeite van het opslaan waard: klad weggooien."""
        self._klaar = True
        self.sluit()
        if not self.uitslag:
            shutil.rmtree(self.dir, ignore_errors=True)

    def sluit(self):
        """Niet meer schrijven. Het klad blijft staan: verder rijden of opslaan kan nog."""
        if self._f:
            try:
                self._f.close()
            except OSError:
                pass
            self._f = None
        _bezig.discard(self.id)

    # -------------------------------------------------------------- opslaan
    def save(
        self, wind_info: dict | None = None, zones: dict | None = None, reserve: dict | None = None
    ) -> dict | None:
        """Eerst een complete rit op deze computer, daarna naar de bibliotheek. None: te kort."""
        with self._bewaar:
            if self.uitslag or self._klaar:
                return self.uitslag
            if self.demo or len(self.samples) < MIN_SAMPLES:
                return None  # het klad blijft: je kunt nog doorrijden
            zones = zones or self.stand.get("zones") or {}
            wind_info = wind_info or self.stand.get("wind")
            ftp = float(zones.get("ftp") or 0) or None
            self.dir.mkdir(parents=True, exist_ok=True)
            pauses = [tuple(p) for p in self.pauses if p[1] > p[0]]
            laps = self.lap_ranges()
            (self.dir / "ride.fit").write_bytes(write_activity(self.samples, pauses, ftp, laps=laps))
            summary = {
                "id": self.id,
                "route": self.slug,
                "name": self.name,
                "date": self.samples[0].t,
                "einde": self.samples[-1].t,
                **summarize(self.samples, ftp),
                "wind": wind_info,
                "zones": zones or None,
                "reserve": reserve,
                "laps": self._rondes(laps, ftp),
            }
            config.write_json(self.dir / "summary.json", summary)
            self._klaar = True
            self.sluit()
            binnen = threading.Event()
            threading.Thread(target=self._weg, args=(binnen,), daemon=True).start()
            # een weggevallen netwerkschijf kan een halve minuut hangen: daar wacht je op het eindscherm niet op
            self.uitslag = {**summary, "nog_hier": not binnen.wait(5)}
            return self.uitslag

    def _weg(self, binnen):
        d = breng_weg(self.id)
        if d or not self.dir.exists():  # de opruimer kan net voor zijn geweest
            binnen.set()
        if d:
            _na(d)

    def _rondes(self, laps, ftp):
        """Samenvatting per ronde, voor de lijst met ritten. Afstand telt vanaf het laatste punt van de vorige ronde,
        zodat er geen meters tussen vallen."""
        uit = []
        for n, (a, b, kind) in enumerate(laps, 1):
            L = summarize(self.samples[a : b + 1], ftp)
            d0 = self.samples[a - 1].dist if a else self.samples[0].dist
            uit.append(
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
        return uit


# ------------------------------------------------------------------ van deze computer naar de bibliotheek
def _na(d: Path):
    if na_opslaan:
        try:
            na_opslaan(d)
        except Exception:
            traceback.print_exc()


def breng_weg(rid: str) -> Path | None:
    """Een complete rit naar de bibliotheek. Geeft de map daar, of None als het (nog) niet lukt of er al stond."""
    van = hier() / rid
    with _slot:
        try:
            if not (van / "summary.json").exists():
                return None
            naar = config.library() / "rides" / rid
            nieuw = not (naar / "summary.json").exists()
            if nieuw:
                naar.mkdir(parents=True, exist_ok=True)
                fit = (van / "ride.fit").read_bytes()
                (naar / "ride.fit").write_bytes(fit)
                if (naar / "ride.fit").read_bytes() != fit:
                    raise OSError("ride.fit kwam niet goed over")
                for p in sorted((van / "shots").glob("*.jpg")):
                    (naar / "shots").mkdir(exist_ok=True)
                    shutil.copyfile(p, naar / "shots" / p.name)
                # als laatste: met dit bestand telt de rit mee in de lijst
                config.write_json(naar / "summary.json", json.loads((van / "summary.json").read_text("utf-8")))
            shutil.rmtree(van, ignore_errors=True)
            return naar if nieuw else None
        except (OSError, ValueError) as e:
            print(f"Rit {rid} blijft nog op deze computer staan: {e}")
            return None


def onderbroken(slug: str | None = None) -> list[str]:
    """Kladden van ritten die niet open staan, de nieuwste eerst. Met slug: alleen die route."""
    uit = []
    for p in hier().glob("*/klad.jsonl"):
        rid = p.parent.name
        if rid in _bezig or (p.parent / "summary.json").exists():
            continue
        try:
            if slug is None or json.loads(p.open(encoding="utf-8").readline())[1] == slug:
                uit.append((p.stat().st_mtime, rid))
        except (OSError, ValueError, IndexError):
            continue
    return [rid for _, rid in sorted(uit, reverse=True)]


def oud(rid: str) -> bool:
    try:
        return time.time() - (hier() / rid / "klad.jsonl").stat().st_mtime > WACHT
    except OSError:
        return False


def ruim_op(alles=False):
    """Onderbroken ritten afmaken (met alles=True ook de verse) en wegbrengen wat nog hier staat."""
    for rid in onderbroken():
        if alles or oud(rid):
            rec = Recorder.uit_klad(rid)
            if rec:
                print(f"Onderbroken rit {rid} alsnog opslaan")
                try:
                    if rec.save() is None:
                        rec.weg()
                finally:
                    rec.sluit()
    for p in list(hier().glob("*/summary.json")):
        d = breng_weg(p.parent.name)
        if d:
            print(f"Rit {p.parent.name} staat nu in de bibliotheek")
            _na(d)


def start(elke=60):
    """Ruimt elke `elke` seconden op de achtergrond ritten op die nog op deze computer staan, bijvoorbeeld omdat de NAS
    uit stond."""

    def lus():
        while True:
            try:
                ruim_op()
            except Exception:
                traceback.print_exc()
            time.sleep(elke)

    threading.Thread(target=lus, daemon=True).start()
