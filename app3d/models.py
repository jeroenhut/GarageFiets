"""Echte 3D-modellen (CC0) van Poly Haven: bomen, struiken, rotsen, bankjes, lantaarnpalen, prullenbakken...

Eén keer downloaden naar de NAS (bibliotheek/assets/models), daarna gebruikt door elke wereld en elke computer.
De speler schaalt elk model naar een vaste hoogte per soort en zet ze neer op de plekken die de wereld al
kent (bomen uit OSM en eigen straatbeelden, bankjes uit OSM, ...). Ontbreekt een soort, dan blijft het getekende model.
"""

from __future__ import annotations

import json
import re
from pathlib import Path

import httpx

from app import config
from .assets import UA, assets_dir

API = "https://api.polyhaven.com"
# soort in de wereld -> (zoekwoorden in naam/tags, uitsluiten, max aantal varianten, hoogte in meters bij schaal 1)
WANT = {
    "tree": (
        ["tree"],
        ["stump", "dead", "trunk", "log", "branch", "fallen", "palm", "sapling", "potted", "bonsai"],
        6,
        9.0,
    ),
    "conifer": (["fir", "pine", "spruce", "conifer"], ["cone", "stump", "log", "branch", "sapling", "dead"], 4, 12.0),
    "bush": (["shrub", "bush", "hedge"], ["potted"], 5, 1.6),
    "rock": (["rock", "boulder"], ["wall", "path", "rocky", "cliff"], 6, 1.2),
    "bench": (["bench"], ["work", "table", "picnic"], 3, 0.9),
    "lamp": (["street_lamp", "streetlight", "lamp_post", "lamppost", "street lamp"], [], 3, 5.0),
    "bin": (["trash", "garbage", "bin", "dustbin", "rubbish"], ["bag", "tire", "tyre", "wheel"], 2, 1.0),
    "hydrant": (["hydrant"], [], 1, 0.8),
    "bollard": (["bollard"], [], 1, 0.9),
    "planter": (["planter", "flower_pot", "plant_pot"], ["tire", "tyre", "wheel"], 3, 0.8),
    "fern": (["fern"], ["potted"], 3, 0.9),
    "log": (["log"], ["cabin", "book", "pile", "logo"], 2, 0.6),
    "stump": (["stump"], [], 2, 0.6),
    "barrel": (["barrel"], [], 2, 1.0),
    "crate": (["crate"], [], 2, 0.7),
    "mailbox": (["mailbox", "letterbox", "post_box"], [], 1, 1.2),
}
VERSION = 3  # verhogen als WANT uitbreidt: dan haalt elke pc de nieuwe soorten op


def models_dir() -> Path:
    return assets_dir() / "models"


def manifest() -> dict:
    try:
        return json.loads((models_dir() / "models.json").read_text("utf-8"))
    except (OSError, ValueError):
        return {}


def _match(aid: str, info: dict, words, exclude) -> bool:
    """Hele woorden vergelijken ('street' is geen 'tree')."""
    text = (
        aid
        + " "
        + info.get("name", "")
        + " "
        + " ".join(info.get("tags", []))
        + " "
        + " ".join(info.get("categories", []))
    ).lower()
    toks = set(re.split(r"[^a-z]+", text))
    name_toks = set(re.split(r"[^a-z]+", (aid + " " + info.get("name", "")).lower()))

    def has(w, ts, raw):
        return (w.replace(" ", "_") in raw.replace(" ", "_")) if ("_" in w or " " in w) else (w in ts or w + "s" in ts)

    return any(has(w, toks, text) for w in words) and not any(has(x, name_toks, aid.lower()) for x in exclude)


def pick(catalog: dict) -> dict[str, list[str]]:
    """Kies per soort de populairste passende modellen."""
    out = {}
    for kind, (words, exclude, n, _h) in WANT.items():
        hits = [
            (info.get("download_count", 0), aid) for aid, info in catalog.items() if _match(aid, info, words, exclude)
        ]
        out[kind] = [aid for _, aid in sorted(hits, reverse=True)[:n]]
    return out


def ensure(progress=None, client: httpx.Client | None = None, res: str = "1k", log=print) -> dict:
    """Download wat nog ontbreekt. Mislukt een model, dan blijft voor die soort het getekende model."""
    d = models_dir()
    d.mkdir(parents=True, exist_ok=True)
    man = manifest()
    if man.get("_done") == VERSION:
        return man
    own = client is None
    c = client or httpx.Client(timeout=90, headers=UA, follow_redirects=True)
    try:
        catalog = c.get(f"{API}/assets", params={"t": "models"}).json()
        chosen = pick(catalog)
        for kind in list(man):  # wat niet meer gekozen wordt (bv. een autoband als 'prullenbak') eruit
            if isinstance(man[kind], list):
                man[kind] = [v for v in man[kind] if v["id"] in chosen.get(kind, [])]
        todo = [(k, aid) for k, ids in chosen.items() for aid in ids]
        for n, (kind, aid) in enumerate(todo):
            if progress:
                progress(n, len(todo))
            if any(v["id"] == aid for v in man.get(kind, [])):
                continue
            try:
                g = c.get(f"{API}/files/{aid}").json()["gltf"]
                g = g.get(res) or g[sorted(g)[0]]
                main = g["gltf"]
                folder = d / aid
                folder.mkdir(exist_ok=True)
                name = Path(main["url"].split("?")[0]).name
                (folder / name).write_bytes(c.get(main["url"]).content)
                for rel, inc in (main.get("include") or {}).items():
                    p = folder / rel
                    if ".." in Path(rel).parts:
                        continue
                    p.parent.mkdir(parents=True, exist_ok=True)
                    if not p.exists():
                        p.write_bytes(c.get(inc["url"]).content)
                man.setdefault(kind, []).append(
                    {"id": aid, "gltf": f"{aid}/{name}", "height": WANT[kind][3], "source": "Poly Haven (CC0)"}
                )
                config.write_json(d / "models.json", man)
            except Exception as e:
                log("3D-model overgeslagen:", aid, e)
        man["_done"] = VERSION
        config.write_json(d / "models.json", man)
    except Exception as e:
        log("3D-modellen ophalen lukte niet (getekende modellen blijven):", e)
    finally:
        if own:
            c.close()
    return man
