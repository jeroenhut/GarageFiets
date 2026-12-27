"""De route aanpassen terwijl je fietst, zodat de blokken van je training op het juiste moment beginnen (15.5).

Elk interval van een trainingsrit ligt op een klim. Hoe laat je daar aankomt, hangt af van hoe hard je in de rust rijdt, van
de wind en van je gewicht. `Bijsturen.kijk` rekent tijdens het inrijden en de rust steeds uit wanneer je bij de volgende voet
bent. Scheelt dat te veel, dan komt er vanaf de eerstvolgende kruispunten een langere of kortere weg naar dezelfde klim, of
naar een andere klim die even goed past. Wat al gereden is en de weg vlak voor je wiel veranderen nooit.

De wereld hoeft daar niet voor gebouwd te worden: alle wegen van het gebied liggen er al (app3d/gebied.py)."""

from __future__ import annotations

import math

import numpy as np

from . import training
from .training import Optie, Rit, opties, rijd
from .wegennet import Net, omweg, tel

VOORUIT = 140.0  # m: dichterbij verandert er niets, dat zou je zien gebeuren
WACHT = 20.0  # s tussen twee aanpassingen


class Bijsturen:
    """Past de route aan terwijl je een training rijdt, zodat het volgende blok op tijd bij zijn klim begint. De server
    roept in de rust steeds `kijk` aan: haal je de klim te vroeg of te laat, dan zoekt hij een andere weg ernaartoe."""

    def __init__(self, net: Net, rit: dict, ftp: float, bike):
        from .workout import Workout

        self.net, self.rit, self.ftp, self.bike = net, rit, ftp, bike
        self.bl = training.blokken(Workout.from_dict(rit["workout"]))
        self.rng = np.random.default_rng(5)
        self.gepland = [d["duur"] for d in rit["delen"]]
        self.tempo = 1.0  # hoe hard je in de rust rijdt ten opzichte van het plan
        self.laatst = -1e9
        self.keren, self.blok = 0, -1

    @property
    def kan(self) -> bool:
        """Alleen als elk interval op een klim ligt. Blokken over glooiende weg gaan op de klok (training.Plan)."""
        return len(self.rit["delen"]) == len(self.bl) and all(
            d.get("klim", 0) >= 0 for d in self.rit["delen"] if d["soort"] == "interval"
        )

    def _stukken(self, q):
        return [tuple(e) for e in self.rit["stukken"] if e[3] == q]

    def _tijd(self, st, watt, v0):
        """Rijtijd (s) aan het eind van elk stuk, met afremmen voor de bochten."""
        uit, t, v = [], 0.0, v0
        for i, (b, a, z, _) in enumerate(st):
            d, h = self.net.profiel(b, a, z)
            rem = np.full(len(d), 15.0)
            if i + 1 < len(st) and st[i + 1][0] != b:
                rem[-1] = 2.5 if st[i + 1][0] == b ^ 1 else training._bocht(self.net, b, st[i + 1][0])
            tt, vs = rijd(d - d[0], h, watt, self.bike, v, rem, self.net.crr(b, self.bike))
            t, v = t + float(tt[-1]), float(vs[-1])
            uit.append(t)
        return uit

    def kijk(self, plan, d: float, v: float, watt: float, klok: float) -> dict | None:
        """plan: training.Plan; d: plek (m); v: snelheid (m/s); watt: gemiddelde van de laatste halve minuut; klok: s.
        -> {rit, tekst} als de route verandert, anders None."""
        k, net = plan.k, self.net
        if k + 1 >= len(self.bl) or self.bl[k].soort not in ("rust", "inrijden") or klok - self.laatst < WACHT:
            return None
        deel, st = plan.deel, self._stukken(k)
        # het ontwerp mag de rust iets langer maken voor een mooi rondje; dan is dat het doel
        doel = min(1.35 * self.bl[k].duur, max(self.bl[k].duur, float(self.gepland[k])))
        rest = doel - plan.x
        # vlak na een interval zegt het gemiddelde nog niets over de rust: dan telt hoe hard je in eerdere rust reed
        if plan.x > 35:
            self.tempo = min(1.8, max(0.5, watt / max(1.0, deel["watt"])))
        else:
            watt = deel["watt"] * self.tempo
        if rest < 40 or watt < 40:
            return None
        L = sum(z - a for _, a, z, _ in st)
        p = L * (d - deel["van"]) / max(1.0, deel["tot"] - deel["van"])  # plek binnen het blok, in meters van het net
        s = 0.0
        for i, (b, a, z, _) in enumerate(st):
            if p < s + z - a:
                break
            s += z - a
        over = [(b, a + max(0.0, p - s), z, k), *st[i + 1 :]]
        tijden = self._tijd(over, watt, max(2.0, v))
        fout = tijden[-1] - rest
        al_gedaan = self.blok == k  # niet blijven schuiven: een tweede keer alleen als het echt scheelt
        if abs(fout) < max(14.0, 6 + 0.1 * rest) * (1.8 if al_gedaan else 1.0):
            return None
        # het eerste kruispunt dat ver genoeg weg ligt
        ver, j = 0.0, None
        for i2, (b2, a2, z2, _) in enumerate(over[:-1]):
            ver += z2 - a2
            if ver >= max(VOORUIT, 14 * v) and len(net.uit[net.eind(b2)]) > 2 and z2 >= net.lengte(b2) - 0.1:
                j = i2
                break
        if j is None:
            return None
        s0, over_t = over[j][0], rest - tijden[j]
        if over_t < 10:
            return None
        begin = [tuple(e) for e in self.rit["stukken"] if e[3] < k] + st[: i + j + 1]
        beste = None
        for o in self._klimmen(plan, k):
            kl = net.klimmen[o.klim]["bogen"][o.boog :]
            f = kl[0]
            vooraf = 0.0
            if o.meters > 1:
                q, h = net.profiel(f, 0, o.meters)
                vooraf = float(rijd(q, h, watt, self.bike, 5.0, None, net.crr(f, self.bike))[0][-1])
            zelfde = o.klim == self.rit["delen"][k + 1]["klim"]
            straks = [tuple(e) for e in self.rit["stukken"] if e[3] > k + 1]
            al = tel({}, [e[0] for e in begin + (straks if zelfde else [])] + list(kl))
            slot = [] if zelfde else self._verder(k, begin, kl)
            if slot is None:
                continue
            for weg, t, kost in omweg(net, s0, f, max(10.0, over_t - vooraf), watt, self.bike, self.rng, al, zoek=10):
                mis = t + vooraf - over_t
                score = abs(mis) + 12 * kost + (0 if zelfde else 10 + 60 * o.kosten)
                if beste is None or score < beste[0]:
                    beste = (score, mis, o, weg, slot, zelfde)
        if beste is None or abs(beste[1]) > 0.6 * abs(fout) or abs(fout) - abs(beste[1]) < 10:
            self.laatst = klok - WACHT + 5  # over een paar tellen nog eens kijken, bij het volgende kruispunt
            return None
        _, mis, o, weg, slot, zelfde = beste
        nieuw = self._maak(k, begin, o, weg, slot, zelfde)
        if nieuw is None:
            return None
        self.rit, self.laatst, self.keren, self.blok = nieuw, klok, self.keren + 1, k
        naam = nieuw["delen"][k + 1]["naam"]
        if zelfde:
            tekst = f"{'Kortere' if fout > 0 else 'Langere'} weg naar {naam}, dan begint je blok op tijd"
        else:
            tekst = f"Je volgende klim wordt {naam}, dan begint je blok op tijd"
        return dict(rit=nieuw, tekst=tekst, fout=round(fout), mis=round(mis), over=ver)

    def _klimmen(self, plan, k):
        """Eerst de geplande klim, dan andere klimmen die net zo goed bij het blok passen."""
        st = self._stukken(k + 1)
        nr = self.rit["delen"][k + 1]["klim"]
        bogen = self.net.klimmen[nr]["bogen"]
        i = next((i for i, e in enumerate(st) if e[0] in bogen), None)
        if i is None:
            return []
        nu = Optie(nr, bogen.index(st[i][0]), st[i][1], 0.0, 0.0)
        rij = opties(self.net, self.bl[k + 1], self.ftp, self.bike)
        mijn = next((o.kosten for o in rij if o.klim == nr), 0.3)
        return [nu] + [o for o in rij if o.klim != nr and o.kosten < mijn + 0.08][:6]

    def _verder(self, k, begin, kl):
        """Na een andere klim ligt de weg erna ook anders: tot waar de oude route verdergaat. None als dat niet op tijd kan."""
        net, q = self.net, k + 2
        straks = [tuple(e) for e in self.rit["stukken"] if e[3] >= q]
        if not straks:
            return []
        verder, na = [e for e in straks if e[3] > q], [e for e in straks if e[3] == q]
        if verder and self.bl[q].soort != "rust":
            return None
        staart = na[-1:] if (verder and na and na[-1][0] == verder[0][0]) or not verder else []
        al = tel({}, [e[0] for e in begin + verder] + list(kl))
        duur, watt = self.bl[q].duur, self.bl[q].frac * self.ftp
        r = omweg(net, kl[-1], (staart or verder)[0][0], duur, watt, self.bike, self.rng, al, zoek=6)
        if not r or not 0.75 * duur < r[0][1] + 10 < 1.4 * duur:
            return None
        return [(b, 0.0, net.lengte(b), q) for b in r[0][0]] + staart + verder

    def _maak(self, k, begin, o, weg, slot, zelfde):
        """Zet de nieuwe weg naar klim `o` om in een complete rit vanaf blok k. `begin` = wat je al gereden hebt, `weg`
        = de bogen tot de voet. Blijft de klim `zelfde`, dan blijven de stukken erna staan; anders komt `slot` ervoor in
        de plaats. None als de rit niet te rijden is."""
        net, bl = self.net, self.bl
        heel = lambda rij, q: [(b, 0.0, net.lengte(b), q) for b in rij]
        kl = net.klimmen[o.klim]["bogen"][o.boog :]
        st = begin + heel(weg, k)
        if o.meters > 1:
            st.append((kl[0], 0.0, o.meters, k))
        st += [(kl[0], o.meters, net.lengte(kl[0]), k + 1), *heel(kl[1:], k + 1)]
        klimmen = [
            Optie(d["klim"], 1 if d.get("deels") else 0, 0.0, 0.0, 0.0)
            for d in self.rit["delen"]
            if d["soort"] == "interval"
        ]
        nr = sum(b.soort == "interval" for b in bl[: k + 1])
        klimmen[nr] = o
        st += [tuple(e) for e in self.rit["stukken"] if e[3] > k + 1] if zelfde else slot
        r = training.uitwerken(net, bl, Rit(0.0, st, klimmen), self.ftp, self.bike, vanaf=k + 1)
        if len(r["delen"]) != len(bl) or not math.isfinite(r["duur"]):
            return None
        return {
            **self.rit,
            "stukken": r["stukken"],
            "delen": r["delen"],
            "lengte": r["lengte"],
            "stijging": r["stijging"],
        }
