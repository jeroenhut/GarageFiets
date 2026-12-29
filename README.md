# Garagefiets: open-source indoor cycling on your own routes

**English** | [Nederlands](README.nl.md)

**Ride any GPX route on your smart trainer, in a 3D world built from open map data. Free, local, no account and no subscription.**

Import a GPX file or draw a route on the map. Garagefiets turns it into a 3D world with roads, houses, forests, water and distant mountains. You then ride that world on a Bluetooth smart trainer such as the Wahoo KICKR CORE. The trainer follows the real gradient, the current wind and the road surface. Every ride is saved as a FIT file and can be uploaded to Strava or intervals.icu.

If you are looking for an open-source alternative to Zwift, ROUVY or Biketerra that rides *your* roads and runs on your own computer, this project may suit you. It is a hobby project, not affiliated with any of those companies.

![A cyclist on the road along Lake Como, with a tree in blossom and mountains across the water](docs/beelden/comomeer-oever.jpg)

| | |
|---|---|
| ![Ripe wheat beside a country road near Bad Iburg, Germany](docs/beelden/bad-iburg-graan.jpg) | ![Cheering crowd at the finish on the VAM-berg, Netherlands](docs/beelden/vam-berg-finish.jpg) |
| ![Brick houses with front gardens in South Limburg, Netherlands](docs/beelden/zuid-limburg-dorp.jpg) | ![A suggested training loop through the Teutoburg Forest](docs/beelden/scherm-training.jpg) |

More images: [docs/BEELDEN.md](docs/BEELDEN.md) (in Dutch).

> **Good to know:** the app itself, the code comments and most of the documentation are in Dutch. This page is the English introduction. Issues and pull requests in English are welcome.

## Features

- **Routes**: import a GPX file, draw your own on the map (BRouter), find a loop of a chosen length, pick a well-known climb or fetch a Strava segment.
- **3D world generation**: built from OpenStreetMap, lidar elevation (AHN in the Netherlands, Mapterhorn in the rest of Europe, IGN, your own GeoTIFFs), ESA WorldCover and optional aerial imagery. Regional house styles, tree species by region and altitude, verges, walls, guard rails, place-name signs, and cobbles where the map has them.
- **Riding**: Bluetooth FTMS trainers and heart rate monitors, real gradient on the trainer, live wind with shelter from trees and buildings, rolling resistance per road surface, braking for corners, laps and sound. A gradient meter shows the road ahead, and a live anaerobic reserve (W′ balance) shows how much is left in the tank.
- **Structured training**: ERG workouts (.zwo, .erg, .mrc, intervals.icu). Choose a workout and the app designs a ride through a real area, placing each interval on a climb that fits your FTP and weight.
- **After the ride**: a FIT file with laps, zones and screenshots, with automatic upload to Strava and intervals.icu.
- **Graphics**: three.js with WebGPU and a WebGL 2 fallback. Quality adapts to your hardware, including laptops with integrated graphics.

## Requirements

- Windows, with Edge or Chrome.
- An internet connection to build worlds. Weather and uploads also need one.
- To ride yourself: a smart trainer with Bluetooth FTMS. The demo works without a trainer.

## Quick start (Windows)

1. Download this repository (**Code → Download ZIP**) and unzip it, for example to `C:\Garagefiets`.
2. Double-click **`install.bat`**. It installs Python 3.12 if needed, creates a Python environment in `%LOCALAPPDATA%\Garagefiets\venv` and adds a desktop shortcut.
3. Run **`start.bat`** or use the shortcut. The app opens in its own window at `http://127.0.0.1:8001`.
4. Try an included route without a trainer first: **Marktdorp → Fietsen** (ride) **→ Demo (zelf rijdend)** (rides by itself).

You can also build worlds on one computer, ride them on another and store them on a NAS. The [manual](docs/HANDLEIDING.md) (in Dutch) covers this and all controls.

## For developers

The server is Python (FastAPI). The 3D player is plain JavaScript with three.js, without a build step. These documents are in Dutch:

| Document | Contents |
|---|---|
| [docs/RONDLEIDING.md](docs/RONDLEIDING.md) | **Start here.** A guided tour of the code, from map to world and from workout to ride, with a glossary |
| [docs/ARCHITECTUUR.md](docs/ARCHITECTUUR.md) | Architecture, models and techniques, and the reasons behind them |
| [docs/CODEKAART.md](docs/CODEKAART.md) | What every file and module does |
| [docs/ONTWIKKELPAD.md](docs/ONTWIKKELPAD.md) | Roadmap, and how to propose a different direction |
| [CONTRIBUTING.md](CONTRIBUTING.md) | Workflow, code style and tests |
| [AGENTS.md](AGENTS.md) | Where to look and what to avoid, also for AI coding agents |
| [CHANGELOG.md](CHANGELOG.md) | Changes per version |
| [THIRD_PARTY.md](THIRD_PARTY.md) | Licences of bundled libraries, models and data |

All tests run offline:

```
python -m tests.run_all          # everything
python -m tests.run_all --snel   # skips the slow build and browser tests
```

## Licence

The code is licensed under the **GNU General Public License, version 3 or later** (see [LICENSE](LICENSE)). Bundled third-party parts keep their own licences, listed in [THIRD_PARTY.md](THIRD_PARTY.md).

Map data © OpenStreetMap contributors (ODbL). Worlds you build contain data derived from OpenStreetMap, so please credit OpenStreetMap if you share them.
