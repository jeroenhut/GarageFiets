"""Hoogteprofiel: brug over een dal, uitschieter, steile fout, lokaal GeoTIFF; kleuranalyse van straatbeelden."""

import sys, tempfile
from pathlib import Path
import cv2
import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from app.route import Route
from app3d import elevation, analyze

lat0, lon0 = 45.9, 6.9  # Alpen (buiten Frankrijk-check uitgezet met use_ign=False)
n = 300
lat = lat0 + np.linspace(0, 0.027, n)
lon = np.full(n, lon0)  # ±3 km naar het noorden
rt = Route("Testklim", lat, lon, np.zeros(n))


class DEM:
    def sample(self, la, lo):
        d = (np.asarray(la) - lat0) * 111195
        z = 1000 + 0.07 * d  # 7% klim
        z = z - 25 * np.exp(-(((d - 1500) / 40) ** 2))  # dal onder de brug
        z[np.argmin(np.abs(d - 2200))] += 30  # uitschieter
        return z


bridge = {
    "type": "way",
    "tags": {"highway": "secondary", "bridge": "yes"},
    "geometry": [{"lat": lat0 + 1430 / 111195, "lon": lon0}, {"lat": lat0 + 1570 / 111195, "lon": lon0}],
}
new, rep = elevation.refine(rt, dem=DEM(), elements=[bridge], use_ign=False)
print(rep)
d = new.dist
assert rep["bruggen"] == 1, rep
i = np.argmin(np.abs(d - 1500))
assert abs(new.ele[i] - (1000 + 0.07 * 1500)) < 3, new.ele[i]  # brug ligt recht
assert np.max(np.abs(new.grade)) < 0.1, np.max(np.abs(new.grade))  # uitschieter weg
assert abs(rep["klim_na"] - 0.07 * rt.length) < 15, rep

# lokaal GeoTIFF (lat/lon-raster) gaat voor
import tifffile

tmp = Path(tempfile.mkdtemp())
H = W = 200
arr = np.full((H, W), 500, np.float32)
tifffile.imwrite(
    tmp / "dtm.tif",
    arr,
    extratags=[(33922, 12, 6, (0, 0, 0, lon0 - 0.01, lat0 + 0.04, 0)), (33550, 12, 3, (0.0002, 0.0002, 0))],
)
loc = elevation.LocalDTM(tmp)
assert loc.files, "GeoTIFF niet gelezen"
new2, rep2 = elevation.refine(rt, dem=DEM(), local=loc, use_ign=False)
assert "eigen" in rep2["bron"] and abs(new2.ele.mean() - 500) < 1, rep2

# straatbeeld analyseren op kleur (eigen foto's): links baksteen, rechts groen
img = np.full((768, 1024, 3), 120, np.uint8)
img[:, :341] = (60, 80, 170)  # baksteen (BGR)
img[:, 683:] = (40, 140, 50)  # groen
a = analyze.analyze_image(img, False, 0)
print(a)
assert a["src"] == "kleur" and a["right"]["veg_high"] + a["right"]["veg_low"] > 0.3
print("OK elevation + straatbeeld")


# ---- laserhoogtes buiten Nederland (15.15): zoom 14 waar die er is, anders een stukje van een grovere tegel, en pas zonder
# internet de oude grove kaart
from app3d import dem as D  # noqa: E402


def hoog(la, lo):
    return 300 + (lo - 8.0) * 4000 + (la - 52.0) * 2500


def tegel(z, x, y):
    n, p = 2**z, (np.arange(512) + 0.5) / 512
    lo = (x + p) / n * 360 - 180
    la = np.degrees(np.arctan(np.sinh(np.pi * (1 - 2 * (y + p) / n))))
    h = hoog(la[:, None], lo[None, :]) + 32768
    hh = np.floor(h)
    beeld = np.dstack([np.round((h - hh) * 255), hh % 256, hh // 256]).astype(np.uint8)
    return cv2.imencode(".webp", beeld, [cv2.IMWRITE_WEBP_QUALITY, 101])[1].tobytes()


gevraagd = []


def kaart(z, x, y):
    gevraagd.append(z)
    oost = (x + 0.5) / 2**z * 360 - 180 > 8.05
    return None if z > 12 and oost else tegel(z, x, y)  # in het oosten alleen de grovere kaart


grof = lambda x, y: np.full((256, 256), 999.0, np.float32)
la, lo = np.linspace(52.15, 52.17, 300), np.linspace(8.0, 8.1, 300)
M = D.Hoogtemodel(fetch=grof, laser=D.Laser(fetch=kaart))
h = M.sample(la, lo)
assert np.abs(h - hoog(la, lo)).max() < 0.6, np.abs(h - hoog(la, lo)).max()
assert set(M.laser.zoom.values()) == {14, 12} and M.bron == "Mapterhorn, 10 tot 30 m" and not M.fijn
M = D.Hoogtemodel(fetch=grof, laser=D.Laser(fetch=kaart))
M.sample(la[:100], lo[:100])
assert M.fijn and M.bron == "Laserhoogtes (Mapterhorn)", M.bron


def stuk(z, x, y):
    raise OSError("geen internet")


M = D.Hoogtemodel(fetch=grof, laser=D.Laser(fetch=stuk))
assert (M.sample(la, lo) == 999).all() and M.bron == D.GROF and not M.fijn and M.laser.fouten == 3
print("laserhoogtes ok")
