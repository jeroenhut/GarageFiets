"""Testronde langs alle werelden (15.22): volgorde, opruimen, wachten op het bouwen en verder na een storing. Zonder internet.
Draaien: python -m tests.test_testronde"""

import sys
import tempfile
import zipfile
from pathlib import Path
from unittest import mock

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from app import config

tmp = Path(tempfile.mkdtemp())
config.LOCAL_FILE = tmp / "local.json"
config.save({"library_dir": str(tmp / "lib"), "render_here": True}, None)
from app3d import builder, controle, nacht, pipeline, testronde

ROUTES = [
    dict(slug="b-dorp", name="Berg", length=9000),
    dict(slug="a-dorp", name="Aa", length=12000),
    dict(slug="niet-gebouwd", name="Later", length=5000),
    dict(slug="rit-door-berg", name="Training", length=5000, rit="b-dorp"),
]
mock.patch.object(testronde.gf, "list_routes", lambda: ROUTES).start()


def bouw(slug):
    w = pipeline.worlds_dir() / slug
    w.mkdir(parents=True, exist_ok=True)
    (w / "world.json").write_text("{}")
    pipeline.set_status(slug, state="done", app="15.22")


bouw("a-dorp")
bouw("b-dorp")


NU = {}  # de ronde en de poging die nu lopen, zoals de browser ze onthoudt


def begin(**kw):
    NU.update(testronde.start(kw), ronde=None)
    NU["ronde"] = NU["map"]
    return NU


def volgende():
    q = testronde.volgende(dict(ronde=NU["ronde"]))
    NU.update({k: q[k] for k in ("slug", "poging") if k in q})
    return q


def af(**kw):
    return testronde.af({k: NU[k] for k in ("ronde", "slug", "poging")} | kw)


def rijden(slug, fps=(90, 60, 120)):
    """Wat de browser doet: beelden, logboek, zip."""
    ronde = {k: NU[k] for k in ("ronde", "slug", "poging")}
    run = controle.start(controle.Start(slug=slug, testronde=ronde))["run"]
    controle.shot(run, controle.Shot(name="overzicht.jpg", data="data:image/jpeg;base64,/9j/"))
    controle.shot(run, controle.Shot(name="01-vooruit.jpg", data="data:image/jpeg;base64,/9j/"))
    p = [dict(nr=i + 1, km=float(i), beeld=dict(fps=f, ms_p95=12), fouten=[]) for i, f in enumerate(fps)]
    p[0]["rijden"] = dict(op_tijd=0.98, haperingen=2)
    log = dict(versie="15.22", punten=p, wereld=dict(built=dict(app="15.22")), verdacht=[[2, ["60 beelden"]]])
    controle.done(run, controle.Done(log=log, text="# x"))
    return run


assert [q["slug"] for q in testronde.werelden()] == ["a-dorp", "b-dorp"], "alleen wat klaar is, en geen losse ritten"
assert testronde.stand()["ronde"] is None and not testronde.meet()

# ---- 1. twee werelden achter elkaar; ondertussen bouwt deze computer niets
s = begin(slugs=["a-dorp", "b-dorp"], kort=True)
d = controle._root() / s["map"]
q = volgende()
assert (q["slug"], q["nr"], q["van"], q["kort"]) == ("a-dorp", 1, 2, True) and testronde.meet()
run = rijden("a-dorp")
af(run=run)
assert sorted(p.name for p in d.iterdir()) == ["OVERZICHT.md", "a-dorp.zip", "logboeken", "overzicht.zip", "stand.json"]
assert not (controle._root() / run).exists(), "de losse beelden zitten in de zip"
with zipfile.ZipFile(d / "a-dorp.zip") as z:
    assert any(n.endswith("01-vooruit.jpg") for n in z.namelist())
assert volgende()["slug"] == "b-dorp"
# het beeld valt weg: nog één keer, daarna overslaan
assert volgende()["slug"] == "b-dorp"
assert volgende() == dict(klaar=True) and not testronde.meet()
s = testronde.stand()["ronde"]
assert [q["stand"] for q in s["lijst"]] == ["klaar", "fout"] and not s["aan"]
a = s["lijst"][0]
assert (a["midden"], a["laagst"], a["tempo"], a["haperingen"]) == (90, 60, 98, 2), a
tekst = (d / "OVERZICHT.md").read_text("utf-8")
assert "| Aa | 15.22 | 3 | 90 | 60 | 98% | 2 | 0 | 1 | a-dorp.zip |" in tekst and "**Berg**" in tekst, tekst
with zipfile.ZipFile(d / "overzicht.zip") as z:
    assert {Path(n).name for n in z.namelist()} == {"OVERZICHT.md", "a-dorp.json", "a-dorp.jpg"}
assert controle._vorige("a-dorp")["punten"][0] == [0.0, 90, 12], "een volgende ronde vergelijkt met deze"

# ---- 2. stoppen, verdergaan, en een wereld die niet opent
begin(slugs=["a-dorp", "b-dorp"])
assert volgende()["slug"] == "a-dorp"
testronde.zet(dict(ronde=NU["ronde"], aan=False))
assert volgende() == dict(klaar=True) and not testronde.meet()
s = testronde.zet(dict(ronde=NU["ronde"], aan=True))
assert [q["stand"] for q in s["lijst"]] == ["open", "open"]
assert volgende()["slug"] == "a-dorp"
af(fout="wereld is stuk")
assert volgende()["slug"] == "b-dorp"
af(run=rijden("b-dorp"))
assert volgende() == dict(klaar=True)

# ---- 3. eerst het bouwen laten uitlopen, en meenemen wat er dan bij is gekomen
begin(alles=True)
nacht._schrijf(aan=True, wijze="door")
assert "gebouwd" in volgende()["wacht"] and not testronde.meet(), "anders wachten ze op elkaar"
nacht._schrijf(aan=False)
draad = mock.Mock(is_alive=lambda: True)
with mock.patch.dict(builder._lopend, x=draad):
    assert "wacht" in volgende()
    config.save({"render_here": False, "auto_render": False}, None)
    assert not testronde._wachten(), "op de laptop maakt het niet uit wat de pc doet"
    config.save({"render_here": True}, None)
bouw("niet-gebouwd")
q = volgende()
assert q["van"] == 3, q
nacht._schrijf(aan=True, wijze="nacht")
assert not testronde._wachten(), "de nachtbouw begint pas later, en wacht dan op ons"

# ---- 4. venster dicht: na een paar minuten mag het bouwen weer
with mock.patch.object(testronde.time, "monotonic", lambda: max(testronde._gehoord.values()) + testronde.STIL + 1):
    assert not testronde.meet()

# ---- 5. opruimen: losse rondes en testrondes zitten elkaar niet in de weg
for i in range(12):
    (controle._root() / f"los-2026010{i}-000000").mkdir()
controle.cleanup()
rest = [p.name for p in controle._root().iterdir() if p.is_dir()]
assert sum(n.startswith("los-") for n in rest) == 10 and s["map"] in rest
for i in range(4):
    with mock.patch.object(controle.time, "strftime", lambda f, i=i: f"2030010{i}-000000"):
        begin(slugs=["a-dorp"])
        testronde.zet(dict(ronde=NU["ronde"], aan=False))
over = sorted(p.name for p in controle._root().glob("testronde-*"))
assert over[-3:] == [f"testronde-2030010{i}-000000" for i in (1, 2, 3)], over
assert len(over) == 4 and "testronde-20300100-000000" not in over, "de ronde uit deel 3 loopt nog, die blijft"
assert testronde.stand()["ronde"]["map"] == over[-1]
with mock.patch.object(builder, "HOST", "LAPTOP"):
    assert testronde.stand()["ronde"] is None, "de laptop ziet zijn eigen rondes, niet die van de pc"
    begin(slugs=["a-dorp"])
    assert testronde.stand()["ronde"]["map"] == NU["ronde"]
assert testronde.stand()["ronde"]["map"] == over[-1]
print("OK testronde")
