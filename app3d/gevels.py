"""Straatgevels uit het bouwboek. Dichtbij echte diepte voor erkers, portieken, kozijnen en balkons.
Platte details liggen op één vlak per kleur. Ver van de weg blijft alleen de hoofdvorm staan.
"""

import math
import numpy as np

from .bouwboek import GEBED

OP = np.array([0.0, 1.0, 0.0])
GLAS = np.array([0.074, 0.12, 0.151])
DONKER = np.array([0.045, 0.053, 0.06])
HOUT = np.array([0.16, 0.088, 0.048])
STEEN = np.array([0.64, 0.59, 0.49])
WIT = np.array([0.84, 0.81, 0.72])
BRONS = np.array([0.55, 0.34, 0.12])


def drie(q):
    return np.array([q[0], 0.0, q[1]])


class Vlak:
    """Lokale maten langs, omhoog en uit de gevel."""

    def __init__(self, out, oorsprong, langs, normaal):
        self.o, self.a, self.t, self.n = out, oorsprong, langs, normaal

    def deel(self, naam):
        """In de spelwereld direct samenvoegen, in de onderdelenexport een losse groep."""
        if not hasattr(self.o, 'deel'):
            return self
        return Vlak(self.o.deel(naam), self.a, self.t, self.n)

    def p(self, x, y, d=0.0):
        return self.a + self.t * x + OP * y + self.n * d

    def blok(self, x, y, w, h, dik, kleur, d=0.0, mat='trim', rondom=False):
        if min(w, h, dik) > 0.001:
            self.o.box(mat, self.p(x, y + h / 2, d + dik / 2), self.t, self.n, w, h, dik, kleur, rondom)

    def plaat(self, x, y, w, h, d, kleur, mat='trim'):
        if min(w, h) > 0.001:
            p = self.p(x - w / 2, y, d)
            a, b = self.t * w, OP * h
            self.o.quad(mat, p, p + a, p + a + b, p + b, kleur, [(0, 0), (w, 0), (w, h), (0, h)])

    def streep(self, x, y, u, v, d, dikte, kleur):
        L = math.hypot(u - x, v - y)
        if L < 0.001:
            return
        a, b = self.p(x, y, d), self.p(u, v, d)
        r = (OP * (u - x) - self.t * (v - y)) * dikte / (2 * L)
        self.o.quad('trim', a - r, b - r, b + r, a + r, kleur)

    def schijf(self, x, y, r, d, kleur, n=16, mat='trim'):
        """Een ronde schijf op de gevel."""
        p = self.p(x, y, d)
        voor = self.p(x + r, y, d)
        for k in range(1, n + 1):
            hoek = math.tau * k / n
            q = self.p(x + r * math.cos(hoek), y + r * math.sin(hoek), d)
            self.o.tri(mat, [p, voor, q], [(0, 0), (1, 0), (0, 1)], kleur)
            voor = q

    def boog(self, x, y, w, h, d, kleur, spits=False, mat='glass'):
        """Boog met verticale dagkanten. Een lancetvenster krijgt een verhoogde spits."""
        r = w / 2
        v = min(h * 0.45, r * (1.55 if spits else 1))
        voet = y + h - v
        self.plaat(x, y, w, h - v, d, kleur, mat)
        a = self.p(x + r, voet, d)
        mid = self.p(x, voet, d)
        for k in range(1, 11):
            hoek = k * math.pi / 10
            z = math.sin(hoek)
            b = self.p(x + r * math.cos(hoek), voet + v * (z * (1 - 0.45 * abs(math.cos(hoek))) if spits else z), d)
            self.o.tri(mat, [mid, a, b], [(0, 0), (1, 0), (0, 1)], kleur)
            a = b


def vakken(lengte, st):
    """Verdeelt een gevel in gelijke vakken met elk een raam of de deur. -> (aantal, vak van de deur, breedte)"""
    plan = st['plan']
    ontwerp = plan.ontwerp
    aantal = max(1, min(48, int((lengte - 0.27) / st['spacing'] + 0.46)))
    if ontwerp.gevel in ('zuil', 'portiek', 'lijst', 'boog') and aantal >= 3 and aantal % 2 == 0:
        aantal -= 1
    deur = [0, aantal // 2, aantal - 1][st['door_side']]
    return aantal, deur, lengte / aantal


def entree(v, x, y, b, h, st, stijl):
    """De voordeur met omlijsting, in de stijl van het ontwerp."""
    trim, kleur = st['trim'], st['shutter_col']
    w = min(1.17, b * 0.61)
    h = min(h - 0.32, 2.4)
    if h < 1.6:
        return
    if stijl in ('boog', 'arcade', 'zuil'):
        v.boog(x, y, w + 0.34, h + 0.21, 0.06, STEEN, mat='trim')
        v.boog(x, y, w, h + 0.07, 0.079, kleur, mat='door')
    else:
        v.blok(x, y, w + 0.23, h + 0.11, 0.12, trim)
        v.plaat(x, y, w, h, 0.135, kleur, 'door')
        paneel = st.get('afwerking', {}).get('deurblad')
        if paneel == 'strook':
            v.plaat(x - w * 0.2, y + h * 0.14, w * 0.257, h * 0.766, 0.15, GLAS, 'glass')
            for i in range(1, 5):
                v.plaat(x + w * 0.16, y + h * i / 5, w * 0.51, 0.02, 0.156, kleur * 0.51)
        elif paneel == 'glaslat':
            for i in range(4):
                v.plaat(x, y + h * (0.37 + 0.143 * i), w * 0.55, h * 0.092, 0.15, GLAS, 'glass')
        elif paneel == 'bovenlicht':
            v.plaat(x, y + h * 0.759, w * 0.872, h * 0.194, 0.154, GLAS, 'glass')
            for i in (-1, 0, 1):
                v.plaat(x + w * 0.218 * i, y + h * 0.759, 0.026, h * 0.194, 0.166, trim)
            for i in (-1, 1):
                v.blok(x + i * w * 0.204, y + 0.17, w * 0.335, h * 0.54, 0.021, kleur * 0.62, 0.136)
            v.plaat(x, y + h * 0.68, w * 0.349, 0.057, 0.168, BRONS)
        elif paneel == 'verticaal':
            for i in range(-3, 4):
                v.plaat(x + i * w * 0.136, y + 0.076, 0.014, h - 0.152, 0.144, kleur * 0.42)
            v.plaat(x, y + h * 0.577, w * 0.411, h * 0.285, 0.16, GLAS, 'glass')
        else:
            v.plaat(x, y + h * 0.63, w * 0.74, h * 0.29, 0.153, GLAS, 'glass')
            v.plaat(x, y + h * 0.625, 0.045, h * 0.3, 0.17, trim)
            for teken in (-1, 1):
                v.plaat(x + teken * w * 0.21, y + 0.14, w * 0.34, h * 0.405, 0.158, kleur * 0.69)
    v.blok(x + w * 0.33, y + h * 0.435, 0.135, 0.046, 0.09, BRONS, 0.14, 'metal', True)
    v.blok(x, y - 0.13, w + 0.38, 0.16, 0.35, STEEN)
    if stijl in ('portaal', 'portiek', 'kader', 'latten', 'erker', 'band', 'paneel'):
        v.blok(x, y + h + 0.13, min(b - 0.12, w + 0.71), 0.12, 0.66, trim if stijl != 'kader' else DONKER)
        if stijl == 'portaal':
            for teken in (-1, 1):
                v.blok(x + teken * (w / 2 + 0.18), y, 0.115, h + 0.14, 0.29, STEEN)


def erker(v, x, y, b, h, st):
    """Driezijdige erker, ook schuin vanaf het fietspad te zien."""
    w, trim = min(3.1, b - 0.24), st['trim']
    punten = [(-0.5 * w, 0), (-0.32 * w, 0.64), (0.32 * w, 0.64), (0.5 * w, 0)]
    for (u, d), (u1, d1) in zip(punten, punten[1:]):
        a = v.p(x + u, y, d)
        t = v.p(x + u1, y, d1) - a
        L = np.linalg.norm(t)
        t /= L
        vlak = Vlak(v.o, a, t, np.cross(t, OP))
        vlak.blok(L / 2, 0, L + 0.03, 0.67, 0.06, st['tint'], -0.03, st['wall'])
        vlak.blok(L / 2, 0.67, L + 0.06, h - 0.8, 0.1, trim, -0.05)
        vlak.plaat(L / 2, 0.76, L - 0.11, h - 1.0, 0.07, GLAS, 'glass')
        vlak.plaat(L / 2, h - 0.61, L - 0.08, 0.055, 0.086, trim)
        if L > 1:
            vlak.plaat(L / 2, 0.75, 0.07, h - 0.94, 0.09, trim)
        vlak.blok(L / 2, 0.61, L + 0.09, 0.105, 0.15, STEEN, -0.045)
    v.blok(x, y + h - 0.14, w + 0.15, 0.14, 0.82, trim)
    v.blok(x, y + h, w + 0.19, 0.07, 0.86, DONKER)


def balkon(v, x, y, b, stijl, st):
    """Een balkon voor een raam. Een Frans balkon is alleen een hek."""
    hout = stijl in ('houtbalkon', 'chalet')
    frans = stijl == 'fransbalkon'
    d = 0.24 if frans else 1.04
    w = min(b - 0.12, 3.8)
    kleur = HOUT if hout else DONKER
    v.blok(x, y - 0.125, w + 0.1, 0.134, d, STEEN if not hout else HOUT)
    if hout:
        for i in range(3):
            v.blok(x, y + 0.13 + i * 0.28, w, 0.21, 0.08, HOUT * 1.6, d - 0.06, 'eu_eiken', True)
    else:
        if not frans:
            v.blok(x, y + 0.1, w, 0.72, 0.045, st['shutter_col'] * 0.6 + GLAS, 0.96, 'glass', True)
        for u in np.linspace(-w / 2, w / 2, 8 if frans else 3):
            v.plaat(x + u, y, 0.044, 0.98, d + 0.015, kleur)
    v.blok(x, y + 0.91, w + 0.06, 0.07, 0.08, kleur, d - 0.055, rondom=True)
    for s in (-1, 1):
        v.blok(x + s * w / 2, y, 0.06, 0.94, d, kleur)


def raamdetail(v, x, y, w, h, st, stijl):
    """Ondiepe streekeigen afwerking op het onderste straatniveau."""
    soort = st['streekdetail']
    t = st['trim']
    k = st['shutter_col']
    z = y + h + 0.091
    if soort == 'rollaag':
        v.plaat(x, z, w + 0.26, 0.175, 0.203, HOUT * 1.35)
        for i in (-1, 0, 1):
            v.plaat(x + i * (w / 2 + 0.071), z, 0.085, 0.17, 0.206, STEEN)
    elif soort == 'vlecht':
        for s in (-1, 1):
            v.streep(x + s * (w / 2 + 0.09), z + 0.03, x, z + 0.18, 0.208, 0.105, HOUT)
    elif soort == 'latei':
        v.blok(x, z, w + 0.39, 0.152, 0.219, STEEN * 0.84)
        v.plaat(x, y + h * 0.48, w, 0.092, 0.12, t)
    elif soort == 'dagkant':
        for s in (-1, 1):
            v.plaat(x + s * (w / 2 + 0.115), y - 0.058, 0.07, h + 0.144, 0.098, STEEN * 0.86)
        v.plaat(x, z, w + 0.34, 0.158, 0.202, STEEN * 0.86)
    elif soort == 'sluitsteen':
        v.plaat(x, z, w + 0.29, 0.126, 0.202, STEEN)
        v.blok(x, z - 0.02, 0.195, 0.209, 0.218, t)
    elif soort == 'snijwerk':
        v.plaat(x, z, w + 0.41, 0.093, 0.201, t)
        for s in (-1, 1):
            v.streep(x + s * w * 0.54, z + 0.11, x, z + 0.235, 0.203, 0.07, t)
    elif soort == 'boeiboord':
        v.plaat(x, z, w + 0.37, 0.14, 0.201, WIT)
        v.plaat(x, y + h * 0.48, w, 0.059, 0.118, WIT)
    elif soort == 'rooster' and stijl not in ('balkon', 'fransbalkon', 'veranda'):
        for i in (-2, -1, 0, 1, 2):
            v.plaat(x + i * w * 0.195, y - 0.03, 0.027, h * 0.61, 0.159, DONKER)
        v.plaat(x, y + h * 0.53, w + 0.08, 0.05, 0.164, DONKER)
    elif soort == 'luifelpan':
        v.blok(x, z, w + 0.33, 0.081, 0.302, [0.44, 0.185, 0.094])
        v.plaat(x, z - 0.06, w + 0.3, 0.071, 0.26, HOUT)
    elif soort == 'console':
        for s in (-1, 1):
            v.blok(x + s * w * 0.35, y - 0.31, 0.13, 0.16, 0.147, STEEN)
    elif soort == 'liseen':
        v.plaat(x, z, w + 0.36, 0.086, 0.21, t)
        v.plaat(x, z + 0.09, w * 0.86, 0.072, 0.207, k)


def streekgevel(v, L, H, fh, st):
    """Details die een gevel bij zijn streek laten horen, zoals een boeiboord, houtsnijwerk of tandlijst. Vooral op gebouwen van voor 1960."""
    plan = st['plan']
    o = plan.ontwerp
    detail = st['streekdetail']
    trim = st['trim']
    if plan.jaar < 1960 and o.gebruik not in GEBED:
        if detail in ('boeiboord', 'snijwerk', 'liseen'):
            for x in (0.084, L - 0.084):
                v.blok(x, 0.43, 0.154, H - 0.58, 0.059, trim)
        if detail in ('schoor', 'windveer', 'tandlijst') and plan.dak != 'plat':
            n = min(18, max(3, round(L / (0.56 if detail == 'tandlijst' else 1.53))))
            for x in np.linspace(0.32, L - 0.32, n):
                if detail == 'schoor':
                    v.blok(x, H - 0.258, 0.123, 0.143, 0.424, HOUT)
                    v.blok(x, H - 0.39, 0.123, 0.133, 0.298, HOUT)
                else:
                    v.blok(x, H - 0.275, 0.153, 0.149, 0.192, HOUT if detail == 'windveer' else trim)
    if o.gebruik == 'station' and H > 3.04:
        # Stationsklok aan de voorgevel. Dunne plaat, drie wijzers.
        x, z = L / 2, min(H - 0.48, 3.04)
        if o.gevel not in ('luifel', 'zuil'):
            v.blok(x, z - 0.49, min(10, L - 0.32), 0.125, 0.87, st['shutter_col'])
        v.schijf(x, z, 0.394, 0.225, DONKER, 20)
        v.schijf(x, z, 0.346, 0.234, WIT, 20)
        for i in range(12):
            dx, dy = math.sin(i * math.pi / 6), math.cos(i * math.pi / 6)
            v.streep(x + dx * 0.258, z + dy * 0.258, x + dx * 0.332, z + dy * 0.332, 0.238, 0.025, DONKER)
        v.streep(x, z, x - 0.144, z + 0.107, 0.24, 0.04, DONKER)
        v.streep(x, z, x + 0.209, z + 0.139, 0.243, 0.029, DONKER)
        v.streep(x, z, x + 0.043, z - 0.241, 0.246, 0.016, [0.66, 0.04, 0.02])
    if o.gebruik == 'school' and plan.jaar >= 1950 and fh > 2.65 and L > 6:
        v.blok(L / 2, fh - 0.13, L - 0.26, 0.104, 0.46, st['shutter_col'])
    if o.gebruik == 'horeca' and L > 5 and fh > 2.6:
        # Uithangbord aan de hoek met twee ophangbeugels.
        v.blok(0.29, 2.48, 0.048, 0.048, 0.72, DONKER, 0.05, rondom=True)
        for s in (0.3, 0.62):
            v.blok(0.29, 2.38, 0.025, 0.12, 0.02, BRONS, s, rondom=True)
        v.blok(0.29, 2.01, 0.071, 0.38, 0.51, st['shutter_col'], 0.2, rondom=True)
        v.blok(0.29, 2.05, 0.075, 0.031, 0.427, BRONS, 0.24, rondom=True)


def venster(v, x, y, b, fh, st, stijl, verdieping, voor, k):
    """Eén raam met kozijn, roeden en wat erbij hoort (luiken, balkon, bloembak). `voor` = straatkant, `k` = hoeveelste
    vak."""
    plan = st['plan']
    oud = plan.jaar < 1946
    trim = st['trim']
    luik = stijl == 'luik'
    breed = stijl in ('band', 'paneel', 'glasband', 'kader')
    bal = (
        voor and verdieping and (stijl in ('houtbalkon', 'chalet', 'fransbalkon') or (stijl == 'balkon' and k % 2 == 0))
    )
    w = min(b * (0.79 if breed else 0.41 if luik else 0.49 if oud else 0.61), 2.6 if breed else 1.82)
    if 'raamfactor' in st and not (breed or bal):
        w = min(w * st['raamfactor'], b * (0.422 if luik else 0.71))
    borst = 0.16 if bal or stijl in ('kader', 'glasband', 'latten') else 0.76 if oud else 0.83
    h = min(fh - borst - 0.4, 2.27 if bal or breed else 1.8 if oud else 1.56)
    if h < 0.42 or w < 0.45:
        return
    y0 = y + borst
    glas = GLAS * (0.73 + 0.095 * ((k * 17 + verdieping * 3 + plan.zaad) % 6))
    if not voor and plan.ontwerp.gebruik in ('vrij', 'rij') and (k + verdieping) % 3 == 0:
        w *= 0.64
        y0 += h * 0.24
        h *= 0.68
    if stijl in ('boog', 'arcade') and not verdieping:
        v.boog(x, y + 0.15, w + 0.49, fh - 0.38, 0.05, STEEN, mat='trim')
        v.boog(x, y + 0.16, w + 0.23, fh - 0.56, 0.07, glas)
        for s in (-1, 1):
            v.blok(x + s * (w / 2 + 0.2), y + 0.08, 0.16, fh * 0.62, 0.18, STEEN)
        v.plaat(x, y + 0.19, 0.07, fh - 0.64, 0.097, trim)
        return
    if stijl == 'erker' and voor and not verdieping and b > 2.05 and k == 0:
        erker(v.deel('erker'), x, y, b, min(fh - 0.2, 2.68), st)
        return
    # Slank kozijn (15.9): vier latten met de ruit erin terug, en dunne roeden vlak voor het glas. Tot en met 15.8 lag het
    # glas vóór het kozijn, als een sticker op de muur.
    v.plaat(x, y0, w, h, 0.02, glas, 'glass')
    v.blok(x, y0 - 0.07, w + 0.14, 0.07, 0.1, trim)
    v.blok(x, y0 + h, w + 0.14, 0.07, 0.1, trim)
    for s in (-1, 1):
        v.blok(x + s * (w / 2 + 0.035), y0, 0.07, h, 0.1, trim)
    if voor and (plan.zaad + k * 13 + verdieping * 3) % 5 == 0:
        v.plaat(x, y0 + h * 0.71, w, h * 0.29, 0.03, trim * 0.58)
    verdeling = st.get('afwerking', {}).get('roeden') if voor and not bal else None
    if verdeling == 'zesruit':
        for s in (-1, 1):
            v.plaat(x + s * w / 6, y0, 0.042, h, 0.038, trim)
        v.plaat(x, y0 + h * 0.55, w, 0.045, 0.042, trim)
    elif verdeling == 'boven':
        v.plaat(x, y0, 0.057, h * 0.71, 0.038, trim)
        v.plaat(x, y0 + h * 0.71, w, 0.054, 0.042, trim)
    elif verdeling == 'asymmetrisch':
        v.plaat(x - w * 0.204, y0, 0.062, h, 0.038, trim)
        v.plaat(x - w * 0.352, y0 + h * 0.555, w * 0.296, 0.049, 0.042, trim)
    elif verdeling == 'panorama' and w > 1.18:
        for i in (-1, 1):
            v.plaat(x + w * 0.32 * i, y0, 0.046, h, 0.038, trim)
    elif stijl != 'glasband' or w > 1.6:
        v.plaat(x, y0, 0.056, h, 0.038, trim)
    if verdeling not in ('zesruit', 'boven', 'asymmetrisch') and (oud or stijl in ('kruisraam', 'chalet', 'vakwerk')):
        v.plaat(x, y0 + h * 0.67, w, 0.052, 0.041, trim)
        if stijl in ('kruisraam', 'zuil', 'lijst', 'vakwerk', 'trap', 'hals'):
            v.plaat(x, y0 + h * 0.31, w, 0.04, 0.043, trim)
    if voor:
        if 'streekdetail' in st and not verdieping and plan.jaar < 1960 and not bal:
            raamdetail(v.deel('omlijsting'), x, y0, w, h, st, stijl)
        v.blok(x, y0 - 0.15, w + 0.31, 0.085, 0.19, STEEN)
        if stijl in ('spek', 'lijst', 'zuil', 'trap', 'hals', 'fransbalkon', 'kruisraam'):
            v.blok(x, y0 + h + 0.09, w + 0.31, 0.105, 0.19, STEEN)
    if luik:
        for s in (-1, 1):
            u = x + s * (w * 0.73 + 0.12)
            v.blok(u, y0 - 0.039, w * 0.45, h + 0.08, 0.056, st['shutter_col'], 0.015, 'shutter')
            if voor:
                if st.get('afwerking', {}).get('luik'):
                    v.streep(
                        u - s * w * 0.188,
                        y0 + h * 0.22,
                        u + s * w * 0.188,
                        y0 + h * 0.78,
                        0.078,
                        0.062,
                        st['shutter_col'] * 0.59,
                    )
                for r in (0.19, 0.81):
                    v.plaat(u, y0 + h * r, w * 0.45, 0.067, 0.079, st['shutter_col'] * 0.52)
    if bal:
        balkon(v.deel('balkons'), x, y, b, stijl, st)
    elif voor and stijl in ('chalet', 'luik', 'houtbalkon', 'kruisraam') and (k + plan.zaad) % 3 != 1:
        v.blok(x, y0 - 0.16, w * 0.93, 0.19, 0.3, HOUT)
        v.blok(x, y0 + 0.02, w * 0.88, 0.15, 0.27, [0.038, 0.128, 0.03])
        for i in (-1, 0, 1):
            v.blok(
                x + i * w * 0.28,
                y0 + 0.135,
                0.185,
                0.10,
                0.16,
                [0.6, 0.049, 0.048] if k % 2 else [0.88, 0.61, 0.41],
                0.095,
            )


def bedrijfsgevel(v, L, H, st, voor, puien):
    """Gevel van een werkplaats, garage, kazerne of loods: grote deuren en ramen op gelijke afstand."""
    o = st['plan'].ontwerp
    k = st['shutter_col']
    v.blok(L / 2, H - 0.22, L, 0.2, 0.13, k)
    if H < 2.2:
        return
    m = max(1, min(18, round(L / (3.28 if o.gebruik == 'garage' else 5.2 if o.gebruik == 'brandweer' else 7.5))))
    if o.familie:
        stap = {
            'garage': 3.38,
            'brandweer': 4.97,
            'stal': 8.54,
            'hal': 6.2 if o.gevel == 'dock' else 8.86,
            'sport': 9.2,
            'supermarkt': 6.03,
        }.get(o.gebruik, 6)
        m = max(1, min(16, round(L / stap)))
    if o.gebruik == 'schuur':
        m = 1
    for i in range(m):
        x = (i + 0.5) * L / m
        w = min(4.5, 0.78 * L / m)
        if not voor and o.gebruik in ('garage', 'schuur') and H > 2.6 and L > 4 and i % 2 == 0:
            v.blok(x, H - 1.09, min(w, 1.36), 0.57, 0.063, STEEN)
            v.plaat(x, H - 1.0, min(w, 1.36) - 0.16, 0.41, 0.075, GLAS, 'glass')
        if not voor or (o.gevel == 'ventilatie' and i not in (0, m - 1)):
            if o.gebruik not in ('garage', 'schuur'):
                v.plaat(x, H - 1.38, L / m - 0.33, 0.81, 0.038, GLAS, 'glass')
                v.plaat(x, H - 1.38, 0.085, 0.81, 0.055, STEEN)
                v.blok(x, H - 1.45, L / m - 0.24, 0.09, 0.13, STEEN)
            continue
        if any(a < x + w / 2 and b > x - w / 2 for a, b in puien):
            continue
        h = min(H - 0.56, 4.35 if o.gebruik not in ('schuur', 'garage') else 2.45)
        if o.familie and o.gevel in ('schuif', 'latten', 'dock') and w > 1.5:
            dock = o.gevel == 'dock' and h > 3.01
            onder = 1.09 if dock else 0.2
            v.blok(x, onder, w + 0.13, h - onder + 0.16, 0.15, DONKER)
            v.plaat(x, onder + 0.04, w - 0.08, h - onder + 0.05, 0.16, STEEN if dock else k, 'door')
            if dock:
                for s in (-1, 1):
                    v.blok(x + s * (w * 0.5 - 0.12), 0.3, 0.22, h - 0.15, 0.24, DONKER)
                    v.plaat(x + s * (w * 0.5 - 0.12), 0.56, 0.151, 0.34, 0.26, BRONS)
                v.blok(x, 0.96, w - 0.52, 0.14, 0.45, STEEN)
                v.plaat(x, h * 0.74, w * 0.7, 0.42, 0.18, GLAS, 'glass')
            else:
                v.blok(x, h + 0.18, w + 0.39, 0.091, 0.238, DONKER)
                for u in np.linspace(x - w / 2 + 0.11, x + w / 2 - 0.11, 9):
                    v.plaat(u, 0.24, 0.043, h - 0.18, 0.17, HOUT if o.gevel == 'latten' else k * 0.67)
                v.plaat(x, 0.22, 0.052, h - 0.14, 0.18, DONKER)
                for side in (-1, 1):
                    v.blok(x + side * 0.139, 1.08, 0.045, 0.26, 0.08, DONKER, 0.18, rondom=True)
        elif o.gebruik in ('supermarkt', 'sport') or (o.gebruik == 'hal' and o.gevel == 'band'):
            v.blok(x, 0.21, w + 0.16, h + 0.12, 0.11, k)
            v.plaat(x, 0.24, w, h - 0.04, 0.126, GLAS, 'glass')
            for j in (-1, 0, 1):
                v.plaat(x + j * w * 0.25, 0.24, 0.086, h - 0.04, 0.145, STEEN)
            v.plaat(x, h * 0.72, w, 0.092, 0.146, k)
            v.blok(x, h + 0.22, w + 0.45, 0.15, 0.86, k)
        elif o.gevel == 'boog':
            v.boog(x, 0.2, w + 0.24, h + 0.12, 0.047, STEEN, mat='trim')
            v.boog(x, 0.2, w, h, 0.069, k, mat='door')
        else:
            v.blok(x, 0.2, w + 0.19, h + 0.12, 0.105, STEEN)
            v.plaat(x, 0.2, w, h, 0.118, k, 'door')
            if o.familie and o.gebruik == 'brandweer' and h >= 2.6:
                for z in (0.34, 0.53, 0.72):
                    for s in (-1, 1):
                        v.plaat(x + s * 0.234 * w, z * h, w * 0.438, 0.156 * h, 0.141, GLAS, 'glass')
                v.plaat(x, 0.23, 0.061, h - 0.04, 0.16, WIT)
            elif o.gevel == 'kruis':
                for s in (-1, 1):
                    v.streep(x - s * w / 2, 0.23, x + s * w / 2, h + 0.19, 0.13, 0.106, WIT)
                v.plaat(x, 0.2, 0.079, h, 0.148, WIT)
            else:
                for dh in np.arange(0.5, h, 0.5):
                    v.plaat(x, 0.2 + dh, w, 0.037, 0.13, k * 0.56)
                if h > 2.6:
                    for s in (-1, 0, 1):
                        v.plaat(x + s * w * 0.295, h * 0.62, w * 0.23, 0.37, 0.14, GLAS, 'glass')
        if H > h + 1.63:
            v.plaat(x, H - 1.35, L / m - 0.37, 0.82, 0.04, GLAS, 'glass')


def gevel(out, a, b, base, top, outward, st, rng, *, detailed, street, door, puien=()):
    """Zelfde aanroep als buildings.facade, ook voor losse delen van gemeten panden."""
    L = float(np.linalg.norm(b - a))
    if L < 0.02 or top <= base:
        return
    t, n = drie((b - a) / L), drie(outward)
    v = Vlak(out, drie(a) + OP * base, t, n)
    plan = st['plan']
    ontwerp = plan.ontwerp
    stijl = ontwerp.gevel
    H = top - base
    # Een deel onder een gemeten dak kan veel lager of hoger zijn dan de straatgevel.
    lagen = max(1, min(100, round((H - 0.2) / 3))) if plan.gemeten else plan.lagen
    if 2.35 <= (H - 0.2) / plan.lagen <= 4.4:
        lagen = plan.lagen
    fh = (H - 0.2) / lagen
    split = H - fh if st['wood_top'] and lagen > 1 else H
    v.plaat(L / 2, 0, L, split, 0, st['tint'], st['wall'])
    if split < H:
        v.plaat(L / 2, split, L, H - split, 0, [0.84, 0.77, 0.71], 'eu_lariks')
    if not detailed or L < 1.6 or H < 1.75 or fh < 1.6:
        return
    voor = street or door
    if voor and not puien and ontwerp.familie and L > 3 and H > 2.4 and ontwerp.gebruik not in GEBED:
        streekgevel(v.deel('streek'), L, H, fh, st)
    if ontwerp.gebruik in GEBED:
        kerkmuur(v.deel('kerkvensters'), L, H, st, door)
        return
    if ontwerp.gebruik in ('hal', 'stal', 'garage', 'schuur', 'brandweer', 'sport', 'supermarkt'):
        bedrijfsgevel(v.deel('bedrijfsfront'), L, H, st, voor, puien)
        return
    if not puien:
        v.blok(L / 2, 0.11, L, 0.41, 0.054, STEEN * 0.58, 0, 'stone')
    trim = st['trim']
    v.blok(L / 2, H - 0.17, L, 0.17, 0.16, trim)
    if voor and not puien:
        v.blok(0.12, 0.22, 0.076, H - 0.4, 0.087, DONKER, 0.062, 'metal')
    aantal, deur, bay = vakken(L, st)
    dx = (deur + 0.5) * bay
    winkel = ontwerp.gebruik in ('winkel', 'horeca')
    meerdere = ontwerp.gebruik == 'rij' and L > 10.2 and door
    if voor and stijl in ('lijst', 'zuil', 'hals', 'trap', 'spek', 'fransbalkon'):
        v.blok(L / 2, H - 0.32, L, 0.146, 0.3, STEEN)
        if stijl in ('spek', 'lijst', 'fransbalkon'):
            for s in (-1, 1):
                u = L / 2 + s * (L / 2 - 0.157)
                for k in range(min(42, int((H - 0.45) / 0.62))):
                    if puien and k * 0.62 < fh:
                        continue
                    v.blok(u, 0.42 + k * 0.62, 0.32 if k % 2 else 0.46, 0.58, 0.082, STEEN)
    if voor and stijl == 'latten' and not puien:
        for i in range(6):
            x = dx + (0.69 + i * 0.107) * (1 if dx < L / 2 else -1)
            if 0.12 < x < L - 0.12:
                v.blok(x, 0.22, 0.072, H - 0.46, 0.14, HOUT * 1.6)
    if voor and stijl in ('portiek', 'kader', 'glasband') and door and not puien:
        for s in (-1, 1):
            v.blok(dx + s * min(bay * 0.43, 1.1), 0.2, 0.15, H - 0.3, 0.26, trim)
        v.blok(dx, H - 0.25, min(2.42, 0.96 * bay), 0.175, 0.32, trim)
    if voor and stijl in ('veranda', 'zuil', 'pergola') and not puien and H > 2.65:
        w = L - 0.52 if stijl != 'zuil' else min(L - 0.4, bay * 1.52)
        x = L * 0.5
        h = min(2.91, fh - 0.02)
        if stijl == 'pergola':
            for u in np.linspace(x - w / 2, x + w / 2, max(3, int(w / 0.53))):
                v.blok(u, h, 0.096, 0.16, 1.29, HOUT)
        else:
            v.blok(x, h, w, 0.116, 1.26, trim)
        v.blok(x, h - 0.16, w, 0.17, 0.14, HOUT if stijl == 'pergola' else trim, 1.07, rondom=True)
        for u in np.linspace(x - w / 2 + 0.18, x + w / 2 - 0.18, 2 if stijl == 'zuil' else max(2, round(w / 3) + 1)):
            v.blok(u, 0.17, 0.16, h - 0.29, 0.17, trim if stijl != 'pergola' else HOUT, 1.065, rondom=True)
            v.blok(u, 0.17, 0.29, 0.37, 0.31, STEEN, 0.994, rondom=True)
    if voor and not puien and stijl == 'zuil' and L > 5 and H > 3.1:
        breedte = min(L - 0.34, bay * 1.52)
        mid = min(2.91, fh - 0.02) + 0.13
        hoogte = min(0.86, breedte * 0.24)
        v.o.tri(
            'trim',
            [v.p(L / 2 - breedte / 2, mid, 1.22), v.p(L / 2 + breedte / 2, mid, 1.22), v.p(L / 2, mid + hoogte, 1.22)],
            [(0, 0), (breedte, 0), (breedte / 2, hoogte)],
            STEEN,
        )
        for s in (-1, 1):
            x = L / 2 + s * breedte / 2
            vlak = [v.p(x, mid, 1.25), v.p(x, mid, 0), v.p(L / 2, mid + hoogte, 0), v.p(L / 2, mid + hoogte, 1.25)]
            v.o.quad('trim', *vlak[::s], trim)
        v.schijf(L / 2, mid + hoogte * 0.37, hoogte * 0.208, 1.245, trim)
    for f in range(lagen):
        y = 0.2 + f * fh
        if voor and stijl == 'portiek' and f and door:
            v.blok(dx, y - 0.14, min(bay - 0.05, 2.4), fh, 0.075, st['shutter_col'])
            v.plaat(dx, y + 0.12, min(bay - 0.35, 2.13), fh - 0.5, 0.09, GLAS, 'glass')
            for z in (0.24, 0.5, 0.75):
                v.plaat(dx, y + fh * z, min(bay - 0.24, 2.2), 0.075, 0.103, trim)
        if stijl == 'vakwerk' and (not puien or f):
            v.blok(L / 2, y, L, 0.14, 0.087, HOUT)
            for i in range(aantal + 1):
                v.blok(np.clip(i * bay, 0.08, L - 0.08), y, 0.156, fh - 0.04, 0.088, HOUT)
            for i in range(aantal):
                x = i * bay
                for s in (1, -1):
                    v.streep(
                        x + bay * (0.5 - s * 0.47), y + 0.08, x + bay * (0.5 + s * 0.47), y + 0.69, 0.095, 0.102, HOUT
                    )
                if i in (0, aantal - 1):
                    s = 1 if i == 0 else -1
                    u = x + bay * (0.5 - 0.46 * s)
                    v.streep(u, y + 0.82, u + s * bay * 0.16, y + fh - 0.13, 0.094, 0.132, HOUT)
        if f and stijl in ('spek', 'lijst', 'trap', 'hals', 'fransbalkon', 'zuil'):
            v.blok(L / 2, y - 0.09, L, 0.138, 0.136, STEEN)
        if (f or not puien) and stijl in ('band', 'paneel', 'glasband'):
            v.blok(
                L / 2,
                y + 0.06,
                L - 0.1,
                0.61 if stijl == 'paneel' else 0.14,
                0.115,
                st['shutter_col'] if stijl != 'band' else trim,
            )
        if voor and stijl == 'galerij' and f:
            v.blok(L / 2, y - 0.146, L, 0.172, 1.16, STEEN)
            v.blok(L / 2, y + 0.04, L, 0.85, 0.078, st['shutter_col'], 1.065, rondom=True)
            v.blok(L / 2, y + 0.96, L, 0.06, 0.085, DONKER, 1.062, rondom=True)
            for k in range(0, aantal, 3):
                v.blok(k * bay + 0.13, y, 0.14, fh, 0.14, STEEN, 1.0, rondom=True)

        def vrij(k):
            return f > 0 or not any(a < (k + 1) * bay - 0.07 and b > k * bay + 0.07 for a, b in puien)

        vakken_open = [k for k in range(aantal) if vrij(k)]
        extra = next((k for k in vakken_open if k != deur), -1)
        for k in vakken_open:
            x = (k + 0.5) * bay
            if stijl == 'portiek' and f and door and k == deur:
                continue
            if not voor and ontwerp.gebruik in ('vrij', 'rij', 'boerderij') and aantal >= 3:
                # Rustige zijmuur met enkele ramen voor het trappenhuis en de slaapkamers.
                if (k + f) % 3 == 1:
                    continue
            if not f and door and (k == deur or (meerdere and k % 3 == deur % 3)):
                entree(v.deel('entree'), x, y, bay, fh, st, st.get('afwerking', {}).get('entree', stijl))
            elif not f and stijl == 'baander' and voor and k == extra:
                w, h = min(bay - 0.13, 3.54), min(fh - 0.2, 3.32)
                v.blok(x, 0.17, w, h, 0.102, st['shutter_col'], 0, 'eu_delen')
                for s in (-1, 0, 1):
                    v.plaat(x + (w / 2 - 0.048) * s, 0.2, 0.08, h, 0.116, trim)
                v.blok(x, 0.17 + h, w + 0.08, 0.112, 0.156, trim)
            elif not f and winkel and voor and not puien:
                v.blok(x, y + 0.12, bay - 0.14, fh - 0.53, 0.09, st['shutter_col'])
                v.plaat(x, y + 0.28, bay - 0.33, fh - 0.91, 0.107, GLAS, 'glass')
                v.plaat(x, y + 0.28, 0.069, fh - 0.91, 0.116, trim)
            elif stijl == 'hijs' and f and k == aantal // 2:
                v.blok(x, y + 0.06, bay * 0.6, fh - 0.36, 0.084, trim)
                v.plaat(x, y + 0.16, bay * 0.6 - 0.21, fh - 0.56, 0.1, st['shutter_col'], 'door')
                v.plaat(x, y + 0.16, 0.065, fh - 0.56, 0.11, trim)
                v.blok(x, y + 0.95, bay * 0.62, 0.09, 0.19, DONKER)
            else:
                variant = 'sober' if stijl == 'erker' and k != extra else st.get('afwerking', {}).get('raam', stijl)
                venster(v.deel('ramen'), x, y, bay, fh, st, variant, f, voor, 0 if variant == 'erker' else k)
        if not f and voor and not puien and (winkel or stijl == 'luifel') and fh > 2.3:
            h = min(3.0, fh - 0.14)
            m = min(70, max(5, int(L / 0.39)))
            for i in range(m):
                x0, x1 = i * L / m, (i + 1) * L / m
                kleur = st['shutter_col'] if i % 2 else WIT
                v.o.quad('trim', v.p(x0, h - 0.3, 1), v.p(x1, h - 0.3, 1), v.p(x1, h, 0.1), v.p(x0, h, 0.1), kleur)
                v.plaat((x0 + x1) / 2, h - 0.445, L / m, 0.15, 1, kleur)


def kerkmuur(v, L, H, st, deur):
    """Kerkmuur met vensters en steunberen, passend bij de stijl van de toren. Met `deur` komt er een portaal in het
    midden."""
    plan = st['plan']
    stijl = plan.ontwerp.gevel
    spits = stijl in ('naald', 'dubbelspits', 'kantelen', 'dakruiter', 'spitskrans')
    kleur = STEEN if stijl not in ('ui', 'campanile') else WIT
    m = max(1, min(16, round(L / (2.48 if H < 6 else 4.28))))
    if plan.ontwerp.familie:
        m = max(1, min(18, round(L / (st['spacing'] * (1.0 if H < 6 else 1.61)))))
    if deur and m % 2 == 0:
        m += 1
    breedte = L / m
    v.blok(L / 2, 0.07, L, 0.68, 0.153, STEEN * 0.63)
    v.blok(L / 2, H - 0.29, L, 0.25, 0.225, kleur)
    for i in range(m + 1):
        x = np.clip(i * breedte, 0.21, L - 0.21)
        v.blok(x, 0.18, 0.4, H * 0.76, 0.44, kleur)
        v.blok(x, 0.18, 0.57, H * 0.23, 0.66, kleur * 0.82)
        v.blok(x, 0.18 + H * 0.75, 0.47, 0.145, 0.49, STEEN)
    for i in range(m):
        x = (i + 0.5) * breedte
        if deur and i == m // 2:
            h = min(H * 0.57, 4.2)
            w = min(breedte * 0.68, h * 0.76)
            v.boog(x, 0.17, w + 0.36, h + 0.2, 0.099, STEEN, spits, 'trim')
            v.boog(x, 0.17, w, h, 0.118, HOUT, spits, 'door')
            v.plaat(x, 0.2, 0.067, h - 0.12, 0.135, BRONS)
            for y in (0.22, 0.5):
                v.plaat(x, 0.2 + h * y, w * 0.89, 0.063, 0.133, DONKER)
            v.blok(x, 0.07, w + 0.62, 0.15, 0.68, STEEN)
            r = min(0.17 * H, 0.32 * breedte)
            if H > 5 and H - h > 2 * r + 0.61:
                z = (H + h) * 0.5
                v.schijf(x, z, r, 0.07, kleur)
                v.schijf(x, z, r * 0.84, 0.085, GLAS, mat='glass')
                for hoek in np.arange(6) * math.pi / 6:
                    dx, dy = r * 0.85 * math.cos(hoek), r * 0.85 * math.sin(hoek)
                    v.streep(x - dx, z - dy, x + dx, z + dy, 0.108, 0.056, kleur)
                v.schijf(x, z, r * 0.29, 0.121, BRONS)
            continue
        w = min(2.0, breedte * 0.44)
        y, h = H * 0.25, H * 0.57
        v.boog(x, y, w + 0.26, h + 0.12, 0.06, kleur, spits, 'trim')
        v.boog(x, y + 0.1, w, h - 0.12, 0.085, GLAS, spits)
        v.plaat(x, y + 0.09, 0.08, h - 0.13, 0.096, kleur)
        v.plaat(x, y + h * 0.54, w, 0.08, 0.11, kleur)
        v.blok(x, y - 0.07, w + 0.44, 0.15, 0.215, kleur)
        for s in (-1, 1):
            for j in range(3):
                v.plaat(
                    x + s * w * 0.25,
                    y + 0.18 + j * h * 0.148,
                    w * 0.31,
                    h * 0.091,
                    0.104,
                    [[0.117, 0.23, 0.27], [0.24, 0.099, 0.063], [0.09, 0.124, 0.23]][(i + j) % 3],
                )
