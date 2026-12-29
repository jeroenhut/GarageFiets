"""Workouts: .zwo (Zwift/intervals.icu), .erg/.mrc en geplande workouts uit intervals.icu.

Een workout is een lijst stappen met een duur en een vermogen als fractie van FTP
(begin en eind, zodat ook ramps kunnen). 'free' stappen zijn vrij fietsen: dan
gaat de Kickr terug naar de helling van de route.
"""

from __future__ import annotations

import math
import re
import xml.etree.ElementTree as ET
from dataclasses import asdict, dataclass, field
from datetime import date, timedelta

import httpx

from . import reserve


@dataclass
class Step:
    """Eén stap van een workout. Begin en eind verschillen bij een oplopende stap."""

    duration: float  # seconden
    start: float  # fractie FTP aan het begin
    end: float  # fractie FTP aan het eind (ramp)
    free: bool = False
    cadence: int | None = None
    label: str = ""
    texts: list = field(default_factory=list)  # [(offset s, tekst)]


@dataclass
class Workout:
    """Een training als rij stappen, los van waar hij vandaan komt (.zwo, .erg, .mrc, intervals.icu of standaard)."""

    name: str
    steps: list[Step]
    description: str = ""

    @property
    def duration(self) -> float:
        return sum(s.duration for s in self.steps)

    def at(self, t: float):
        """(stapindex, tijd in stap, doelfractie FTP of None bij vrij)."""
        acc = 0.0
        for i, s in enumerate(self.steps):
            if t < acc + s.duration:
                x = t - acc
                frac = None if s.free else s.start + (s.end - s.start) * x / max(s.duration, 1)
                return i, x, frac
            acc += s.duration
        return len(self.steps), 0.0, None

    def step_start(self, i: int) -> float:
        return sum(s.duration for s in self.steps[:i])

    def to_dict(self):
        return {
            "name": self.name,
            "description": self.description,
            "duration": self.duration,
            "steps": [asdict(s) for s in self.steps],
        }

    @staticmethod
    def from_dict(d):
        return Workout(d["name"], [Step(**s) for s in d["steps"]], d.get("description", ""))


def _f(el, *names, default=None):
    for n in names:
        v = el.get(n) or el.get(n.lower())
        if v is not None:
            return float(v)
    return default


def parse_zwo(text: str) -> Workout:
    """Leest een Zwift-workout (.zwo). Herhalingen worden uitgeschreven tot losse stappen, zodat de rest van het
    programma alleen rijen kent."""
    root = ET.fromstring(text.encode("utf-8") if isinstance(text, str) else text)
    name = (root.findtext("name") or "Workout").strip()
    desc = (root.findtext("description") or "").strip()
    wk = root.find("workout")
    if wk is None:
        raise ValueError("Geen <workout> in dit .zwo-bestand")
    steps: list[Step] = []
    for el in wk:
        tag = el.tag.lower()
        cad = el.get("Cadence")
        cad = int(float(cad)) if cad else None
        texts = [(float(t.get("timeoffset", 0)), t.get("message", "")) for t in el.findall("textevent")]
        if tag == "steadystate":
            p = _f(el, "Power", default=0.6)
            steps.append(Step(_f(el, "Duration", default=60), p, p, cadence=cad, texts=texts))
        elif tag in ("warmup", "cooldown", "ramp"):
            lo, hi = _f(el, "PowerLow", default=0.5), _f(el, "PowerHigh", default=0.75)
            steps.append(
                Step(
                    _f(el, "Duration", default=300),
                    lo,
                    hi,
                    cadence=cad,
                    texts=texts,
                    label={"warmup": "Opwarmen", "cooldown": "Uitrijden"}.get(tag, ""),
                )
            )
        elif tag == "intervalst":
            reps = int(_f(el, "Repeat", default=1))
            on, off = _f(el, "OnDuration", default=60), _f(el, "OffDuration", default=60)
            pon, poff = _f(el, "OnPower", default=1.0), _f(el, "OffPower", default=0.5)
            for r in range(reps):
                steps.append(
                    Step(on, pon, pon, cadence=cad, label=f"Interval {r + 1}/{reps}", texts=texts if r == 0 else [])
                )
                steps.append(Step(off, poff, poff, label=f"Herstel {r + 1}/{reps}"))
        elif tag in ("freeride", "maxeffort"):
            steps.append(
                Step(
                    _f(el, "Duration", default=300),
                    0,
                    0,
                    free=True,
                    label="Vrij fietsen" if tag == "freeride" else "Alles geven",
                    texts=texts,
                )
            )
    if not steps:
        raise ValueError("Workout zonder stappen")
    return Workout(name, steps, desc)


def parse_erg(text: str, ftp: float, name: str = "Workout") -> Workout:
    """.erg (watt) of .mrc (procent): [COURSE DATA] met 'minuten waarde' regels."""
    is_pct = "PERCENT" in text.upper()
    m = re.search(r"\[COURSE DATA\](.*?)\[END COURSE DATA\]", text, re.S | re.I)
    rows = []
    for line in (m[1] if m else text).splitlines():
        parts = line.split()
        if len(parts) >= 2:
            try:
                rows.append((float(parts[0]) * 60, float(parts[1])))
            except ValueError:
                pass
    nm = re.search(r"FILE ?NAME\s*=\s*(.+)", text, re.I) or re.search(r"DESCRIPTION\s*=\s*(.+)", text, re.I)
    steps = []
    for (t0, v0), (t1, v1) in zip(rows, rows[1:]):
        if t1 <= t0:
            continue
        f0, f1 = (v0 / 100, v1 / 100) if is_pct else (v0 / ftp, v1 / ftp)
        steps.append(Step(t1 - t0, f0, f1))
    if not steps:
        raise ValueError("Geen stappen gevonden in dit bestand")
    return Workout(nm[1].strip() if nm else name, steps)


def parse_file(filename: str, text: str, ftp: float) -> Workout:
    if filename.lower().endswith(".zwo"):
        return parse_zwo(text)
    return parse_erg(text, ftp, filename.rsplit(".", 1)[0])


# ------------------------------------------------------------------ intervals.icu

ICU = "https://intervals.icu/api/v1"


def icu_auth(api_key: str):
    return ("API_KEY", api_key)


def icu_planned(athlete_id: str, api_key: str, days_back: int = 1, days_ahead: int = 7) -> list[dict]:
    """Geplande trainingen uit de agenda van intervals.icu, standaard van gisteren tot en met volgende week."""
    today = date.today()
    r = httpx.get(
        f"{ICU}/athlete/{athlete_id}/events",
        auth=icu_auth(api_key),
        timeout=30,
        params={
            "oldest": (today - timedelta(days=days_back)).isoformat(),
            "newest": (today + timedelta(days=days_ahead)).isoformat(),
            "category": "WORKOUT",
        },
    )
    r.raise_for_status()
    out = []
    for e in r.json():
        if e.get("type") not in (None, "Ride", "VirtualRide"):
            continue
        out.append(
            {
                "id": e["id"],
                "name": e.get("name") or "Workout",
                "date": (e.get("start_date_local") or "")[:10],
                "load": e.get("icu_training_load"),
                "moving_time": e.get("moving_time"),
            }
        )
    return out


def icu_workout(athlete_id: str, api_key: str, event_id) -> Workout:
    r = httpx.get(f"{ICU}/athlete/{athlete_id}/events/{event_id}/download.zwo", auth=icu_auth(api_key), timeout=30)
    r.raise_for_status()
    return parse_zwo(r.text)


def icu_atleet(athlete_id: str, api_key: str, ftp: float) -> dict:
    """FTP, maximale hartslag en energiereserve (W′) uit intervals.icu, van de laatste 90 dagen. Wat er ontbreekt blijft
    weg, dan houdt de app wat er staat. De reserve is de grootste van twee: je beste losse inspanning, en wat je in een hele
    rit verbruikte. Voor dat tweede rekenen we de drie ritten na waarin intervals.icu de diepste stand zag, met je FTP van
    nu; toen stond die misschien anders."""

    def haal(pad, **params):
        r = httpx.get(f"{ICU}/{pad}", auth=icu_auth(api_key), timeout=30, params=params)
        r.raise_for_status()
        return r.json()

    ik = f"athlete/{athlete_id}"
    sport = next((s for s in haal(f"{ik}/sport-settings") or [] if "Ride" in (s.get("types") or [])), {})
    uit = {}
    if sport.get("ftp"):
        uit["ftp"] = round(sport["ftp"])
    if sport.get("max_hr"):
        uit["max_hr"] = round(sport["max_hr"])
    ftp = float(uit.get("ftp") or ftp)
    lijst = (haal(f"{ik}/power-curves.json", curves="90d", type="Ride") or {}).get("list") or [{}]
    w = reserve.uit_curve(lijst[0].get("secs") or [], lijst[0].get("values") or [], ftp)
    if w:
        uit["w_kj"], uit["uit"] = w["kj"], {"seconden": w["seconden"], "watt": w["watt"]}
    try:
        ritten = haal(
            f"{ik}/activities",
            oldest=(date.today() - timedelta(days=90)).isoformat(),
            newest=date.today().isoformat(),
            fields="id,type,start_date_local,icu_max_wbal_depletion",
        )
        diep = [q for q in ritten if q.get("type") in ("Ride", "VirtualRide") and q.get("icu_max_wbal_depletion")]
        diep.sort(key=lambda q: -q["icu_max_wbal_depletion"])
        for q in diep[:3]:
            s = {c["type"]: c.get("data") or [] for c in haal(f"activity/{q['id']}/streams.json", types="time,watts")}
            kj = math.ceil(2 * reserve.uit_rit(s.get("time") or [], s.get("watts") or [], ftp)) / 2
            if reserve.GRENS[0] < kj < reserve.GRENS[1] and kj > uit.get("w_kj", 0):
                uit["w_kj"], uit["uit"] = kj, {"rit": (q.get("start_date_local") or "")[:10]}
    except (
        httpx.HTTPError,
        ValueError,
        KeyError,
        TypeError,
        AttributeError,
    ) as e:  # dan geldt alleen de losse inspanning
        print("intervals.icu: ritten nakijken voor de reserve lukte niet:", e)
    return uit


def icu_upload(athlete_id: str, api_key: str, fit_path, name: str, description: str = "") -> dict:
    """Zet een FIT-bestand op intervals.icu. -> {id, url}"""
    with open(fit_path, "rb") as f:
        r = httpx.post(
            f"{ICU}/athlete/{athlete_id}/activities",
            auth=icu_auth(api_key),
            timeout=60,
            params={"name": name, "description": description},
            files={"file": (fit_path.name, f, "application/octet-stream")},
        )
    r.raise_for_status()
    js = r.json()
    aid = js.get("id") or (js.get("activities") or [{}])[0].get("id")
    return {"id": aid, "url": f"https://intervals.icu/activities/{aid}" if aid else None}
