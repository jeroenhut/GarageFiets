"""Controleronde: map, screenshots, logboek en zip (app3d/controle.py). Draaien: python -m tests.test_controle"""

import base64, sys, tempfile, zipfile
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from fastapi import FastAPI
from fastapi.testclient import TestClient

from app import config
from app3d import controle


def test_controle():
    tmp = Path(tempfile.mkdtemp())
    config.LOCAL_FILE = tmp / "local.json"
    config.save({"library_dir": str(tmp / "lib")})
    api = FastAPI()
    api.include_router(controle.router)
    c = TestClient(api)
    run = c.post("/api3d/controle/start", json={"slug": "Domaso Livo!"}).json()["run"]
    assert run.startswith("domaso-livo-"), run
    jpg = "data:image/jpeg;base64," + base64.b64encode(b"\xff\xd8nep\xff\xd9").decode()
    assert c.post(f"/api3d/controle/{run}/shot", json={"name": "01-vooruit.jpg", "data": jpg}).json()["ok"]
    # geen paden buiten de map
    assert c.post(f"/api3d/controle/{run}/shot", json={"name": "../x.jpg", "data": jpg}).status_code == 400
    assert c.post("/api3d/controle/..%2Fx/shot", json={"name": "a.jpg", "data": jpg}).status_code in (400, 404)
    r = c.post(f"/api3d/controle/{run}/done", json={"log": {"punten": [{"nr": 1}]}, "text": "# Controleronde\n"}).json()
    names = sorted(zipfile.ZipFile(r["zip"]).namelist())
    print("zip", names)
    assert {f"{run}/01-vooruit.jpg", f"{run}/LEESMIJ.md", f"{run}/logboek.json"} <= set(names)
    # onderweg op O: beeld en plek bewaren, toelichten, en mee in de eerstvolgende zip
    o1 = c.post("/api3d/controle/opmerking", json={"data": jpg, "meta": {"slug": "gulpen", "km": 1.25}}).json()
    o2 = c.post("/api3d/controle/opmerking", json={"data": jpg, "meta": {"slug": "gulpen", "km": 2.5}}).json()
    assert o1["aantal"] == 1 and o2["aantal"] == 2 and o1["id"] != o2["id"]
    assert c.get(f"/api3d/controle/opmerkingen/{o1['id']}.jpg").content.startswith(b"\xff\xd8")
    q = {"soort": ["zweeft"], "tekst": "huis hangt in de lucht"}
    assert c.post(f"/api3d/controle/opmerkingen/{o1['id']}", json=q).json()["ok"]
    assert c.delete(f"/api3d/controle/opmerkingen/{o2['id']}").json()["ok"]
    assert c.post("/api3d/controle/opmerkingen/..%2Fx", json=q).status_code in (400, 404, 405)
    assert [x["tekst"] for x in c.get("/api3d/controle/opmerkingen").json()] == ["huis hangt in de lucht"]
    log = {"versie": "1.0", "punten": [{"nr": 1, "km": 0.5, "beeld": {"fps": 60, "ms_p95": 17}}]}
    r = c.post(f"/api3d/controle/{run}/done", json={"log": log, "text": "# Ronde\n"}).json()
    z = zipfile.ZipFile(r["zip"])
    assert f"{run}/opmerkingen/{o1['id']}.jpg" in z.namelist()
    assert "huis hangt in de lucht" in z.read(f"{run}/LEESMIJ.md").decode()
    assert c.get("/api3d/controle/opmerkingen").json() == []
    # nog een keer inpakken (na het oordeel) houdt de opmerkingen vast
    r = c.post(f"/api3d/controle/{run}/done", json={"log": log, "text": "# Ronde 2\n"}).json()
    assert "huis hangt" in zipfile.ZipFile(r["zip"]).read(f"{run}/LEESMIJ.md").decode()
    # een volgende ronde over dezelfde route krijgt de vorige metingen mee, om te vergelijken
    v = c.post("/api3d/controle/start", json={"slug": "Domaso Livo!"}).json()["vorige"]
    assert v == {"versie": "1.0", "punten": [[0.5, 60, 17]]}, v
    # alleen opmerkingen, zonder ronde
    assert c.post("/api3d/controle/opmerkingen/zip").status_code == 409
    c.post("/api3d/controle/opmerking", json={"data": jpg, "meta": {"slug": "gulpen", "km": 3}})
    r = c.post("/api3d/controle/opmerkingen/zip").json()
    assert r["run"].startswith("opmerkingen-") and zipfile.ZipFile(r["zip"]).namelist()
    # oude rondes worden opgeruimd
    for i in range(12):
        (config.library() / "controle" / f"oud-{i:02d}").mkdir()
    controle.cleanup(keep=10)
    assert len([p for p in (config.library() / "controle").iterdir() if p.is_dir() and p.name != "opmerkingen"]) == 10


if __name__ == "__main__":
    test_controle()
    print("OK controle")
