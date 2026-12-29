"""Welke werelden moeten opnieuw gebouwd worden, en waarom? (15.21)

Elke versie die iets aan de werelden zelf verandert, krijgt hier één regel. Een wereld onthoudt met welke versie hij gebouwd
is. *Alle gebieden bouwen* (nacht.py) legt die twee naast elkaar en slaat over wat al goed is. Staat een versie hier niet, dan
hoeft er niets opnieuw.

Verandert er iets dat maar op sommige plekken voorkomt, geef dan `geldt` mee. Een wereld zonder bruggen hoeft niet opnieuw als
er alleen iets aan bruggen verandert.

De minimap, het wegdek en de kleur van de verte staan hier niet bij: die werken zichzelf bij als je een wereld opent
(kaart.VERSIE, wegdek.VERSIE, far.TONE_VERSION)."""

from __future__ import annotations

from collections.abc import Callable
from dataclasses import dataclass

from . import gebied


def altijd(slug: str, stats: dict) -> bool:
    """Voor elke wereld."""
    return True


def alleen_gebied(slug: str, stats: dict) -> bool:
    """Alleen voor trainingsgebieden."""
    return gebied.is_gebied(slug)


def met(naam: str) -> Callable[[str, dict], bool]:
    """Alleen voor werelden waar dit in zit. naam: iets uit stats['kenmerken'] of stats['check'], zoals 'setts' (kasseien),
    'water' of 'bruggen'. Weten we het niet, omdat de wereld ouder is, dan telt hij mee."""

    def geldt(slug, stats):
        kenmerken, check = stats.get("kenmerken") or {}, stats.get("check") or {}
        return bool(kenmerken.get(naam, check.get(naam, 0 if kenmerken else 1)))

    return geldt


@dataclass(frozen=True)
class Wijziging:
    versie: str  # de eerste versie die het goed doet
    wat: str  # wat je ervan ziet, zoals het op het scherm komt
    geldt: Callable[[str, dict], bool] = altijd  # (slug, stats) -> moet deze wereld ervoor opnieuw?


WIJZIGINGEN = (
    Wijziging("15.14", "huizen in de stijl van de streek"),
    Wijziging("15.16", "echte rondes in plaats van heen en weer", alleen_gebied),
)


def getal(versie) -> tuple:
    """'15.20.3' -> (15, 20, 3), om versies te vergelijken."""
    return tuple(int(q) for q in str(versie or "0").split(".") if q.isdigit())


def nodig(slug: str, status: dict) -> list[str]:
    """Wat levert opnieuw bouwen deze wereld op? Een lege lijst: hij is nog goed. status: zijn status.json."""
    van, stats = getal(status.get("app")), status.get("stats") or {}
    return [w.wat for w in WIJZIGINGEN if van < getal(w.versie) and w.geldt(slug, stats)]
