"""Trainingsritten: een workout (.zwo) omzetten in een rit door een gebied, met elk interval op een klim.

1. `blokken(workout)`   workout -> inrijden, intervallen, rust, uitrijden (en welk soort interval het is)
2. `rijd(...)`          hoe lang duurt een stuk weg bij zoveel watt? Zelfde fietsmodel als de rit zelf (physics.py)
3. wegennet.py          het wegennet van een gebied, en wegen die een rondje maken in plaats van heen en weer
4. `ontwerp(...)`       kies per interval een klim die past, met wegen ertussen die de rust vullen
5. `raming(...)`        welk gebied past bij deze workout, en waarom
6. `Plan`               tijdens de rit: welk blok hoort bij deze plek op de weg

Een interval zit vast aan de weg: het begint aan de voet en eindigt op de top. Duurt de klim 4:40 in plaats van 5:00, dan
is dat zo. Zo rijd je nooit met je sprint een afdaling in.
"""

from __future__ import annotations

import itertools
import math
from collections import Counter
from dataclasses import asdict, dataclass, field

import numpy as np

from .lussen import Vakken
from .physics import A_LAT, G, Bike
from .wegennet import Net, kosten, omweg, rondheid, sluiten, tel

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
    """Een deel van een training dat op één stuk weg hoort: inrijden, een interval, rust of uitrijden. Een blok kan uit
    meer stappen van de workout bestaan."""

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
            r[4] = r[2] if hard else 0.0  # over en onder: het gemiddelde telt, niet alleen de eerste stap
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
        pct = f"{round(200 * sum(b.hard for b in g) / len(g)) / 2:g}".replace(".", ",")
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
    gebruikt: dict = field(default_factory=dict)  # rand -> aantal keren
    vorige: int = -1
    klim_tel: dict = field(default_factory=dict)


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


def ontwerp(net: Net, bl: list[Blok], ftp: float, bike: Bike, varianten: int = 3, zaad: int = 1, breed: int = 12):
    """Zoek ritten: per interval een passende klim, wegen ertussen die de rust vullen, niet steeds dezelfde klim, en zo
    veel mogelijk als één ronde (wegennet.py). -> lijst van uitgewerkte ritten (zie `uitwerken`), beste eerst."""
    iv = [i for i, b in enumerate(bl) if b.soort == "interval"]
    if not iv:
        return duurrit(net, bl, ftp, bike, varianten, zaad)
    if rustig(bl):  # duurrit met tempoblokken: ook dat gaat prima over vlakke weg
        return over_de_weg(net, bl, ftp, bike, varianten, zaad, vlak=True)
    if not net.klimmen:
        return []
    alle = {i: opties(net, bl[i], ftp, bike) for i in iv}
    for rij in alle.values():  # loopt de weg op de top dood, dan moet je omkeren: alleen als er weinig keus is
        for o in rij:
            o.kosten += 0.14 * (len(net.uit[net.eind(net.klimmen[o.klim]["bogen"][-1])]) == 1)
        rij.sort(key=lambda o: o.kosten)
    if not all(alle.values()):  # geen klim is lang genoeg
        return over_de_weg(net, bl, ftp, bike, varianten, zaad)
    eerder: dict[int, int] = {}
    top = {k: kl["bogen"][-1] for k, kl in enumerate(net.klimmen)}
    los = {k: [b // 2 for b in kl["bogen"]] for k, kl in enumerate(net.klimmen)}
    los_s = (bl[0].duur if iv[0] else 0) + (
        bl[-1].duur if iv[-1] < len(bl) - 1 else 0
    )  # s om begin en eind te verbinden
    uit = []

    def wegen(k0, o, f, blok):
        """Een paar wegen van de top van klim k0 naar boog f, los van de rest van de rit."""
        b = bl[blok] if blok is not None else None
        duur = max(15.0, b.duur - o.vooraf) if b else 0.0
        watt = (b.frac if b else 0.6) * ftp
        k = (k0, f, round(duur / 10), round(watt / 5))
        if k not in net.wegen:
            rng = np.random.default_rng(zaad + 7 * k0 + 1000 * f)
            net.wegen[k] = omweg(
                net, top[k0], f, duur, watt, bike, rng, tel({}, [2 * e for e in los[k0] + los[o.klim]]), zoek=6
            )
        return net.wegen[k], duur

    for var in range(varianten):
        rng = np.random.default_rng(1000 * zaad + var)
        ruis = {k: 0.16 * rng.random() for k in range(len(net.klimmen))}
        bundel = [Rit(0.0)]
        # een gebied kan ruim 40 klimmen hebben; per keer een handvol van de best passende is genoeg
        keus = {
            i: sorted(rij, key=lambda o: 2.6 * o.kosten + ruis[o.klim] + 0.3 * eerder.get(o.klim, 0))[:12]
            for i, rij in alle.items()
        }
        for i in iv:
            nieuw = []
            for r in bundel:
                for o in keus[i]:
                    kl = net.klimmen[o.klim]
                    f = kl["bogen"][o.boog]
                    basis = (
                        r.kosten
                        + 2.6 * o.kosten
                        + ruis[o.klim]
                        + (0.85 if r.vorige == o.klim else 0.0)
                        + 0.34 * r.klim_tel.get(o.klim, 0)
                        + 0.3 * eerder.get(o.klim, 0)
                        + 0.5 * sum(net.lengte(2 * e) for e in los[o.klim] if e in r.gebruikt) / max(1.0, kl["L"])
                    )
                    stukken = []
                    weg = []
                    if r.klimmen:
                        rust = i - 1 if bl[i - 1].soort == "rust" else None
                        rij, duur = wegen(r.vorige, o, f, rust)
                        if not rij:
                            continue
                        if rust is None:  # twee intervallen zonder rust ertussen: zo kort mogelijk
                            weg, tijd_, _ = min(rij, key=lambda w: w[1])
                            basis += tijd_ / 120
                            rust = i
                        else:
                            s = top[r.vorige]
                            k, weg, tijd_ = min(
                                ((kosten(net, w[0], s, f, w[1], duur, r.gebruikt), w[0], w[1]) for w in rij),
                                key=lambda w: w[0],
                            )
                            basis += k
                            if o.vooraf:  # duurt de rust met de aanloop erbij te lang, dan telt dat mee
                                basis += 2.4 * math.log(max(1.0, (tijd_ + o.vooraf) / bl[rust].duur))
                        stukken += [(b, 0.0, net.lengte(b), rust) for b in weg]
                    if o.meters > 0:
                        stukken.append((f, 0.0, o.meters, i - 1 if i else i))
                    stukken.append((f, o.meters, net.lengte(f), i))
                    stukken += [(b, 0.0, net.lengte(b), i) for b in kl["bogen"][o.boog + 1 :]]
                    if (
                        i == iv[-1] and r.klimmen and los_s
                    ):  # ligt het eind dicht genoeg bij het begin om een ronde te sluiten?
                        terug = net.boom(top[o.klim], 0.55 * ftp, bike)[1][r.stukken[0][0]]
                        basis += 0.7 * max(0.0, min(float(terug), 1e4) / (1.1 * los_s) - 1.0)
                    nieuw.append(
                        Rit(
                            basis,
                            r.stukken + stukken,
                            [*r.klimmen, o],
                            tel(r.gebruikt, [q[0] for q in stukken]),
                            o.klim,
                            r.klim_tel | {o.klim: r.klim_tel.get(o.klim, 0) + 1},
                        )
                    )
            nieuw.sort(key=lambda r: r.kosten)
            # niet alleen bijna-tweelingen bewaren: hooguit drie per laatste klim
            telling: dict[int, int] = {}
            bundel = []
            for r in nieuw:
                if telling.get(r.vorige, 0) < 3:
                    telling[r.vorige] = telling.get(r.vorige, 0) + 1
                    bundel.append(r)
                if len(bundel) >= breed:
                    break
            if not bundel:
                break
        if not bundel or len(bundel[0].klimmen) < len(iv):
            continue
        beste = None
        for r in bundel[:3]:
            _ronder(net, bl, r, ftp, bike, rng)
            w = uitwerken(net, bl, r, ftp, bike)
            if beste is None or w["score"] > beste[0]["score"]:
                beste = (w, r)
        w, r = beste
        for o in r.klimmen:
            eerder[o.klim] = eerder.get(o.klim, 0) + 1
        if not any([k["klim"] for k in x["intervallen"]] == [k["klim"] for k in w["intervallen"]] for x in uit):
            uit.append(w)
    if not uit or max(w["score"] for w in uit) < 72:  # de klimmen passen maar matig: laat ook ritten over de weg zien
        uit += over_de_weg(net, bl, ftp, bike, varianten, zaad)
    uit.sort(key=lambda w: -w["score"])
    return uit[:varianten]


def _ronder(net, bl, r: Rit, ftp, bike, rng):
    """De klimmen staan vast. Zoek nu elke weg ertussen opnieuw, met de hele rest van de rit in gedachten, en leg het in-
    en uitrijden zo dat je eindigt waar je begon."""
    delen = [[q, [e[:3] for e in g]] for q, g in itertools.groupby(r.stukken, key=lambda e: e[3])]
    heel = lambda rij: [b for b, *_ in rij]
    for _ in range(2):
        for k, (q, rij) in enumerate(delen):
            if bl[q].soort != "rust" or not 0 < k < len(delen) - 1:
                continue
            los = rij[-1] if rij and rij[-1][0] == delen[k + 1][1][0][0] else None  # eerste, rustige meters van de klim
            s, f = delen[k - 1][1][-1][0], delen[k + 1][1][0][0]
            weg = heel(rij[:-1] if los else rij)
            ander = tel({}, [b for i, (_, g) in enumerate(delen) if i != k for b in heel(g)])
            watt = bl[q].frac * ftp
            duur = bl[q].duur
            if los and los[2] > 1:
                duur = max(15.0, duur - float(rijd(*net.profiel(f, 0, los[2]), watt, bike, 5.0)[0][-1]))
            tijd_ = float(net.tijden(watt, bike)[weg].sum())
            nu = kosten(net, weg, s, f, tijd_, duur, ander)
            beter = omweg(net, s, f, duur, watt, bike, rng, ander, zoek=10)
            if beter and beter[0][2] < nu - 0.01:
                delen[k][1] = [(b, 0.0, net.lengte(b)) for b in beter[0][0]] + ([los] if los else [])
        delen = [d for d in delen if d[1]]
    r.stukken = [(*e, q) for q, rij in delen for e in rij]
    i0, i1 = r.stukken[0][3], r.stukken[-1][3]
    voor = bl[0] if bl[i0].soort == "interval" and i0 > 0 or bl[i0].soort == "inrijden" else None
    na = bl[-1] if i1 < len(bl) - 1 else None
    f, s = r.stukken[0][0], r.stukken[-1][0]
    al = tel({}, heel(r.stukken))
    vooraf = r.klimmen[0].vooraf
    heen = weg = None
    if voor and na:
        in_s = max(60.0, voor.duur - vooraf)
        ring = sluiten(net, s, f, na.duur, in_s, na.frac * ftp, voor.frac * ftp, bike, rng, al)
        if ring:
            heen, weg = ring
    if voor and heen is None:
        heen = aanloop(net, f, voor, ftp, bike, rng, vooraf, al)
    if na and weg is None:
        weg = uitloop(net, s, na, ftp, bike, rng, tel(al, heen or []))
    if voor:
        r.stukken = [(b, 0.0, net.lengte(b), 0) for b in heen] + r.stukken
    if na:
        r.stukken += [(b, 0.0, net.lengte(b), len(bl) - 1) for b in weg]


def rustig(bl: list[Blok]) -> bool:
    """Een duurrit met hooguit wat tempo erin. Klimmen zoeken we alleen voor blokken vanaf het omslagpunt, zoals VO2max."""
    iv = [b for b in bl if b.soort == "interval"]
    return bool(bl) and all(b.kracht == "tempo" and b.hard < 0.86 for b in iv)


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


def over_de_weg(net: Net, bl, ftp: float, bike: Bike, varianten: int = 3, zaad: int = 1, vlak=False) -> list[dict]:
    """Geen klim is lang genoeg voor deze blokken (20 minuten op de Veluwe). Dan gaan ze over glooiende weg: een rondje van
    de juiste duur, in stukken geknipt waar de blokken beginnen en eindigen. Zo weinig mogelijk afdaling in een blok."""
    duur = sum(b.duur for b in bl)
    grens = np.cumsum([b.duur for b in bl])
    watt = sum(b.frac * b.duur for b in bl) / duur * ftp
    uit = []
    for k, bogen in _rondjes(net, 1.02 * duur, watt, bike, 4 * varianten, zaad):  # het laatste blok loopt tot de start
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
        w["score"] = round(max(60.0, 97 - 5 * k if vlak else min(75.0, 76 - 3.0 * daal / max(hard, 1) - 4 * k)))
        w["glooiend"], w["vlak"] = True, vlak
        uit.append((k if vlak else daal / max(hard, 1) - 0.3 * klim / max(hard, 1) + 2 * k, w))
    uit.sort(key=lambda q: q[0])
    return [w for _, w in uit[:varianten]]


def _rondjes(net: Net, duur: float, watt: float, bike: Bike, aantal: int, zaad: int) -> list[tuple[float, list[int]]]:
    """Verschillende rondes van ongeveer `duur` seconden -> [(kosten, bogen)], beste eerst.

    Vanaf een vlakke plek steeds naar een volgend punt dat nog binnen de tijd past, en als de tijd op is terug naar het begin.
    Hoogteverschil mag: een heuvel op en over hoort bij een duurrit. Wat niet mag is steeds dezelfde klim. Een klim die al in
    de rit zit, is daarom bijna afgesloten, en erg steile wegen kiezen we alleen als het niet anders kan."""
    L = np.array([net.lengte(2 * e) for e in range(net.n // 2)])
    op = np.array([net.stijging(2 * e) + net.stijging(2 * e + 1) for e in range(net.n // 2)])
    pct = op / np.maximum(L, 1.0)
    steil = 1 + 4 * pct + 45 * np.maximum(0, pct - 0.06)
    klimt = (op > 12) & (pct > 0.025)
    slot_ = lambda gebruikt: np.array([1 + 5 * min(3, gebruikt.get(e, 0)) * klimt[e] for e in range(len(L))])
    vlak = 2 * np.argsort(pct + 1e3 * (L < 60))[: max(6, net.n // 8)]
    t = net.tijden(watt, bike)
    kandidaat = []

    def weeg(bogen, af, opp=None):
        lang = sum(net.lengte(a) for a in bogen)
        vers = sum(net.lengte(2 * e) for e in {a // 2 for a in bogen}) / max(lang, 1.0)
        keer = sum(q == p ^ 1 for p, q in zip(bogen, [*bogen[1:], bogen[0]]))
        hoog = sum(net.stijging(a) for a in bogen) / max(lang / 1000, 0.1)  # meters per kilometer
        # meters die je voor de tweede keer klimt
        weer = sum((k - 1) * net.stijging(a) for a, k in Counter(bogen).items())
        smal = (
            0.35 if opp is None else 0.35 * max(0.0, 1 - 4 * math.pi * opp / lang**2 / 0.4)
        )  # een bolle ronde is mooier
        return (
            1.5 * abs(af)
            + 6 * max(0, abs(af) - 0.05)
            + 2 * max(0, -af - 0.03)  # liever wat te lang dan te kort: anders is de rit op voor de training klaar is
            + 2.4 * (1 - vers)
            + 0.3 * keer
            + max(0.0, hoog - 13) / 22
            + weer / max(lang / 1000, 0.1) / 3.5
            + smal
        )

    # eerst de echte rondes: de rand van een paar vakken op de kaart
    vakken = net.wegen.get("vakken") or net.wegen.setdefault("vakken", Vakken(net))
    for bogen, opp in vakken.zoek(t, duur, np.random.default_rng(90 + zaad), marge=0.16):
        # begin op een vlak stuk, het liefst onderaan
        laag = [net.profiel(a)[1].min() for a in bogen]
        s = min(range(len(bogen)), key=lambda i: 30 * pct[bogen[i] // 2] + 0.02 * laag[i] + 3 * (L[bogen[i] // 2] < 60))
        bogen = bogen[s:] + bogen[:s]
        kandidaat.append((weeg(bogen, float(t[bogen].sum()) / duur - 1, opp), bogen))
    for poging in range(400 if len(kandidaat) < 4 * aantal else 120):
        rng = np.random.default_rng(7000 * zaad + poging)
        s = int(rng.choice(vlak)) + int(rng.integers(2))
        if net.dicht[s]:
            s ^= 1
        if net.dicht[s]:
            continue
        bogen, gebruikt, over = [s], tel({}, [s]), duur - float(t[s])
        terug = net.boom(s, watt, bike, terug=True, druk=steil)[1]  # hoe ver is het nog naar het begin?
        for _ in range(20):
            druk = net.druk(gebruikt) * steil * slot_(gebruikt)
            heen = net.boom(bogen[-1], watt, bike, druk=druk)
            som = heen[1] + terug
            past = np.flatnonzero(
                np.isfinite(som)
                & (som < 1.04 * over)
                & (heen[1] > min(480, 0.2 * duur, 0.35 * float(terug[np.isfinite(terug)].max())))
            )
            nieuw = [q for q in past if int(q) // 2 not in gebruikt]
            past = np.array(nieuw) if nieuw else past  # klein gebied: dan nog een rondje over dezelfde wegen
            if not len(past) or over < 0.12 * duur:
                break
            # liefst een punt waarvoor een flink deel van de tijd nodig is, en geen muur
            wil = np.exp(-((heen[1][past] / over - 0.38) ** 2) / 0.05) / steil[past // 2] ** 2 + 1e-9
            q = int(rng.choice(past, p=wil / wil.sum()))
            nieuw = net.pad(heen, q)
            bogen += nieuw
            over -= float(t[nieuw].sum())
            gebruikt = tel(gebruikt, nieuw)
        naar = net.boom(s, watt, bike, terug=True, druk=net.druk(gebruikt) * steil * slot_(gebruikt))
        uit_ = [a for a in net.uit.get(net.eind(bogen[-1]), []) if np.isfinite(naar[1][a])]
        if not uit_:
            continue
        if net.eind(bogen[-1]) != net.kop(s):
            a = min(uit_, key=lambda a: naar[1][a] + 150 * (a == bogen[-1] ^ 1))
            slot = [int(a), *net.pad(naar, int(a), True)]
            bogen += slot
            over -= float(t[slot].sum())
        kandidaat.append((weeg(bogen, -over / duur), bogen))
    kandidaat.sort(key=lambda q: q[0])
    uit, gezien = [], []
    # drie ritten die echt verschillen; lukt dat niet, dan mogen ze meer op elkaar lijken
    for gelijk in (0.5, 0.65, 0.8, 1.01):
        for k, bogen in kandidaat:
            randen = {a // 2 for a in bogen}
            if len(uit) >= aantal or (uit and gelijk < 0.8 and k > uit[0][0] + 0.8):
                break
            if any(len(randen & g) > gelijk * len(randen | g) or randen == g for g in gezien):
                continue
            gezien.append(randen)
            uit.append((k, bogen))
    uit.sort(key=lambda q: q[0])
    return uit


def raming_duur(klimmen: list[tuple], km: float, b: Blok, ftp: float, bike: Bike, vlak: float = 0.0) -> dict:
    """Welk gebied past bij een duurtraining? Klimmen die lang duren op duurvermogen maken een rustige rit zwaar, tenzij er
    genoeg vlakke weg is om eromheen te rijden (vlak, in km)."""
    tijden = sorted(klim_ruw(L, m, b.frac * ftp, bike) for _, L, m in klimmen) or [0.0]
    lang = tijden[-1] / 60
    rondes = b.duur / 3600 * 27 / max(km, 1.0)  # hoe vaak je het gebied rondrijdt
    nodig = max(0.0, 1 - vlak / (0.8 * b.duur / 3600 * 27))  # welk deel van de rit moet over de klimmen?
    score = 97 - min(60.0, 2.6 * max(0.0, lang - 3)) * nodig - 14 * max(0.0, rondes - 1)
    reden = (
        f"De langste klim duurt hier {tijd(60 * round(lang))} op dit vermogen."
        if lang > 8 and nodig > 0.3
        else "Genoeg vlakke weg om de klimmen heen."
        if lang > 8
        else "Klein gebied: je rijdt sommige wegen vaker."
        if rondes > 1.4
        else "Weinig lange klimmen, dus je kunt rustig doorrijden."
    )
    return dict(score=round(max(0, min(100, score))), passend=[], reden=reden)


def aanloop(net, f, b, ftp, bike, rng, vooraf=0.0, gebruikt=None):
    """Bogen om in te rijden, eindigend aan het begin van boog f: liefst vlak, en over weg die nog niet in de rit zit."""
    watt, duur = b.frac * ftp, max(60.0, b.duur - vooraf)
    t = net.tijden(watt, bike)
    B = net.boom(f, watt, bike, terug=True, druk=net.druk(gebruikt))
    return _los_eind(net, B, t, f, duur, watt, bike, rng, gebruikt, True)


def uitloop(net, s, b, ftp, bike, rng, gebruikt=None):
    watt = b.frac * ftp
    F = net.boom(s, watt, bike, druk=net.druk(gebruikt))
    return _los_eind(net, F, net.tijden(watt, bike), s, b.duur, watt, bike, rng, gebruikt, False)


def _los_eind(net, boom, t, vast, duur, watt, bike, rng, gebruikt, voor):
    """Zoekt de weg voor het inrijden (`voor`) of uitrijden: één kant ligt vast bij boog `vast`, de andere mag overal
    liggen. Kiest op tijd, weinig klimmen, weinig dubbele weg en niet keren."""
    tot = boom[1] + (t if voor else 0.0)
    goed = np.flatnonzero(np.isfinite(tot) & (np.arange(net.n) != vast))
    if not len(goed):
        return []
    if tot[goed].max() < 0.9 * duur:
        q = int(goed[tot[goed].argmax()])
        van, naar, rest = (q, vast, duur - t[q]) if voor else (vast, q, duur - t[q])
        w = omweg(net, van, naar, rest, watt, bike, rng, gebruikt)
        return ([q, *w[0][0]] if voor else [*w[0][0], q]) if w else [q]
    beste = None
    for x in goed[np.argsort(np.abs(tot[goed] - duur))][:30]:
        pad = [int(x), *net.pad(boom, x, True)] if voor else net.pad(boom, x)
        L = sum(net.lengte(q) for q in pad) or 1.0
        dub = sum(net.lengte(q) for q in pad if (gebruikt or {}).get(q // 2)) / L
        op, daal = sum(net.stijging(q) for q in pad), sum(net.stijging(q ^ 1) for q in pad)
        keer = sum(
            b == a ^ 1 for a, b in zip([*pad, vast] if voor else [vast, *pad], pad[1:] + [vast] if voor else pad)
        )
        # niet boven op een berg beginnen
        k = 2 * abs(math.log(tot[x] / duur)) + (op + (1.3 * daal if voor else 0)) / 60 + dub + 0.5 * keer
        if beste is None or k < beste[0]:
            beste = (k, pad)
    return beste[1]


def uitwerken(net: Net, bl: list[Blok], r: Rit, ftp: float, bike: Bike, vanaf: int = 0) -> dict:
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
    langer = _verleng(bl, st, *w[:4], ftp, bike, vanaf) if r.klimmen else None
    if langer:  # korte klimmen: het interval begint al voor de voet
        st, eerst = langer, w[5]
        w = _reken(net, bl, r, st, ftp, bike)
        for oud, nieuw in zip(eerst, w[5]):
            nieuw["aanloop"] = round(max(0.0, nieuw["tot"] - nieuw["van"] - oud["tot"] + oud["van"]), -1)
    D, Hh, t, blok, delen, inter = w
    rust = [d for d in delen if d["soort"] == "rust"]
    # tot een derde langer rusten kost weinig: dan is het vaak een rondje in plaats van heen en weer
    af = [math.log(max(d["duur"], 1) / max(d["doel"], 1)) for d in rust]
    af = [max(0.0, a - 0.3) + 0.15 * min(0.3, a) if a > 0 else max(0.0, -a - 0.12) for a in af]
    rustig = float(np.mean([math.exp(-1.3 * a) for a in af])) if af else 1.0
    verschil = len({d["klim"] for d in inter})
    past = float(np.mean([d["past"] for d in inter])) if inter else 0.0
    rond = rondheid(net, st)
    score = (
        0.54 * past
        + 26 * rustig
        + 6 * min(1.0, verschil / max(1, min(len(inter), 4)))
        + 14 * min(1.0, rond["nieuw"] / 85) * 0.94 ** rond["keren"]
    )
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
        **rond,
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


def _verleng(bl, st, D, Hh, t, blok, ftp, bike, vanaf=0):
    """Duurt een klim korter dan het interval, laat het interval dan voor de voet beginnen. Alleen over weg die niet
    daalt, en de rust ervoor houdt minstens 70% van zijn tijd."""
    terug = {}
    for q, b in enumerate(bl):
        idx = np.flatnonzero(blok[:-1] == q)
        voor = np.flatnonzero(blok[:-1] == q - 1)
        if (
            q < vanaf
            or b.soort != "interval"
            or not len(idx)
            or not len(voor)
            or bl[q - 1].soort not in ("rust", "inrijden")
        ):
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
        return dict(score=0, passend=[], reden="Hier zijn nog geen klimmen bekend.")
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
    maar het vermogen blijft staan tot de top; in de rust tot de volgende voet. Komt de voet te vroeg of te laat, dan past
    bijsturen.py de weg ernaartoe aan. Liggen de blokken niet op een klim maar op glooiende weg, dan telt de klok."""

    def __init__(self, wk, delen: list[dict]):
        self.wk, self.delen, self.k, self.x = wk, delen, 0, 0.0
        self.n = sum(d["soort"] == "interval" for d in delen)
        self.klok = any(d["soort"] == "interval" and d.get("klim", 0) < 0 for d in delen)  # geen klimmen: op de klok

    def tik(self, d: float, dt: float) -> bool:
        """Klok bijwerken. True als er een nieuw blok begint."""
        if self.klok:
            return self._op_de_klok(d, dt)
        k = 0
        while k + 1 < len(self.delen) and d >= self.delen[k + 1]["van"]:
            k += 1
        if k != self.k:
            self.k, self.x = k, 0.0
            return True
        self.x += dt
        return False

    def _op_de_klok(self, d, dt):
        """Voor blokken over glooiende weg: is de tijd om, dan begint hier het volgende blok en schuiven alle latere
        grenzen mee. True als er een nieuw blok begint."""
        self.x += dt
        if self.k + 1 >= len(self.delen) or self.x < self.delen[self.k]["doel"]:
            return False
        # het blok is om: het volgende begint hier, en alles erna schuift evenveel op
        schuif = d - self.delen[self.k + 1]["van"]
        self.delen[self.k] = {**self.delen[self.k], "tot": d}
        eind = self.delen[-1]["tot"]
        for i in range(self.k + 1, len(self.delen)):
            q = self.delen[i]
            self.delen[i] = {**q, "van": min(eind, q["van"] + schuif), "tot": min(eind, q["tot"] + schuif)}
        self.delen[-1]["tot"] = eind
        self.k, self.x = self.k + 1, 0.0
        return True

    def ander(self, delen: list[dict]):
        """De route is aangepast (bijsturen.py): zelfde blokken, andere plekken."""
        self.delen = delen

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
