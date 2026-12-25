"""Voortuinen (15.0): een muurtje, haag of hekje langs de stoep, een tegelpad naar de deur, planten tegen de gevel en af
en toe een terras. Tussen huis en stoep lag anders alleen gras. Zie docs/STIJL.md, stap 5."""

from __future__ import annotations


import numpy as np

UP = np.array([0.0, 1.0, 0.0])
TEGEL = [np.array(c) for c in ((0.70, 0.67, 0.62), (0.62, 0.50, 0.42), (0.58, 0.58, 0.57))]


def deur_plek(L, st):
    """Meters vanaf het begin van de gevel waar facade() de voordeur zet."""
    if 'plan' in st:
        from .gevels import vakken

        _, deur, maat = vakken(L, st)
        return (deur + 0.5) * maat
    s = st.get("spacing", 3.1)
    m = max(1, int((L - 0.8) // s))
    k = [0, m // 2, m - 1][st["door_side"]] if "zone" in st else m // 2
    return (L - (m - 1) * s) / 2 + k * s


def voortuin(out, a, b, normaal, ruimte, st, rng, *, h_at, vrij, inst, strook):
    """a -> b = voorgevel (x, z), normaal wijst naar de straat, ruimte = meters tot de stoep.
    vrij(x, z, r) zegt of iets hier mag staan; strook(A, B, kleur) legt een pad."""
    L = float(np.linalg.norm(b - a))
    if L < 4.5 or not 1.5 < ruimte < 26:
        return None
    t = (b - a) / L
    diep = float(min(ruimte - 0.2, rng.uniform(4.2, 7.5)))
    # breder dan het huis, zodat buren op elkaar aansluiten
    uit0, uit1 = -min(1.3, L * 0.12), L + min(1.3, L * 0.12)
    deur = deur_plek(L, st)
    plek = lambda u, v: a + t * u + normaal * v
    hoogte = lambda q: float(h_at([q[0]], [q[1]])[0])
    if not all(vrij(*plek(u, diep), 0.35) for u in (uit0, L / 2, uit1)):
        return None
    if np.ptp([hoogte(plek(u, v)) for u in (uit0, uit1) for v in (0.4, diep)]) > 1.5:
        return None  # te schuin voor een tuin
    # --- pad van de deur naar de stoep
    v = np.linspace(0.05, diep + 0.35 if ruimte - diep < 1.2 else ruimte, max(3, int(diep / 1.2) + 2))
    P = np.array([plek(deur, q) for q in v])
    strook(P - t * 0.62, P + t * 0.62, TEGEL[int(rng.integers(3))])
    # --- erfgrens
    kans = rng.random()
    soort = "muur" if kans < 0.34 else "haag" if kans < 0.72 else "hekje" if kans < 0.88 else "open"
    t3, n3 = np.array([t[0], 0, t[1]]), np.array([normaal[0], 0, normaal[1]])
    stukken = [(uit0, deur - 0.85), (deur + 0.85, uit1)]
    for u0, u1 in stukken:
        if u1 - u0 < 0.7 or soort == "open":
            continue
        n = max(1, round((u1 - u0) / 2.4))
        for i in range(n):
            q0, q1 = u0 + (u1 - u0) * i / n, u0 + (u1 - u0) * (i + 1) / n
            m, w = plek((q0 + q1) / 2, diep), q1 - q0
            y = hoogte(m)
            if soort == "haag":  # lage struiken schouder aan schouder
                for x in np.arange(q0 + 0.3, q1, 0.62):
                    inst("bush", *plek(x, diep), rng.uniform(0.38, 0.47), rng.random() * 6.28)
                continue
            c = np.array([m[0], y, m[1]])
            if soort == "muur":
                out.box(st["wall"], c + UP * 0.24, t3, n3, w + 0.02, 0.86, 0.24, st["tint"], True)
                out.box("stone", c + UP * 0.71, t3, n3, w + 0.06, 0.1, 0.36, np.array([0.80, 0.77, 0.71]), True)
            else:
                for h in (0.22, 0.66):
                    out.box("trim", c + UP * h, t3, n3, w, 0.07, 0.035, st["trim"], True)
                k = max(3, int(w / 0.24))
                for j in range(k):
                    x = (j + 0.5) / k * w - w / 2
                    out.box("trim", c + t3 * x + UP * 0.4 + n3 * 0.03, t3, n3, 0.085, 0.86, 0.025, st["trim"], True)
    if soort in ("hekje", "muur") and kans < 0.79 and (soort == "hekje" or kans < 0.12):
        m = plek(deur, diep)
        if vrij(*m, 0.88) and abs(hoogte(m - 0.85 * t) - hoogte(m + 0.85 * t)) < 0.075:
            inst(
                "bd_poort_tuin" if soort == "hekje" else "bd_poort_ijzer", *m, 0.845, np.arctan2(normaal[0], normaal[1])
            )
    if soort == "muur":  # penanten naast het pad
        for u in (deur - 0.85, deur + 0.85):
            m = plek(u, diep)
            c = np.array([m[0], hoogte(m), m[1]])
            out.box(st["wall"], c + UP * 0.45, t3, n3, 0.42, 1.3, 0.42, st["tint"], True)
            out.box("stone", c + UP * 1.14, t3, n3, 0.54, 0.12, 0.54, np.array([0.82, 0.79, 0.73]), True)
    # --- planten langs de gevel en achter de erfgrens
    for u in np.arange(0.5, L, 1.05):
        if abs(u - deur) < 0.95:
            continue
        if rng.random() < 0.72:
            m = plek(u + rng.uniform(-0.2, 0.2), 0.55)
            inst("eu_flowers" if rng.random() < 0.42 else "bush", *m, rng.uniform(0.26, 0.5), rng.random() * 6.28)
    for u0, u1 in stukken:
        for u in np.arange(u0 + 0.6, u1 - 0.3, 1.7):
            if rng.random() < 0.5:
                m = plek(u, diep - 0.75)
                inst("eu_flowers" if rng.random() < 0.6 else "bush", *m, rng.uniform(0.3, 0.6), rng.random() * 6.28)
    # --- terras naast het pad
    if diep > 4.4 and rng.random() < 0.26:
        links = deur > L / 2
        u = (0.4 + deur - 1.6) / 2 if links else (deur + 1.6 + L - 0.4) / 2
        half = min(1.5, abs(u - deur) - 1.0)
        if half > 0.9:
            Q = np.array([plek(u, q) for q in np.linspace(0.05, 2.7, 4)])
            strook(Q - t * half, Q + t * half, TEGEL[0])
            if half > 1.15 and diep > 4.85:
                centrum = plek(u, 2.03)
                rand = np.array([plek(u + du, 2.03 + dv) for du in (-1, 1) for dv in (-0.87, 0.87)])
                if vrij(*centrum, 1.35) and np.ptp(h_at(*rand.T)) < 0.105:
                    naam = ("bistro", "fiets_stad", "fiets_elektrisch", "fiets_toer", "fiets_gravel")[
                        int(abs(centrum[0] + centrum[1]) * 10) % 5
                    ]
                    hoek = np.arctan2(normaal[0], normaal[1])
                    inst("bd_" + naam, *centrum, 1.0, hoek if naam == "bistro" else hoek + np.pi / 2)
    return soort
