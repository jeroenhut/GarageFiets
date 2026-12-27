"""Voortuinen (15.0, nieuw in 15.13): van de gevel tot de stoep, en opzij tot halverwege de buren. Een gemaaid gazon, een
erfgrens langs de stoep en tussen de buren, een tegelpad naar de deur, soms een oprit, planten, een boom of een terras.
Tussen huis en stoep stond anders hoog bermgras. Zie docs/STIJL.md, stap 5."""

from __future__ import annotations


import numpy as np

UP = np.array([0.0, 1.0, 0.0])
TEGEL = [np.array(c) for c in ((0.70, 0.67, 0.62), (0.62, 0.50, 0.42), (0.58, 0.58, 0.57))]
GAZON = np.array([0.37, 0.60, 0.27])  # overal gelijk: gazons van buren liggen soms een stukje over elkaar
VERSTE = 42.0  # m tussen gevel en stoep: verder weg is het een erf aan een oprijlaan
HAAG = 1.8  # m: lengte van één stuk haag (haag.glb op 0,62)
BOMEN = ("bd_sierkers", "bd_peer", "bd_pruim", "bd_leilinde")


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


def opzij(plek, kant, L, buur, meest=5.0):
    """Hoeveel meter naast het huis hoort er nog bij? Tot halverwege de buren."""
    af = np.arange(0.4, 2 * meest + 0.1, 0.4)
    q = np.array([plek(L + d if kant > 0 else -d, v) for d in af for v in (-1.2, 1.0)])
    raak = buur(q).reshape(len(af), 2).any(1)
    return float(min(meest, (af[raak.argmax()] - 0.4) / 2 if raak.any() else meest))


def gazon(plek, u0, u1, v0, v1, open_, leg):
    """Gemaaid gras tussen u0..u1 en v0..v1, om zijwegen, water en paden heen. open_(X, Z) -> waar het mag. -> deel dat mocht."""
    from shapely import box, unary_union

    nu, nv = max(2, int(np.ceil((u1 - u0) / 1.2))), max(2, int(np.ceil((v1 - v0) / 1.2)))
    U, V = np.linspace(u0, u1, nu + 1), np.linspace(v0, v1, nv + 1)
    mu, mv = np.meshgrid((U[1:] + U[:-1]) / 2, (V[1:] + V[:-1]) / 2, indexing="ij")
    Q = np.array([plek(u, v) for u, v in zip(mu.ravel(), mv.ravel())])
    ok = open_(Q[:, 0], Q[:, 1]).reshape(nu, nv)
    if not ok.any():
        return 0.0
    if ok.all():
        leg(np.array([plek(u, v) for u, v in ((u0, v0), (u1, v0), (u1, v1), (u0, v1))]))
        return 1.0
    vlak = unary_union([box(U[i], V[k], U[i + 1], V[k + 1]) for i, k in zip(*np.nonzero(ok))])
    for g in getattr(vlak, "geoms", [vlak]):
        if g.area > 3 and not g.interiors:
            leg(np.array([plek(u, v) for u, v in g.simplify(0.05).exterior.coords[:-1]]))
        elif g.area > 3:  # met een gat erin: in stroken
            for i in range(nu):
                for k in np.flatnonzero(ok[i]):
                    leg(np.array([plek(U[i + a], V[k + b]) for a, b in ((0, 0), (1, 0), (1, 1), (0, 1))]))
    return float(ok.mean())


def _erfgrens(out, plek, langs, stuk, soort, st, rng, hoogte, vrij, inst):
    """Een muurtje, haag of hekje op afstand 'langs' van de gevel (of van opzij), van stuk[0] tot stuk[1]. plek(q) -> x, z."""
    u0, u1 = stuk
    if u1 - u0 < 0.7:
        return
    n = max(1, round((u1 - u0) / (HAAG if soort == "haag" else 2.4)))
    for i in range(n):
        q0, q1 = u0 + (u1 - u0) * i / n, u0 + (u1 - u0) * (i + 1) / n
        a, b = plek(q0), plek(q1)
        m, w = (a + b) / 2, q1 - q0
        if not vrij(*m, 0.3) or not vrij(*a, 0.1) or not vrij(*b, 0.1):
            continue
        t = (b - a) / max(w, 1e-6)
        if soort == "haag":
            inst("eu_haag", *m, 0.62 * rng.uniform(0.97, 1.05), float(np.arctan2(-t[1], t[0])))
            continue
        t3, n3 = np.array([t[0], 0, t[1]]), np.array([-t[1], 0, t[0]])
        c = np.array([m[0], hoogte(m), m[1]])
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


def voortuin(out, a, b, normaal, ruimte, st, rng, *, h_at, vrij, inst, strook, leg, open_, buur, huis=True):
    """a -> b = voorgevel (x, z), normaal wijst naar de straat, ruimte = meters tot de stoep.
    vrij(x, z, r): mag hier iets staan; open_(X, Z): is de grond hier vrij van weg en water; buur(punten): staat hier een ander
    gebouw; strook(A, B, kleur) legt een pad, leg(omtrek) gazon. huis=False (flat, school): alleen gazon en een pad."""
    L = float(np.linalg.norm(b - a))
    if L < 3.0 or ruimte > VERSTE:
        return None
    t = (b - a) / L
    plek = lambda u, v: a + t * u + normaal * v
    hoogte = lambda q: float(h_at([q[0]], [q[1]])[0])
    deur = deur_plek(L, st)
    tegel = TEGEL[int(rng.integers(3))]
    links, rechts = opzij(plek, -1, L, buur), opzij(plek, 1, L, buur)
    uit0, uit1 = -links, L + rechts
    if ruimte < 1.5:  # de gevel staat (bijna) aan de stoep: tegels ertussen, geen sliert gras
        v = np.array([-0.05, max(0.3, ruimte + 0.4)])
        strook(np.array([plek(uit0, q) for q in v]), np.array([plek(uit1, q) for q in v]), np.array([0.74, 0.73, 0.71]))
        return "stoep"
    diep = float(ruimte - 0.2)
    deel = gazon(plek, uit0, uit1, -5.0 if max(links, rechts) > 1 else -0.2, diep + 0.15, open_, leg)
    if deel < 0.35:
        return None
    # --- pad van de deur naar de stoep; staat het huis ver weg, dan is het een oprijlaan
    laan = ruimte > 15
    half = 1.3 if laan else 0.62
    v = np.linspace(0.05, ruimte + 0.35, max(3, int(ruimte / 1.2) + 2))
    P = np.array([plek(deur, q) for q in v])
    strook(P - t * half, P + t * half, tegel)
    gaten = [(deur - half - 0.23, deur + half + 0.23)]
    # --- oprit naast het huis
    if huis and not laan and max(links, rechts) > 2.6 and rng.random() < 0.62:
        u = -links / 2 - 0.1 if links > rechts else L + rechts / 2 + 0.1
        P = np.array([plek(u, q) for q in np.linspace(-4.5, ruimte + 0.35, max(4, int(ruimte / 1.2) + 5))])
        if all(vrij(*plek(u, q), 0.2) for q in (-3.0, diep / 2)) and not buur(P[:3]).any():
            strook(P - t * 1.25, P + t * 1.25, TEGEL[int(rng.integers(3))])
            gaten.append((u - 1.45, u + 1.45))
    if not huis:
        return "gazon"
    # --- erfgrens langs de stoep, met een opening voor pad en oprit
    helling = float(np.ptp([hoogte(plek(u, q)) for u in (uit0, uit1) for q in (0.4, diep)]))
    kans = rng.random()
    soort = "muur" if kans < 0.22 else "haag" if kans < 0.68 else "hekje" if kans < 0.84 else "open"
    if soort in ("muur", "hekje") and (helling > 1.5 or uit1 - uit0 > 28):
        soort = "haag"  # een haag volgt de grond, een muurtje wordt een trap
    stukken, u = [], uit0
    for g0, g1 in sorted(gaten):
        stukken.append((u, g0))
        u = max(u, g1)
    stukken = [q for q in (*stukken, (u, uit1)) if q[1] - q[0] > 0.7]
    if soort != "open":
        for q in stukken:
            _erfgrens(out, lambda s: plek(s, diep), diep, q, soort, st, rng, hoogte, vrij, inst)
    t3, n3 = np.array([t[0], 0, t[1]]), np.array([normaal[0], 0, normaal[1]])
    if not laan and (soort == "hekje" and kans < 0.79 or kans < 0.10 and soort == "muur"):
        m = plek(deur, diep)
        if vrij(*m, 0.88) and abs(hoogte(m - 0.85 * t) - hoogte(m + 0.85 * t)) < 0.075:
            inst(
                "bd_poort_tuin" if soort == "hekje" else "bd_poort_ijzer", *m, 0.845, np.arctan2(normaal[0], normaal[1])
            )
    if soort == "muur":  # penanten naast het pad
        for u in gaten[0]:
            m = plek(u, diep)
            if not vrij(*m, 0.3):
                continue
            c = np.array([m[0], hoogte(m), m[1]])
            out.box(st["wall"], c + UP * 0.45, t3, n3, 0.42, 1.3, 0.42, st["tint"], True)
            out.box("stone", c + UP * 1.14, t3, n3, 0.54, 0.12, 0.54, np.array([0.82, 0.79, 0.73]), True)
    # --- haag tussen de buren; staat er links iemand, dan heeft die hem al
    los = lambda u: not any(g0 < u < g1 for g0, g1 in gaten)
    for u, doe in ((uit1, True), (uit0, links >= 5.0)):
        if doe and diep > 2.6 and rng.random() < 0.6 and los(u):
            _erfgrens(
                out, lambda s, u=u: plek(u, s), 0, (0.4, min(diep - 0.3, 16.0)), "haag", st, rng, hoogte, vrij, inst
            )
    # --- planten langs de gevel en achter de erfgrens
    for u in np.arange(0.5, L, 1.05):
        if los(u) and rng.random() < 0.72:
            m = plek(u + rng.uniform(-0.2, 0.2), 0.55)
            inst("eu_flowers" if rng.random() < 0.42 else "bush", *m, rng.uniform(0.26, 0.5), rng.random() * 6.28)
    if diep > 2.4:
        for u0, u1 in stukken:
            for u in np.arange(u0 + 0.6, u1 - 0.3, 1.9)[:14]:
                if rng.random() < 0.45:
                    m = plek(u, diep - 0.85)
                    inst("eu_flowers" if rng.random() < 0.6 else "bush", *m, rng.uniform(0.3, 0.6), rng.random() * 6.28)
    # --- een boompje
    if diep > 6.5 and rng.random() < 0.45:
        u, q = rng.uniform(uit0 + 1.5, uit1 - 1.5), rng.uniform(3.4, min(diep - 2.0, 14.0))
        if los(u) and vrij(*plek(u, q), 2.0) and not buur(np.array([plek(u, q)])).any():
            inst(BOMEN[int(rng.integers(len(BOMEN)))], *plek(u, q), rng.uniform(0.75, 1.0), rng.random() * 6.28)
    # --- terras naast het pad
    if diep > 4.4 and rng.random() < 0.26:
        aan_links = deur > L / 2
        u = (0.4 + deur - 1.6) / 2 if aan_links else (deur + 1.6 + L - 0.4) / 2
        half = min(1.5, abs(u - deur) - 1.0)
        if half > 0.9 and los(u):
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
