"""Staat er uitleg bij de code? Elk bestand begint met wat het doet, en elke grotere functie of klasse in app/ en app3d/ heeft een
uitleg (docstring). Zo blijft de code te volgen voor de volgende persoon of het volgende AI-model. Zie CONTRIBUTING.md.
Draaien: python -m tests.test_uitleg"""

import ast
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
GROOT = 25  # regels; een kortere functie mag voor zich spreken
# __init__ niet: de uitleg hoort bij de klasse. main ook niet: die staat boven in het bestand.
VRIJ = {"__init__", "main"}


def functies(boom, pad=""):
    """Functies en klassen, met hun methoden, maar zonder functies binnen een functie."""
    for x in boom.body:
        if isinstance(x, (ast.FunctionDef, ast.AsyncFunctionDef, ast.ClassDef)):
            yield pad + x.name, x
        if isinstance(x, ast.ClassDef):
            yield from functies(x, pad + x.name + ".")


def test_python():
    mist = []
    for p in [*ROOT.glob("app/*.py"), *ROOT.glob("app3d/*.py")]:
        boom = ast.parse(p.read_text("utf-8"))
        if p.name != "__init__.py" and not ast.get_docstring(boom):
            mist.append(f"{p.name}: geen uitleg bovenaan")
        for naam, x in functies(boom):
            if x.name not in VRIJ and x.end_lineno - x.lineno >= GROOT and not ast.get_docstring(x):
                mist.append(f"{p.name}: {naam}")
    assert not mist, "Zet er kort bij wat het doet en waarom: " + ", ".join(mist)


def test_javascript():
    mist = [
        p.name
        for p in [*ROOT.glob("web3d/*.js"), *ROOT.glob("web3d/bouwdoos/*.js")]
        if not p.read_text("utf-8").lstrip().startswith(("//", "/*"))
    ]
    assert not mist, "Begin met een regel commentaar over wat het bestand doet: " + ", ".join(mist)


def test_beelden():
    """Elk beeld in de documentatie bestaat, heeft een beschrijving en is niet te zwaar."""
    import re

    for doc in [ROOT / "README.md", ROOT / "README.nl.md", *ROOT.glob("docs/*.md")]:
        for tekst, pad in re.findall(r"!\[([^\]]*)\]\(([^)]+)\)", doc.read_text("utf-8")):
            if "://" in pad:
                continue
            f = doc.parent / pad
            assert f.is_file(), f"{doc.name}: {pad} bestaat niet"
            assert len(tekst) > 10, f"{doc.name}: zet een beschrijving bij {pad}"
            assert f.stat().st_size < 400_000, f"{pad} is te groot"


if __name__ == "__main__":
    test_python()
    test_javascript()
    test_beelden()
    print("uitleg bij de code: in orde")
