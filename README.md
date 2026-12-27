# Garagefiets

**Virtueel fietsen op je eigen routes, in een 3D-wereld die uit open kaartdata wordt gebouwd, met een slimme fietstrainer.**

Je importeert of tekent een route. Garagefiets bouwt er een 3D-wereld van met wegen, huizen, bos, water en bergen in de verte. Daarna fiets je die wereld op een slimme trainer (bijvoorbeeld een Wahoo KICKR CORE). De trainer voelt de echte helling, de actuele wind en het wegdek. Elke rit wordt als FIT-bestand bewaard en kan naar Strava of intervals.icu.

Het programma draait helemaal lokaal op Windows, in de browser (Edge of Chrome). Er is geen account en geen abonnement nodig.

![Een fietser op de weg langs het Comomeer, met een bloeiende boom en bergen aan de overkant](docs/beelden/comomeer-oever.jpg)

| | |
|---|---|
| ![Rijpe tarwe langs een landweg bij Bad Iburg](docs/beelden/bad-iburg-graan.jpg) | ![Juichend publiek bij de finish op de VAM-berg](docs/beelden/vam-berg-finish.jpg) |
| ![Bakstenen huizen met voortuinen in Zuid-Limburg](docs/beelden/zuid-limburg-dorp.jpg) | ![Voorstel voor een trainingsronde door het Teutoburgerwoud](docs/beelden/scherm-training.jpg) |

Meer beelden, met bij elk beeld welke code het maakt: [docs/BEELDEN.md](docs/BEELDEN.md). Wat er per versie veranderde: [CHANGELOG.md](CHANGELOG.md).

*English: Garagefiets is a local, open-source virtual cycling app. It builds a 3D world for any GPX route from OpenStreetMap, elevation and land-cover data, and drives a smart trainer (Bluetooth FTMS) with real gradient, wind and road surface. Code comments and docs are in Dutch. Contributions in English are welcome. Start with [docs/RONDLEIDING.md](docs/RONDLEIDING.md) (a guided tour of the code) and [AGENTS.md](AGENTS.md).*

---

## Snel starten (Windows)

1. Pak de map uit, bijvoorbeeld naar `C:\Garagefiets`.
2. Dubbelklik op **`install.bat`**. Die installeert Python 3.12 als dat nodig is, maakt een Python-omgeving in `%LOCALAPPDATA%\Garagefiets\venv` en zet een snelkoppeling op het bureaublad.
3. Start **`start.bat`** (of de snelkoppeling). De app opent als los venster op `http://127.0.0.1:8001`.
4. Probeer eerst een meegeleverde route zonder trainer: **Marktdorp → Fietsen → Demo (zelf rijdend)**.

Voor bouwen met meerdere computers (een pc die werelden bouwt, een laptop in de garage en een NAS als opslag) en voor alle bediening, zie de [handleiding](docs/HANDLEIDING.md).

## Wat kan het?

- **Routes**: GPX importeren, zelf tekenen op de kaart (BRouter), een rondje van een gekozen lengte laten zoeken, een bekende klim kiezen of een Strava-segment ophalen.
- **3D-wereld bouwen**: uit OpenStreetMap, laserhoogtes (AHN in Nederland, Mapterhorn in de rest van Europa, IGN, eigen GeoTIFF's), ESA WorldCover en optioneel luchtfoto's. Huizen per streek, bomen per soort en hoogte, bermen, muurtjes, vangrails, plaatsnaamborden en verre bergen.
- **Fietsen**: Bluetooth FTMS-trainer en hartslagmeter, de echte helling op de trainer, actuele wind met beschutting, rolweerstand per wegdek, remmen voor bochten, ERG-workouts (.zwo, .erg, .mrc, intervals.icu), rondes en geluid.
- **Training**: kies een standaardtraining of geef een workout (.zwo) en de app ontwerpt een rit waarin elk interval op een klim ligt, berekend op je FTP en gewicht. Met advies welk gebied past, van de VAM-berg tot de Brocken.
- **Na de rit**: FIT-bestand met rondes, zones en screenshots. Automatisch uploaden naar Strava en intervals.icu.
- **Weergave**: three.js met WebGPU en een WebGL 2-terugval. De kwaliteit past zich aan, zodat het ook op een laptop met ingebouwde grafische chip vloeiend loopt.

## Voor ontwikkelaars

| Document | Inhoud |
|---|---|
| [docs/RONDLEIDING.md](docs/RONDLEIDING.md) | **Begin hier.** Van kaart tot wereld en van training tot rit, met een woordenlijst |
| [docs/BEELDEN.md](docs/BEELDEN.md) | Hoe het eruitziet, en welke code dat maakt |
| [docs/ARCHITECTUUR.md](docs/ARCHITECTUUR.md) | Hoe de app is opgebouwd, welke modellen en technieken er worden gebruikt, en waarom |
| [docs/CODEKAART.md](docs/CODEKAART.md) | Wat elk bestand en elke module doet |
| [docs/ONTWIKKELPAD.md](docs/ONTWIKKELPAD.md) | Roadmap: waar het project naartoe gaat, en hoe je een ander pad voorstelt |
| [CHANGELOG.md](CHANGELOG.md) | Logboek van alle versies |
| [CONTRIBUTING.md](CONTRIBUTING.md) | Bijdragen: werkwijze, codestijl, tests en de regel "leg uit waarom" |
| [AGENTS.md](AGENTS.md) | **Wegwijzer**: startcommando's, tests, waar te zoeken, valkuilen (ook voor AI-modellen) |
| [docs/STAND.md](docs/STAND.md) | Waar zijn we gebleven: lopende taak en open vragen |
| [THIRD_PARTY.md](THIRD_PARTY.md) | Licenties van meegeleverde bibliotheken, modellen en data |

Alle tests draaien zonder internet:

```
python -m tests.run_all          # alles (een paar minuten)
python -m tests.run_all --snel   # zonder de trage bouw- en browsertests
```

## Licentie

De code valt onder de **GNU General Public License, versie 3 of later** (zie [LICENSE](LICENSE)). Er is voor GPL gekozen omdat het meegeleverde rennermodel uit REZVIVO ook onder GPL-3.0 valt. Meegeleverde onderdelen van anderen houden hun eigen licentie. Die staan in [THIRD_PARTY.md](THIRD_PARTY.md).

Kaartgegevens © OpenStreetMap-bijdragers (ODbL). Werelden die je zelf bouwt, bevatten afgeleide OSM-data. Deel je ze, vermeld dan OpenStreetMap.
