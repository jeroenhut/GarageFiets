"""Workouts: .zwo/.erg parsen en een ERG-rit met de simulator."""

import sys, json, tempfile
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from app import workout as wo

ZWO = """<workout_file><name>3x3 drempel</name><description>test</description><workout>
<Warmup Duration="6" PowerLow="0.5" PowerHigh="0.7"/>
<IntervalsT Repeat="2" OnDuration="3" OffDuration="2" OnPower="1.05" OffPower="0.55"><textevent timeoffset="0" message="Gaan!"/></IntervalsT>
<FreeRide Duration="4"/>
<Cooldown Duration="3" PowerLow="0.6" PowerHigh="0.4"/>
</workout></workout_file>"""


def test_parse():
    w = wo.parse_zwo(ZWO)
    assert w.name == "3x3 drempel" and len(w.steps) == 7 and w.duration == 23
    i, x, f = w.at(3)
    assert i == 0 and abs(f - 0.6) < 1e-6  # halverwege de ramp
    i, x, f = w.at(7)
    assert i == 1 and f == 1.05
    i, x, f = w.at(17)
    assert w.steps[i].free and f is None
    e = wo.parse_erg(
        "[COURSE HEADER]\nMINUTES WATTS\n[END COURSE HEADER]\n[COURSE DATA]\n0 100\n5 100\n5 300\n6 300\n[END COURSE DATA]",
        250,
    )
    assert len(e.steps) == 2 and abs(e.steps[1].start - 1.2) < 1e-6


def test_ride():
    from app import config

    tmp = Path(tempfile.mkdtemp())
    config.LOCAL_FILE = tmp / "local.json"
    import app.server as srv
    from fastapi.testclient import TestClient
    from tests.test_core import make_route

    srv.fetch_osm = lambda rt, **k: []
    c = TestClient(srv.app)
    c.post("/api/config", json={"local": {"library_dir": str(tmp / "lib")}})
    c.post("/api/config", json={"shared": {"wind": {"enabled": False}}})
    rt = make_route()
    slug = c.post(
        "/api/routes",
        json={"name": "wo", "coords": [[float(b), float(a), float(e)] for a, b, e in zip(rt.lat, rt.lon, rt.ele)]},
    ).json()["slug"]
    srv.write_meta(slug, video={"start": 0, "end": rt.length, "table": [[0, 0], [rt.length, 100]], "fps": 30})
    r = c.post("/api/workouts/upload", files={"file": ("drempel.zwo", ZWO.encode(), "text/xml")})
    assert r.status_code == 200, r.text
    assert c.get("/api/workouts").json()["workouts"][0]["name"] == "3x3 drempel"
    c.post("/api/trainer/connect?sim=true")
    srv.opname.MIN_SAMPLES = 3
    with c.websocket_connect(f"/ws/ride/{slug}") as ws:
        ws.send_text(json.dumps({"cmd": "workout", "ref": {"source": "file", "id": "drempel.zwo"}}))
        ws.send_text(json.dumps({"cmd": "start"}))
        seen = []
        prof = None
        for _ in range(110):
            s = json.loads(ws.receive_text())
            W = s["workout"]
            if W and W.get("profile"):
                prof = W["profile"]
            if W and not W["done"]:
                seen.append((W["i"], W["target"], s["power"]))
        ws.send_text(json.dumps({"cmd": "intensity", "delta": 0.05}))
        for _ in range(3):
            s = json.loads(ws.receive_text())
        ws.send_text(json.dumps({"cmd": "stop"}))
        for _ in range(5):
            s = json.loads(ws.receive_text())
            if s["saved"]:
                break
    steps = sorted({i for i, _, _ in seen})
    print("stappen", steps, "voorbeeld", seen[25], "laps", len(s["saved"]["laps"]), "profiel", len(prof))
    assert prof and len(steps) >= 3
    i, tgt, pw = seen[25]
    assert tgt and abs(pw - tgt) < 4  # simulator volgt het doelvermogen
    assert len(s["saved"]["laps"]) >= 3


if __name__ == "__main__":
    test_parse()
    test_ride()
    print("OK workouts")
