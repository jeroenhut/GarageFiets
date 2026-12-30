"""De vijf punten uit de toets van 15.22 door ChatGPT (30 december 2026), nagemaakt met verzonnen gegevens. Zonder internet.
Draaien: python -m tests.test_testronde_fouten"""

import base64
import json
import os
import sys
import tempfile
import threading
import zipfile
from pathlib import Path
from unittest import mock

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from fastapi import HTTPException

from app import config

tmp = Path(tempfile.mkdtemp())
config.LOCAL_FILE = tmp / "local.json"
config.save({"library_dir": str(tmp / "lib"), "render_here": False, "auto_render": False}, None)
from app3d import controle, pipeline, poort, testronde

LANG = "ronde-om-het-hele-ijsselmeer-en-markermeer-"  # langer dan 40 tekens
ROUTES = [dict(slug=s, name=s, length=9000) for s in ("a-dorp", "b-dorp", LANG + "noord", LANG + "zuid")]
mock.patch.object(testronde.gf, "list_routes", lambda: ROUTES).start()
for r in ROUTES:
    w = pipeline.worlds_dir() / r["slug"]
    w.mkdir(parents=True)
    (w / "world.json").write_text("{}")
    pipeline.set_status(r["slug"], state="done", app="15.22")
FOTO = "data:image/jpeg;base64," + base64.b64encode(b"\xff\xd8geheime foto\xff\xd9").decode()
GEHEIM = ("iemand@voorbeeld.nl", "geheime foto", "321 W")


def meten(q, fps=90, klaar=True, systeem=None):
    """Wat de browser doet met het antwoord van `volgende`: starten, beelden sturen, afronden."""
    ronde = dict(ronde=q["ronde"], slug=q["slug"], poging=q["poging"])
    run = controle.start(controle.Start(slug=q["slug"], testronde=ronde, systeem=systeem or {}))["run"]
    for naam in ("01-vooruit.jpg", "overzicht.jpg"):
        controle.shot(run, controle.Shot(name=naam, data="data:image/jpeg;base64,/9j/"))
    p = dict(nr=1, km=0.5, beeld=dict(fps=fps, ms_p95=12), fouten=[], bestanden=["01-vooruit.jpg"])
    log = dict(versie="15.22", punten=[p], route=dict(slug=q["slug"]), systeem=systeem or {})
    if klaar:
        controle.done(run, controle.Done(log=log, text="# x"))
    return run


def af(q, **kw):
    return testronde.af(dict(ronde=q["ronde"], slug=q["slug"], poging=q["poging"], **kw))


def stand(ronde, slug):
    s = json.loads((controle._root() / ronde / "stand.json").read_text("utf-8"))
    return next(q for q in s["lijst"] if q["slug"] == slug)


def inhoud(p: Path) -> bytes:
    with zipfile.ZipFile(p) as z:
        return b"\n".join(n.encode() + b"\n" + z.read(n) for n in z.namelist())


def test_1_opmerkingen_blijven_prive():
    """Een opmerking bij een rit door B gaat niet mee met de testronde door A, en is daarna nog één keer te exporteren."""
    meta = dict(slug="b-dorp", km=3.2, rit="r1", watt="321 W")
    oid = controle.opmerking(controle.Opmerking(data=FOTO, meta=meta))["id"]
    controle.opmerking_wijzig(oid, controle.Oordeel(tekst="mail iemand@voorbeeld.nl"))
    s = testronde.start(dict(slugs=["a-dorp"]))
    d = controle._root() / s["map"]
    meten(testronde.volgende(dict(ronde=s["map"])), klaar=False)  # afgebroken
    testronde.zet(dict(ronde=s["map"], aan=False))
    testronde.zet(dict(ronde=s["map"], aan=True))
    q = testronde.volgende(dict(ronde=s["map"]))
    af(q, run=meten(q))
    for z in d.glob("*.zip"):
        alles = inhoud(z)
        assert not [g for g in GEHEIM if g.encode() in alles], z.name
    assert [o["id"] for o in controle.opmerkingen()] == [oid] and controle.opmerking_beeld(oid)
    r = controle.opmerkingen_zip()
    alles = inhoud(Path(r["zip"]))
    assert all(g.encode() in alles for g in GEHEIM)
    assert controle.opmerkingen() == []


def test_2_geheugen_per_berekening():
    """A op plek 0 stopt, B rekent door op plek 1. Bij weinig geheugen mag C er dan niet bij, tot B ook klaar is."""
    vrij = [30e9]
    with (
        tempfile.TemporaryDirectory() as t,
        mock.patch.object(config, "LOCAL_FILE", Path(t) / "local.json"),
        mock.patch.object(poort, "geheugen", lambda: (34e9, vrij[0])),
    ):
        a, b = poort._pak("rekenen", 2, 8e9), poort._pak("rekenen", 2, 8e9)
        assert a and b
        a.close()
        vrij[0] = 2e9
        assert poort._pak("rekenen", 2, 8e9) is None, "B rekent nog"
        b.close()
        c = poort._pak("rekenen", 2, 8e9)
        assert c, "alleen mag altijd, ook op een kleine computer"
        c.close()
        # twee die tegelijk vragen: hooguit één is de eerste
        for _ in range(25):
            uit, samen = [], threading.Barrier(4)

            def vraag(uit=uit, samen=samen):
                samen.wait()
                uit.append(poort._pak("rekenen", 3, 8e9))

            draden = [threading.Thread(target=vraag) for _ in range(4)]
            [q.start() for q in draden]
            [q.join() for q in draden]
            assert sum(f is not None for f in uit) == 1, uit
            [f.close() for f in uit if f]


def test_3_twee_rondes_door_elkaar():
    """Twee computers met dezelfde bibliotheek, zelfde wereld, zelfde seconde: elk houdt zijn eigen resultaat."""
    with mock.patch.object(testronde.time, "strftime", lambda f: "20261230-120000"):
        ra, rb = (testronde.start(dict(slugs=["a-dorp"]))["map"] for _ in range(2))
        assert ra != rb
        qa, qb = (testronde.volgende(dict(ronde=r)) for r in (ra, rb))
        va, vb = meten(qa, 111), meten(qb, 55)
    assert va != vb
    af(qa, run=va)
    assert (stand(ra, "a-dorp")["stand"], stand(rb, "a-dorp")["stand"]) == ("klaar", "bezig")
    try:
        af(qa | dict(ronde=rb), run=va)
        raise AssertionError("een resultaat van A hoort niet bij B")
    except HTTPException as e:
        assert e.status_code == 409
    qb = testronde.volgende(dict(ronde=rb)) if qb.get("klaar") else qb  # de pagina van B laadt opnieuw en vraagt weer
    af(qb, run=vb)
    assert (stand(ra, "a-dorp")["midden"], stand(rb, "a-dorp")["midden"]) == (111, 55)
    for r, fps in ((ra, 111), (rb, 55)):
        naam = stand(r, "a-dorp")["zip"]
        assert f'"fps": {fps}'.encode() in inhoud(controle._root() / r / naam)
        assert testronde.volgende(dict(ronde=r)) == dict(klaar=True)
    # een ronde die loopt wordt niet opgeruimd als een ander er drie nieuwe begint
    open_ = testronde.start(dict(slugs=["a-dorp"]))["map"]
    for _ in range(5):
        s = testronde.start(dict(slugs=["b-dorp"]))["map"]
        testronde.zet(dict(ronde=s, aan=False))
    assert (controle._root() / open_ / "stand.json").is_file()
    testronde.zet(dict(ronde=open_, aan=False))


def test_4_lange_namen():
    """Twee routes die de eerste 40 tekens delen, krijgen elk hun eigen bestanden en hun eigen voorganger."""
    s = testronde.start(dict(slugs=[LANG + "noord", LANG + "zuid"]))
    d = controle._root() / s["map"]
    for fps in (101, 44):
        q = testronde.volgende(dict(ronde=s["map"]))
        af(q, run=meten(q, fps))
    n, z = stand(s["map"], LANG + "noord"), stand(s["map"], LANG + "zuid")
    assert n["zip"] != z["zip"] and (n["midden"], z["midden"]) == (101, 44)
    for q, fps in ((n, 101), (z, 44)):
        assert f'"fps": {fps}'.encode() in inhoud(d / q["zip"])
        naam = Path(q["zip"]).stem
        assert (d / "logboeken" / f"{naam}.json").is_file() and (d / "logboeken" / f"{naam}.jpg").is_file()
        assert controle._vorige(q["slug"])["punten"] == [[0.5, fps, 12]]


def test_4b_voorganger():
    """Alleen dezelfde route op dezelfde computer telt als vorige meting."""
    laptop, pc = (
        dict(gpu=g, profiel=p, beeld="nieuw", renderer="WebGPU") for g, p in (("Iris", "laptop"), ("RTX", "pc"))
    )
    for sys_, fps in ((pc, 140), (laptop, 35)):
        s = testronde.start(dict(slugs=["b-dorp"]))
        q = testronde.volgende(dict(ronde=s["map"]))
        af(q, run=meten(q, fps, systeem=sys_))
    assert controle._vorige("b-dorp", pc)["punten"][0][1] == 140
    assert controle._vorige("b-dorp", laptop)["punten"][0][1] == 35
    assert controle._vorige("b") == {}, "b-dorp is een andere route dan b"


def test_5_storing_bij_afronden():
    """Bij elke schrijfstap kan het misgaan. Nog eens vragen, of de pagina opnieuw laden, geeft één geldig resultaat en geen
    nieuwe meting."""
    echt = {k: getattr(o, k) for o, k in ((config, "write_json"), (os, "replace"))}
    kopie = testronde.shutil.copyfile
    for herlaad in (False, True):
        for kapot in range(1, 9):
            s = testronde.start(dict(slugs=["a-dorp"]))
            q = testronde.volgende(dict(ronde=s["map"]))
            run = meten(q, 77)
            teller = [0]

            def stuk(f, na, teller=teller, kapot=kapot):
                def doe(*a, **k):
                    teller[0] += 1
                    if teller[0] == kapot and not na:
                        raise OSError("NAS weg")
                    uit = f(*a, **k)
                    if teller[0] == kapot:
                        raise OSError("NAS weg, net na het schrijven")
                    return uit

                return doe

            na = kapot % 2 == 0
            with (
                mock.patch.object(config, "write_json", stuk(echt["write_json"], na)),
                mock.patch.object(testronde.os, "replace", stuk(echt["replace"], na)),
                mock.patch.object(testronde.shutil, "copyfile", stuk(kopie, na)),
            ):
                try:
                    af(q, run=run)
                except OSError:
                    pass
            if herlaad:
                assert testronde.volgende(dict(ronde=s["map"])) == dict(klaar=True), (kapot, "geen tweede meting")
            else:
                af(q, run=run)
            af(q, run=run)  # en nog eens: verandert niets
            w = stand(s["map"], "a-dorp")
            assert (w["stand"], w["midden"], w["poging"]) == ("klaar", 77, 1), (herlaad, kapot, w)
            assert testronde.heel(controle._root() / s["map"] / w["zip"]), kapot
            assert not (controle._root() / run).exists(), "opgeruimd"


def test_5b_half_archief():
    """Een half zipbestand telt niet als klaar; dan meten we opnieuw."""
    s = testronde.start(dict(slugs=["a-dorp"]))
    q = testronde.volgende(dict(ronde=s["map"]))
    run = meten(q)
    z = controle._root() / f"{run}.zip"
    z.write_bytes(z.read_bytes()[:-60])
    try:
        af(q, run=run)
        raise AssertionError("half bestand")
    except HTTPException as e:
        assert e.status_code == 409
    assert stand(s["map"], "a-dorp")["stand"] == "bezig"
    q2 = testronde.volgende(dict(ronde=s["map"]))
    assert q2["poging"] == 2
    try:
        af(q, run=run)
        raise AssertionError("een oude poging komt te laat")
    except HTTPException as e:
        assert e.status_code == 409
    af(q2, run=meten(q2))
    assert stand(s["map"], "a-dorp")["stand"] == "klaar"


if __name__ == "__main__":
    mis = 0
    for naam, f in list(globals().items()):
        if naam.startswith("test_") and callable(f):
            try:
                f()
                print("OK", naam)
            except Exception as e:
                mis += 1
                print("FOUT", naam, type(e).__name__, str(e)[:200])
    if mis:
        sys.exit(1)
    print("testronde, vijf punten: in orde")
