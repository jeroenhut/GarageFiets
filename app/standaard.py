"""Standaardtrainingen die bij de app horen. Alles in delen van FTP, dus ze passen zich aan iedereen aan.

Een training is een regel tekst: 'soort | naam | uitleg | stappen'. Stappen:
  in 10            10 minuten inrijden, opbouwend van 45 naar 72%
  uit 10           10 minuten uitrijden, aflopend van 60 naar 40%
  5x(3@115 3@50)   5 keer 3 min op 115% en 3 min op 50%
  20@66            20 minuten op 66%
Tijden zijn in minuten; '30s' is 30 seconden. Na de laatste herhaling vervalt de rust, daar begint het uitrijden."""

from __future__ import annotations

import re

from .workout import Step, Workout

SOORTEN = ["VO2max", "Drempel (threshold)", "Tempo", "Sprint", "Duurtraining", "Herstel"]
LIJST = """
VO2max | 5 x 3 minuten | De klassieke VO2max-training: hard genoeg om na elk blok naar adem te happen. | in 12, 5x(3@115 3@50), uit 10
VO2max | 4 x 4 minuten | Iets langer en iets rustiger dan 5 x 3. Goed om mee te beginnen. | in 12, 4x(4@110 4@50), uit 10
VO2max | 6 x 2 minuten | Korte, felle blokken voor steile klimmetjes. | in 12, 6x(2@122 3@50), uit 10
VO2max | 2 x 10 keer 30/30 | Een halve minuut hard, een halve minuut rustig. Veel tijd op hoog niveau zonder te verzuren. | in 12, 10x(30s@125 30s@50), 6@50, 10x(30s@125 30s@50), uit 10
Drempel (threshold) | 3 x 10 minuten | Net onder je omslagpunt. Vol te houden als je rustig begint. | in 12, 3x(10@97 5@50), uit 10
Drempel (threshold) | 2 x 20 minuten | De bekendste drempeltraining. Vraagt een lange klim. | in 12, 2x(20@94 8@50), uit 10
Drempel (threshold) | 4 x 8 minuten | Iets boven het omslagpunt, met korte rust. | in 12, 4x(8@102 4@50), uit 10
Drempel (threshold) | 3 x 9 minuten over en onder | Wisselt binnen elk blok tussen net onder en net boven je omslagpunt. | in 12, 3x(2@94 1@105 2@94 1@105 2@94 1@105 5@50), uit 10
Tempo | 3 x 12 minuten sweet spot | Stevig, maar je bent er morgen weer van hersteld. | in 10, 3x(12@90 5@52), uit 8
Tempo | 3 x 15 minuten | Vlot doorrijden, praten gaat nog in korte zinnen. | in 10, 3x(15@84 5@55), uit 8
Tempo | 2 x 25 minuten | Lang en gelijkmatig, voor wie lange tochten rijdt. | in 10, 2x(25@80 6@55), uit 8
Sprint | 8 x 30 seconden | Kort en voluit, met veel rust ertussen. | in 15, 8x(30s@165 4@48), uit 10
Sprint | 8 x 1 minuut | Een minuut diep gaan. Traint herstellen van een versnelling. | in 12, 8x(1@135 3@48), uit 10
Duurtraining | 1 uur | Rustig tempo waarbij je gewoon kunt praten. | 6@55, 48@66, 6@50
Duurtraining | 1,5 uur | Rustig tempo waarbij je gewoon kunt praten. | 8@55, 74@66, 8@50
Duurtraining | 2 uur | De basis onder al het andere. Eet en drink onderweg. | 8@55, 104@65, 8@50
Duurtraining | 3 uur | Lange, rustige rit. Eet en drink onderweg. | 10@55, 160@64, 10@50
Duurtraining | 1,5 uur met 3 tempoblokken | Duurrit met drie keer 8 minuten vlot ertussen. | 20@64, 3x(8@84 8@62), 26@62
Herstel | 45 minuten | Losrijden. Als het makkelijk voelt, doe je het goed. | 5@42, 35@50, 5@40
"""


def _duur(t: str) -> float:
    return float(t[:-1]) if t.endswith("s") else 60 * float(t)


def _stap(t: str) -> Step:
    duur, pct = t.split("@")
    return Step(_duur(duur), int(pct) / 100, int(pct) / 100)


def _stappen(tekst: str) -> list[Step]:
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
                uit += [_stap(s) for s in (reeks[:-1] if laatste else reeks)]
        else:
            uit.append(_stap(d))
    return uit


def _maak() -> dict[str, tuple[str, Workout]]:
    uit = {}
    for regel in LIJST.strip().splitlines():
        soort, naam, uitleg, stappen = (q.strip() for q in regel.split("|"))
        kort = soort.split(" ")[0]
        sleutel = re.sub(r"[^a-z0-9]+", "-", f"{kort} {naam}".lower()).strip("-")
        uit[sleutel] = soort, Workout(f"{kort} {naam}", _stappen(stappen), uitleg)
    return uit


ALLE = _maak()


def lijst(weg=()) -> list[dict]:
    """Voor het scherm; `weg` = wat de gebruiker heeft verwijderd."""
    return [
        dict(source="standaard", id=k, name=w.name, duration=w.duration, soort=s, uitleg=w.description)
        for k, (s, w) in ALLE.items()
        if k not in weg
    ]


def training(sleutel: str) -> Workout | None:
    return ALLE[sleutel][1] if sleutel in ALLE else None
