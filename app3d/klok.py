"""Waar gaat de tijd van een bouw heen? Eén overzicht aan het eind, in het logboek en in status.json (15.12).

Het overzicht rekent ook voor of vertrekken na de eerste vijf kilometer zin heeft: wat moet er voor de hele route tegelijk
gebeuren, en wat kan per tegel? Zie docs/VOORSTEL-VERTREKKEN-TIJDENS-BOUWEN.md. Meten verandert niets aan de wereld."""

from __future__ import annotations

import re
import time
from contextlib import contextmanager

# Stappen die in principe per tegel kunnen. De rest moet voor de hele route klaar zijn voor je kunt rijden.
PER_TEGEL = ("terreintegels", "luchtfoto's", "gebouwen", "bomen en groen", "objecten", "vangrails", "tegels schrijven")
LATER = (
    "bergen in de verte",
    "bomen en dorpen in de verte",
    "Kaart voor",
    "Kaarttegels",
    "Wereld klaarzetten",
)  # mag na het vertrek komen
WEGEN = "wegen per tegel"  # deel van de stap 'wegen'
START = 5000 + 1200  # m: vijf kilometer rijden plus het verste zicht

_stap: dict[str, float] = {}
_deel: dict[str, float] = {}
_aandeel: dict[str, tuple[int, int]] = {}
_nu: tuple[str, float] | None = None


def begin():
    global _nu
    _nu = None
    for d in (_stap, _deel, _aandeel):
        d.clear()


def stap(naam: str | None):
    """Een nieuwe stap van de bouw. Getallen en wat tussen haakjes staat tellen niet als een andere stap. Met None staat de
    klok stil, bijvoorbeeld als een wereld op zijn beurt wacht."""
    global _nu
    nu = time.perf_counter()
    if _nu:
        _stap[_nu[0]] = _stap.get(_nu[0], 0.0) + nu - _nu[1]
    _nu = (re.sub(r"(\s*\(|\s+\d).*$", "", naam) or naam, nu) if naam else None


@contextmanager
def deel(naam: str):
    """Een onderdeel binnen een stap; mag vaak achter elkaar."""
    t = time.perf_counter()
    try:
        yield
    finally:
        tel(naam, time.perf_counter() - t)


def tel(naam: str, s: float):
    _deel[naam] = _deel.get(naam, 0.0) + s


def aandeel(naam: str, start: int, alles: int):
    """Hoeveel van de tegels of panden horen bij de eerste vijf kilometer."""
    _aandeel[naam] = int(start), int(alles)


def overzicht() -> dict:
    """Hoeveel tijd kostte elke stap van de bouw, en na hoeveel seconden had je de eerste vijf kilometer kunnen
    rijden?"""
    stap(None)
    deel_van = lambda n: (lambda a: a[0] / a[1] if a and a[1] else 1.0)(_aandeel.get(n))
    vooraf = eerst = 0.0
    for naam, s in _stap.items():
        if naam.startswith(LATER):
            continue
        if naam.startswith(PER_TEGEL):
            eerst += s * deel_van("panden" if naam == "gebouwen" else "tegels")
        else:
            los = _deel.get(WEGEN, 0.0) if naam == "wegen" else 0.0
            vooraf += s - los
            eerst += los * deel_van("tegels")
    return {
        "totaal": round(sum(_stap.values())),
        "stappen": {k: round(v, 1) for k, v in _stap.items()},
        "delen": {k: round(v, 1) for k, v in _deel.items()},
        "start": {k: list(v) for k, v in _aandeel.items()},
        "vooraf": round(vooraf),
        "eerste_km": round(eerst),
    }


def tekst(o: dict) -> list[str]:
    """Het overzicht als regels voor het logboek."""
    t = lambda d: ", ".join(f"{k} {v:.0f} s" for k, v in sorted(d.items(), key=lambda q: -q[1]) if v >= 1) or "niets"
    van = ", ".join(f"{a} van {b} {k}" for k, (a, b) in o["start"].items())
    return [
        f"Bouwtijd {o['totaal']} s. Per stap: {t(o['stappen'])}",
        f"Daarbinnen: {t(o['delen'])}",
        f"Vertrekken na 5 km zou kunnen na ongeveer {o['vooraf'] + o['eerste_km']} s "
        f"({o['vooraf']} s voor de hele route, {o['eerste_km']} s voor het begin: {van})",
    ]
