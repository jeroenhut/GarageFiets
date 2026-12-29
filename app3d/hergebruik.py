"""Wat kan blijven staan als een wereld opnieuw gebouwd wordt? (15.21)

Foto's: een luchtfoto hangt alleen af van de plek. Ligt een tegel op dezelfde plek en is er nog steeds geen betere bron, dan
nemen we de foto van de vorige keer over. Dat scheelt bij een lange route 30 tot 45 seconden.

Tegels: zijn een tegel en zijn foto precies gelijk gebleven, dan hoeven ze niet opnieuw over het netwerk naar de bibliotheek
(pipeline.neerzetten). De nieuwe wereld verwijst dan naar hetzelfde bestand."""

from __future__ import annotations

import hashlib
import json
import os
import shutil
from pathlib import Path

FOTOS, VINGERS = "fotos.json", "vingers.json"


def _lees(pad: Path) -> dict:
    try:
        d = json.loads(pad.read_text("utf-8"))
        return d if isinstance(d, dict) else {}
    except (OSError, ValueError):
        return {}


class Fotos:
    """De luchtfoto's van de vorige bouw van deze wereld, en de lijst voor de volgende."""

    def __init__(self, vorige: Path | None, plek: dict):
        """vorige: map van de wereld die er nu staat, of None. plek: alles wat bepaalt waar een foto ligt en hoe hij gemaakt
        wordt; verschilt er iets, dan tellen de oude foto's niet mee."""
        self.vorige, self.plek = vorige, plek
        oud = _lees(vorige / FOTOS) if vorige else {}
        self.oud = oud.get("tegels") or {} if oud.get("plek") == plek else {}
        self.nieuw: dict = {}
        self.over = 0  # zo veel foto's zijn overgenomen

    def haal(self, tegel: str, beste: str) -> bytes | None:
        """De oude foto (jpg), als die helemaal uit de bron komt die ook nu de beste is."""
        if not beste or self.oud.get(tegel) != beste:
            return None
        try:
            data = (self.vorige / "tiles" / f"{tegel}_ortho.jpg").read_bytes()
        except OSError:
            return None
        if data[:2] != b"\xff\xd8" or data[-2:] != b"\xff\xd9":  # half bestand
            return None
        self.over += 1
        self.nieuw[tegel] = beste
        return data

    def onthoud(self, tegel: str, bron: str, zuiver: bool):
        """zuiver: de hele foto komt uit deze bron. Is er iets aangevuld uit een andere, dan proberen we het de volgende keer
        opnieuw: misschien was de beste bron alleen even stuk."""
        if bron and zuiver:
            self.nieuw[tegel] = bron

    def bewaar(self, map_: Path):
        (map_ / FOTOS).write_text(json.dumps(dict(plek=self.plek, tegels=self.nieuw), separators=(",", ":")), "utf-8")


def vingers(map_: Path) -> dict:
    """Vingerafdruk van elk bestand in tiles/: {naam: code}. Gelijke code, gelijk bestand."""
    from concurrent.futures import ThreadPoolExecutor

    lijst = sorted(p for p in (map_ / "tiles").glob("*") if p.is_file())
    with ThreadPoolExecutor(8) as pool:
        codes = pool.map(lambda p: f"{p.stat().st_size}-{hashlib.sha1(p.read_bytes()).hexdigest()}", lijst)
        return {p.name: c for p, c in zip(lijst, codes)}


class Verwijzer:
    """Zet bestanden die niet veranderd zijn klaar als verwijzing naar het bestand dat er al staat (harde koppeling). Kan de
    schijf dat niet, dan wordt er gewoon gekopieerd."""

    def __init__(self, naar: Path, nieuw: dict):
        """naar: de wereld in de bibliotheek. nieuw: vingers() van de wereld die eroverheen komt."""
        oud = _lees(naar / VINGERS)
        self.naar, self.gelijk = naar, {n for n, c in nieuw.items() if oud.get(n) == c}
        self.kan, self.aantal = True, 0

    def __call__(self, bron: Path, doel: Path) -> bool:
        """Is het gelukt? Zo niet, dan moet `bron` gekopieerd worden."""
        if not self.kan or bron.parent.name != "tiles" or bron.name not in self.gelijk:
            return False
        staat = self.naar / "tiles" / bron.name
        try:
            if staat.stat().st_size != bron.stat().st_size:
                return False
            os.link(staat, doel)
        except FileNotFoundError:
            return False
        except OSError:  # deze schijf kent het niet: niet bij elk bestand opnieuw proberen
            self.kan = False
            return False
        self.aantal += 1
        return True


def kopieer(bron, doel, **kw):
    """Als shutil.copy2, maar een bestand dat al een verwijzing naar hetzelfde is, blijft gewoon staan."""
    try:
        return shutil.copy2(bron, doel, **kw)
    except shutil.SameFileError:
        return doel
