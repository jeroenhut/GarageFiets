"""Hoeveel werelden mogen er tegelijk hetzelfde doen? (15.22)

Elke wereld wordt in een eigen programma gebouwd (bouwproces.py). Dat gaat in twee stappen: gegevens ophalen, en rekenen. Bij
ophalen wacht de pc vooral op internet, bij rekenen op zichzelf. Door ze los te tellen haalt de ene wereld zijn kaart op terwijl
een andere huizen tekent.

Een plek is een bestand op de eigen schijf dat op slot gaat. Stopt een programma, ook door een storing, dan haalt Windows het slot
er zelf af. Er kan dus geen plek bezet blijven door iets dat niet meer draait."""

from __future__ import annotations

import os
import sys
import time
from contextlib import contextmanager

from app import config

OPHALEN = 2  # meer tegelijk helpt niet: de servers laten je dan juist wachten
PER_BOUW = 8e9  # bytes werkgeheugen dat een grote wereld op zijn drukst gebruikt, met zijn hulpprocessen
JONG = 180  # s: zo lang duurt het voor een wereld zijn geheugen echt gebruikt
PER_WERELD = 11e9  # hetzelfde, met wat Windows en de browser zelf nodig hebben eerlijk verdeeld


def geheugen() -> tuple[float, float]:
    """Werkgeheugen van deze computer: (alles, vrij) in bytes. (0, 0) als we het niet weten."""
    try:
        if sys.platform == "win32":
            import ctypes

            class Stand(ctypes.Structure):
                _fields_ = [("lengte", ctypes.c_ulong), ("bezet", ctypes.c_ulong)] + [
                    (n, ctypes.c_ulonglong) for n in ("alles", "vrij", "p", "q", "r", "s", "t")
                ]

            s = Stand()
            s.lengte = ctypes.sizeof(s)
            return (s.alles, s.vrij) if ctypes.windll.kernel32.GlobalMemoryStatusEx(ctypes.byref(s)) else (0.0, 0.0)
        with open("/proc/meminfo") as f:
            m = {r.split(":")[0]: float(r.split()[1]) * 1024 for r in f}
        return m["MemTotal"], m["MemAvailable"]
    except (OSError, KeyError, ValueError, AttributeError):
        return 0.0, 0.0


def rekenen() -> int:
    """Zo veel werelden mogen er tegelijk rekenen: elke wereld wil een paar kernen en flink wat geheugen."""
    try:
        return max(1, int(os.environ["GF_TEGELIJK"]))
    except (KeyError, ValueError):
        return max(1, min(3, (os.cpu_count() or 2) // 6, int(geheugen()[0] / PER_WERELD + 0.1)))


def werelden() -> int:
    """Zo veel werelden zijn er tegelijk onderweg: één meer dan er rekenen, die haalt vast zijn gegevens op."""
    n = rekenen()
    return n + 1 if n > 1 else 1


def _slot(f) -> bool:
    """Zet een open bestand op slot, als dat nog niet zo is. Het slot gaat eraf als het bestand dichtgaat."""
    try:
        if sys.platform == "win32":
            import msvcrt

            msvcrt.locking(f.fileno(), msvcrt.LK_NBLCK, 1)
        else:
            import fcntl

            fcntl.flock(f, fcntl.LOCK_EX | fcntl.LOCK_NB)
        return True
    except OSError:
        return False


def _open(pad):
    """Het bestand van een plek, op slot. None als een ander hem heeft."""
    f = open(pad, "ab")  # noqa: SIM115  blijft open zolang de plek bezet is
    f.seek(0)
    if _slot(f):
        return f
    f.close()
    return None


def _pak(naam: str, plekken: int, nodig: float):
    """Een vrije plek, of None. Is er niemand bezig, dan mag het altijd. Anders moet er `nodig` bytes geheugen vrij zijn, en
    nog eens zo veel voor elke bouw die net begonnen is en zijn geheugen nog niet gebruikt.

    Welke plek vrij is zegt niets: de eerste kan klaar zijn terwijl de tweede nog rekent. Daarom tellen we ze allemaal. Dat
    doet er één tegelijk, anders zien twee programma's allebei dat er niemand bezig is."""
    d = config.LOCAL_FILE.parent / "poort"
    d.mkdir(parents=True, exist_ok=True)
    for _ in range(100):  # tellen duurt maar even
        beurt = _open(d / f"{naam}-tellen")
        if beurt:
            break
        time.sleep(0.02)
    else:
        return None
    try:
        plek, bezet, jong = None, 0, 0
        for i in range(plekken):
            pad = d / f"{naam}-{i}"
            f = _open(pad)
            if f is None:
                bezet += 1
                jong += abs(time.time() - pad.stat().st_mtime) < JONG
            elif plek is None:
                plek = f
            else:
                f.close()
        if plek and bezet and nodig and 0 < geheugen()[1] < nodig * (1 + jong):
            plek.close()
            plek = None
        if plek:
            os.utime(plek.name)  # hier begint deze bouw
        return plek
    finally:
        beurt.close()


@contextmanager
def door(naam: str, plekken: int, nodig: float = 0, wacht=None, pauze: float = 1.0):
    """with door("rekenen", 2): ...  Wacht tot er een plek vrij is. wacht() wordt één keer geroepen als dat niet meteen lukt."""
    f = _pak(naam, plekken, nodig)
    if f is None and wacht:
        wacht()
    while f is None:
        time.sleep(pauze)
        f = _pak(naam, plekken, nodig)
    try:
        yield
    finally:
        f.close()
