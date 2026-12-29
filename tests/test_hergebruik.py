"""Slimmer opnieuw bouwen (15.21): alleen wat nodig is, en met precies dezelfde uitkomst als alles opnieuw. Zonder internet.
Draaien: python -m tests.test_hergebruik"""

import hashlib
import json
import os
import re
import sys
import tempfile
from pathlib import Path
from unittest import mock

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
import numpy as np

from app3d import hergebruik, ortho, pandtekenen, pipeline, wijzigingen
from app3d.wijzigingen import Wijziging, alleen_gebied, met


def test_wat_is_verouderd():
    lijst = (
        Wijziging("15.14", "huizen"),
        Wijziging("15.16", "rondes", alleen_gebied),
        Wijziging("16.0", "kasseien", met("setts")),
        Wijziging("16.1", "bruggen", met("bruggen")),
    )
    nodig = lambda slug, app, **stats: wijzigingen.nodig(slug, dict(app=app, stats=stats))
    is_gebied = mock.patch.object(wijzigingen.gebied, "is_gebied", lambda slug: slug.startswith("gebied-"))
    with mock.patch.object(wijzigingen, "WIJZIGINGEN", lijst), is_gebied:
        assert nodig("gebied-een", "15.13") == ["huizen", "rondes", "kasseien", "bruggen"], (
            "oud: we weten niets, dus alles"
        )
        assert nodig("mijn-route", "15.15.2") == ["kasseien", "bruggen"], "een gewone route heeft geen wegennet"
        kaal, vol = dict(setts=0, roads=9), dict(setts=4, roads=9)
        assert nodig("a", "15.21", kenmerken=kaal, check=dict(bruggen=0)) == []
        assert nodig("a", "15.21", kenmerken=vol, check=dict(bruggen=0)) == ["kasseien"]
        assert nodig("a", "15.21", kenmerken=kaal, check=dict(bruggen=2)) == ["bruggen"]
        assert nodig("a", "16.1", kenmerken=vol, check=dict(bruggen=2)) == []
        assert nodig("a", None) == ["huizen", "kasseien", "bruggen"], "geen versie bekend"
    assert wijzigingen.getal("15.9.1") < wijzigingen.getal("15.20"), "geen vergelijking van letters"


def test_lijst_klopt_met_het_logboek():
    """Zegt CHANGELOG.md dat een versie om opnieuw bouwen vraagt, dan staat die ook in de lijst, en andersom."""
    log = (ROOT / "CHANGELOG.md").read_text("utf-8")
    blokken = {b.split("]")[0]: b for b in re.split(r"\n## \[", log)[1:]}
    in_lijst = {w.versie for w in wijzigingen.WIJZIGINGEN}
    assert in_lijst <= set(blokken), "onbekende versie"
    for versie, blok in blokken.items():
        if wijzigingen.getal(versie) < (15, 21):  # toen bestond de lijst nog niet
            continue
        antwoord = blok.split("### Opnieuw bouwen nodig?")[1].strip().split()[0].strip(".,:").lower()
        assert antwoord in ("ja", "nee"), (versie, "begin met Ja of Nee")
        assert (antwoord == "ja") == (versie in in_lijst), (versie, antwoord)


def test_foto_versie():
    """Verandert de code voor luchtfoto's, dan moet iemand beslissen of oude foto's nog kloppen."""
    tekst = (ROOT / "app3d" / "ortho.py").read_text("utf-8")
    code = hashlib.sha1(re.sub(r"#.*|\s", "", tekst).encode()).hexdigest()[:12]  # opmaak en opmerkingen tellen niet mee
    assert (ortho.FOTO, code) == GOED, (
        f"ortho.py is veranderd ({code}). Ziet dezelfde plek er nu anders uit? Verhoog dan ortho.FOTO. "
        "Zet daarna de nieuwe code in GOED onderaan deze test."
    )


def _jpg(n):
    return b"\xff\xd8" + bytes([n]) * 50 + b"\xff\xd9"


def test_fotos():
    plek = dict(foto=1, lat=52.123456789, lon=6.1, tegel=500)
    with tempfile.TemporaryDirectory() as t:
        w = Path(t)
        (w / "tiles").mkdir()
        f = hergebruik.Fotos(None, plek)
        for i, (bron, zuiver) in enumerate([("pdok", True), ("pdok", False), ("esri", True), ("pdok", True)]):
            (w / "tiles" / f"{i}_0_ortho.jpg").write_bytes(_jpg(i))
            f.onthoud(f"{i}_0", bron, zuiver)
        f.bewaar(w)
        (w / "tiles" / "3_0_ortho.jpg").write_bytes(_jpg(3)[:20])
        f = hergebruik.Fotos(w, plek)
        assert f.haal("0_0", "pdok") == _jpg(0)
        assert f.haal("1_0", "pdok") is None, "was aangevuld uit een andere bron: nog eens proberen"
        assert f.haal("2_0", "pdok") is None, "er is nu een betere bron"
        assert f.haal("3_0", "pdok") is None, "half bestand"
        assert f.haal("9_9", "pdok") is None and f.haal("0_0", "") is None and f.over == 1
        for anders in (dict(foto=2), dict(lat=52.12345), dict(tegel=250)):
            assert hergebruik.Fotos(w, plek | anders).haal("0_0", "pdok") is None, anders
        (w / hergebruik.FOTOS).write_text("[kapot")
        assert hergebruik.Fotos(w, plek).haal("0_0", "pdok") is None


def _dorp():
    from app.route import route_from_coords
    from europa import marktdorp as md

    els, xy, ll = md.elementen()
    dem = md.Vlak()
    punten = [ll(xy(s, 0)) for s in np.arange(0, 361, 5)]
    rt = route_from_coords([[p["lon"], p["lat"], float(dem.sample(p["lat"], p["lon"]))] for p in punten], "proef")
    return rt, els, dem


class Foto(ortho.Ortho):
    """Een foto met wat ruis, zonder internet."""

    keer = 0

    def __init__(self):
        super().__init__(None, fetch=self.nep)

    def nep(self, src, z, x, y):
        type(self).keer += 1
        rng = np.random.default_rng([z, x, y])
        return np.clip(rng.normal(120, 25, (32, 32, 3)), 5, 240).astype(np.uint8).repeat(8, 0).repeat(8, 1)


def _inhoud(map_):
    """Alles in een wereld, zonder de dingen die van de klok afhangen."""
    uit = {str(p.relative_to(map_)): p.read_bytes() for p in map_.rglob("*") if p.is_file()}
    w = json.loads(uit.pop("world.json"))
    w["built"] = None
    for q in (w["europa"], w["stats"]["europa"]):
        q["revision"] = None
    return uit, w


def test_zelfde_wereld():
    """Met meer processen, en met de foto's van de vorige keer, komt er precies dezelfde wereld uit."""
    from app3d import landcover
    from app3d.world import build_world

    rt, els, dem = _dorp()
    with tempfile.TemporaryDirectory() as t, mock.patch.object(landcover, "sample", return_value=None):
        a, b, c = (Path(t, n) for n in "abc")
        k = dict(dem=dem, elements=els, side_samples=[], far_dem=None, use_library=False)
        with mock.patch.dict(os.environ, GF_PLOEG="1"):
            stats = build_world(rt, a, ortho=Foto(), **k)
            eerste = Foto.keer
            build_world(rt, b, ortho=Foto(), vorige=a, **k)
            assert eerste > 0 and Foto.keer == eerste, "alle foto's hadden overgenomen moeten worden"
        with mock.patch.dict(os.environ, GF_PLOEG="2"), mock.patch.object(pandtekenen, "PER_TAAK", 3):
            build_world(rt, c, ortho=Foto(), vorige=b, **k)
        assert stats["buildings"] > 20 and stats["ortho_tiles"] > 0 and stats["kenmerken"]["roads"] > 0
        goed = _inhoud(a)
        for anders in (b, c):
            nu = _inhoud(anders)
            assert nu[0].keys() == goed[0].keys()
            assert [n for n in goed[0] if goed[0][n] != nu[0][n]] == [] and nu[1] == goed[1], anders.name


def test_klaarzetten():
    """Wat gelijk bleef, gaat niet nog eens naar de bibliotheek. Wat veranderde wel, en wat weg is, is weg."""

    def wereld(map_, **tegels):
        (map_ / "tiles").mkdir(parents=True)
        for n, v in tegels.items():
            (map_ / "tiles" / f"{n}.glb").write_text(v)
        (map_ / "world.json").write_text(json.dumps(tegels))
        return map_

    lees = lambda w: {p.stem: p.read_text() for p in (w / "tiles").iterdir()}
    nummer = lambda w, n: (w / "tiles" / f"{n}.glb").stat().st_ino
    with tempfile.TemporaryDirectory() as t:
        t = Path(t)
        w = t / "w"
        w.mkdir()
        pipeline.neerzetten(wereld(t / "1", a="aaa", b="bbb", c="ccc"), w)
        was = nummer(w, "a"), nummer(w, "b")
        kopie = mock.Mock(side_effect=pipeline.shutil.copyfile)
        with mock.patch.object(pipeline.shutil, "copyfile", kopie):
            pipeline.neerzetten(wereld(t / "2", a="aaa", b="BBB", d="ddd"), w)
        assert lees(w) == dict(a="aaa", b="BBB", d="ddd") and not list(w.glob(".*"))
        assert nummer(w, "a") == was[0] and nummer(w, "b") != was[1]
        assert sorted(Path(q.args[1]).name for q in kopie.call_args_list) == [
            "b.glb",
            "d.glb",
            "vingers.json",
            "world.json",
        ]
        # iemand heeft het bestand in de bibliotheek veranderd of weggehaald: dan gewoon kopiëren
        (w / "tiles" / "a.glb").write_text("stuk")
        (w / "tiles" / "d.glb").unlink()
        pipeline.neerzetten(wereld(t / "3", a="aaa", b="BBB", d="ddd"), w)
        assert lees(w) == dict(a="aaa", b="BBB", d="ddd")
        # een schijf die geen koppelingen kent
        with mock.patch.object(hergebruik.os, "link", side_effect=OSError("kan niet")) as link:
            pipeline.neerzetten(wereld(t / "4", a="aaa", b="BBB", d="nieuw"), w)
        assert lees(w) == dict(a="aaa", b="BBB", d="nieuw") and link.call_count <= 8, (
            "niet elk bestand opnieuw proberen"
        )
        # de oude map blijft bezet: dan bestand voor bestand eroverheen, ook als dat al hetzelfde bestand is
        echt = Path.rename

        def bezet(zelf, doel):
            if zelf.name == "tiles":
                raise OSError("in gebruik")
            return echt(zelf, doel)

        with mock.patch.object(Path, "rename", bezet):
            pipeline.neerzetten(wereld(t / "5", a="aaa", b="anders", d="nieuw"), w)
        assert lees(w) == dict(a="aaa", b="anders", d="nieuw") and not list(w.glob(".*"))


GOED = (1, "0adca4e8e0eb")

if __name__ == "__main__":
    for naam, f in list(globals().items()):
        if naam.startswith("test_") and callable(f):
            f()
            print("OK", naam)
    print("hergebruik: in orde")
