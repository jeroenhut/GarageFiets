"""Eén wereld bouwen in een eigen programma: python -m app3d.bouwproces <slug> <nummer van de server> (15.13).

Eerst bouwde de server zelf, in een draad. Python rekent met één kern tegelijk, dus tijdens het bouwen kwam het versturen van
een landschap nauwelijks aan de beurt: routes laadden traag of leken vast te zitten. Dit programma draait ernaast, met lagere
voorrang dan het fietsen. builder.py start het, en zet wat het zegt in het logboek. Stopt de server, dan stopt dit ook."""

from __future__ import annotations

import os
import sys
import threading
import time


def _server_leeft(pid: int):
    """Een functie die zegt of de server er nog is."""
    if sys.platform != "win32":
        return lambda: os.getppid() == pid
    import ctypes
    from ctypes import wintypes

    k = ctypes.WinDLL("kernel32", use_last_error=True)
    k.OpenProcess.restype = wintypes.HANDLE
    k.WaitForSingleObject.argtypes = [wintypes.HANDLE, wintypes.DWORD]
    greep = k.OpenProcess(0x00100000, False, pid)  # SYNCHRONIZE: alleen wachten tot hij stopt
    return lambda: not greep or k.WaitForSingleObject(greep, 0) != 0


def _waak(leeft):
    while leeft():
        time.sleep(2)
    os._exit(4)


def main(slug: str, pid: int) -> int:
    """Bouwt één wereld in een eigen programma. Zo blijft de server vloeiend, en een bouw die vastloopt neemt hem niet
    mee. Stopt vanzelf als de server (`pid`) er niet meer is."""
    threading.Thread(target=_waak, args=(_server_leeft(pid),), daemon=True).start()
    if sys.platform != "win32":
        os.nice(5)  # op Windows geeft builder.py de lagere voorrang mee
    from app import logboek
    from app import server as gf

    from . import builder, overpass, pipeline, ploeg, poort

    logboek.geheimen()
    kracht = "volle kracht" if ploeg.volle_kracht() else "gewone snelheid"
    print(f"Bouwen met {ploeg.aantal()} processen, {kracht}")
    stop = threading.Event()
    threading.Thread(target=builder.hartslag, args=(pipeline, slug, stop), daemon=True).start()
    overpass.beurt = lambda: poort.door("osm", 1)
    beurt = lambda: pipeline.set_status(slug, stage="wacht op zijn beurt om gegevens op te halen", pct=0)
    try:
        with poort.door("ophalen", poort.OPHALEN, wacht=beurt):  # een gebied eerst in kaart brengen
            route = builder.route_van(slug, pipeline, gf.load_route)
        pipeline.build(slug, route, gf.routes_dir(), builder.HOST)
        return 0
    except Exception:  # staat al op het scherm en in status.json
        return 1
    finally:
        stop.set()


if __name__ == "__main__":
    sys.exit(main(sys.argv[1], int(sys.argv[2])))
