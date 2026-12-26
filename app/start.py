"""Garagefiets starten (15.12.1): start.bat roept dit aan, niet meer rechtstreeks uvicorn.

Tot 15.12 kon een nieuwe versie niet starten zolang een oude nog openstond. uvicorn stopt dan met code 3, en die betekent
in start.bat 'bijgewerkt, begin opnieuw'. Zo probeerde 15.11 het vijfduizend keer, terwijl de browser gewoon de oude 15.10
liet zien. Nu: draait deze of een nieuwere versie al, dan openen we alleen het scherm. Draait er een oudere, dan stopt die.

    python -m app.start          starten en het scherm openen
    python -m app.start server   zonder scherm (automatisch starten)
"""

from __future__ import annotations

import csv
import io
import json
import os
import re
import socket
import subprocess
import sys
import threading
import time
import urllib.request

from . import config, system

POORT = 8001
ADRES = f"http://127.0.0.1:{POORT}"


def draait() -> dict | None:
    """Wat luistert er op onze poort? None: niets. {'version': None}: een ander programma."""
    try:
        with socket.create_connection(("127.0.0.1", POORT), 2):
            pass
    except OSError:
        return None
    haal = urllib.request.build_opener(urllib.request.ProxyHandler({})).open  # rechtstreeks, niet via een proxy
    for pad in ("/api3d/versie", "/gf/api/system"):  # het tweede kennen ook oude versies, maar dat kan even duren
        try:
            with haal(ADRES + pad, timeout=20) as r:
                d = json.load(r)
            return {"version": str(d["version"]), "rit": bool(d.get("rit"))}
        except (OSError, ValueError, KeyError, TypeError):
            continue
    try:  # een Garagefiets die zijn bibliotheek niet vindt geeft op beide geen antwoord
        with haal(ADRES + "/", timeout=20) as r:
            if b"Garagefiets" in r.read(20000):
                return {"version": "0", "rit": False}
    except (OSError, ValueError):
        pass
    return {"version": None}


def luisteraar(netstat: str) -> int | None:
    """Procesnummer uit 'netstat -ano'. De naam van de toestand is vertaald, het adres van de andere kant niet."""
    for r in netstat.splitlines():
        w = r.split()
        if len(w) >= 4 and w[0] == "TCP" and w[1] == f"127.0.0.1:{POORT}" and w[2].endswith(":0") and w[-1].isdigit():
            return int(w[-1])
    return None


def oude_vensters(processen: list[dict], ik: int, hier: str) -> list[int]:
    """Oudere Garagefietsen (tot en met 15.12) die nog draaien of steeds opnieuw proberen te starten."""
    ouder = {int(p["ProcessId"]): int(p["ParentProcessId"]) for p in processen}
    familie = set()
    while ik in ouder and ik not in familie:
        familie.add(ik)
        ik = ouder[ik]
    familie.add(ik)
    hier, uit = hier.lower().rstrip("\\/"), []
    for p in processen:
        nr, regel = int(p["ProcessId"]), (p.get("CommandLine") or "").lower()
        if nr in familie:
            continue
        server = "uvicorn" in regel and "app3d.server:app" in regel
        venster = (
            p.get("Name", "").lower() == "cmd.exe"
            and "garagefiets" in regel
            and re.search(r"start(3d)?\.bat", regel)
            and hier + "\\" not in regel
        )
        if server or venster:
            uit.append(nr)
    return uit


def _uitvoer(*opdracht) -> str:
    try:
        r = subprocess.run(opdracht, capture_output=True, timeout=30)
        return r.stdout.decode("utf-8", "replace")
    except (OSError, subprocess.SubprocessError):
        return ""


def _processen() -> list[dict]:
    t = _uitvoer(
        "powershell",
        "-NoProfile",
        "-Command",
        "[Console]::OutputEncoding=[Text.Encoding]::UTF8; Get-CimInstance Win32_Process | "
        "Select-Object ProcessId,ParentProcessId,Name,CommandLine | ConvertTo-Csv -NoTypeInformation",
    )
    return [r for r in csv.DictReader(io.StringIO(t)) if (r.get("ProcessId") or "").isdigit() and r["ParentProcessId"]]


def stop_oude():
    if os.name != "nt":
        return
    weg = oude_vensters(_processen(), os.getpid(), str(config.ROOT))
    nr = luisteraar(_uitvoer("netstat", "-ano", "-p", "TCP"))
    if nr and nr not in weg and nr != os.getpid():
        weg.append(nr)
    for p in weg:
        _uitvoer("taskkill", "/PID", str(p), "/T", "/F")


def _plek() -> socket.socket | None:
    """De poort nu al vastleggen, zodat een ander venster hem niet net voor onze neus pakt."""
    s = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
    try:
        if os.name == "nt":
            s.setsockopt(socket.SOL_SOCKET, socket.SO_EXCLUSIVEADDRUSE, 1)
        else:
            s.setsockopt(socket.SOL_SOCKET, socket.SO_REUSEADDR, 1)
        s.bind(("127.0.0.1", POORT))
        return s
    except OSError:
        s.close()
        return None


def maak_plek(stop=stop_oude, wacht=1.0):
    """-> (socket, None) als wij mogen starten, anders (None, uitleg). Uitleg '' = hij draait al, alles goed."""
    eigen = system.version()
    if os.name == "nt" and draait() is None:
        stop()  # een oud venster kan nog steeds om de paar seconden proberen te starten
    for _ in range(6):
        s = _plek()
        if s:
            return s, None
        d = draait()
        if d is None:  # net gestopt, of nog aan het opstarten
            time.sleep(wacht)
            continue
        if d["version"] is None:
            return None, f"Een ander programma gebruikt poort {POORT}. Sluit dat, of start de computer opnieuw."
        if system._vkey(d["version"]) >= system._vkey(eigen):
            return None, ""
        if d.get("rit"):
            return None, f"Garagefiets {d['version']} neemt nu een rit op. Rond die eerst af en start dan opnieuw."
        print(f"Garagefiets {d['version']} staat nog open. Ik sluit die en start {eigen}.")
        stop()
        time.sleep(wacht)
    return None, "Een oude Garagefiets blijft openstaan. Start de computer opnieuw en probeer het nog eens."


def open_scherm():
    """Edge als losse app, zonder adresbalk; anders de gewone browser."""
    if os.name == "nt":
        opdracht = f"Start-Process msedge -ArgumentList '--app={ADRES}','--start-maximized'"
        r = subprocess.run(["powershell", "-NoProfile", "-WindowStyle", "Hidden", "-Command", opdracht])
        if r.returncode == 0:
            return
    import webbrowser

    webbrowser.open(ADRES)


def _open_als_klaar(server):
    for _ in range(600):
        if server.started:
            return open_scherm()
        time.sleep(0.1)


def main(scherm=True) -> int:
    s, uitleg = maak_plek()
    if s is None:
        if uitleg:
            print("\n" + uitleg + "\n")
            return 1
        print("Garagefiets draait al.")
        if scherm:
            open_scherm()
        return 0
    if os.name == "nt" and system.autostart_status():
        try:  # automatisch starten moet deze versie openen, niet de map van een oude
            system.set_autostart(True)
        except (OSError, subprocess.SubprocessError):
            pass
    import uvicorn

    from app3d.server import app

    server = uvicorn.Server(uvicorn.Config(app, host="127.0.0.1", port=POORT))
    if scherm:
        threading.Thread(target=_open_als_klaar, args=(server,), daemon=True).start()
    server.run(sockets=[s])
    # nooit code 3: die is voor 'bijgewerkt, opnieuw starten' (system.restart_later)
    return 0 if server.started else 1


if __name__ == "__main__":
    sys.exit(main(scherm="server" not in sys.argv[1:] and not os.environ.get("GF_HER")))
