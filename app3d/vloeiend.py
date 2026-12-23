"""Vloeiende lijnen (15.4). OpenStreetMap en GPX beschrijven een bocht als een paar rechte stukken; zo getekend zie je de
hoeken. Hier wordt er een kromme door dezelfde punten gelegd. Flauwe knikken worden een bocht dóór de punten (die liggen op
de as van de weg), een echte hoek (straat om) wordt afgerond.

De plek langs de lijn blijft de oude afstand: punt s meter vanaf het begin blijft punt s. Hoogtes, klimmen en trainingen die
op afstand rekenen kloppen dus nog."""

from __future__ import annotations

import numpy as np
from scipy.ndimage import gaussian_filter1d

HOEK = np.radians(48)  # vanaf hier is een knik een hoek, geen bocht


def dun_uit(P: np.ndarray, marge: float) -> np.ndarray:
    """Douglas-Peucker: nummers van de punten die de vorm bepalen."""
    houd = np.zeros(len(P), bool)
    houd[[0, -1]] = True
    stapel = [(0, len(P) - 1)]
    while stapel:
        a, b = stapel.pop()
        if b - a < 2:
            continue
        v = P[b] - P[a]
        L = float(np.hypot(*v))
        q = P[a + 1 : b] - P[a]
        af = np.abs(q[:, 0] * v[1] - q[:, 1] * v[0]) / L if L > 1e-6 else np.hypot(*q.T)
        # terug over dezelfde weg: dan telt ook hoe ver het punt voorbij het lijnstuk ligt
        langs = (q @ v) / L if L > 1e-6 else np.zeros(len(q))
        af = np.maximum(af, np.maximum(-langs, langs - L))
        i = int(af.argmax())
        if af[i] > marge:
            houd[a + 1 + i] = True
            stapel += [(a, a + 1 + i), (a + 1 + i, b)]
    return np.flatnonzero(houd)


def kromme(P: np.ndarray, q: np.ndarray, marge: float = 0.35, straal: float = 7.0) -> np.ndarray:
    """Plek op de vloeiende lijn door P op afstanden q (m langs de oude lijn). straal: hoe ruim een echte hoek wordt afgerond."""
    P = np.asarray(P, float)
    s = np.r_[0, np.cumsum(np.hypot(*np.diff(P, axis=0).T))]
    recht = np.stack([np.interp(q, s, P[:, k]) for k in (0, 1)], 1)
    if len(P) < 3 or s[-1] < 1:
        return recht
    n = dun_uit(P, marge)
    N, t = P[n], s[n]
    if len(N) < 3:
        return recht
    d = np.diff(N, axis=0) / np.maximum(np.diff(t), 1e-6)[:, None]
    L = np.diff(t)
    r = np.arctan2(d[:, 1], d[:, 0])
    knik = np.abs((np.diff(r) + np.pi) % (2 * np.pi) - np.pi)
    # raaklijn in elk knooppunt: gewogen naar het kortste stuk, zodat een lang recht stuk recht blijft
    m = np.zeros_like(N)
    m[1:-1] = (d[:-1] * L[1:, None] + d[1:] * L[:-1, None]) / (L[1:] + L[:-1])[:, None]
    m[0], m[-1] = d[0], d[-1]
    k = np.clip(np.searchsorted(t, q, side="right") - 1, 0, len(L) - 1)
    u = np.clip((q - t[k]) / np.maximum(L[k], 1e-6), 0, 1)[:, None]
    Lk = L[k][:, None]
    # Een bocht zit in de buurt van de knik, niet over een recht stuk van 200 m: raaklijnen werken hooguit 25 m ver.
    ver = np.minimum(1.0, 25.0 / Lk)
    hoek = np.r_[False, knik > HOEK, False]
    ma = np.where(hoek[k][:, None], d[k], m[k])
    mb = np.where(hoek[k + 1][:, None], d[k], m[k + 1])
    h = np.empty((len(q), 2))
    a, b = u / ver, (1 - u) / ver
    basis = N[k] + (N[k + 1] - N[k]) * u
    # afwijking van het rechte lijnstuk door de raaklijn aan elke kant (Hermite), uitgedoofd over `ver`
    bult = lambda x: np.where(x < 1, x * (1 - x) ** 2, 0.0)
    h = basis + (ma - d[k]) * Lk * ver * bult(a) - (mb - d[k]) * Lk * ver * bult(b)
    if hoek.any():  # echte hoeken: kwadratische boog
        for i in np.flatnonzero(hoek):
            r_ = min(straal, 0.48 * L[i - 1], 0.48 * L[i])
            w = np.flatnonzero(np.abs(q - t[i]) < r_)
            if len(w) and r_ > 0.5:
                x = ((q[w] - t[i]) / r_ + 1)[:, None] / 2
                p0, p1 = N[i] - d[i - 1] * r_, N[i] + d[i] * r_
                h[w] = (1 - x) ** 2 * p0 + 2 * x * (1 - x) * N[i] + x * x * p1
    return h


def lijn(P: np.ndarray, stap: float, straal: float = 7.0) -> np.ndarray:
    """Een weg uit de kaart als vloeiende lijn met een punt om de `stap` meter."""
    P = np.asarray(P, float)
    P = P[np.r_[True, np.hypot(*np.diff(P, axis=0).T) > 0.05]]
    if len(P) < 2:
        return P
    L = float(np.hypot(*np.diff(P, axis=0).T).sum())
    return kromme(P, np.linspace(0, L, max(2, int(np.ceil(L / stap)) + 1)), straal=straal)


def route(x: np.ndarray, z: np.ndarray, stap: float, straal: float = 9.0) -> tuple[np.ndarray, np.ndarray]:
    """De route (punt om de `stap` meter) vloeiend maken. Meetruis van een GPS strijkt er meteen uit. Op een keerpunt (heen
    en terug over dezelfde weg) blijft de lijn precies liggen."""
    P = np.stack([x, z], 1)
    if len(P) < 5:
        return x, z
    Q = kromme(P, np.r_[0, np.cumsum(np.hypot(*np.diff(P, axis=0).T))], straal=straal)
    d = np.diff(P, axis=0)
    om = np.r_[False, (d[:-1] * d[1:]).sum(1) < 0, False]
    glad = np.stack([gaussian_filter1d(Q[:, k], 2.0 / stap, mode="nearest") for k in (0, 1)], 1)
    if om.any():
        af = np.abs(np.arange(len(P))[:, None] - np.flatnonzero(om)[None]).min(1) * stap
        w = np.clip(af / 8 - 0.5, 0, 1)[:, None]
        glad = P * (1 - w) + glad * w
    glad[0], glad[-1] = P[0], P[-1]
    return glad[:, 0], glad[:, 1]
