"""Bibliotheek met echte materialen (CC0, vrij te gebruiken): ambientCG (PBR-texturen) en Poly Haven (lucht/HDRI).

Eén keer downloaden naar de NAS (bibliotheek/assets), daarna gebruikt door elke wereld en elke computer.
Per materiaal: kleur, reliëf (normal map), ruwheid en waar nodig doorzichtigheid (bladeren).
"""

from __future__ import annotations

import io
import json
import zipfile
from pathlib import Path

import cv2
import httpx
import numpy as np

from app import config

UA = {"User-Agent": "Garagefiets/10 (prive gebruik)"}
# categorie -> (zoekterm bij ambientCG, hoeveelste resultaat, tegelgrootte in meters)
CATALOG = {
    "asphalt": ("Asphalt", 0, 3.0),
    "paving": ("PavingStones", 0, 2.0),
    "cobble": ("PavingStones", 3, 1.5),
    "concrete": ("Concrete", 0, 2.5),
    "grass": ("Grass", 0, 2.5),
    "ground": ("Ground", 0, 3.0),
    "forestfloor": ("Ground", 4, 3.0),
    "rock": ("Rock", 0, 4.0),
    "gravel": ("Gravel", 0, 2.0),
    "plaster": ("Plaster", 0, 2.5),
    "brick": ("Bricks", 0, 1.6),
    "stone": ("Bricks", 6, 2.0),
    "roof_tile": ("RoofingTiles", 0, 2.0),
    "roof_slate": ("RoofingTiles", 3, 2.0),
    "wood": ("WoodSiding", 0, 2.0),
    "planks": ("Planks", 0, 1.5),
    "bark": ("Bark", 0, 1.5),
    "leaves": ("LeafSet", 0, 1.0),
    "metal": ("Metal", 0, 1.0),
}
HDRI = "kloofendal_48d_partly_cloudy_puresky"  # Poly Haven, CC0: zonnige lucht met wolken
MAPS = {"color": ("_Color",), "normal": ("_NormalGL",), "rough": ("_Roughness",), "opacity": ("_Opacity",)}


def assets_dir() -> Path:
    return config.library() / "assets"


def manifest() -> dict:
    p = assets_dir() / "assets.json"
    try:
        return json.loads(p.read_text("utf-8"))
    except (OSError, ValueError):
        return {}


# materialen waarvan de kleur uit de wereld zelf komt (dakkleur uit de luchtfoto, gevelkleur per huis, vangrail):
# de textuur alleen als structuur gebruiken, grijs met een vaste gemiddelde helderheid
NEUTRAL = {"roof_tile": 0.78, "roof_slate": 0.62, "metal": 0.80, "plaster": 0.80}
PROC = 3


def neutralize(path: Path, mean: float):
    img = cv2.imread(str(path), cv2.IMREAD_COLOR)
    if img is None:
        return
    g = cv2.cvtColor(img, cv2.COLOR_BGR2GRAY).astype(np.float32)
    g = np.clip(g * (mean * 255 / max(float(g.mean()), 1.0)), 0, 255).astype(np.uint8)
    cv2.imwrite(str(path), cv2.cvtColor(g, cv2.COLOR_GRAY2BGR), [cv2.IMWRITE_JPEG_QUALITY, 88])


def _postprocess(d: Path, man: dict):
    """Maakt de kleur van gedownloade materialen neutraal, één keer per bestand. De bouwer geeft de tint er zelf bij,
    dus de foto mag geen eigen tint houden."""
    changed = False
    for cat, mean in NEUTRAL.items():
        e = man.get(cat)
        if e and e.get("proc") != PROC and "color" in e.get("files", {}):
            neutralize(d / e["files"]["color"], mean)
            e["proc"] = PROC
            changed = True
    if changed:
        config.write_json(d / "assets.json", man)


def ensure(progress=None, client: httpx.Client | None = None, size: str = "1K-JPG", log=print) -> dict:
    """Download wat nog ontbreekt. Mislukt een materiaal, dan valt de speler daarvoor terug op de getekende versie."""
    d = assets_dir()
    d.mkdir(parents=True, exist_ok=True)
    man = manifest()
    own = client is None
    c = client or httpx.Client(timeout=60, headers=UA, follow_redirects=True)
    todo = [k for k in CATALOG if k not in man]
    try:
        for n, cat in enumerate(todo):
            if progress:
                progress(n, len(todo))
            q, idx, scale = CATALOG[cat]
            try:
                r = c.get(
                    "https://ambientcg.com/api/v2/full_json",
                    params={"q": q, "limit": 12, "include": "downloadData", "sort": "Popular"},
                )
                r.raise_for_status()
                found = [
                    a for a in r.json().get("foundAssets", []) if a.get("assetId", "").lower().startswith(q.lower())
                ]
                if not found:
                    continue
                a = found[min(idx, len(found) - 1)]
                url = None
                for dl in a["downloadFolders"]["default"]["downloadFiletypeCategories"]["zip"]["downloads"]:
                    if dl.get("attribute") == size:
                        url = dl.get("fullDownloadPath") or dl.get("downloadLink")
                if not url:
                    continue
                z = zipfile.ZipFile(io.BytesIO(c.get(url).content))
                out = d / cat
                out.mkdir(exist_ok=True)
                files = {}
                for key, suffixes in MAPS.items():
                    name = next(
                        (
                            n_
                            for n_ in z.namelist()
                            if any(n_.endswith(s + ".jpg") or n_.endswith(s + ".png") for s in suffixes)
                        ),
                        None,
                    )
                    if not name:
                        continue
                    img = cv2.imdecode(np.frombuffer(z.read(name), np.uint8), cv2.IMREAD_UNCHANGED)
                    if img is None:
                        continue
                    if max(img.shape[:2]) > 1024:
                        img = cv2.resize(img, (1024, 1024), interpolation=cv2.INTER_AREA)
                    cv2.imwrite(str(out / f"{key}.jpg"), img, [cv2.IMWRITE_JPEG_QUALITY, 88])
                    files[key] = f"{cat}/{key}.jpg"
                if "color" in files:
                    man[cat] = {"id": a["assetId"], "files": files, "scale": scale, "source": "ambientCG (CC0)"}
                    config.write_json(d / "assets.json", man)
            except Exception as e:
                log("Materiaal overgeslagen:", cat, e)
        _postprocess(d, man)
        if "hdri" not in man:
            try:
                r = c.get(f"https://api.polyhaven.com/files/{HDRI}")
                r.raise_for_status()
                url = r.json()["hdri"]["1k"]["hdr"]["url"]
                (d / "sky.hdr").write_bytes(c.get(url).content)
                man["hdri"] = {"id": HDRI, "files": {"hdr": "sky.hdr"}, "source": "Poly Haven (CC0)"}
                config.write_json(d / "assets.json", man)
            except Exception as e:
                log("Lucht (HDRI) overgeslagen:", e)
    finally:
        if own:
            c.close()
    return man
