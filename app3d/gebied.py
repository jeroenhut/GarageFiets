"""Trainingsgebieden: een streek met klimmen in kaart brengen en er één wereld van maken waar veel ritten in passen.

    voorbereiden(slug)   wegen (OpenStreetMap) + hoogte (AHN in Nederland, anders zie dem.py) -> klimmen zoeken, een compact
                         wegennet kiezen dat ze verbindt, en een bouwroute die elke weg minstens één keer aandoet
    rit_lijn(...)        een rit door het gebied: stukken weg achter elkaar, in beide rijrichtingen
    rit_data(slug)       alles wat de speler en de trainer van zo'n rit moeten weten

De bouwroute wordt een gewone wereld (pipeline.build). Rijd je een training, dan blijft die wereld staan en verschilt
alleen de lijn die je volgt. Wat al eens gereden is, wordt maar één keer getekend (`dubbel`, zie herhaling.py).
"""

from __future__ import annotations

import heapq
import json
import math
import shutil
import time
from functools import lru_cache
from pathlib import Path

import numpy as np

from app import config, training
from app.physics import Bike
from app.route import R_EARTH, Route, haversine, to_local_xy

from . import toerlus, vloeiend

VERSIE = 1
# Hoe er naar klimmen wordt gezocht. 2 = ook toppen midden op een weg (15.2), maar toen liepen sommige wegen als een
# kilometerslange rechte lijn door het land; 3 = dat hersteld (15.4); 5 = rijrichting op rotondes en eenrichtingswegen, en
# laserhoogtes buiten Nederland (15.15).
REGELS = 6
STAP = 10.0  # m tussen hoogtepunten
WEGEN = "trunk primary secondary tertiary unclassified residential living_street road cycleway service track path pedestrian"
KLEINE = ("service", "track", "path", "pedestrian")
LINKS = "primary_link secondary_link tertiary_link"

# Kant-en-klare gebieden (gebieden.json, naar de Klimkaart van de eigenaar: github.com/jeroenhut/Klimkaart).
# `duur` = de intervallen (s) waar het gebied voor bedoeld is; `km` = lengte van het wegennet; `klimmen` = bekende klimmen
# (naam, lengte m, stijging m, eventueel breedte en lengte van de top) voor advies voordat het gebied in kaart is gebracht. Daarna telt alleen wat er gemeten is.
GEBIEDEN = json.loads((Path(__file__).parent / "gebieden.json").read_text("utf-8"))
# De 37 kleinere gebieden van voor 15.13. Ze staan alleen nog in de lijst als je er een kaart of wereld van hebt.
OUD = json.loads((Path(__file__).parent / "gebieden_oud.json").read_text("utf-8"))
GROOT = 7.0  # km: vanaf deze straal genoeg weg voor een duurrit van een paar uur (zie _toerlus)


def catalogus(gid: str) -> dict | None:
    return next((g for g in (*GEBIEDEN, *OUD) if g["id"] == gid), None)


def slug_van(gid: str) -> str:
    return "gebied-" + gid


# ------------------------------------------------------------------ wegen


def wegen_ophalen(g: dict, cache: Path | None = None, client=None, sleep=None, melding=None) -> list[dict]:
    """Alle fietsbare wegen in het gebied, met de knooppunten erbij."""
    from .overpass import vraag

    if cache and cache.exists():
        try:
            c = json.loads(cache.read_text("utf-8"))
            if c.get("v") == VERSIE and c.get("straal", g["straal"]) == g["straal"]:
                return c["elements"]
        except (ValueError, KeyError):
            pass

    def kader(straal):
        dlon = straal * 1000 / 111320 / math.cos(math.radians(g["lat"]))
        dlat = min(straal, g.get("smal", straal)) * 1000 / 111320  # smal: halve hoogte van een langwerpig gebied
        return f"{g['lat'] - dlat:.5f},{g['lon'] - dlon:.5f},{g['lat'] + dlat:.5f},{g['lon'] + dlon:.5f}"

    def wegen(soorten, straal):
        return f'way["highway"~"^({"|".join((soorten + " " + LINKS).split())})$"]({kader(straal)});'

    if g["straal"] < GROOT:
        delen = wegen(WEGEN, g["straal"])
    else:  # een groot gebied: zonder bospaden en opritten. Ligt de klim aan zo'n pad (VAM-berg), dan daar wel alles
        delen = wegen(" ".join(w for w in WEGEN.split() if w not in KLEINE), g["straal"])
        delen += wegen(WEGEN, g["kern"]) if g.get("kern") else ""
    q = f"[out:json][timeout:180];({delen});out body geom;"
    els = [e for e in vraag(q, client, sleep, melding) if e.get("type") == "way" and "geometry" in e]
    if not els:
        raise RuntimeError("OpenStreetMap kent hier geen wegen")
    if cache:
        cache.parent.mkdir(parents=True, exist_ok=True)
        cache.write_text(
            json.dumps({"v": VERSIE, "straal": g["straal"], "elements": els}, separators=(",", ":")), "utf-8"
        )
    return els


def fietsbaar(t: dict) -> tuple[float, float] | None:
    """(voorkeur, ruwheid) van een weg: hoe hoger de voorkeur, hoe liever we hem mijden. None = niet op de racefiets."""
    from .osm3d import PAVED, SETTS, UNPAVED

    hw, s = t.get("highway", ""), t.get("surface", "")
    fiets = t.get("bicycle", "")
    if t.get("area") == "yes" or fiets in ("no", "dismount"):
        return None
    if t.get("access") in ("private", "no") and fiets not in ("yes", "designated", "permissive"):
        return None
    if s in UNPAVED:
        return None
    if hw in ("track", "path", "pedestrian") and s not in (*PAVED, *SETTS) and t.get("tracktype") != "grade1":
        return None
    if hw == "service" and t.get("service") in ("parking_aisle", "driveway", "drive-through", "emergency_access"):
        return None
    mijd = {
        "trunk": 3.0,
        "primary": 1.0,
        "secondary": 0.3,
        "tertiary": 0.0,
        "unclassified": 0.0,
        "residential": 0.15,
        "living_street": 0.3,
        "cycleway": 0.12,
        "service": 0.4,
        "track": 0.3,
        "path": 0.35,
        "pedestrian": 1.5,
    }.get(hw.replace("_link", ""), 0.3)
    ruw = 1.6 if s in ("cobblestone", "unhewn_cobblestone", "sett") else 1.25 if s in SETTS else 1.0
    return mijd, ruw


def rijrichting(t: dict) -> tuple[int, bool]:
    """(1 = alleen in de richting van de kaart, -1 = alleen andersom, 0 = beide; en of het een rotonde is)."""
    rond = t.get("junction") in ("roundabout", "circular")
    een = t.get("oneway", "")
    om = een in ("-1", "reverse")
    if rond:
        return -1 if om else 1, True
    if een not in ("yes", "true", "1") and not om:
        return 0, False
    if t.get("oneway:bicycle") == "no" or any(
        str(t.get(k, "")).startswith("opposite") for k in ("cycleway", "cycleway:left", "cycleway:both")
    ):
        return 0, False
    return -1 if om else 1, False


class Graaf:
    """Wegen als knooppunten en randen. Alles in meters rond (lat0, lon0): x = oost, y = noord."""

    def __init__(self, lat0, lon0):
        self.lat0, self.lon0 = lat0, lon0
        self.xy: dict = {}
        self.h: dict = {}
        self.randen: list[dict] = []  # a, b, pts [knoop...], L, naam, mijd, ruw, brug [bool per stukje]

    def lonlat(self, x, y):
        k = math.radians(1) * R_EARTH
        return self.lon0 + np.asarray(x) / (k * math.cos(math.radians(self.lat0))), self.lat0 + np.asarray(y) / k

    @classmethod
    def uit_osm(cls, els: list[dict], lat0: float, lon0: float) -> "Graaf":
        """Maakt een wegennet van de wegen uit OpenStreetMap. Alleen wat je met een fiets mag en wilt rijden. Knopen
        zonder kruispunt vallen weg, dus een rand loopt van kruispunt naar kruispunt."""
        G = cls(lat0, lon0)
        buur: dict = {}
        for e in els:
            t = e.get("tags") or {}
            f = fietsbaar(t)
            if f is None:
                continue
            ids = e.get("nodes") or []
            geo = e["geometry"]
            if len(ids) != len(geo):  # zonder knoopnummers: op plek
                ids = [(round(p["lat"], 6), round(p["lon"], 6)) for p in geo]
            x, y = to_local_xy(np.array([p["lat"] for p in geo]), np.array([p["lon"] for p in geo]), lat0, lon0)
            info = (
                t.get("name") or t.get("ref") or "",
                f[0],
                f[1],
                t.get("bridge") not in (None, "no") or t.get("tunnel") not in (None, "no"),
            )
            kant, rond = rijrichting(t)
            for i, k in enumerate(ids):
                G.xy.setdefault(k, (float(x[i]), float(y[i])))
            for a, b in zip(ids[:-1], ids[1:]):
                if a != b:
                    buur.setdefault(a, {})[b] = (*info, kant, rond)
                    buur.setdefault(b, {})[a] = (*info, -kant, rond)
        G._ketens(buur, set())
        return G

    def _ketens(self, buur: dict, houd: set):
        """Rechtdoorgaande punten samenvoegen: alleen kruisingen, doodlopende einden en `houd` blijven knooppunt."""
        sleutel = {k for k, v in buur.items() if len(v) != 2 or k in houd}
        if not sleutel and buur:
            sleutel = {next(iter(buur))}
        gezien = set()
        self.randen = []
        for a in sleutel:
            for b in buur[a]:
                if (a, b) in gezien:
                    continue
                pad, info = [a, b], [buur[a][b]]
                gezien.add((a, b))
                while pad[-1] not in sleutel:
                    c = next((q for q in buur[pad[-1]] if q != pad[-2]), None)
                    if c is None or (pad[-1], c) in gezien:
                        break
                    info.append(buur[pad[-1]][c])
                    gezien.add((pad[-1], c))
                    pad.append(c)
                gezien.add((pad[-1], pad[-2]))
                for p, q in zip(pad[1:], pad[:-1]):
                    gezien.add((p, q))
                self._rand(pad, info)

    def _rand(self, pad, info):
        """Voegt één weg tussen twee kruispunten toe, met lengte, naam, drukte en rijrichting. `info` hoort bij elk
        stukje van het pad."""
        P = np.array([self.xy[k] for k in pad])
        s = np.hypot(*np.diff(P, axis=0).T)
        L = float(s.sum())
        if L < 0.5:
            return
        namen: dict = {}
        for w, i in zip(s, info):
            namen[i[0]] = namen.get(i[0], 0) + w
        benoemd = {k: v for k, v in namen.items() if k}
        # mag je hier maar één kant op? Een paar meter eenrichting bij een splitsing telt niet
        heen, terug = (sum(w for w, i in zip(s, info) if i[4] == q) for q in (1, -1))
        self.randen.append(
            dict(
                a=pad[0],
                b=pad[-1],
                pts=pad,
                L=L,
                naam=max(benoemd, key=benoemd.get) if benoemd else "",
                mijd=float(np.average([i[1] for i in info], weights=np.maximum(s, 1e-3))),
                ruw=float(np.average([i[2] for i in info], weights=np.maximum(s, 1e-3))),
                info=info,
                een=1 if heen > 5 and terug <= 5 else -1 if terug > 5 and heen <= 5 else 0,
                rond=sum(w for w, i in zip(s, info) if i[5]) > 0.5 * L,
            )
        )

    def grootste(self):
        """Alleen het grootste samenhangende stuk houden."""
        groep: dict = {}

        def wortel(k):
            while groep.setdefault(k, k) != k:
                groep[k] = groep[groep[k]]
                k = groep[k]
            return k

        for r in self.randen:
            groep[wortel(r["a"])] = wortel(r["b"])
        som: dict = {}
        for r in self.randen:
            w = wortel(r["a"])
            som[w] = som.get(w, 0) + r["L"]
        best = max(som, key=som.get)
        self.randen = [r for r in self.randen if wortel(r["a"]) == best]
        return self

    def deel(self, randen: set[int], houd: set) -> "Graaf":
        """Nieuwe graaf met alleen deze randen; `houd` zijn knooppunten die moeten blijven bestaan."""
        G = Graaf(self.lat0, self.lon0)
        G.xy = self.xy
        buur: dict = {}
        for e in randen:
            r = self.randen[e]
            for a, b, i in zip(r["pts"][:-1], r["pts"][1:], r["info"]):
                buur.setdefault(a, {})[b] = i
                buur.setdefault(b, {})[a] = (*i[:4], -i[4], i[5])
        G._ketens(buur, houd)
        return G

    def hoogtes(self, dem):
        """Hoogteprofiel per rand, elke STAP meter. Op een knooppunt is er één hoogte voor alle wegen die er samenkomen."""
        qx, qy, plek = [], [], []
        for r in self.randen:
            P = np.array([self.xy[k] for k in r["pts"]])
            s = np.r_[0, np.cumsum(np.hypot(*np.diff(P, axis=0).T))]
            n = max(2, int(math.ceil(s[-1] / STAP)) + 1)
            d = np.linspace(0, s[-1], n)
            plek.append((len(qx), n, d, s))
            qx += np.interp(d, s, P[:, 0]).tolist()
            qy += np.interp(d, s, P[:, 1]).tolist()
        lon, lat = self.lonlat(np.array(qx), np.array(qy))
        z = np.asarray(getattr(dem, "weg", dem.sample)(lat, lon), float)
        z = np.where(np.isfinite(z), z, np.nan)
        if np.isnan(z).any():
            z = np.where(np.isnan(z), np.nanmedian(z), z)
        raw = [z[i : i + n].copy() for i, n, _, _ in plek]
        for r, zz, (_, n, d, s) in zip(self.randen, raw, plek):  # brug of tunnel: rechte lijn
            m = np.zeros(n, bool)
            for k, i in enumerate(r["info"]):
                if i[3]:
                    m |= (d >= s[k] - 6) & (d <= s[k + 1] + 6)
            if m.any() and not m.all():
                zz[m] = np.interp(d[m], d[~m], zz[~m])
            r["h"] = zz
        som: dict = {}
        for r in self.randen:
            for k, e in ((r["a"], r["h"][:3]), (r["b"], r["h"][-3:])):
                som.setdefault(k, []).append(float(np.mean(e)))
        self.h = {k: float(np.median(v)) for k, v in som.items()}
        breed = 1.0 if getattr(dem, "fijn", False) else 2.0  # punten van 10 m; een precieze bron hoeft minder glad
        w = np.exp(-0.5 * (np.arange(-5, 6) / breed) ** 2)
        w /= w.sum()
        for r in self.randen:
            zz = r["h"]
            zz[0], zz[-1] = self.h[r["a"]], self.h[r["b"]]
            if len(zz) > 3:
                k = 5
                g = np.pad(zz, k, mode="reflect", reflect_type="odd") if len(zz) > k else np.pad(zz, k, mode="edge")
                g = np.convolve(g, w, mode="valid")
                g[0], g[-1] = zz[0], zz[-1]
                r["h"] = g
        return self

    def knikken(self, dem, marge: float = 2.5) -> "Graaf":
        """Wegen ook knippen op een top, een dal en een knik in de helling. Een klim begint en eindigt op een knooppunt; ligt
        de top midden op een weg (Dak van Drenthe), dan werd hij tot en met 15.1 niet gevonden."""
        houd = {k for r in self.randen for k in (r["a"], r["b"])}
        for r in self.randen:
            h = r["h"]
            d = np.linspace(0, r["L"], len(h))
            for x in sorted((d[i] for i in _breekpunten(h, marge)), reverse=True):
                if not 40 < x < r["L"] - 40:
                    continue
                P = np.array([self.xy[k] for k in r["pts"]])
                s = np.r_[0, np.cumsum(np.hypot(*np.diff(P, axis=0).T))]
                i = int(np.abs(s[1:-1] - x).argmin()) + 1 if len(s) > 2 else 0
                if not i or abs(s[i] - x) > 15:  # geen kaartpunt in de buurt: zelf een punt op de weg zetten
                    i = int(np.searchsorted(s, x))
                    # Het nummer moet uniek zijn over alle keren dat we knippen: in 15.2 en 15.3 begon het tellen bij de
                    # tweede keer opnieuw, en dan verhuisden punten van de ene weg naar de andere (kilometers rechte weg).
                    k = ("knik", len(self.xy))
                    self.xy[k] = (float(np.interp(x, s, P[:, 0])), float(np.interp(x, s, P[:, 1])))
                    r["pts"] = [*r["pts"][:i], k, *r["pts"][i:]]
                    r["info"] = [*r["info"][:i], r["info"][i - 1], *r["info"][i:]]
                houd.add(r["pts"][i])
        return self.deel(set(range(len(self.randen))), houd).hoogtes(dem)

    # -------------------------------------------------------------- zoeken

    def buren(self):
        uit: dict = {}
        for e, r in enumerate(self.randen):
            uit.setdefault(r["a"], []).append((r["b"], e, 0))
            uit.setdefault(r["b"], []).append((r["a"], e, 1))
        return uit

    def kortste(self, van, kosten, tegen=0.0):
        """Dijkstra vanaf één of meer knooppunten -> (afstand, {knoop: (vorige knoop, rand)})
        tegen: wat het extra kost om tegen het verkeer in te rijden (rotonde, eenrichtingsweg)."""
        N = self._buren = getattr(self, "_buren", None) or self.buren()
        dist = {k: 0.0 for k in van}
        terug: dict = {}
        q = [(0.0, i, k) for i, k in enumerate(van)]
        heapq.heapify(q)
        nr = len(q)
        while q:
            d, _, k = heapq.heappop(q)
            if d > dist[k]:
                continue
            for m, e, om in N.get(k, []):
                nd = d + kosten[e]
                if tegen and self.randen[e]["een"] == (1 if om else -1):
                    nd += tegen
                if nd < dist.get(m, math.inf) - 1e-9:
                    dist[m], terug[m] = nd, (k, e)
                    nr += 1
                    heapq.heappush(q, (nd, nr, m))
        return dist, terug


def _breekpunten(h, marge):
    """Punten waar een hoogteprofiel meer dan `marge` meter van een rechte lijn afwijkt (Douglas-Peucker)."""
    uit, stapel = [], [(0, len(h) - 1)]
    while stapel:
        a, b = stapel.pop()
        if b - a < 2:
            continue
        af = np.abs(h[a : b + 1] - np.linspace(h[a], h[b], b - a + 1))
        i = a + int(af.argmax())
        if af[i - a] > marge:
            uit.append(i)
            stapel += [(a, i), (i, b)]
    return uit


def _pad(terug, k):
    uit = []
    while k in terug:
        k, e = terug[k]
        uit.append(e)
    return uit


# ------------------------------------------------------------------ klimmen vinden

VLAK = 0.02  # tot 2% telt een weg niet als klim


def zoek_klimmen(G: Graaf, min_hoogte: float = 14.0, min_pct: float = 2.8, toppen=None) -> list[dict]:
    """Alle klimmen: van een top terug naar beneden, zo ver als het de moeite waard blijft.

    Een pad van voet x naar top T is h(T) - h(x) - 2% van de lengte - 2 x elke meter die je onderweg weer daalt waard. Omdat
    het hoogteverschil alleen van begin en eind afhangt, vindt één Dijkstra per top alle beste voetpunten.
    toppen: alleen klimmen die op één van deze knooppunten eindigen (rondes.py)."""
    n = len(G.randen)
    if not n:
        return []
    kost = np.zeros((n, 2))
    for e, r in enumerate(G.randen):
        dh = np.diff(r["h"])
        daal = float(-np.minimum(0, dh).sum())
        klim = float(np.maximum(0, dh).sum())
        kost[e] = VLAK * r["L"] + 2 * daal + 1e-3, VLAK * r["L"] + 2 * klim + 1e-3  # a->b, b->a
        if r["een"]:  # niet tegen het verkeer in
            kost[e, 1 if r["een"] > 0 else 0] += 1e6
    N = G.buren()
    laag = min(G.h.values())
    kandidaten = []
    for T, hT in G.h.items():
        if hT - laag < min_hoogte or (toppen is not None and T not in toppen):
            continue
        # gaat het vanaf hier nog lonend verder omhoog, dan is dit geen top
        if any(G.h[m] - hT - kost[e, om] > 0.8 for m, e, om in N.get(T, [])):
            continue
        dist, volg = {T: 0.0}, {}
        q, nr = [(0.0, 0, T)], 0
        while q:
            c, _, k = heapq.heappop(q)
            if c > dist[k]:
                continue
            for m, e, om in N.get(k, []):  # rijden van m naar k: tegen de richting (k -> m) in
                nc = c + kost[e, 1 - om]
                if nc < hT - laag and nc < dist.get(m, math.inf) - 1e-9:
                    dist[m], volg[m] = nc, (k, 2 * e + (1 - om))
                    nr += 1
                    heapq.heappush(q, (nc, nr, m))
        waarde = {k: hT - G.h[k] - c for k, c in dist.items()}
        gekozen = []
        for x in sorted(waarde, key=waarde.get, reverse=True)[:400]:
            if waarde[x] < 0.35 * min_hoogte or len(gekozen) >= 7:
                break
            bogen, k = [], x
            while k in volg:
                k, b = volg[k]
                bogen.append(b)
            L = sum(G.randen[b // 2]["L"] for b in bogen)
            m = hT - G.h[x]
            if m < min_hoogte or m / max(L, 1) < min_pct / 100 or L < 180:
                continue
            if any(_overlap(G, bogen, g["bogen"]) > 0.7 for g in gekozen):
                continue
            gekozen.append(dict(voet=x, top=T, bogen=bogen, L=L, m=m, waarde=waarde[x]))
        kandidaten += gekozen
    kandidaten.sort(key=lambda k: -k["waarde"])
    uit = []
    for k in kandidaten:
        if not any(_zelfde(G, k, g) for g in uit):
            uit.append(k)
        if len(uit) >= 160:
            break
    return uit


def _zelfde(G, k, g):
    """Is k te veel hetzelfde als de al gekozen klim g? Gaat k over g heen nog een flink stuk hoger, dan niet."""
    if _overlap(G, k["bogen"], g["bogen"]) < 0.72:
        return False
    samen = sum(G.randen[b // 2]["L"] for b in set(k["bogen"]) & set(g["bogen"]))
    return not (k["m"] > 1.3 * g["m"] and samen < 0.72 * k["L"])


def _overlap(G, a, b):
    """Welk deel van de kortste van twee klimmen is dezelfde weg?"""
    s = set(a) & set(b)
    L = lambda q: sum(G.randen[x // 2]["L"] for x in q)
    return L(s) / max(1.0, min(L(a), L(b)))


def profiel(G, bogen):
    """Afstand en hoogte over een rij bogen achter elkaar."""
    d, h = [0.0], []
    for b in bogen:
        r = G.randen[b // 2]
        z = r["h"][::-1] if b & 1 else r["h"]
        q = np.linspace(0, r["L"], len(z))
        if not h:
            h.append(float(z[0]))
        h += z[1:].tolist()
        d += (q[1:] + d[-1]).tolist()
    return np.array(d), np.array(h)


def _zonder_naam(G, k, h, L, bekend):
    """Een klim over een weg zonder naam: de bekende klim met dezelfde top (Dak van Drenthe), anders de hoogte."""
    lon, lat = G.lonlat(*G.xy[k["top"]])
    m = float(h[-1] - h[0])
    best = None
    for q in bekend:
        if len(q) >= 5 and haversine(lat, lon, q[3], q[4]) < 150 and 0.65 < m / q[2] < 1.5:
            af = abs(math.log(m / q[2])) + abs(math.log(L / q[1]))
            if best is None or af < best[0]:
                best = af, q[0]
    return best[1] if best else f"Klim naar {h[-1]:.0f} m"


def beschrijf(G, k, namen_op: dict | None = None, bekend=()) -> dict:
    """Een gevonden klim als gegevens voor het scherm: naam, lengte, hoogtemeters en steilste 100 meter. De naam komt
    van een bekende klim, anders van de straat."""
    d, h = profiel(G, k["bogen"])
    q = np.arange(0, d[-1] + 1, 10.0)
    z = np.interp(q, d, h)
    w = min(10, len(z) - 1)
    steil = float(((z[w:] - z[:-w]) / (10.0 * w)).max()) if w else 0.0
    straat: dict = {}
    for b in k["bogen"]:
        r = G.randen[b // 2]
        if r["naam"]:
            straat[r["naam"]] = straat.get(r["naam"], 0) + r["L"] * max(
                0.2, abs(float(r["h"][-1] - r["h"][0])) / r["L"] * 20
            )
    volg = sorted(straat, key=straat.get, reverse=True)
    naam = volg[0] if volg else _zonder_naam(G, k, h, float(d[-1]), bekend)
    if namen_op is not None:
        basis = naam
        if basis in namen_op:
            tweede = next((n for n in volg[1:] if n != basis), None)
            naam = f"{basis} via {tweede}" if tweede else basis
            nr = 2
            while naam in namen_op:
                naam = f"{basis} ({nr})"
                nr += 1
        namen_op[naam] = 1
    return dict(
        naam=naam,
        bogen=[int(b) for b in k["bogen"]],
        L=round(float(d[-1])),
        m=round(float(h[-1] - h[0]), 1),
        pct=round(100 * float(h[-1] - h[0]) / max(float(d[-1]), 1), 1),
        steil=round(100 * steil, 1),
        top=round(float(h[-1])),
    )


# ------------------------------------------------------------------ het net kiezen


def bekende_klimmen(G: Graaf, g: dict) -> list[tuple[str, dict]]:
    """De klimmen uit de bekende rondes (rondes.json) die in dit gebied liggen. Die horen altijd in het net, zodat zo'n ronde
    door dit gebied kan lopen en geen eigen wereld nodig heeft."""
    from . import rondenet, rondes

    uit = []
    for naam, k in rondes.KLIMMEN.items():
        if rondenet.ligt_in(g, k["top"]):
            q = rondes.vind_klim(G, naam)
            if q:
                uit.append((naam, q))
    return uit


def kies_net(G: Graaf, g: dict, ftp: float, bike: Bike) -> tuple[Graaf, dict]:
    """Uit alle wegen een compact net halen: de klimmen die bij het gebied horen, met verbindingen die rondjes geven."""
    klim = zoek_klimmen(G)
    if not klim and g["straal"] < GROOT:
        raise RuntimeError("Hier zijn geen klimmen gevonden. Kies een ander gebied of een grotere omtrek.")
    lo, hi = g["duur"]
    watt = ftp * (1.12 if hi <= 420 else 1.0 if hi <= 1000 else 0.92)
    for k in klim:
        d, h = profiel(G, k["bogen"])
        k["tijd"] = float(training.rijd(d, h, watt, bike)[0][-1])
        kort = max(0.0, math.log(lo / k["tijd"]))
        lang = max(0.0, math.log(k["tijd"] / (1.5 * hi)))
        ruw = np.average(
            [G.randen[b // 2]["mijd"] for b in k["bogen"]], weights=[G.randen[b // 2]["L"] for b in k["bogen"]]
        )
        k["punt"] = (
            math.exp(-1.8 * kort - 1.2 * lang) * min(1.35, (100 * k["m"] / k["L"] / 5) ** 0.5) * math.exp(-0.3 * ruw)
        )
    L = np.array([r["L"] for r in G.randen])
    basis = L * (1 + np.array([r["mijd"] for r in G.randen])) + 12
    budget = g["km"] * 1000
    klim.sort(key=lambda k: -k["punt"])
    net: set[int] = set()
    houd: set = set()
    gekozen = []

    def knopen():
        return {q for e in net for q in (G.randen[e]["a"], G.randen[e]["b"])}

    def voeg(k):
        eigen = {b // 2 for b in k["bogen"]}
        # van de top (en van de voet) naar de rest, liever niet over dezelfde klim terug
        duur = basis.copy()
        duur[list(eigen)] *= 7
        rest = knopen()
        net.update(eigen)
        verbinding: set[int] = set()
        for punt, doel in ((k["voet"], rest), (k["top"], rest or {k["voet"]})):
            if not doel or punt in doel:
                continue
            kosten = duur.copy()
            kosten[list(net - eigen - verbinding)] *= 0.15
            kosten[list(verbinding)] *= 4  # terug over een andere weg dan heen, anders is het geen ronde (15.16)
            dist, terug = G.kortste([punt], kosten)
            doel = [q for q in doel if q in dist]
            if doel:
                verbinding = set(_pad(terug, min(doel, key=dist.get))) - net
                net.update(verbinding)
        houd.update((k["voet"], k["top"]))
        gekozen.append(k)

    if g["straal"] >= GROOT:
        straal = 1000 * g["straal"]
        plat = 1000 * min(g["straal"], g.get("smal", g["straal"])) / straal
        net |= toerlus.wiel(G, basis, L, straal, budget, plat) or _toerlus(G, basis, L, straal, 0.72 * budget, plat)
    if not net and not klim:
        raise RuntimeError("Hier zijn geen klimmen en geen rondes gevonden. Kies een ander gebied.")
    # na de grote ronde blijft er altijd ruimte over voor klimmen: daar draaien de intervaltrainingen op
    budget = max(budget, float(L[list(net)].sum()) + 0.45 * budget)
    vast = bekende_klimmen(G, g) if g["straal"] >= GROOT else []
    for _, q in vast:
        voeg(q)
    if klim and not vast:
        voeg(klim[0])
    while klim and len(gekozen) < 45:
        lengte = float(L[list(net)].sum())
        if lengte > budget:
            break
        kosten = basis.copy()
        kosten[list(net)] *= 0.05
        dist, _ = G.kortste(list(knopen()), kosten)
        beste = None
        for k in klim:
            if any(k is q for q in gekozen):
                continue
            nieuw = sum(L[b // 2] for b in k["bogen"] if b // 2 not in net)
            erbij = nieuw + dist.get(k["voet"], 1e9) + dist.get(k["top"], 1e9)
            if lengte + erbij > 1.25 * budget or nieuw < 0.3 * k["L"]:
                continue
            w = k["punt"] / (erbij + 0.05 * budget)
            if beste is None or w > beste[0]:
                beste = (w, k)
        if not beste or beste[1]["punt"] < 0.04 * klim[0]["punt"]:
            break
        voeg(beste[1])
    _vlakke_lus(G, net, basis, L, budget)
    _ringen(G, net, gekozen, basis, L, budget)
    if g["straal"] >= GROOT:
        blijf = [q for _, q in vast] + klim[:3]
        toerlus.zonder_schakels(G, net, {b // 2 for k in blijf for b in k["bogen"]}, basis, L, budget)
    _rotondes(G, net)
    _terugweg(G, net, basis, L)
    _rotondes(G, net)
    K = G.deel(net, houd)
    bekend = {}  # de lijn van elke bekende klim, van voet naar top: zo vindt rondenet.py hem terug in het net
    for naam, q in vast:
        lijn = [(la, lo) for b in q["bogen"] for lo, la, *_ in zip(*_punten(G, b))]
        bekend[naam] = [[round(float(la), 6), round(float(lo), 6)] for la, lo in lijn]
    return K, dict(regels=REGELS, gevonden=len(klim), gekozen=len(gekozen), watt=round(watt), bekend=bekend)


def _rotondes(G, net: set[int]):
    """Raakt het net een rotonde, dan hoort de hele rotonde erbij. Anders lag vaak alleen de korte kant er, en reed je er
    linksom overheen (tot 15.14)."""
    rond: dict = {}
    for e, r in enumerate(G.randen):
        if r["rond"]:
            for q in (r["a"], r["b"]):
                rond.setdefault(q, []).append(e)
    stapel = [q for e in net if G.randen[e]["rond"] for q in (G.randen[e]["a"], G.randen[e]["b"])]
    gezien = set(stapel)
    while stapel:
        for e in rond.get(stapel.pop(), []):
            net.add(e)
            for q in (G.randen[e]["a"], G.randen[e]["b"]):
                if q not in gezien:
                    gezien.add(q)
                    stapel.append(q)


def _terugweg(G, net: set[int], basis, L):
    """Bij een eenrichtingsweg hoort ook de weg terug, zoals de andere rijbaan van een brede weg. Is die er niet in de buurt,
    dan blijft het zo, en mag je er in het uiterste geval tegenin (wegennet.Net)."""
    for e in sorted(net):
        r = G.randen[e]
        if not r["een"] or r["rond"]:
            continue
        begin, eind = (r["a"], r["b"]) if r["een"] > 0 else (r["b"], r["a"])
        kosten = basis.copy()
        kosten[list(net)] *= 0.3
        dist, terug = G.kortste([eind], kosten, tegen=1e6)
        weg = [q for q in _pad(terug, begin) if q not in net] if dist.get(begin, 1e6) < 1e6 else None
        if weg and float(L[weg].sum()) < 2.5 * r["L"] + 500:
            net.update(weg)


def _toerlus(G, basis, L, straal, budget, plat=1.0) -> set[int]:
    """Voor de lange duurrit (15.13): een grote ronde langs de rand van het gebied en een verbinding of vier door het midden,
    over rustige en zo vlak mogelijke wegen. De klimmen komen daar daarna aan vast. Zo rijd je twee tot drie uur zonder steeds
    dezelfde wegen. Kan een stuk niet (een bergketen of een meer ertussen), dan slaan we dat over."""
    omhoog = np.array([float(np.abs(np.diff(r["h"])).sum()) for r in G.randen])
    kosten = basis + 22 * omhoog  # tien meter klimmen of dalen weegt als 220 m omrijden
    plek = {k: G.xy[k] for r in G.randen for k in (r["a"], r["b"])}
    knoop, Q = list(plek), np.array(list(plek.values()))

    def bij(x, y, ver):
        d = np.hypot(Q[:, 0] - x, Q[:, 1] - y)
        i = int(d.argmin())
        return knoop[i] if d[i] < ver else None

    net: set[int] = set()
    lengte = lambda s: float(sum(L[e] for e in s))

    def verbind(a, b):
        nu = kosten.copy()
        nu[list(net)] *= 2.5  # liever een andere weg dan nog eens dezelfde
        dist, terug = G.kortste([a], nu)
        if b not in dist:
            return
        weg = set(_pad(terug, b))
        recht = math.dist(plek[a], plek[b])
        if lengte(weg) < 2.4 * recht + 1500 and lengte(net | weg) < budget:
            net.update(weg)

    for deel in (0.74, 0.5):
        rand = [
            bij(deel * straal * math.sin(t), deel * straal * plat * math.cos(t), 0.22 * straal)
            for t in np.arange(8) * math.pi / 4
        ]
        for i in range(8):
            if rand[i] is not None and rand[i - 7] is not None:
                verbind(rand[i], rand[i - 7])
        if lengte(net) > 0.3 * budget:
            break
    midden = bij(0, 0, 0.3 * straal)
    for i in (0, 4, 2, 6):
        if midden is not None and rand[i] is not None:
            verbind(midden, rand[i])
    if not net:
        return net
    # alleen het grootste samenhangende deel
    groep: list[set] = []
    for e in net:
        eigen = {G.randen[e]["a"], G.randen[e]["b"]}
        raak = [q for q in groep if q & eigen]
        groep = [q for q in groep if not q & eigen] + [eigen.union(*raak)]
    beste = max(groep, key=lambda q: sum(L[e] for e in net if G.randen[e]["a"] in q))
    return {e for e in net if G.randen[e]["a"] in beste}


def _ringen(G, net, gekozen, basis, L, budget):
    """Doodlopende stukken wegwerken (15.5): vanaf het losse eind een andere weg terug naar het net, zodat je een ronde kunt
    rijden in plaats van om te keren. Kan dat niet en ligt er geen klim, dan vervalt het stuk."""
    klim = {b // 2 for k in gekozen for b in k["bogen"]}
    klaar: set = set()
    for _ in range(80):
        aan: dict = {}
        for e in net:
            for q in {G.randen[e]["a"], G.randen[e]["b"]}:
                aan.setdefault(q, []).append(e)
        los = next((q for q, r in aan.items() if len(r) == 1 and q not in klaar), None)
        if los is None:
            return
        klaar.add(los)
        tak, k = [], los  # de hele doodlopende tak, tot de eerste splitsing
        while len(vrij := [e for e in aan[k] if e not in tak]) == 1 and (k == los or len(aan[k]) == 2):
            tak.append(vrij[0])
            r = G.randen[vrij[0]]
            k = r["b"] if r["a"] == k else r["a"]
        lang = float(L[tak].sum())
        kosten = basis.copy()
        kosten[list(net)] *= 0.3
        kosten[tak] = 1e7
        dist, terug = G.kortste([los], kosten)
        doel = [q for q in aan if q in dist and q != los and not all(e in tak for e in aan[q])]
        if doel:
            weg = set(_pad(terug, min(doel, key=dist.get))) - net
            erbij = float(L[list(weg)].sum())
            if weg and erbij < 900 + 1.6 * lang and L[list(net)].sum() + erbij < 1.5 * budget:
                net |= weg
                continue
        if not klim & set(tak):
            net -= set(tak)


def _vlakke_lus(G, net, basis, L, budget):
    """Om in te rijden en uit te rusten: is er weinig vlakke weg, dan een lus erbij."""
    pct = np.array([abs(r["h"][-1] - r["h"][0]) / r["L"] for r in G.randen])
    vlak = lambda s: float(sum(L[e] for e in s if pct[e] < 0.018))
    for _ in range(3):
        if vlak(net) > 5500 or L[list(net)].sum() > 1.35 * budget:
            return
        kosten = basis * (1 + 25 * pct)
        start = list({q for e in net for q in (G.randen[e]["a"], G.randen[e]["b"])})
        eigen = kosten.copy()
        eigen[list(net)] *= 0.2
        dist, terug = G.kortste(start, eigen)
        ver = [k for k, d in dist.items() if 1100 < d < 3200]
        if not ver:
            return
        x = max(ver, key=dist.get)
        heen = _pad(terug, x)
        kosten[list(net | set(heen))] *= 6
        dist, terug = G.kortste([x], kosten)
        doel = min((k for k in start if k in dist), key=dist.get)
        net.update(heen)
        net.update(_pad(terug, doel))


# ------------------------------------------------------------------ bouwroute


def bouwroute(G: Graaf) -> list[int]:
    """Bogen in de volgorde waarin je elke weg minstens één keer rijdt, met zo weinig mogelijk dubbel (postbodeprobleem)."""
    L = np.array([r["L"] for r in G.randen])
    N = G.buren()
    oneven = [k for k, v in N.items() if len(v) % 2]
    extra: list[int] = []
    if len(oneven) > 2:
        zoek = {k: G.kortste([k], L) for k in oneven}
        paren = sorted(
            (zoek[a][0].get(b, 1e12), i, j) for i, a in enumerate(oneven) for j, b in enumerate(oneven) if i < j
        )
        # begin gretig, verbeter daarna door paren om te wisselen; twee knopen mogen begin en eind blijven
        vrij, koppel = set(range(len(oneven))), []
        for w, i, j in paren:
            if i in vrij and j in vrij:
                koppel.append((i, j))
                vrij -= {i, j}
        D = lambda i, j: zoek[oneven[i]][0].get(oneven[j], 1e12)
        beter = True
        while beter:
            beter = False
            for p in range(len(koppel)):
                for q in range(p):
                    (a, b), (c, d) = koppel[p], koppel[q]
                    nu = D(a, b) + D(c, d)
                    for x, y in (((a, c), (b, d)), ((a, d), (b, c))):
                        if D(*x) + D(*y) < nu - 1e-6:
                            koppel[p], koppel[q], beter = x, y, True
                            nu = D(*x) + D(*y)
                            (a, b), (c, d) = x, y
        koppel.remove(max(koppel, key=lambda k: D(*k)))
        for i, j in koppel:
            extra += _pad(zoek[oneven[i]][1], oneven[j])
    aan: dict = {}
    for nr, e in enumerate([*range(len(G.randen)), *extra]):
        r = G.randen[e]
        aan.setdefault(r["a"], []).append((nr, 2 * e))
        if r["a"] != r["b"]:
            aan.setdefault(r["b"], []).append((nr, 2 * e + 1))
    start = next((k for k, v in aan.items() if len(v) % 2), next(iter(aan)))
    gebruikt = set()
    stapel, uit = [(start, None)], []
    eind = lambda b: G.randen[b // 2]["a"] if b & 1 else G.randen[b // 2]["b"]
    while stapel:
        k, via = stapel[-1]
        vrij = [q for q in aan.get(k, []) if q[0] not in gebruikt]
        if vrij:
            # niet omkeren als het anders kan
            nr, b = min(vrij, key=lambda q: (via is not None and q[1] == via ^ 1, q[0]))
            gebruikt.add(nr)
            stapel.append((eind(b), b))
        else:
            stapel.pop()
            if via is not None:
                uit.append(via)
    return uit[::-1]


def _punten(G, b):
    """(lon, lat, hoogte, afstand) langs een boog: elk knikpunt plus elke STAP meter."""
    r = G.randen[b // 2]
    P = np.array([G.xy[k] for k in r["pts"]])
    s = np.r_[0, np.cumsum(np.hypot(*np.diff(P, axis=0).T))]
    q = np.unique(np.round(np.concatenate([s, np.linspace(0, s[-1], len(r["h"]))]), 3))
    q[-1] = s[-1]
    q = q[np.r_[True, np.diff(q) > 0.4]]
    if q[-1] < s[-1] - 1e-6:
        q = np.r_[q[:-1], s[-1]] if len(q) > 1 else np.r_[q, s[-1]]
    lon, lat = G.lonlat(np.interp(q, s, P[:, 0]), np.interp(q, s, P[:, 1]))
    h = np.interp(q, np.linspace(0, s[-1], len(r["h"])), r["h"])
    return (lon, lat, h)[:3] if not b & 1 else (lon[::-1], lat[::-1], h[::-1])


def lijn_route(naam: str, lijn: dict) -> Route:
    """De bouwroute als Route, met precies de bewaarde punten en hoogtes (niet nog eens gladgestreken)."""
    rt = Route(naam, lijn["lat"], lijn["lon"], lijn["h"])
    rt.ele = np.asarray(lijn["h"], float)
    rt.vast = True
    return rt


def maak_net(G: Graaf, g: dict, info: dict, bron: str) -> tuple[dict, Route]:
    """Wegennet, klimmen en bouwroute als gegevens om te bewaren, plus de route zelf."""
    tour = bouwroute(G)
    lon, lat, h, grens = [], [], [], [0]
    for b in tour:
        lo, la, z = _punten(G, b)
        begin = 1 if lon else 0
        lon += lo[begin:].tolist()
        lat += la[begin:].tolist()
        h += z[begin:].tolist()
        grens.append(len(lon) - 1)
    lijn = dict(lat=np.round(lat, 7).tolist(), lon=np.round(lon, 7).tolist(), h=np.round(h, 2).tolist())
    rt = lijn_route(g["naam"], lijn)
    eerste: dict = {}
    for i, b in enumerate(tour):
        if b // 2 not in eerste:
            eerste[b // 2] = [round(float(rt.dist[grens[i]]), 2), round(float(rt.dist[grens[i + 1]]), 2), int(b & 1)]
    nr = {k: i for i, k in enumerate(G.h)}
    randen = []
    for e, r in enumerate(G.randen):
        lo, la, _ = _punten(G, 2 * e)
        randen.append(
            dict(
                a=nr[r["a"]],
                b=nr[r["b"]],
                L=round(r["L"], 2),
                h=np.round(r["h"], 2).tolist(),
                p=np.round(np.stack([lo, la], 1), 7).tolist(),
                naam=r["naam"],
                ruw=round(r["ruw"], 2),
                een=r["een"],
                rond=int(r["rond"]),
                tour=eerste[e],
            )
        )
    namen: dict = {}
    klimmen = [
        beschrijf(G, k, namen, g.get("klimmen", ()))
        for k in zoek_klimmen(G, min_hoogte=min(14.0, 0.55 * max(info.get("top", 40), 20)))
    ]
    data = dict(
        versie=VERSIE,
        id=g["id"],
        naam=g["naam"],
        bron=bron,
        randen=randen,
        klimmen=klimmen,
        lijn=lijn,
        lengte=round(sum(r["L"] for r in G.randen)),
        bouwlengte=round(rt.length),
        info=info,
        gemaakt=time.time(),
    )
    return data, rt


def in_kaart(
    g: dict, dem, ftp: float, bike: Bike, els=None, cache=None, voortgang=lambda t, f: None
) -> tuple[dict, Route]:
    """Brengt een gebied in kaart: wegen ophalen, hoogte meten, klimmen zoeken en het wegennet kiezen. -> (inhoud van
    net.json, route die de bouwer aflegt). `els` en `dem` zijn te vervangen in een test."""
    voortgang("Wegen ophalen", 0.0)
    els = els if els is not None else wegen_ophalen(g, cache, melding=lambda t: voortgang(t, 0.0))
    G = Graaf.uit_osm(els, g["lat"], g["lon"]).grootste()
    voortgang(f"Hoogte van {len(G.randen)} wegen", 0.3)
    G = G.hoogtes(dem).knikken(dem)
    voortgang("Klimmen zoeken", 0.6)
    K, info = kies_net(G, g, ftp, bike)
    K = K.hoogtes(dem).knikken(dem)
    voortgang("Bouwroute maken", 0.9)
    return maak_net(K, g, info, getattr(dem, "bron", "onbekend"))


# ------------------------------------------------------------------ opslag en bouwen


def _map(slug: str) -> Path:
    return config.library() / "routes" / slug


def fietser() -> tuple[float, Bike]:
    """FTP en fietsmodel uit de instellingen."""
    from app.server import active_bike, fiets_kg

    sh = config.shared()
    b = active_bike(sh)
    return float(sh["athlete"]["ftp"]), Bike(
        rider_kg=float(sh["athlete"]["weight"]), bike_kg=fiets_kg(sh, b), cda=float(b["cda"])
    )


def aanmaken(g: dict) -> str:
    """Gebied klaarzetten om te bouwen: alleen de omschrijving, het zware werk doet de bouwer."""
    slug = slug_van(g["id"])
    d = _map(slug)
    d.mkdir(parents=True, exist_ok=True)
    config.write_json(d / "gebied.json", g)
    m = config.read_json_retry(d / "meta.json", {})
    m.update(name=g["naam"], gebied=g["id"], created=m.get("created") or time.time())
    config.write_json(d / "meta.json", m)
    return slug


def is_gebied(slug: str) -> bool:
    return (_map(slug) / "gebied.json").is_file()


def osm_elementen(slug: str) -> list | None:
    """Kaartgegevens van deze route, of van het gebied waar deze rit doorheen gaat, als de bouwer ze al heeft opgehaald."""
    if not is_rit(slug):
        return (config.read_json_retry(_map(slug) / "osm3d.json", None) or {}).get("elements")
    rit = config.read_json_retry(_map(slug) / "rit.json", {})
    return (config.read_json_retry(_map(rit.get("gebied", "-")) / "osm3d.json", None) or {}).get("elements")


def net_pad(slug: str) -> Path:
    """Het wegennet waar je nu mee rijdt. Een gebouwde wereld heeft sinds 15.17 zijn eigen kopie (pipeline.py), want tijdens
    het opnieuw bouwen is er al een nieuw net terwijl de oude wereld er nog staat. Anders het laatst gemeten net."""
    w = config.library() / "worlds" / slug
    eigen = w / "net.json"
    return eigen if eigen.is_file() and (w / "world.json").is_file() else _map(slug) / "net.json"


def net_van(slug: str) -> dict | None:
    """Het wegennet om mee te rijden en trainingen mee te zoeken (zie net_pad)."""
    return _lees_net(net_pad(slug))


def gemeten_net(slug: str) -> dict | None:
    """Het laatst gemeten wegennet: daar wordt de volgende wereld mee gebouwd."""
    return _lees_net(_map(slug) / "net.json")


def _lees_net(p: Path) -> dict | None:
    n = config.read_json_retry(p, None)
    return n if n and n.get("versie") == VERSIE else None


def vergeet_net(slug: str):
    """Het gemeten net weghalen, zodat het gebied opnieuw gemeten wordt. Staat er een wereld van voor 15.17, dan krijgt die
    eerst zijn eigen kopie; anders kun je er niet meer in trainen tot de nieuwe klaar is."""
    p, w = _map(slug) / "net.json", config.library() / "worlds" / slug
    if not p.is_file():
        return
    if (w / "world.json").is_file() and not (w / "net.json").is_file() and _hoort_bij(p, w):
        shutil.copyfile(p, w / "net.json")
    p.unlink(missing_ok=True)


def _hoort_bij(net: Path, wereld: Path) -> bool:
    """Is deze wereld met dit net gebouwd? Een net van na de wereld hoort bij de volgende."""
    return (_lees_net(net) or {}).get("gemaakt", 0) <= (wereld / "world.json").stat().st_mtime


def bouw_route(slug: str) -> Route:
    net = gemeten_net(slug)
    return lijn_route(net["naam"], net["lijn"])


def voorbereiden(slug: str, voortgang=lambda t, f: None, dem=None, els=None):
    """Vóór het bouwen: is het gebied nog niet in kaart gebracht, doe dat dan nu."""
    if not is_gebied(slug) or (gemeten_net(slug) and (_map(slug) / "route.gpx").is_file()):
        return
    from .dem import Hoogtemodel

    d = _map(slug)
    g = json.loads((d / "gebied.json").read_text("utf-8"))
    dem = dem or Hoogtemodel(config.image_cache() / "dem")
    ftp, bike = fietser()
    net, rt = in_kaart(g, dem, ftp, bike, els=els, cache=d / "wegen.json", voortgang=voortgang)
    (d / "route.gpx").write_text(rt.to_gpx(), "utf-8")
    config.write_json(d / "net.json", net)
    from .elevation import VERSION

    m = config.read_json_retry(d / "meta.json", {})
    m.update(
        name=g["naam"],
        length=rt.length,
        climb=round(float(np.maximum(0, np.diff(rt.ele)).sum())),
        elevation={"versie": VERSION, "bron": net["bron"]},
    )
    config.write_json(d / "meta.json", m)
    print(f"Gebied {g['naam']}: {len(net['klimmen'])} klimmen, {net['lengte'] / 1000:.1f} km weg ({net['bron']})")


# ------------------------------------------------------------------ een rit door het gebied


def rit_lijn(net: dict, wereld: dict, stukken: list) -> dict:
    """Stukken [(boog, s0, s1, blok)] -> punten elke 2 m in de gebouwde wereld.

    x, y, z = plek; b = afstand op de bouwroute (voor wegbreedte, kleur en bebouwing); grens = [(blok, begin in m)]."""
    R = wereld["route"]
    X, Y, Z = (np.asarray(R[k], float) for k in "xyz")
    basis = np.arange(len(X)) * float(R["step"])
    basis[-1] = wereld["length"]
    lijn, grens = [], []  # lijn: [x, y, z, b]
    vorige = None
    zijwaarts = None  # na omkeren: terug naar het midden van de weg
    for boog, s0, s1, blok in stukken:
        r = net["randen"][boog // 2]
        d0, d1, om = r["tour"]
        u = np.linspace(s0, s1, max(2, int(math.ceil((s1 - s0) / 2.0)) + 1))
        langs = u if not boog & 1 else r["L"] - u
        t = langs / r["L"]
        b = d1 - t * (d1 - d0) if om else d0 + t * (d1 - d0)
        P = np.stack([np.interp(b, basis, q) for q in (X, Y, Z)] + [b], 1)
        if vorige is not None and vorige == boog ^ 1 and len(lijn) > 3:
            # omkeren: een halve cirkel naar links
            p = np.array(lijn[-1])
            f = p[[0, 2]] - np.array(lijn[-3])[[0, 2]]
            f /= max(1e-6, float(np.hypot(*f)))
            links = np.array([f[1], -f[0]])
            for a in (0.33, 0.67):
                q = p[[0, 2]] + links * 1.5 * (1 - math.cos(a * math.pi)) + f * 1.5 * math.sin(a * math.pi)
                lijn.append([q[0], p[1], q[1], p[3]])
            zijwaarts = links * 3.0
        if zijwaarts is not None:
            af = np.r_[0, np.cumsum(np.hypot(*np.diff(P[:, [0, 2]], axis=0).T))]
            w = np.clip(1 - af / 16, 0, 1)
            P[:, [0, 2]] += zijwaarts * (w * w * (3 - 2 * w))[:, None]
            zijwaarts = None
        if not grens or grens[-1][0] != blok:
            grens.append([int(blok), len(lijn) if not lijn else len(lijn) - 1])
        lijn += P[1 if lijn and vorige != boog ^ 1 else 0 :].tolist()
        vorige = boog
    A = np.array(lijn)
    s = np.r_[0, np.cumsum(np.hypot(*np.diff(A[:, [0, 2]], axis=0).T))]
    houd = np.r_[True, np.diff(s) > 0.02]
    L = float(s[-1])
    q = np.arange(0, L, 2.0)
    if L - q[-1] > 0.05:
        q = np.r_[q, L]
    x, y, z = (np.interp(q, s[houd], A[houd, i]) for i in range(3))
    x, z = vloeiend.route(x, z, 2.0, straal=5.0)  # op een kruising rijd je een bocht, geen hoek
    # b niet interpoleren over een sprong tussen twee wegen
    dicht = np.clip(np.searchsorted(s, q), 1, len(s) - 1)
    dicht = np.where(np.abs(s[dicht - 1] - q) < np.abs(s[dicht] - q), dicht - 1, dicht)
    return dict(step=2, length=L, x=x, y=y, z=z, b=A[dicht, 3], grens=[[b, round(float(s[i]), 1)] for b, i in grens])


def stuk_punten(net: dict, stukken: list):
    """Per stuk van een rit de punten uit het wegennet -> (blok, lat, lon, hoogte)."""
    n = training.Net(net)
    for boog, s0, s1, blok in stukken:
        r = net["randen"][boog // 2]
        P = np.array(r["p"])[:: -1 if boog & 1 else 1]
        s = np.r_[0, np.cumsum(haversine(P[:-1, 1], P[:-1, 0], P[1:, 1], P[1:, 0]))]
        s *= r["L"] / max(s[-1], 1e-6)
        q = np.unique(np.r_[s0, s[(s > s0) & (s < s1)], s1])
        d, z = n.profiel(boog)
        yield blok, np.interp(q, s, P[:, 1]), np.interp(q, s, P[:, 0]), np.interp(q, d, z)


def rit_kaart(net: dict, stukken: list) -> list[dict]:
    """De rit om op een kaart te tekenen: per blok [[lat, lon], ...], zonder punten die er niet toe doen (binnen 4 m)."""
    from shapely.geometry import LineString

    uit = []
    for blok, la, lo, _ in stuk_punten(net, stukken):
        if not uit or uit[-1]["blok"] != blok:
            uit.append(dict(blok=blok, p=[]))
        uit[-1]["p"] += np.stack([lo, la], 1).tolist()
    for q in uit:
        P = np.array(q["p"])
        k = np.array([math.cos(math.radians(P[0, 1])), 1.0]) * 111320
        if len(P) > 1:
            P = np.array(LineString(P * k).simplify(4.0).coords) / k
        q["p"] = [[round(float(la), 5), round(float(lo), 5)] for lo, la in P]
    return uit


def past(slug: str, net: dict) -> bool:
    """Hoort deze bewaarde rit bij dit wegennet? De nummers van de wegen in een rit kloppen alleen met het net waar hij uit
    komt. Ritten van voor 15.17 weten niet welk net dat was; dan telt de datum."""
    rit, meta = (config.read_json_retry(_map(slug) / f, {}) for f in ("rit.json", "meta.json"))
    gemaakt = net.get("gemaakt", 0)
    return rit["net"] == gemaakt if "net" in rit else meta.get("created", math.inf) >= gemaakt


def rit_bewaren(basis: str, rit: dict) -> str:
    """Rit als route in de bibliotheek zetten. De GPX (uit het wegennet) is voor de lijst en voor export.

    Staat dezelfde training er al, maar uit een ouder wegennet, dan komt deze op zijn plek: de oude is niet meer te rijden."""
    net = net_van(rit["gebied"])
    rit = {**rit, "net": net.get("gemaakt", 0)}
    slug, k = basis, 2
    while _map(slug).exists():
        oud = config.read_json_retry(_map(slug) / "rit.json", {})
        if all(oud.get(q) == rit[q] for q in ("gebied", "workout")):
            if not past(slug, net):
                break
            if oud.get("stukken") == json.loads(json.dumps(rit["stukken"])):
                return slug  # precies deze rit staat er al
        slug = f"{basis}-{k}"
        k += 1
    lat, lon, h = [], [], []
    for _, la, lo, z in stuk_punten(net, rit["stukken"]):
        lat, lon, h = lat + la.tolist(), lon + lo.tolist(), h + z.tolist()
    ver = np.r_[True, haversine(np.array(lat[:-1]), np.array(lon[:-1]), np.array(lat[1:]), np.array(lon[1:])) > 0.3]
    rt = Route(rit["naam"], np.array(lat)[ver], np.array(lon)[ver], np.array(h)[ver])
    d = _map(slug)
    d.mkdir(parents=True, exist_ok=True)
    (d / "route.gpx").write_text(rt.to_gpx(), "utf-8")
    config.write_json(d / "rit.json", rit)
    meta = dict(name=rit["naam"], length=rit["lengte"], climb=rit["stijging"], rit=rit["gebied"], created=time.time())
    config.write_json(d / "meta.json", meta)
    return slug


@lru_cache(maxsize=2)
def _weglijn(gebied: str, stempel):
    """Wat een rit van de gebouwde wereld nodig heeft: de lijn van de bouwroute, de lengte en waar het ligt."""
    w = json.loads((config.library() / "worlds" / gebied / "world.json").read_text("utf-8"))
    R = w["route"]
    return dict(origin=w["origin"], length=w["length"], route={k: R[k] for k in ("x", "y", "z", "step")})


def uitlijnen(rit: dict, net: dict | None = None) -> tuple[dict, dict, list[dict]]:
    """(wereld, lijn, blokken) van een rit: waar hij in de gebouwde wereld ligt, en per blok van en tot in meters."""
    ws = config.library() / "worlds" / rit["gebied"] / "world.json"
    wereld = _weglijn(rit["gebied"], ws.stat().st_mtime_ns)
    net = net or net_van(rit["gebied"])
    lijn = rit_lijn(net, wereld, rit["stukken"])
    blokken = []
    g = {b: s for b, s in lijn["grens"]}
    volg = [*sorted(g.values()), lijn["length"]]
    for deel, (b, s) in zip(rit["delen"], sorted(g.items(), key=lambda q: q[1])):
        blokken.append({**deel, "van": s, "tot": round(volg[volg.index(s) + 1], 1)})
    return wereld, lijn, blokken


@lru_cache(maxsize=3)
def _rit(slug: str, stempel):
    rit = json.loads((_map(slug) / "rit.json").read_text("utf-8"))
    return rit, *uitlijnen(rit)


def aansluiten(oud: dict, nieuw: dict, d: float):
    """De route verandert terwijl je op d meter rijdt. Het begin is dezelfde weg, maar de punten kunnen daar een halve meter
    verschoven liggen. Rond de fietser blijft de oude lijn staan; tussen 30 en 110 m verderop loopt hij over in de nieuwe."""
    n = min(len(oud["x"]), len(nieuw["x"]))
    w = np.clip((np.arange(n) * 2.0 - d - 30) / 80, 0, 1)
    for k in "xyz":
        a, b = np.asarray(oud[k][:n], float), np.array(nieuw[k], float)
        if np.abs(a - b[:n])[w < 1].max(initial=0) < 2.0:
            b[:n] = np.where(w >= 1, b[:n], a * (1 - w) + b[:n] * w)
        nieuw[k] = b


def voor_speler(rit: dict, lijn: dict, blokken: list[dict]) -> dict:
    """De rit zoals de browser hem nodig heeft (W.rit)."""
    return dict(
        naam=rit["naam"],
        step=lijn["step"],
        length=lijn["length"],
        x=[round(float(q), 2) for q in lijn["x"]],
        y=[round(float(q), 4) for q in lijn["y"]],
        z=[round(float(q), 2) for q in lijn["z"]],
        b=[round(float(q), 1) for q in lijn["b"]],
        blokken=[
            {k: b.get(k) for k in ("soort", "naam", "van", "tot", "doel", "duur", "watt", "kracht")}
            for b in blokken
            if rit.get("workout")
        ],
        # een bekende ronde heeft geen blokken, maar wel klimmen met een naam (rondenet.py)
        klimmen=[{k: b.get(k) for k in ("naam", "van", "tot")} for b in blokken if b["soort"] == "klim"],
    )


def is_rit(slug: str) -> bool:
    return (_map(slug) / "rit.json").is_file()


def rit_data(slug: str):
    """(rit, wereld van het gebied, lijn, blokken). Wordt opnieuw berekend als het gebied opnieuw is gebouwd."""
    from . import pipeline

    d = _map(slug)
    rit = json.loads((d / "rit.json").read_text("utf-8"))
    pipeline.afmaken(rit["gebied"])
    ws = config.library() / "worlds" / rit["gebied"] / "world.json"
    if not ws.is_file():
        raise FileNotFoundError("Het gebied van deze training is nog niet gebouwd")
    pad = net_pad(rit["gebied"])
    net = _lees_net(pad)
    if not net or (pad.parent != ws.parent and not _hoort_bij(pad, ws.parent)):
        raise FileNotFoundError("Dit gebied wordt opnieuw gebouwd. Als dat klaar is, kun je er weer in rijden.")
    if not past(slug, net):  # andere wegen en klimmen: de rit past niet meer
        raise FileNotFoundError("Dit gebied is opnieuw gemeten. Kies de training opnieuw bij Trainen.")
    return _rit(slug, (ws.stat().st_mtime_ns, pad.stat().st_mtime_ns, (d / "rit.json").stat().st_mtime_ns))


def rit_route(slug: str) -> Route:
    """De rit als route met exact de weghoogte uit de wereld, voor trainer, dashboard en FIT-bestand."""
    rit, wereld, lijn, _ = rit_data(slug)
    return lijn_als_route(rit, wereld, lijn)


def lijn_als_route(rit: dict, wereld: dict, lijn: dict) -> Route:
    """Maakt van de lijn door de gebouwde wereld een Route voor de trainer. De hoogte komt uit de wereld, zodat je voelt
    wat je ziet."""
    o = wereld["origin"]
    k = math.radians(1) * R_EARTH
    d = np.minimum(np.arange(len(lijn["x"])) * 2.0, lijn["length"])
    d[-1] = lijn["length"]
    lat = o["lat"] - lijn["z"] / k
    lon = o["lon"] + lijn["x"] / (k * math.cos(math.radians(o["lat"])))
    rt = Route(rit["naam"], lat, lon, lijn["y"] + o["ele"])
    rt.dist = d
    rt.ele = lijn["y"] + o["ele"]
    glad = np.convolve(np.pad(rt.ele, 3, mode="edge"), np.ones(7) / 7, mode="valid")
    rt.grade = np.clip(np.gradient(glad, d), -0.25, 0.25)
    rt.is_world = True
    return rt


__all__ = ["GEBIEDEN", "in_kaart", "voorbereiden", "rit_data", "rit_route", "haversine"]
