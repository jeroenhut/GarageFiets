"""Schaduwcorrectie (app3d.far.tone_shadows) toepassen op een al gebouwde wereld, zonder opnieuw te bouwen.

Normaal hoeft dit niet: de server doet het vanzelf bij het openen van een wereld (app3d/server.py, world_json).
Handmatig, vanuit de Garagefiets-map:  python -m tools.far_tone "Z:\\garagefiets\\worlds\\domaso-livo-2"
"""

import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from app3d.far import retone_world

if __name__ == "__main__":
    if len(sys.argv) < 2:
        sys.exit(__doc__)
    for a in sys.argv[1:]:
        retone_world(a)
