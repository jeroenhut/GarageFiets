"""Standaardtrainingen die bij de app horen. Alles in delen van FTP, dus ze passen zich aan iedereen aan.

Een training is een regel tekst: 'soort | naam | uitleg | stappen'. Stappen:
  in 10            10 minuten inrijden, opbouwend van 45 naar 72%
  uit 10           10 minuten uitrijden, aflopend van 60 naar 40%
  5x(3@Z5 3@50)    5 keer 3 min in zone 5 en 3 min op 50%
  20@Z2            20 minuten in het midden van zone 2
Een doel in een zone (Z2 tot en met Z7) ligt precies halverwege de grenzen die bij Atleet staan (15.16). Rust en herstel staan op
50%: het midden van zone 1 is zo licht dat je nauwelijks nog kracht op de pedalen hebt. Zone 7 heeft geen bovengrens; we rekenen
tot 1,2 keer de ondergrens. Tijden zijn in minuten; '30s' is 30 seconden. Na de laatste herhaling vervalt de rust, daar begint het uitrijden."""

from __future__ import annotations

import re
from functools import lru_cache

from . import config
from .workout import Step, Workout

SOORTEN = ["VO2max", "Drempel (threshold)", "Tempo", "Sprint", "Duurtraining", "Herstel"]
LIJST = """
VO2max | 5 x 3 minuten | De klassieke VO2max-training: hard genoeg om na elk blok naar adem te happen. | in 12, 5x(3@Z5 3@50), uit 10
VO2max | 4 x 4 minuten | Even hard als 5 x 3, maar langer per blok. | in 12, 4x(4@Z5 4@50), uit 10
VO2max | 6 x 2 minuten | Korte blokken voor steile klimmetjes. Goed om mee te beginnen. | in 12, 6x(2@Z5 3@50), uit 10
VO2max | 2 x 10 keer 30/30 | Een halve minuut hard, een halve minuut rustig. Veel tijd op hoog niveau zonder te verzuren. | in 12, 10x(30s@Z5 30s@50), 6@50, 10x(30s@Z5 30s@50), uit 10
Drempel (threshold) | 3 x 10 minuten | Net onder je omslagpunt. Vol te houden als je rustig begint. | in 12, 3x(10@Z4 5@50), uit 10
Drempel (threshold) | 2 x 20 minuten | De bekendste drempeltraining, en de zwaarste van deze vier. Vraagt een lange klim. | in 12, 2x(20@Z4 8@50), uit 10
Drempel (threshold) | 4 x 8 minuten | Net onder je omslagpunt, met korte rust. | in 12, 4x(8@Z4 4@50), uit 10
Drempel (threshold) | 3 x 9 minuten over en onder | Wisselt binnen elk blok tussen net onder en net boven je omslagpunt. Gemiddeld zit je in het midden van de zone. | in 12, 3x(2@Z4-3.5 1@Z4+7 2@Z4-3.5 1@Z4+7 2@Z4-3.5 1@Z4+7 5@50), uit 10
Tempo | 3 x 12 minuten | Stevig, maar je bent er morgen weer van hersteld. | in 10, 3x(12@Z3 5@50), uit 8
Tempo | 3 x 15 minuten | Vlot doorrijden, praten gaat nog in korte zinnen. | in 10, 3x(15@Z3 5@50), uit 8
Tempo | 2 x 25 minuten | Lang en gelijkmatig, voor wie lange tochten rijdt. | in 10, 2x(25@Z3 6@50), uit 8
Sprint | 8 x 30 seconden | Kort en voluit, met veel rust ertussen. | in 15, 8x(30s@Z7 4@50), uit 10
Sprint | 8 x 1 minuut | Een minuut diep gaan. Traint herstellen van een versnelling. | in 12, 8x(1@Z6 3@50), uit 10
Duurtraining | 1 uur | Rustig tempo waarbij je gewoon kunt praten. | 6@50, 48@Z2, 6@50
Duurtraining | 1,5 uur | Rustig tempo waarbij je gewoon kunt praten. | 8@50, 74@Z2, 8@50
Duurtraining | 2 uur | De basis onder al het andere. Eet en drink onderweg. | 8@50, 104@Z2, 8@50
Duurtraining | 3 uur | Lange, rustige rit. Eet en drink onderweg. | 10@50, 160@Z2, 10@50
Duurtraining | 1,5 uur met 3 tempoblokken | Duurrit met drie keer 8 minuten vlot ertussen. | 20@Z2, 3x(8@Z3 8@Z2), 26@Z2
Herstel | 45 minuten | Losrijden. Als het makkelijk voelt, doe je het goed. | 45@50
"""


def _duur(t: str) -> float:
    return float(t[:-1]) if t.endswith("s") else 60 * float(t)


def midden(zone: int, grenzen) -> float:
    """Het midden van een vermogenszone, in % van FTP. grenzen = bovengrens van zone 1 tot en met 6."""
    onder = grenzen[zone - 2] if zone > 1 else 0
    boven = grenzen[zone - 1] if zone <= len(grenzen) else 1.2 * onder
    return (onder + boven) / 2


def _stap(t: str, grenzen) -> Step:
    duur, doel = t.split("@")
    if m := re.fullmatch(r"Z(\d)([+-][\d.]+)?", doel):
        pct = midden(int(m[1]), grenzen) + float(m[2] or 0)
    else:
        pct = float(doel)
    return Step(_duur(duur), pct / 100, pct / 100)


def _stappen(tekst: str, grenzen) -> list[Step]:
    """Leest de korte notatie van LIJST, zoals `in 12, 5x(3@Z5 3@50), uit 10`. Na de laatste herhaling vervalt de rust,
    want dan begint het volgende deel al."""
    uit: list[Step] = []
    delen = [d.strip() for d in tekst.split(",")]
    for i, d in enumerate(delen):
        if m := re.fullmatch(r"(in|uit) (\S+)", d):
            van, tot = (0.45, 0.72) if m[1] == "in" else (0.6, 0.4)
            uit.append(Step(_duur(m[2]), van, tot))
        elif m := re.fullmatch(r"(\d+)x\((.+)\)", d):
            reeks = m[2].split()
            for k in range(int(m[1])):
                laatste = k == int(m[1]) - 1 and i + 1 < len(delen)
                uit += [_stap(s, grenzen) for s in (reeks[:-1] if laatste else reeks)]
        else:
            uit.append(_stap(d, grenzen))
    return uit


@lru_cache(8)
def _maak(grenzen: tuple) -> dict[str, tuple[str, Workout]]:
    """Alle trainingen uit LIJST voor deze zones. Onthouden per set zones, omdat het bij elk verzoek nodig is."""
    uit = {}
    for regel in LIJST.strip().splitlines():
        soort, naam, uitleg, stappen = (q.strip() for q in regel.split("|"))
        kort = soort.split(" ")[0]
        sleutel = re.sub(r"[^a-z0-9]+", "-", f"{kort} {naam}".lower()).strip("-")
        uit[sleutel] = soort, Workout(f"{kort} {naam}", _stappen(stappen, grenzen), uitleg)
    return uit


COGGAN = (55, 75, 90, 105, 120, 150)
HERNOEMD = {"tempo-3-x-12-minuten-sweet-spot": "tempo-3-x-12-minuten"}  # tot en met 15.15


def alle() -> dict[str, tuple[str, Workout]]:
    """Alle standaardtrainingen, met de zones die de gebruiker heeft ingesteld."""
    z = tuple(config.shared()["athlete"].get("power_zones") or ())
    goed = len(z) == 6 and all(a < b for a, b in zip((0, *z), z))
    return _maak(z if goed else COGGAN)


def lijst(weg=()) -> list[dict]:
    """Voor het scherm; `weg` = wat de gebruiker heeft verwijderd."""
    weg = {HERNOEMD.get(k, k) for k in weg}
    return [
        dict(source="standaard", id=k, name=w.name, duration=w.duration, soort=s, uitleg=w.description)
        for k, (s, w) in alle().items()
        if k not in weg
    ]


def training(sleutel: str) -> Workout | None:
    return alle().get(HERNOEMD.get(sleutel, sleutel), (None, None))[1]
