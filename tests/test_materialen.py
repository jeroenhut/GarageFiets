"""Elk materiaal in gpu.js met eigen onderdelen (een `...Node`) heeft een eigen naam voor three.js (`eigenShader`).

Zonder naam deelt three.js de shader met materialen die er van buiten hetzelfde uitzien, en krijgt alles dezelfde foto. Dat
zie je niet aan de code en pas laat aan het beeld: tot en met 15.16 stonden er daardoor beige bomen in de verte."""

import re
import sys
from pathlib import Path

root = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(root))
tekst = (root / "web3d" / "gpu.js").read_text("utf-8")
delen = re.split(r"\n(?=export (?:async )?function |const \w+ = \(?[\w, ]*\)? => \{|const \w+ = \w+ => \{)", tekst)
gezien = 0
for deel in delen:
    if not re.search(r"^\s*(?:if \(.*\) )?m\.\w+Node = ", deel, re.M) or "NodeMaterial(" in deel:
        continue  # een NodeMaterial geeft three.js zelf al een eigen naam
    naam = re.search(r"(?:function|const) (\w+)", deel)[1]
    if naam in ("leaves", "ruit"):
        continue  # hulp van crown/foliage/wind en van surface, die de naam geven
    assert "eigenShader(m, " in deel, f"{naam}() in gpu.js zet een eigen onderdeel, maar geeft geen eigen naam"
    gezien += 1
assert gezien >= 12, gezien
print("OK materialen", gezien)
