"""Alle tests in één keer, zonder internet: python -m tests.run_all  (vanuit de programmamap).

Elke test draait als eigen proces, zodat een test die instellingen of netwerk nabootst de andere niet raakt.
Met --snel worden de langzame bouwtests (hele wereld) overgeslagen.
"""

import os
import subprocess
import sys
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
PY = [  # (module, langzaam?)
    ("tests.test_core", False),
    ("tests.test_generator", False),
    ("tests.test_workout", False),
    ("tests.test_trainer", False),
    ("tests.test_reserve", False),
    ("tests.test_wind", False),
    ("tests.test_system", False),
    ("tests.test_controle", False),
    ("tests.test_logboek", False),
    ("tests.test_ritdelen", False),
    ("tests.test_erg", False),
    ("tests.test_zijwegen", False),
    ("tests.test_functies", False),
    ("tests.test_omgeving", False),
    ("tests.test_bergen", False),
    ("tests.test_verteland", False),
    ("tests.test_vangnet", False),
    ("tests.test_snelbouw", False),
    ("tests.test_hergebruik", False),
    ("tests.test_poort", False),
    ("tests.test_testronde", False),
    ("tests.test_testronde_fouten", False),
    ("tests.test_lussen", False),
    ("tests.test_uitleg", False),
    ("tests.test_gebouwen", False),
    ("tests.test_bouwboek", False),
    ("tests.test_bouwdoos", False),
    ("tests.test_streken", False),
    ("tests.test_streekboek", False),
    ("tests.test_pandvorm", False),
    ("tests.test_overpass", False),
    ("tests.test_elevation", False),
    ("tests.test_builder", False),
    ("tests.test_dorp", False),
    ("tests.test_karakter", False),
    ("tests.test_server", False),
    ("tests.test_opname", False),
    ("tests.test_start", False),
    ("tests.test_verre_ramen", False),
    ("tests.test_training", False),
    ("tests.test_rondes", False),
    ("tests.test_rijrichting", False),
    ("tests.test_nacht", False),
    ("tests.test_world", True),
    ("tests.test_pipeline", True),
    ("tests.check_bronnen", True),
    ("tests.check_europa", True),
    ("tests.check_cube", False),
    ("tests.check_pose", False),
    ("tests.check_nature", False),
]
NODE = [
    "tests/biome.mjs",
    "tests/karakter.mjs",
    "tests/osmkaart.mjs",
    "tests/daylight.mjs",
    "tests/verkeer.mjs",
    "tests/raster.mjs",
    "tests/bouwdoos.mjs",
    "tests/regelaar.mjs",
    "tests/profiel.mjs",
    "tests/laptopbeeld.mjs",
    "tests/toetsen.mjs",
    "tests/kijken.mjs",
    "tests/verteland.mjs",
    "tests/klim.mjs",
    "tests/zuinig.mjs",
    "tests/vlaggen.mjs",
    "tests/rijlijn.mjs",
    "tests/vlucht.mjs",
    "tests/testronde.mjs",
]


def main() -> int:
    quick = "--snel" in sys.argv
    failed = []
    for mod, slow in PY:
        if quick and slow:
            continue
        t0 = time.time()
        # zonder hulpprocessen: veel tests zijn losse scripts, en die zou elk hulpproces opnieuw uitvoeren (test_snelbouw zet ze zelf aan)
        r = subprocess.run(
            [sys.executable, "-m", mod],
            cwd=ROOT,
            capture_output=True,
            text=True,
            env={**os.environ, "GF_PLOEG": "1"},
        )
        ok = r.returncode == 0
        print(f"{'OK ' if ok else 'FOUT'} {mod:28s} {time.time() - t0:5.1f}s")
        if not ok:
            failed.append(mod)
            print((r.stdout + r.stderr)[-2000:])
    for f in NODE:
        r = subprocess.run(["node", f], cwd=ROOT, capture_output=True, text=True)
        print(f"{'OK ' if r.returncode == 0 else 'FOUT'} {f}")
        if r.returncode:
            failed.append(f)
            print((r.stdout + r.stderr)[-2000:])
    print("\nAlles in orde." if not failed else f"\n{len(failed)} mislukt: {', '.join(failed)}")
    return 1 if failed else 0


if __name__ == "__main__":
    sys.exit(main())
