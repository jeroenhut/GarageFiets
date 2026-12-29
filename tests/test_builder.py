"""Wereld in de wachtrij wordt opgepakt en gebouwd in een eigen programma; de vorige wereld blijft tot het eind te rijden; een
laptop laat het bouwen aan de pc over."""

import json
import sys
import tempfile
import time
import types
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from app import config

tmp = Path(tempfile.mkdtemp())
config.LOCAL_FILE = tmp / "local.json"
config.save(
    {"library_dir": str(tmp / "lib"), "image_cache": str(tmp / "c"), "render_here": True, "auto_render": True}, None
)
from app3d import builder, pipeline

# ---- 1. wat in de wachtrij staat, wordt opgepakt
echt, done = builder.bouw, []
builder.bouw = lambda slug: (done.append(slug), pipeline.set_status(slug, state="done"))
pipeline.inplannen("rondje")
_sl = time.sleep
builder.time = types.SimpleNamespace(time=time.time, sleep=lambda s: _sl(min(s, 0.2)))
builder.start()
t0 = time.time()
while not done and time.time() - t0 < 10:
    time.sleep(0.2)
assert done == ["rondje"] and pipeline.status("rondje")["state"] == "done", done

# ---- 2. het eigen programma: deze route bestaat niet, dus de fout moet netjes in de stand terechtkomen
pipeline.set_status("bestaat-niet", state="building")
echt("bestaat-niet")
s = pipeline.status("bestaat-niet")
assert s["state"] == "error" and s["error"], s

# ---- 3. tijdens opnieuw bouwen blijft de oude wereld heel, daarna staat er alleen de nieuwe
w = pipeline.worlds_dir() / "berg"
(w / "tiles").mkdir(parents=True)
(w / "tiles" / "oud.glb").write_text("oud")
(w / "world.json").write_text('{"nr": 1}')
assert not pipeline.heel("berg"), "een halve wereld van vroeger telt niet als klaar"
pipeline.set_status("berg", state="done")
assert (
    pipeline.inplannen("berg")["state"] == "queued"
    and pipeline.heel("berg")
    and pipeline.bezig(pipeline.status("berg"))
)
nieuw = tmp / "nieuw"
(nieuw / "tiles").mkdir(parents=True)
(nieuw / "tiles" / "nieuw.glb").write_text("nieuw")
(nieuw / "world.json").write_text('{"nr": 2}')
pipeline.neerzetten(nieuw, w)
assert json.loads((w / "world.json").read_text())["nr"] == 2 and (w / "status.json").is_file()
assert [p.name for p in (w / "tiles").iterdir()] == ["nieuw.glb"] and not list(w.glob(".*"))
pipeline.set_status("berg", state="error")
assert pipeline.heel("berg"), "mislukt opnieuw bouwen: de vorige wereld staat er nog"

# ---- 3b. de NAS valt weg tijdens het omwisselen: na elke stap die kan mislukken is de wereld daarna toch helemaal nieuw
import os


def wereld(d, wat):
    (d / "tiles").mkdir(parents=True)
    (d / "tiles" / f"{wat}.glb").write_text(wat)
    for n in ("far.glb", "net.json", "world.json"):
        (d / n).write_text(json.dumps(wat))


def soort(d):
    return {json.loads((d / n).read_text()) for n in ("far.glb", "net.json", "world.json")} | {
        p.stem for p in (d / "tiles").iterdir()
    }


stappen, echt_doe, slaap = 0, pipeline._volhouden, pipeline.time.sleep
pipeline.time.sleep = lambda s: None
for kapot in range(1, 7):
    w, n = pipeline.worlds_dir() / f"storing-{kapot}", tmp / f"n{kapot}"
    wereld(w, "oud")
    wereld(n, "nieuw")
    pipeline.set_status(w.name, state="building")
    teller = [0]

    def doe(f, *a):
        if f is not pipeline.shutil.copyfile:
            teller[0] += 1
            if teller[0] >= kapot:
                raise OSError("NAS weg")
        return echt_doe(f, *a)

    pipeline._volhouden = doe
    mislukt = False
    try:
        pipeline.neerzetten(n, w)
    except OSError:
        mislukt = True
        stappen += 1
        pipeline.set_status(w.name, state="error", error="NAS weg")
    pipeline._volhouden = echt_doe
    if mislukt:
        assert pipeline.afmaken(w.name), kapot
        s = pipeline.status(w.name)
        assert s["state"] == "done" and not s["error"] and pipeline.heel(w.name), s
    assert soort(w) == {"nieuw"} and not list(w.glob(".*")), (kapot, soort(w))
    assert not pipeline.afmaken(w.name), "niets meer te doen"
assert stappen >= 4, stappen

# een andere computer is net bezig: afblijven, en na drie minuten stilte overnemen
w = pipeline.worlds_dir() / "bezig"
wereld(w, "oud")
wereld(w / ".nieuw", "nieuw")
(w / pipeline.MERK).write_text("{}")
try:
    pipeline.afmaken("bezig")
    raise AssertionError("moet wachten")
except pipeline.WordtVernieuwd:
    assert soort(w) == {"oud"}
os.utime(w / pipeline.MERK, (0, 0))
builder.wissels_afmaken(pipeline)
assert soort(w) == {"nieuw"}
# mislukt al het klaarzetten, dan staat er geen merkteken en blijft de oude wereld gewoon staan
w = pipeline.worlds_dir() / "half"
wereld(w, "oud")


def kapotte_kopie(f, *a):
    raise OSError("NAS weg")


pipeline._volhouden = kapotte_kopie
try:
    pipeline.neerzetten(tmp / "n1", w)
    raise AssertionError("moet mislukken")
except OSError:
    pass
pipeline._volhouden = echt_doe
assert not pipeline.afmaken("half") and soort(w) == {"oud"}
pipeline.time.sleep = slaap

# ---- 4. laptop en pc
nu = 1e6
wacht = dict(state="queued", gepland=nu - 60, updated=nu - 60)
pc = dict(state="done", host="PC", updated=nu - 5000)
beurt = lambda s, standen, laptop=True, rijdt=False: builder.aan_de_beurt(s, standen, nu, laptop, rijdt)
assert beurt(wacht, [wacht, pc], laptop=False, rijdt=True)
assert not beurt(wacht, [wacht, pc]), "de pc is er voor"
assert beurt(wacht, [wacht]), "geen andere computer: dan bouwt de laptop zelf"
assert not beurt(wacht, [wacht], rijdt=True), "nooit tijdens een rit op de laptop"
lang = wacht | dict(gepland=nu - 1000)
assert beurt(lang, [lang, pc]) and not beurt(lang, [lang, pc | dict(state="building", updated=nu - 20)])
# ---- de NAS een tijd weg: twee regels in het logboek, geen duizenden (29 december: 2244 regels in een half uur)
import contextlib, io

from app import config as _c

uit, lib = io.StringIO(), _c.library


def _weg():
    raise _c.GeenBibliotheek("NAS weg")


with contextlib.redirect_stdout(uit), contextlib.redirect_stderr(uit):
    _c.library = _weg
    _sl(1.5)
    _c.library = lib
    _sl(1)
assert uit.getvalue().count("NAS weg") == 1 and "Traceback" not in uit.getvalue(), uit.getvalue()[:500]
assert uit.getvalue().count("weer bereikbaar") == 1
print("OK builder")
