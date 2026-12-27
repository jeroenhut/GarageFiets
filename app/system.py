"""Onderhoud: beeldcache opruimen, updates uit de bibliotheekmap, automatisch starten (Windows)."""

from __future__ import annotations

import os
import platform
import shutil
import subprocess
import zipfile
from pathlib import Path

from . import config

ROOT = config.ROOT


def version() -> str:
    try:
        return (ROOT / "VERSION").read_text().strip()
    except FileNotFoundError:
        return "0"


def _vkey(v: str):
    return tuple(int(x) if x.isdigit() else 0 for x in v.split("."))


# ------------------------------------------------------------------ cache


def dir_size(p: Path) -> int:
    return sum(f.stat().st_size for f in p.rglob("*") if f.is_file()) if p.exists() else 0


def trim_cache(max_gb: float | None = None) -> dict:
    """Oudste tegels (hoogtemodel, luchtfoto's) uit de cache tot die onder de grens zit."""
    max_b = (max_gb if max_gb is not None else float(config.local().get("cache_max_gb", 15))) * 1e9
    cache = config.image_cache()
    removed = freed = 0
    if cache.exists():
        files = sorted((f for f in cache.iterdir() if f.is_file()), key=lambda f: f.stat().st_mtime)
        total = sum(f.stat().st_size for f in files)
        for f in files:
            if total <= max_b:
                break
            sz = f.stat().st_size
            f.unlink(missing_ok=True)
            total -= sz
            freed += sz
            removed += 1
    return {"removed_files": removed, "freed_gb": round(freed / 1e9, 2), "cache_gb": round(dir_size(cache) / 1e9, 2)}


# ------------------------------------------------------------------ updates via de NAS


def find_update() -> dict | None:
    """Zoekt in <bibliotheek>/updates naar een nieuwere Garagefiets-zip."""
    d = config.library() / "updates"
    best = None
    if d.exists():
        for z in d.glob("*.zip"):
            try:
                with zipfile.ZipFile(z) as zf:
                    name = next((n for n in zf.namelist() if n.endswith("VERSION") and n.count("/") <= 1), None)
                    if not name:
                        continue
                    v = zf.read(name).decode().strip()
            except (zipfile.BadZipFile, OSError):
                continue
            if _vkey(v) > _vkey(version()) and (best is None or _vkey(v) > _vkey(best["version"])):
                best = {"version": v, "file": str(z)}
    return best


def apply_update(zip_path: str) -> str:
    """Pakt de update uit over de app (data/ en .venv/ blijven staan)."""
    with zipfile.ZipFile(zip_path) as zf:
        names = zf.namelist()
        prefix = names[0].split("/")[0] + "/" if all(n.startswith(names[0].split("/")[0] + "/") for n in names) else ""
        for n in names:
            rel = n[len(prefix) :]
            if not rel or rel.startswith(("data/", ".venv/")) or rel.endswith("/"):
                continue
            dest = ROOT / rel
            dest.parent.mkdir(parents=True, exist_ok=True)
            with zf.open(n) as src, open(dest, "wb") as out:
                shutil.copyfileobj(src, out)
    return version()


def restart_later(delay: float = 1.5):
    """Server stoppen met code 3: start.bat start hem dan opnieuw (en installeert nieuwe pakketten)."""
    import threading

    threading.Timer(delay, lambda: os._exit(3)).start()


# ------------------------------------------------------------------ automatisch starten (Windows)


def _startup_link() -> Path:
    return Path(os.environ.get("APPDATA", "")) / "Microsoft/Windows/Start Menu/Programs/Startup/Garagefiets server.lnk"


def autostart_status() -> bool | None:
    if platform.system() != "Windows":
        return None
    return _startup_link().exists()


def set_autostart(on: bool) -> bool | None:
    """Snelkoppeling in de Opstarten-map: start.bat in servermodus (zonder browser), geminimaliseerd. Geen admin nodig."""
    if platform.system() != "Windows":
        return None
    link = _startup_link()
    if not on:
        link.unlink(missing_ok=True)
        return False
    ps = (
        f"$s=(New-Object -ComObject WScript.Shell).CreateShortcut('{link}');"
        f"$s.TargetPath='{ROOT / 'start.bat'}';$s.Arguments='server';$s.WorkingDirectory='{ROOT}';"
        f"$s.WindowStyle=7;$s.Save()"
    )
    subprocess.run(["powershell", "-NoProfile", "-Command", ps], check=True, capture_output=True)
    return link.exists()


def info() -> dict:
    """Versie en eigenschappen van deze computer, voor het scherm Instellingen."""
    gpu = None
    try:  # alleen ter informatie; Garagefiets zelf heeft geen CUDA nodig
        r = subprocess.run(
            ["nvidia-smi", "--query-gpu=name", "--format=csv,noheader"], capture_output=True, text=True, timeout=5
        )
        gpu = r.stdout.strip().splitlines()[0] if r.returncode == 0 and r.stdout.strip() else None
    except (OSError, subprocess.SubprocessError):
        pass
    return {
        "version": version(),
        "os": platform.system(),
        "gpu": gpu,
        "cpu": os.cpu_count(),
        "cache_gb": round(dir_size(config.image_cache()) / 1e9, 2),
        "cache_max_gb": config.local().get("cache_max_gb", 15),
        "autostart": autostart_status(),
        "update": find_update(),
    }
