"""Een bekende ronde (rondes.json) door de wereld van een trainingsgebied (15.14), zodat er niets dubbel gebouwd wordt.

gebied_voor(r)   het gebied waar de start en de klimmen van deze ronde in liggen (hooguit een derde mag ontbreken), of None:
                 dan krijgt hij een eigen wereld
ontwerp(r, net)  de ronde over het wegennet van dat gebied: van de start langs elke klim en terug
klaar(r)         de rit in de bibliotheek, zodra het gebied in kaart is; opnieuw na een nieuwe meting

De klimmen staan als lijn in net.json (info.bekend, gemaakt door gebied.kies_net). Een ronde is daarna een gewone rit door een
gebied, net als een training, maar zonder blokken."""

from __future__ import annotations

import json
import math
import shutil
import threading

import numpy as np

from app import config
from app.physics import Bike
from app.wegennet import Net, tel

from . import gebied

WATT = 190.0  # alleen om wegen mee te vergelijken
_slot = threading.Lock()
_mislukt: dict = {}


def slug_van(rid: str) -> str:
    return f"ronde-{rid}-gebied"


def ligt_in(g: dict, punt) -> bool:
    """Ligt dit punt (lat, lon) in de kaart van gebied g, een klein stukje van de rand?"""
    dy = abs(punt[0] - g["lat"]) * 111.32
    dx = abs(punt[1] - g["lon"]) * 111.32 * math.cos(math.radians(g["lat"]))
    return dx < g["straal"] - 0.6 and dy < min(g["straal"], g.get("smal", g["straal"])) - 0.6


def gebied_voor(r: dict) -> dict | None:
    from .rondes import KLIMMEN

    buiten = lambda g: sum(not ligt_in(g, KLIMMEN[k]["top"]) for k in r["klimmen"])
    past = lambda g: ligt_in(g, r["start"]) and buiten(g) <= len(r["klimmen"]) // 3
    return next((g for g in gebied.GEBIEDEN if g["straal"] >= gebied.GROOT and past(g)), None)


def _meters(p, lat0):
    p = np.asarray(p, float)
    return np.stack([p[:, 1] * math.cos(math.radians(lat0)), p[:, 0]], 1) * 111320


def _dicht(P, stap=12.0):
    s = np.r_[0, np.cumsum(np.hypot(*np.diff(P, axis=0).T))]
    q = np.linspace(0, s[-1], max(2, int(s[-1] / stap) + 1))
    return np.stack([np.interp(q, s, P[:, i]) for i in (0, 1)], 1), q


def klimbogen(net: Net, lijn: list) -> list[int]:
    """De bogen van het net die op deze klim liggen, van voet naar top. lijn = [[lat, lon], ...]"""
    lat0 = lijn[0][0]
    K, s = _dicht(_meters(lijn, lat0))
    laag, hoog = K.min(0) - 20, K.max(0) + 20
    uit = []
    for e, r in enumerate(net.randen):
        P = _meters([(la, lo) for lo, la, *_ in r["p"]], lat0)
        if (P.max(0) < laag).any() or (P.min(0) > hoog).any():
            continue
        Q, _ = _dicht(P)
        d = np.hypot(Q[:, None, 0] - K[None, :, 0], Q[:, None, 1] - K[None, :, 1])
        op = d.min(1) < 14
        if op.sum() * 12 < 40 and op.mean() < 0.8 or op.mean() < 0.35:
            continue
        waar = s[d.argmin(1)][op]
        if abs(waar[-1] - waar[0]) < 0.5 * op.sum() * 12:  # kruist de klim alleen maar
            continue
        uit.append((float(waar.min()), 2 * e if waar[-1] > waar[0] else 2 * e + 1))
    return [b for _, b in sorted(uit)]


def ontwerp(r: dict, data: dict) -> dict | None:
    """De ronde door dit net -> {stukken, delen, lengte, stijging, ontbreekt, keren, nieuw}, of None als hij hier niet kan."""
    net, bekend = Net(data), (data.get("info") or {}).get("bekend") or {}
    klim = [(n, klimbogen(net, bekend[n])) for n in r["klimmen"] if n in bekend]
    klim = [(n, b) for n, b in klim if b]
    ontbreekt = [n for n in r["klimmen"] if n not in {k for k, _ in klim}]
    if not klim or len(ontbreekt) > len(r["klimmen"]) // 3:
        return None
    bike = Bike()
    lat0 = r["start"][0]
    begin = _meters([r["start"][:2]], lat0)[0]
    kop = {}
    for b in range(net.n):
        lo, la = net.randen[b // 2]["p"][-1 if b & 1 else 0][:2]
        kop.setdefault(net.kop(b), _meters([(la, lo)], lat0)[0])
    start = min(kop, key=lambda k: float(np.hypot(*(kop[k] - begin))))
    van_klim = {b // 2 for _, bogen in klim for b in bogen}
    vast = np.array(
        [2.2 if e in van_klim else 1.0 for e in range(net.n // 2)]
    )  # niet alvast over een klim die nog komt
    gebruikt: dict = {}
    druk = lambda: net.druk(gebruikt) * vast
    stukken, delen = [], []

    def voeg(bogen, soort, naam=""):
        if not bogen:
            return
        delen.append(dict(soort=soort, naam=naam))
        stukken.extend((int(b), 0.0, net.lengte(b), len(delen) - 1) for b in bogen)
        gebruikt.update(tel(gebruikt, bogen))

    hier = None
    for naam, bogen in klim:
        eerste = bogen[0]
        if hier is None:
            naar = net.boom(eerste, WATT, bike, terug=True, druk=druk())
            weg = [b for b in net.uit.get(start, []) if np.isfinite(naar[1][b])]
            if net.kop(eerste) != start and weg:
                a = min(weg, key=lambda b: naar[0][b] + net.tijden(WATT, bike)[b])
                voeg([a, *net.pad(naar, a, True)], "weg")
        elif net.eind(hier) != net.kop(eerste):
            heen = net.boom(hier, WATT, bike, druk=druk())
            if not np.isfinite(heen[1][eerste]):
                return None
            voeg(net.pad(heen, eerste)[:-1], "weg")
        # de klim zelf, met zo nodig een stukje ertussen dat niet op de lijn lag
        heel = [eerste]
        for b in bogen[1:]:
            if net.eind(heel[-1]) != net.kop(b):
                boom = net.boom(heel[-1], WATT, bike)
                tussen = net.pad(boom, b)[:-1] if np.isfinite(boom[1][b]) else None
                if tussen is None or sum(net.lengte(q) for q in tussen) > 600:
                    continue
                heel += tussen
            heel.append(b)
        voeg(heel, "klim", naam)
        hier = heel[-1]
    if net.eind(hier) != start:
        terug = net.boom(hier, WATT, bike, druk=druk())
        weg = [b for b in net.inn.get(start, []) if np.isfinite(terug[1][b])]
        if weg:
            voeg(net.pad(terug, min(weg, key=lambda b: terug[0][b])), "weg")
    bogen = [q[0] for q in stukken]
    lang = sum(net.lengte(b) for b in bogen)
    return dict(
        stukken=stukken,
        delen=delen,
        lengte=round(lang, 1),
        stijging=round(sum(net.stijging(b) for b in bogen)),
        ontbreekt=ontbreekt,
        keren=sum(b == a ^ 1 for a, b in zip(bogen, bogen[1:])),
        nieuw=round(100 * sum(net.lengte(2 * e) for e in {b // 2 for b in bogen}) / max(1.0, lang)),
    )


def klaar(r: dict, g: dict) -> str | None:
    """De rit in de bibliotheek -> slug, of None zolang het gebied niet (goed) in kaart is."""
    data = gebied.net_van(gebied.slug_van(g["id"]))
    if not data or "bekend" not in (data.get("info") or {}):
        return None
    slug, gemaakt = slug_van(r["id"]), data.get("gemaakt", 0)
    d = config.library() / "routes" / slug
    with _slot:
        meta = config.read_json_retry(d / "meta.json", None)
        if meta and meta.get("created", 0) >= gemaakt:
            return slug
        if _mislukt.get(r["id"]) == gemaakt:
            return None
        q = ontwerp(r, data)
        if not q:
            _mislukt[r["id"]] = gemaakt
            print(f"Ronde {r['naam']} past niet in {g['naam']}, hij krijgt een eigen wereld")
            return None
        shutil.rmtree(d, ignore_errors=True)
        rit = dict(naam=r["naam"], gebied=gebied.slug_van(g["id"]), workout=None, ronde=r["id"], **q)
        gebied.rit_bewaren(slug, rit)
        meta = json.loads((d / "meta.json").read_text("utf-8"))
        verslag = dict(id=r["id"], ontbreekt=q["ontbreekt"], nieuw=q["nieuw"], keren=q["keren"])
        config.write_json(d / "meta.json", meta | dict(ronde=verslag))
        print(f"Ronde {r['naam']} door {g['naam']}: {q['lengte'] / 1000:.1f} km, {verslag}")
        return slug
