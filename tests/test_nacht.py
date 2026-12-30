"""Alles in één keer bouwen (app3d/nacht.py): de juiste volgorde, één tegelijk, stoppen, verdergaan, 's nachts, en fouten."""

import sys
import tempfile
import time
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from app import config
from tests import nepgebied as N

tmp = Path(tempfile.mkdtemp())
config.LOCAL_FILE = tmp / "local.json"
config.save({"library_dir": str(tmp / "lib"), "image_cache": str(tmp / "cache"), "render_here": True}, None)

from app import server as gf
from app3d import gebied, nacht, pipeline, rondes, trainen

# een kleine wereld van werk: twee gebieden, één losse ronde en één eigen route
ruim = N.GEBIED | dict(straal=7.5, km=40)
gebied.GEBIEDEN[:] = [ruim | dict(id="een", naam="Een"), ruim | dict(id="twee", naam="Twee")]
rondes.RONDES[:] = [next(r for r in rondes.RONDES if r["id"] == "hoei")]
klaargezet = []
rondes.klaarzetten = lambda rid, **k: klaargezet.append(rid)
d = config.library() / "routes" / "mijn-rondje"
d.mkdir(parents=True)
(d / "route.gpx").write_text("<gpx/>")
config.write_json(d / "meta.json", dict(name="Mijn rondje", length=30000))
nacht.vrij = lambda: 1e12


def af(slug, **kw):
    w = pipeline.worlds_dir() / slug
    w.mkdir(parents=True, exist_ok=True)
    (w / "world.json").write_text("{}")
    pipeline.set_status(slug, state="done", heel=True, app="15.16", **kw)


assert nacht.volgende() is None, "uit is uit"
q = nacht.zet(dict(aan=True, wijze="door"))
assert (q["totaal"], q["klaar"], q["aan"]) == (4, 0, True) and q["uren"]["door"] > 0.5, q

# ---- 1. één voor één, eigen routes eerst; tijdens een rit begint er niets
assert nacht.volgende(rijdt=True) is None
assert nacht.volgende() == "mijn-rondje" and nacht.volgende() is None, "er staat al iets in de wachtrij"
af("mijn-rondje")
assert nacht.volgende() == "gebied-een" and (config.library() / "routes" / "gebied-een" / "gebied.json").is_file()
assert [q["naam"] for q in nacht.stand()["nu"]] == ["Een"]
# kan de pc er twee tegelijk, dan komt de volgende er meteen bij, en de derde wacht
assert nacht.volgende(plekken=2) == "gebied-twee" and nacht.volgende(plekken=2) is None
assert [q["naam"] for q in nacht.stand()["nu"]] == ["Een", "Twee"]

# ---- 2. mislukt: later nog één keer, daarna overslaan en noemen
pipeline.set_status("gebied-een", state="error", error="kaart onbereikbaar")
af("gebied-twee")
assert nacht.volgende() == "ronde-hoei" and klaargezet == ["hoei"]
af("ronde-hoei")
assert nacht.volgende(plekken=2) == "gebied-een", "de mislukte krijgt nog een kans"
assert nacht.volgende(plekken=2) is None and nacht.lees()["aan"], "de laatste is nog onderweg: nog niet klaar"
pipeline.set_status("gebied-een", state="error", error="nog steeds")
assert nacht.volgende() is None
q = nacht.stand()
assert not q["aan"] and q["mislukt"] == ["Een"] and "Een" in q["melding"] and q["klaar"] == 3, q

# ---- 3. alleen 's nachts, en een gebied van een oudere versie komt opnieuw aan de beurt
af("gebied-een")
pipeline.set_status("gebied-twee", app="15.15")
dag, laat, vroeg = (time.mktime((2026, 12, 27, u, 30, 0, 0, 0, -1)) for u in (14, 23, 5))
assert not nacht.nacht_nu(dag) and nacht.nacht_nu(laat) and nacht.nacht_nu(vroeg)
nacht.zet(dict(aan=True, wijze="nacht"))
assert nacht.volgende(nu=dag) is None and nacht.lees()["aan"], "overdag wacht hij"
q = nacht.stand()
assert (q["klaar"], q["bijwerken"], q["waarom"]) == (3, 1, ["echte rondes in plaats van heen en weer"]), q
assert nacht.volgende(nu=laat) == "gebied-twee", "die is van voor 15.16"
af("gebied-twee")
assert nacht.volgende(nu=vroeg) is None and nacht.stand()["melding"] == "Alles staat klaar."

# ook een eigen route of losse ronde komt opnieuw aan de beurt, maar alleen als een nieuwere versie daar iets aan verandert
pipeline.set_status("mijn-rondje", app="15.15", stats=dict(tijden=dict(totaal=60)))
assert not [q for q in nacht.werk() if q["oud"]], "15.16 ging alleen over gebieden"
pipeline.set_status("mijn-rondje", app="15.13.2")
q = [q for q in nacht.werk() if q["oud"]]
assert [(w["naam"], w["duur"]) for w in q] == [("Mijn rondje", 60)] and nacht.resterend(q, "door") == 60, q
af("mijn-rondje")

# een wegennet van oude makelij telt ook als oud, al is de wereld met deze versie gebouwd
from types import SimpleNamespace

echt = trainen.net_van
trainen.net_van = lambda slug: SimpleNamespace(data=dict(bron="AHN", bouwlengte=40000, info=dict(regels=5)), klimmen=[])
nacht.zet(dict(aan=True, wijze="door"))
assert {q["naam"] for q in nacht.werk() if q["stand"] == "open"} == {"Een", "Twee"}
trainen.net_van = echt

# ---- 4. schijf vol, en stoppen
pipeline.set_status("gebied-twee", app="15.15")
nacht.zet(dict(aan=True, wijze="door"))
nacht.vrij = lambda: 1e9
assert nacht.volgende() is None and "ruimte" in nacht.stand()["melding"] and not nacht.stand()["aan"]
nacht.vrij = lambda: 1e12
nacht.zet(dict(aan=True))
nacht.zet(dict(aan=False))
assert nacht.volgende() is None

# een bouw die steeds onderbroken wordt (pc uit) is niet klaar, en dat staat er dan ook
nacht.zet(dict(aan=True, wijze="door"))
for _ in range(2 * nacht.POGINGEN):
    assert nacht.volgende() == "gebied-twee"
    pipeline.set_status("gebied-twee", state="building")
    pipeline._LAST_STATUS["gebied-twee"]["updated"] = 0
    config.write_json(pipeline.worlds_dir() / "gebied-twee" / "status.json", pipeline._LAST_STATUS["gebied-twee"])
q = [nacht.volgende(), nacht.stand()][1]
assert not q["aan"] and "onderbroken: Twee" in q["melding"] and "Alles staat klaar" not in q["melding"], q

# ---- 5. alleen de kaarten
inrij = []
trainen.in_rij = lambda g: inrij.append(g["id"])
nacht.zet(dict(aan=True, wijze="kaart"))
assert nacht.volgende() == "gebied-een" and inrij == ["een"] and nacht.stand()["totaal"] == 2

# ---- 6. een overzicht kijkt elk bestand op de NAS één keer aan, het volgende overzicht kijkt opnieuw (15.18)
gelezen = []
echt_lezen, pipeline._status = (
    pipeline._status,
    lambda slug: gelezen.append(slug) or {"state": "done", "pct": len(gelezen)},
)
with pipeline.overzicht():
    a = pipeline.status("x")
    a["pct"] = 99  # wie de stand aanpast, past niet die van een ander aan
    assert pipeline.status("x")["pct"] == 1 and gelezen == ["x"]
with pipeline.overzicht():
    assert pipeline.status("x")["pct"] == 2
assert pipeline.status("x")["pct"] == 3 and pipeline.status("x")["pct"] == 4, "buiten een overzicht altijd vers"
pipeline._status = echt_lezen
assert gf.list_routes(), "de bibliotheek is nog heel"
print("OK alles in één keer")
