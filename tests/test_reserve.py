"""De energiereserve (app/reserve.py): leeglopen, weer vullen, het blok vooruitkijken en de waarde uit een vermogenscurve."""

import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from app import workout
from app.reserve import Reserve, uit_curve, uit_rit

r = Reserve(250, 20)
for _ in range(600):  # een minuut 350 W: 100 W erboven is 6 kJ
    r.tik(350, 0.1)
assert abs(r.nu - 14000) < 1 and r.stand()["pct"] == 70
assert 138 <= r.stand()["nog"] <= 141, r.stand()  # 14 kJ met 100 W tegelijk
s = r.stand(doel=300, rest=120)
assert s["na"] == 40 and "nog" not in s, s  # nog twee minuten 50 W erboven
assert "na" not in r.stand(doel=200, rest=120)

# rustig rijden vult de reserve, stilstaan sneller, en hij wordt nooit voller dan vol
a, b = Reserve(250, 20), Reserve(250, 20)
a.nu = b.nu = 5000
a.tik(150, 120)
b.tik(0, 120)
assert 5000 < a.nu < b.nu < 20000
b.tik(0, 3600)
assert b.stand()["pct"] == 100 and b.nu <= b.vol
# in kleine stapjes of in één keer: het maakt niet uit
c, d = Reserve(250, 20), Reserve(250, 20)
c.nu = d.nu = 5000
for _ in range(3000):
    c.tik(150, 0.1)
d.tik(150, 300)
assert abs(c.nu - d.nu) < 1

# onder nul: op het scherm 0%, en na afloop een voorstel voor een grotere reserve
r.tik(400, 120)
assert r.nu < 0 and r.stand()["pct"] == 0 and r.stand()["nog"] == 0
u = r.uitslag()
assert u["voorstel"] == 24.0 and u["laagste"] == 0 and u["boven_ftp_kj"] == 24.0, u
assert "voorstel" not in a.uitslag()

# verder rijden na een herstart, en rare instellingen
v = Reserve(250, 20)
v.herstel(r.bewaar())
assert v.uitslag() == u
v.herstel(None)
assert Reserve(250, None).vol == 20000 and Reserve(250, "x").vol == 20000 and Reserve(250, 9999).vol == 60000

# uit de curve telt de inspanning met de meeste arbeid boven FTP, niet een sprint en niet een uur
secs, watts = [5, 60, 180, 480, 1200, 3600], [900, 450, 340, 296, 262, 251]
assert uit_curve(secs, watts, 250) == {"kj": 22.0, "seconden": 480, "watt": 296}
assert uit_curve([], [], 250) is None and uit_curve([300], [None], 250) is None and uit_curve([300], [255], 250) is None


# een hele rit: twee keer 4 minuten 50 W boven FTP met een minuut rust vraagt meer dan één blok van 12 kJ, maar minder dan 24
tijd = list(range(1000))
rit = [150] * 100 + [300] * 240 + [100] * 60 + [300] * 240 + [150] * 360
kj = uit_rit(tijd, rit, 250)
assert 18 < kj < 23, kj
r = Reserve(250, kj)
for q in rit:
    r.tik(q, 1)
assert 0 <= r.laagste < 200, r.laagste
assert uit_rit([], [], 250) == 5 and uit_rit(tijd, [150] * 1000, 250) == 5


# het antwoord van intervals.icu, nagebootst
class Antwoord:
    def __init__(self, d):
        self.d = d

    def raise_for_status(self):
        pass

    def json(self):
        return self.d


def nep(url, **k):
    if url.endswith("sport-settings"):
        return Antwoord([{"types": ["Run"], "ftp": 400}, {"types": ["Ride", "VirtualRide"], "ftp": 250, "max_hr": 190}])
    if url.endswith("activities"):
        return Antwoord(ritten)
    if "/activity/" in url:
        gevraagd.append(url)
        assert k["params"] == {"types": "time,watts"}
        return Antwoord([{"type": "time", "data": tijd}, {"type": "watts", "data": zwaar if "/a2/" in url else rit}])
    assert url.endswith("athlete/i1/power-curves.json") and k["params"] == {"curves": "90d", "type": "Ride"}
    return Antwoord({"list": [{"secs": secs, "values": watts}]})


zwaar = [150] * 100 + [None] + [350] * 230 + [100] * 60 + [300] * 200 + [150] * 409
ritten, gevraagd = [{"id": "s1", "type": None}, {"id": "r1", "type": "Run", "icu_max_wbal_depletion": 99999}], []
echt, workout.httpx.get = workout.httpx.get, nep
try:
    assert workout.icu_atleet("i1", "sleutel", 200) == {
        "ftp": 250,
        "max_hr": 190,
        "w_kj": 22.0,
        "uit": {"seconden": 480, "watt": 296},
    }
    # een rit die meer vroeg dan de beste losse inspanning; alleen de drie diepste ritten worden nagerekend
    ritten += [
        {
            "id": f"a{i}",
            "type": "Ride",
            "start_date_local": f"2026-11-0{i}T10:00:00",
            "icu_max_wbal_depletion": 20000 + i,
        }
        for i in range(1, 5)
    ]
    a = workout.icu_atleet("i1", "sleutel", 200)
    assert len(gevraagd) == 3 and not any("/a1/" in q or "/r1/" in q for q in gevraagd), gevraagd
    assert a["uit"] == {"rit": "2026-11-02"} and 26 < a["w_kj"] < 33 and a["w_kj"] % 0.5 == 0, a
    # lukt het nakijken van de ritten niet, dan blijft de losse inspanning staan
    ritten.append("kapot")
    assert workout.icu_atleet("i1", "sleutel", 200)["w_kj"] == 22.0
    workout.httpx.get = lambda url, **k: Antwoord([] if "sport" in url else {"list": []})
    assert workout.icu_atleet("i1", "sleutel", 200) == {}
finally:
    workout.httpx.get = echt
print("OK reserve")
