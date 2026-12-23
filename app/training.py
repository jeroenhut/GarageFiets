"""Trainingsritten: een workout (.zwo) omzetten in een rit door een gebied, met elk interval op een klim.

1. `blokken(workout)`   workout -> inrijden, intervallen, rust, uitrijden (en welk soort interval het is)
2. `rijd(...)`          hoe lang duurt een stuk weg bij zoveel watt? Zelfde fietsmodel als de rit zelf (physics.py)
3. `Net`                het wegennet van een gebied (gemaakt door app3d/gebied.py), met de klimmen erin
4. `ontwerp(...)`       kies per interval een klim die past, met wegen ertussen die de rust vullen
5. `raming(...)`        welk gebied past bij deze workout, en waarom
6. `Plan`               tijdens de rit: welk blok hoort bij deze plek op de weg

Een interval zit vast aan de weg: het begint aan de voet en eindigt op de top. Duurt de klim 4:40 in plaats van 5:00, dan
is dat zo. Zo rijd je nooit met je sprint een afdaling in.
"""

from __future__ import annotations

import heapq
import itertools
import math
from dataclasses import asdict, dataclass, field

import numpy as np

from .physics import A_LAT, G, Bike

HARD = 0.76  # vanaf dit deel van FTP telt een stap als interval
KORT = 46  # s: stappen tot en met deze duur (30/30, 40/20) horen samen bij één blok
SOORTEN = {  # ondergrens (deel van FTP) -> (sleutel, naam)
    1.06: ("maximaal", "maximaal (VO2max)"),
    0.90: ("omslag", "rond het omslagpunt"),
    HARD: ("tempo", "tempo"),
}


# ------------------------------------------------------------------ 1. de workout


@dataclass
class Blok:
    soort: str  # inrijden, interval, rust, uitrijden
    duur: float  # seconden volgens de workout
    frac: float  # gemiddeld deel van FTP
    van: float  # begin in de workout (s)
    kracht: str = ""  # bij een interval: maximaal, omslag of tempo
    hard: float = 0.0  # deel van FTP van alleen de harde stappen
    label: str = ""

    def dict(self):
        return asdict(self)


def soort_van(frac: float) -> str:
    return next((k for grens, (k, _) in SOORTEN.items() if frac >= grens), "tempo")


def blokken(wk) -> list[Blok]:
    """Stappen samenvoegen tot blokken. Korte wisselingen (30/30) vormen samen één interval, want zo rijd je ze op een klim."""
    stap, t = [], 0.0
    for s in wk.steps:
        alles = s.free and "alles" in (s.label or "").lower()
        p = 1.2 if alles else 0.6 if s.free else (s.start + s.end) / 2
        stap.append([t, s.duration, p, p >= HARD])
        t += s.duration
    # aaneengesloten harde of rustige stukken
    runs = []
    for van, duur, p, hard in stap:
        if runs and runs[-1][3] == hard:
            r = runs[-1]
            r[2] = (r[2] * r[1] + p * duur) / max(r[1] + duur, 1e-9)
            r[1] += duur
        else:
            runs.append([van, duur, p, hard, p if hard else 0.0])
    # korte rust tussen korte inspanningen hoort bij het interval
    i = 1
    while i < len(runs) - 1:
        a, b, c = runs[i - 1 : i + 2]
        kort = lambda r: r[1] <= KORT or len(r) > 5
        if not b[3] and b[1] <= KORT and kort(a) and kort(c):
            duur = a[1] + b[1] + c[1]
            hard = (a[4] * a[1] + c[4] * c[1]) / (a[1] + c[1])
            runs[i - 1 : i + 2] = [[a[0], duur, (a[2] * a[1] + b[2] * b[1] + c[2] * c[1]) / duur, True, hard, "reeks"]]
        else:
            i += 1
    uit = []
    for r in runs:
        van, duur, p, hard = r[:4]
        if hard:
            h = r[4] or p
            uit.append(Blok("interval", duur, p, van, soort_van(h), h, "reeks" if len(r) > 5 else ""))
        else:
            uit.append(Blok("rust", duur, p, van))
    if uit and uit[0].soort == "rust":
        uit[0].soort = "inrijden"
    if len(uit) > 1 and uit[-1].soort == "rust":
        uit[-1].soort = "uitrijden"
    if len(uit) == 1 and uit[0].soort == "inrijden":  # nergens hard: een duurtraining of herstelrit
        uit[0].soort = "duur"
    return uit


def samenvatting(bl: list[Blok]) -> str:
    """'5 x 4 min maximaal (112% FTP), 4 min rust' in gewone woorden."""
    iv = [b for b in bl if b.soort == "interval"]
    if not iv:
        b = bl[0] if bl else None
        return (
            f"{'Herstelrit' if b.frac < 0.56 else 'Duurrit'} op gemiddeld {100 * b.frac:.0f}%" if b else "Lege training"
        )
    groepen: list[list[Blok]] = []
    for b in iv:
        if groepen and abs(groepen[-1][0].duur - b.duur) < 0.08 * b.duur + 5 and groepen[-1][0].kracht == b.kracht:
            groepen[-1].append(b)
        else:
            groepen.append([b])
    delen = []
    for g in groepen:
        naam = next(n for k, n in SOORTEN.values() if k == g[0].kracht)
        pct = round(100 * sum(b.hard for b in g) / len(g))
        reeks = ", korte wisselingen" if g[0].label == "reeks" else ""
        delen.append(f"{len(g)} x {tijd(g[0].duur)} {naam} op {pct}%{reeks}")
    rust = [b.duur for b in bl if b.soort == "rust"]
    return " en ".join(delen) + (f", met {tijd(float(np.median(rust)))} rust" if rust else "")


def tijd(s: float) -> str:
    s = int(round(s))
    if s < 60:
        return f"{s} s"
    m, r = divmod(s, 60)
    return f"{m} min" if r == 0 else f"{m}:{r:02d} min"


# ------------------------------------------------------------------ 2. rijden


def rijd(d, h, watt, bike: Bike, v0: float = 6.0, vmax=None, crr=None):
    """Tijd (s) en snelheid (m/s) op elk punt van een profiel. watt en crr mogen per stukje verschillen."""
    n = len(d)
    t, v = np.zeros(n), np.zeros(n)
    v[0] = max(1.0, v0)
    m = bike.mass
    ps = np.broadcast_to(np.asarray(watt, float), (n,))
    cs = np.broadcast_to(np.asarray(bike.crr if crr is None else crr, float), (n,))
    k_lucht = 0.5 * bike.rho * bike.cda
    for i in range(n - 1):
        ds = float(d[i + 1] - d[i])
        u = float(v[i])
        if ds <= 0:
            t[i + 1], v[i + 1] = t[i], u
            continue
        helling = (h[i + 1] - h[i]) / ds
        c = math.sqrt(1 + helling * helling)
        weer = m * G * (helling + cs[i]) / c
        rest, dt = ds, 0.0
        while rest > 1e-6:
            stuk = min(rest, max(0.5, u * 0.7))
            f = ps[i] * bike.drivetrain / max(u, 1.0) - weer - k_lucht * u * u
            u2 = max(0.8, math.sqrt(max(0.0, u * u + 2 * f / (m + 1) * stuk)))
            if vmax is not None:
                u2 = min(u2, float(vmax[i + 1]))
            u2 = min(u2, 25.0)
            dt += 2 * stuk / (u + u2)
            u, rest = u2, rest - stuk
        t[i + 1], v[i + 1] = t[i] + dt, u
    return t, v


def klim_ruw(lengte: float, stijging: float, watt: float, bike: Bike) -> float:
    """Klimtijd (s) uit alleen lengte en hoogteverschil. Goed genoeg voor advies, vóór een gebied in kaart is gebracht."""
    return lengte / max(0.8, steady_kort(watt, stijging / max(lengte, 1.0), bike))


# ------------------------------------------------------------------ 3. het wegennet


class Net:
    """Wegennet van een gebied. Rand e heeft twee rijrichtingen ('bogen'): 2e van a naar b, 2e+1 terug."""

    def __init__(self, data: dict):
        self.data = data
        self.randen = data["randen"]
        self.klimmen = data["klimmen"]
        self.n = 2 * len(self.randen)
        self.uit: dict[int, list[int]] = {}
        self.inn: dict[int, list[int]] = {}
        for b in range(self.n):
            self.uit.setdefault(self.kop(b), []).append(b)
            self.inn.setdefault(self.eind(b), []).append(b)
        self._tijd: dict = {}
        self._zoek: dict = {}

    def kop(self, b):
        r = self.randen[b // 2]
        return r["b"] if b & 1 else r["a"]

    def eind(self, b):
        r = self.randen[b // 2]
        return r["a"] if b & 1 else r["b"]

    def lengte(self, b):
        return self.randen[b // 2]["L"]

    def profiel(self, b, s0: float = 0.0, s1: float | None = None):
        """(afstanden, hoogtes) langs een boog, van s0 tot s1 meter."""
        r = self.randen[b // 2]
        h = np.asarray(r["h"], float)
        d = np.linspace(0, r["L"], len(h))
        if b & 1:
            h = h[::-1]
        s1 = r["L"] if s1 is None else s1
        if s0 <= 0 and s1 >= r["L"]:
            return d, h
        q = np.unique(np.concatenate([[s0], d[(d > s0) & (d < s1)], [s1]]))
        return q, np.interp(q, d, h)

    def stijging(self, b):
        h = self.profiel(b)[1]
        return float(np.maximum(0, np.diff(h)).sum())

    def crr(self, b, bike):
        return bike.crr * float(self.randen[b // 2].get("ruw", 1.0))

    def tijden(self, watt: float, bike: Bike) -> np.ndarray:
        """Rijtijd per boog bij een vast vermogen (los van wat ervoor kwam; `simuleer` rekent het straks precies)."""
        sleutel = (round(watt / 5) * 5, round(bike.mass), bike.cda)
        if sleutel not in self._tijd:
            uit = np.zeros(self.n)
            for b in range(self.n):
                d, h = self.profiel(b)
                pct = (h[-1] - h[0]) / max(d[-1], 1.0)
                v0 = min(13.0, steady_kort(sleutel[0], pct, bike))
                uit[b] = rijd(d, h, sleutel[0], bike, v0, np.full(len(d), 15.0), self.crr(b, bike))[0][-1]
            self._tijd[sleutel] = uit
        return self._tijd[sleutel]

    KEER = 35.0  # s straf voor omkeren op de weg

    def zoek(self, boog: int, watt: float, bike: Bike, terug: bool = False):
        """Snelste tijden vanaf het eind van `boog` (of, terug=True, tot het begin ervan) naar alle andere bogen."""
        k = (boog, round(watt / 5), terug)
        if k in self._zoek:
            return self._zoek[k]
        t = self.tijden(watt, bike)
        dist = np.full(self.n, np.inf)
        vorige = np.full(self.n, -1)
        q = []
        if terug:
            for a in self.inn.get(self.kop(boog), []):
                dist[a] = self.KEER if a == boog ^ 1 else 0.0
                heapq.heappush(q, (dist[a], a))
        else:
            for a in self.uit.get(self.eind(boog), []):
                dist[a] = t[a] + (self.KEER if a == boog ^ 1 else 0.0)
                heapq.heappush(q, (dist[a], a))
        while q:
            w, a = heapq.heappop(q)
            if w > dist[a]:
                continue
            for c in self.inn.get(self.kop(a), []) if terug else self.uit.get(self.eind(a), []):
                # terug: van het eind van c via a naar het doel
                nw = w + (t[a] if terug else t[c]) + (self.KEER if c == a ^ 1 else 0.0)
                if nw < dist[c] - 1e-9:
                    dist[c], vorige[c] = nw, a
                    heapq.heappush(q, (nw, c))
        self._zoek[k] = (dist, vorige)
        return self._zoek[k]


_vast: dict = {}


def steady_kort(watt, pct, bike):
    """Vaste snelheid (m/s) bij een vermogen en helling, met geheugen: helling op 0,1% afgerond."""
    k = (round(watt), round(pct * 1000), round(bike.mass), bike.cda)
    if k not in _vast:
        lo, hi = 0.5, 25.0
        for _ in range(30):
            v = (lo + hi) / 2
            nodig = v * (bike.mass * G * (k[1] / 1000 + bike.crr) + 0.5 * bike.rho * bike.cda * v * v) / bike.drivetrain
            lo, hi = (lo, v) if nodig > watt else (v, hi)
        _vast[k] = (lo + hi) / 2
    return _vast[k]


# ------------------------------------------------------------------ 4. de rit ontwerpen


@dataclass
class Optie:
    klim: int
    boog: int  # plek in de lijst bogen van de klim waar het interval begint
    meters: float  # hoe ver op die boog
    tijd: float  # verwachte duur
    kosten: float
    vooraf: float = 0.0  # tijd (s) voor die eerste meters, rustig gereden


@dataclass
class Rit:
    kosten: float
    stukken: list = field(default_factory=list)  # [(boog, s0, s1, blok)]
    klimmen: list = field(default_factory=list)  # per interval: Optie of None
    gebruikt: dict = field(default_factory=dict)
    vorige: int = -1


def opties(net: Net, b: Blok, ftp: float, bike: Bike) -> list[Optie]:
    """Welke klimmen passen bij dit interval? Een langere klim mag ook: dan begint het interval halverwege en eindigt
    het op de top."""
    watt = b.frac * ftp
    uit = []
    for k, kl in enumerate(net.klimmen):
        ts = []
        v = 6.0
        for a in kl["bogen"]:
            d, h = net.profiel(a)
            t, vs = rijd(d, h, watt, bike, v, None, net.crr(a, bike))
            ts.append(t)
            v = float(vs[-1])
        rest = np.cumsum([x[-1] for x in ts][::-1])[::-1]  # tijd van het begin van boog i tot de top
        if rest[0] < 0.62 * b.duur:
            continue
        af = np.abs(np.log(rest / b.duur))
        i = int(af.argmin())
        ver = max(0.0, float(af[i]) - 0.22)  # tot zo'n 20% ernaast is prima, daarna telt het zwaar
        beste = Optie(k, i, 0.0, float(rest[i]), float(af[i]) + 2.5 * ver + (0.03 if i else 0.0))
        if af[i] > 0.14 and rest[0] > b.duur:
            i = int(np.flatnonzero(rest >= b.duur)[-1])
            d, _ = net.profiel(kl["bogen"][i])
            m = float(np.interp(rest[i] - b.duur, ts[i], d))
            d, h = net.profiel(kl["bogen"][i], 0, m)
            rustig = 0.52 * ftp
            vooraf = float(rijd(d, h, rustig, bike, 5.0, None, net.crr(kl["bogen"][i], bike))[0][-1]) if m > 1 else 0.0
            beste = Optie(k, i, m, b.duur, 0.05, vooraf)
        uit.append(beste)
    uit.sort(key=lambda o: o.kosten)
    return uit


def _pad(net, s, x, f, van, naar):
    """Bogen tussen s en f (zelf niet inbegrepen) via boog x."""
    heen, a = [], x
    while a != -1:
        heen.append(int(a))
        a = van[1][a]
    heen.reverse()
    a = naar[1][x]
    while a != -1:
        heen.append(int(a))
        a = naar[1][a]
    return heen


def omweg(
    net: Net, s: int, f: int, duur: float, watt: float, bike: Bike, rng, gebruikt=None, diep: int = 0, vers: float = 0.2
):
    """Weg van het eind van boog s naar het begin van boog f die ongeveer `duur` seconden kost. -> (bogen, tijd, kosten)"""
    van, naar = net.zoek(s, watt, bike), net.zoek(f, watt, bike, terug=True)
    totaal = van[0] + naar[0]
    direct = 0.0 if net.eind(s) == net.kop(f) else math.inf
    if direct == 0.0 and duur < 25:
        return [], 0.0, 0.0
    goed = np.flatnonzero(np.isfinite(totaal))
    if not len(goed):
        return None
    t = net.tijden(watt, bike)
    if totaal[goed].max() < 0.86 * duur and diep < 7:
        # te klein rondje: eerst een stuk weg, dan van daar opnieuw zoeken
        F = van[0][goed]
        keus = goed[(F > 0.25 * min(duur, F.max())) & (F < 0.8 * duur)]
        if len(keus):
            x = int(rng.choice(keus))
            verder = omweg(net, x, f, duur - van[0][x], watt, bike, rng, gebruikt, diep + 1, vers)
            if verder:
                pad = _pad(net, s, x, f, van, (None, np.full(net.n, -1)))
                bogen = pad + verder[0]
                return (
                    bogen,
                    float(van[0][x] + verder[1]),
                    _kosten(net, bogen, s, van[0][x] + verder[1], duur, gebruikt, vers),
                )
    volg = goed[np.argsort(np.abs(np.log(np.maximum(totaal[goed], 1.0) / max(duur, 1.0))))][:28]
    beste = None
    for x in volg:
        bogen = _pad(net, s, int(x), f, van, naar)
        tt = float(t[bogen].sum())
        k = _kosten(net, bogen, s, float(totaal[x]), duur, gebruikt, vers) + 0.05 * rng.random()
        if beste is None or k < beste[2]:
            beste = (bogen, tt, k)
    return beste


def _kosten(net, bogen, s, t, duur, gebruikt, vers=0.2):
    r = [b // 2 for b in bogen]
    L = sum(net.lengte(b) for b in bogen) or 1.0
    dubbel = sum(net.lengte(b) for i, b in enumerate(bogen) if r[i] in r[:i])
    keer = sum(1 for a, b in zip([s, *bogen], bogen) if b == a ^ 1)
    klim = sum(net.stijging(b) for b in bogen)
    eerder = sum(net.lengte(b) for b in bogen if (gebruikt or {}).get(b, 0))
    lang = math.log(max(t, 1.0) / max(duur, 1.0))
    return (
        (2.2 if lang > 0 else 1.7) * abs(lang)
        + 0.9 * dubbel / L
        + 0.35 * keer
        + vers * eerder / L
        + 0.12 * klim / (8 * max(t, 30) / 60)
    )


def ontwerp(net: Net, bl: list[Blok], ftp: float, bike: Bike, varianten: int = 3, zaad: int = 1, breed: int = 14):
    """Zoek ritten: per interval een passende klim, wegen ertussen die de rust vullen, en niet steeds dezelfde klim.
    -> lijst van uitgewerkte ritten (zie `uitwerken`), beste eerst."""
    iv = [i for i, b in enumerate(bl) if b.soort == "interval"]
    if not iv:
        return duurrit(net, bl, ftp, bike, varianten, zaad)
    if not net.klimmen:
        return []
    alle = {i: opties(net, bl[i], ftp, bike) for i in iv}
    if not all(alle.values()):  # geen klim is lang genoeg
        return over_de_weg(net, bl, ftp, bike, varianten, zaad)
    eerder: dict[int, int] = {}
    uit = []
    for var in range(varianten):
        rng = np.random.default_rng(1000 * zaad + var)
        ruis = {k: 0.16 * rng.random() for k in range(len(net.klimmen))}
        bundel = [Rit(0.0)]
        tussen: dict = {}
        # een gebied kan ruim 40 klimmen hebben; per keer een handvol van de best passende is genoeg
        keus = {
            i: sorted(rij, key=lambda o: 2.6 * o.kosten + ruis[o.klim] + 0.3 * eerder.get(o.klim, 0))[:12]
            for i, rij in alle.items()
        }

        def verbind(s, o, f, blok, gebruikt):
            k = (s, f, blok, round(o.meters))
            if k not in tussen:
                b = bl[blok]
                w = omweg(net, s, f, max(15.0, b.duur - o.vooraf), b.frac * ftp, bike, rng, gebruikt)
                if w:  # duurt de rust met de aanloop erbij te lang, dan telt dat mee
                    over = math.log(max(1.0, (w[1] + o.vooraf) / b.duur))
                    w = (w[0], w[1], w[2] + (2.4 * over if o.vooraf else 0.0))
                tussen[k] = w
            return tussen[k]

        for nr, i in enumerate(iv):
            nieuw = []
            for r in bundel:
                for o in keus[i]:
                    kl = net.klimmen[o.klim]
                    f = kl["bogen"][o.boog]
                    zelfde = r.vorige == o.klim
                    kosten = (
                        r.kosten
                        + 2.6 * o.kosten
                        + ruis[o.klim]
                        + (0.85 if zelfde else 0.0)
                        + 0.34 * r.gebruikt.get(("k", o.klim), 0)
                        + 0.3 * eerder.get(o.klim, 0)
                    )
                    stukken = list(r.stukken)
                    if r.klimmen:
                        s = net.klimmen[r.klimmen[-1].klim]["bogen"][-1]
                        rust = i - 1 if bl[i - 1].soort == "rust" else None
                        if rust is None:  # twee intervallen zonder rust ertussen: zo kort mogelijk
                            van, naar = net.zoek(s, 0.6 * ftp, bike), net.zoek(f, 0.6 * ftp, bike, terug=True)
                            tot = van[0] + naar[0]
                            if net.eind(s) == net.kop(f):
                                weg = ([], 0.0, 0.0)
                            elif np.isfinite(tot).any():
                                pad = _pad(net, s, int(tot.argmin()), f, van, naar)
                                weg = (pad, float(tot.min()), float(tot.min()) / 120)
                            else:
                                weg = None
                            rust = i
                        else:
                            weg = verbind(s, o, f, rust, r.gebruikt)
                        if weg is None:
                            continue
                        kosten += weg[2]
                        stukken += [(b, 0.0, net.lengte(b), rust) for b in weg[0]]
                    if o.meters > 0:
                        stukken.append((f, 0.0, o.meters, i - 1 if i else i))
                    stukken.append((f, o.meters, net.lengte(f), i))
                    stukken += [(b, 0.0, net.lengte(b), i) for b in kl["bogen"][o.boog + 1 :]]
                    g = dict(r.gebruikt)
                    g["k", o.klim] = g.get(("k", o.klim), 0) + 1
                    for b, *_ in stukken[len(r.stukken) :]:
                        g[b] = g.get(b, 0) + 1
                    nieuw.append(Rit(kosten, stukken, [*r.klimmen, o], g, o.klim))
            nieuw.sort(key=lambda r: r.kosten)
            # niet alleen bijna-tweelingen bewaren: hooguit drie per laatste klim
            tel: dict[int, int] = {}
            bundel = []
            for r in nieuw:
                if tel.get(r.vorige, 0) < 3:
                    tel[r.vorige] = tel.get(r.vorige, 0) + 1
                    bundel.append(r)
                if len(bundel) >= breed:
                    break
            if not bundel:
                break
        if not bundel or len(bundel[0].klimmen) < len(iv):
            continue
        r = bundel[0]
        # inrijden: van achter naar voren zoeken naar een startpunt op de juiste afstand
        i0, i1 = iv[0], iv[-1]
        f = r.stukken[0][0]
        if i0 > 0:
            r.stukken = [
                (b, 0.0, net.lengte(b), 0) for b in aanloop(net, f, bl[0], ftp, bike, rng, r.klimmen[0].vooraf)
            ] + [(b, a, z, 0 if q < i0 else q) for b, a, z, q in r.stukken]
        if i1 < len(bl) - 1:
            s = r.stukken[-1][0]
            r.stukken += [(b, 0.0, net.lengte(b), len(bl) - 1) for b in uitloop(net, s, bl[-1], ftp, bike, rng)]
        for o in r.klimmen:
            eerder[o.klim] = eerder.get(o.klim, 0) + 1
        w = uitwerken(net, bl, r, ftp, bike)
        if not any([k["klim"] for k in x["intervallen"]] == [k["klim"] for k in w["intervallen"]] for x in uit):
            uit.append(w)
    if not uit or max(w["score"] for w in uit) < 72:  # de klimmen passen maar matig: laat ook ritten over de weg zien
        uit += over_de_weg(net, bl, ftp, bike, varianten, zaad)
    uit.sort(key=lambda w: -w["score"])
    return uit[:varianten]


def duurrit(net: Net, bl: list[Blok], ftp: float, bike: Bike, varianten: int = 3, zaad: int = 1) -> list[dict]:
    """Een rustige training zonder intervallen: rondjes door het gebied, zo vlak mogelijk en liefst niet twee keer over
    dezelfde weg, tot de tijd vol is. Het hele blok is één stuk; het vermogen volgt de workout over de afstand."""
    b = bl[0]
    uit = []
    for k, bogen in _rondjes(net, b.duur, b.frac * ftp, bike, varianten, zaad):
        w = uitwerken(net, bl, Rit(k, [(a, 0.0, net.lengte(a), 0) for a in bogen]), ftp, bike)
        af = abs(math.log(max(w["duur"], 1) / b.duur))
        w["score"] = round(max(0.0, min(100.0, 100 * math.exp(-2.5 * max(0.0, af - 0.05)) - 6 * k)))
        uit.append(w)
    return uit[:varianten]


def over_de_weg(net: Net, bl: list[Blok], ftp: float, bike: Bike, varianten: int = 3, zaad: int = 1) -> list[dict]:
    """Geen klim is lang genoeg voor deze blokken (20 minuten op de Veluwe). Dan gaan ze over glooiende weg: een rondje van
    de juiste duur, in stukken geknipt waar de blokken beginnen en eindigen. Zo weinig mogelijk afdaling in een blok."""
    duur = sum(b.duur for b in bl)
    grens = np.cumsum([b.duur for b in bl])
    watt = sum(b.frac * b.duur for b in bl) / duur * ftp
    uit = []
    for k, bogen in _rondjes(net, 1.12 * duur, watt, bike, 4 * varianten, zaad):
        # rijden met het vermogen van het blok waar je op dat moment in zit
        st, blok, t, v = [], 0, 0.0, 5.0
        for a in bogen:
            s0 = 0.0
            while s0 < net.lengte(a) - 0.5:
                d, h = net.profiel(a, s0)
                rem = np.full(len(d), 12.0)
                rem[-1] = 7.0  # kruising
                tt, vs = rijd(d - d[0], h, bl[blok].frac * ftp, bike, v, rem, net.crr(a, bike))
                over = float(grens[blok]) - t
                if tt[-1] <= over or blok == len(bl) - 1:
                    st.append((a, s0, net.lengte(a), blok))
                    t, v = t + float(tt[-1]), float(vs[-1])
                    break
                s1 = float(np.interp(over, tt, d))
                if s1 > s0 + 0.5:
                    st.append((a, s0, s1, blok))
                t, v, s0, blok = float(grens[blok]), float(np.interp(over, tt, vs)), max(s1, s0), blok + 1
            if t >= duur:
                break
        if blok < len(bl) - 1:
            continue
        daal = klim = 0.0
        for a, s0, s1, q in st:
            if bl[q].soort == "interval":
                dh = np.diff(net.profiel(a, s0, s1)[1])
                daal += float(-np.minimum(0, dh).sum())
                klim += float(np.maximum(0, dh).sum())
        hard = sum(b.duur for b in bl if b.soort == "interval") / 60
        w = uitwerken(net, bl, Rit(k, st), ftp, bike)
        w["score"] = round(max(60.0, min(75.0, 76 - 3.0 * daal / max(hard, 1) - 4 * k)))
        w["glooiend"] = True
        uit.append((daal / max(hard, 1) - 0.3 * klim / max(hard, 1) + 2 * k, w))
    uit.sort(key=lambda q: q[0])
    return [w for _, w in uit[:varianten]]


def _rondjes(net: Net, duur: float, watt: float, bike: Bike, aantal: int, zaad: int) -> list[tuple[float, list[int]]]:
    """Verschillende rondes van ongeveer `duur` seconden -> [(kosten, bogen)], beste eerst."""
    steil = np.array([(net.stijging(a) + net.stijging(a ^ 1)) / max(net.lengte(a), 1.0) for a in range(net.n)])
    vlak = np.argsort(steil + 1e3 * np.array([net.lengte(a) < 60 for a in range(net.n)]))[: max(8, net.n // 5)]
    kandidaat = []
    for poging in range(max(12, 3 * aantal)):
        rng = np.random.default_rng(7000 * zaad + poging)
        s = int(rng.choice(vlak))
        delen = max(1, round(duur / 1200))  # via steeds een andere plek, aan het eind terug bij het begin
        bogen, gebruikt = [s], {s: 1, s ^ 1: 1}
        over = duur - float(net.tijden(watt, bike)[s])
        for k in range(delen):
            doel = s if k == delen - 1 else int(rng.choice(vlak))
            w = omweg(net, bogen[-1], doel, over / (delen - k), watt, bike, rng, gebruikt, vers=1.6)
            if not w or not w[0]:
                break
            nu = [*w[0], doel] if k + 1 < delen else w[0]
            bogen += nu
            over -= float(net.tijden(watt, bike)[nu].sum())
            for a in nu:
                gebruikt[a] = gebruikt[a ^ 1] = 1
        L = sum(net.lengte(a) for a in bogen)
        nieuw = sum(net.lengte(2 * e) for e in {a // 2 for a in bogen}) / max(L, 1.0)
        keer = sum(q == p ^ 1 for p, q in zip(bogen, bogen[1:]))
        hoog = sum(net.stijging(a) for a in bogen) / max(L / 1000, 0.1)  # meters per kilometer
        kandidaat.append((1.5 * abs(over) / duur + 1.3 * (1 - nieuw) + 0.05 * keer + hoog / 40, bogen))
    kandidaat.sort(key=lambda q: q[0])
    uit, gezien = [], []
    for k, bogen in kandidaat:
        randen = {a // 2 for a in bogen}
        if any(len(randen & g) > 0.8 * len(randen | g) for g in gezien) and len(kandidaat) > aantal:
            continue
        gezien.append(randen)
        uit.append((k, bogen))
        if len(uit) >= aantal:
            break
    return uit


def raming_duur(klimmen: list[tuple], km: float, b: Blok, ftp: float, bike: Bike) -> dict:
    """Welk gebied past bij een duurtraining? Klimmen die lang duren op duurvermogen maken een rustige rit zwaar."""
    tijden = sorted(klim_ruw(L, m, b.frac * ftp, bike) for _, L, m in klimmen) or [0.0]
    lang = tijden[-1] / 60
    rondes = b.duur / 3600 * 27 / max(km, 1.0)  # hoe vaak je het gebied rondrijdt
    score = 97 - 2.6 * max(0.0, lang - 3) - 14 * max(0.0, rondes - 1)
    reden = (
        f"De langste klim duurt hier {tijd(60 * round(lang))} op dit vermogen."
        if lang > 8
        else "Klein gebied: je rijdt sommige wegen vaker."
        if rondes > 1.4
        else "Weinig lange klimmen, dus je kunt rustig doorrijden."
    )
    return dict(score=round(max(0, min(100, score))), passend=[], reden=reden)


def _rondje(net, s, f, duur, watt, bike, rng):
    w = omweg(net, s, f, duur, watt, bike, rng)
    return w[0] if w else []


def aanloop(net, f, b, ftp, bike, rng, vooraf=0.0):
    """Bogen om in te rijden, eindigend aan het begin van boog f."""
    watt, duur = b.frac * ftp, max(60.0, b.duur - vooraf)
    B, volgende = net.zoek(f, watt, bike, terug=True)
    t = net.tijden(watt, bike)
    tot = B + t
    goed = np.flatnonzero(np.isfinite(tot))
    if not len(goed):
        return []
    if tot[goed].max() < 0.9 * duur:
        s = int(goed[tot[goed].argmax()])
        return [s, *_rondje(net, s, f, duur - t[s], watt, bike, rng)]
    # liefst een vlakke aanloop
    volg = goed[np.argsort(np.abs(tot[goed] - duur))][:24]
    beste = None
    for x in volg:
        pad, a = [], int(x)
        while a != -1:
            pad.append(a)
            a = int(volgende[a])
        daal = sum(net.stijging(q ^ 1) for q in pad)  # niet boven op een berg beginnen
        k = 2 * abs(math.log(tot[x] / duur)) + (sum(net.stijging(q) for q in pad) + 1.3 * daal) / 60
        if beste is None or k < beste[0]:
            beste = (k, pad)
    return beste[1]


def uitloop(net, s, b, ftp, bike, rng):
    watt = b.frac * ftp
    F, vorige = net.zoek(s, watt, bike)
    goed = np.flatnonzero(np.isfinite(F))
    if not len(goed):
        return []
    if F[goed].max() < 0.9 * b.duur:
        f = int(goed[F[goed].argmax()])
        return [*_rondje(net, s, f, b.duur, watt, bike, rng), f]
    volg = goed[np.argsort(np.abs(F[goed] - b.duur))][:24]
    beste = None
    for x in volg:
        pad, a = [], int(x)
        while a != -1:
            pad.append(a)
            a = int(vorige[a])
        pad.reverse()
        k = 2 * abs(math.log(F[x] / b.duur)) + sum(net.stijging(q) for q in pad) / 60
        if beste is None or k < beste[0]:
            beste = (k, pad)
    return beste[1]


def uitwerken(net: Net, bl: list[Blok], r: Rit, ftp: float, bike: Bike) -> dict:
    """De hele rit in één keer doorrekenen: echte snelheden, bochten en overgangen. Geeft per interval klim, tijd en kJ."""
    # aansluitende stukken van dezelfde boog en hetzelfde blok samenvoegen
    st: list[list] = []
    for b, a, z, q in r.stukken:
        if z - a < 0.01:
            continue
        if st and st[-1][0] == b and abs(st[-1][2] - a) < 0.01 and st[-1][3] == q:
            st[-1][2] = z
        else:
            st.append([int(b), float(a), float(z), int(q)])
    w = _reken(net, bl, r, st, ftp, bike)
    langer = _verleng(bl, st, *w[:4], ftp, bike) if r.klimmen else None
    if langer:  # korte klimmen: het interval begint al voor de voet
        st, eerst = langer, w[5]
        w = _reken(net, bl, r, st, ftp, bike)
        for oud, nieuw in zip(eerst, w[5]):
            nieuw["aanloop"] = round(max(0.0, nieuw["tot"] - nieuw["van"] - oud["tot"] + oud["van"]), -1)
    D, Hh, t, blok, delen, inter = w
    rust = [d for d in delen if d["soort"] == "rust"]
    af = [max(0.0, abs(math.log(max(d["duur"], 1) / max(d["doel"], 1))) - 0.12) for d in rust]
    rustig = float(np.mean([math.exp(-1.3 * a) for a in af])) if af else 1.0
    verschil = len({d["klim"] for d in inter})
    past = float(np.mean([d["past"] for d in inter])) if inter else 0.0
    score = 0.6 * past + 32 * rustig + 8 * min(1.0, verschil / max(1, min(len(inter), 4)))
    tss = sum(d["duur"] * (d["watt"] / ftp) ** 2 for d in delen) / 36
    return dict(
        stukken=[[b, round(a, 2), round(z, 2), q] for b, a, z, q in st],
        delen=delen,
        intervallen=inter,
        lengte=round(float(D[-1])),
        duur=round(float(t[-1])),
        kj=round(float(sum(d["kj"] for d in delen))),
        tss=round(tss),
        stijging=round(float(np.maximum(0, np.diff(Hh)).sum())),
        klimmen=verschil,
        past=round(past),
        rust=round(100 * rustig),
        score=round(max(0.0, min(100.0, score))),
        profiel=dict(
            d=[round(float(x)) for x in D[:: max(1, len(D) // 700)]],
            h=[round(float(x), 1) for x in Hh[:: max(1, len(D) // 700)]],
        ),
    )


def _reken(net, bl, r, st, ftp, bike):
    """Eén keer doorrekenen -> (afstand, hoogte, tijd, blok per punt, delen, intervallen)"""
    D, Hh, blok, crr, vm = [0.0], [], [], [], []
    for k, (b, a, z, q) in enumerate(st):
        d, h = net.profiel(b, a, z)
        d = d - d[0] + D[-1]
        if not Hh:
            Hh.append(float(h[0]))
        D += d[1:].tolist()
        Hh += h[1:].tolist()
        blok += [q] * (len(d) - 1)
        crr += [net.crr(b, bike)] * (len(d) - 1)
        rem = [15.0] * (len(d) - 1)
        if k + 1 < len(st) and st[k + 1][0] == b ^ 1:
            rem[-1] = 2.5  # omkeren
        elif k + 1 < len(st) and st[k + 1][0] != b:
            rem[-1] = _bocht(net, b, st[k + 1][0])
        vm += rem
    D, Hh = np.array(D), np.array(Hh)
    blok = np.array([*blok, blok[-1]])
    crr, vm = np.array([*crr, crr[-1]]), np.array([15.0, *vm])
    for i in range(len(D) - 2, -1, -1):  # op tijd remmen
        vm[i] = min(vm[i], math.sqrt(vm[i + 1] ** 2 + 2 * 2.5 * (D[i + 1] - D[i])))
    watt = np.array([bl[q].frac for q in blok]) * ftp
    t, v = rijd(D, Hh, watt, bike, 4.0, vm, crr)
    delen, inter = [], []
    k = 0
    for q, b in enumerate(bl):
        idx = np.flatnonzero(blok[:-1] == q)
        if not len(idx):
            continue
        i0, i1 = int(idx[0]), int(idx[-1]) + 1
        duur = float(t[i1] - t[i0])
        deel = dict(
            soort=b.soort,
            kracht=b.kracht,
            van=round(float(D[i0]), 1),
            tot=round(float(D[i1]), 1),
            doel=round(b.duur),
            duur=round(duur),
            watt=round(b.frac * ftp),
            hard=round(b.hard * ftp),
            kj=round(b.frac * ftp * duur / 1000),
            stap=round(b.van, 1),
        )
        if b.soort == "interval" and not r.klimmen:  # over glooiende weg
            up = float(np.maximum(0, np.diff(Hh[i0 : i1 + 1])).sum())
            deel.update(
                klim=-1 - len(inter),
                naam=_straat(net, st, q),
                deels=False,
                stijging=round(up),
                pct=round(100 * float(Hh[i1] - Hh[i0]) / max(D[i1] - D[i0], 1), 1),
                vam=round(up / max(duur, 1) * 3600),
                past=round(100 * math.exp(-1.7 * abs(math.log(max(duur, 1) / b.duur)))),
            )
            inter.append(deel)
        elif b.soort == "interval" and k < len(r.klimmen):
            o = r.klimmen[k]
            kl = net.klimmen[o.klim]
            up = float(Hh[i1] - Hh[i0])
            deel.update(
                klim=o.klim,
                naam=kl["naam"],
                deels=bool(o.boog or o.meters > 1),
                stijging=round(up),
                pct=round(100 * up / max(D[i1] - D[i0], 1), 1),
                vam=round(up / max(duur, 1) * 3600),
                past=round(100 * math.exp(-1.7 * abs(math.log(max(duur, 1) / b.duur)))),
            )
            inter.append(deel)
            k += 1
        delen.append(deel)
    return D, Hh, t, blok, delen, inter


def _straat(net, st, q):
    """De weg waar je in blok q het langst op rijdt."""
    som: dict = {}
    for a, s0, s1, blok in st:
        if blok == q:
            n = net.randen[a // 2].get("naam") or ""
            som[n] = som.get(n, 0) + s1 - s0
    som.pop("", None)
    return max(som, key=som.get) if som else "Glooiende weg"


def _verleng(bl, st, D, Hh, t, blok, ftp, bike):
    """Duurt een klim korter dan het interval, laat het interval dan voor de voet beginnen. Alleen over weg die niet
    daalt, en de rust ervoor houdt minstens 70% van zijn tijd."""
    terug = {}
    for q, b in enumerate(bl):
        idx = np.flatnonzero(blok[:-1] == q)
        voor = np.flatnonzero(blok[:-1] == q - 1)
        if b.soort != "interval" or not len(idx) or not len(voor) or bl[q - 1].soort not in ("rust", "inrijden"):
            continue
        i0 = int(idx[0])
        tekort = b.duur - float(t[idx[-1] + 1] - t[i0])
        ruimte = float(t[i0] - t[voor[0]]) - 0.7 * bl[q - 1].duur
        if tekort < 0.06 * b.duur or ruimte < 5:
            continue
        i, winst, kwijt = i0, 0.0, 0.0
        while i - 1 > voor[0] and winst < tekort and kwijt < ruimte:
            a = max(int(voor[0]), i - 8)
            if (Hh[i] - Hh[a]) / max(1.0, D[i] - D[a]) < -0.012:
                break
            ds = float(D[i] - D[i - 1])
            winst += ds / steady_kort(b.frac * ftp, float(Hh[i] - Hh[i - 1]) / max(ds, 0.1), bike)
            kwijt += float(t[i] - t[i - 1])
            i -= 1
        if D[i0] - D[i] > 25:
            terug[q] = float(D[i0] - D[i])
    if not terug:
        return None
    uit = []
    for q, rij in itertools.groupby(st, key=lambda e: e[3]):
        rij = [list(e) for e in rij]
        x = terug.get(q + 1, 0.0)
        staart = []
        while x > 0.5 and rij:
            b, a, z, _ = rij[-1]
            stuk = min(x, z - a)
            staart.insert(0, [b, z - stuk, z, q + 1])
            x -= stuk
            if stuk >= z - a - 0.01:
                rij.pop()
            else:
                rij[-1][2] = z - stuk
        uit += rij + staart
    # aansluitende stukken van hetzelfde interval weer aan elkaar
    vast = []
    for e in uit:
        if vast and vast[-1][0] == e[0] and abs(vast[-1][2] - e[1]) < 0.01 and vast[-1][3] == e[3]:
            vast[-1][2] = e[2]
        else:
            vast.append(e)
    return vast


def _bocht(net, a, b):
    """Snelheid (m/s) waarmee je van boog a naar boog b draait."""
    pa, pb = net.randen[a // 2]["p"], net.randen[b // 2]["p"]
    u = (pa[0], pa[1]) if a & 1 else (pa[-1], pa[-2])
    w = (pb[-1], pb[-2]) if b & 1 else (pb[0], pb[1])
    k = math.cos(math.radians(u[0][1]))
    x1, y1 = (u[0][0] - u[1][0]) * k, u[0][1] - u[1][1]
    x2, y2 = (w[1][0] - w[0][0]) * k, w[1][1] - w[0][1]
    hoek = abs(math.atan2(x1 * y2 - y1 * x2, x1 * x2 + y1 * y2))
    if hoek < 0.35:
        return 15.0
    return max(3.0, math.sqrt(A_LAT * 9.0 / max(0.25, math.tan(hoek / 2))))


# ------------------------------------------------------------------ 5. advies


def raming(klimmen: list[tuple], bl: list[Blok], ftp: float, bike: Bike, gemeten: bool = True) -> dict:
    """Hoe goed past een gebied bij deze workout? Alleen uit lengte en hoogte van de klimmen [(naam, lengte, stijging)],
    dus snel genoeg voor alle gebieden tegelijk. Zelfde weging als `uitwerken`.
    -> {score, passend: [{naam, tijd, kj, watt, deels}], reden}"""
    iv = [(i, b) for i, b in enumerate(bl) if b.soort == "interval"]
    if not iv or not klimmen:
        return dict(score=0, passend=[], reden="Geen klimmen bekend.")
    fit, rustig, goed = [], [], {}
    kort = lang = 0.0
    al: dict = {}  # gelijke blokken maar één keer rekenen
    for i, b in iv:
        rust = bl[i + 1].duur if i + 1 < len(bl) and bl[i + 1].soort == "rust" else None
        sleutel = (b.duur, round(b.frac, 3), rust)
        kort = max(kort, b.duur)
        if sleutel in al:
            fit.append(al[sleutel][0])
            rustig.append(al[sleutel][1])
            continue
        beste = None
        for naam, L, m in klimmen:
            watt = b.frac * ftp
            vol = klim_ruw(L, m, watt, bike)
            lang = max(lang, vol)
            if vol < 0.62 * b.duur:
                continue
            deel = min(1.0, b.duur / vol) if vol > 1.15 * b.duur else 1.0
            t = vol * deel
            vooraf = klim_ruw(L * (1 - deel), m * (1 - deel), 0.52 * ftp, bike) if deel < 1 else 0.0
            f = math.exp(-1.7 * abs(math.log(t / b.duur))) * (0.96 if deel < 1 else 1.0)  # liefst de hele klim
            r = 1.0
            if rust:
                r = math.exp(-1.3 * max(0.0, math.log((L * deel / 9 + vooraf + 15) / rust) - 0.12))
            w = 0.65 * f + 0.35 * r
            if beste is None or w > beste[0]:
                beste = (w, f, r)
            if w > 0.72:
                oud = goed.get(naam)
                if oud is None or w > oud["w"]:
                    goed[naam] = dict(
                        naam=naam, tijd=round(t), watt=round(watt), kj=round(watt * t / 1000), deels=deel < 1, w=w
                    )
        al[sleutel] = (beste[1], beste[2]) if beste else (0.0, 0.0)
        fit.append(al[sleutel][0])
        rustig.append(al[sleutel][1])
    n = min(4, len(iv))
    verschil = min(1.0, len(goed) / n) if gemeten else 1.0 if len(goed) >= n else 0.75
    score = 60 * float(np.mean(fit)) + 32 * float(np.mean(rustig)) + 8 * verschil
    if not goed and lang < 0.62 * kort:
        reden = f"De langste klim duurt hier {tijd(lang)}, je langste blok {tijd(kort)}. De blokken gaan over glooiende weg."
        score = max(score, 60)
    elif np.mean(rustig) < 0.6:
        reden = "De klimmen zijn zo lang dat je rust ver uitloopt."
    elif len(goed) < n and gemeten:
        reden = f"Er {'past maar één klim' if len(goed) == 1 else f'passen {len(goed)} klimmen'}, dus je rijdt vaker dezelfde."
    else:
        reden = ""
    passend = sorted(goed.values(), key=lambda q: -q["w"])
    return dict(score=round(score), passend=[{k: v for k, v in q.items() if k != "w"} for q in passend], reden=reden)


def oordeel(score: float) -> str:
    return "past heel goed" if score >= 88 else "past goed" if score >= 76 else "kan" if score >= 60 else "past niet"


# ------------------------------------------------------------------ 6. tijdens de rit


class Plan:
    """Koppelt de workout aan de weg: het blok hangt af van waar je bent, niet van de klok.

    In- en uitrijden schuiven mee met de afstand (de opbouw is precies aan de voet klaar). In een interval loopt de klok,
    maar het vermogen blijft staan tot de top; in de rust tot de volgende voet."""

    def __init__(self, wk, delen: list[dict]):
        self.wk, self.delen, self.k, self.x = wk, delen, 0, 0.0
        self.n = sum(d["soort"] == "interval" for d in delen)

    def tik(self, d: float, dt: float) -> bool:
        """Klok bijwerken. True als er een nieuw blok begint."""
        k = 0
        while k + 1 < len(self.delen) and d >= self.delen[k + 1]["van"]:
            k += 1
        if k != self.k:
            self.k, self.x = k, 0.0
            return True
        self.x += dt
        return False

    @property
    def deel(self):
        return self.delen[self.k]

    def tijd(self, d: float) -> float:
        """Plek in de workout (s) die hoort bij deze plek op de weg."""
        b = self.deel
        x = self.x
        if b["soort"] in ("inrijden", "uitrijden", "duur"):
            x = b["doel"] * (d - b["van"]) / max(1.0, b["tot"] - b["van"])
        return b["stap"] + min(max(0.0, x), max(0.0, b["doel"] - 0.5))

    def stand(self, d: float, ftp: float, kracht: float = 1.0) -> dict:
        """Wat het rijscherm laat zien."""
        b = self.deel
        nr = sum(q["soort"] == "interval" for q in self.delen[: self.k + 1])
        volg = self.delen[self.k + 1] if self.k + 1 < len(self.delen) else None
        uit = dict(
            soort=b["soort"],
            nr=nr,
            n=self.n,
            naam=b.get("naam"),
            meter=max(0, round(b["tot"] - d)),
            deel=round(max(0.0, min(1.0, (d - b["van"]) / max(1.0, b["tot"] - b["van"]))), 3),
            bezig=round(self.x),
            top=b.get("klim", 0) >= 0,  # False: dit blok gaat over glooiende weg en eindigt niet op een top
        )
        if volg:
            watt = round(volg["watt"] * kracht)
            if volg["soort"] == "interval":
                uit["straks"] = f"Daarna {volg['naam']}: {tijd(volg['duur'])} op {watt} W"
            else:
                naam = {"rust": "rust", "uitrijden": "uitrijden"}.get(volg["soort"], volg["soort"])
                uit["straks"] = f"Daarna {naam}: {tijd(volg['duur'])}"
        return uit
