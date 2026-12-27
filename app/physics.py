"""Virtuele snelheid uit vermogen, helling en wind (zoals Zwift/ROUVY dat doen).

De snelheid die een trainer zelf meet volgt je vliegwiel, niet de helling. Daarom
rekenen we de snelheid uit met een fietsmodel: zwaartekracht, rolweerstand,
luchtweerstand (met tegen- en zijwind) en traagheid.
"""

from __future__ import annotations

import math
from dataclasses import dataclass

G = 9.81


@dataclass
class Bike:
    """Renner en fiets samen: gewicht, luchtweerstand (CdA), rolweerstand (Crr) en luchtdichtheid. De bron voor elke
    berekening van snelheid of klimtijd."""

    rider_kg: float = 78.0
    bike_kg: float = 8.5
    cda: float = 0.32  # luchtweerstand (m²), racefiets op de beugels
    crr: float = 0.004  # rolweerstand, goed asfalt
    rho: float = 1.225  # luchtdichtheid (kg/m³) op zeeniveau bij 15 graden; de rit rekent met lucht_dichtheid()
    # Een KICKR meet achter de ketting: wat hij meldt is al het vermogen op het achterwiel. Tot en met 15.0 ging er nog eens
    # 3% kettingverlies af. Dat hoort er alleen bij als je met pedalen of een crank meet (dan 0.975).
    drivetrain: float = 1.0

    @property
    def mass(self):
        return self.rider_kg + self.bike_kg


def lucht_dichtheid(hoogte: float = 0.0, temp: float | None = None) -> float:
    """Luchtdichtheid (kg/m³) uit hoogte (m) en temperatuur (graden). Koude lucht remt: 5 graden geeft 7% meer
    luchtweerstand dan 25 graden. Hoog in de bergen is de lucht juist dun: op 2000 m ongeveer 20% minder."""
    druk = 101325 * max(0.1, 1 - 2.25577e-5 * hoogte) ** 5.25588
    t = 15.0 - 0.0065 * hoogte if temp is None else temp
    return druk / (287.05 * (t + 273.15))


def aero_force(v: float, bike: Bike, head: float = 0.0, cross: float = 0.0) -> float:
    """Luchtweerstand in rijrichting. Zijwind vergroot de schijnbare luchtsnelheid."""
    va_par = v + head
    va = math.hypot(va_par, cross)
    return 0.5 * bike.rho * bike.cda * va * va_par


def wind_watts(v: float, bike: Bike, head: float, cross: float) -> float:
    """Extra vermogen dat de wind kost (positief) of oplevert (negatief) bij snelheid v."""
    return (aero_force(v, bike, head, cross) - aero_force(v, bike)) * v / bike.drivetrain


def step(v: float, power: float, grade: float, dt: float, bike: Bike, head: float = 0.0, cross: float = 0.0) -> float:
    """Eén tijdstap; geeft de nieuwe snelheid (m/s) terug."""
    theta = math.atan(grade)
    m = bike.mass
    f_grav = m * G * math.sin(theta)
    f_roll = m * G * bike.crr * math.cos(theta) * (1 if v > 0.05 else 0)
    f_aero = aero_force(v, bike, head, cross)
    m += 1.0  # draaiende wielen
    P, F = max(power, 0) * bike.drivetrain, f_grav + f_roll + f_aero
    # Vermogen / snelheid = kracht, met de snelheid aan het eind van de stap: m (v' - v) / dt = P / v' - F. Dat blijft ook bij
    # kruipsnelheid stabiel. Tot en met 15.3 gold onder 1 m/s een vaste kracht van P newton: met een rustblok van 114 W op 17%
    # was dat minder dan de zwaartekracht, en dan bleef je voorgoed stilstaan.
    b = F * dt - m * v
    nieuw = (math.sqrt(b * b + 4 * m * P * dt) - b) / (2 * m)
    duw = max(P, 1.3 * F + 15) if P > 0 else 0.0  # zo hard duw je hooguit bij het wegrijden (N)
    return max(0.0, min(nieuw, v + (duw - F) * dt / m))


def steady_speed(power: float, grade: float, bike: Bike, head: float = 0.0, cross: float = 0.0) -> float:
    v = 5.0
    for _ in range(4000):
        v = step(v, power, grade, 0.05, bike, head, cross)
    return v


# ------------------------------------------------------------------ bochten en remmen

A_LAT = 3.5  # m/s²: zijwaartse versnelling die een gemiddelde fietser in een bocht aandurft (droog)
A_BRAKE = 1.7  # m/s²: zo remt een fietser voor een bocht (gemeten in echte ritten: 1,3 tot 1,6); tot 15.15 was dit 3


def corner_profile(route, step: float = 10.0) -> tuple:
    """Maximale snelheid per plek: bochten (straal uit de richtingsverandering) en op tijd remmen.

    Geeft (afstanden, toegestane snelheid in m/s).
    """
    import numpy as np
    from .route import to_local_xy

    r = route.resample(step)
    n = len(r.dist)
    x, y = to_local_xy(r.lat, r.lon, float(r.lat[0]), float(r.lon[0]))
    v_corner = np.full(n, 25.0)
    for i in range(1, n - 1):
        # straal van de cirkel door drie opeenvolgende punten (10 m uit elkaar)
        a = math.hypot(x[i] - x[i - 1], y[i] - y[i - 1])
        b = math.hypot(x[i + 1] - x[i], y[i + 1] - y[i])
        c = math.hypot(x[i + 1] - x[i - 1], y[i + 1] - y[i - 1])
        area2 = abs((x[i] - x[i - 1]) * (y[i + 1] - y[i - 1]) - (y[i] - y[i - 1]) * (x[i + 1] - x[i - 1]))
        if area2 > 1e-6:
            R = max(a * b * c / (2 * area2), 6.0)
            v_corner[i] = min(25.0, math.sqrt(A_LAT * R))
    v = v_corner.copy()
    for i in range(n - 2, -1, -1):  # terugrekenen: vóór de bocht al remmen
        v[i] = min(v[i], math.sqrt(v[i + 1] ** 2 + 2 * A_BRAKE * step))
    return r.dist, v


# ------------------------------------------------------------------ banden

TIRES = {  # factor op de rolweerstand: (verhard, onverhard)
    "race": (1.0, 1.15, "racebanden 25–28 mm"),
    "allroad": (1.08, 0.9, "allroad 32–35 mm"),
    "gravel": (1.22, 0.72, "gravelbanden 40 mm+"),
}


def tire_factor(tire: str, rough: float) -> float:
    paved, unpaved, _ = TIRES.get(tire, TIRES["race"])
    return paved + (unpaved - paved) * min(1.0, rough / 0.5)
