"""Smart trainer via Bluetooth FTMS (Wahoo KICKR CORE en andere FTMS-trainers).

- Leest vermogen, cadans en snelheid (Indoor Bike Data, 0x2AD2).
- Stuurt de helling in simulatiemodus (Fitness Machine Control Point, 0x2AD9, opcode 0x11), en leest of de trainer die aanneemt.
- Verbindt vanzelf opnieuw als Bluetooth wegvalt (15.18). Het idee van antwoorden nalopen en herstellen komt uit Incyclist
  Devices (MIT, https://github.com/incyclist/devices); de code is van onszelf.

Zonder trainer kun je de SimTrainer gebruiken: vermogen met de pijltjestoetsen.
"""

from __future__ import annotations

import asyncio
import struct
import time
from dataclasses import dataclass, field

FTMS_SERVICE = "00001826-0000-1000-8000-00805f9b34fb"
INDOOR_BIKE_DATA = "00002ad2-0000-1000-8000-00805f9b34fb"
CONTROL_POINT = "00002ad9-0000-1000-8000-00805f9b34fb"
CPS_MEASUREMENT = "00002a63-0000-1000-8000-00805f9b34fb"  # Cycling Power, als FTMS ontbreekt


VERS, VERS_CADANS = 3.0, 2.0  # s dat een meting geldig blijft


@dataclass
class TrainerData:
    power: float = 0.0
    cadence: float = 0.0
    speed_kmh: float = 0.0
    heart_rate: int | None = None
    updated: float = field(default_factory=time.time)  # laatste bericht, wat er ook in stond
    # Per veld wanneer het echt binnenkwam (15.20.2). Een bericht hoeft niet alle velden te hebben; zonder dit bleef een oude
    # cadans gelden zolang er maar iets binnenkwam.
    power_op: float = 0.0
    cadence_op: float = 0.0

    def vers(self, nu: float) -> tuple[float, float | None]:
        """Vermogen en cadans die nu nog kloppen. Geen vers vermogen telt als 0, geen verse cadans is None."""
        return (
            float(self.power) if nu - self.power_op <= VERS else 0.0,
            float(self.cadence) if nu - self.cadence_op <= VERS_CADANS else None,
        )

    def leeg(self):
        """De verbinding is weg: wat er stond geldt niet meer, ook niet na opnieuw verbinden."""
        self.power = self.cadence = 0.0
        self.heart_rate = None
        self.updated = self.power_op = self.cadence_op = 0.0


def parse_indoor_bike_data(b: bytes) -> dict:
    """Ontleed een FTMS Indoor Bike Data-pakket (Bluetooth SIG, FTMS 4.9).

    De eerste twee bytes zeggen welke velden erin zitten, in een vaste volgorde. Is een pakket te kort, dan tellen de velden
    die er wel helemaal in staan; tot en met 15.17 gaf dat een fout."""
    out: dict = {}
    if len(b) < 2:
        return out
    flags, i = struct.unpack_from("<H", b, 0)[0], 2
    # (staat het veld erin, lengte, naam, soort getal, deler); zonder naam slaan we het over
    velden = (
        (not flags & 0x0001, 2, "speed_kmh", "<H", 100),  # 'More Data' = 0: snelheid nu
        (flags & 0x0002, 2, None, "", 1),  # gemiddelde snelheid
        (flags & 0x0004, 2, "cadence", "<H", 2),
        (flags & 0x0008, 2, None, "", 1),  # gemiddelde cadans
        (flags & 0x0010, 3, None, "", 1),  # totale afstand
        (flags & 0x0020, 2, None, "", 1),  # weerstandsniveau
        (flags & 0x0040, 2, "power", "<h", 1),
        (flags & 0x0080, 2, None, "", 1),  # gemiddeld vermogen
        (flags & 0x0100, 5, None, "", 1),  # energie
        (flags & 0x0200, 1, "heart_rate", "<B", 1),
    )
    for er, lang, naam, vorm, deler in velden:
        if not er:
            continue
        if i + lang > len(b):
            break
        if naam:
            v = struct.unpack_from(vorm, b, i)[0]
            out[naam] = v / deler if deler > 1 else v
        i += lang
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
        self._data.updated = self._data.power_op = self._data.cadence_op = time.time()  # nooit 'verouderd'
        return self._data

    async def connect(self):
        return True

    async def set_grade(self, grade: float, wind: float = 0.0, crr: float = 0.004, cw: float = 0.39):
        self.grade = grade

    async def laat_los(self):
        await self.set_target_power(None)
        self.grade = 0.0

    def adjust_power(self, delta: float):
        d = self.data
        d.power = max(0, min(1200, d.power + delta))
        d.cadence = 0 if d.power == 0 else 85

    async def disconnect(self):
        pass


class BluetoothSensor:
    """Wat een trainer en een hartslagmeter gemeen hebben: verbinden, en vanzelf opnieuw verbinden als Bluetooth wegvalt
    (15.18). Tot en met 15.17 moest je daarvoor midden in de rit van de fiets.

    Een kind-klasse vult `_open(dev)` in: verbinden met een gevonden apparaat en de meldingen aanzetten."""

    WAT = "sensor"
    PAUZES = (0.5, 1, 2, 4, 8)  # s tussen de pogingen; de laatste blijft gelden
    GEDULD = 15 * 60  # s: daarna staat hij waarschijnlijk uit

    def __init__(self, name_hint: str = ""):
        self.name_hint = name_hint.lower()
        self.name = ""
        self.client = None
        self.connected = False
        self.status = "niet verbonden"
        self._apparaat = None
        self._weg = False  # zelf losgekoppeld: niet opnieuw proberen
        self.kwijt = ""  # "zoekt": weggevallen, de app verbindt opnieuw. "opgegeven": dat lukte een kwartier lang niet
        self._opnieuw: asyncio.Task | None = None

    async def _open(self, dev):
        raise NotImplementedError

    async def _maak_client(self, dev):
        """Verbindt met het apparaat en onthoudt het, zodat we het later terug kunnen vinden."""
        from bleak import BleakClient

        self._apparaat, self._weg = dev, False
        self.name = dev.name or dev.address
        self.client = BleakClient(dev, disconnected_callback=self._kwijt)
        await self.client.connect(timeout=20)

    def _verbonden(self):
        """Aan het eind van `_open`. Viel de verbinding tijdens het instellen alweer weg, dan is dat een mislukte poging."""
        if not self.client.is_connected:
            raise ConnectionError("de verbinding viel meteen weer weg")
        self.connected, self.kwijt = True, ""

    def _kwijt(self, client):
        """Bleak meldt dat de verbinding weg is. Een melding van een oude verbinding telt niet."""
        if client is not self.client:
            return
        was, self.connected = self.connected, False
        if self._weg or not was:  # zelf losgekoppeld, of tijdens het verbinden al mislukt (dat meldt _open zelf)
            return
        self.kwijt = "zoekt"
        self.zoek_opnieuw()

    def zoek_opnieuw(self):
        """Begint met opnieuw verbinden: vanzelf na het wegvallen, of met de knop in beeld als dat een kwartier lang niet
        lukte. Loopt het al, dan gebeurt er niets."""
        if not self.kwijt or (self._opnieuw and not self._opnieuw.done()):
            return
        self.status, self.kwijt = f"{self.WAT} kwijt, opnieuw verbinden…", "zoekt"
        self._opnieuw = asyncio.get_running_loop().create_task(self._herverbind())

    async def _zoek_terug(self):
        """Hetzelfde apparaat opnieuw in de lucht zoeken. Windows verbindt niet altijd met een oude vondst."""
        from bleak import BleakScanner

        return await BleakScanner.find_device_by_address(self._apparaat.address, timeout=6.0)

    async def _herverbind(self):
        """Blijft proberen tot het lukt, tot je zelf loskoppelt, of tot het apparaat een kwartier weg is."""
        begin, n = time.monotonic(), 0
        while not self._weg and time.monotonic() - begin < self.GEDULD:
            await asyncio.sleep(self.PAUZES[min(n, len(self.PAUZES) - 1)])
            n += 1
            try:
                dev = await self._zoek_terug()
                if dev is not None and not self._weg:
                    await self._open(dev)
                    if self.connected:
                        return
            except Exception as e:  # half gelukt: opruimen en nog eens
                print(f"{self.WAT} opnieuw verbinden, poging {n}: {e}")
                await self._sluit()
            self.status = f"{self.WAT} kwijt, opnieuw verbinden…"
        if not self._weg:
            self.status, self.kwijt = f"{self.WAT} kwijt. Zet hem aan en verbind opnieuw", "opgegeven"

    async def _sluit(self):
        """De verbinding dicht zonder op een antwoord te rekenen."""
        client, self.client, self.connected = self.client, None, False
        if client:
            try:
                await client.disconnect()
            except Exception:
                pass

    async def disconnect(self):
        """Zelf loskoppelen: dan ook niet meer vanzelf terugkomen."""
        self._weg, self.status, self.kwijt = True, "niet verbonden", ""
        if self._opnieuw and not self._opnieuw.done():
            self._opnieuw.cancel()
        await self._sluit()


# antwoorden van de trainer op een opdracht (FTMS 4.16.2.22)
GELUKT, GEEN_BESTURING = 0x01, 0x05
WEIGERING = {0x02: "kent deze opdracht niet", 0x03: "vindt de waarde ongeldig", 0x04: "kon het niet uitvoeren"}


class FTMSTrainer(BluetoothSensor):
    """Een slimme trainer via Bluetooth, met het open FTMS-protocol. Leest vermogen, cadans en snelheid, en stuurt een
    helling (SIM) of een doelvermogen (ERG).

    Opdrachten gaan op de achtergrond (`_stuur`), een tegelijk. De ritlus van de server wacht er dus nooit op."""

    WAT = "trainer"
    ANTWOORD = 1.5  # s wachten op het antwoord; sommige trainers antwoorden nooit

    def __init__(self, name_hint: str = "KICKR"):
        super().__init__(name_hint)
        self.data = TrainerData()
        self.has_control = False
        self._last_grade = None
        self._last_sent = 0.0
        self._last_target = None
        self._taak: asyncio.Task | None = None
        self._wacht: tuple[int, asyncio.Future] | None = None
        self._geweigerd = 0.0  # toen weigerde de trainer iets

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
        """Zoekt en verbindt met de trainer in de buurt. `status` is meteen de tekst voor het scherm."""
        self.status = "zoeken…"
        devs = await self.scan()
        if not devs:
            self.status = "geen trainer gevonden (trainer wakker? Wahoo-app gesloten?)"
            return False
        self.status = f"verbinden met {devs[0].name or devs[0].address}…"
        await self._open(devs[0])
        return True

    async def _open(self, dev):
        """Verbindt, zet de meldingen aan en vraagt de besturing. Zonder die aanvraag negeert een trainer elke helling."""
        await self._maak_client(dev)
        chars = {c.uuid.lower() for s in self.client.services for c in s.characteristics}
        if INDOOR_BIKE_DATA in chars:
            await self.client.start_notify(INDOOR_BIKE_DATA, self._on_bike_data)
        elif CPS_MEASUREMENT in chars:
            await self.client.start_notify(CPS_MEASUREMENT, self._on_cps)
        self.has_control = False
        if CONTROL_POINT in chars:
            await self.client.start_notify(CONTROL_POINT, self._on_antwoord)
            self.has_control = await self._vraag_besturing()
        # na opnieuw verbinden weet de trainer niets meer: de eerstvolgende helling of het doelvermogen gaat meteen mee
        self._last_grade = self._last_target = None
        self._last_sent = self._geweigerd = 0.0
        self._verbonden()
        self._status_goed()

    def _status_goed(self):
        self.status = f"verbonden met {self.name}" + (
            "" if self.has_control else " (alleen lezen, geen FTMS-besturing: firmware bijwerken)"
        )

    async def _vraag_besturing(self) -> bool:
        """Opcode 0x00 (besturing) en 0x07 (start). Geen antwoord telt als goed: dat doen niet alle trainers."""
        if await self._opdracht(b"\x00") not in (None, GELUKT):
            return False
        await self._opdracht(b"\x07")
        return True

    async def _opdracht(self, b: bytes) -> int | None:
        """Schrijft een opdracht en wacht op het antwoord. Geeft de uitslag (1 = gelukt), of None als er niets terugkomt."""
        klaar = asyncio.get_running_loop().create_future()
        self._wacht = wacht = (b[0], klaar)
        try:
            await self.client.write_gatt_char(CONTROL_POINT, b, response=True)
            return await asyncio.wait_for(klaar, self.ANTWOORD)
        except asyncio.TimeoutError:
            return None
        finally:
            if not klaar.cancel() and not klaar.cancelled():
                klaar.exception()  # gezien; anders klaagt Python dat niemand ernaar keek
            if self._wacht is wacht:
                self._wacht = None

    def _on_antwoord(self, _h, data: bytearray):
        """0x80, de opdracht waar het over gaat, de uitslag."""
        if len(data) >= 3 and data[0] == 0x80 and self._wacht:
            code, klaar = self._wacht
            if data[1] == code and not klaar.done():
                klaar.set_result(data[2])

    async def _stuur(self, b: bytes, wat: str, gelukt):
        """Stuurt een helling of doelvermogen. Is de besturing afgepakt (Wahoo-app, of de trainer sliep), dan vragen we die
        opnieuw en sturen we nog een keer. `gelukt()` onthoudt pas wat er gestuurd is als de trainer het heeft aangenomen."""
        try:
            uitslag = await self._opdracht(b)
            if uitslag == GEEN_BESTURING and await self._vraag_besturing():
                uitslag = await self._opdracht(b)
            if uitslag in (None, GELUKT):
                gelukt()
                self._status_goed()
            else:
                self._geweigerd = time.time()
                reden = WEIGERING.get(uitslag, "geeft de besturing niet vrij. Staat er nog een andere fietsapp open?")
                self.status = f"trainer weigert {wat}: hij {reden}"
        except Exception as e:  # tijdelijk weg: de volgende ronde probeert het weer
            if self.connected:
                self.status = f"{wat} sturen mislukt: {e}"

    def _op_de_achtergrond(self, *a):
        self._last_sent = time.time()
        self._taak = asyncio.get_running_loop().create_task(self._stuur(*a))

    def _bezig(self) -> bool:
        return self._taak is not None and not self._taak.done()

    def _kwijt(self, client):
        super()._kwijt(client)
        if client is self.client and self._wacht and not self._wacht[1].done():
            # er liep nog een opdracht: die is niet aangekomen, en 'geen antwoord' zou als gelukt tellen
            self._wacht[1].set_exception(ConnectionError("de verbinding viel weg"))
        if not self.connected:
            self.has_control = False
            self.data.leeg()

    def _on_bike_data(self, _h, data: bytearray):
        nu = time.time()
        for k, v in parse_indoor_bike_data(bytes(data)).items():
            setattr(self.data, k, v)
            if k in ("power", "cadence"):
                setattr(self.data, k + "_op", nu)
        self.data.updated = nu

    def _on_cps(self, _h, data: bytearray):
        if len(data) >= 4:
            self.data.power = struct.unpack_from("<h", bytes(data), 2)[0]
            self.data.updated = self.data.power_op = time.time()

    async def set_grade(self, grade: float, wind: float = 0.0, crr: float = 0.004, cw: float = 0.39):
        """Stuurt de helling (fractie), hooguit één keer per seconde. Is er niets veranderd, dan herhalen we elke 5
        seconden, voor als een bericht verloren ging."""
        if not (self.connected and self.has_control) or self._bezig():
            return
        now = time.time()
        key = (round(grade, 3), round(wind, 1), round(crr, 4), round(cw, 2))
        if self._last_grade == key and now - self._last_sent < 5:
            return
        if now - self._last_sent < 1.0:
            return

        def gelukt():
            self._last_grade = key

        self._op_de_achtergrond(sim_params_command(grade, crr=crr, cw=cw, wind=wind), "de helling", gelukt)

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
        if self._bezig() or (self._last_target == w and now - self._last_sent < 5):
            return
        if now - self._geweigerd < 2:  # niet tien keer per seconde hetzelfde vragen
            return
        if now - self._last_sent < 0.8 and self._last_target is not None and abs(w - self._last_target) < 15:
            return

        def gelukt():
            self._last_target = w

        self._op_de_achtergrond(struct.pack("<Bh", 0x05, w), "het doelvermogen", gelukt)

    async def laat_los(self):
        """Einde van de rit, of niemand kijkt: vlak, en niet wachten tot het weer mag. Anders blijft de trainer op de
        laatste helling staan."""
        if self._bezig():
            await asyncio.wait([self._taak], timeout=3)
        self._last_target = self._last_grade = None
        self._last_sent = 0.0
        await self.set_grade(0.0)
        if self._bezig():
            await asyncio.wait([self._taak], timeout=3)


# ------------------------------------------------------------------ hartslagmeter

HR_SERVICE = "0000180d-0000-1000-8000-00805f9b34fb"
HR_MEASUREMENT = "00002a37-0000-1000-8000-00805f9b34fb"


def parse_hr(b: bytes) -> int:
    flags = b[0]
    return struct.unpack_from("<H", b, 1)[0] if flags & 0x01 else b[1]


class HeartRateMonitor(BluetoothSensor):
    """Bluetooth-hartslagmeter (borstband of horloge dat hartslag uitzendt)."""

    WAT = "hartslagmeter"

    def __init__(self, name_hint: str = ""):
        super().__init__(name_hint)
        self.bpm: int | None = None
        self.updated = 0.0

    @property
    def value(self) -> int | None:
        return self.bpm if self.connected and time.time() - self.updated < 5 else None

    async def connect(self):
        """Zoekt en verbindt een hartslagmeter. Met een naam bij Instellingen alleen die, anders het sterkste
        signaal."""
        from bleak import BleakScanner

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
        await self._open(max(cands, key=lambda c: c[1])[0])
        return True

    async def _open(self, dev):
        await self._maak_client(dev)
        await self.client.start_notify(HR_MEASUREMENT, self._on_hr)
        self._verbonden()
        self.status = f"verbonden met {self.name}"

    def _on_hr(self, _h, data: bytearray):
        if len(data) >= (3 if data and data[0] & 0x01 else 2):
            self.bpm = parse_hr(bytes(data))
            self.updated = time.time()
