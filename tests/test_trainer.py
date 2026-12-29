"""De trainer via Bluetooth, met een nagebootste KICKR (app/trainer.py): halve berichten, een geweigerde opdracht, een
afgepakte besturing, en vanzelf opnieuw verbinden als de verbinding wegvalt."""

import asyncio
import struct
import sys
import types
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from app import trainer as T


class NepClient:
    """Doet wat bleak doet, met een trainer die op elke opdracht antwoordt."""

    alle: list = []
    weiger: dict = {}  # opdracht -> lijst met uitslagen, daarna gewoon gelukt
    stil = False  # een trainer die nooit antwoordt

    def __init__(self, dev, disconnected_callback=None):
        self.dev, self.weg, self.meld, self.gestuurd = dev, disconnected_callback, {}, []
        self.is_connected = False
        ch = [types.SimpleNamespace(uuid=u) for u in (T.INDOOR_BIKE_DATA, T.CONTROL_POINT, T.HR_MEASUREMENT)]
        self.services = [types.SimpleNamespace(characteristics=ch)]
        NepClient.alle.append(self)

    async def connect(self, timeout=0):
        if self.dev.kapot:
            self.dev.kapot -= 1
            raise OSError("onbereikbaar")
        self.is_connected = True

    async def start_notify(self, uuid, f):
        self.meld[uuid] = f

    async def write_gatt_char(self, uuid, b, response=True):
        self.gestuurd.append(bytes(b))
        rij = NepClient.weiger.get(b[0]) or [1]
        if not NepClient.stil:
            uitslag = rij.pop(0) if len(rij) and b[0] in NepClient.weiger else 1
            asyncio.get_running_loop().call_soon(self.meld[uuid], 0, bytearray([0x80, b[0], uitslag]))

    async def disconnect(self):
        self.valt_weg()

    def valt_weg(self):
        self.is_connected = False
        self.weg(self)


KICKR = types.SimpleNamespace(name="KICKR CORE 1", address="AA", kapot=0)


class NepScanner:
    gezocht = 0

    @staticmethod
    async def discover(timeout=0, return_adv=True):
        return {"AA": (KICKR, types.SimpleNamespace(service_uuids=[T.FTMS_SERVICE, T.HR_SERVICE], rssi=-50))}

    @staticmethod
    async def find_device_by_address(adres, timeout=0):
        NepScanner.gezocht += 1
        return KICKR if NepScanner.gezocht > 1 else None  # de eerste keer nog niet te zien


sys.modules["bleak"] = types.SimpleNamespace(BleakClient=NepClient, BleakScanner=NepScanner)
T.BluetoothSensor.PAUZES = (0.01,)
T.FTMSTrainer.ANTWOORD = 0.05


async def tot(f, s=2.0):
    for _ in range(int(s / 0.01)):
        if f():
            return
        await asyncio.sleep(0.01)
    raise AssertionError("duurde te lang")


async def klaar(t):
    if t._taak:
        await t._taak


# ---- 1. pakketten
P = T.parse_indoor_bike_data
heel = struct.pack("<HHHh", 0x0044, 3600, 180, 250)
assert P(heel) == {"speed_kmh": 36.0, "cadence": 90.0, "power": 250}
assert P(b"") == {} == P(b"\x44") and P(heel[:7]) == {"speed_kmh": 36.0, "cadence": 90.0}, "half: wat er wel in staat"
# alle velden tegelijk: het vermogen staat achter afstand en weerstand
alles = (
    struct.pack("<HHHHH", 0x03FE, 3600, 3500, 180, 178)
    + b"\1\2\3"
    + struct.pack("<hhh", 5, 250, 240)
    + b"\0" * 5
    + b"\x91"
)
assert P(alles) == {"speed_kmh": 36.0, "cadence": 90.0, "power": 250, "heart_rate": 145}


async def proef():
    # ---- 2. verbinden, helling, en niet dubbel sturen
    t = T.FTMSTrainer()
    taak = asyncio.create_task(t.connect())
    await asyncio.sleep(0)
    assert not t.connected and not t.kwijt, "de eerste keer verbinden is niet 'kwijt'"
    assert await taak and t.has_control and t.status == "verbonden met KICKR CORE 1"
    c = t.client
    assert c.gestuurd == [b"\x00", b"\x07"]
    await t.set_grade(0.05)
    await t.set_grade(0.08)  # nog bezig: wacht op de volgende ronde
    await klaar(t)
    assert c.gestuurd[2:] == [T.sim_params_command(0.05)] and t._last_grade[0] == 0.05

    # ---- 3. de besturing is afgepakt: opnieuw vragen en nog eens sturen
    NepClient.weiger = {0x11: [5]}
    t._last_sent = 0
    await t.set_grade(0.08)
    await klaar(t)
    assert c.gestuurd[3:] == [T.sim_params_command(0.08), b"\x00", b"\x07", T.sim_params_command(0.08)]
    assert t._last_grade[0] == 0.08 and "weigert" not in t.status

    # ---- 4. een weigering staat in beeld, telt niet als gestuurd, en gaat weer weg
    NepClient.weiger = {0x05: [3]}
    t._last_sent = 0
    await t.set_target_power(280)
    await klaar(t)
    assert "weigert het doelvermogen" in t.status and t._last_target is None, t.status
    n = len(c.gestuurd)
    for _ in range(20):
        await t.set_target_power(280)
        await asyncio.sleep(0.001)
    assert len(c.gestuurd) == n, "na een weigering niet blijven hameren"
    t._last_sent = t._geweigerd = 0
    await t.set_target_power(280)
    await klaar(t)
    assert t._last_target == 280 and t.status == "verbonden met KICKR CORE 1"

    # ---- 5. een trainer die nooit antwoordt, werkt gewoon
    NepClient.stil, t._last_sent = True, 0
    await t.set_target_power(300)
    await klaar(t)
    assert t._last_target == 300 and "weigert" not in t.status
    NepClient.stil = False

    # ---- 6. Bluetooth valt weg midden in een blok: vermogen op nul, vanzelf terug, en meteen weer het doelvermogen
    t.data.power, KICKR.kapot = 280, 1
    c.valt_weg()
    assert not t.connected and t.data.power == 0 and "opnieuw verbinden" in t.status and t.kwijt == "zoekt"
    await t.set_target_power(300)  # de ritlus gaat gewoon door
    await tot(lambda: t.connected)
    assert t.client is not c and NepScanner.gezocht == 3, "niet te zien, onbereikbaar, gelukt"
    assert not t.kwijt and t.data.updated == 0, "nog niets gehoord na het opnieuw verbinden"
    c.valt_weg()  # een late melding van de oude verbinding telt niet
    assert t.connected
    await t.set_target_power(300)
    await klaar(t)
    assert t.client.gestuurd == [b"\x00", b"\x07", struct.pack("<Bh", 0x05, 300)]

    # ---- 6b. hij valt weg terwijl er een opdracht loopt: die telt niet als gelukt
    NepClient.stil, t._last_sent = True, 0
    await t.set_target_power(320)
    await asyncio.sleep(0)
    t.client.valt_weg()
    await klaar(t)
    assert "opnieuw verbinden" in t.status and t._last_target == 300, (t.status, t._last_target)
    NepClient.stil = False
    await tot(lambda: t.connected)
    assert t._last_target is None

    # ---- 7. einde van de rit: meteen vlak, ook vlak na een andere opdracht
    await t.laat_los()
    assert t.client.gestuurd[-1] == T.sim_params_command(0.0)

    # ---- 8. zelf loskoppelen: niet meer terugkomen
    n = NepScanner.gezocht
    await t.disconnect()
    await asyncio.sleep(0.1)
    assert not t.connected and NepScanner.gezocht == n and t.status == "niet verbonden"

    # ---- 9. mislukt de eerste keer verbinden, dan blijft er niets op de achtergrond proberen
    t, KICKR.kapot = T.FTMSTrainer(), 1
    try:
        await t.connect()
        raise AssertionError("moet mislukken")
    except OSError:
        pass
    assert t._opnieuw is None

    # ---- 9b. valt hij weg tijdens het instellen, dan is hij niet verbonden
    t, NepClient.stil, n = T.FTMSTrainer(), True, len(NepClient.alle)
    taak = asyncio.create_task(t.connect())
    await tot(lambda: len(NepClient.alle) > n and len(NepClient.alle[-1].gestuurd) == 2)
    NepClient.alle[-1].valt_weg()
    try:
        await taak
        raise AssertionError("moet mislukken")
    except ConnectionError:
        pass
    assert not t.connected
    NepClient.stil = False

    # ---- 9c. blijft hij te lang weg, dan houdt het proberen op en zegt het scherm dat
    t = T.FTMSTrainer()
    assert await t.connect()
    t.GEDULD, KICKR.kapot = 0.05, 10**6
    t.client.valt_weg()
    await tot(lambda: t._opnieuw.done())
    assert t.kwijt == "opgegeven" and "verbind opnieuw" in t.status
    KICKR.kapot, t.GEDULD = 0, 60
    t.zoek_opnieuw()  # de knop in beeld
    assert t.kwijt == "zoekt"
    await tot(lambda: t.connected)
    assert not t.kwijt
    taak = t._opnieuw
    t.zoek_opnieuw()  # al verbonden: niets doen
    assert t._opnieuw is taak
    await t.disconnect()

    # ---- 10. de hartslagmeter net zo
    h = T.HeartRateMonitor()
    assert await h.connect()
    h._on_hr(0, bytearray([0]))  # half bericht
    h._on_hr(0, bytearray([0, 144]))
    assert h.value == 144
    h.client.valt_weg()
    assert h.value is None and "opnieuw verbinden" in h.status
    await tot(lambda: h.connected)
    await h.disconnect()


asyncio.run(proef())
print("OK trainer")
