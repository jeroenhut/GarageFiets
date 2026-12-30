# Wegwijzer voor AI-modellen en ontwikkelaars

De korte ingang. Begin hier. Lees de rest alleen als de taak erom vraagt: [docs/RONDLEIDING.md](docs/RONDLEIDING.md) (hoe het samenhangt, met woordenlijst), [docs/CODEKAART.md](docs/CODEKAART.md) (wat elk bestand doet), [docs/ARCHITECTUUR.md](docs/ARCHITECTUUR.md) (opbouw en waarom), [docs/ONTWIKKELPAD.md](docs/ONTWIKKELPAD.md) (koers), [docs/STIJL.md](docs/STIJL.md) (hoe het eruit moet zien).

**Eerst:** lees [docs/STAND.md](docs/STAND.md). Daar staat waar we gebleven zijn.

## Werkwijze

- Antwoord de eigenaar in het **Nederlands**, kort en in gewone woorden. Hij is geen professionele programmeur.
- Vraagt hij **advies**, geef dan advies. Vraagt hij een **reparatie**, lever dan de wijziging met een korte uitleg.
- **Zuinig zoeken.** Zoek eerst op een functienaam, instelling of foutmelding (`grep`) en lees alleen het betrokken stuk. Bij kleine wijzigingen: geen projectbrede controle en geen volledige testreeks.
- **Elke controle bepaalt de volgende stap.** Stel eerst vast wát er misgaat (bron, geometrie, materiaal, licht) voordat je code vervangt.
- **Gedeelde onderdelen** (hoogteprofiel, trainer, ritopslag, wereldindeling): onderzoek ook de gevolgen voor de rest.
- Ben je het oneens met de koers? Zeg het en leg uit waarom ([ONTWIKKELPAD §5](docs/ONTWIKKELPAD.md#5-een-ander-pad-voorstellen)).
- **Uitleg hoort bij de code.** Nieuwe functie of klasse: docstring of `/** */` met wat eruit komt en waarom. Verandert het gedrag, dan verandert de uitleg mee. Lees de code voordat je haar uitlegt; raad niet op grond van de naam. Afspraken: [CONTRIBUTING.md](CONTRIBUTING.md#codestijl).
- **Afronden:** commit met een duidelijke beschrijving (wat, waarom, getest, opnieuw bouwen nodig?). Onafgemaakt of overdracht: werk `docs/STAND.md` bij. Een uitgave: `VERSION` verhogen en een blok in `CHANGELOG.md`. Moeten werelden opnieuw, zet de versie dan ook in `app3d/wijzigingen.py`, met `geldt` als het maar om een deel van de werelden gaat.

## Starten en testen

```
start.bat                                  # Windows; anders: python -m uvicorn app3d.server:app --port 8001
python -m tests.run_all --snel             # snelle tests, zonder internet
python -m tests.<naam>                     # één test, zie tabel
ruff check .                               # Python-lint
```

| Onderdeel | Code | Test |
|---|---|---|
| Route, GPX, heen-en-weertjes | `app/route.py` | `test_core` |
| Rit, trainer, fysica, FIT | `app/server.py` (`rijden`), `app/opname.py`, `app/trainer.py`, `app/erg.py`, `app/reserve.py`, `app/physics.py`, `app/fitfile.py` | `test_server`, `test_trainer`, `test_erg`, `test_reserve`, `test_workout`, `test_opname` |
| Trainen: advies, ritten, gebieden | `app/training.py`, `app3d/gebied.py`, `app3d/trainen.py`, `web3d/trainen.js` | `test_training` (`nepgebied`) |
| Wind en beschutting | `app/weather.py`, `app/terrain.py` | `test_wind` |
| Wereld bouwen | `app3d/pipeline.py`, `app3d/world.py` | `test_world`, `test_pipeline` |
| Hoogteprofiel | `app3d/elevation.py`, `app3d/profiel.py` | `test_elevation`, `check_lario2` |
| Europese huizen en modellen | `app3d/europa.py`, `buildings.py`, `catalogus.py` | `check_europa` |
| Renner en fiets | `web3d/rider.js` (beweging), `renner.js` (lichaam en kleding), `tools/mensen/` (bouwt het model) | `check_cube`, `check_pose` |

## Waar begin je met zoeken?

| Vraag | Eerst bekijken | Daarna, als nodig |
|---|---|---|
| Bergen missen detail of zijn gestreept | `far` en `far_ortho` in `world.json`; het laden in `web3d/world3d.js` (zoek `far_ortho`); `mountains()` in `web3d/gpu.js` | `app3d/far.py` (`build_far`), `app3d/ortho.py` |
| Golven vormen banen of een raster | `water()` in `web3d/gpu.js`; het meer in `web3d/lario.js` | `web3d/reflection.js` |
| Dak steekt uit | Het gebouw in de tegel; `gable_roof`, `roof_detail` in `app3d/buildings.py` | `app3d/world.py` (gebouwen), `europa.py` |
| Demo springt verkeerd | `PageDown` in `web3d/app3d.js` | `posAt` in `world3d.js` |
| Klim ontbreekt of heeft een verkeerde hoogte | `zoek_klimmen` en `kies_net` in `app3d/gebied.py`; bron onder de klimtabel | `AHN`, `Hoogtemodel` in `app3d/dem.py` |
| Trainingsrit past slecht, te weinig afwisseling | `opties`, `ontwerp` in `app/training.py` | `raming` (advies per gebied) |
| Interval begint of eindigt verkeerd tijdens de rit | `Plan` in `app/training.py`; `_rijden` in `app/server.py` | `rit_lijn` in `app3d/gebied.py` |
| Weg dubbel getekend of twee hoogtes | `app3d/herhaling.py`; `omit` in `world.json` | `overslaan` in `web3d/world3d.js` |
| Oude versie blijft in beeld, start niet of blijft herstarten | `app/start.py`; `start.bat`; regels `start` in het logboek | `restart_later` in `app/system.py` (code 3) |
| Wereld half oud en half nieuw, of *wordt net vernieuwd* | `neerzetten` en `afmaken` in `app3d/pipeline.py`; `.wissel` en `.nieuw` in de map van de wereld | `wissels_afmaken` in `app3d/builder.py` (`test_builder`) |
| Rit kwijt, gaat niet verder of staat niet in de lijst | `app/opname.py`; map `ritten` naast `local.json` | `Sessie` en `_sessie_voor` in `app/server.py`; `connect` en `verder` in `web3d/app3d.js` |
| Verkeerde weerstand | `for_ride` in `app3d/profiel.py`; `_rijden` in `app/server.py` | `app/physics.py`, `app/trainer.py` |
| Gras of objecten zweven | `heightAt` in `web3d/world3d.js` | `h_at` in `app3d/world.py` (moeten gelijk zijn) |
| Gebouw krijgt verkeerde of geen winkel | `app3d/functies.py` | `web3d/puien.js` (`test_functies`) |
| Echt gebouw ontbreekt, zweeft of heeft een raar dak | `app3d/gebouwdata.py` (inlezen), `app3d/dakvorm.py` (tekenen); `gebouwbronnen` in de status | `tests/nephuizen.py` (`test_gebouwen`) |
| Huis heeft een verkeerd type of een verkeerde stijl | `kies` in `app3d/bouwboek.py`; per pand `keuzes.json` van de wereld | `streekboek.py`, `gevels.py`, `kappen.py`; zonder ontwerp: `bouwstijl.py`, `buildings.py` |
| Bouwjaar, dak, muur, plant of bord past niet bij de streek | `app3d/streken.py`, `web3d/streken.js`, `web3d/biome.js` (`streekOp`); bron: `tools/streekdata.py`, [docs/STREKEN.md](docs/STREKEN.md) | `Buurt.jaar` in `app3d/bouwstijl.py`; `rijen.py`; `borden` en `lantaarnplekken` in `app3d/straatdelen.py` |
| Iets uit OpenStreetMap ontbreekt of wordt niet getekend | [docs/OSM.md](docs/OSM.md); de vraag staat in `app3d/osm3d.py` (`_query`), `omgeving.py` en `functies.py` (`QUERY`) |
| Binnenplaats, vleugel of toren verkeerd | `app3d/pandvorm.py` (`test_pandvorm`) | gebouwenlus in `app3d/world.py` |
| Bord, lantaarn, hek of ander los voorwerp (`bd_…`) verkeerd | `web3d/bouwdoos/plaatsen.js` (`tests/bouwdoos.mjs`), [docs/BOUWDOOS.md](docs/BOUWDOOS.md) | `app3d/straatdelen.py`, `app3d/omgeving.py` |
| Huis zweeft of zit in de grond | `terrassen` in `app3d/grond.py`; `base` in de gebouwenlus van `app3d/world.py` | `test_zijwegen` (huis over de rand) |
| Water, brug, spoor of los voorwerp verkeerd | `app3d/omgeving.py` | `web3d/packs/europa/omgeving.py` (`test_omgeving`) |
| Trainingsrit gaat heen en weer | `Vakken` in `app/lussen.py`, `wiel` en `zonder_schakels` in `app3d/toerlus.py` (`test_lussen`) | `_rondjes` en `_ronder` in `app/training.py`; `omweg` in `app/wegennet.py` |
| Witte of verkeerde luchtfoto bij een landsgrens | `_heel`, `leeg` in `app3d/ortho.py` (`test_snelbouw`) | `verLand` in `web3d/gpu.js` |
| Route verandert onderweg verkeerd | `app/bijsturen.py` (`test_training`) | `stuur_bij` in `app/server.py`; `anderePlannen` in `web3d/world3d.js` |
| Ronde over bekende klimmen, klim niet gevonden | `app3d/rondes.json`, `vind_klim` in `app3d/rondes.py` (`test_rondes`) | `web3d/rondes.js` |
| Wandelaars, fietsers, treinen | `web3d/leven.js` | `web3d/packs/leven/maak.py` |
| Auto's: voorrang, inhalen, door elkaar | `web3d/verkeer.js` (`tests/verkeer.mjs`) | `verkeer` in `app3d/zijwegen.py`; modellen `tools/voertuigen/maak.py` |
| Brug over water ontbreekt of ligt verkeerd | `app3d/bruggen.py` | `water` in `app3d/omgeving.py` (`test_omgeving`) |
| Gebouw dat geen huis is (box, silo, tankstation) | `app3d/bijzonder.py` (`test_functies`) | gebouwenlus in `app3d/world.py` |
| Publiek, ballonnen, vogels, kudde, rook | `web3d/sfeer.js` | `web3d/leven.js` (modellen) |
| Bloemen of hek langs de weg | `web3d/berm.js` | `web3d/gras.js`, `web3d/undergrowth.js` |
| Hellingmeter of energiereserve klopt niet | `web3d/hoogtelijnen.js`; `app/reserve.py` | `toonReserve` in `web3d/app3d.js` (`test_reserve`, `tests/klim.mjs`) |
| Klimbord toont geen of een verkeerde klim, profiel te grof | `vindKlimmen` in `web3d/klim.js` (`tests/klim.mjs`) | `road.names` in `app3d/world.py` |
| Training tijdens het rijden (blokken, poorten, ERG, rondes) | `web3d/trainingbeeld.js`, `web3d/poorten.js` | `vliegIn` en de rit in `web3d/app3d.js` |
| Beeld of beschrijving van een gebied | `lang`, `aard` en `beeld` in `app3d/gebieden.json`; `app3d/gebiedsbeeld.py` | `tools/gebiedsbeelden.py` |
| Vangrail, keermuur of leuning | `app3d/reling.py` | `app3d/omgeving.py` (bruggen) |
| Strepen op een kruispunt | `_kruispunten` in `app3d/zijwegen.py` (`road.kruis`) | `roadMesh` in `web3d/world3d.js` |
| Hoogte klopt niet | `app3d/dem.py` (AHN, `Laser`), `app3d/elevation.py` | `hoogtebron` in het blad van de route |
| Voortuin staat verkeerd | `app3d/tuinen.py` | gebouwenlus in `app3d/world.py` |
| Beeld knippert, schaduw of gras springt aan en uit | `web3d/regelaar.js` (`tests/regelaar.mjs`), `maakRegelaar` in `web3d/world3d.js` | `web3d/taa.js` |
| Randen onrustig, spook achter de fietser, beeld wazig | `web3d/taa.js`; `scherp` in `web3d/beeld.js` | Instellingen, Beeld, Randen op *Eenvoudig* om te vergelijken |
| De eigenaar stuurt een logboek (`garagefiets-logboek-….zip`) | Zoek eerst op `FOUT`, dan op `haperingen` en `vorige stap`; `stand.json` = stand van de werelden | `app/logboek.py`, `web3d/logboek.js` |
| Voortgang van bouwen of laden klopt niet | `web3d/bouwbalk.js`, `app3d/voortgang.py`; laden: `laadStap` en `landschap` in `web3d/app3d.js` | `set_status` in `app3d/pipeline.py` |
| Hoofdmenu | `web3d/menu.js`, `web3d/style3d.css` | [docs/STIJL.md](docs/STIJL.md) |
| Bouwen duurt lang | tijden per stap in het logboek (`bouw`), [docs/SNELHEID.md](docs/SNELHEID.md) | `app3d/ploeg.py`, `teken()` in `app3d/straatvlak.py` en `app3d/pandtekenen.py`, `vooruit()` in `app3d/ortho.py`, `app3d/hergebruik.py` |
| Traag, haperingen, laptop of desktop verkeerd herkend, 30 of 60 beelden | `web3d/profiel.js` (`tests/profiel.mjs`, `tests/laptopbeeld.mjs`), [docs/SNELHEID.md](docs/SNELHEID.md) | `maakRegelaar`, `init`, `loop` in `web3d/world3d.js`; `web3d/regelaar.js` |
| Stukken landschap laden niet of te laat, balk blijft staan | `web3d/tegelplan.js` | `streamTiles`, `loadTile` in `web3d/world3d.js` |
| Spiegeling in water, lichtbundels, zonrand, lantaarnlicht, hoekschaduw | `web3d/effecten.js`, [docs/EFFECTEN.md](docs/EFFECTEN.md) | `pond`, `lak`, `lamp` in `web3d/gpu.js`; `web3d/reflection.js`; `web3d/beeld.js` |
| Verre bossen, dorpen of percelen kloppen niet | `verte.pts` (indeling bovenin `app3d/verteland.py`), `verte` in `stats()` | `web3d/verteland.js`, `velden()` in `web3d/gpu.js`, `app3d/far.py` |
| Ramen, kozijnen, wat je achter het glas ziet | `ruit()` in `web3d/gpu.js` | `raam()` in `app3d/gevels.py`, `quad()` in `app3d/buildings.py` (maat van de ruit) |
| Licht, schaduw, nevel, bomen, gras in het nieuwe beeld | `web3d/beeld.js`, `setSun` in `web3d/world3d.js` | `web3d/bomen.js`, `web3d/gras.js`, `web3d/gpu.js` |
| Traag, haperingen, geheugen loopt op | `(await import("/static3d/world3d.js")).meting()` in de browserconsole; `drawScene`, `streamTiles`, `disposeTile` in `web3d/world3d.js` | `web3d/nabijebomen.js`, `lagen.js`, `plan()` in `beeld.js` |
| Zijwegen, kruisingen, stoepen, kades, kier langs de weg | `app3d/straatvlak.py` (vorm), `app3d/grond.py` (terrein), `web3d/wegmasker.js` | `_verge_rows` in `app3d/world.py` (`test_zijwegen`) |
| Minimap | `web3d/minimap.js` | `app3d/kaart.py` |
| Linksom over een rotonde, tegen een eenrichtingsweg in | `rijrichting`, `_rotondes`, `_terugweg` in `app3d/gebied.py` (`test_rijrichting`) | `Net.dicht` in `app/wegennet.py` |
| Pauze, menu, toetsen tijdens de rit (nieuwe toets ook in `web3d/toetsen.js`) | `pauzeer`, `openMenu`, `keydown` in `web3d/app3d.js` | `.ov` in `web3d/style3d.css` |
| Verkeerde vlag | `web3d/vlaggen.js`, `vlag` in `web3d/europa.js` | `/api3d/land` in `app3d/server.py` |
| Bomen in de laptopstand (klassiek beeld) | `web3d/woodland.js`, `tools/woodland.py` | `web3d/packs/woodland` |
| Grote kaart, kaart bij een trainingsrit, OpenStreetMap | `web3d/osmkaart.js` | `web3d/routekaart.js`, `web3d/ritkaart.js` |
| Huizen, planten, sneeuw, wegdek of dieren van één gebied | `web3d/karakter.json` ([STREKEN.md](docs/STREKEN.md)) | `web3d/karakter.js`, `app3d/karakter.py`, `web3d/dieren.js` |
| Verkeerd wegdek op de route (kasseien, beton, grind) | `dek.json` van de wereld, `app3d/wegdek.py` (`test_wegdek`) | `buildRoad` en `betonKenmerk` in `web3d/world3d.js`, `wegdek()` in `web3d/gpu.js` |
| Alles van één soort heeft dezelfde verkeerde foto of kleur | `eigenShader` in `web3d/gpu.js` | elk materiaal met een eigen `...Node` moet een eigen naam hebben |
| Training geweigerd na opnieuw bouwen | `net_pad`, `past` en `rit_data` in `app3d/gebied.py` (`test_training`) | `rit` in `app3d/trainen.py` |
| Welke werelden opnieuw moeten na een nieuwe versie | `WIJZIGINGEN` in `app3d/wijzigingen.py` (`test_hergebruik`) | `werk()` in `app3d/nacht.py` |
| Testronde langs alle werelden | `app3d/testronde.py` (`test_testronde`, `test_testronde_fouten`), `web3d/testronde.js` (`tests/testronde.mjs`) | `runTour` in `web3d/controle.js` |
| Meer werelden tegelijk, wachten op een plek | `app3d/poort.py` (`test_poort`) | `_loop` in `app3d/builder.py`, `build` in `app3d/pipeline.py` |
| Alle gebieden bouwen (alles in één keer) | `app3d/nacht.py` (`test_nacht`) | `_loop` in `app3d/builder.py`, `web3d/trainen.js` |
| Bekende ronde door een trainingsgebied | `app3d/rondenet.py` (`test_rondes`) | `bekende_klimmen` in `app3d/gebied.py` |
| Bouwen start niet, of de verkeerde computer bouwt | `app3d/builder.py` | `app3d/bouwproces.py` |
| Controleronde, wat kost elk onderdeel | `web3d/controle.js`, `web3d/kosten.js` | `app3d/controle.py` (`test_controle`), `kosten` in `web3d/world3d.js` |

**Rit-zip** (`garagefiets-rit-...zip`, uit `app3d/ritdelen.py`): lees `LEESMIJ.md`, daarna de opmerkingen; het volledige logboek alleen als dat nodig is.

**Controleronde-zip** van de eigenaar: lees eerst `LEESMIJ.md` (bovenaan staan de verdachte plekken en zijn oordeel per beeld, onderaan zijn opmerkingen van onderweg) en bekijk `overzicht.jpg`. Open alleen de screenshots van de nummers die hij noemt of die opvallen (lage fps, fouten, laden ⚠). Meetwaarden staan in `logboek.json`. Code: `web3d/controle.js`, `app3d/controle.py`.

Het **debugpaneel** in de demo (zwarte balk, H verbergt) toont versie, wereld, bouwversie, afstand en positie: `debugInfo` in `web3d/app3d.js`. Gebruik die afstand als routepositie.

## Valkuilen

- **Twee hoogtefuncties** (`h_at` in Python, `heightAt` in JS) gebruiken dezelfde driehoeken. Anders zweeft het gras.
- **Twee shadingpaden:** WebGPU (`gpu.js`) en WebGL 2 (`luci.js`, `world3d.js`). Pas beide aan of leg uit waarom niet. Binnen WebGPU is er het nieuwe beeld (`Q.modern`: `beeld.js`, `bomen.js`, `gras.js`) en het klassieke (`ambient.js`, `packs/woodland`).
- **Nieuw beeld bekijken zonder videokaart:** `localStorage gf3d.look = 'test'` dwingt het af, `World.still(true)` stopt de tekenlus, daarna tekent alleen `snapshot()` (acht beelden over elkaar voor de vloeiende randen, dus een minuut of meer).
- **Opruimen in WebGPU:** `geometry.dispose()` is niet genoeg, een gewone Mesh moet zelf `dispose` melden (`afmelden` in `world3d.js`), anders lekt er geheugen. Gebruik nooit `DynamicDrawUsage`: three.js verstuurt zo'n buffer bij elke tekengang opnieuw.
- **Nieuw voorwerp met schaduw?** Zet het op de juiste laag (`lagen.js`), anders wordt het in alle schaduwvakken getekend (vier op een desktop, twee op een laptop).
- **Trainingsrit in de speler:** eerst wordt het hele wegennet getekend, daarna vervangt `volgRit` `W.route`, `W.length` en `W.road` door de rit. Moet je iets weten over álle wegen, gebruik dan `W.net`.
- **Bouwroute van een gebied** (`route.vast`) wordt niet gladgestreken of opgeschoond: `net.json` verwijst naar afstanden op die route.
- **Twee fietsmodellen:** de rit rekent op de server (`app/physics.py`), de demo in de browser (`steadyV`, `cornerCap`).
- **Bestaande werelden** zien wijzigingen in de bouwer pas na *opnieuw bouwen*. Zeg dat erbij. Oude `world.json` moet blijven laden.
- `web3d/larioStops.js` wordt als JSON gelezen: niet opmaken. `.bat`/`.ps1` houden CRLF, `install.ps1` een BOM.
- **Geen persoonlijke gegevens** in Git: geen tokens, `settings.json`, ritten of GPX met Strava-gegevens.
- Tests gebruiken **geen internet**. Boots diensten na zoals in `tests/test_pipeline.py`.
- Zeg eerlijk wat je **niet** kon testen (Windows, echte trainer, echte videokaart).
