"""Rekenwerk over meer processen verdelen (15.11), en Windows vragen om daarbij op volle kracht te draaien.

Python rekent met één kern tegelijk. De stappen die per tegel los van elkaar staan (straatvlak, terrein) gaan daarom naar
een paar hulpprocessen. Lukt dat niet, dan doet het hoofdprogramma het zelf: trager, met hetzelfde resultaat."""

from __future__ import annotations

import multiprocessing
import os
import pickle
import sys
import tempfile
import traceback
from pathlib import Path

MEEST = 6  # meer helpt nauwelijks: het verdelen en ophalen kost ook tijd, en elk proces houdt de hoogtekaart vast
MINST = 8  # bij minder taken is het starten duurder dan de winst
_kennis: tuple[str, object] = ("", None)


def volle_kracht():
    """Windows 11 zet een programma met een geminimaliseerd venster op de zuinige kernen, op een lage snelheid. Voor een server
    is dat prima, voor het bouwen van een wereld niet. Geldt alleen voor dit proces."""
    if sys.platform != "win32":
        return False
    try:
        import ctypes
        from ctypes import wintypes

        class Stand(ctypes.Structure):
            _fields_ = [("Version", wintypes.ULONG), ("ControlMask", wintypes.ULONG), ("StateMask", wintypes.ULONG)]

        k = ctypes.WinDLL("kernel32", use_last_error=True)
        k.GetCurrentProcess.restype = wintypes.HANDLE
        k.SetProcessInformation.argtypes = [wintypes.HANDLE, ctypes.c_int, ctypes.c_void_p, wintypes.DWORD]
        stand = Stand(1, 1, 0)  # snelheid zelf bepalen (1), en dan: niet afremmen (0)
        return bool(k.SetProcessInformation(k.GetCurrentProcess(), 4, ctypes.byref(stand), ctypes.sizeof(stand)))
    except Exception:
        return False


def aantal() -> int:
    try:
        n = int(os.environ.get("GF_PLOEG", ""))
    except ValueError:
        n = (os.cpu_count() or 2) // 2
    return max(1, min(MEEST, n))


def _doe(werk, pad, taak):
    global _kennis
    if _kennis[0] != pad:
        _kennis = (pad, pickle.loads(Path(pad).read_bytes()))
    return werk(_kennis[1], *taak)


class Ploeg:
    """with Ploeg() as p: for uitkomst in p.verdeel(werk, kennis, taken): ...  In de volgorde van de taken.
    werk(kennis, *taak) is een gewone functie bovenin een bestand; kennis is wat elke taak nodig heeft."""

    def __init__(self):
        self.pool = None
        self.map_ = None
        self.nr = 0
        self.kapot = aantal() < 2

    def __enter__(self):
        return self

    def __exit__(self, *_):
        if self.pool:
            self.pool.shutdown(wait=False, cancel_futures=True)
        if self.map_:
            self.map_.cleanup()

    def verdeel(self, werk, kennis, taken):
        """Verdeelt taken over meer processen en geeft de uitkomsten in dezelfde volgorde. Kan er geen tweede proces
        starten, dan gaat het werk gewoon hier door. `kennis` = wat elke taak nodig heeft."""
        taken = list(taken)
        klaar = 0
        if not self.kapot and len(taken) >= MINST:
            try:
                from concurrent.futures import ProcessPoolExecutor

                if self.pool is None:
                    self.map_ = tempfile.TemporaryDirectory(prefix="garagefiets-", ignore_cleanup_errors=True)
                    self.pool = ProcessPoolExecutor(
                        aantal(), mp_context=multiprocessing.get_context("spawn"), initializer=volle_kracht
                    )
                pad = Path(self.map_.name) / f"{self.nr}_{werk.__name__}.pkl"  # steeds een nieuwe naam: zie _doe
                self.nr += 1
                pad.write_bytes(pickle.dumps(kennis, 5))
                loopt = [self.pool.submit(_doe, werk, str(pad), t) for t in taken]
                for f in loopt:
                    uit = f.result()
                    klaar += 1
                    yield uit
                return
            except GeneratorExit:
                raise
            except Exception:
                self.kapot = True
                print("Verdelen over meer processen lukt niet; het hoofdprogramma doet de rest zelf.")
                traceback.print_exc()
        for t in taken[klaar:]:
            yield werk(kennis, *t)
