"""Rit delen (app3d/ritdelen.py): alles in één zip, vermogen alleen als je dat wilt. Draaien: python -m tests.test_ritdelen"""

import json, sys, tempfile, time, zipfile, io, base64
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from app import config

tmp = Path(tempfile.mkdtemp())
config.LOCAL_FILE, config.DATA = tmp / "local.json", tmp / "data"
config.save({"library_dir": str(tmp / "lib")}, {"strava": {"client_secret": "zeergeheim123"}})
from fastapi.testclient import TestClient

from app import logboek, opname
from app3d.ritdelen import lees_logboek
from app3d.server import app

c = TestClient(app)
begin = time.time() - 40
rid = "2026-12-29_1800_testrit"
# de NAS was weg: de rit staat nog op deze computer
d = opname.hier() / rid
d.mkdir(parents=True)
(d / "ride.fit").write_bytes(b"nepfit")
som = dict(
    id=rid, route="testrit", name="Testrit", date=begin, distance=12345.0, seconds=1800, avg_power=211, avg_hr=143
)
(d / "summary.json").write_text(json.dumps(som), "utf-8")

vorm = (
    "18:00:00 rit: testrit op {m} m (riding): {f} beelden/s (scherm 60), traagste {t} ms, {h} haperingen, processor 6.0 ms, "
    "9 tegels, 300 opdrachten, 900k driehoeken, schaal 0.85, zicht 580, schaduw 1024, trager gezet: [\"verte\"], geheugen 9 MB"
)
c.post(
    "/api3d/logboek/regels",
    json={"regels": [vorm.format(m=500, f=30, t=40, h=0), vorm.format(m=900, f=21, t=310, h=3)]},
)
c.post("/api3d/logboek/regels", json={"regels": ["18:00:01 FOUT: tegel kapot"]})
logboek.regel("sensor", "trainer: kwijt")
jpg = "data:image/jpeg;base64," + base64.b64encode(b"\xff\xd8nep\xff\xd9").decode()
o = c.post("/api3d/controle/opmerking", json={"data": jpg, "meta": {"slug": "testrit", "km": 0.9}}).json()


def pak(**q):
    r = c.post("/api3d/delen", json={"rid": rid, **q})
    assert r.status_code == 200, r.text
    z = zipfile.ZipFile(io.BytesIO(c.get(f"/api3d/delen/{r.json()['run']}.zip").content))
    return r.json()["run"], {n.split("/", 1)[1]: z.read(n) for n in z.namelist() if not n.endswith("/")}


run, z = pak(tekst="Bocht 3 schokte")
lees = z["LEESMIJ.md"].decode()
assert "Bocht 3 schokte" in lees and "12.3 km in 30 minuten" in lees
assert "mediaan 30, laagste 21" in lees and "Haperingen: 3, traagste beeld 310 ms" in lees and "km 0.90 (21)" in lees, (
    lees
)
assert "trainer: kwijt" in lees and "tegel kapot" in lees and f"opmerkingen/{o['id']}.jpg" in lees
assert f"opmerkingen/{o['id']}.jpg" in z and any(n.startswith("logboek-") for n in z)
# zonder vinkje geen cijfers, nergens
alles = b"".join(v for n, v in z.items() if not n.startswith("logboek-2"))
assert "ride.fit" not in z and "rit.json" not in z and b"211" not in alles and b"143" not in alles
assert b"zeergeheim123" not in b"".join(z.values())
# met vinkje wel, en de opmerking blijft erin
run2, z = pak(run=run, cijfers=True)
assert run2 == run and z["ride.fit"] == b"nepfit" and json.loads(z["rit.json"])["avg_power"] == 211
assert f"opmerkingen/{o['id']}.jpg" in z
# vinkje weer uit: de cijfers zijn ook uit de zip
assert "ride.fit" not in pak(run=run)[1]
assert c.post("/api3d/delen", json={"rid": "bestaat-niet"}).status_code == 404
assert c.post("/api3d/delen", json={"rid": rid, "run": "../weg"}).status_code == 400
# metingen van voor de rit tellen niet mee
assert lees_logboek(dict(logboek.inhoud()), time.time() + 3600, time.time() + 7200)["metingen"] == []
print("OK rit delen")
