"""Eén gebouw tekenen: gevels, dak, torens en sokkel (15.21).

Wat voor huis er komt te staan, hangt af van de buren en gaat daarom op volgorde, in world.py. Het tekenen zelf hangt nergens
van af en is het meeste werk. Dat staat hier los, zodat ploeg.py het over meer processen kan verdelen. De uitkomst is precies
gelijk aan die van een enkel proces."""

from __future__ import annotations

import math

import cv2
import mapbox_earcut as earcut
import numpy as np
from shapely import STRtree, box, intersects_xy, points

from . import bouwboek, buildings, dakvorm, europa, gevels, kappen, pandvorm
from .glb import flat_normals

DICHTBIJ = 90.0  # m: alleen wat je vanaf de weg goed ziet krijgt ramen in 3D
PER_TAAK = 24  # panden tegelijk naar een ander proces: los versturen kost meer dan het tekenen van een schuurtje


class Buren:
    """Staat er op een plek een ander gebouw? (overstek en ramen niet in het huis van de buren)"""

    def __init__(self, vlakken):
        """vlakken: het grondvlak van elk pand (shapely), of None."""
        self.vlakken, self.boom = vlakken, None

    def __getstate__(self):
        return self.vlakken

    def __setstate__(self, vlakken):
        self.vlakken, self.boom = vlakken, None

    def __call__(self, q, zelf):
        """Punten (n, 2) -> per punt of er een ander pand dan `zelf` staat."""
        q = np.asarray(q, float)
        uit = np.zeros(len(q), bool)
        if len(q):
            for i in self._zoek(box(*q.min(0), *q.max(0))).tolist():  # een paar buren, met al deze punten tegelijk
                if i != zelf:
                    uit |= intersects_xy(self.vlakken[i], q[:, 0], q[:, 1])
        return uit

    def binnen(self, x, z, straal) -> bool:
        """Staat er een gebouw binnen `straal` meter van dit punt?"""
        self.boom = self.boom or STRtree(self.vlakken)
        return len(self.boom.query(points([x, z]).buffer(straal), predicate='intersects')) > 0

    def _zoek(self, vorm):
        if self.boom is None:
            self.boom = STRtree(self.vlakken)
        return self.boom.query(vorm)


def delen(out) -> dict:
    """Driehoeken van een buildings.Out als matrices per materiaal: {materiaal: (plek, uv, kleur)}."""
    return {m: tuple(np.array(v) for v in d) for m, d in out.d.items() if len(d[0])}


def teken(bij_buren: Buren, *panden) -> list:
    """Tekent een stel panden -> per pand (delen, rook, tellingen). Een pand is wat world.py erover weet (dict)."""
    return [_kerk(p) if p.get('kerk') else _pand(bij_buren, p) for p in panden]


def verdeel(ploeg, bij_buren: Buren, panden):
    """Alle panden over de processen verdelen; de uitkomsten komen in dezelfde volgorde terug."""
    for groep in ploeg.verdeel(teken, bij_buren, [panden[i : i + PER_TAAK] for i in range(0, len(panden), PER_TAAK)]):
        yield from groep


def _kerk(p) -> tuple:
    """Een kerk zonder model in het bouwboek."""
    out = buildings.Out()
    P, base, rect, brng, reg, fac, roofc, area, t = (
        p[k] for k in ('P', 'base', 'rect', 'brng', 'reg', 'fac', 'roofc', 'area', 't')
    )
    col_c = (
        np.clip(np.array([0.86, 0.80, 0.68]) * 0.6 + fac * 0.4, 0.3, 0.95)
        if reg in ("med", "alps")
        else np.clip(fac, 0.3, 0.9)
    )
    buildings.church(
        out,
        P,
        base,
        rect,
        brng,
        reg,
        col_c,
        np.clip(np.power(np.clip(roofc * 1.1, 0.1, 0.9), 2.2) * 1.28, 0.03, 0.9),
        campanile=area > 110 and t.get("building") != "chapel",
    )
    return delen(out), out.rook, {}


def _pand(bij_buren, p) -> tuple:
    """Een gewoon gebouw."""
    out, tel = buildings.Out(), dict(verre_ramen=0)
    P, base, top, maaiveld, area, rect, t = (p[k] for k in ('P', 'base', 'top', 'maaiveld', 'area', 'rect', 't'))
    st, plan, vorm, stukken, hoven, brng = (p[k] for k in ('st', 'plan', 'vorm', 'stukken', 'hoven', 'brng'))
    edges, door_i, puien, voet, vast = (p[k] for k in ('edges', 'door_i', 'puien', 'voet', 'vast'))
    dr, gable, slot, roofc = (p[k] for k in ('dr', 'gable', 'slot', 'roofc'))
    detailed = dr < DICHTBIJ
    gevel = gevels.gevel if plan else buildings.facade
    (rw_, rh_) = rect[1]
    rect_area = max(rw_ * rh_, 1e-6)
    buren = lambda q: bij_buren(q, p['nr'])
    for k, (a, b, L, nrm2, facing, dw) in enumerate(edges):
        # van ver: alleen ramen in gevels die vanaf de route te zien kunnen zijn
        zicht = detailed or np.dot(nrm2, p['naar_weg']) > -0.35 * dr
        if vorm:
            along = (b - a) / L
            blind = buren(a + along * L * np.array([[0.2], [0.5], [0.8]]) + nrm2 * 0.45).all()
            for u0, u1, laag, lijn in stukken[k]:
                if u1 - u0 < 0.05:
                    continue
                laag = max(laag, 0.4)
                deur = k == door_i and u0 <= L / 2 <= u1
                mooi = detailed and not blind and (facing or L > 4)
                gevel(
                    out,
                    a + along * u0,
                    a + along * u1,
                    base,
                    base + 0.2 + laag,
                    nrm2,
                    st,
                    brng,
                    detailed=mooi,
                    street=facing,
                    door=deur,
                    puien=[(s0 - u0, s1 - u0) for s0, s1 in puien.get(k, ()) if s1 > u0 and s0 < u1],
                )
                dakvorm.geveltop(out, a, along, nrm2, base + 0.2, laag, lijn, st, ramen=mooi)
                if not detailed and zicht and not blind:
                    tel['verre_ramen'] += buildings.ramen_ver(
                        out, a + along * u0, a + along * u1, base, base + 0.2 + laag, nrm2, st, slot
                    )
            continue
        blind = plan and vast and buren(a + (b - a) * np.array([[0.2], [0.5], [0.8]]) + nrm2 * 0.35).all()
        gevel(
            out,
            a,
            b,
            base + (0.2 if voet else 0),
            top,
            nrm2,
            st,
            brng,
            detailed=detailed and not blind and (facing or k == door_i or L > 4),
            street=facing,
            door=(k == door_i and not voet),
            puien=puien.get(k, ()),
        )
        if not detailed and zicht and not blind:
            tel['verre_ramen'] += buildings.ramen_ver(out, a, b, base, top, nrm2, st, slot)
    if hoven and not vorm:
        pandvorm.hofmuren(out, hoven, base + (0.2 if voet else 0), top, st, brng, gevel, detailed)
    if voet:
        pandvorm.sluitvlak(out, P, hoven, maaiveld + voet, 'stone', np.full(3, 0.47), False)
    rtint = np.clip(roofc * 1.15, 0.08, 0.95)  # de daktextuur is grijs (structuur), de kleur komt hiervandaan
    if not gable and not vorm and not (plan and europa.tag(t, 'roof:colour', 'roof:color')):
        rtint = np.clip(rtint * 0.62, 0.25, 0.62)  # platte daken: grijs grind/bitumen, nooit spierwit
    else:
        # vertexkleuren worden in de browser als lineair gelezen: zonder omrekenen worden pannen zalmroze/wit
        rtint = np.clip(np.power(rtint, 2.2) * 1.28, 0.03, 0.9)
        rtint = 0.86 * (0.78 * rtint + 0.22 * rtint.mean())  # verweerd: pannen zijn nooit knaloranje
    assen = None
    if plan and not vorm:
        box = cv2.boxPoints(rect).astype(float)
        if np.linalg.norm(box[1] - box[0]) > np.linalg.norm(box[2] - box[1]):
            box = np.roll(box, -1, axis=0)
        straat = edges[door_i][3] if door_i >= 0 else None
        dwars = {'across': True, 'along': False}.get(t.get('roof:orientation'))
        assen = kappen.dak(out, P, box, top, st, rtint, detailed, straat, dwars, hoven, pandvorm.dakrichting(t))
        if assen and plan.ontwerp.gebruik in bouwboek.GEBED:
            kappen.torens(assen, st, rtint, dr < 155)
    if assen:
        tel['bouwboek_daken'] = 1
    elif vorm:
        zone = st['zone']
        dakvorm.veilig(
            dakvorm.binnenmuren,
            out,
            vorm,
            base + 0.2,
            st,
            brng,
            ver=not detailed,
            facade=gevel,
        )
        heel = dakvorm.veilig(
            dakvorm.dak,
            out,
            vorm,
            base + 0.2,
            st,
            rtint,
            np.array([0.48, 0.5, 0.5]),
            brng,
            breed=0.0 if st['plain'] and area < 30 else 0.75 if zone == 'alpen' else 0.4,
            dicht=detailed,
            buur=buren,
            zonnig=0.3 if zone in ('laagland', 'noordzee', 'midden', 'alpen') else 0.1,
        )
        if not heel:
            dakvorm.kaal_dak(out, vorm, base + 0.2, st, rtint)
        if dr < 150:
            dakvorm.veilig(dakvorm.opbouw_plat, out, vorm, base + 0.2, brng)
        tel['echte_daken'] = 1
    elif plan or hoven:
        # Beschadigde kap of onbekend profiel. Binnenplaatsen en binnenhoeken blijven open.
        pandvorm.sluitvlak(out, P, hoven, top, st['roof'], rtint, True)
        tel['platte_terugval'] = 1
        tel['terugval'] = 1
    elif gable:
        box = cv2.boxPoints(rect)
        e0, e1 = np.linalg.norm(box[1] - box[0]), np.linalg.norm(box[2] - box[1])
        if e0 > e1:  # box[0]->box[1] = korte zijde
            box = np.roll(box, -1, axis=0)
        pitch = st["pitch"]
        # dak nooit hoger dan ~1,1 × de gevel en hooguit 7 m (brede gebouwen kregen piramides van 12 m)
        half_w = float(min(e0, e1)) / 2
        rise_max = min(7.0, max(2.2, 1.1 * (top - base)))
        if half_w * math.tan(math.radians(pitch)) > rise_max:
            pitch = math.degrees(math.atan2(rise_max, max(half_w, 0.4)))
            st["pitch"] = pitch
        buildings.gable_roof(
            out,
            box.astype(float),
            top,
            pitch,
            st["roof"],
            rtint,
            st["wall"],
            st["tint"],
            brng,
            hip=st.get("hip", False),
        )
        if detailed and area / rect_area > 0.88:
            buildings.roof_detail(out, box.astype(float), top, st)
    else:
        tri = earcut.triangulate_float64(P.astype(np.float64), np.array([len(P)], np.uint32))
        if len(tri):
            arr = np.array([[P[i][0], top, P[i][1]] for i in tri])
            nr = flat_normals(arr)
            for kk in range(0, len(arr), 3):
                if nr[kk, 1] < 0:
                    arr[[kk + 1, kk + 2]] = arr[[kk + 2, kk + 1]]
            flatcol = rtint if (t.get("roof:colour") or t.get("roof:color")) else np.array([0.48, 0.5, 0.5])
            out.tri(
                st["roof"] if t.get("roof:material") else "eu_zink", list(arr), [(v[0], v[2]) for v in arr], flatcol
            )
            for a, b, L, nrm2, facing, dw in edges:  # dakrand
                a3, b3 = np.array([a[0], 0, a[1]]), np.array([b[0], 0, b[1]])
                buildings.Out.box(
                    out,
                    st["wall"],
                    (a3 + b3) / 2 + np.array([0, top + 0.2, 0]) - np.array([nrm2[0], 0, nrm2[1]]) * 0.12,
                    (b3 - a3) / max(L, 1e-6),
                    np.array([nrm2[0], 0, nrm2[1]]),
                    L,
                    0.45,
                    0.25,
                    st["tint"],
                )
    if p['bloot'] is not None:  # sokkel tot in de grond, per gevel zo diep als nodig
        for (a, b, L, nrm2, _, _), bloot in zip(edges, p['bloot']):
            n3, t3 = np.array([nrm2[0], 0, nrm2[1]]), np.array([(b - a)[0], 0, (b - a)[1]]) / L
            m3 = np.array([(a + b)[0] / 2, 0, (a + b)[1] / 2])
            if bloot < -0.4:
                continue
            hoog = max(0.3, bloot + 0.5)
            # een lage sokkel is van steen; is hij hoger, dan is het een souterrain in dezelfde muur
            mat, kl = ("stone", np.full(3, 0.62)) if bloot < 0.55 else (st["wall"], np.asarray(st["tint"]) * 0.88)
            out.box(mat, m3 + [0, base + 0.02 - hoog / 2, 0] - n3 * 0.1, t3, n3, L + 0.04, hoog, 0.28, kl)
            if bloot > 1.7 and L > 3 and detailed and not st["plain"]:
                for u in np.arange(1.5, L - 1.0, 2.9):
                    w3 = np.array([a[0], base - 0.85, a[1]]) + t3 * u + n3 * 0.05
                    out.box("trim", w3, t3, n3, 0.96, 0.66, 0.05, st.get("trim", np.full(3, 0.9)))
                    out.box("glass", w3 + n3 * 0.02, t3, n3, 0.82, 0.52, 0.05, np.array([0.10, 0.12, 0.14]))
        tel['sokkels'] = 1
    return delen(out), out.rook, tel
