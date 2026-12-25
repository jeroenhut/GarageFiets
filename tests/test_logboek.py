"""Logboek en voortgang van het bouwen (app/logboek.py, app3d/voortgang.py). Draaien: python -m tests.test_logboek"""

import io, json, logging, sys, tempfile, time, zipfile
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from app import config

tmp = Path(tempfile.mkdtemp())
config.LOCAL_FILE, config.DATA = tmp / "local.json", tmp / "data"
config.save({"library_dir": str(tmp / "lib"), "render_here": True}, {"strava": {"client_secret": "zeergeheim123"}})
from app import logboek
from app3d import builder

builder.start = lambda *a: None  # hier niet echt bouwen
from fastapi.testclient import TestClient

from app3d import pipeline, rondes
from app3d.server import app

c = TestClient(app)


def lees():
    return "".join(p.read_text("utf-8") for p in logboek.map_().glob("logboek-*.txt"))


# 1. wat op het scherm komt, staat erin; sleutels en gebruikersnaam niet
print("hallo vanaf de server", r"C:\Users\Jeroe\Downloads\x.gpx", "zeergeheim123", "access_token=abcdef123456")
t = lees()
assert "Garagefiets " in t and "hallo vanaf de server" in t
assert "Jeroe" not in t and "zeergeheim123" not in t and "abcdef123456" not in t, t

# 2. gelukte opvragingen niet, mislukte wel
log = logging.getLogger("uvicorn.access")
log.setLevel(logging.INFO)
vorm = '%s - "%s %s HTTP/%s" %d'
log.info(vorm, "127.0.0.1:1", "GET", "/api3d/worlds", "1.1", 200)
log.info(vorm, "127.0.0.1:1", "GET", "/worlds/x/tiles/kapot.glb", "1.1", 500)
log.info(vorm, "127.0.0.1:1", "POST", "/api3d/logboek/regels", "1.1", 200)
t = lees()
assert "/api3d/worlds" not in t and "kapot.glb" in t and "logboek/regels" not in t

# 3. regels van het scherm
assert c.post(
    "/api3d/logboek/regels", json={"regels": ["22:00:00 FOUT: tegel 3_4\nstapel", "rit: 58 beelden/s"]}
).json()["ok"]
assert "tegel 3_4" in lees() and "58 beelden/s" in lees()

# 4. bouwen: één regel per stap, en alles in de balk
rondes.WERK["camerig-vaalserberg"] = dict(stand="bezig", tekst="Wegen ophalen")
pipeline.set_status("a-klaar", state="done", stage="klaar", pct=100, built=time.time())
pipeline.set_status("b-bezig", state="building", stage="Tegel 1 van 9", pct=40, begonnen=time.time() - 300)
pipeline.set_status("b-bezig", state="building", stage="Tegel 2 van 9", pct=44)
pipeline.set_status("c-wacht", state="queued", stage="in wachtrij", pct=0)
pipeline.set_status("d-fout", state="error", stage="fout", error="kapot")
pipeline.set_status("e-oud", state="done", stage="klaar", built=time.time() - 9999)
assert lees().count("b-bezig: building") == 1 and "d-fout: error" in lees() and "FOUT: kapot" in lees()
r = c.get("/api3d/bouw").json()
assert r["bouwt_hier"] and [w["stand"] for w in r["werk"]] == ["bouwt", "route", "wacht", "fout", "klaar"], r
b = r["werk"][0]
assert b["pct"] == 44 and 299 <= b["duur"] <= 310 and not b["hapert"]
s = json.loads((pipeline.worlds_dir() / "b-bezig/status.json").read_text("utf-8"))
(pipeline.worlds_dir() / "b-bezig/status.json").write_text(json.dumps(s | {"updated": time.time() - 500}), "utf-8")
assert c.get("/api3d/bouw").json()["werk"][0]["hapert"]

# 5. de zip
z = zipfile.ZipFile(io.BytesIO(c.get("/api3d/logboek/zip").content))
assert "stand.json" in z.namelist() and any(n.startswith("logboek-") for n in z.namelist())
alles = "".join(z.read(n).decode() for n in z.namelist())
assert "zeergeheim123" not in alles and json.loads(z.read("stand.json"))["werelden"]["d-fout"]["error"] == "kapot"
print("OK logboek en voortgang")
