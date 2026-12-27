"""Minimale FIT-schrijver (Garmin FIT-protocol) voor een virtuele fietsrit.

Schrijft file_id, timer-events, records (1 per seconde), lap, session en activity.
sub_sport = virtual_activity, dus Strava ziet het als 'Virtual Ride' met kaart.
"""

from __future__ import annotations

import struct
import time
from dataclasses import dataclass

FIT_EPOCH = 631065600  # 1989-12-31 00:00 UTC

ENUM, SINT8, UINT8, SINT16, UINT16, SINT32, UINT32, UINT32Z = 0x00, 0x01, 0x02, 0x83, 0x84, 0x85, 0x86, 0x8C
SIZES = {ENUM: 1, SINT8: 1, UINT8: 1, SINT16: 2, UINT16: 2, SINT32: 4, UINT32: 4, UINT32Z: 4}
FMT = {ENUM: "B", SINT8: "b", UINT8: "B", SINT16: "h", UINT16: "H", SINT32: "i", UINT32: "I", UINT32Z: "I"}
INVALID = {
    ENUM: 0xFF,
    SINT8: 0x7F,
    UINT8: 0xFF,
    SINT16: 0x7FFF,
    UINT16: 0xFFFF,
    SINT32: 0x7FFFFFFF,
    UINT32: 0xFFFFFFFF,
    UINT32Z: 0,
}


def _crc(data: bytes, crc: int = 0) -> int:
    """Controlegetal (CRC-16) volgens het FIT-protocol van Garmin. Zonder kloppend getal weigeren Strava en Garmin het
    bestand."""
    table = [
        0x0000,
        0xCC01,
        0xD801,
        0x1400,
        0xF001,
        0x3C00,
        0x2800,
        0xE401,
        0xA001,
        0x6C00,
        0x7800,
        0xB401,
        0x5000,
        0x9C01,
        0x8801,
        0x4400,
    ]
    for b in data:
        tmp = table[crc & 0xF]
        crc = (crc >> 4) & 0x0FFF
        crc = crc ^ tmp ^ table[b & 0xF]
        tmp = table[crc & 0xF]
        crc = (crc >> 4) & 0x0FFF
        crc = crc ^ tmp ^ table[(b >> 4) & 0xF]
    return crc


def fit_time(unix: float) -> int:
    return int(unix) - FIT_EPOCH


def semicircles(deg: float) -> int:
    return int(round(deg * (2**31 / 180)))


class _Writer:
    """Schrijft de binaire berichten van een FIT-bestand. Eerst beschrijft `define` welke velden een bericht heeft,
    daarna vult `data` ze in."""

    def __init__(self):
        self.buf = bytearray()
        self.defs: dict[int, tuple] = {}  # local -> (global, fields)

    def define(self, local: int, global_num: int, fields: list[tuple[int, int]]):
        self.defs[local] = (global_num, fields)
        self.buf += struct.pack("<BBBHB", 0x40 | local, 0, 0, global_num, len(fields))
        for num, bt in fields:
            self.buf += struct.pack("<BBB", num, SIZES[bt], bt)

    def data(self, local: int, values: dict):
        """Schrijft één bericht. Een ontbrekende of onmogelijke waarde wordt de 'ongeldig'-code van dat veldtype, zoals
        het protocol vraagt."""
        _, fields = self.defs[local]
        self.buf += bytes([local])
        for num, bt in fields:
            v = values.get(num)
            if v is None:
                v = INVALID[bt]
            else:
                v = int(round(v))
                lo, hi = _range(bt)
                if not lo <= v <= hi:
                    v = INVALID[bt]
            self.buf += struct.pack("<" + FMT[bt], v)

    def finish(self) -> bytes:
        header = struct.pack("<BBHI4s", 14, 0x10, 2132, len(self.buf), b".FIT")
        header += struct.pack("<H", _crc(header))
        body = header + bytes(self.buf)
        return body + struct.pack("<H", _crc(body))


def _range(bt):
    """Laagste en hoogste waarde die in een veldtype past, zonder de code voor 'ongeldig'."""
    return {
        ENUM: (0, 254),
        SINT8: (-127, 126),
        UINT8: (0, 254),
        SINT16: (-32767, 32766),
        UINT16: (0, 65534),
        SINT32: (-(2**31) + 1, 2**31 - 2),
        UINT32: (0, 2**32 - 2),
        UINT32Z: (1, 2**32 - 1),
    }[bt]


@dataclass
class Sample:
    """Eén seconde van een rit, zoals hij in het FIT-bestand komt."""

    t: float  # unix-tijd
    lat: float
    lon: float
    ele: float
    dist: float  # meters
    speed: float  # m/s
    power: int
    cadence: int
    hr: int | None
    grade: float  # fractie


def summarize(samples: list[Sample], ftp: float | None) -> dict:
    """Samenvatting van een rit of ronde: tijd, afstand, vermogen, hartslag, cadans. NP, IF en TSS volgen de formules
    van Coggan (30 s voortschrijdend gemiddelde, vierde macht). Er is één sample per seconde, dus het aantal is ook de
    tijd."""
    if not samples:
        return {}
    pw = [s.power for s in samples]
    hrs = [s.hr for s in samples if s.hr]
    cads = [s.cadence for s in samples if s.cadence > 0]
    n = len(samples)
    # normalized power: 30 s voortschrijdend gemiddelde, 4e macht
    roll = []
    acc = 0.0
    for i, p in enumerate(pw):
        acc += p
        if i >= 30:
            acc -= pw[i - 30]
        if i >= 29:
            roll.append(acc / 30)
    np_ = (sum(r**4 for r in roll) / len(roll)) ** 0.25 if roll else (sum(pw) / n)
    ascent = sum(max(0.0, b.ele - a.ele) for a, b in zip(samples, samples[1:]))
    out = {
        "seconds": n,
        "distance": samples[-1].dist - samples[0].dist,
        "avg_power": sum(pw) / n,
        "max_power": max(pw),
        "np": np_,
        "kj": sum(pw) / 1000,
        "avg_speed": (samples[-1].dist - samples[0].dist) / max(n, 1),
        "max_speed": max(s.speed for s in samples),
        "ascent": ascent,
        "avg_hr": sum(hrs) / len(hrs) if hrs else None,
        "max_hr": max(hrs) if hrs else None,
        "avg_cadence": sum(cads) / len(cads) if cads else None,
    }
    if ftp:
        IF = np_ / ftp
        out.update(IF=IF, tss=n * np_ * IF / (ftp * 3600) * 100)
    return out


def write_activity(
    samples: list[Sample],
    pauses: list[tuple[float, float]] | None = None,
    ftp: float | None = None,
    name_serial: int = 1,
    laps: list[tuple[int, int, str]] | None = None,
) -> bytes:
    """samples: 1 per seconde rijtijd. pauses: (start, eind) unix-tijden.
    laps: (eerste sample, laatste sample, 'manual'|'distance'|'end'); zonder laps is de hele rit één ronde."""
    if not samples:
        raise ValueError("Geen data om op te slaan")
    pauses = pauses or []
    w = _Writer()
    t0, t1 = samples[0].t, samples[-1].t
    w.define(0, 0, [(0, ENUM), (1, UINT16), (2, UINT16), (3, UINT32Z), (4, UINT32)])
    w.data(0, {0: 4, 1: 255, 2: 1, 3: name_serial or 1, 4: fit_time(t0)})

    w.define(1, 21, [(253, UINT32), (0, ENUM), (1, ENUM)])  # event
    w.data(1, {253: fit_time(t0), 0: 0, 1: 0})  # timer start

    w.define(
        2,
        20,
        [
            (253, UINT32),
            (0, SINT32),
            (1, SINT32),
            (2, UINT16),
            (3, UINT8),
            (4, UINT8),
            (5, UINT32),
            (6, UINT16),
            (7, UINT16),
            (9, SINT16),
        ],
    )
    pi = 0
    for s in samples:
        while pi < len(pauses) and pauses[pi][0] <= s.t:
            w.data(1, {253: fit_time(pauses[pi][0]), 0: 0, 1: 4})  # stop_all
            w.data(1, {253: fit_time(pauses[pi][1]), 0: 0, 1: 0})  # start
            pi += 1
        w.data(
            2,
            {
                253: fit_time(s.t),
                0: semicircles(s.lat),
                1: semicircles(s.lon),
                2: (s.ele + 500) * 5,
                3: s.hr,
                4: s.cadence,
                5: s.dist * 100,
                6: s.speed * 1000,
                7: max(0, s.power),
                9: s.grade * 10000,
            },
        )
    w.data(1, {253: fit_time(t1), 0: 0, 1: 4})  # timer stop_all

    S = summarize(samples, ftp)
    elapsed = (t1 - t0 + 1) * 1000
    timer = len(samples) * 1000
    common = {
        2: fit_time(t0),
        3: semicircles(samples[0].lat),
        4: semicircles(samples[0].lon),
        7: elapsed,
        8: timer,
        9: S["distance"] * 100,
        11: S["kj"],
    }
    # rondes (lap = 19); lap_trigger 24: 0 = handmatig, 2 = afstand, 7 = sessie-einde
    w.define(
        3,
        19,
        [
            (253, UINT32),
            (0, ENUM),
            (1, ENUM),
            (2, UINT32),
            (3, SINT32),
            (4, SINT32),
            (5, SINT32),
            (6, SINT32),
            (7, UINT32),
            (8, UINT32),
            (9, UINT32),
            (11, UINT16),
            (13, UINT16),
            (14, UINT16),
            (15, UINT8),
            (16, UINT8),
            (17, UINT8),
            (19, UINT16),
            (20, UINT16),
            (21, UINT16),
            (24, ENUM),
            (25, ENUM),
            (39, ENUM),
            (254, UINT16),
        ],
    )
    lap_list = laps or [(0, len(samples) - 1, "end")]
    trig = {"manual": 0, "time": 1, "workout": 1, "distance": 2, "end": 7}
    for li, (a, b, kind) in enumerate(lap_list):
        part = samples[a : b + 1]
        if not part:
            continue
        L = summarize(part, ftp)
        t_start = samples[a - 1].t if a > 0 else part[0].t  # ronde begint waar de vorige eindigde
        d_start = samples[a - 1].dist if a > 0 else part[0].dist
        w.data(
            3,
            {
                253: fit_time(part[-1].t),
                0: 9,
                1: 1,
                2: fit_time(t_start),
                3: semicircles(part[0].lat),
                4: semicircles(part[0].lon),
                5: semicircles(part[-1].lat),
                6: semicircles(part[-1].lon),
                7: (part[-1].t - t_start + (0 if a > 0 else 1)) * 1000,
                8: len(part) * 1000,
                9: (part[-1].dist - d_start) * 100,
                11: L["kj"],
                13: L["avg_speed"] * 1000,
                14: L["max_speed"] * 1000,
                15: L["avg_hr"],
                16: L["max_hr"],
                17: L["avg_cadence"],
                19: L["avg_power"],
                20: L["max_power"],
                21: L["ascent"],
                24: trig.get(kind, 0),
                25: 2,
                39: 58,
                254: li,
            },
        )
    w.define(
        4,
        18,
        [
            (253, UINT32),
            (0, ENUM),
            (1, ENUM),
            (2, UINT32),
            (3, SINT32),
            (4, SINT32),
            (5, ENUM),
            (6, ENUM),
            (7, UINT32),
            (8, UINT32),
            (9, UINT32),
            (11, UINT16),
            (14, UINT16),
            (15, UINT16),
            (16, UINT8),
            (17, UINT8),
            (18, UINT8),
            (20, UINT16),
            (21, UINT16),
            (22, UINT16),
            (25, UINT16),
            (26, UINT16),
            (34, UINT16),
            (35, UINT16),
            (36, UINT16),
            (45, UINT16),
        ],
    )
    w.data(
        4,
        {
            253: fit_time(t1),
            0: 8,
            1: 1,
            **common,
            5: 2,
            6: 58,
            14: S["avg_speed"] * 1000,
            15: S["max_speed"] * 1000,
            16: S["avg_hr"],
            17: S["max_hr"],
            18: S["avg_cadence"],
            20: S["avg_power"],
            21: S["max_power"],
            22: S["ascent"],
            25: 0,
            26: len(lap_list),
            34: S["np"],
            35: S.get("tss", 0) * 10 if ftp else None,
            36: S.get("IF", 0) * 1000 if ftp else None,
            45: ftp,
        },
    )
    tz = -time.timezone if not time.localtime(t1).tm_isdst else -time.altzone
    w.define(5, 34, [(253, UINT32), (0, UINT32), (1, UINT16), (2, ENUM), (3, ENUM), (4, ENUM), (5, UINT32)])
    w.data(5, {253: fit_time(t1), 0: timer, 1: 1, 2: 0, 3: 26, 4: 1, 5: fit_time(t1) + tz})
    return w.finish()
