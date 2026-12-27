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
print("OK builder")
