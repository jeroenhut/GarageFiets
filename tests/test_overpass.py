"""OpenStreetMap ophalen: in stukken, andere server bij 502/429, en cache bij opnieuw bouwen."""

import sys, tempfile
from pathlib import Path
import httpx

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from tests import test_world as TW
from app3d import osm3d

calls = []
FIXED = TW.demo_osm()


def handler(req):
    calls.append(req.url.host)
    if req.url.host == "overpass-api.de":
        return httpx.Response(502)
    if req.url.host == "overpass.kumi.systems" and len([c for c in calls if c == "overpass.kumi.systems"]) == 1:
        return httpx.Response(429)
    return httpx.Response(200, json={"elements": FIXED})


client = httpx.Client(transport=httpx.MockTransport(handler))
rt = TW.demo_route()
cache = Path(tempfile.mkdtemp()) / "osm3d.json"
osm3d.PIECE = 600.0
prog = []
els = osm3d.fetch_corridor(
    rt, client=client, cache=cache, progress=lambda i, n: prog.append((i, n)), sleep=lambda s: None
)
print(len(els), "elementen,", len(calls), "aanvragen:", calls[:6], "voortgang", prog[-1])
assert (
    len(els) == len(FIXED) + 2 * sum(1 for e in FIXED if e.get('id') is None)
    and prog[-1][0] == prog[-1][1] > 1
    and cache.exists()
)
n = len(calls)
els2 = osm3d.fetch_corridor(rt, client=client, cache=cache, sleep=lambda s: None)
assert len(calls) == n and len(els2) == len(els), "cache niet gebruikt"
print("OK overpass")
