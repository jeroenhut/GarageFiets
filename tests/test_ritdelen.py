"""Rit delen (app3d/ritdelen.py): alles van deze ene rit in één zip, en niets van een andere. Vermogen alleen als je dat wilt.
Draaien: python -m tests.test_ritdelen"""

import base64, io, json, sys, tempfile, time, zipfile
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from app import config

tmp = Path(tempfile.mkdtemp())
config.LOCAL_FILE, config.DATA = tmp / "local.json", tmp / "data"
config.save({"library_dir": str(tmp / "lib")}, {"strava": {"client_secret": "zeergeheim123"}})
from fastapi.testclient import TestClient

from app import logboek, opname
from app3d import controle, ritdelen
from app3d.server import app

c = TestClient(app)

# ---- een rit over middernacht, van 23:59:30 tot 00:00:20, met van alles eromheen
nacht = time.mktime(time.strptime("2026-12-29 00:00:00", "%Y-%m-%d %H:%M:%S"))
van, tot = nacht - 30, nacht + 20


def rit(rid, route, date, einde, watt, fit):
    d = opname.hier() / rid
    d.mkdir(parents=True)
    (d / "ride.fit").write_bytes(fit)
    som = dict(
        id=rid, route=route, name="Testrit", date=date, einde=einde, distance=12345.0, seconds=1800, avg_power=watt
    )
    (d / "summary.json").write_text(json.dumps(som), "utf-8")


rit("rit_a", "testrit", van, tot, 211, b"fit-van-a")
rit("rit_b", "testrit", tot + 25, tot + 1800, 322, b"fit-van-b")  # zelfde route, 25 seconden later


def regel(t, soort, tekst):
    p = logboek.map_() / time.strftime("logboek-%Y-%m-%d.txt", time.localtime(t))
    with p.open("a", encoding="utf-8") as f:
        f.write(f"{time.strftime('%H:%M:%S', time.localtime(t))}.123 {soort:<7} {tekst}\n")


def meting(t, m, fps, traagst, h, slug="testrit"):
    k = time.strftime("%H:%M:%S", time.localtime(t))
    regel(
        t,
        "scherm",
        f"{k} rit: {slug} op {m} m (riding): {fps} beelden/s (scherm 60), traagste {traagst} ms, {h} haperingen, processor "
        '6.0 ms, 9 tegels, 300 opdrachten, 900k driehoeken, schaal 0.85, zicht 580, schaduw 1024, trager gezet: ["verte"]',
    )


regel(van - 4000, "server", "van gisteren, hoort er niet bij")
meting(van - 90, 1, 11, 999, 9)  # een andere rit op dezelfde route, net ervoor
meting(van + 10, 500, 30, 40, 0)
meting(tot - 10, 900, 21, 310, 3)
meting(tot - 5, 77, 5, 5000, 50, slug="andere")
regel(tot - 8, "sensor", "trainer: kwijt")
regel(tot - 7, "scherm", r"FOUT: tegel kapot in C:\Users\Fictief Voorbeeld\x voor fictief@voorbeeld.nl")
regel(tot + 180, "scherm", "FOUT: lang na de rit")
# wat de ritlus zelf neerzet
regel(van - 120, "rit", "begin rit_0")
regel(van - 70, "server", "tijdens rit nul")
regel(van - 60, "rit", "einde rit_0")
regel(van - 20, "scherm", "rit: geladen in 4 s")
regel(van, "rit", "begin rit_a")
regel(tot, "rit", "einde rit_a")
regel(tot + 3, "server", "net na a")
regel(tot + 25, "rit", "begin rit_b")
regel(tot + 30, "sensor", "trainer: iets van b")
meting(tot + 40, 8642, 44, 77, 1)
# een logboek staat op volgorde van tijd
for p in logboek.map_().glob("logboek-*.txt"):
    p.write_text("\n".join(sorted(p.read_text("utf-8").splitlines())) + "\n", "utf-8")
(logboek.map_() / "crash.txt").write_text("oude crash", "utf-8")

jpg = "data:image/jpeg;base64," + base64.b64encode(b"\xff\xd8nep\xff\xd9").decode()


def opmerking(t, tekst, rid=None):
    """Een opmerking met een zelfgekozen tijd."""
    oid = c.post(
        "/api3d/controle/opmerking", json={"data": jpg, "meta": {"slug": "testrit", "km": 0.9, "rit": rid}}
    ).json()["id"]
    c.post(f"/api3d/controle/opmerkingen/{oid}", json={"soort": [], "tekst": tekst})
    nieuw = time.strftime("%Y%m%d-%H%M%S", time.localtime(t)) + "-0"
    for e in (".jpg", ".json"):
        p = controle._open() / f"{oid}{e}"
        b = p.read_bytes().replace(oid.encode(), nieuw.encode())
        p.unlink()
        (controle._open() / f"{nieuw}{e}").write_bytes(b)
    return nieuw


oud = opmerking(tot - 4, "zonder ritnummer")
van_b = opmerking(tot + 60, "tweede rit: 333 W en 174 bpm", "rit_b")
mijn = opmerking(tot + 300, "huis zweeft, sleutel zeergeheim123", "rit_a")  # op het eindscherm gemaakt


def pak(rid="rit_a", **q):
    r = c.post("/api3d/delen", json={"rid": rid, **q})
    assert r.status_code == 200, r.text
    z = zipfile.ZipFile(io.BytesIO(c.get(f"/api3d/delen/{r.json()['run']}.zip").content))
    return r.json()["run"], {n.split("/", 1)[1]: z.read(n) for n in z.namelist() if not n.endswith("/")}


# ---- 1. zonder vinkje: deze rit, en verder niets
run, z = pak(tekst="Bocht 3 schokte, mail fictief@voorbeeld.nl")
lees = z["LEESMIJ.md"].decode()
assert "Bocht 3 schokte" in lees and "12.3 km in 30 minuten" in lees
assert "mediaan 30, laagste 21 (2 metingen" in lees and "Haperingen: 3, traagste beeld 310 ms" in lees, lees
assert "trainer: kwijt" in lees and "tegel kapot" in lees and f"opmerkingen/{mijn}.jpg" in lees
assert "geladen in 4 s" in z["logboek.txt"].decode() and "net na a" in z["logboek.txt"].decode()
assert set(z) == {"LEESMIJ.md", "logboek.json", "logboek.txt", f"opmerkingen/{mijn}.jpg", f"opmerkingen/{mijn}.json"}, (
    set(z)
)
alles = b"\n".join(z.values()).decode("utf-8", "replace")
for fout in (
    "211",
    "333 W",
    "174 bpm",
    "zonder ritnummer",
    "van gisteren",
    "tijdens rit nul",
    "iets van b",
    "8642",
    "op 1 m",
    "lang na de rit",
    "oude crash",
):
    assert fout not in alles, f"hoort er niet in: {fout}"
for prive in ("zeergeheim123", "fictief@voorbeeld.nl", "Fictief", "Voorbeeld"):
    assert prive not in alles, f"niet weggehaald: {prive}"
assert {q["id"] for q in c.get("/api3d/controle/opmerkingen").json()} == {oud, van_b}, "de rest blijft openstaan"

# ---- 2. met vinkje wel cijfers; opnieuw inpakken houdt de opmerking vast; vinkje weer uit haalt ze eruit
run2, z = pak(run=run, cijfers=True)
assert run2 == run and z["ride.fit"] == b"fit-van-a" and json.loads(z["rit.json"])["avg_power"] == 211
assert f"opmerkingen/{mijn}.jpg" in z
assert "ride.fit" not in pak(run=run)[1]

# ---- 3. twee ritten in dezelfde seconde krijgen elk hun eigen zip
echt, ritdelen.time.strftime = time.strftime, lambda v, *t: echt(v, *t) if t else "20261229-151659"
run_a, _ = pak()
run_b, zb = pak("rit_b", cijfers=True)
ritdelen.time.strftime = echt
assert run_a != run_b and zb["ride.fit"] == b"fit-van-b"
assert f"opmerkingen/{van_b}.jpg" in zb and "333 W" in zb["LEESMIJ.md"].decode(), "de opmerking van b zit bij b"
assert "iets van b" in zb["logboek.txt"].decode() and "kapot" not in zb["logboek.txt"].decode()
assert b"fit-van-b" not in c.get(f"/api3d/delen/{run_a}.zip").content
assert c.post("/api3d/delen", json={"rid": "rit_b", "run": run_a, "cijfers": True}).status_code == 409
assert c.post("/api3d/delen", json={"rid": "bestaat-niet"}).status_code == 404
assert c.post("/api3d/delen", json={"rid": "rit_a", "run": "../weg"}).status_code == 400


# ---- 4. de NAS is echt weg: de rit staat nog hier, dus delen werkt
def weg():
    raise config.GeenBibliotheek("NAS weg")


library, config.library = config.library, weg
_, z = pak(tekst="zonder NAS")
assert "zonder NAS" in z["LEESMIJ.md"].decode() and "niet bereikbaar" in z["LEESMIJ.md"].decode()
assert c.post("/api3d/delen", json={"rid": "staat-op-de-nas"}).status_code == 503
config.library = library

# ---- 5. een oude rit zonder eindtijd neemt niets van later mee
p = opname.hier() / "rit_a" / "summary.json"
som = json.loads(p.read_text("utf-8"))
del som["einde"]
p.write_text(json.dumps(som | {"seconds": 40}), "utf-8")
_, z = pak()
assert "8642" not in z["logboek.txt"].decode() and "lang na de rit" not in z["logboek.txt"].decode()

# ---- 6. niet eindeloos bewaren
for _ in range(6):
    pak()
assert len(list((config.DATA / "delen").glob("*.zip"))) == ritdelen.BEWAAR
print("OK rit delen")
