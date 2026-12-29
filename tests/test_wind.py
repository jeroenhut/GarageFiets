"""Beschutting en windmodel op synthetische OSM-data."""

import sys, math
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from app.terrain import compute_shelter, Shelter
from app.weather import Wind
from tests.test_core import make_route


def synthetic_osm(rt):
    # route: eerst 400 m oost, dan 300 m noord. Bos ten zuiden (rechts) van het eerste stuk,
    # bomenrij ten westen (links) van het tweede stuk.
    la0, lo0 = rt.lat[0], rt.lon[0]
    m_lat, m_lon = 1 / 111320, 1 / (111320 * math.cos(math.radians(la0)))
    forest = [
        (la0 - 10 * m_lat, lo0),
        (la0 - 80 * m_lat, lo0),
        (la0 - 80 * m_lat, lo0 + 400 * m_lon),
        (la0 - 10 * m_lat, lo0 + 400 * m_lon),
        (la0 - 10 * m_lat, lo0),
    ]
    lo_end = rt.lon[-1]
    row = [(la0 + 20 * m_lat, lo_end - 12 * m_lon), (la0 + 300 * m_lat, lo_end - 12 * m_lon)]
    g = lambda pts: [{"lat": a, "lon": b} for a, b in pts]
    return [
        {"type": "way", "tags": {"landuse": "forest"}, "geometry": g(forest)},
        {"type": "way", "tags": {"natural": "tree_row"}, "geometry": g(row)},
    ]


def test_shelter():
    rt = make_route()
    sh = compute_shelter(rt, synthetic_osm(rt))
    S = Shelter(sh)
    L, R, rough = S.at(200)  # eerste stuk: bos rechts
    assert R > 0.6 and L < 0.1, (L, R)
    L2, R2, _ = S.at(560)  # tweede stuk: bomenrij links
    assert L2 > 0.1 and R2 < 0.05, (L2, R2)


def test_wind_sides():
    rt = make_route()
    w = Wind(rt, 0, rt.length, Shelter(compute_shelter(rt, synthetic_osm(rt))))
    w.set_points([(350, 8.0, 12.0, 180.0)])  # zuidenwind 8 m/s
    a = w.at(200, 90, gusts=False)  # oostwaarts: zuidenwind komt van rechts, bos rechts -> beschut
    b = w.at(560, 0, gusts=False)  # noordwaarts: rugwind, bomenrij links helpt niet
    print(
        "bos-kant",
        round(a["speed"], 2),
        a["where"],
        "| open rugwind",
        round(b["speed"], 2),
        round(b["head"], 2),
        b["where"],
    )
    assert a["speed"] < 0.5 * b["speed"]
    assert b["head"] < -4
    prof = w.profile(rt.to_dict(10)["dist"])
    assert len(prof) > 60


if __name__ == "__main__":
    test_shelter()
    test_wind_sides()
    print("OK wind")


def test_surface():
    from app.terrain import compute_surface, Surface

    rt = make_route()
    la0, lo0 = rt.lat[0], rt.lon[0]
    m_lon = 1 / (111320 * math.cos(math.radians(la0)))
    g = lambda pts: [{"lat": a, "lon": b} for a, b in pts]
    els = [
        {
            "type": "way",
            "tags": {"highway": "unclassified", "surface": "sett"},
            "geometry": g([(la0, lo0), (la0, lo0 + 200 * m_lon)]),
        },
        {
            "type": "way",
            "tags": {"highway": "cycleway", "surface": "asphalt"},
            "geometry": g([(la0, lo0 + 200 * m_lon), (la0, lo0 + 400 * m_lon)]),
        },
    ]
    S = Surface(compute_surface(rt, els))
    c1, r1, l1 = S.at(100)
    c2, r2, l2 = S.at(300)
    print("wegdek", l1, c1, r1, "|", l2, c2, r2, S.summary())
    assert l1 == "kasseien" and c1 > 0.009 and l2 == "asfalt"


def test_gewone_route():
    """Een gewone route met een gebouwde wereld gebruikt de kaartgegevens van de bouwer; anders vraagt de app ze met zijn naam
    erbij. Tot 15.20.3 ging dat zonder naam, weigerde de server, en reden kasseien als asfalt."""
    import json, tempfile
    from pathlib import Path

    import httpx

    from app import config, server, terrain
    from app.terrain import Surface
    from tests.test_core import make_route

    tmp = Path(tempfile.mkdtemp())
    config.LOCAL_FILE, config.DATA = tmp / "local.json", tmp / "data"
    config.save({"library_dir": str(tmp / "lib")})
    rt = make_route()
    geo = [{"lat": float(a), "lon": float(b)} for a, b in zip(rt.lat, rt.lon)]
    els = [{"type": "way", "tags": {"highway": "unclassified", "surface": "sett"}, "geometry": geo}]
    gevraagd = []

    def overpass(r):
        gevraagd.append(r)
        return httpx.Response(200 if "Garagefiets" in r.headers["user-agent"] else 406, json={"elements": els})

    client = httpx.Client(transport=httpx.MockTransport(overpass))
    echt = server.fetch_osm
    server.fetch_osm = lambda r: terrain.fetch_osm(r, client=client)
    try:
        for slug, keer in (("gebouwd", 0), ("nieuw", 1)):
            d = server.routes_dir() / slug
            d.mkdir(parents=True)
            if not keer:
                (d / "osm3d.json").write_text(json.dumps({"elements": els}), "utf-8")
            s = server.ensure_shelter(slug, rt)
            assert s and Surface(s["surface"]).at(100)[2] == "kasseien", slug
            assert len(gevraagd) == keer
    finally:
        server.fetch_osm = echt


if __name__ == "__main__":
    test_surface()
    test_gewone_route()
    print("OK wegdek")
