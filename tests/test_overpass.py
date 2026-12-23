"""OpenStreetMap ophalen: weinig vragen, kapotte servers overslaan, wachten bij drukte, en cache bij opnieuw bouwen."""

import sys
import tempfile
import time
from pathlib import Path

import httpx

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from app3d import osm3d, overpass  # noqa: E402
from tests import test_world as TW  # noqa: E402

FIXED = TW.demo_osm()
gevraagd, geslapen, meldingen = [], [], []
MAIN = "overpass-api.de"


def server(gedrag):
    def handler(req):
        gevraagd.append(req.url.host)
        return gedrag(req.url.host, gevraagd.count(req.url.host))

    gevraagd.clear(), geslapen.clear(), meldingen.clear(), overpass._stuk.clear()
    return httpx.Client(transport=httpx.MockTransport(handler))


goed = lambda: httpx.Response(200, json={"elements": FIXED})
kapot = lambda: httpx.Response(200, text="<html>runtime error</html>")

# 0. de vraag zelf: het kader staat bovenaan en er is niets oningevuld gebleven
vraagtekst = osm3d._query("52.1,8.0,52.2,8.1")
assert "[bbox:52.1,8.0,52.2,8.1]" in vraagtekst and "{" not in vraagtekst and '["shop"]' in vraagtekst
assert vraagtekst.count("(") == vraagtekst.count(")")

# 1. de hoofdserver doet het: één vraag per vak, verder niets
rt = TW.demo_route()
cache = Path(tempfile.mkdtemp()) / "osm3d.json"
osm3d.VAK = 900.0
prog = []
cl = server(lambda h, n: goed())
els = osm3d.fetch_corridor(rt, client=cl, cache=cache, progress=lambda *a: prog.append(a), sleep=geslapen.append)
vakken = len(osm3d._vakken(rt, 300))
assert vakken > 1 and gevraagd == [MAIN] * vakken and not geslapen, gevraagd
assert prog[-1][:2] == (vakken, vakken) and cache.exists()
assert 0.5 * len(FIXED) < len({(e["type"], e.get("id")) for e in els}), len(els)
assert osm3d.fetch_corridor(rt, client=cl, cache=cache) == els and len(gevraagd) == vakken, "cache niet gebruikt"

# 2. hoofdserver vraagt om geduld, twee reserveservers zijn stuk, de laatste doet het: zonder pauze klaar
cl = server(lambda h, n: httpx.Response(429) if h == MAIN else goed() if "mail" in h else kapot())
assert overpass.vraag("x", cl, geslapen.append) == FIXED and not geslapen and len(gevraagd) == 4
overpass.vraag("x", cl, geslapen.append)
assert len(gevraagd) == 6, "een kapotte server wordt de tweede keer overgeslagen"

# 3. alles druk: even wachten, dat melden, en dan opnieuw
cl = server(lambda h, n: goed() if n > 1 else httpx.Response(429))
assert overpass.vraag("x", cl, geslapen.append, meldingen.append) == FIXED
assert geslapen == [3] and "druk" in meldingen[0]

# 4. de hoofdserver is traag: een tweede server komt erbij en wint
overpass.GEDULD = 0.1
cl = server(lambda h, n: (time.sleep(1.5), goed())[1] if h == MAIN else goed())
t = time.time()
assert overpass.vraag("x", cl, geslapen.append) == FIXED and time.time() - t < 1

# 5. een half antwoord telt niet
cl = server(
    lambda h, n: (
        httpx.Response(200, json={"elements": [], "remark": "runtime error: timed out"}) if h == MAIN else goed()
    )
)
assert overpass.vraag("x", cl, geslapen.append) == FIXED

# 6. alleen wat echt langs de route ligt blijft over
la, lo = float(rt.lat[0]), float(rt.lon[0])
dicht = {"type": "node", "id": 1, "lat": la + 0.001, "lon": lo}
ver = {"type": "node", "id": 2, "lat": la + 0.02, "lon": lo + 0.05}
assert osm3d._langs([dicht, ver], rt, 300) == [dicht]
print("OK overpass")
