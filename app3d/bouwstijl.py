"""Hoe ziet een gebouw eruit? (15.4) Bouwjaar, plek en vorm bepalen de stijl.

Tot en met 15.3 loten huizen per stuk uit een streekmenu, met de regel dat de buurman anders moest zijn. In een Nederlandse
straat is het andersom: een rijtje is in één jaar gebouwd en ziet er hetzelfde uit. En een doorzonwoning uit 1972 heeft geen
veranda. Het bouwjaar staat voor bijna elk Nederlands pand in OpenStreetMap of in de 3DBAG; elders schatten we het uit de
buren, en anders uit hoe dicht er gebouwd is.

  soort(..)   welk type gebouw is dit: woning, flat, kantoor, hal, boerderij, stal, schuur
  kies(..)    de stijl: muur, dak, ramen, kleuren. Zelfde jaar en zelfde straatje = zelfde stijl
  versier(..) wat er aan de gevel zit: erker, luifel, galerij, lijsten, staldeuren

De vorm (hoogte, dak) komt van het echte gebouw en verandert hier niet."""

from __future__ import annotations

import numpy as np

from . import europa, streken

LAAG = ("laagland", "noordzee")  # hier geldt de Nederlandse baksteen
DUITS = ("midden", "oost", "donau")
WOONHUIS = (
    'yes',
    'house',
    'residential',
    'detached',
    'semidetached_house',
    'semi',
    'terrace',
    'terraced_house',
    'bungalow',
    'villa',
    'chalet',
    'apartments',
)
BEKEND = LAAG + DUITS  # streken met een eigen keuze van steen, pleister en kleur per bouwjaar
BOER = ("farm", "farmhouse", "farm_auxiliary", "barn", "stable", "cowshed", "sty")
HAL = ("industrial", "warehouse", "factory", "manufacture", "hangar", "service", "works")
KANTOOR = ("office", "commercial", "government", "public", "civic", "hospital", "university", "college")
WOON = ("house", "detached", "terrace", "semidetached_house", "residential", "bungalow", "semi", "terraced_house")


def lin(h):
    return europa.rgb(h) ** 2.2


def jaartal(t):
    try:
        j = int(str(t.get("start_date") or "")[:4])
        return j if 1100 < j < 2100 else None
    except ValueError:
        return None


class Buurt:
    """Bouwjaren en dichtheid rond een plek."""

    def __init__(self, middens, tags):
        from scipy.spatial import cKDTree

        self.boom = cKDTree(middens) if len(middens) else None
        j = np.array([jaartal(t) or 0 for t in tags])
        self.met = np.flatnonzero(j > 0)
        self.jaren = j[self.met]
        self.jaarboom = cKDTree(np.asarray(middens)[self.met]) if len(self.met) else None
        kerk = [
            i
            for i, t in enumerate(tags)
            if t.get('building') in ('church', 'chapel', 'cathedral') or t.get('amenity') == 'place_of_worship'
        ]
        self.kerken = cKDTree(np.asarray(middens)[kerk]) if kerk else None

    def dichtheid(self, p, r=100.0):
        return len(self.boom.query_ball_point(p, r)) if self.boom is not None else 0

    def jaar(self, p, t, n100, zone=None, eigen=None):
        """-> (jaar, bekend?). zone: alleen voor een woning, dan telt bij gebrek aan beter de streek (streken.py).
        eigen: sleutel van een los huis; een deel daarvan is later tussen de rest gebouwd."""
        j = jaartal(t)
        if j:
            return j, True
        if self.jaarboom is not None:
            d, i = self.jaarboom.query(p, k=min(5, len(self.met)))
            d, i = np.atleast_1d(d), np.atleast_1d(i)
            if (d < 90).any():
                return int(np.median(self.jaren[i[d < 90]])), False
        # niets bekend: per blokje van 160 m één wijk uit één tijd; een dichte kern is oud
        rng = np.random.default_rng(europa.key("wijk", *np.floor(np.asarray(p) / 160).astype(int)))
        if zone and (self.kerken is not None or n100 < 55):
            if eigen is not None:
                los = np.random.default_rng(europa.key("inbreiding", eigen))
                rng = los if los.random() < 0.3 else rng
            kern = self.kerken is not None and self.kerken.query(p)[0] < 230
            j = streken.jaar(zone, n100, kern, rng)
            if j:
                return j, False
        if n100 >= 55 and rng.random() < 0.6:
            return int(rng.integers(1860, 1925)), False
        if n100 < 8:
            return int(rng.choice([1880, 1905, 1930, 1965, 1985, 2004])), False
        return int(
            rng.choice(
                [1928, 1953, 1959, 1966, 1973, 1981, 1994, 2006, 2016],
                p=[0.08, 0.13, 0.15, 0.15, 0.14, 0.1, 0.12, 0.08, 0.05],
            )
        ), False


def soort(t, area, hoog, n100, jaar, aangebouwd):
    """Type gebouw uit de kaart, de maat en de omgeving."""
    b = t.get("building", "yes")
    buiten = n100 < 12
    if b in ("apartments", "dormitory", "hotel"):
        return "flat" if hoog > 8.2 or area > 420 else "woning"
    if b in ("greenhouse", "church", "chapel", "cathedral", "basilica"):
        return "anders"
    if b in BOER:
        return "boerderij" if b in ("farm", "farmhouse") else "stal" if area > 380 else "schuur"
    if b in HAL:
        return "hal" if area > 60 else "schuur"
    if b in KANTOOR:
        return "kantoor" if area > 120 and hoog > 5.5 else "hal" if area > 500 else "woning"
    if b in ("garage", "garages", "shed", "hut", "carport", "roof"):
        return "schuur"
    if b in WOON:
        return "boerderij" if buiten and area > 190 and jaar < 1945 else "woning"
    if b == "school":
        return "kantoor" if hoog > 5.5 and area > 200 else "woning"
    if area < 34:
        return "schuur"
    if b == "yes":
        if buiten:
            if area > 420:
                return "stal" if jaar >= 1950 else "boerderij"
            return (
                "boerderij"
                if area > 170 and jaar < 1945
                else "schuur"
                if area < 75 or jaar >= 1950 and area > 160
                else "woning"
            )
        if area > 480:
            return "kantoor" if hoog > 8.5 else "hal"
        if hoog < 3.6 and area < 90:
            return "schuur"
    return "woning"


def _raam(b, h, borst):
    """breedte, hoogte, borstwering boven de vloer (m)"""
    return (b, h, borst)


def _nederland(st, wat, jaar, stedelijk, vrijstaand, r):
    """Baksteen, van de zeventiende eeuw tot nu."""
    wit, creme = lin("f1efe6"), lin("e9e2cd")
    antraciet = np.array([0.045, 0.05, 0.055])
    rood = ["a4482c", "9a4a33", "b5593a", "8d3f2a"]
    grijs = ["4b4d50", "5a5a59", "403f41"]
    f = lambda **k: st.update(k)
    muur = lambda m, k=1.0: f(wall="eu_" + m, tint=np.full(3, k * r.uniform(0.93, 1.05)))
    dak = lambda kleuren, soort="hollepan": f(roof="eu_" + soort, roofcol=europa.rgb(str(r.choice(kleuren))))
    f(
        shutters=False,
        accent="",
        edition="basis",
        balcony=False,
        wood_top=False,
        latei=False,
        spacing=r.uniform(2.7, 3.1),
    )
    if wat == "flat":
        f(spacing=r.uniform(3.2, 3.7), panes=1, trim=wit)
        if jaar < 1945:
            muur(r.choice(["klinker", "turf"]))
            dak(rood)
            f(bouw="blok", ramen=dict(beneden=_raam(1.5, 1.6, 0.75), boven=_raam(1.5, 1.5, 0.8)), panes=2)
        elif jaar < 1966:
            muur(r.choice(["klinker", "geel", "handvorm"]), 1.05)
            dak(rood)
            f(bouw="portiekflat", ramen=dict(beneden=_raam(1.9, 1.4, 0.85), boven=_raam(1.9, 1.4, 0.85)))
        elif jaar < 1986:
            muur(r.choice(["klinker", "crepi", "geel"]), 0.95)
            f(bouw="galerijflat", ramen=dict(beneden=_raam(2.3, 1.45, 0.8), boven=_raam(2.3, 1.45, 0.8)))
            f(paneel=lin(str(r.choice(["c9c4b5", "8fa3ad", "b9a27c", "d8d5cc", "a86f4a"]))))
        else:
            muur(r.choice(["klinker", "turf", "geel", "kalkwit"]), 0.95)
            f(bouw="appartementen", ramen=dict(beneden=_raam(1.7, 2.1, 0.35), boven=_raam(1.7, 2.15, 0.15)))
            f(trim=antraciet if jaar > 2003 else wit)
        return
    if wat == "kantoor":
        f(panes=1, spacing=r.uniform(2.9, 3.4))
        if jaar < 1945:
            muur("klinker", 0.95)
            f(bouw="herenhuis", ramen=dict(beneden=_raam(1.3, 1.9, 0.8), boven=_raam(1.3, 1.8, 0.8)), panes=2, trim=wit)
            dak(grijs, "lei")
        elif jaar < 1992:
            muur(r.choice(["crepi", "klinker", "geel"]), 0.9)
            f(bouw="kantoor", strook=1.5, trim=np.array([0.32, 0.32, 0.31]))
        else:
            muur(r.choice(["turf", "kalkwit", "klinker"]), 0.9)
            f(bouw="kantoor", strook=2.15, trim=antraciet)
        return
    if wat == "hal":
        f(
            wall="eu_zink",
            tint=lin(str(r.choice(["b9bec1", "8c979e", "d5d4cc", "6f7f86", "9aa79b"]))) * 1.5,
            bouw="hal",
            plain=True,
        )
        f(shutter_col=lin(str(r.choice(["2f5c86", "8b2f28", "3a3f44", "d0d0cc", "2c6b52"]))))
        return
    if wat in ("stal", "schuur"):
        if wat == "stal" and jaar >= 1950:
            f(
                wall=str(r.choice(["eu_rabat", "eu_klinker", "eu_rabat"])),
                roof="eu_lei",
                roofcol=europa.rgb(str(r.choice(["7b7d7c", "8a8a86", "6c5a50"]))),
            )
            f(
                tint=lin(str(r.choice(["35523f", "2f4a3c", "4a4f4c"])))
                if st["wall"] == "eu_rabat"
                else np.ones(3) * 0.95
            )
        elif r.random() < 0.55:
            f(wall="eu_delen", tint=lin(str(r.choice(["2b2a28", "33402f", "5b4632"]))) * 1.2)
            dak(rood + ["4b4d50"])
        else:
            muur("klinker", 0.95)
            dak(rood)
        f(
            bouw="stal" if wat == "stal" else "schuur",
            plain=True,
            shutter_col=lin(str(r.choice(["1f4a34", "2c3a2f", "5a2a22"]))),
        )
        return
    if wat == "boerderij":
        muur(r.choice(["klinker", "handvorm", "turf"]), 0.98)
        riet = r.random() < 0.38
        f(
            roof="eu_shingle" if riet else "eu_hollepan",
            roofcol=europa.rgb("7d6d52") if riet else europa.rgb(str(r.choice(rood + ["4b4d50"]))),
        )
        f(
            bouw="boerderij",
            shutters=r.random() < 0.7,
            shutter_col=lin(str(r.choice(["1d4a33", "1f3f2f", "24405c"]))),
            shutter_open=True,
        )
        f(ramen=dict(beneden=_raam(1.0, 1.55, 0.7), boven=_raam(0.9, 1.0, 0.8)), panes=2, trim=wit, hip=True)
        return
    # woningen
    if jaar < 1880:
        muur(r.choice(["klinker", "handvorm", "kalkwit", "turf"]))
        dak(rood + grijs)
        f(bouw="oud", ramen=dict(beneden=_raam(1.05, 1.75, 0.65), boven=_raam(1.0, 1.5, 0.6)), panes=2, trim=wit)
        f(shutters=not stedelijk and r.random() < 0.45, shutter_col=lin("1d4a33"))
    elif jaar < 1921:
        muur(r.choice(["klinker", "klinker", "handvorm", "geel"]))
        dak(grijs + rood)
        f(
            bouw="herenhuis",
            ramen=dict(beneden=_raam(1.15, 2.0, 0.55), boven=_raam(1.05, 1.75, 0.6)),
            panes=2,
            trim=creme,
        )
    elif jaar < 1946:
        muur(r.choice(["klinker", "turf", "klinker", "handvorm"]))
        dak(rood)
        f(bouw="jaren30", ramen=dict(beneden=_raam(1.9, 1.5, 0.75), boven=_raam(1.75, 1.3, 0.85)), panes=2, trim=wit)
    elif jaar < 1966:
        muur(r.choice(["klinker", "geel", "handvorm"]), 1.05)
        dak(rood)
        f(
            bouw="wederopbouw",
            ramen=dict(beneden=_raam(2.1, 1.45, 0.75), boven=_raam(1.7, 1.25, 0.9)),
            panes=1,
            trim=wit,
        )
    elif jaar < 1986:
        muur(r.choice(["klinker", "geel", "turf", "handvorm"]), 0.95)
        dak(["6a5a50", "57504b", "4b4d50", "8a4a34"])
        f(bouw="jaren70", ramen=dict(beneden=_raam(2.5, 1.75, 0.55), boven=_raam(2.1, 1.2, 0.95)), panes=1)
        f(
            trim=wit if r.random() < 0.6 else lin("5a3b26"),
            paneel=lin(str(r.choice(["e8e5da", "4a3526", "2f4a3c", "7b8a8f", "b48a4a"]))),
        )
    elif jaar < 2004:
        muur(r.choice(["geel", "handvorm", "klinker"]), 1.08)
        dak(["a4482c", "b5593a", "4b4d50", "5a5a59"])
        f(bouw="jaren90", ramen=dict(beneden=_raam(1.8, 1.6, 0.65), boven=_raam(1.45, 1.35, 0.8)), panes=1, trim=wit)
        f(shutter_col=lin(str(r.choice(["2b4f7a", "8b2f28", "2c6b52", "6a6d70"]))))
    else:
        licht = vrijstaand and r.random() < 0.35
        muur("kalkwit" if licht else r.choice(["turf", "klinker", "turf", "geel"]), 1.0 if licht else 0.8)
        dak(["3a3b3d", "434446", "4b4d50"], "hollepan" if r.random() < 0.7 else "lei")
        f(bouw="modern", ramen=dict(beneden=_raam(2.2, 2.2, 0.12), boven=_raam(1.5, 1.8, 0.4)), panes=1, trim=antraciet)
        f(paneel=np.ones(3) * 0.9)


def _duitsland(st, wat, jaar, stedelijk, vrijstaand, r):
    """Pleisterwerk, vakwerk in de kern, bruine dakranden in de Siedlung."""
    wit = lin("f3f0e6")
    f = lambda **k: st.update(k)
    pleister = lambda kleuren: f(wall="eu_kalkwit", tint=lin(str(r.choice(kleuren))) * 1.15)
    f(
        accent="",
        edition="basis",
        balcony=False,
        wood_top=False,
        latei=False,
        shutters=False,
        spacing=r.uniform(2.8, 3.3),
        trim=wit,
    )
    if wat in ("flat", "kantoor", "hal", "stal"):
        _nederland(st, wat, max(jaar, 1950), stedelijk, vrijstaand, r)
        if wat != "hal" and st.get("wall") in ("eu_klinker", "eu_turf", "eu_geel", "eu_handvorm") and r.random() < 0.8:
            pleister(["f2efe4", "ece3cc", "dfe2dd", "eadfb9"])
        return
    if wat in ("boerderij", "schuur"):
        _nederland(st, wat, jaar, stedelijk, vrijstaand, r)
        st["roof"], st["roofcol"] = "eu_hollepan", europa.rgb(str(r.choice(["a4482c", "8d3f2a", "6a4436"])))
        if wat == "boerderij" and r.random() < 0.5:
            f(accent="vakwerk", bouw="", wall="eu_kalkwit", tint=wit, trim=lin("3a2b20"))
        return
    if jaar < 1900:
        vak = stedelijk and r.random() < 0.55
        f(accent="vakwerk" if vak else "", bouw="" if vak else "oud", trim=lin("3a2b20") if vak else wit)
        pleister(["f2efe4", "efe6cd", "e6d3ae"])
        f(
            ramen=dict(beneden=_raam(1.05, 1.45, 0.8), boven=_raam(1.0, 1.35, 0.8)),
            panes=2,
            roofcol=europa.rgb(str(r.choice(["a4482c", "8d3f2a"]))),
        )
    elif jaar < 1946:
        pleister(["efe6cd", "e6d3ae", "d9c9a3", "dcd7c8"])
        f(
            bouw="oud",
            ramen=dict(beneden=_raam(1.2, 1.5, 0.8), boven=_raam(1.15, 1.4, 0.8)),
            panes=2,
            roofcol=europa.rgb(str(r.choice(["a4482c", "8d3f2a"]))),
        )
        f(shutters=r.random() < 0.4, shutter_col=lin(str(r.choice(["2f4a3c", "5a3b26"]))))
    elif jaar < 1970:
        pleister(["f5f2e8", "f1ead3", "ece6d6", "eadfb9"])
        f(bouw="siedlung", ramen=dict(beneden=_raam(1.6, 1.35, 0.9), boven=_raam(1.35, 1.3, 0.9)), panes=1)
        f(roofcol=europa.rgb(str(r.choice(["7a3f2e", "8d3f2a", "5e3a30"]))))
    elif jaar < 1996:
        pleister(["f6f4ec", "f5f2e8", "efe9da"])
        f(
            bouw="siedlung70",
            ramen=dict(beneden=_raam(2.0, 1.4, 0.85), boven=_raam(1.7, 1.3, 0.9)),
            panes=1,
            trim=lin("5a3b26"),
        )
        f(roofcol=europa.rgb(str(r.choice(["4a3a33", "5e3a30", "4b4d50"]))))
    else:
        pleister(["f6f5f0", "e4e4e0", "f1ead3", "dedbd0"])
        f(bouw="modern", ramen=dict(beneden=_raam(1.9, 2.1, 0.15), boven=_raam(1.4, 1.5, 0.7)), panes=1)
        f(
            trim=np.array([0.05, 0.055, 0.06]),
            roofcol=europa.rgb(str(r.choice(["3a3b3d", "434446", "7a3f2e"]))),
            paneel=np.ones(3) * 0.9,
        )


def kies(st, t, zone, cen, area, hoog, n100, jaar, aangebouwd, taal="nl"):
    """Past de stijl st (uit europa.style) aan. Wat in OpenStreetMap staat (materiaal, kleur) blijft van kracht."""
    if st.get("shop"):  # winkels houden hun eigen pui; alleen de muur past bij de tijd
        wat = "woning"
    else:
        wat = soort(t, area, hoog, n100, jaar, aangebouwd)
    st["wat"] = wat
    if wat == "anders" or zone not in BEKEND:
        if zone not in ("alpen", "noords", "baltisch"):  # een houten galerij hoort in de bergen
            if st.get("edition") == "galerij":
                st["edition"] = "basis"
            if st.get("accent") == "galerij":
                st["accent"] = ""
        return wat
    # hetzelfde jaar in hetzelfde straatje: dezelfde stijl
    blok = np.floor(np.asarray(cen) / 110).astype(int)
    r = np.random.default_rng(
        europa.key("straatje", zone, jaar if aangebouwd else (jaar, *np.round(cen).astype(int)), *blok, wat)
    )
    houd = {}
    if (
        t.get("building:material")
        or t.get("building:facade:material")
        or t.get("building:colour")
        or t.get("building:color")
    ):
        houd.update(wall=st["wall"], tint=st["tint"])
    if t.get("roof:material"):
        houd.update(roof=st["roof"])
    if t.get("roof:colour") or t.get("roof:color"):
        houd.update(roofcol=st["roofcol"])
    foto = st.pop("dak_foto", None)
    winkel, plat = st.get("shop"), st["plain"]
    st["plain"] = False
    if taal == "de" and zone in LAAG:  # Nedersaksen en Münsterland: pleisterwerk en baksteen door elkaar
        (_nederland if r.random() < 0.38 else _duitsland)(st, wat, jaar, n100 >= 45, not aangebouwd, r)
    else:
        (_nederland if zone in LAAG else _duitsland)(st, wat, jaar, n100 >= 45, not aangebouwd, r)
    if winkel and st.get("bouw") not in ("herenhuis", "oud", ""):
        st["bouw"] = "winkel"
    st["plain"] = st["plain"] or (plat and area < 24)
    if foto is not None:  # de luchtfoto weet beter of het dak rood of grijs is
        st["roofcol"] = 0.4 * st["roofcol"] + 0.6 * foto
    st.update(houd)
    st["hoekstenen"] = False
    return wat


# --------------------------------------------------------------------------- gevel
def ramen(st, begane):
    """(breedte, hoogte, borstwering) voor deze verdieping, of None: dan kiest facade() zelf."""
    r = st.get("ramen")
    return r["beneden" if begane else "boven"] if r else None


def strook(o, a, t, n, base, top, L, st, fh, floors, begane_vrij=()):
    """Kantoor: doorlopende raamstroken met stijlen, in plaats van losse ramen."""
    up = np.array([0.0, 1.0, 0.0])
    h = min(st["strook"], fh - 0.75)
    if h < 0.6 or L < 2.4:
        return
    glas = np.array([0.10, 0.13, 0.155])
    for f in range(floors):
        if f == 0 and begane_vrij:
            continue
        y = base + 0.3 + f * fh + (fh - h) * 0.55 + h / 2
        o.box("glass", a + t * L / 2 + up * y + n * 0.03, t, n, L - 0.9, h, 0.05, glas)
        for k in (-1, 1):
            o.box("trim", a + t * L / 2 + up * (y + k * h / 2) + n * 0.06, t, n, L - 0.8, 0.09, 0.12, st["trim"])
        m = max(2, int(round((L - 0.9) / 1.5)))
        for u in np.linspace(0.45, L - 0.45, m + 1):
            o.box("trim", a + t * u + up * y + n * 0.06, t, n, 0.08, h, 0.12, st["trim"])


def versier(o, a, t, n, base, top, L, st, street, door, fh, floors, deur_x=None):
    """Alles aan de gevel wat geen raam of deur is. deur_x: plek van de voordeur langs de gevel (m)."""
    up = np.array([0.0, 1.0, 0.0])
    b, H = st["bouw"], top - base
    trim, wit = st["trim"], lin("eeece3")
    zink = np.array([0.36, 0.37, 0.38])
    donker = np.array([0.05, 0.055, 0.06])

    def box(mat, x, y, d, w, h, diep, col, back=False):
        o.box(mat, a + t * x + up * (base + y) + n * d, t, n, w, h, diep, np.asarray(col), back)

    if b in ("hal", "stal", "schuur"):
        if b == "hal":
            box("trim", L / 2, H - 0.12, 0.05, L + 0.1, 0.3, 0.14, st["shutter_col"])
            if (street or door) and L > 5:
                m = max(1, int(L / 9))
                for k in range(m):
                    x = L * (k + 0.5) / m
                    h = min(4.0, H - 1.0)
                    box("trim", x, 0.2 + h / 2, 0.05, 3.7, h, 0.08, st["shutter_col"] if k % 2 == 0 else wit * 0.8)
                    for q in np.arange(0.5, h, 0.5):
                        box("trim", x, 0.2 + q, 0.095, 3.7, 0.03, 0.02, donker)
                if H > 5:
                    box("glass", L / 2, H - 1.0, 0.04, L - 1.2, 0.8, 0.05, [0.12, 0.15, 0.17])
        elif b == "stal":
            if L > 6:  # ventilatiestrook met windbreekgaas onder de goot
                box("trim", L / 2, H - 0.75, 0.04, L - 0.6, 1.1, 0.05, [0.10, 0.12, 0.11])
                for u in np.arange(0.5, L, 5.0):
                    box("eu_eiken", u, H - 0.75, 0.07, 0.16, 1.2, 0.12, [0.7, 0.68, 0.62])
            if door:
                h = min(3.6, H - 0.4)
                box("eu_rabat", L / 2, 0.2 + h / 2, 0.08, min(4.4, L * 0.7), h, 0.1, st["shutter_col"])
        elif door and L > 2:
            w, h = min(L * 0.66, 2.6), min(H - 0.45, 2.4)
            box("eu_rabat", L / 2, 0.2 + h / 2, 0.05, w, h, 0.1, st["shutter_col"])
            for u in (-0.5, 0, 0.5):
                box("trim", L / 2 + w * u, 0.2 + h / 2, 0.11, 0.09, h, 0.05, wit)
            box("trim", L / 2, 0.2 + h, 0.09, w + 0.2, 0.12, 0.12, wit)
        return
    # goot en regenpijp
    if b not in ("kantoor", "galerijflat", "appartementen"):
        box("trim", L / 2, H - 0.1, 0.1, L + 0.05, 0.2, 0.22, trim if b != "modern" else donker)
        box("metal", 0.14, H / 2, 0.07, 0.085, H, 0.085, zink)
    if not (street or door):
        return
    dx = L / 2 if deur_x is None else deur_x
    if b == "herenhuis":
        box("stone", L / 2, 0.42, 0.045, L, 0.55, 0.09, [0.60, 0.59, 0.56])
        for f in range(1, floors):
            box("trim", L / 2, 0.24 + f * fh, 0.045, L, 0.13, 0.09, wit)
        box("trim", L / 2, H - 0.3, 0.2, L + 0.1, 0.16, 0.42, wit)
        for u in np.arange(0.35, L, 0.85):
            box("trim", u, H - 0.52, 0.13, 0.13, 0.32, 0.26, wit)
    elif b == "oud":
        box(
            "stone",
            L / 2,
            0.36,
            0.035,
            L,
            0.42,
            0.07,
            [0.20, 0.20, 0.19] if st["wall"] == "eu_klinker" else [0.55, 0.53, 0.5],
        )
        if door and L > 3:
            box("trim", dx, 2.62, 0.09, 1.5, 0.14, 0.18, wit)
    elif b in ("jaren30", "winkel"):
        box("eu_turf", L / 2, 0.42, 0.03, L, 0.5, 0.06, [0.72, 0.7, 0.68])
        box("trim", L / 2, H - 0.06, 0.24, L + 0.3, 0.17, 0.48, wit)  # brede dakrand
        if door and b == "jaren30" and L > 4.4 and H > 4.5:
            kant = 1 if dx < L / 2 else -1
            x = np.clip(dx + kant * 2.75, 1.45, L - 1.45)
            if abs(x - dx) > 1.9:  # erker naast de voordeur, met één luifel over beide
                box(st["wall"], x, 0.62, 0.36, 2.4, 0.95, 0.72, st["tint"])
                box("glass", x, 1.86, 0.37, 2.26, 1.42, 0.70, [0.09, 0.11, 0.13])
                for u in (-1.14, -0.4, 0.4, 1.14):
                    box("trim", x + u, 1.86, 0.72, 0.09, 1.46, 0.08, wit)
                box("trim", x, 2.26, 0.73, 2.3, 0.07, 0.07, wit)
                box("trim", x, 1.13, 0.4, 2.5, 0.1, 0.82, wit)
                box("trim", (x + dx) / 2, 2.72, 0.44, abs(x - dx) + 2.7, 0.24, 0.92, wit)
            else:
                box("trim", dx, 2.62, 0.4, 1.8, 0.16, 0.8, wit)
    elif b == "wederopbouw":
        if door:
            box("concrete", dx, 2.62, 0.4, 1.7, 0.12, 0.8, [0.74, 0.73, 0.70])
            box("trim", dx + 0.95, 1.4, 0.04, 0.5, 2.2, 0.05, wit)
    elif b == "jaren70":
        k = st.get("paneel", wit)
        for f in range(1, floors):
            box("eu_rabat", L / 2, 0.3 + f * fh + 0.38, 0.03, L - 0.5, 0.92, 0.06, k)
        if door:
            box("trim", L / 2, 2.66, 0.3, L - 0.3, 0.2, 0.6, k * 0.85)
    elif b == "jaren90":
        box("eu_klinker", L / 2, 0.55, 0.02, L, 0.75, 0.04, [0.7, 0.62, 0.6])
        if door:
            box("metal", dx, 2.62, 0.45, 1.6, 0.06, 0.9, st["shutter_col"])
            for s in (-0.7, 0.7):
                box("metal", dx + s, 1.4, 0.82, 0.07, 2.45, 0.07, zink)
    elif b == "modern":
        if door:
            box("trim", dx, 2.62, 0.4, 2.0, 0.14, 0.8, donker)
            w = min(1.5, max(0.0, min(dx, L - dx) - 0.6))
            if w > 0.4:
                s = 1 if dx < L / 2 else -1
                box(
                    "eu_lariks",
                    dx - s * (0.62 + w / 2),
                    0.25 + min(H, fh * floors) / 2,
                    0.03,
                    w,
                    min(H - 0.4, fh * floors - 0.1),
                    0.05,
                    st.get("paneel", np.ones(3)),
                )
    elif b in ("siedlung", "siedlung70"):
        box("stone", L / 2, 0.36, 0.02, L, 0.42, 0.04, [0.52, 0.50, 0.47])
        if door:
            box(
                "eu_eiken" if b == "siedlung70" else "concrete",
                dx,
                2.62,
                0.5,
                2.0,
                0.13,
                1.0,
                [0.6, 0.5, 0.42] if b == "siedlung70" else [0.72, 0.71, 0.68],
            )
        if b == "siedlung70" and street and floors >= 2 and L > 6:  # houten balkon
            x, w = L * (0.68 if dx < L / 2 else 0.32), min(4.4, L * 0.45)
            box("concrete", x, 0.3 + fh, 0.65, w, 0.16, 1.3, [0.72, 0.71, 0.68])
            for y in (0.28, 0.55, 0.82):
                box("eu_eiken", x, 0.38 + fh + y, 1.27, w, 0.2, 0.05, [0.42, 0.30, 0.22])
            for s in (-1, 1):
                box("eu_eiken", x + s * (w / 2 - 0.05), 0.38 + fh + 0.5, 0.65, 0.07, 1.0, 1.25, [0.42, 0.30, 0.22])
    elif b == "boerderij":
        box("stone", L / 2, 0.36, 0.03, L, 0.46, 0.06, [0.075, 0.075, 0.08])  # geteerde plint
        if not door and L > 7:  # baanderdeuren
            h = min(3.1, H - 0.35)
            box("eu_delen", L / 2, 0.15 + h / 2, 0.06, 3.0, h, 0.09, st["shutter_col"])
            for u in (-1.5, 0.0, 1.5):
                box("trim", L / 2 + u, 0.15 + h / 2, 0.12, 0.1, h, 0.04, wit)
            box("trim", L / 2, 0.15 + h, 0.11, 3.2, 0.12, 0.08, wit)
    elif b == "blok":
        box("trim", L / 2, H - 0.2, 0.2, L + 0.1, 0.2, 0.42, wit)
        for f in range(1, floors):
            for x in np.arange(3.4, L - 2.0, 7.4):
                box("concrete", x, 0.3 + f * fh, 0.4, 2.3, 0.14, 0.8, [0.76, 0.75, 0.72])
                box(st["wall"], x, 0.3 + f * fh + 0.45, 0.76, 2.3, 0.8, 0.1, st["tint"])
    elif b == "portiekflat":
        for x in np.arange(6.5, L - 3, 14.0):  # trappenhuis
            box("glass", x, H * 0.52, 0.05, 1.9, H * 0.78, 0.06, [0.11, 0.14, 0.16])
            for q in np.arange(0.2 * H, 0.9 * H, 0.75):
                box("trim", x, q, 0.09, 1.95, 0.07, 0.05, trim)
            box("concrete", x, 2.75, 0.55, 3.0, 0.16, 1.1, [0.74, 0.73, 0.70])
        for f in range(1, floors):
            for x in np.arange(2.6, L - 2.2, 14.0 / 3 * 1.0):
                if min(abs((x - 6.5) % 14.0), 14.0 - abs((x - 6.5) % 14.0)) < 2.6:
                    continue
                box("concrete", x, 0.3 + f * fh, 0.5, 3.0, 0.14, 1.0, [0.76, 0.75, 0.72])
                box("trim", x, 0.3 + f * fh + 0.5, 0.98, 3.0, 0.78, 0.05, [0.62, 0.66, 0.68])
    elif b == "galerijflat":
        k = st.get("paneel", wit)
        for f in range(1, floors + 1):
            y = 0.3 + f * fh
            if y > H - 0.4:
                box("concrete", L / 2, H - 0.1, 0.5, L + 0.1, 0.25, 1.05, [0.70, 0.69, 0.66])
                break
            box("concrete", L / 2, y, 0.7, L, 0.18, 1.4, [0.76, 0.75, 0.72])
            box("concrete", L / 2, y + 0.55, 1.37, L, 0.9, 0.08, k)
        for u in np.arange(0.15, L + 0.1, max(3.5, L / max(1, round(L / 7)))):
            box("concrete", min(u, L - 0.15), H / 2, 1.3, 0.18, H, 0.2, [0.70, 0.69, 0.66])
    elif b == "appartementen":
        for f in range(1, floors):
            y = 0.3 + f * fh
            if y > H - 1.6:
                break
            for x in np.arange(2.6, L - 1.8, 6.6):
                box("concrete", x, y, 0.75, 3.4, 0.2, 1.5, [0.80, 0.79, 0.77])
                box("glass", x, y + 0.6, 1.46, 3.3, 0.95, 0.03, [0.30, 0.38, 0.41])
                box("metal", x, y + 1.1, 1.46, 3.4, 0.05, 0.06, donker)
        box("trim", L / 2, H - 0.12, 0.06, L + 0.05, 0.24, 0.14, donker)
    elif b == "kantoor":
        box("trim", L / 2, H - 0.15, 0.06, L + 0.05, 0.32, 0.14, st["trim"])
        if door:
            box("glass", L / 2, 1.55, 0.08, 3.6, 2.5, 0.08, [0.10, 0.13, 0.155])
            for u in (-1.8, -0.6, 0.6, 1.8):
                box("trim", L / 2 + u, 1.55, 0.13, 0.08, 2.5, 0.08, st["trim"])
            box("trim", L / 2, 2.95, 0.8, 4.6, 0.22, 1.7, st["trim"])
