"""Echte rondes zoeken in een wegennet (15.16).

Tot en met 15.15 zocht training._rondjes met gokken: een paar punten kiezen en de weg ernaartoe. Dat gaf vaak een rit heen en
weer, ook als er een mooie ronde lag. Hier kijken we naar de kaart zelf. Wegen verdelen het land in vakken. De rand van een
paar vakken naast elkaar is altijd een ronde waarop je nergens twee keer komt.

  Vakken       de vakken van een net; een rotonde telt als één kruispunt
  Vakken.zoek  vakken samenvoegen tot de rand ongeveer zo lang duurt als gevraagd -> lijsten van bogen

Kruisen twee wegen elkaar met een viaduct, dan weet de kaart dat niet en klopt een vak soms niet. Dat geeft hooguit een ronde die
zichzelf kruist, want de wegen zelf blijven op elkaar aansluiten."""

from __future__ import annotations

import math

import numpy as np


class Vakken:
    """De vakken waarin de wegen het land verdelen, en welke vakken naast elkaar liggen. Een doodlopende weg telt niet
    mee, want die ligt twee keer langs hetzelfde vak."""

    def __init__(self, net):
        self.net = net
        rond = np.array([bool(r.get("rond")) for r in net.randen])
        groep: dict = {}

        def wortel(k):
            while groep.setdefault(k, k) != k:
                groep[k] = groep[groep[k]]
                k = groep[k]
            return k

        for e in np.flatnonzero(rond):
            groep[wortel(net.kop(2 * e))] = wortel(net.eind(2 * e))
        self.kop = [wortel(net.kop(b)) for b in range(net.n)]
        self.rond: dict = {}  # de rotondebogen waar je op mag, per beginpunt
        for b in np.flatnonzero(~net.dicht):
            if rond[b // 2]:
                self.rond.setdefault(net.kop(b), []).append(int(b))
        bogen = [b for b in range(net.n) if not rond[b // 2]]
        lijn = {}
        for b in bogen:
            p = np.asarray(net.randen[b // 2]["p"], float)[:, :2]
            p = np.stack([p[:, 0] * math.cos(math.radians(p[0, 1])), p[:, 1]], 1) * 111320
            lijn[b] = p[::-1] if b & 1 else p
        hart: dict = {}
        for b in bogen:
            hart.setdefault(self.kop[b], []).append(lijn[b][0])
        hart = {k: np.mean(v, 0) for k, v in hart.items()}
        weg: dict = {}
        for b in bogen:
            p, h = lijn[b], hart[self.kop[b]]
            ver = np.flatnonzero(np.hypot(*(p - p[0]).T) > 12)
            v = p[ver[0] if len(ver) else -1] - (h if np.hypot(*(p[0] - h)) > 3 else p[0])
            weg.setdefault(self.kop[b], []).append((math.atan2(v[1], v[0]), b))
        volgende = {}
        for rij in weg.values():
            rij = [b for _, b in sorted(rij)]
            for i, b in enumerate(rij):
                volgende[b ^ 1] = rij[i - 1]  # aankomen over b^1: de eerstvolgende weg met de klok mee
        self.vak = {}  # boog -> vak links ervan
        self.randen_van, self.opp = [], []
        for b0 in bogen:
            if b0 in self.vak:
                continue
            b, rij = b0, []
            while b not in self.vak:
                self.vak[b] = len(self.opp)
                rij.append(b)
                b = volgende[b]
            P = np.concatenate([lijn[q] for q in rij])
            x, y = (P - P[0]).T
            self.opp.append(float(0.5 * np.sum(x * np.roll(y, -1) - y * np.roll(x, -1))))
            s: set = set()
            for q in rij:
                s ^= {q // 2}  # een doodlopende weg ligt twee keer langs hetzelfde vak en valt weg
            self.randen_van.append(frozenset(s))
        self.goed = [i for i, a in enumerate(self.opp) if a > 0 and self.randen_van[i]]  # het buitenvak loopt andersom
        ok = set(self.goed)
        self.naast: dict = {i: {} for i in self.goed}
        for e in {b // 2 for b in bogen}:
            a, b = self.vak[2 * e], self.vak[2 * e + 1]
            if a != b and a in ok and b in ok:
                L = net.randen[e]["L"]
                self.naast[a][b] = self.naast[a].get(b, 0) + L
                self.naast[b][a] = self.naast[b].get(a, 0) + L

    def zoek(self, tijd, duur: float, rng, pogingen: int = 900, marge: float = 0.1) -> list[tuple[list[int], float]]:
        """tijd: seconden per boog. -> [(bogen van de ronde, oppervlak in m2)], elke ronde één keer."""
        if not self.goed:
            return []
        per = np.array([(tijd[2 * e] + tijd[2 * e + 1]) / 2 for e in range(len(tijd) // 2)])
        lang = {i: sum(per[e] for e in self.randen_van[i]) for i in self.goed}
        uit, gezien = [], set()
        for _ in range(pogingen):
            start = int(rng.choice(self.goed))
            erin, rand, t = {start}, set(self.randen_van[start]), lang[start]
            for _ in range(60):
                if abs(t / duur - 1) < marge and frozenset(rand) not in gezien:
                    gezien.add(frozenset(rand))
                    bogen = self._rijden(rand)
                    if bogen:
                        uit.append((bogen, sum(self.opp[i] for i in erin)))
                if t > 1.35 * duur:
                    break
                buren = {j: q for i in erin for j, q in self.naast[i].items() if j not in erin}
                if not buren:
                    break
                keuze = list(buren)
                nieuw = np.array([sum(-per[e] if e in rand else per[e] for e in self.randen_van[j]) for j in keuze])
                # liever iets dat de ronde boller maakt dan een uitstulping
                w = np.exp(-np.abs(t + nieuw - duur) / (0.8 * duur) - 0.5 * nieuw / duur) * rng.uniform(
                    0.2, 1, len(keuze)
                )
                k = int(w.argmax())
                erin.add(keuze[k])
                rand ^= self.randen_van[keuze[k]]
                t += nieuw[k]
        return uit

    def _rijden(self, rand) -> list[int] | None:
        """De randen achter elkaar gezet, in een richting waarin alles mag. None als het niet in één keer rond te rijden is."""
        for om in (0, 1):
            bogen = self._keten(rand, om)
            if bogen:
                return bogen
        return None

    def _keten(self, rand, om) -> list[int] | None:
        """Rijgt de losse randen aan elkaar tot een rit die eindigt waar hij begon. `om` kiest de rijrichting. None als
        het niet in één keer rond te rijden is of als je ergens tegen het verkeer in zou moeten."""
        net = self.net
        aan: dict = {}
        for e in rand:
            aan.setdefault(self.kop[2 * e], []).append(e)
            aan.setdefault(self.kop[2 * e + 1], []).append(e)
        if any(len(v) not in (2, 4) for v in aan.values()):
            return None
        eerste = 2 * min(rand) + om
        bogen, over = [eerste], set(rand) - {eerste // 2}
        while over:
            k = self.kop[bogen[-1] ^ 1]
            kan = [2 * e if self.kop[2 * e] == k else 2 * e + 1 for e in aan[k] if e in over]
            if not kan:
                return None
            # op een kruispunt waar je twee keer langskomt: rechtdoor, zodat de ronde niet te vroeg sluit
            if len(kan) > 1:
                u = net.plek(bogen[-1], True) - net.plek(bogen[-1])
                kan.sort(
                    key=lambda b: (
                        -float(u @ (net.plek(b, True) - net.plek(b)))
                        / (1 + np.hypot(*(net.plek(b, True) - net.plek(b))))
                    )
                )
            bogen.append(kan[0])
            over.discard(kan[0] // 2)
        if self.kop[bogen[-1] ^ 1] != self.kop[bogen[0]] or any(net.dicht[b] for b in bogen):
            return None
        uit = []
        for b, c in zip(bogen, [*bogen[1:], bogen[0]]):
            uit.append(b)
            tussen = self._rotonde(net.eind(b), net.kop(c))
            if tussen is None:
                return None
            uit += tussen
        return uit

    def _rotonde(self, van, naar) -> list[int] | None:
        """Over de rotonde van de ene naar de andere afslag, in de goede richting."""
        if van == naar:
            return []
        terug, rij = {van: None}, [van]
        for k in rij:
            for b in self.rond.get(k, ()):
                q = self.net.eind(b)
                if q not in terug:
                    terug[q] = b
                    rij.append(q)
        if naar not in terug:
            return None
        pad = []
        while (b := terug[naar]) is not None:
            pad.append(b)
            naar = self.net.kop(b)
        return pad[::-1]
