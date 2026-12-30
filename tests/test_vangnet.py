"""Fouten uit het logboek van 26 december 2026 die niet terug mogen komen, zonder internet."""


def test_wegbreedte_blijft_wegbreedte():
    """In build_world is `half` de halve wegbreedte per plek. Tot 15.10.1 zette een huis met een geschat dak er één getal in:
    dan mislukte de bouw, of stonden bomen op de verkeerde afstand van de weg."""
    import ast
    from pathlib import Path

    boom = ast.parse((Path(__file__).parent.parent / "app3d" / "world.py").read_text("utf-8"))
    f = next(n for n in ast.walk(boom) if isinstance(n, ast.FunctionDef) and n.name == "_build_world")
    keer = [
        n.lineno for n in ast.walk(f) if isinstance(n, ast.Name) and n.id == "half" and isinstance(n.ctx, ast.Store)
    ]
    assert len(keer) == 1, keer


def test_bibliotheek_weg():
    """NAS uit: een leesbare melding in plaats van een foutcode."""
    import tempfile
    from pathlib import Path
    from unittest import mock

    from fastapi.testclient import TestClient

    from app import config
    from app3d.server import app

    with tempfile.TemporaryDirectory() as m:
        (Path(m) / "bestand").write_text("x")
        weg = {**config.local(), "library_dir": str(Path(m) / "bestand" / "map")}
        with mock.patch.object(config, "local", lambda: weg):
            c = TestClient(app, raise_server_exceptions=False)
            for pad in ("/api3d/worlds", "/gf/api/config"):
                r = c.get(pad)
                assert r.status_code == 503 and "niet bereikbaar" in r.json()["detail"], (
                    pad,
                    r.status_code,
                    r.text[:200],
                )


def test_route_verdwijnt():
    """De lijst met routes werkt ook als er net een route weggehaald wordt. Dat gebeurt bij het starten, als de rondes door een
    vernieuwd gebied opnieuw gemaakt worden (30 december 2026: het beginscherm bleef leeg)."""
    import tempfile
    from pathlib import Path
    from unittest import mock

    from app import config, server

    with tempfile.TemporaryDirectory() as m:
        d = Path(m)
        for n in ("een", "twee", "weg"):
            (d / n).mkdir()
            (d / n / "route.gpx").write_text("x")
        echt = Path.stat

        def stat(p, **k):
            if p.name == "weg":
                raise FileNotFoundError(2, "net weggehaald")
            return echt(p, **k)

        with (
            mock.patch.object(server, "routes_dir", lambda: d),
            mock.patch.object(server, "read_meta", lambda slug: dict(name=slug)),
            mock.patch.object(config, "library", lambda: d),
            mock.patch.object(Path, "stat", stat),
        ):
            assert {q["slug"] for q in server.list_routes()} == {"een", "twee"}


def test_naam_nieuw_is_van_het_scherm():
    """web3d/rondes.js zet `nieuw` bij een ronde die nog gemaakt moet worden; web3d/menu.js leest daarop zijn `ronde`. Stuurt de
    server ook iets met die naam, dan ziet het beginscherm elke route als zo'n ronde en blijft het leeg (15.21 tot 15.22.2)."""
    import tempfile
    from unittest import mock

    from fastapi.testclient import TestClient

    from app import config
    from app import server as gf
    from app3d import pipeline
    from app3d.server import app

    with tempfile.TemporaryDirectory() as m:
        weg = {**config.local(), "library_dir": m}
        with mock.patch.object(config, "local", lambda: weg):
            d = gf.routes_dir() / "dorp"
            d.mkdir(parents=True)
            (d / "route.gpx").write_text("x")
            w = pipeline.worlds_dir() / "dorp"
            w.mkdir(parents=True)
            (w / "world.json").write_text("{}")
            pipeline.set_status("dorp", state="done", app="15.1")
            r = next(q for q in TestClient(app).get("/api3d/worlds").json() if q["slug"] == "dorp")
    assert "nieuw" not in r and r["verouderd"], r


if __name__ == "__main__":
    test_naam_nieuw_is_van_het_scherm()
    test_route_verdwijnt()
    test_wegbreedte_blijft_wegbreedte()
    test_bibliotheek_weg()
    print("vangnet: in orde")
