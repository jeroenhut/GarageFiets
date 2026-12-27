"""Het wegennet van een gebied en de wegen ertussen: rondjes in plaats van heen en weer (15.5).

  Net        de wegen met hoogte, rijtijd en de klimmen (gemaakt door app3d/gebied.py)
  omweg      van de ene plek naar de andere in een gegeven tijd, over zo veel mogelijk nieuwe weg
  sluiten    een plek om te beginnen en te eindigen, zodat de rit een ronde wordt
  rondheid   hoe rond is een rit? Deel nieuwe weg, aantal keren omkeren, afstand tussen begin en eind

Rand e heeft twee rijrichtingen ('bogen'): 2e van a naar b, 2e+1 terug. `gebruikt` is overal {rand: aantal keren}: het
gaat om de weg zelf, niet om de richting. Tot en met 15.4 telde terugrijden over dezelfde weg niet als dubbel."""

from __future__ import annotations

import math

import numpy as np
from scipy.sparse import csr_matrix
from scipy.sparse.csgraph import connected_components, dijkstra

KEER = 150.0  # s: zo veel omrijden is beter dan omkeren op de weg
KEER_EIND = 45.0  # s: aan het eind van een doodlopende weg kan het niet anders
TEGEN = 240.0  # s: tegen het verkeer in, alleen als het echt niet anders kan
DRUK = 1.4  # een weg waar je al was, telt zo veel zwaarder (per keer)


class Net:
    """Het wegennet van een trainingsgebied als graaf. Elke weg (rand e) heeft twee bogen: 2e heen en 2e+1 terug, dus
    `boog ^ 1` is dezelfde weg andersom en `boog // 2` de rand."""

    def __init__(self, data: dict):
        self.data = data
        self.randen = data["randen"]
        self.klimmen = data["klimmen"]
        self.n = 2 * len(self.randen)
        self.dicht = self._dicht()  # bogen waar je niet mag rijden: tegen het verkeer in
        self.klimmen = [k for k in self.klimmen if not any(self.dicht[b] for b in k["bogen"])]
        self.uit: dict[int, list[int]] = {}
        self.inn: dict[int, list[int]] = {}
        for b in np.flatnonzero(~self.dicht).tolist():
            self.uit.setdefault(self.kop(b), []).append(b)
            self.inn.setdefault(self.eind(b), []).append(b)
        paar = [
            (
                a,
                c,
                (0.0 if c != a ^ 1 else KEER if len(self.uit[self.eind(a)]) > 1 else KEER_EIND) + TEGEN * self.tegen(c),
            )
            for a in np.flatnonzero(~self.dicht).tolist()
            for c in self.uit.get(self.eind(a), [])
        ]
        self._van = np.array([p[0] for p in paar], int)
        self._naar = np.array([p[1] for p in paar], int)
        self._keer = np.array([p[2] for p in paar])
        self._tijd: dict = {}
        self._boom: dict = {}
        self.wegen: dict = {}  # geheugen van ontwerp(): al gezochte wegen tussen twee klimmen

    def tegen(self, b) -> bool:
        """Rijd je op deze boog tegen het verkeer in?"""
        een = self.randen[b // 2].get("een", 0)
        return een < 0 if not b & 1 else een > 0

    def _dicht(self) -> np.ndarray:
        """Een rotonde rijd je rechtsom de weg op en linksom eroverheen, dus maar één kant op (15.15). Ook eenrichtingswegen
        gaan één kant op, tenzij je dan een deel van het gebied niet meer kunt bereiken of verlaten."""
        niets = np.zeros(self.n, bool)
        if not any(r.get("een") for r in self.randen):
            return niets
        L = np.repeat([r["L"] for r in self.randen], 2)
        kop, eind = (np.array([f(b) for b in range(self.n)]) for f in (self.kop, self.eind))
        N = int(max(kop.max(), eind.max())) + 1
        for alles in (True, False):
            dicht = niets.copy()
            for e, r in enumerate(self.randen):
                if r.get("een") and (alles or r.get("rond")):
                    dicht[2 * e] = self.tegen(2 * e)
                    dicht[2 * e + 1] = self.tegen(2 * e + 1)
            vrij = ~dicht
            M = csr_matrix((np.ones(vrij.sum()), (kop[vrij], eind[vrij])), (N, N))
            _, groep = connected_components(M, connection="strong")
            samen = vrij & (groep[kop] == groep[eind])
            som = np.bincount(groep[kop[samen]], L[samen], len(groep)) if samen.any() else np.zeros(1)
            goed = samen & (groep[kop] == int(som.argmax()))
            rijdbaar = goed[0::2] | goed[1::2]
            if L[0::2][rijdbaar].sum() > 0.97 * L[0::2].sum():
                return ~goed
        return niets

    def kop(self, b):
        r = self.randen[b // 2]
        return r["b"] if b & 1 else r["a"]

    def eind(self, b):
        r = self.randen[b // 2]
        return r["a"] if b & 1 else r["b"]

    def lengte(self, b):
        return self.randen[b // 2]["L"]

    def plek(self, b, eind=False):
        """(x, y) in m van het begin of het eind van een boog, alleen om afstanden mee te meten."""
        p = self.randen[b // 2]["p"]
        lon, lat = p[-1][:2] if eind != bool(b & 1) else p[0][:2]
        return np.array([lon * math.cos(math.radians(lat)), lat]) * 111320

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

    def tijden(self, watt: float, bike) -> np.ndarray:
        """Rijtijd per boog bij een vast vermogen (los van wat ervoor kwam; `uitwerken` rekent het straks precies)."""
        from .training import rijd, steady_kort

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

    def druk(self, gebruikt, extra=(), zwaar=4.0):
        """Per rand hoe zwaar hij telt; `extra` zijn randen die we nu net gereden hebben."""
        w = np.ones(len(self.randen))
        for e, k in (gebruikt or {}).items():
            w[e] += DRUK * min(2, k)
        for e in extra:
            w[e] += zwaar
        return w

    def boom(self, boog: int, watt: float, bike, terug: bool = False, druk=None, grens=np.inf):
        """Beste wegen vanaf het eind van `boog` (of, terug=True, tot het begin ervan).
        -> (kosten, tijd, vorige) per boog: heen tot en met die boog, terug vanaf het eind ervan."""
        k = (boog, round(watt / 5), terug) if druk is None else None
        if k in self._boom:
            return self._boom[k]
        t = self.tijden(watt, bike)
        w = t if druk is None else t * np.repeat(druk, 2)
        rij, kol = (self._naar, self._van) if terug else (self._van, self._naar)
        # heen kost een stap de nieuwe boog; terug ook, maar dan staat hij aan de andere kant van de stap
        kost = np.maximum(1e-3, w[self._naar] + self._keer)
        M = csr_matrix((kost, (rij, kol)), (self.n, self.n))
        dist, vorige = dijkstra(M, indices=boog, return_predecessors=True, limit=grens)
        # de echte tijd langs de boom: steeds twee keer zo ver terugspringen
        p = np.where(vorige < 0, boog, vorige)
        som = (t[p] if terug else t.copy()).astype(float)
        som[boog] = 0.0
        while (p != boog).any():
            som = som + np.where(p == boog, 0.0, som[p])
            p = p[p]
        if terug:  # de laatste stap is de boog zelf; daar hoeven we alleen het begin van te halen
            dist = dist - w[boog]
            som = som - t[boog]
            dist[boog] = np.inf
        som = np.where(np.isfinite(dist), np.maximum(som, 0.0), np.inf)
        uit = (dist, som, vorige)
        if k:
            self._boom[k] = uit
        return uit

    @staticmethod
    def pad(boom, x, terug=False):
        """Bogen langs een boom: heen tot en met x, terug na x (zonder de boog waar het om begon)."""
        uit, a = [], int(x)
        while a >= 0:
            uit.append(a)
            a = int(boom[2][a])
        uit = uit[:-1]  # de boog waar gezocht werd
        return uit[1:] if terug else uit[::-1]


def tel(gebruikt, bogen):
    uit = dict(gebruikt or {})
    for b in bogen:
        uit[b // 2] = uit.get(b // 2, 0) + 1
    return uit


def kosten(net, bogen, s, f, t, duur, gebruikt=None, vers=1.0):
    """Hoe goed past deze weg tussen boog s en boog f? 0 = precies op tijd over alleen nieuwe weg."""
    al, dubbel, L = set(), 0.0, 0.0
    for b in bogen:
        L += net.lengte(b)
        if b // 2 in al:
            dubbel += net.lengte(b)
        elif gebruikt and gebruikt.get(b // 2):
            dubbel += net.lengte(b) * (0.75 + 0.25 * min(3, gebruikt[b // 2]))
        al.add(b // 2)
    rij = [s, *bogen, f]
    keer = sum(1 for a, b in zip(rij, rij[1:]) if a is not None and b is not None and b == a ^ 1)
    klim = sum(net.stijging(b) for b in bogen)
    lang = math.log(max(t, 1.0) / max(duur, 1.0))
    return (
        # iets langer rusten (tot een derde) is prima als het een rondje oplevert; te kort niet
        (1.9 * max(0.0, -lang - 0.05) if lang < 0 else 0.7 * lang + 1.9 * max(0.0, lang - 0.3))
        + 1.5 * vers * dubbel / max(L, 1.0) * min(1.0, 0.25 + L / 2500)
        + 0.9 * keer
        + 0.10 * klim / (8 * max(t, 30) / 60)
    )


def omweg(net, s, f, duur, watt, bike, rng, gebruikt=None, vers=1.0, zoek=9, diep=0):
    """Wegen van het eind van boog s naar het begin van boog f die ongeveer `duur` seconden kosten, liefst over nieuwe weg.
    -> [(bogen, tijd, kosten)], beste eerst; leeg als er geen weg is."""
    t = net.tijden(watt, bike)
    uit = []
    if net.eind(s) == net.kop(f):
        uit.append(([], 0.0, kosten(net, [], s, f, 0.0, duur)))
        if duur < 25:
            return [([], 0.0, 0.0)]
    druk = net.druk(gebruikt)
    van = net.boom(s, watt, bike, druk=druk)
    naar = net.boom(f, watt, bike, terug=True, druk=druk)
    som = van[1] + naar[1]
    goed = np.flatnonzero(np.isfinite(som) & (np.arange(net.n) != s) & (np.arange(net.n) != f))
    if not len(goed):
        return uit

    def erbij(bogen):
        tijd = float(t[bogen].sum())
        uit.append((bogen, tijd, kosten(net, bogen, s, f, tijd, duur, gebruikt, vers)))

    x = int(goed[som[goed].argmin()])  # de kortste weg
    erbij(net.pad(van, x) + net.pad(naar, x, True))
    if uit[-1][1] < 0.93 * duur:
        if som[goed].max() < 0.75 * duur and diep < 6:
            # te klein voor één lus: eerst een stuk weg, dan van daar opnieuw
            F = van[1][goed]
            keus = goed[(F > 0.3 * min(duur, F.max())) & (F < 0.7 * duur)]
            for q in rng.choice(keus, min(1 if diep else 3, len(keus)), replace=False) if len(keus) else ():
                eerst = net.pad(van, q)
                verder = omweg(
                    net, int(q), f, duur - van[1][q], watt, bike, rng, tel(gebruikt, eerst), vers, 5, diep + 1
                )
                if verder:
                    erbij(eerst + verder[0][0])
        # een lus via x: heen langs de beste weg, terug langs een andere. Hoe verder x, hoe langer de lus.
        deel = som[goed] / duur
        kans = np.exp(-((np.clip(deel, 0, 2) - 0.82) ** 2) / (2 * 0.2**2)) + 1e-9
        for q in rng.choice(goed, min(zoek, len(goed)), replace=False, p=kans / kans.sum()):
            for eerst, laatst in ((True, False), (False, True)) if diep == 0 else ((True, False),):
                heen = net.pad(van, q) if eerst else net.pad(naar, q, True)
                rest = net.druk(gebruikt, [b // 2 for b in heen] + [int(q) // 2])
                if eerst:
                    ander = net.boom(int(q), watt, bike, druk=rest)
                    slot = [a for a in net.inn.get(net.kop(f), []) if np.isfinite(ander[0][a]) and a != q]
                    if not slot:
                        continue
                    y = min(slot, key=lambda a: ander[0][a] + (KEER if a == f ^ 1 else 0))
                    erbij(heen + net.pad(ander, y))
                else:
                    ander = net.boom(int(q), watt, bike, terug=True, druk=rest)
                    slot = [a for a in net.uit.get(net.eind(s), []) if np.isfinite(ander[0][a]) and a != q]
                    if not slot:
                        continue
                    y = min(slot, key=lambda a: ander[0][a] + t[a] * rest[a // 2] + (KEER if a == s ^ 1 else 0))
                    erbij([int(y)] + net.pad(ander, y, True) + [int(q)] + heen)
    uit.sort(key=lambda w: w[2])
    beste, gezien = [], []
    for w in uit:
        r = {b // 2 for b in w[0]}
        if not any(len(r & g) > 0.7 * len(r | g) for g in gezien if r | g):
            beste.append(w)
            gezien.append(r)
        if len(beste) >= 3:
            break
    return beste


def sluiten(net, s, f, uit_s, in_s, watt_uit, watt_in, bike, rng, gebruikt):
    """Begin en eind op dezelfde plek: van het eind van boog s (de laatste top) uitrijden naar x, en vanaf x inrijden naar
    boog f (de eerste voet). -> (bogen inrijden, bogen uitrijden) of None als het te ver uit elkaar ligt."""
    druk = net.druk(gebruikt)
    F = net.boom(s, watt_uit, bike, druk=druk)
    B = net.boom(f, watt_in, bike, terug=True, druk=druk)
    past = (F[1] < 1.35 * uit_s) & (B[1] < 1.12 * in_s)
    past[[s, f]] = False
    if not past.any():
        return None
    q = np.flatnonzero(past)
    # liefst zo ver mogelijk in de tijd opgevuld, en niet boven op een berg
    k = np.abs(np.log((F[1][q] + 20) / uit_s)) + np.abs(np.log((B[1][q] + 20) / in_s)) + 0.15 * rng.random(len(q))
    k += np.array([0.5 * len({b // 2 for b in net.pad(F, x)} & {b // 2 for b in net.pad(B, x, True)}) for x in q]) * 0.2
    beste = None
    for x in q[np.argsort(k)][:5]:
        x = int(x)
        weg = net.pad(F, x)
        naar_x = omweg(net, s, x, uit_s - float(net.tijden(watt_uit, bike)[x]), watt_uit, bike, rng, gebruikt, zoek=5)
        if not naar_x:
            continue
        weg = [*naar_x[0][0], x]
        heen = omweg(net, x, f, in_s, watt_in, bike, rng, tel(gebruikt, weg), zoek=7)
        if not heen:
            continue
        som = naar_x[0][2] + heen[0][2] + (0.4 if (heen[0][0] or [f])[0] == x ^ 1 else 0)
        if beste is None or som < beste[0]:
            beste = (som, heen[0][0], weg)
    return beste[1:] if beste else None


def rondheid(net, stukken) -> dict:
    """stukken: [(boog, van, tot, blok)] -> nieuw (% weg waar je maar één keer komt), keren en open (m tussen begin en eind)."""
    L, per, bogen = 0.0, {}, []
    for b, a, z, _ in stukken:
        L += z - a
        if not bogen or bogen[-1] != b:
            bogen.append(b)
        R = net.lengte(b)
        per.setdefault(b // 2, []).append((R - z, R - a) if b & 1 else (a, z))
    nieuw = 0.0
    for rij in per.values():
        rij.sort()
        c = -1.0
        for a, z in rij:
            nieuw += max(0.0, z - max(a, c))
            c = max(c, z)
    b0, a0 = stukken[0][:2]
    b1, z1 = stukken[-1][0], stukken[-1][2]
    p = net.plek(b0) + (net.plek(b0, True) - net.plek(b0)) * a0 / max(1.0, net.lengte(b0))
    q = net.plek(b1) + (net.plek(b1, True) - net.plek(b1)) * z1 / max(1.0, net.lengte(b1))
    return dict(
        nieuw=round(100 * nieuw / max(L, 1.0)),
        keren=sum(c == b ^ 1 for b, c in zip(bogen, bogen[1:])),
        open=round(float(np.hypot(*(p - q)))),
    )
