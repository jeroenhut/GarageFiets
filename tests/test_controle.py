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
    # oude rondes worden opgeruimd
    for i in range(12):
        (config.library() / "controle" / f"oud-{i:02d}").mkdir()
    controle.cleanup(keep=10)
    assert len([p for p in (config.library() / "controle").iterdir() if p.is_dir()]) == 10


if __name__ == "__main__":
    test_controle()
    print("OK controle")
