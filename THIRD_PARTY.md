# Onderdelen van derden en licenties

De eigen code van Garagefiets valt onder **GPL-3.0-or-later** ([LICENSE](LICENSE)). Hieronder staan alle meegeleverde onderdelen van anderen, met hun licentie. De licentieteksten staan naast de bestanden. Voeg je iets toe, zet het dan in deze lijst (zie [CONTRIBUTING.md](CONTRIBUTING.md)).

## Software (in `web3d/vendor/` en `tools/`)

| Onderdeel | Map | Licentie |
|---|---|---|
| three.js r187, met de onderdelen CSM, GTAO, Bloom, SMAA en SimplexNoise uit `examples/jsm` | `web3d/vendor/r187/` | MIT (`LICENSE`). `web3d/taa.js` is een eigen uitwerking naar TRAANode en TAAUNode uit dezelfde map. |
| postprocessing (Raoul van Rüschen) | `web3d/vendor/postprocessing/` | Zlib (`LICENSE.md`) |
| N8AO (N8programs) | `web3d/vendor/N8AO.js` | CC0 1.0 (`N8AO-LICENSE.txt`) |
| MapLibre GL JS | `web3d/vendor/maplibre/` | BSD-3-Clause (`LICENSE.txt`) |
| Overpass, letter van het menu en het dashboard (The Overpass Project Authors) | `web3d/vendor/overpass/` | SIL OFL 1.1 (`LICENSE`) |
| meshoptimizer encoder/decoder (Arseny Kapoulkine) | `tools/meshopt_*.mjs` | MIT (`tools/LICENSE-meshoptimizer.md`) |

**Alleen het idee, geen code:** hoe de app met de antwoorden van een trainer omgaat en opnieuw verbindt, is bekeken bij [Incyclist Devices](https://github.com/incyclist/devices) (© Incyclist, MIT). De energiereserve volgt de gepubliceerde rekenwijze van Froncioni, Clarke en Skiba (W′-balans), die ook [GoldenCheetah](https://github.com/GoldenCheetah/GoldenCheetah) gebruikt.

Python-pakketten worden bij de installatie uit PyPI gehaald en niet meegeleverd (zie `requirements.txt`). Het zijn open-sourcepakketten onder BSD, MIT, Apache-2.0 of LGPL.

## Modellen en texturen (in `web3d/packs/`)

| Pakket | Inhoud | Herkomst en licentie |
|---|---|---|
| `rider/` | Renners `man`, `vrouw` | Lichaam: MakeHuman (makehumancommunity.org), CC0. Schoenen, handen en handschoenen: REZVIVO (github.com/thpg/rezvivo), **GPL-3.0-or-later** (`GPL-3.txt`), aangepast. Kleding, helm, bril en platen: eigen werk (`tools/mensen`); opdruk gezet in Inter (OFL). |
| `rider/Cube_Ride.glb` | CUBE Attain-fiets | Gemaakt in dit project naar beeldmateriaal van de eigenaar. Geen fabrieksmodel. GPL-3.0-or-later. |
| `rezvivo/` | Putdeksels | REZVIVO, GPL-3.0-or-later (`LICENSE.txt`) |
| `megakit/` | Gras, bloemen, struiken, bomen | Stylized Nature MegaKit door Quaternius, CC0 1.0 (`LICENSE_Quaternius_CC0.txt`) |
| `streetsgl/` | Keien, grind, stoep, rots, muren | Streets GL door StrandedKitty, MIT (`LICENSE_StreetsGL_MIT.txt`) |
| `lario/` | 27 modellen voor Domaso | Gemaakt in dit project (scripts in de map). Materialen en lucht van Poly Haven (CC0). Meercontour afgeleid van ESA WorldCover (CC BY 4.0). |
| `europa/` | Huizen, straatmeubilair, planten, materialen | Gemaakt in dit project (scripts in de map) |
| `woodland/` | Twaalf boomsoorten, detailkaarten | Gemaakt in dit project (`tools/woodland.py`) |

Materialen die tijdens het bouwen worden gedownload (ambientCG, Poly Haven, beide CC0) komen in de bibliotheek terecht en zitten niet in de repository.

## Data

### Meegeleverde werelden (`europa/`)

- **OpenStreetMap**: © OpenStreetMap-bijdragers, **ODbL 1.0** (openstreetmap.org/copyright). Wegen, gebouwcontouren, landgebruik en namen.
- **Hoogte in Nederland**: Actueel Hoogtebestand Nederland (AHN), Rijkswaterstaat via PDOK, CC-0.
- **Kaart bij Trainen**: grenzen en kust uit Natural Earth, publiek domein, via de [Klimkaart](https://github.com/jeroenhut/Klimkaart).
- **Hoogte elders**: Mapzen Terrain Tiles op AWS Open Data (Terrarium). Bronvermelding: github.com/tilezen/joerd/blob/master/docs/attribution.md
- **Landbedekking**: © ESA WorldCover project 2021 / Contains modified Copernicus Sentinel data (2021) processed by ESA WorldCover consortium, **CC BY 4.0**.
- **Veldzoom, Bergweide en Sierra** zijn fictief (ontworpen plattegronden en profielen).

### Diensten die Garagefiets tijdens het bouwen of rijden gebruikt

| Dienst | Waarvoor | Voorwaarden |
|---|---|---|
| Overpass API (OSM) | Kaartdata | ODbL, eerlijk gebruik van de publieke servers |
| Mapterhorn (mapterhorn.com) | Hoogte buiten Nederland | Open hoogtegegevens van de landen zelf, samengebracht door Mapterhorn. Vermelding "© Mapterhorn", de bronnen per land staan op mapterhorn.com/attribution |
| AWS Terrain Tiles | Hoogte waar geen laserhoogte is | Open Data, bronvermelding |
| IGN Géoplateforme | Hoogte en luchtfoto's Frankrijk | Licence Ouverte 2.0 |
| ESA WorldCover | Landbedekking | CC BY 4.0 |
| PDOK, swisstopo, basemap.at, PNOA | Luchtfoto's NL, CH, AT, ES | Open licenties (CC BY of vergelijkbaar), bronvermelding |
| 3DBAG (TU Delft, 3DGI) | Gebouwen Nederland | CC BY 4.0, vermelding "© 3DBAG by tudelft3d and 3DGI" |
| basemap.de 3D Gebäude (BKG en deelstaten) | Gebouwen Duitsland | Gratis dienst op basis van LoD2-DE, bronvermelding |
| swissBUILDINGS3D (swisstopo) | Gebouwen Zwitserland en Liechtenstein | Vrij gebruik met bronvermelding |
| IGN BD TOPO | Gebouwhoogtes Frankrijk | Licence Ouverte 2.0 |
| EUBUCCO v0.2 | Gebouwhoogtes overig Europa | Grotendeels ODbL 1.0, bronvermelding; per streek verschillende bronhouders |
| GISCO (Eurostat) | Grenzen van streken, om het juiste EUBUCCO-bestand te kiezen | © EuroGeographics voor de grenzen, niet-commercieel |
| Sentinel-2 cloudless (EOX) | Satellietbeeld elders | **CC BY-NC-SA 4.0: niet-commercieel** |
| Cesium ion (optioneel, eigen token) | Bing-luchtfoto's | Voorwaarden van Cesium en Microsoft |
| Open-Meteo | Actuele wind | CC BY 4.0, gratis voor niet-commercieel gebruik |
| BRouter | Routes tekenen en rondjes | Publieke server, eerlijk gebruik |

**Let op bij het delen van zelfgebouwde werelden**: ze bevatten afgeleide OSM-data (vermeld OpenStreetMap, ODbL). Is er satellietbeeld van EOX gebruikt, dan mag de wereld niet commercieel worden verspreid. De meegeleverde werelden bevatten geen EOX-beeld.
