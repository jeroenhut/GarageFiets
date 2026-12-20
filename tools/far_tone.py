"""Schaduwcorrectie (app3d.far.tone_shadows) toepassen op een al gebouwde wereld, zonder opnieuw te bouwen.

Gebruik:  python -m tools.far_tone "Z:\\garagefiets\\worlds\\domaso-livo-2"   (of meerdere mappen)
Het origineel blijft bewaard als far_X_Y.orig.jpg; nog eens draaien werkt steeds vanaf dat origineel.
"""

import json
import shutil
import sys
from pathlib import Path

import cv2

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from app3d.far import TONE_VERSION, tone_shadows


def apply(world: Path) -> int:
    wj = world / "world.json"
    W = json.loads(wj.read_text("utf-8"))
    names = W.get("far_ortho")
    if not isinstance(names, list) or not names:
        print(f"{world.name}: geen luchtbeeld op de bergen, niets te doen")
        return 0
    for n in names:
        jpg, orig = world / f"{n}.jpg", world / f"{n}.orig.jpg"
        if not orig.exists():
            shutil.copy2(jpg, orig)
        cv2.imwrite(str(jpg), tone_shadows(cv2.imread(str(orig))), [cv2.IMWRITE_JPEG_QUALITY, 85])
    W["far_tone"] = TONE_VERSION
    wj.write_text(json.dumps(W, separators=(",", ":")), "utf-8")
    print(f"{world.name}: {len(names)} luchtbeelden bijgewerkt (toon {TONE_VERSION})")
    return len(names)


if __name__ == "__main__":
    if len(sys.argv) < 2:
        sys.exit(__doc__)
    for a in sys.argv[1:]:
        apply(Path(a))
