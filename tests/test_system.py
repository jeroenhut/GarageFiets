"""Cache opruimen en updates uit de bibliotheekmap. Draaien: python -m tests.test_system"""

import sys, os, tempfile, time, zipfile
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from app import config, system


def test_cache_and_update():
    tmp = Path(tempfile.mkdtemp())
    config.LOCAL_FILE = tmp / "local.json"
    config.save({"library_dir": str(tmp / "lib"), "image_cache": str(tmp / "cache")})
    c = tmp / "cache"
    c.mkdir()
    for i in range(10):
        f = c / f"{i}.jpg"
        f.write_bytes(b"x" * 100_000)
        os.utime(f, (time.time() - 1000 + i, time.time() - 1000 + i))
    r = system.trim_cache(max_gb=0.0005)  # 500 kB
    left = sorted(p.name for p in c.iterdir())
    print("cache", r, left)
    assert r["removed_files"] == 5 and left == [f"{i}.jpg" for i in range(5, 10)]
    # update: nep-app in tmp, zip met hogere versie in <bibliotheek>/updates
    app_dir = tmp / "app"
    (app_dir / "data").mkdir(parents=True)
    (app_dir / "VERSION").write_text("8.0")
    (app_dir / "data" / "local.json").write_text("bewaren")
    system.ROOT = app_dir
    up = config.library() / "updates"
    up.mkdir()
    with zipfile.ZipFile(up / "Garagefiets-v8.1.zip", "w") as z:
        z.writestr("garagefiets/VERSION", "8.1")
        z.writestr("garagefiets/app/nieuw.py", "x=1")
        z.writestr("garagefiets/data/local.json", "OVERSCHREVEN?")
    f = system.find_update()
    print("update", f)
    assert f and f["version"] == "8.1"
    assert system.apply_update(f["file"]) == "8.1"
    assert (app_dir / "app" / "nieuw.py").exists() and (app_dir / "data" / "local.json").read_text() == "bewaren"
    assert system.find_update() is None


if __name__ == "__main__":
    test_cache_and_update()
    print("OK systeem")
