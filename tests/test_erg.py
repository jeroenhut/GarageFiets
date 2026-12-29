"""Doelvermogen loslaten als je stilvalt, en rustig weer opbouwen (app/erg.py). Eerst de regel zelf, daarna de echte ritlus met
een nagebootste KICKR: wat krijgt de trainer te horen? Draaien: python -m tests.test_erg"""

import json, struct, sys, tempfile, threading, time
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from app.erg import Wacht

DT = 0.1


def rijd(w, doel, cadans, watt, sec, leeftijd=0.0):
    """Laat de regel een tijd lopen en geeft alle uitkomsten."""
    return [w.tik(doel, cadans, watt, leeftijd, DT) for _ in range(round(sec / DT))]


# ---- 1. gewoon rijden verandert niets, ook een nieuw blok gaat meteen in
w = Wacht()
assert rijd(w, 280, 90, 200, 7)[-1] == 280 and set(rijd(w, 140, 88, 280, 2)) == {140}
# een korte dip (schakelen, gaan staan) telt niet
assert set(rijd(w, 280, 30, 250, 1.0) + rijd(w, 280, 85, 250, 5)) == {280}

# ---- 2. wegzakken: na anderhalve seconde los, en los blijven zolang je niet draait
uit = rijd(w, 280, 42, 270, 5)
assert uit[5] == 280 and uit[20:] == [None] * 30 and w.los
assert set(rijd(w, 280, 50, 60, 5)) == {None}, "tussen 45 en 55 blijft het zoals het was"
# weer trappen: opbouwen vanaf wat je trapt, nooit een sprong
uit = rijd(w, 280, 80, 90, 10)
op = [x for x in uit if x is not None]
assert 1.0 < uit.count(None) * DT < 2.0 and 85 < op[0] < 110 and op[-1] == 280, uit
assert all(0 <= b - a < 8 for a, b in zip(op, op[1:])), "geleidelijk"
# halverwege de opbouw weer stilvallen
w = Wacht()
rijd(w, 280, 0, 0, 1), rijd(w, 280, 80, 90, 3)
assert rijd(w, 280, 0, 0, 3)[-1] is None

# ---- 3. hervatten na een pauze: stil = los, trappen = meteen goed
w = Wacht()
rijd(w, 280, 90, 280, 3), rijd(w, None, 0, 0, 2)
assert set(rijd(w, 280, 0, 0, 3)) == {None}
w = Wacht()
rijd(w, 280, 90, 280, 3), rijd(w, None, 90, 100, 2)
uit = rijd(w, 280, 90, 100, 7)
assert 100 <= uit[0] < 110 and uit[-1] == 280, "doorgetrapt in de pauze: opbouwen, geen sprong"
w = Wacht()
rijd(w, 280, 90, 280, 3), rijd(w, None, 50, 80, 2)
assert set(rijd(w, 280, 50, 80, 3)) == {None}, "50 rpm is te weinig om mee te beginnen"
# wat je al trapt hoeft niet opgebouwd te worden
assert set(rijd(Wacht(), 180, 90, 182, 3)) == {180}

# ---- 4. geen bericht meer van de trainer: meteen los
w = Wacht()
rijd(w, 280, 90, 280, 3)
assert set(rijd(w, 280, 90, 280, 2, leeftijd=3.5)) == {None}

# ---- 5. een trainer zonder cadans: dan zegt het vermogen of je trapt
w = Wacht()
rijd(w, 280, 90, 280, 3)
assert rijd(w, 280, None, 0, 2)[-1] is None, "geen verse cadans en 0 watt"
w = Wacht()
assert None not in rijd(w, 280, 0, 270, 7) and w.tik(280, 0, 270, 0, DT) == 280
assert rijd(w, 280, 0, 0, 3)[-1] is None and rijd(w, 280, 0, 60, 12)[-1] == 280
print("regel ok")

# ------------------------------------------------------------------ de echte ritlus met een nagebootste KICKR
from app import config

tmp = Path(tempfile.mkdtemp())
config.LOCAL_FILE, config.DATA = tmp / "local.json", tmp / "data"
config.save({"library_dir": str(tmp / "lib")})
import app.server as srv
from app import opname
from app import trainer as T
from fastapi.testclient import TestClient
from tests.test_core import make_route

srv.ensure_shelter = lambda *a, **k: None
rt = make_route()
coords = [[float(lo), float(la), float(e)] for la, lo, e in zip(rt.lat, rt.lon, rt.ele)]


class Kickr(T.FTMSTrainer):
    """De echte code tot aan het versturen; wat er naar de trainer zou gaan, komt in `gestuurd`."""

    def __init__(self):
        super().__init__()
        self.connected = self.has_control = True
        self.gestuurd = []

    async def _opdracht(self, b):
        self.gestuurd.append(b)
        return T.GELUKT

    @property
    def erg(self):
        """Het vermogen dat hij nu vasthoudt, of None als hij een helling volgt."""
        b = self.gestuurd[-1]
        return struct.unpack("<Bh", b)[1] if b[0] == 0x05 else None


K = Kickr()
trap = {"cadans": 90, "watt": 200, "leeft": True}


def pakket(cadans, watt):
    """Een echt FTMS-bericht. Zonder cadans staat dat veld er niet in."""
    if cadans is None:
        return struct.pack("<HHh", 0x0040, 3000, watt)
    return struct.pack("<HHHh", 0x0044, 3000, cadans * 2, watt)


def trappen():
    """Stuurt vier keer per seconde een bericht, zoals een trainer dat doet."""
    while True:
        if trap["leeft"]:
            K._on_bike_data(0, pakket(trap["cadans"], trap["watt"]))
        time.sleep(0.05)


threading.Thread(target=trappen, daemon=True).start()
srv.HUB.trainer = K
srv.HUB.connect_trainer = None  # niemand mag hem hier vervangen
opname.MIN_SAMPLES = 3
c = TestClient(srv.app)
slug = c.post("/api/routes", json={"name": "Ergtest", "coords": coords}).json()["slug"]


def loop(ws, sec, *opdrachten):
    for q in opdrachten:
        ws.send_text(json.dumps(q))
    eind = time.time() + sec
    while time.time() < eind:
        s = json.loads(ws.receive_text())
    return s


with c.websocket_connect(f"/ws/ride/{slug}") as ws:
    s = loop(ws, 7.5, {"cmd": "wind", "value": False}, {"cmd": "start"}, {"cmd": "vast", "value": 280})
    assert K.erg == 280 and s["vast"] == 280 and not s["erg_los"]
    trap["cadans"] = 30
    s = loop(ws, 3.5)
    assert K.erg is None and s["erg_los"] and s["vast"] == 280, (K.gestuurd[-3:], s["vast"])
    assert K.gestuurd[-1][3:5] == b"\0\0", "stilgevallen: vlak, ook op een klim"
    trap.update(cadans=80, watt=100)
    s = loop(ws, 3.2)
    assert K.erg is None or K.erg < 220, "niet in één klap terug naar 280"
    s = loop(ws, 6.5)
    assert K.erg == 280 and not s["erg_los"]
    # Bluetooth valt heel even weg en er komt nog niets binnen: geen enkele keer 280 (15.20.2)
    trap["leeft"] = False
    time.sleep(0.1)
    n, K._weg = len(K.gestuurd), True  # _weg: hier niet zelf opnieuw zoeken
    K._kwijt(K.client)
    loop(ws, 0.2)
    K.connected = K.has_control = True
    K._last_target = K._last_grade = None
    K._last_sent = 0.0
    s = loop(ws, 3)
    assert s["erg_los"] and not [b for b in K.gestuurd[n:] if b[0] == 0x05], K.gestuurd[n:]
    # je trapt door: eerst zeker weten, dan opbouwen
    trap.update(leeft=True, cadans=88, watt=90)
    n = len(K.gestuurd)
    loop(ws, 9)
    erg_ = [struct.unpack("<Bh", b)[1] for b in K.gestuurd[n:] if b[0] == 0x05]
    assert erg_[0] < 150 and erg_[-1] == 280 and erg_ == sorted(erg_), erg_

    # de trainer stuurt geen cadans meer, alleen 0 watt: de oude 88 telt niet als trappen (15.20.2)
    trap.update(cadans=None, watt=0)
    s = loop(ws, 5)
    assert K.erg is None and s["erg_los"] and s["cadence"] == 0, (K.erg, s["cadence"])
    trap.update(cadans=0, watt=0)
    loop(ws, 1)
    # pauze en hervatten bij stilstand
    loop(ws, 1.5, {"cmd": "pause"})
    n = len(K.gestuurd)
    s = loop(ws, 2.5, {"cmd": "start"})
    assert not [b for b in K.gestuurd[n:] if b[0] == 0x05] and s["vast"] == 280

    # pauze, rustig doordraaien op 80 watt, hervatten: opbouwen en geen sprong (15.20.2)
    trap.update(cadans=70, watt=80)
    loop(ws, 9)
    assert K.erg == 280
    loop(ws, 1.5, {"cmd": "pause"})
    n = len(K.gestuurd)
    loop(ws, 9, {"cmd": "start"})
    erg_ = [struct.unpack("<Bh", b)[1] for b in K.gestuurd[n:] if b[0] == 0x05]
    assert erg_[0] < 130 and erg_[-1] == 280 and max(b - a for a, b in zip(erg_, erg_[1:])) < 60, erg_

    # uitzetten staat meteen in het klad: na een klap komt het oude vermogen niet terug
    rid = s["ride_id"]
    trap.update(cadans=90, watt=200)
    loop(ws, 0.5, {"cmd": "vast", "value": 300})
    laatste = lambda: [
        json.loads(r)[1]["vast"]
        for r in (opname.hier() / rid / "klad.jsonl").read_text("utf-8").splitlines()
        if r.startswith('["stand"')
    ][-1]
    assert laatste() == 300
    loop(ws, 0.3, {"cmd": "vast", "value": None})
    assert laatste() is None, "vast vermogen uit wordt niet direct bewaard"
    loop(ws, 0.3, {"cmd": "stop"})
print("OK doelvermogen")
