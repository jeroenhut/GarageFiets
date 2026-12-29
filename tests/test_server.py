"""Integratietest van de kern-API (/gf): instellingen, routes, rit opnemen met de simulator, rondes, FIT, screenshots.
Geen internet nodig. Draaien: python -m tests.test_server"""

import base64, json, sys, shutil, tempfile
from pathlib import Path
import cv2, fitdecode, numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from app import config, erg

tmp = Path(tempfile.mkdtemp())
config.LOCAL_FILE = tmp / "local.json"
import app.server as srv
from tests.test_core import make_route
from fastapi.testclient import TestClient

base = np.full((360, 640, 3), (60, 120, 60), np.uint8)
srv.opname.MIN_SAMPLES = 3

c = TestClient(srv.app)
lib = tmp / "nas_share"
r = c.post(
    "/api/config", json={"local": {"library_dir": str(lib), "image_cache": str(tmp / "cache"), "render_here": False}}
).json()
assert r["library"] == str(lib)
c.post("/api/config", json={"shared": {"athlete": {"ftp": 260, "weight": 80}, "wind": {"enabled": False}}})
sh = c.get("/api/config").json()["shared"]
assert sh["athlete"]["ftp"] == 260 and sh["athlete"]["max_hr"] == 185 and (lib / "settings.json").exists()
# de oude pagina van deze server verwijst door naar het ene programma op poort 8001
r0 = c.get("/", follow_redirects=False)
assert r0.status_code in (302, 307) and r0.headers["location"].endswith(":8001/"), r0.status_code

rt = make_route()
coords = [[float(lo), float(la), float(e)] for la, lo, e in zip(rt.lat, rt.lon, rt.ele)]
slug = c.post("/api/routes", json={"name": "Testrondje Assen", "coords": coords}).json()["slug"]
assert c.get("/api/routes").json()[0]["slug"] == slug
assert c.get(f"/api/routes/{slug}").json()["profile"]["dist"][-1] > 600

c.post("/api/trainer/connect?sim=true")
with c.websocket_connect(f"/ws/ride/{slug}") as ws:
    ws.send_text(json.dumps({"cmd": "wind", "value": False}))
    ws.send_text(json.dumps({"cmd": "start"}))
    for _ in range(25):
        s = json.loads(ws.receive_text())
    ws.send_text(json.dumps({"cmd": "pause"}))
    for _ in range(35):
        s = json.loads(ws.receive_text())
    ws.send_text(json.dumps({"cmd": "start"}))
    for _ in range(35):
        s = json.loads(ws.receive_text())
    ws.send_text(json.dumps({"cmd": "lap"}))
    for _ in range(30):
        s = json.loads(ws.receive_text())
    print("lap", s["lap"], s["last_lap"], s["ride"])
    assert s["lap"]["n"] == 2 and s["last_lap"]["n"] == 1
    rid = s["ride_id"]
    img = cv2.imencode(".jpg", base)[1].tobytes()
    c.post(
        f"/api/rides/{rid}/shot",
        json={"data": "data:image/jpeg;base64," + base64.b64encode(img).decode(), "label": "km 1"},
    )
    ws.send_text(json.dumps({"cmd": "stop"}))
    saved = None
    for _ in range(10):
        s = json.loads(ws.receive_text())
        if s["saved"]:
            saved = s["saved"]
            break
print("saved", {k: saved[k] for k in ("seconds", "distance", "avg_power", "np", "tss")})

# vast vermogen zonder training: aan, per stap bijstellen, binnen grenzen, en uit
naar_trainer = []
erg.OPBOUW = 0  # het rustig opbouwen staat in test_erg
echt_vast = type(srv.HUB.trainer).set_target_power


async def luister(self, w):
    naar_trainer.append(w)
    return await echt_vast(self, w)


type(srv.HUB.trainer).set_target_power = luister
with c.websocket_connect(f"/ws/ride/{slug}") as ws:

    def doe(*opdrachten):
        for q in opdrachten:
            ws.send_text(json.dumps(q))
        for _ in range(8):
            s = json.loads(ws.receive_text())
        return s["vast"], naar_trainer[-1]

    doe({"cmd": "wind", "value": False}, {"cmd": "demo"}, {"cmd": "start"})
    assert doe({"cmd": "vast", "delta": 5}) == (None, None), "bijstellen kan pas als het aan staat"
    assert doe({"cmd": "vast", "value": 180}) == (180, 180)
    assert doe({"cmd": "sturing", "value": "helling"}, {"cmd": "vast", "delta": 5}) == (185, 185)
    assert doe({"cmd": "pause"}) == (185, None), "in de pauze laat de trainer los"
    assert doe({"cmd": "start"}, {"cmd": "vast", "value": 5000}) == (600, 600)
    assert doe({"cmd": "vast", "value": None}) == (None, None)
type(srv.HUB.trainer).set_target_power = echt_vast
print("vast vermogen ok")

# demo: springen en niet opslaan; wind aan zonder weerdata mag de rit niet laten crashen
with c.websocket_connect(f"/ws/ride/{slug}") as ws:
    ws.send_text(json.dumps({"cmd": "wind", "value": True}))
    ws.send_text(json.dumps({"cmd": "demo"}))
    ws.send_text(json.dumps({"cmd": "start"}))
    for _ in range(5):
        s = json.loads(ws.receive_text())
    d0 = s["d"]
    ws.send_text(json.dumps({"cmd": "seek", "delta": 1000}))
    for _ in range(5):
        s = json.loads(ws.receive_text())
    assert s["d"] > d0 + 300, (d0, s["d"])
    ws.send_text(json.dumps({"cmd": "stop"}))
    for _ in range(10):
        s = json.loads(ws.receive_text())
        if s["saved"]:
            break
    assert "Demo" in s["saved"].get("error", ""), s["saved"]
print("demo ok")
rides = c.get("/api/rides").json()
assert rides[0]["shots"] == ["01_km-1.jpg"], rides[0]["shots"]
fit = c.get(f"/api/rides/{rid}/fit").content
(tmp / "r.fit").write_bytes(fit)
names = {}
with fitdecode.FitReader(str(tmp / "r.fit"), check_crc=fitdecode.CrcCheck.ENABLED) as fr:
    for f in fr:
        if isinstance(f, fitdecode.FitDataMessage):
            names[f.name] = names.get(f.name, 0) + 1
            if f.name == "session":
                sess = {k.name: k.value for k in f.fields}
assert names["lap"] == 2 and len(saved["laps"]) == 2, (names, saved["laps"])
print("laps", saved["laps"])
print("fit", names, sess["sub_sport"], sess["total_timer_time"], sess["total_elapsed_time"], sess["threshold_power"])
assert sess["total_elapsed_time"] > sess["total_timer_time"]  # pauze zit erin
shutil.rmtree(tmp)
print("ALLES OK")
