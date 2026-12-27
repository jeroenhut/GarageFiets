"""Actuele wind via Open-Meteo (gratis, geen sleutel nodig), met windstoten en beschutting.

Per routedeel wordt de wind bepaald uit:
- de actuele gemiddelde wind en windstoten (10 m hoogte) op het dichtstbijzijnde meetpunt,
- de windrichting ten opzichte van je rijrichting (tegen-, mee- of zijwind),
- de beschutting op dat stuk (terrain.py): bos, bebouwing, bomenrijen aan de windzijde.
Windstoten worden gesimuleerd als langzaam wisselende turbulentie rond het gemiddelde.
"""

from __future__ import annotations

import math
import random
import time

import httpx
import numpy as np

from .route import Route
from .terrain import Shelter, describe, exposure

URL = "https://api.open-meteo.com/v1/forecast"


class Wind:
    """De wind langs de route: actuele metingen van Open-Meteo op een paar plekken, met beschutting en vlagen. Zonder
    internet waait het niet en rijd je gewoon door."""

    def __init__(self, route: Route, start: float, end: float, shelter: Shelter | None = None):
        self.route = route
        self.start, self.end = start, end
        self.shelter = shelter or Shelter(None)
        self.points: list[tuple[float, float, float, float]] = []  # (afstand, gem. m/s, stoten m/s, richting vandaan)
        self.temp: float | None = None
        self.fetched = 0.0
        self.error: str | None = None
        self.version = 0
        self._turb = 0.0  # turbulentie (Ornstein-Uhlenbeck, eenheidsvariantie)
        self._busy = False

    async def refresh(self, force=False):
        """Haalt de wind opnieuw op, hooguit elk kwartier en op 1 tot 6 plekken langs de route. Na een fout proberen we
        het na vijf minuten weer."""
        if self._busy or (not force and time.time() - self.fetched < 900):
            return
        self._busy = True
        n = int(min(6, max(1, (self.end - self.start) // 15000 + 1)))
        ds = list(np.linspace(self.start, self.end, n + 2)[1:-1]) if n > 1 else [(self.start + self.end) / 2]
        lats, lons = [], []
        for d in ds:
            la, lo, *_ = self.route.at(float(d))
            lats.append(f"{la:.4f}")
            lons.append(f"{lo:.4f}")
        try:
            async with httpx.AsyncClient(timeout=15) as c:
                r = await c.get(
                    URL,
                    params={
                        "latitude": ",".join(lats),
                        "longitude": ",".join(lons),
                        "current": "wind_speed_10m,wind_gusts_10m,wind_direction_10m,temperature_2m",
                        "wind_speed_unit": "ms",
                    },
                )
                r.raise_for_status()
                js = r.json()
            self.set_points(
                [
                    (
                        float(d),
                        j["current"]["wind_speed_10m"],
                        j["current"].get("wind_gusts_10m"),
                        j["current"]["wind_direction_10m"],
                    )
                    for d, j in zip(ds, js if isinstance(js, list) else [js])
                ],
                (js[0] if isinstance(js, list) else js)["current"].get("temperature_2m"),
            )
            self.error = None
        except Exception as e:
            self.error = str(e)
            self.fetched = time.time() - 600  # over 5 min opnieuw proberen
        finally:
            self._busy = False

    def set_points(self, pts, temp=None):
        self.points = [(d, u, g if g is not None else u * 1.5, dr) for d, u, g, dr in pts]
        self.temp = temp
        self.fetched = time.time()
        self.version += 1

    def _nearest(self, d):
        return min(self.points, key=lambda x: abs(x[0] - d))

    def tick(self, dt: float):
        tau = 6.0  # stoten duren een paar seconden
        self._turb += -self._turb / tau * dt + math.sqrt(2 * dt / tau) * random.gauss(0, 1)
        self._turb = max(-3, min(3, self._turb))

    def at(self, d: float, heading: float, gusts: bool = True) -> dict:
        """Wind op afstand d bij rijrichting heading (graden). head > 0 = tegenwind (m/s)."""
        if not self.points:
            return {
                "speed": 0.0,
                "from": 0.0,
                "head": 0.0,
                "cross": 0.0,
                "rel": 0.0,
                "exposure": 0.0,
                "where": "",
                "u10": 0.0,
            }
        _, u, g, frm = self._nearest(d)
        sigma = max(0.0, (g - u) / 3)  # stootfactor -> standaardafwijking
        u10 = max(0.0, u + (sigma * self._turb if gusts else 0.0))
        rel = (frm - heading + 360) % 360  # 0 = recht van voren, 90 = van rechts
        L, R, rough = self.shelter.at(d)
        f = exposure(rel, L, R, rough)
        spd = u10 * f
        return {
            "speed": spd,
            "from": frm,
            "head": spd * math.cos(math.radians(rel)),
            "cross": spd * abs(math.sin(math.radians(rel))),
            "rel": rel,
            "exposure": f,
            "where": describe(rel, L, R, rough),
            "u10": u10,
        }

    def profile(self, dists) -> list[float]:
        """Gemiddelde tegenwind (m/s) per profielpunt, zonder stoten: voor de windstrook in beeld."""
        out = []
        for d in dists:
            *_, heading, _ = self.route.at(float(d))
            out.append(round(self.at(float(d), heading, gusts=False)["head"], 2))
        return out
