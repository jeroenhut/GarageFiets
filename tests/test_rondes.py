"""Rondes over bekende klimmen (app3d/rondes.py): klopt de lijst, en komt er uit een wegennet een nette ronde?"""

import math
import sys
import tempfile
from pathlib import Path

import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
from app import config  # noqa: E402
from tests import nepgebied as N  # noqa: E402

tmp = Path(tempfile.mkdtemp())
config.LOCAL_FILE = tmp / "local.json"
config.save({"library_dir": str(tmp / "lib"), "image_cache": str(tmp / "cache")}, None)

from app3d import gebied as GB  # noqa: E402
from app3d import rondes as R  # noqa: E402

# ---- 1. de lijst zelf
assert len(R.RONDES) >= 18 and {r["streek"] for r in R.RONDES} == {"Zuid-Limburg", "Vlaanderen", "Ardennen"}
assert len({r["id"] for r in R.RONDES}) == len(R.RONDES)
for r in R.RONDES:
    for lat, lon in [r["start"][:2], *(R.KLIMMEN[k]["top"] for k in r["klimmen"])]:
        dy = (lat - r["midden"][0]) * 111.32
        dx = (lon - r["midden"][1]) * 111.32 * math.cos(math.radians(lat))
        assert max(abs(dx), abs(dy)) < r["straal"] - 0.3, (r["id"], lat, lon)
    assert 3.4 < r["straal"] <= 8.3 and r["tekst"].endswith(".")
namen = {k for r in R.RONDES for k in r["klimmen"]}
assert {"Camerig", "Vaalserberg", "Eyserbosweg", "Keutenberg", "Cauberg", "Koppenberg", "Stockeu"} <= namen
assert namen == set(R.KLIMMEN), set(R.KLIMMEN) ^ namen

# ---- 2. een ronde over een verzonnen wegennet: klimmen op naam, van voet naar top, en terug bij de start
G = GB.Graaf.uit_osm(N.wegen(), N.GEBIED["lat"], N.GEBIED["lon"]).grootste().hoogtes(N.NepDEM()).knikken(N.NepDEM())
echt = {}
for k in GB.zoek_klimmen(G):
    b = GB.beschrijf(G, k)
    lon, lat = G.lonlat(*G.xy[k["top"]])
    echt.setdefault(b["naam"], (lat, lon, b["L"], b["m"]))
for n in ("Noordweg", "Zuidweg", "Oostweg"):
    la, lo, L, m = echt[n]
    R.KLIMMEN[n] = dict(weg=n.lower(), top=[la + 0.004, lo], L=L * 1.1, m=m * 0.9, zeker=False)  # plek niet precies
R.KLIMMEN["Bestaat niet"] = dict(weg="xyz", top=[N.GEBIED["lat"], N.GEBIED["lon"]], L=900, m=60, zeker=False)
la, lo, *_ = echt["Zuidweg"]
r = dict(id="proef", naam="Proefronde", midden=[N.GEBIED["lat"], N.GEBIED["lon"]], start=[la - 0.02, lo, "Dorp"])
r["klimmen"] = ["Noordweg", "Bestaat niet", "Zuidweg", "Oostweg"]
rt, v = R.maak(r, N.wegen(), N.NepDEM())
assert [k["naam"] for k in v["klimmen"]] == ["Noordweg", "Zuidweg", "Oostweg"] and v["ontbreekt"] == ["Bestaat niet"], v
assert GB.haversine(rt.lat[0], rt.lon[0], rt.lat[-1], rt.lon[-1]) < 20, "een ronde eindigt waar hij begint"
for k in v["klimmen"]:
    assert abs(math.log(k["m"] / echt[k["naam"]][3])) < 0.35, (k, echt[k["naam"]])
stap = np.hypot(np.diff(rt.lat) * 111320, np.diff(rt.lon) * 111320 * math.cos(math.radians(la)))
assert stap.max() < 60, "gat in de ronde"
assert v["nieuw"] >= 60 and v["keren"] <= 2, v
print("ronde ok", round(rt.length), v)

# ---- 3. van lijst naar route in de bibliotheek
R.RONDES.append(r | dict(streek="Proef", straal=4, km=10, tekst="Proef."))
slug = R.klaarzetten("proef", dem=N.NepDEM(), els=N.wegen())
q = next(x for x in R.lijst() if x["id"] == "proef")
assert q["stand"] == "route" and q["ontbreekt"] == ["Bestaat niet"] and q["slug"] == slug
print("rondes ok", len(R.RONDES) - 1)
