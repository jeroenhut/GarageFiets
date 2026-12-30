"""Meer werelden tegelijk (15.22): wie mag wanneer, en gaat een plek vanzelf weer open? Zonder internet.
Draaien: python -m tests.test_poort"""

import subprocess
import sys
import tempfile
import threading
import time
from pathlib import Path
from unittest import mock

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
from app import config
from app3d import builder, overpass, pipeline, poort

WERELD = """
import sys, time
from pathlib import Path
sys.path.insert(0, {root!r})
from app import config
config.LOCAL_FILE = Path({local!r})
from app3d import poort
naam = sys.argv[1]
zeg = lambda t: print(naam, t, time.time(), flush=True)
with poort.door("ophalen", 2, pauze=.02):
    zeg("haalt"); time.sleep(.4); zeg("gehaald")
with poort.door("rekenen", 2, pauze=.02):
    zeg("rekent"); time.sleep(.8); zeg("klaar")
"""


def _starten(map_, naam):
    code = WERELD.format(root=str(ROOT), local=str(Path(map_) / "local.json"))
    return subprocess.Popen([sys.executable, "-c", code, naam], stdout=subprocess.PIPE, text=True)


def test_door_elkaar():
    """Vijf programma's: hooguit twee tegelijk per stap, en ophalen loopt door terwijl er gerekend wordt."""
    with tempfile.TemporaryDirectory() as t:
        p = [_starten(t, f"w{i}") for i in range(5)]
        regels = [r.split() for q in p for r in q.communicate(timeout=60)[0].splitlines()]
    assert len(regels) == 20, regels
    tel, meest, samen = dict(haalt=0, rekent=0), dict(haalt=0, rekent=0), 0
    for _, wat, _ in sorted(regels, key=lambda r: float(r[2])):
        begin = {"gehaald": "haalt", "klaar": "rekent"}.get(wat)
        tel[begin or wat] += -1 if begin else 1
        meest = {k: max(meest[k], v) for k, v in tel.items()}
        samen += tel["haalt"] > 0 and tel["rekent"] > 0
    assert meest == dict(haalt=2, rekent=2) and samen, (meest, samen)


def test_vastgelopen():
    """Een programma dat afgebroken wordt, houdt geen plek bezet."""
    with tempfile.TemporaryDirectory() as t, mock.patch.object(config, "LOCAL_FILE", Path(t) / "local.json"):
        p = _starten(t, "stuk")
        assert p.stdout.readline().split()[1] == "haalt"
        with poort.door("ophalen", 2):  # er was nog één plek
            assert poort._pak("ophalen", 2, 0) is None
        p.kill()
        p.wait()
        with poort.door("ophalen", 2), poort.door("ophalen", 2):
            assert poort._pak("ophalen", 2, 0) is None
        gewacht = []
        with poort.door("a", 1):
            draad = threading.Thread(target=lambda: _wacht(gewacht))
            draad.start()
            time.sleep(0.3)
            assert gewacht == ["wacht"], "één melding, niet elke tel"
        draad.join(5)
        assert gewacht == ["wacht", "binnen"]


def _wacht(gewacht):
    with poort.door("a", 1, wacht=lambda: gewacht.append("wacht"), pauze=0.02):
        gewacht.append("binnen")


def test_geheugen():
    """De eerste wereld mag altijd. Is er weinig geheugen vrij, dan komt er geen tweede bij."""
    alles, vrij = poort.geheugen()
    assert alles >= vrij > 0
    with tempfile.TemporaryDirectory() as t, mock.patch.object(config, "LOCAL_FILE", Path(t) / "local.json"):
        with mock.patch.object(poort, "geheugen", lambda: (32e9, 5e9)), poort.door("rekenen", 2, 8e9):
            assert poort._pak("rekenen", 2, 8e9) is None
        with mock.patch.object(poort, "geheugen", lambda: (32e9, 12e9)), poort.door("rekenen", 2, 8e9):
            f = poort._pak("rekenen", 2, 8e9)
            assert f is None, "de eerste is net begonnen en gebruikt zijn geheugen nog niet"
            with mock.patch.object(poort, "JONG", 0):
                f = poort._pak("rekenen", 2, 8e9)
            assert f
            f.close()
    for kernen, gb, n in ((4, 16, 1), (8, 64, 1), (12, 32, 2), (20, 17.1, 1), (20, 34, 3), (32, 128, 3), (20, 0, 1)):
        with (
            mock.patch.object(poort.os, "cpu_count", lambda k=kernen: k),
            mock.patch.object(poort, "geheugen", lambda g=gb: (g * 1e9, g * 1e9)),
            mock.patch.dict(poort.os.environ),
        ):
            poort.os.environ.pop("GF_TEGELIJK", None)
            assert poort.rekenen() == n, (kernen, gb, poort.rekenen())
            assert poort.werelden() == (n + 1 if n > 1 else 1)


def test_bouwer():
    """De bouwer pakt er een paar tegelijk, nooit een wereld twee keer, en één als er gefietst of gemeten wordt."""
    from app3d import nacht, testronde

    with tempfile.TemporaryDirectory() as t, mock.patch.object(config, "LOCAL_FILE", Path(t) / "local.json"):
        config.save({"library_dir": str(Path(t) / "lib"), "render_here": True, "auto_render": True}, None)
        loopt, keer, meest, slot = set(), [], [0], threading.Lock()
        fietst, meet = [False], [False]

        def bouw(slug):
            with slot:
                loopt.add(slug)
                keer.append(slug)
                meest[0] = max(meest[0], len(loopt))
            time.sleep(0.6)
            with slot:
                loopt.remove(slug)
            pipeline.set_status(slug, state="done")

        slaap = time.sleep
        import types

        klok = types.SimpleNamespace(time=time.time, sleep=lambda s: slaap(min(s, 0.03)))
        with (
            mock.patch.object(builder, "bouw", bouw),
            mock.patch.object(builder, "time", klok),
            mock.patch.object(poort, "werelden", lambda: 3),
            mock.patch.object(nacht, "volgende", lambda *a, **k: None),
            mock.patch.object(testronde, "meet", lambda: meet[0]),
        ):

            def tot(voorwaarde):
                eind = time.time() + 20
                while not voorwaarde():
                    assert time.time() < eind, (keer, loopt)
                    slaap(0.02)

            for i in range(7):
                pipeline.inplannen(f"w{i}")
            threading.Thread(target=builder._loop, args=(lambda: fietst[0],), daemon=True).start()
            tot(lambda: len(keer) == 7 and not loopt)
            assert sorted(keer) == [f"w{i}" for i in range(7)] and meest[0] == 3, (keer, meest)
            keer.clear()
            meest[0], fietst[0] = 0, True
            for i in range(3):
                pipeline.inplannen(f"w{i}")
            tot(lambda: len(keer) == 3 and not loopt)
            assert meest[0] == 1, "tijdens een rit één tegelijk"
            slaap(0.3)
            keer.clear()
            meet[0] = True
            slaap(0.2)
            pipeline.inplannen("w5")
            slaap(0.6)
            assert not keer, "niet bouwen tijdens een testronde"
            meet[0] = False
            tot(lambda: keer == ["w5"] and not loopt)


def test_osm_om_de_beurt():
    """Overpass krijgt van alle bouwen samen één vraag tegelijk."""
    bezig, meest, slot = [0], [0], threading.Lock()

    def een(*a):
        with slot:
            bezig[0] += 1
            meest[0] = max(meest[0], bezig[0])
        time.sleep(0.05)
        with slot:
            bezig[0] -= 1
        return [1]

    with tempfile.TemporaryDirectory() as t, mock.patch.object(config, "LOCAL_FILE", Path(t) / "local.json"):
        with mock.patch.object(overpass, "_een", een):
            with mock.patch.object(overpass, "beurt", lambda: poort.door("osm", 1, pauze=0.01)):
                d = [threading.Thread(target=overpass.vraag, args=("q",)) for _ in range(5)]
                [q.start() for q in d]
                [q.join() for q in d]
            assert meest[0] == 1 and overpass.vraag("q") == [1]


def test_bewaar_heel():
    """Veel schrijvers en lezers van hetzelfde bestand: niemand ziet een half bestand, en er blijft niets achter."""
    with tempfile.TemporaryDirectory() as t:
        p, fout, stop = Path(t) / "a" / "tegel.png", [], threading.Event()
        inhoud = [bytes([i]) * 200_000 for i in range(4)]

        def lees():
            while not stop.is_set():
                if p.exists() and p.read_bytes() not in inhoud:
                    fout.append(1)

        draden = [threading.Thread(target=lambda d=d: [config.bewaar_heel(p, d) for _ in range(30)]) for d in inhoud]
        lezer = threading.Thread(target=lees)
        [q.start() for q in (lezer, *draden)]
        [q.join() for q in draden]
        stop.set()
        lezer.join()
        assert not fout and [q.name for q in p.parent.iterdir()] == ["tegel.png"]


if __name__ == "__main__":
    for naam, f in list(globals().items()):
        if naam.startswith("test_") and callable(f):
            f()
            print("OK", naam)
    print("poort: in orde")
