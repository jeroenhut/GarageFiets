"""Een rit raakt niet kwijt (app/opname.py en Sessie in app/server.py): verbinding weg, app gestopt, NAS weg.
Geen internet nodig. Draaien: python -m tests.test_opname"""

import json, sys, tempfile, time
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from app import config

tmp = Path(tempfile.mkdtemp())
config.LOCAL_FILE = tmp / "local.json"
import app.server as srv
from app import opname
from app.fitfile import Sample
from fastapi.testclient import TestClient
from tests.test_core import make_route

opname.MIN_SAMPLES = 3
lib = tmp / "nas"
wacht_op = lambda f, s=8: next((True for _ in range(int(s * 20)) if f() or time.sleep(0.05)), False)


def punt(i, t0=1_760_000_000):
    return Sample(t0 + i, 52.0 + i * 1e-5, 6.0, 10.0, i * 8.0, 8.0, 200, 85, 140, 0.01)


# ------------------------------------------------------------------ 1. opnemen, los van de server
config.save({"library_dir": str(lib)}, {"wind": {"enabled": False}})
rec = opname.Recorder("proef", "Proefrit")
for i in range(10):
    rec.add(punt(i))
rec.bewaar_stand(lambda: {"d": 80.0, "zones": {"ftp": 250}})
rec.add(punt(10))
klad = rec.dir / "klad.jsonl"
assert klad.exists() and opname.onderbroken() == []  # de rit staat open: afblijven
rec.sluit()
with klad.open("a") as f:
    f.write('["s", 17600000')  # stroom weg halverwege een regel
terug = opname.Recorder.uit_klad(rec.id)
assert len(terug.samples) == 11 and terug.samples[-1] == punt(10) and terug.stand["d"] == 80.0
assert opname.Recorder.uit_klad(rec.id) is None  # niet twee keer tegelijk open
assert terug.pauses == [[punt(10).t, punt(10).t]]  # sinds het laatste punt staat hij stil
terug.resume(punt(10).t + 300)
terug.add(punt(311))
terug.sluit()
nog = opname.Recorder.uit_klad(rec.id)
assert len(nog.samples) == 12, "na een halve regel begint een nieuwe"

# ------------------------------------------------------------------ 2. NAS weg bij het opslaan
nas = config.library


def weg():
    raise config.GeenBibliotheek("NAS staat uit")


config.library = weg
opname.threading.Event.wait, echt = (lambda self, s=None: echt(self, 0.3)), opname.threading.Event.wait
uit = nog.save()
opname.threading.Event.wait = echt
assert uit["nog_hier"] and (opname.hier() / rec.id / "ride.fit").stat().st_size > 100
srv.add_shot(rec.id, srv.Shot(data="data:image/jpeg;base64,QUJD", label="finish"))
opname.ruim_op()  # nog steeds weg: niets kwijt
assert (opname.hier() / rec.id / "summary.json").exists()
config.library = nas
binnen = []
opname.na_opslaan = binnen.append
opname.ruim_op()
assert (lib / "rides" / rec.id / "ride.fit").exists() and (lib / "rides" / rec.id / "shots" / "01_finish.jpg").exists()
assert not (opname.hier() / rec.id).exists() and [d.name for d in binnen] == [rec.id]
opname.ruim_op()
assert len(binnen) == 1, "maar één keer uploaden"
print("1-2 klad en NAS ok")

# ------------------------------------------------------------------ 3. verbinding weg en verder rijden
rt = make_route()
coords = [[float(lo), float(la), float(e)] for la, lo, e in zip(rt.lat, rt.lon, rt.ele)]


def lees(ws, n=1, tot=None):
    for _ in range(n):
        s = json.loads(ws.receive_text())
        if tot and tot(s):
            break
    return s


zeg = lambda ws, cmd, **k: ws.send_text(json.dumps({"cmd": cmd, **k}))
with TestClient(srv.app) as c:
    slug = c.post("/api/routes", json={"name": "Rondje", "coords": coords}).json()["slug"]
    ander = c.post("/api/routes", json={"name": "Ander rondje", "coords": coords}).json()["slug"]
    c.post("/api/trainer/connect?sim=true")
    with c.websocket_connect(f"/ws/ride/{slug}") as ws:
        s = lees(ws)
        assert s["verder"] == {"d": 0, "herstart": False}
        zeg(ws, "start")
        s = lees(ws, 45)
        assert s["running"] and s["d"] > 3 and "verder" not in s
    rid, d1, n1 = s["ride_id"], s["d"], s["recording"]
    ses = srv.SESSIES[rid]
    assert wacht_op(lambda: ses.ws is None)
    time.sleep(1.5)
    assert srv.SESSIES[rid] is ses and not (lib / "rides" / rid).exists(), "de rit wacht op je"
    with c.websocket_connect(f"/ws/ride/{slug}?rit={rid}") as ws:
        s = lees(ws)
        assert s["ride_id"] == rid and abs(s["verder"]["d"] - d1) < 15 and not s["running"], (s["verder"], d1)
        zeg(ws, "workout", ref=None, begin=True)
        zeg(ws, "start")
        s = lees(ws, 40)
        assert s["d"] > d1 and s["recording"] > n1
    # pagina herladen: zonder nummer, zelfde route
    assert wacht_op(lambda: ses.ws is None)
    with c.websocket_connect(f"/ws/ride/{slug}") as ws:
        s = lees(ws)
        assert s["ride_id"] == rid and s["verder"]["d"] > d1
        zeg(ws, "weg")  # terug naar het menu: meteen opslaan
        assert wacht_op(lambda: (lib / "rides" / rid / "summary.json").exists())
    som = json.loads((lib / "rides" / rid / "summary.json").read_text("utf-8"))
    assert som["distance"] >= d1 - 15 and rid not in srv.SESSIES
    print("3 verbinding ok:", round(som["distance"]), "m")

    # ---------------------------------------------------------------- 4. het programma stopt halverwege
    with c.websocket_connect(f"/ws/ride/{slug}") as ws:
        s = lees(ws)
        assert s["ride_id"] != rid and s["d"] == 0
        zeg(ws, "start")
        s = lees(ws, 65)
        rid2, d2 = s["ride_id"], s["d"]
        c.portal.call(lambda: [t.cancel() for t in srv._taken])  # wat er bij afsluiten met de rit gebeurt
        assert wacht_op(lambda: rid2 not in srv.SESSIES)
    assert not (lib / "rides" / rid2).exists() and opname.onderbroken() == [rid2]
    opname.ruim_op()
    assert opname.onderbroken() == [rid2], "een verse rit blijft staan om verder te rijden"
    with c.websocket_connect(f"/ws/ride/{slug}?rit={rid2}") as ws:
        s = lees(ws)
        assert s["ride_id"] == rid2 and s["verder"]["herstart"] and not s["running"]
        assert s["verder"]["d"] > 0 and s["elapsed"] > 0 and s["kj"] >= 0 and s["d"] <= d2 + 1, (s["verder"], d2)
        zeg(ws, "start")
        assert lees(ws, 30)["d"] > s["d"]
    assert wacht_op(lambda: srv.SESSIES[rid2].ws is None)
    print("4 herstart ok")

    # ---------------------------------------------------------------- 5. een andere route kiezen: de oude is klaar
    with c.websocket_connect(f"/ws/ride/{ander}") as ws:
        assert lees(ws)["ride_id"] != rid2
        assert wacht_op(lambda: (lib / "rides" / rid2 / "summary.json").exists())
        # 6. de computer sliep: geen sprong vooruit
        zeg(ws, "start")
        d3 = lees(ws, 25)["d"]
        srv.GAT, oud_gat = 0.0, srv.GAT  # elke tik telt als gat: hooguit 0,1 s per keer
        s = lees(ws, 10)
        srv.GAT = oud_gat
        assert s["d"] - d3 < 12
        # 7. opslaan en opnieuw beginnen
        zeg(ws, "opnieuw")
        assert wacht_op(lambda: s["ride_id"] not in srv.SESSIES)
    # 8. te lang weg: opslaan
    with c.websocket_connect(f"/ws/ride/{ander}") as ws:
        s = lees(ws)
        assert s["d"] == 0
        zeg(ws, "start")
        rid4 = lees(ws, 50)["ride_id"]
    opname.WACHT = 0.5
    assert wacht_op(lambda: (lib / "rides" / rid4 / "summary.json").exists())
    # een verbinding op het moment dat de rit net wordt afgesloten hoort bij een nieuwe rit
    echt_opslaan = opname.Recorder.save
    opname.Recorder.save = lambda self, *q: (time.sleep(1.0), echt_opslaan(self, *q))[1]
    with c.websocket_connect(f"/ws/ride/{ander}") as ws:
        zeg(ws, "start")
        rid5 = lees(ws, 50)["ride_id"]
    assert wacht_op(lambda: rid5 in srv.SESSIES and srv.SESSIES[rid5].stop)
    with c.websocket_connect(f"/ws/ride/{ander}?rit={rid5}") as ws:
        assert lees(ws)["ride_id"] != rid5
    opname.Recorder.save = echt_opslaan
    assert wacht_op(lambda: (lib / "rides" / rid5 / "summary.json").exists())
    # 9. startscherm open en weer dicht: niets bewaren
    with c.websocket_connect(f"/ws/ride/{ander}") as ws:
        lees(ws)
    assert wacht_op(lambda: not srv.SESSIES)
    assert wacht_op(lambda: not list(opname.hier().glob("*"))), list(opname.hier().glob("*"))
    ids = [r["id"] for r in c.get("/api/rides").json()]
    assert len(ids) == len(set(ids)) and {rid, rid2, rid4} <= set(ids)
print("ALLES OK")
