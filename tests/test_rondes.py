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

# ---- 3b. klimmen waarvan de echte plek is nagezocht
k = R.KLIMMEN["Haussire"]
assert GB.haversine(*k["top"], 50.2062, 5.6092) < 200 and k["zeker"], "in de nacht van 30 december 2026 niet gevonden"

# ---- 4. een ronde die in een trainingsgebied ligt, loopt door de wereld van dat gebied (15.14)
from app3d import rondenet as RN  # noqa: E402

past = {x["id"]: (RN.gebied_voor(x) or {}).get("id") for x in R.RONDES[:-1]}
eigen = {k for k, v in past.items() if not v}
assert eigen == {"kemmelberg", "hoei", "faucons", "haussire"}, eigen
assert past["groot-limburg"] == "zuid-limburg" and past["muur-bosberg"] == "vlaamse-ardennen", past
groot = N.GEBIED | dict(id="proefgebied", straal=7.5, km=40)
GB.GEBIEDEN.append(groot)
r2 = r | dict(id="proef2", naam="Proefronde door het gebied", streek="Proef", straal=4, km=10, tekst="Proef.")
R.RONDES.append(r2)
R.KLIMMEN.pop("Bestaat niet")
R.KLIMMEN["Bestaat niet"] = dict(weg="xyz", top=[N.GEBIED["lat"], N.GEBIED["lon"]], L=900, m=60, zeker=False)
assert RN.gebied_voor(r2)["id"] == "proefgebied" and RN.klaar(r2, groot) is None, "nog niet in kaart"
q = next(x for x in R.lijst() if x["id"] == "proef2")
assert q["stand"] == "leeg" and q["gebied"] == groot["naam"], q
GB.aanmaken(groot)
GB.voorbereiden(GB.slug_van("proefgebied"), dem=N.NepDEM(), els=N.wegen())
net = GB.net_van(GB.slug_van("proefgebied"))
assert set(net["info"]["bekend"]) == {"Noordweg", "Zuidweg", "Oostweg"}, net["info"]["bekend"].keys()
q = next(x for x in R.lijst() if x["id"] == "proef2")
assert q["stand"] == "route" and q["slug"] == "ronde-proef2-gebied" and q["ontbreekt"] == ["Bestaat niet"], q
rit = config.read_json_retry(config.library() / "routes" / q["slug"] / "rit.json", None)
assert [d["naam"] for d in rit["delen"] if d["soort"] == "klim"] == ["Noordweg", "Zuidweg", "Oostweg"], rit["delen"]
nt = RN.Net(net)
bg = [s[0] for s in rit["stukken"]]
assert all(nt.eind(a) == nt.kop(b) for a, b in zip(bg, bg[1:])) and nt.eind(bg[-1]) == nt.kop(bg[0]), (
    "een gat in de ronde"
)
for nr, deel in enumerate(rit["delen"]):
    if deel["soort"] == "klim":
        op = sum(nt.stijging(s[0]) for s in rit["stukken"] if s[3] == nr)
        assert abs(math.log(op / echt[deel["naam"]][3])) < 0.4, (deel, op, echt[deel["naam"]])
assert rit["nieuw"] >= 55 and rit["keren"] <= 2, rit
print("door het gebied ok", round(rit["lengte"]), rit["nieuw"], rit["keren"], rit["ontbreekt"])
