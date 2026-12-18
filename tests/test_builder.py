"""Wereld in de wachtrij (vanaf de laptop) wordt door de Garagefiets-server op de pc opgepakt."""

import sys, tempfile, time
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from app import config

tmp = Path(tempfile.mkdtemp())
config.LOCAL_FILE = tmp / "local.json"
config.save(
    {"library_dir": str(tmp / "lib"), "image_cache": str(tmp / "c"), "render_here": True, "auto_render": True}, None
)
from app3d import builder, pipeline

done = []
pipeline.build = lambda slug, rt, rd, host: (done.append(slug), pipeline.set_status(slug, state="done"))
pipeline.set_status("rondje", state="queued")
_sl = time.sleep
import types

builder.time = types.SimpleNamespace(time=time.time, sleep=lambda s: _sl(min(s, 0.2)))
builder.start(lambda s: "route", lambda: tmp)
t0 = time.time()
while not done and time.time() - t0 < 10:
    time.sleep(0.2)
assert done == ["rondje"] and pipeline.status("rondje")["state"] == "done", done
print("OK builder")
