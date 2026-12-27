"""De grote ronde door een trainingsgebied (15.16), voor gebied.kies_net.

  wiel             een gesloten ronde over rustige, vlakke wegen met een of meer wegen er dwars doorheen, zodat er rondes van
                   verschillende lengte in zitten: rond een helft, rond een ander stuk, of helemaal rond
  zonder_schakels  een stuk dat met maar één weg aan de rest vastzit: een tweede weg erbij, of het stuk eraf

Tot en met 15.15 werd de ronde vaak niet gesloten, omdat de kilometers op waren voordat hij rond was. En klimmen hingen met één
lange weg aan elkaar. In beide gevallen kun je alleen heen en weer."""

from __future__ import annotations

import math

import numpy as np
from scipy.sparse import csr_matrix
from scipy.sparse.csgraph import dijkstra

DOEL = (32e3, 45e3, 58e3, 75e3)  # rondes die er graag in moeten zitten: 1, 1,5, 2 en 2,5 uur


class _Snel:
    """Kortste wegen met scipy; de kosten mogen per keer anders zijn."""

    def __init__(self, G):
        self.nr: dict = {}
        for r in G.randen:
            for k in (r["a"], r["b"]):
                self.nr.setdefault(k, len(self.nr))
        self.xy = np.array([G.xy[k] for k in self.nr])
        a = np.array([self.nr[r["a"]] for r in G.randen])
        b = np.array([self.nr[r["b"]] for r in G.randen])
        een = np.array([r["een"] for r in G.randen])
        self.e = np.tile(np.arange(len(a)), 2)
        self.u, self.v = np.r_[a, b], np.r_[b, a]
        self.tegen = np.r_[een < 0, een > 0]
        n = self.n = len(self.nr)
        sleutel, self.plek = np.unique(self.u * n + self.v, return_inverse=True)
        self.M = csr_matrix((np.ones(len(sleutel)), (sleutel // n, sleutel % n)), shape=(n, n))
        self.rij = sleutel // n

    def weg(self, van: int, naar: int, kosten) -> list[int] | None:
        """Goedkoopste weg van knoop naar knoop, als randen van G. None als het alleen tegen het verkeer in kan."""
        c = kosten[self.e] + 1e7 * self.tegen
        o = np.argsort(-c)  # de goedkoopste van twee wegen naast elkaar komt als laatste, en blijft staan
        w, rand = np.empty(len(self.rij)), np.empty(len(self.rij), int)
        w[self.plek[o]], rand[self.plek[o]] = c[o], self.e[o]
        self.M.data = w
        dist, terug = dijkstra(self.M, indices=van, return_predecessors=True)
        if not dist[naar] < 1e7:
            return None
        uit, k = [], naar
        while k != van:
            q = terug[k]
            i = self.M.indptr[q] + np.searchsorted(self.M.indices[self.M.indptr[q] : self.M.indptr[q + 1]], k)
            uit.append(int(rand[i]))
            k = q
        return uit[::-1]


def _kern(G, randen) -> set[int]:
    """Doodlopende stukken eraf, tot er alleen rondes en wegen ertussen over zijn."""
    over = set(randen)
    aan: dict = {}
    for e in over:
        for k in (G.randen[e]["a"], G.randen[e]["b"]):
            aan.setdefault(k, set()).add(e)
    stapel = [k for k, v in aan.items() if len(v) == 1]
    while stapel:
        k = stapel.pop()
        if len(aan[k]) != 1:
            continue
        e = aan[k].pop()
        over.discard(e)
        r = G.randen[e]
        m = r["b"] if r["a"] == k else r["a"]
        aan[m].discard(e)
        if len(aan[m]) == 1:
            stapel.append(m)
    return over


def bruggen(G, net) -> tuple[set[int], dict]:
    """De randen die nergens in een ronde zitten, en per knooppunt het nummer van zijn deel als je die weghaalt."""
    aan: dict = {}
    for e in net:
        r = G.randen[e]
        aan.setdefault(r["a"], []).append((r["b"], e))
        aan.setdefault(r["b"], []).append((r["a"], e))
    tijd: dict = {}
    laag: dict = {}
    uit = set()
    for s in aan:
        if s in tijd:
            continue
        tijd[s] = laag[s] = len(tijd)
        stapel = [(s, -1, iter(aan[s]))]
        while stapel:
            k, via, rest = stapel[-1]
            for m, e in rest:
                if e == via:
                    continue
                if m in tijd:
                    laag[k] = min(laag[k], tijd[m])
                else:
                    tijd[m] = laag[m] = len(tijd)
                    stapel.append((m, e, iter(aan[m])))
                    break
            else:
                stapel.pop()
                if stapel:
                    p = stapel[-1][0]
                    laag[p] = min(laag[p], laag[k])
                    if laag[k] > tijd[p]:
                        uit.add(via)
    return uit, _delen(aan, uit)


def _delen(aan, weg) -> dict:
    """Nummert de delen waarin het net uiteenvalt als je de randen in `weg` weghaalt."""
    deel: dict = {}
    for s in aan:
        if s in deel:
            continue
        nr = deel[s] = len(deel)
        rij = [s]
        for k in rij:
            for m, e in aan[k]:
                if e not in weg and m not in deel:
                    deel[m] = nr
                    rij.append(m)
    return deel


def wiel(G, basis, L, straal: float, budget: float, plat: float = 1.0) -> set[int]:
    """Een ronde van zes punten met wegen er dwars doorheen. We proberen een paar plekken, groottes en draaiingen, en nemen het net
    waar de meeste goede rondes in zitten. Leeg als het nergens lukt (hoge bergen, een groot meer)."""
    omhoog = np.array([float(np.abs(np.diff(r["h"])).sum()) for r in G.randen])
    een = np.array([bool(r["een"]) and not r["rond"] for r in G.randen])
    kosten = (basis + 22 * omhoog) * np.where(een, 2.0, 1.0)
    S = _Snel(G)
    # punten op een doorgaande, rustige weg
    mooi: dict = {}
    for e in _kern(G, range(len(G.randen))):
        r = G.randen[e]
        for k in (r["a"], r["b"]):
            mooi.setdefault(k, []).append(r["mijd"])
    goed = np.array([S.nr[k] for k, v in mooi.items() if len(v) > 2 and min(v) < 0.6])
    if len(goed) < 20:
        return set()

    def bij(x, y, ver):
        d = np.hypot(S.xy[goed, 0] - x, S.xy[goed, 1] - y)
        i = int(d.argmin())
        return int(goed[i]) if d[i] < ver else None

    beste = None
    for deel in (0.72, 0.95):  # past het niet binnen het eerste deel van de kilometers, dan mag de ronde groter zijn
        if beste is not None and beste[0] >= 0.25:
            break
        for r0 in (0.42, 0.52, 0.64):
            for mx, my in ((0, 0), (0.22, 0), (-0.22, 0), (0, 0.22), (0, -0.22)):
                for draai in (0, math.pi / 6):
                    r = r0 * straal / plat**0.5
                    hoek = draai + np.arange(6) * math.pi / 3
                    P = [
                        bij(mx * straal + r * math.sin(t), plat * (my * straal + r * math.cos(t)), 0.35 * r)
                        for t in hoek
                    ]
                    P = [k for i, k in enumerate(P) if k is not None and k != P[i - 1]]
                    if len(P) < 4:
                        continue
                    ronde = _ronde(S, P, kosten, L, deel * budget)
                    if ronde is None:
                        continue
                    for keus in _dwars(S, P, ronde, kosten, L, budget, bij, (mx * straal, plat * my * straal), r):
                        net = _kern(G, keus)
                        if not net:
                            continue
                        punt = _waarde(G, S, net, L, kosten, budget)
                        if beste is None or punt > beste[0]:
                            beste = punt, net
    if beste is None or beste[0] < 0.25:
        return set()
    return beste[1]


def _ronde(S, P, kosten, L, budget):
    """Gesloten ronde langs de punten P. Een weg die al gebruikt is kost zes keer zoveel, dus de terugweg loopt ergens
    anders. None als er te ver omgereden moet worden of als het budget op is."""
    nu, net = kosten.copy(), set()
    for a, b in zip(P, [*P[1:], P[0]]):
        w = S.weg(a, b, nu)
        if w is None or L[w].sum() > 2.6 * math.dist(S.xy[a], S.xy[b]) + 1500:
            return None
        nu[w] = 6 * kosten[w]
        net.update(w)
    return net if L[list(net)].sum() < budget else None


def _dwars(S, P, ronde, kosten, L, budget, bij, hart, r):
    """De ronde met een weg er dwars doorheen, of met drie wegen vanuit het midden."""
    yield ronde
    n = len(P)
    for i in range(n // 2):
        net, nu = set(ronde), kosten.copy()
        nu[list(ronde)] *= 3
        w = S.weg(P[i], P[i + n // 2], nu)
        if w and L[w].sum() < 5 * r + 1500:
            net.update(w)
            if L[list(net)].sum() < budget:
                yield net
    m = bij(*hart, 0.5 * r)
    if m is None:
        return
    for i in (0, 1):
        net, nu = set(ronde), kosten.copy()
        nu[list(ronde)] *= 3
        for k in P[i::2][:3]:
            w = S.weg(m, k, nu) if k != m else None
            if w and L[w].sum() < 2.6 * r + 1500:
                net.update(w)
                nu[w] = 4 * kosten[w]
        if L[list(net)].sum() < budget:
            yield net


def _waarde(G, S, net, L, kosten, budget) -> float:
    """Zitten er rondes van 1, 1,5, 2 en 2,5 uur in, hoe vlak en rustig zijn de wegen en hoeveel kilometer kost het?"""
    lang = rondes_in(G, S, net, L)
    if not lang:
        return -1
    lang = np.array(lang)
    p = 0.0
    for doel, gewicht in zip(DOEL, (0.7, 1.4, 1.0, 0.5)):
        dicht = np.exp(-((np.log(lang / doel) / 0.13) ** 2))
        p += gewicht * (dicht.max() + 0.25 * min(2.0, dicht.sum() - dicht.max()))
    weg = list(net)
    som = float(L[weg].sum())
    los = float(sum(L[e] for e in bruggen(G, net)[0])) / som
    return p / 3 - 0.35 * (float(kosten[weg].sum()) / som - 1) / 2 - 0.8 * max(0.0, som / budget - 0.68) - 1.5 * los


def rondes_in(G, S, net, L) -> list[float]:
    """De lengte van alle rondes in een klein net: haal een paar wegen tussen kruispunten weg, en kijk of er één ring overblijft."""
    aan: dict = {}
    for e in net:
        r = G.randen[e]
        aan.setdefault(r["a"], []).append(e)
        aan.setdefault(r["b"], []).append(e)
    kruis = {k for k, v in aan.items() if len(v) != 2}
    if not kruis:
        return [float(L[list(net)].sum())]
    stuk, gezien = [], set()
    for k in kruis:
        for e in aan[k]:
            if e in gezien:
                continue
            m, som = k, 0.0
            while True:
                gezien.add(e)
                som += L[e]
                r = G.randen[e]
                m = r["b"] if r["a"] == m else r["a"]
                if m in kruis:
                    break
                e = next(q for q in aan[m] if q != e)
            stuk.append((k, m, som))
    stuk = [q for q in stuk if q[0] != q[1]]
    buur: dict = {}
    for i, (a, b, som) in enumerate(stuk):
        buur.setdefault(a, []).append((b, som, i))
        buur.setdefault(b, []).append((a, som, i))
    uit: dict = {}
    werk = 0
    for s in buur:
        stapel = [(s, 0.0, frozenset(), frozenset((s,)))]
        while stapel and werk < 4000:
            werk += 1
            k, som, via, langs = stapel.pop()
            for m, w, i in buur[k]:
                if i in via or som + w > 1.3 * DOEL[-1]:
                    continue
                if m == s and len(via) > 0:
                    uit[via | {i}] = som + w
                elif m not in langs:
                    stapel.append((m, som + w, via | {i}, langs | {m}))
    return list(uit.values())


def zonder_schakels(G, net: set[int], blijf: set[int], basis, L, budget: float):
    """Hangt een stuk met één weg aan de rest, dan rijd je die weg altijd heen en terug. Ligt er een andere weg naar de overkant,
    dan komt die erbij. Anders vervalt het kleinste stuk, behalve als er een belangrijke klim ligt (in de bergen is er vaak
    maar één weg naar boven)."""
    klaar: set = set()
    for _ in range(60):
        brug, deel = bruggen(G, net)
        brug = {e for e in brug if e not in klaar}
        if not brug:
            return
        # aaneengesloten bruggen: één schakel
        aan: dict = {}
        for e in net:
            for k in (G.randen[e]["a"], G.randen[e]["b"]):
                aan.setdefault(k, []).append(e)
        e0 = max(brug, key=lambda e: L[e])
        schakel, stapel = {e0}, [G.randen[e0]["a"], G.randen[e0]["b"]]
        while stapel:
            k = stapel.pop()
            if len(aan[k]) != 2:
                continue
            for e in aan[k]:
                if e in brug and e not in schakel:
                    schakel.add(e)
                    stapel += [G.randen[e]["a"], G.randen[e]["b"]]
        lang = float(L[list(schakel)].sum())
        if lang < 250:
            klaar |= schakel
            continue
        # de twee kanten
        r = G.randen[e0]
        kant, rij = {r["a"]}, [r["a"]]
        for k in rij:
            for e in aan[k]:
                if e != e0:
                    for m in (G.randen[e]["a"], G.randen[e]["b"]):
                        if m not in kant:
                            kant.add(m)
                            rij.append(m)
        een = {e for e in net if G.randen[e]["a"] in kant and e != e0} - schakel
        ander = net - een - schakel
        klein, groot = sorted((een, ander), key=lambda q: sum(L[e] for e in q))
        kn = lambda q: {k for e in q for k in (G.randen[e]["a"], G.randen[e]["b"])}
        A, B = kn(klein), kn(groot)
        ends = {k for e in schakel for k in (G.randen[e]["a"], G.randen[e]["b"])}
        if not A:
            A = {k for k in ends if len(aan[k]) == 1}
        if not B or not A:
            klaar |= schakel
            continue
        kosten = basis.copy()
        kosten[list(schakel)] = 1e7
        dist, terug = G.kortste(list(A), kosten)
        doel = [k for k in B if dist.get(k, 1e7) < 1e7]
        som = float(L[list(net)].sum())
        if doel:
            k = min(doel, key=dist.get)
            weg = []
            while k in terug:
                k, e = terug[k]
                weg.append(e)
            erbij = float(L[list(set(weg) - net)].sum())
            if erbij < 1500 + 1.8 * lang and som + erbij < 1.4 * budget:
                net.update(weg)
                continue
        if blijf & (klein | schakel):
            klaar |= schakel
        else:
            net -= klein | schakel
