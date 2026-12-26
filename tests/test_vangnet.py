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


if __name__ == "__main__":
    test_wegbreedte_blijft_wegbreedte()
    test_bibliotheek_weg()
    print("vangnet: in orde")
