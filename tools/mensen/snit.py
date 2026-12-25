"""Kleding uit een lichaam knippen: snijden langs een lijn, een rand maken, holtes overspannen."""

import numpy as np

from .mens import buren, normalen


class Net:
    """Veelhoeken met per punt een aantal velden (rust, stand, gewichten) en per vlak een soort."""

    def __init__(self, F, **velden):
        self.F = [tuple(dict.fromkeys(int(i) for i in f)) for f in F]
        self.v = {k: np.asarray(q, float).copy() for k, q in velden.items()}
        self.soort = np.zeros(len(self.F), int)

    @property
    def n(self):
        return len(next(iter(self.v.values())))

    def snij(self, s, binnen):
        """Vlakken waar alle punten 'binnen' zijn en s van teken wisselt, worden langs s = 0 in tweeën geknipt."""
        s = np.where(np.abs(s) < 1e-5, 1e-5, s)
        nieuw, extra, F, soort = {}, [], [], []

        def rand(a, b):
            k = (min(a, b), max(a, b))
            if k not in nieuw:
                t = s[k[0]] / (s[k[0]] - s[k[1]])
                nieuw[k] = self.n + len(extra)
                extra.append((*k, t))
            return nieuw[k]

        for f, q in zip(self.F, self.soort):
            sf = s[list(f)]
            if not (sf.min() < 0 < sf.max()) or not binnen[list(f)].all():
                F.append(f)
                soort.append(q)
                continue
            delen = ([], [])
            for i, a in enumerate(f):
                b = f[(i + 1) % len(f)]
                delen[int(s[a] > 0)].append(a)
                if (s[a] > 0) != (s[b] > 0):
                    m = rand(a, b)
                    delen[0].append(m)
                    delen[1].append(m)
            for d in delen:
                if len(d) >= 3:
                    F.append(tuple(d))
                    soort.append(q)
        if extra:
            a, b = np.array([(x[0], x[1]) for x in extra]).T
            t = np.array([x[2] for x in extra])
            for k, w in self.v.items():
                tt = t.reshape(-1, *([1] * (w.ndim - 1)))
                self.v[k] = np.concatenate([w, w[a] * (1 - tt) + w[b] * tt])
        self.F, self.soort = F, np.array(soort)
        return len(extra)

    def houd(self, m):
        self.F = [f for f, q in zip(self.F, m) if q]
        self.soort = self.soort[m]
        self.opruim()

    def opruim(self):
        n = np.unique(np.concatenate([np.array(f) for f in self.F]))
        nr = np.full(self.n, -1)
        nr[n] = np.arange(len(n))
        self.F = [tuple(nr[list(f)]) for f in self.F]
        self.v = {k: w[n] for k, w in self.v.items()}

    def driehoeken(self):
        """-> driehoeken en per driehoek de soort."""
        T, S = [], []
        for f, q in zip(self.F, self.soort):
            for i in range(1, len(f) - 1):
                T.append((f[0], f[i], f[i + 1]))
                S.append(q)
        return np.array(T), np.array(S)

    def midden(self, k):
        return np.array([self.v[k][list(f)].mean(0) for f in self.F])


def stof(net, soorten, dik, strak, zoom=0.0016, veld="stand"):
    """Maakt van de vlakken met deze soorten een eigen laag: 'dik' m boven de huid (getal of per punt), holtes overspannen
    na 'strak' keer gladstrijken. Aan de open randen komt een zoom die naar de huid terugloopt."""
    T, S = net.driehoeken()
    m = np.isin(S, soorten)
    n = net.n
    N = normalen(net.v[veld], T)
    binnen = np.zeros(n, bool)
    binnen[T[m]] = True
    buiten = np.zeros(n, bool)
    buiten[T[~m]] = True
    rand = binnen & buiten
    # gladstrijken binnen de stof, de rand blijft op zijn plek
    B = buren(T[m], n)
    P = net.v[veld]
    G = P.copy()
    vrij = binnen & ~rand
    for _ in range(strak):
        G[vrij] += 0.55 * ((B @ G)[vrij] - G[vrij])
    d = np.full(n, float(dik)) if np.isscalar(dik) else np.asarray(dik, float)
    op = ((G - P) * N).sum(1)
    Q = P + N * np.maximum(d, op + d)[:, None]
    # normalen van het gladde vlak geven een rustiger oppervlak
    # nieuwe punten voor de stof; de huid houdt haar eigen punten
    idx = np.flatnonzero(binnen)
    nr = np.full(n, -1)
    nr[idx] = n + np.arange(len(idx))
    for k in net.v:
        net.v[k] = np.concatenate([net.v[k], Q[idx] if k == veld else net.v[k][idx]])
    vlak = np.isin(net.soort, soorten)
    # zoom: strookje van de stofrand terug naar de huid
    telling = {}
    for f, q in zip(net.F, vlak):
        if q:
            for i, a in enumerate(f):
                b = f[(i + 1) % len(f)]
                telling[(a, b)] = telling.get((a, b), 0) + 1
    F, soort = [], []
    for f, q, s in zip(net.F, vlak, net.soort):
        F.append(tuple(nr[list(f)]) if q else f)
        soort.append(s)
        if q:
            for i, a in enumerate(f):
                b = f[(i + 1) % len(f)]
                if (b, a) not in telling and rand[a] and rand[b]:
                    F.append((nr[b], nr[a], a, b))
                    soort.append(s)
    net.F, net.soort = F, np.array(soort)
    # de huid duikt aan de rand net iets naar binnen
    net.v[veld][:n][rand] -= N[rand] * zoom * 0.5
    net.opruim()
