"""Smart trainer via Bluetooth FTMS (Wahoo KICKR CORE en andere FTMS-trainers).

- Leest vermogen, cadans en snelheid (Indoor Bike Data, 0x2AD2).
- Stuurt de helling in simulatiemodus (Fitness Machine Control Point, 0x2AD9, opcode 0x11).

Zonder trainer kun je de SimTrainer gebruiken: vermogen met de pijltjestoetsen.
"""

from __future__ import annotations

import struct
import time
from dataclasses import dataclass, field

FTMS_SERVICE = "00001826-0000-1000-8000-00805f9b34fb"
INDOOR_BIKE_DATA = "00002ad2-0000-1000-8000-00805f9b34fb"
CONTROL_POINT = "00002ad9-0000-1000-8000-00805f9b34fb"
CPS_MEASUREMENT = "00002a63-0000-1000-8000-00805f9b34fb"  # Cycling Power, als FTMS ontbreekt


@dataclass
class TrainerData:
    power: float = 0.0
    cadence: float = 0.0
    speed_kmh: float = 0.0
    heart_rate: int | None = None
    updated: float = field(default_factory=time.time)


def parse_indoor_bike_data(b: bytes) -> dict:
    """Ontleed een FTMS Indoor Bike Data-pakket (Bluetooth SIG, FTMS 4.9)."""
    flags = struct.unpack_from("<H", b, 0)[0]
    i = 2
    out = {}
    if not flags & 0x0001:  # 'More Data' = 0 -> momentane snelheid aanwezig
        out["speed_kmh"] = struct.unpack_from("<H", b, i)[0] / 100
        i += 2
    if flags & 0x0002:
        i += 2  # gemiddelde snelheid
    if flags & 0x0004:
        out["cadence"] = struct.unpack_from("<H", b, i)[0] / 2
        i += 2
    if flags & 0x0008:
        i += 2  # gemiddelde cadans
    if flags & 0x0010:
        i += 3  # totale afstand
    if flags & 0x0020:
        i += 2  # weerstandsniveau
    if flags & 0x0040:
        out["power"] = struct.unpack_from("<h", b, i)[0]
        i += 2
    if flags & 0x0080:
        i += 2  # gemiddeld vermogen
    if flags & 0x0100:
        i += 5  # energie
    if flags & 0x0200:
        out["heart_rate"] = b[i]
        i += 1
    return out


def sim_params_command(grade: float, crr: float = 0.004, cw: float = 0.39, wind: float = 0.0) -> bytes:
    """Opcode 0x11: Set Indoor Bike Simulation Parameters. grade als fractie (0.05 = 5%).
    cw = luchtdichtheid x CdA (kg/m), dus rond 0,39 voor een racefietser met zijn handen op de remgrepen."""
    g = int(round(max(-0.2, min(0.2, grade)) * 10000))  # eenheid 0,01 %
    return struct.pack("<BhhBB", 0x11, int(wind * 1000), g, int(round(crr * 10000)), int(round(cw * 100)))


class SimTrainer:
    """Nep-trainer om zonder fiets te testen."""

    name = "Simulator"

    def __init__(self):
        self._data = TrainerData(power=150, cadence=85)
        self.connected = True
        self.grade = 0.0
        self.status = "simulator"
        self.target = None
        self._free_power = 150

    async def set_target_power(self, watts):
        """ERG-modus: de simulator trapt precies het doelvermogen (None = terug naar vrij)."""
        if watts is None and self.target is not None:
            self._data.power = self._free_power
        elif watts is not None:
            if self.target is None:
                self._free_power = self._data.power
            self._data.power = int(watts)
        self.target = watts

    @property
    def data(self):
        self._data.updated = time.time()  # simulator is nooit 'verouderd'
        return self._data

    async def connect(self):
        return True

    async def set_grade(self, grade: float, wind: float = 0.0, crr: float = 0.004, cw: float = 0.39):
        self.grade = grade

    def adjust_power(self, delta: float):
        d = self.data
        d.power = max(0, min(1200, d.power + delta))
        d.cadence = 0 if d.power == 0 else 85

    async def disconnect(self):
        pass


class FTMSTrainer:
    """Een slimme trainer via Bluetooth, met het open FTMS-protocol. Leest vermogen, cadans en snelheid, en stuurt een
    helling (SIM) of een doelvermogen (ERG)."""

    def __init__(self, name_hint: str = "KICKR"):
        self.name_hint = name_hint.lower()
        self.name = ""
        self.client = None
        self.data = TrainerData()
        self.connected = False
        self.has_control = False
        self._last_grade = None
        self._last_sent = 0.0
        self._last_target = None
        self.status = "niet verbonden"

    async def scan(self, timeout=8.0):
        """Zoekt trainers in de buurt, het sterkste signaal eerst."""
        from bleak import BleakScanner

        found = await BleakScanner.discover(timeout=timeout, return_adv=True)
        res = []
        for dev, adv in found.values():
            uuids = [u.lower() for u in (adv.service_uuids or [])]
            if FTMS_SERVICE in uuids or (dev.name and self.name_hint in dev.name.lower()):
                res.append((dev, adv.rssi))
        res.sort(key=lambda x: -x[1])
        return [d for d, _ in res]

    async def connect(self):
        """Zoekt en verbindt, en vraagt daarna de besturing aan. Zonder die aanvraag negeert een trainer elke helling.
        `status` is meteen de tekst voor het scherm."""
        from bleak import BleakClient

        self.status = "zoeken…"
        devs = await self.scan()
        if not devs:
            self.status = "geen trainer gevonden (trainer wakker? Wahoo-app gesloten?)"
            return False
        dev = devs[0]
        self.name = dev.name or dev.address
        self.status = f"verbinden met {self.name}…"
        self.client = BleakClient(dev, disconnected_callback=self._on_disconnect)
        await self.client.connect(timeout=20)
        chars = {c.uuid.lower() for s in self.client.services for c in s.characteristics}
        if INDOOR_BIKE_DATA in chars:
            await self.client.start_notify(INDOOR_BIKE_DATA, self._on_bike_data)
        elif CPS_MEASUREMENT in chars:
            await self.client.start_notify(CPS_MEASUREMENT, self._on_cps)
        if CONTROL_POINT in chars:
            await self.client.start_notify(CONTROL_POINT, lambda *_: None)  # indicaties (antwoorden)
            await self.client.write_gatt_char(CONTROL_POINT, b"\x00", response=True)  # request control
            await self.client.write_gatt_char(CONTROL_POINT, b"\x07", response=True)  # start/resume
            self.has_control = True
        self.connected = True
        self.status = f"verbonden met {self.name}" + (
            "" if self.has_control else " (alleen lezen, geen FTMS-besturing: firmware bijwerken)"
        )
        return True

    def _on_disconnect(self, _):
        self.connected = False
        self.has_control = False
        self.status = "verbinding verbroken"

    def _on_bike_data(self, _h, data: bytearray):
        d = parse_indoor_bike_data(bytes(data))
        for k, v in d.items():
            setattr(self.data, k, v)
        self.data.updated = time.time()

    def _on_cps(self, _h, data: bytearray):
        self.data.power = struct.unpack_from("<h", bytes(data), 2)[0]
        self.data.updated = time.time()

    async def set_grade(self, grade: float, wind: float = 0.0, crr: float = 0.004, cw: float = 0.39):
        """Stuurt de helling (fractie), hooguit één keer per seconde. Is er niets veranderd, dan herhalen we elke 5
        seconden, voor als een bericht verloren ging."""
        if not (self.connected and self.has_control):
            return
        now = time.time()
        key = (round(grade, 3), round(wind, 1), round(crr, 4), round(cw, 2))
        if self._last_grade == key and now - self._last_sent < 5:
            return
        if now - self._last_sent < 1.0:
            return
        try:
            await self.client.write_gatt_char(
                CONTROL_POINT, sim_params_command(grade, crr=crr, cw=cw, wind=wind), response=True
            )
            self._last_grade, self._last_sent = key, now
        except Exception as e:  # trainer kan tijdelijk weigeren
            self.status = f"helling sturen mislukt: {e}"

    async def set_target_power(self, watts):
        """ERG-modus (FTMS opcode 0x05). None = terug naar simulatie (helling)."""
        if not (self.connected and self.has_control):
            return
        now = time.time()
        if watts is None:
            if self._last_target is not None:
                self._last_target = None
                self._last_grade = None  # volgende set_grade forceert simulatiemodus
                self._last_sent = 0.0
            return
        w = int(round(watts))
        if self._last_target == w and now - self._last_sent < 5:
            return
        if now - self._last_sent < 0.8 and self._last_target is not None and abs(w - self._last_target) < 15:
            return
        try:
            await self.client.write_gatt_char(CONTROL_POINT, struct.pack("<Bh", 0x05, w), response=True)
            self._last_target, self._last_sent = w, now
        except Exception as e:
            self.status = f"doelvermogen sturen mislukt: {e}"

    async def disconnect(self):
        if self.client:
            try:
                await self.client.disconnect()
            except Exception:
                pass
        self.connected = False


# ------------------------------------------------------------------ hartslagmeter

HR_SERVICE = "0000180d-0000-1000-8000-00805f9b34fb"
HR_MEASUREMENT = "00002a37-0000-1000-8000-00805f9b34fb"


def parse_hr(b: bytes) -> int:
    flags = b[0]
    return struct.unpack_from("<H", b, 1)[0] if flags & 0x01 else b[1]


class HeartRateMonitor:
    """Bluetooth-hartslagmeter (borstband of horloge dat hartslag uitzendt)."""

    def __init__(self, name_hint: str = ""):
        self.name_hint = name_hint.lower()
        self.name = ""
        self.client = None
        self.bpm: int | None = None
        self.updated = 0.0
        self.connected = False
        self.status = "niet verbonden"

    @property
    def value(self) -> int | None:
        return self.bpm if self.connected and time.time() - self.updated < 5 else None

    async def connect(self):
        """Zoekt en verbindt een hartslagmeter. Met een naam bij Instellingen alleen die, anders het sterkste
        signaal."""
        from bleak import BleakClient, BleakScanner

        self.status = "zoeken…"
        found = await BleakScanner.discover(timeout=8.0, return_adv=True)
        cands = []
        for dev, adv in found.values():
            uuids = [u.lower() for u in (adv.service_uuids or [])]
            if HR_SERVICE in uuids and (not self.name_hint or (dev.name or "").lower().find(self.name_hint) >= 0):
                cands.append((dev, adv.rssi))
        if not cands:
            self.status = "geen hartslagmeter gevonden (band nat maken en omdoen; horloge: 'hartslag uitzenden' aan)"
            return False
        dev = max(cands, key=lambda c: c[1])[0]
        self.name = dev.name or dev.address
        self.client = BleakClient(dev, disconnected_callback=lambda _: self._lost())
        await self.client.connect(timeout=20)
        await self.client.start_notify(HR_MEASUREMENT, self._on_hr)
        self.connected = True
        self.status = f"verbonden met {self.name}"
        return True

    def _lost(self):
        self.connected = False
        self.status = "hartslagmeter kwijt"

    def _on_hr(self, _h, data: bytearray):
        self.bpm = parse_hr(bytes(data))
        self.updated = time.time()

    async def disconnect(self):
        if self.client:
            try:
                await self.client.disconnect()
            except Exception:
                pass
        self.connected = False
