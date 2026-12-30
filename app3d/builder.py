"""3D-werelden bouwen op de render-pc. Draait mee in de Garagefiets-server. Een claim + hartslag in status.json zorgt dat een
wereld nooit door twee computers tegelijk wordt gebouwd, en dat een afgebroken bouw wordt hervat. Het bouwen zelf gebeurt in een
eigen programma (bouwproces.py), zodat de server ondertussen gewoon werelden kan versturen."""

from __future__ import annotations

import os
import socket
import subprocess
import sys
import threading
import time
import traceback
import uuid

from app import config

HOST = socket.gethostname()
STALE = 120  # zonder hartslag zo lang -> bouw is afgebroken (crash, pc uit)
GEDULD = 900  # s: zo lang wacht een laptop of een andere computer de bouw oppakt
_started = False


def _claim(pipeline, slug: str) -> bool:
    token = f"{HOST}:{os.getpid()}:{uuid.uuid4().hex[:6]}"
    pipeline.set_status(slug, state="building", host=HOST, stage="opgepakt", pct=0, claim=token, begonnen=time.time())
    time.sleep(2)  # andere programma's de kans geven ook te claimen; de laatste wint
    return pipeline.status(slug).get("claim") == token


def hartslag(pipeline, slug: str, stop: threading.Event):
    while not stop.wait(30):
        s = pipeline.status(slug)
        if s.get("state") == "building":
            pipeline.set_status(slug)  # alleen 'updated' verversen


def route_van(slug: str, pipeline, load_route):
    """De route om te bouwen. Een trainingsgebied wordt zo nodig eerst in kaart gebracht (gebied.py)."""
    from . import gebied

    if not gebied.is_gebied(slug):
        return load_route(slug)
    try:
        gebied.voorbereiden(slug, lambda tekst, f: pipeline.set_status(slug, state="building", stage=tekst, pct=0))
        return gebied.bouw_route(slug)
    except Exception as e:
        pipeline.set_status(slug, state="error", stage="fout", error=str(e))
        raise


def op_accu() -> bool:
    """Heeft deze computer een accu? Dan is het een laptop."""
    if sys.platform != "win32":
        return False
    try:
        import ctypes

        stand = (ctypes.c_ubyte * 12)()
        return bool(ctypes.windll.kernel32.GetSystemPowerStatus(stand)) and stand[1] not in (128, 255)
    except Exception:
        return False


def aan_de_beurt(s: dict, standen: list[dict], nu: float, laptop: bool, rijdt: bool) -> bool:
    """Mag deze computer deze wereld nu bouwen? Een laptop laat het aan de pc over: die is veel sneller, en op de laptop wordt
    gefietst. Alleen als er geen andere computer bouwt, of die het een kwartier laat liggen, doet de laptop het zelf."""
    if not laptop:
        return True
    if rijdt:
        return False
    ander = [q for q in standen if q.get("host") not in (None, HOST)]
    if not any(nu - (q.get("updated") or 0) < 30 * 86400 for q in ander):
        return True
    if any(q.get("state") == "building" and nu - (q.get("updated") or 0) < STALE for q in ander):
        return False
    return nu - (s.get("gepland") or s.get("updated") or 0) > GEDULD


def bouw(slug: str):
    """Bouwen in een eigen programma, en meelezen wat het zegt."""
    from . import pipeline, poort

    omg = {"GF_PLOEG": "4"} if poort.rekenen() > 1 and "GF_PLOEG" not in os.environ else {}  # minder hulp per wereld
    p = subprocess.Popen(
        [sys.executable, "-m", "app3d.bouwproces", slug, str(os.getpid())],
        cwd=config.ROOT,
        env={
            **os.environ,
            **omg,
            "GF_DATA": str(config.LOCAL_FILE.parent),
            "PYTHONIOENCODING": "utf-8",
            "PYTHONUNBUFFERED": "1",
        },
        stdin=subprocess.DEVNULL,
        stdout=subprocess.PIPE,
        stderr=subprocess.STDOUT,
        encoding="utf-8",
        errors="replace",
        creationflags=getattr(subprocess, "BELOW_NORMAL_PRIORITY_CLASS", 0),
    )
    for regel in p.stdout:
        print(f"{slug}: {regel.rstrip()}")  # er kunnen meer bouwen tegelijk praten
    if p.wait() and pipeline.status(slug).get("state") == "building":
        pipeline.set_status(
            slug,
            state="error",
            stage="fout",
            error=f"Het bouwen stopte onverwacht (code {p.returncode}). Zie het logboek.",
        )


def wissels_afmaken(pipeline):
    """Ging de pc uit terwijl een nieuwe wereld de oude verving? Dan staat hij compleet klaar en maken we dat eerst af."""
    for d in sorted(pipeline.worlds_dir().iterdir()):
        try:
            pipeline.afmaken(d.name)
        except OSError as e:  # ook WordtVernieuwd: een andere computer is ermee bezig
            print(f"{d.name}: neerzetten nog niet afgemaakt: {e}")


def tegelijk(laptop: bool, rijdt: bool) -> int:
    """Zo veel werelden mag deze computer tegelijk bouwen. Fietst er iemand, dan één: dan telt een vloeiend beeld."""
    from . import poort

    return 1 if laptop or rijdt else poort.werelden()


_lopend: dict[str, threading.Thread] = {}  # wat deze computer nu bouwt


def _begin(slug: str):
    """Een bouw starten zonder erop te wachten."""

    def doe():
        try:
            bouw(slug)
        except Exception:
            traceback.print_exc()

    _lopend[slug] = threading.Thread(target=doe, daemon=True)
    _lopend[slug].start()


def _loop(rijdt):
    """De achtergronddraad die wachtende werelden bouwt, een paar tegelijk. `rijdt` vertelt of er iemand fietst."""
    from . import pipeline, testronde

    time.sleep(8)
    laptop = op_accu()
    gekeken = -1e9
    weg = False  # NAS onbereikbaar: één regel in het logboek als hij wegvalt en één als hij terug is
    while True:
        try:
            loc = config.local()
            if loc.get("render_here") or loc.get("auto_render"):
                if time.time() - gekeken > 600:
                    gekeken = time.time()
                    wissels_afmaken(pipeline)
                standen = {d.name: pipeline.status(d.name) for d in sorted(pipeline.worlds_dir().iterdir())}
                if weg:
                    weg = False
                    print("De bibliotheek is weer bereikbaar")
                for slug in [q for q, draad in _lopend.items() if not draad.is_alive()]:
                    del _lopend[slug]
                vrij = 0 if testronde.meet() else tegelijk(laptop, rijdt()) - len(_lopend)
                for slug, s in standen.items():
                    if vrij < 1:
                        break
                    if slug in _lopend:
                        continue
                    nu = time.time()
                    stale = s.get("state") == "building" and nu - s.get("updated", 0) > STALE
                    if not (s.get("state") == "queued" or stale):
                        continue
                    if aan_de_beurt(s, list(standen.values()), nu, laptop, rijdt()) and _claim(pipeline, slug):
                        _begin(slug)
                        vrij -= 1
                if vrij > 0 and not laptop:  # nog plek: gaan we alles in één keer bouwen? (nacht.py)
                    from . import nacht

                    nacht.volgende(rijdt(), plekken=tegelijk(laptop, rijdt()))
        except config.GeenBibliotheek as e:
            if not weg:
                print(e)
            weg = True
        except Exception:
            traceback.print_exc()
        time.sleep(4 if _lopend else 10)


def start(rijdt=lambda: False):
    global _started
    if not _started:
        _started = True
        threading.Thread(target=_loop, args=(rijdt,), daemon=True).start()
