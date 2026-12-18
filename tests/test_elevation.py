"""Hoogteprofiel: brug over een dal, uitschieter, steile fout, lokaal GeoTIFF; kleuranalyse van straatbeelden."""

import sys, tempfile
from pathlib import Path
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
