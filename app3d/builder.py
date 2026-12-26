"""3D-werelden bouwen op de render-pc. Draait mee in de gewone Garagefiets-server (die op de pc automatisch
start) én in Garagefiets 3D als die op de render-pc draait. Een claim + hartslag in status.json zorgt dat
een wereld nooit door twee programma's tegelijk wordt gebouwd, en dat een afgebroken bouw wordt hervat."""

from __future__ import annotations

import os
import socket
import threading
import time
import traceback
import uuid

from app import config

from . import ploeg

HOST = socket.gethostname()
STALE = 120  # zonder hartslag zo lang -> bouw is afgebroken (crash, pc uit)
_started = False


def _claim(pipeline, slug: str) -> bool:
    token = f"{HOST}:{os.getpid()}:{uuid.uuid4().hex[:6]}"
    pipeline.set_status(slug, state="building", host=HOST, stage="opgepakt", pct=0, claim=token, begonnen=time.time())
    time.sleep(2)  # andere programma's de kans geven ook te claimen; de laatste wint
    return pipeline.status(slug).get("claim") == token


def _heartbeat(pipeline, slug: str, stop: threading.Event):
    while not stop.wait(30):
        s = pipeline.status(slug)
        if s.get("state") == "building":
            pipeline.set_status(slug)  # alleen 'updated' verversen


def _route(slug: str, pipeline, load_route):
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


def _loop(load_route, routes_dir):
    from . import pipeline

    time.sleep(8)
    while True:
        try:
            loc = config.local()
            if loc.get("render_here") or loc.get("auto_render"):
                for d in sorted(pipeline.worlds_dir().iterdir()):
                    s = pipeline.status(d.name)
                    stale = s.get("state") == "building" and time.time() - s.get("updated", 0) > STALE
                    if (s.get("state") == "queued" or stale) and _claim(pipeline, d.name):
                        kracht = "volle kracht" if ploeg.volle_kracht() else "gewone snelheid"
                        print(f"Bouwen met {ploeg.aantal()} processen, {kracht}")
                        stop = threading.Event()
                        threading.Thread(target=_heartbeat, args=(pipeline, d.name, stop), daemon=True).start()
                        try:
                            pipeline.build(d.name, _route(d.name, pipeline, load_route), routes_dir(), HOST)
                        except Exception:
                            traceback.print_exc()
                        finally:
                            stop.set()
                        break
        except Exception:
            traceback.print_exc()
        time.sleep(10)


def start(load_route, routes_dir):
    global _started
    if not _started:
        _started = True
        threading.Thread(target=_loop, args=(load_route, routes_dir), daemon=True).start()
