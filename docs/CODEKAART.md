# Codekaart

Wat elk bestand doet, per map. Nieuw hier? Begin met de [rondleiding](RONDLEIDING.md). Voor het grote plaatje zie [ARCHITECTUUR.md](ARCHITECTUUR.md). De regelaantallen zijn bij benadering (versie 15.22) en geven aan hoe groot een bestand is.

## Starten en installeren (hoofdmap)

| Bestand | Doet |
|---|---|
| `install.bat` → `install.ps1` | Windows-installatie: Python 3.12 (winget), virtuele omgeving in `%LOCALAPPDATA%\Garagefiets\venv`, pakketten, snelkoppeling, optioneel automatisch starten (`-AutoStart`) |
| `start.bat` | Start de server via `app/start.py` (poort 8001), die ook Edge opent als los venster. `start.bat server` = zonder venster. Exitcode 3 = bijgewerkt, opnieuw starten. |
| `gfenv.bat` | Zet de paden (`PY`, `GF_DATA`) en verhuist eenmalig een oude `.venv` |
| `requirements.txt` | Python-pakketten |
| `VERSION` | Versienummer. Komt in de app, het debugpaneel en `world.json` (`built.app`). |
| `pyproject.toml`, `.prettierrc.json` | Instellingen voor ruff (Python) en prettier (JavaScript), alleen voor ontwikkelaars |

## `app/`: de kern (API onder `/gf`)

| Bestand | Regels | Doet |
|---|---:|---|
| `server.py` | 1368 | FastAPI-app. Instellingen, routes (opslaan, GPX-import, BRouter, generator, klimmen, Strava-segment), systeem en updates, workouts, sensoren, ritten (lijst, FIT, screenshots, uploads), Strava-OAuth en de **rit-websocket** `ride()`. Klasse `Sessie`: een rit die een weggevallen browser overleeft. `_rijden()`: 10 Hz lus met trainer, fysica, wind, workout en opname. Klasse `Hub`: verbonden sensoren. |
| `start.py` | 206 | Starten vanuit `start.bat`: poort 8001 vastleggen, een oudere versie sluiten, scherm openen |
| `opname.py` | 349 | `Recorder`: elke seconde op deze computer bewaren, verder rijden uit het klad, opslaan als FIT en daarna naar de bibliotheek |
| `config.py` | 243 | Instellingen. `LOCAL_DEFAULT` (deze computer, `local.json`) en `SHARED_DEFAULT` (bibliotheek, `settings.json`). `library()`, `shared()`, `save()`, `write_json()` (atomair schrijven, ook op een NAS). |
| `route.py` | 232 | `Route`: GPX lezen, herbemonsteren, afstand, richting, helling, `to_local_xy`. `remove_backtracks` haalt GPS-heen-en-weertjes weg. |
| `physics.py` | 124 | Fietsmodel: snelheid uit vermogen, helling, rolweerstand, luchtweerstand met wind, traagheid. Bochtsnelheid. |
| `reserve.py` | 111 | Energiereserve (W′): leeglopen en vullen tijdens de rit, en de waarde uit een vermogenscurve of een hele rit |
| `trainer.py` | 493 | Bluetooth FTMS (bleak): trainer en hartslag verbinden en vanzelf opnieuw verbinden (`BluetoothSensor`), antwoorden van de trainer lezen (`_opdracht`), vermogen en cadans lezen, helling (SIM) of doelvermogen (ERG) sturen. `SimTrainer` voor tests en demo. |
| `erg.py` | 61 | Doelvermogen loslaten als je stilvalt, en rustig weer opbouwen |
| `weather.py` | 137 | Actuele wind en windstoten van Open-Meteo op meerdere punten langs de route |
| `terrain.py` | 334 | Beschutting per 20 m uit OSM: bos, bebouwing, bomenrijen en heggen aan de windkant. Wegdek en rolweerstand. |
| `standaard.py` | 117 | De standaardtrainingen, als leesbare tekst: een training toevoegen is één regel |
| `training.py` | 1020 | **Trainen**: workout in blokken verdelen, klimtijd en kJ, ritten ontwerpen, advies per gebied, en `Plan` dat tijdens de rit het blok aan de weg koppelt |
| `lussen.py` | 187 | Echte rondes in een wegennet: de rand van een paar vakken op de kaart (`Vakken`) |
| `wegennet.py` | 343 | Het wegennet van een gebied, en wegen ertussen die een ronde maken in plaats van heen en weer (`omweg`, `sluiten`, `rondheid`) |
| `bijsturen.py` | 197 | Tijdens een training: kom je te vroeg of te laat bij de volgende klim, dan een andere weg ernaartoe |
| `workout.py` | 272 | Workouts lezen (.zwo, .erg, .mrc), intervals.icu (geplande workouts, upload, FTP en energiereserve) |
| `fitfile.py` | 377 | FIT-bestanden schrijven (Garmin FIT-protocol): records, rondes, sessie |
| `strava.py` | 119 | Strava OAuth en upload |
| `generator.py` | 321 | Rondjes zoeken (BRouter in 8 richtingen, score op lengte en overlap), klimmenlijst, polyline-decoder, Strava-segment |
| `system.py` | 148 | Beeldcache opruimen, updates uit de bibliotheek, automatisch starten (Windows), systeeminfo |

## `app3d/`: hoofdserver en wereldbouwer

| Bestand | Regels | Doet |
|---|---:|---|
| `server.py` | 367 | **Het programma.** Mount `app.server` onder `/gf`, serveert `web3d/` als `/static3d`, werelden (`/worlds/...`), modellen en materialen, `/api3d/worlds` (lijst en bouwopdracht), `map2d.json` (zo nodig achteraf gemaakt). Start de bouwer. |
| `trainen.py` | 449 | API van het tabblad Trainen (`/api3d/trainen/...`): gebieden, in kaart brengen, advies, voorstellen, rit bewaren |
| `gebied.py` | 1320 | Trainingsgebied: wegen ophalen, klimmen zoeken, compact wegennet, bouwroute (postbodeprobleem), en de lijn van een rit door de gebouwde wereld |
| `rondenet.py` | 183 | Een bekende ronde door de wereld van een trainingsgebied: klimmen terugvinden in het net en verbinden |
| `toerlus.py` | 358 | De gesloten grote ronde door een gebied (`wiel`) en een tweede weg naar losse stukken (`zonder_schakels`) |
| `wijzigingen.py` | 63 | Welke versie veranderde iets aan de werelden, en voor welke werelden geldt dat? Bepaalt wat opnieuw gebouwd wordt |
| `testronde.py` | 342 | Testronde langs alle werelden: volgorde, zips bij elkaar, overzicht (`/api3d/testronde`) |
| `poort.py` | 135 | Hoeveel werelden mogen tegelijk ophalen of rekenen, over programma's heen |
| `nacht.py` | 289 | Alles in één keer bouwen: wat is er te doen, in welke volgorde, wanneer, en de pc wakker houden (`/api3d/nacht`) |
| `karakter.py` | 91 | Muren, daken, luiken en vakwerk van een gebied, uit `web3d/karakter.json` |
| `rondes.py`, `rondes.json` | 271 | Rondes over bekende klimmen bij Vrij fietsen: klimmen op naam terugzoeken in het wegennet en er een ronde van maken |
| `gebieden.json` | 29 | De catalogus: 27 grote gebieden met beschrijving, landschapstype en bekende klimmen, naar de Klimkaart van de eigenaar |
| `gebieden_oud.json` | 39 | De kleinere gebieden van voor 15.13; alleen zichtbaar als er een wereld van staat |
| `gebiedsbeeld.py` | 372 | Beeld van een trainingsgebied: maquette met de echte hoogtes, wegen en klimmen. De meegeleverde beelden in `web3d/gebieden/` maak je met `tools/gebiedsbeelden.py` |
| `herhaling.py` | 105 | Twee keer over dezelfde weg of een kruising met zichzelf: één keer tekenen, één hoogte |
| `controle.py` | 296 | Bewaart een controleronde (screenshots, `logboek.json`, `LEESMIJ.md`) en opmerkingen van onderweg in `<bibliotheek>/controle/`, en maakt er een zip van |
| `ritdelen.py` | 188 | Na de rit: logboek, opmerkingen en samenvatting in één zip |
| `functies.py` | 651 | Wat voor gebouw is het? OSM-punten en -terreinen aan gebouwen koppelen, puien over gevels verdelen, spullen op straat, speeltuinen, vee, masten, knooppunten, fietsstroken |
| `tuinen.py` | 201 | Voortuinen tot de stoep: gazon, haag, muurtje of hekje, pad, oprit, planten, soms een boom of terras |
| `omgeving.py` | 864 | Water op peil, spoor en losse voorwerpen (monumenten, sport, camping, begraafplaats, tuin, dieren) uit OpenStreetMap |
| `bruggen.py` | 127 | Waar een weg water kruist: hoogte van het dek, landhoofden, pijlers en leuningen |
| `bijzonder.py` | 550 | Eigen vormen voor gebouwen die geen huis zijn: garageboxen, bouwplaatsen, stacaravans, tanks, tankstations, woonboten enz. |
| `gebouwdata.py` | 1227 | Echte gebouwen ophalen: 3DBAG, 3D Tiles (Duitsland, Zwitserland), BD TOPO, EUBUCCO en eigen CityGML/CityJSON. Alles naar één vorm, met cache per vakje |
| `dakvorm.py` | 659 | Echte gebouwen koppelen aan OSM en aankleden: gevels tot de echte daklijn, overstek, goot, dakkapel, schoorsteen, zonnepanelen, bouwjaar |
| `zijwegen.py` | 710 | Zijwegen: hoogte, aansluitingen, belijning, terrein eronder vlak leggen |
| `straatvlak.py` | 447 | Alle verharding van een tegel als één vlak: wegen, paden, stoepranden, stoepen, berm en kade, met ronde hoeken en zonder overlap |
| `grond.py` | 313 | Eén doorlopende grond: aansluiting op de route, terrassen onder huizen, oevers, en het terrein met de verharding eruit gesneden |
| `vloeiend.py` | 108 | Hoekige kaartlijnen omzetten in vloeiende bochten (route en zijwegen) |
| `reling.py` | 306 | Doorlopende vangrails, keermuren en brugleuningen |
| `bouwstijl.py` | 629 | Hoe ziet dit gebouw eruit? Type en stijl uit bouwjaar, plek, vorm en land; zelfde straat en jaar is zelfde stijl |
| `bouwboek.py` | 953 | Europese ontwerpen, keuze uit functie, ligging, jaar, buren en maat. Bron voor de wereld en de losse GLB's |
| `pandvorm.py` | 372 | Kaartomtrek, binnenplaatsen, bouwdelen, hoogte en koppeling van kaart en meting |
| `streken.py`, `streken.json` | 74 | Bouwjaar, dak en muur per streek als de kaart niets zegt. Gemaakt met `tools/streekdata.py`, zie [STREKEN.md](STREKEN.md) |
| `rijen.py` | 60 | Huizen die tegen elkaar staan als één rij behandelen |
| `borden.json` | - | Verkeersborden per land naar model |
| `streekboek.py` | 358 | Regionale profielen en families per gebruik. De wereldbouwer en GLB-export delen deze bron |
| `bouwdelen.py`, `straatdelen.py` | 255 | Uitwisseling van deuren, ramen en dakdetails, koppeling met OSM voor borden, erfafscheiding, bomen en straatmeubilair |
| `gevels.py` | 682 | Straatgevels uit het bouwboek met ruimte voor puien en een deur op het tuinpad |
| `kappen.py` | 487 | Dakvlakken op de kaartomtrek, dakkapellen, zonnepanelen en kerktorens. Gemeten vlakken blijven bij dakvorm.py |
| `../tools/bouwboek.py` | 266 | Optioneel losse modellen plus catalogus exporteren met `python -m tools.bouwboek doelmap --delen` |
| `../tests/test_pandvorm.py` | 187 | Proeven met kaartvorm, bronkeuze, hoogte, stapeling en open binnenhoven |
| `../tests/test_streekboek.py` | 108 | Controle over alle streken en typen, keuze in de praktijk en koppeling met voorbeelden |
| `../tests/test_bouwboek.py` | 195 | Modelkeuze, maatwerk, dakbedekking op gedraaide L-vormen, pui, tuinpad, detail en GLB |
| `../tests/test_dorp.py` | 94 | Water op de kaart, voortuinen en echte namen op gevels |
| `voortgang.py` | 64 | Alle bouwen bij elkaar voor de balk bovenin (`/api3d/bouw`) |
| `../app/logboek.py` | 271 | Logboek per dag, sleutels eruit, zip om op te sturen |
| `builder.py` | 196 | Achtergronddraad: pakt wachtende werelden op als *bouwen op deze computer* aan staat. Claim in `status.json`; een laptop laat het aan de pc over |
| `bouwproces.py` | 65 | Het eigen programma waarin één wereld gebouwd wordt, met hartslag en lagere voorrang |
| `pipeline.py` | 442 | Eén bouw van begin tot eind (zie ARCHITECTUUR §3). Status bijwerken, hoogte verbeteren, comprimeren. |
| `klok.py` | 100 | Tijd per stap van een bouw, en een schatting van vertrekken na vijf kilometer |
| `world.py` | 2049 | **Wereldbouwer** `build_world`: terrein met berm, weg en kruisingen, gebouwen, water, begroeiing, objecten, controle, tegels schrijven. `h_at` = hoogte op de driehoek. |
| `overpass.py` | 100 | Een vraag stellen aan OpenStreetMap: welke server, wachten bij drukte |
| `osm3d.py` | 349 | Wat we van OpenStreetMap vragen (in vakken van 6 km, met cache), plaatsnamen, landgebruikklassen, wegstijl, gebouwparameters |
| `dem.py` | 433 | Hoogte: `Hoogtemodel` gebruikt het AHN (PDOK) in Nederland, laserhoogtes van Mapterhorn in de rest van Europa (`Laser`), en anders Terrarium-tegels (AWS Open Data) |
| `elevation.py` | 264 | Hoogteprofiel verbeteren: eigen GeoTIFF's, IGN Frankrijk, bruggen en tunnels, uitschieters, gladmaken |
| `landcover.py` | 106 | ESA WorldCover (10 m) per stukje lezen via HTTP-range-requests |
| `ortho.py` | 371 | Luchtfoto's per land (PDOK, IGN, swisstopo, basemap.at, PNOA, Bing via Cesium ion, anders Sentinel-2 cloudless) |
| `pandtekenen.py` | 285 | Eén gebouw tekenen (gevels, dak, sokkel), los van de keuzes, zodat het over meer processen kan |
| `hergebruik.py` | 107 | Luchtfoto's en gelijke tegels laten staan als een wereld opnieuw gebouwd wordt |
| `../tests/test_hergebruik.py` | 214 | Proeven: alleen bouwen wat nodig is, en met hergebruik precies dezelfde wereld |
| `ploeg.py` | 106 | Bouwwerk over meer processen verdelen, en Windows op volle kracht zetten |
| `wegdek.py` | 140 | Waar ligt op de route geen asfalt: kasseien, klinkers, beton of grind volgens de kaart (`dek.json`) |
| `verteland.py` | 169 | Bossen, hagen, dorpen en kerken op het verre land, tot ruim 5 km (`verte.pts`) |
| `far.py` | 340 | Verre omgeving tot ±14 km: één lichte mesh met satellietkleur en bosreliëf, die zonder kier aansluit op het gedetailleerde terrein |
| `kaart.py` | 333 | Minimapkaart `map2d.json` uit de gebouwde GLB's plus OSM-namen en hoofdwegen |
| `buildings.py` | 785 | Huisgeometrie: gevels, ramen met kozijn, deuren, balkons, luiken, daken (zadel, schild, plat), kerken met toren |
| `europa.py` | 603 | Europese bouwkit: streek bepalen, stijl en kleur per streek, plattegrondtypes |
| `catalogus.py` | 71 | Modelkeuze uit `web3d/packs/*/catalog.json` per gebouw of object, met spreiding tegen herhaling |
| `velden.py` | 422 | Percelen en gewassen (tags, Copernicus CTY, streek) |
| `woodland.py` | 59 | Boomsoort uit OSM-tags vertalen. Onbekend blijft open voor de speler (biome.js). |
| `bronnen.py` | 195 | Optionele lokale bronnen: gebouwen (GeoJSON), boomhoogte, kaartobjecten (vectortegels), straatbeelden |
| `analyze.py` | 151 | Kleur en begroeiing uit eigen straatbeelden (OpenCV), objectklassen van vectortegels |
| `assets.py`, `models.py` | 160, 140 | CC0-materialen (ambientCG, Poly Haven) en 3D-modellen eenmalig downloaden naar de bibliotheek |
| `glb.py` | 139 | Minimale GLB-schrijver: posities, normalen, kleuren, uv, indices, instancing |
| `profiel.py` | 110 | Eén hoogteprofiel voor weg, trainer en HUD (`for_ride`). `repair_lario`: hellingscorrectie, alleen voor Domaso. |

## `web3d/`: de browser-app

| Bestand | Regels | Doet |
|---|---:|---|
| `index.html` | 837 | De pagina: navigatie, schermen, HUD, importmap voor three.js |
| `style3d.css` | | Opmaak |
| `klim.js` | 367 | Klimmen uit het hoogteprofiel halen, het klimbord midden boven in beeld (lijn, percentages per 100 m, resterende tijd), en de kleuren per helling |
| `hoogtelijnen.js` | 131 | Het hele hoogteprofiel onderin en de hellingmeter rechtsonder |
| `menu.js` | 654 | **Hoofdmenu**: routelijst, hoogteprofiel als landschap, omslagfoto, bouwen, GPX toevoegen, 'Over deze wereld' |
| `trainen.js` | 819 | **Tabblad Trainen**: workout kiezen, kaart en lijst met gebieden, voorgestelde ritten met profiel en tabel |
| `trainingbeeld.js` | 230 | De training tijdens de rit: kaart met doel en meter, blokkenbalk, aftellen, automatische rondes, ERG aan en uit, vermogen per 2% |
| `poorten.js` | 239 | De training in de wereld: poorten aan begin en eind van een blok, gekleurde lijnen langs de weg, afstandsborden |
| `osmkaart.js` | 111 | OpenStreetMap als ondergrond op een canvas, met bronvermelding |
| `ritkaart.js` | 128 | Kaart van een voorgestelde trainingsrit |
| `routekaart.js` | 297 | De hele route op een kaart (menu, klik op de minimap of toets J) |
| `vlucht.js` | 37 | Baan van de openingsvlucht over de wereld (`tests/vlucht.mjs`) |
| `rijlijn.js` | 122 | De vloeiende lijn die de fietser rijdt: plek, richting en kromming; gedempte veer en afstand voor het beeld |
| `klimkaart.js` | 95 | Kaartvlakken uit de Klimkaart (Natural Earth) en de omrekening van plek naar kaart |
| `beheer.js` | 638 | Tabbladen: Route maken (maplibre-kaart, tekenen, rondjes, klimmen, segmenten, GPX-import), Ritten, Instellingen |
| `app3d.js` | 1516 | Rijscherm: startscherm, omslagfoto maken, HUD, pauze, toetsen, demo met bochtremmen (`cornerCap`), debugpaneel, websocket naar de rit |
| `world3d.js` | 4692 | De scène: wereld laden, tegels streamen, terrein en weg, instances, fietser, camera, licht, weer, kwaliteit, screenshots. `heightAt`, `posAt`. |
| `controle.js` | 593 | Controleronde: in de demo automatisch langs relevante plekken, screenshots, metingen (stil zonder grens, rijdend met grens, kosten per onderdeel), verdachte plekken, logboek (zie HANDLEIDING §4) |
| `testronde.js` | 200 | Testronde: venster met keuzes, wereld voor wereld openen en rijden, stilstand herkennen |
| `kijken.js` | 36 | Opzij en achterom kijken zolang je een toets vasthoudt |
| `toetsen.js` | 77 | Lijst van alle sneltoetsen, voor het fietsmenu en Instellingen |
| `opmerking.js` | 136 | Opmerkingen onderweg (toets O) en het blad om beelden te beoordelen |
| `rondes.js` | 66 | De rondes over bekende klimmen in de lijst bij Vrij fietsen |
| `wegmasker.js` | 78 | Masker van zijwegen: houdt live geplaatst gras en struiken van de weg |
| `minimap.js` | 501 | Ronde minimap (toets K, zoomen met `zoomKaart`) op een 2D-canvas uit `map2d.json` |
| `gpu.js` | 917 | WebGPU-materialen in TSL: lucht, water, stam, blad, wind, bergen, oppervlak |
| `luci.js` | 172 | WebGL-licht: contactschaduw, oppervlaktedetail, nevel in de verte |
| `effecten.js` | 121 | Schuiven per effect, zonrand en lichtbundels. Zie [EFFECTEN.md](EFFECTEN.md) |
| `afwerking.js` | 3 | Lak en lantaarnglas: alleen ingevuld in het nieuwe beeld |
| `beeld.js` | 320 | **Nieuw beeld** (WebGPU; op een laptop lichter): schaduwvakken, omgevingsschaduw, gloed, nevel, kleurpalet |
| `taa.js` | 316 | Vloeiende randen: temporele anti-aliasing met opschaling (nieuw beeld) |
| `kosten.js` | 52 | Controleronde: wat scheelt het per beeld als je één onderdeel weglaat |
| `regelaar.js` | 106 | Automatische kwaliteit: tekenschaal op en neer, de rest hooguit één keer omlaag |
| `bomen.js` | 1132 | Bomen en struiken voor het nieuwe beeld: groei, blad per seizoen, drie detailniveaus |
| `gras.js` | 212 | Dicht gras langs de weg voor het nieuwe beeld |
| `puien.js` | 1446 | Winkelpuien en ingangen: etalages, opschriften, uithangborden, pictogrammen, knooppuntborden, hoogspanningslijnen |
| `verteland.js` | 230 | Tekent `verte.pts`: platte bomen en eenvoudige huizen in de verte |
| `profiel.js` | 164 | Laptop of desktop: videokaart herkennen, grenzen per stand, schaduwvakken, tempo en beeldpunten ([SNELHEID.md](SNELHEID.md)) |
| `tegelplan.js` | 39 | Welke tegels laden, in welke volgorde, en hoe ver het is |
| `wegindex.js` | 43 | Snel opzoeken of een plek op de route ligt |
| `nabijebomen.js` | 185 | Kiest per beeld en per schaduwvak welke bomen dichtbij getekend worden |
| `lagen.js` | 25 | Welk voorwerp hoort in welk schaduwvak (three.js-lagen) |
| `raster.js` | 53 | Hoogte en grondkleur van het geladen terrein, compact opgeslagen |
| `delen.js` | 18 | Dubbele texturen uit hetzelfde modelpakket samenvoegen |
| `berm.js` | 477 | Wilde berm: vlekken bloemen per seizoen, hoge pluimen, houten hek of draad |
| `logboek.js` | 146 | Fouten en soepelheid naar het logboek; wordt als eerste geladen |
| `bouwbalk.js` | 109 | Knop en paneel met de voortgang van het bouwen |
| `verte.js` | 85 | Verre bosrand in drie lagen die in de nevel oplossen |
| `karakter.js`, `karakter.json` | 75 | Kenmerken per gebied: boomgrens, sneeuw, planten per hoogte, wegdek, dieren |
| `dieren.js` | 294 | Koeienrassen, geiten, wild en vogels per gebied |
| `sfeer.js` | 570 | Ballonnen, vogels, kudde, rook, en publiek met hekken, doeken en tekst op de weg bij toppen en de finish |
| `leven.js` | 605 | Wandelaars, honden, fietsers, auto's en treinen rond de fietser. Alleen beeld, geen invloed op de rit. |
| `verkeer.js` | 511 | Verkeersregels: afstand houden, inhalen, afslaan, zijstraten, voorrang van rechts en bij haaientanden |
| `bundel.js` | 241 | Alle voertuigen in één tekenopdracht, met lichte versies voor in de verte; geparkeerde auto's |
| `bouwdoos/` | 2277 | Hekken, borden, lantaarns, kramen, caravans, tuinspullen en tegemoetkomende renners, in de speler gemaakt. Zie [BOUWDOOS.md](BOUWDOOS.md) |
| `ambient.js` | 45 | Contactschaduw in schermruimte (WebGPU, klassiek beeld) |
| `reflection.js` | 166 | Spiegeling in water met een tweede camera op lage resolutie; zoekt zelf het dichtstbijzijnde water |
| `daylight.js` | 48 | Zonnestand per plek, datum en seizoen |
| `biome.js` | 139 | Vegetatie per streek en hoogte |
| `streken.js` | 270 | Planten, struiken en graskleur per streek (gemaakt met `tools/streekdata.py`) |
| `woodland.js` | 299 | Bomen: soortkeuze, dichtbij 3D, verderop kruisvlakken |
| `undergrowth.js` | 247 | Gras, bloemen, graan en bosbodem rond de fietser, live geplaatst |
| `europa.js` | 309 | Europese planten, veldmodules en strooiobjecten |
| `vlaggen.js` | 75 | Kleuren van de vlag per land; het doek zelf maakt `vlag()` in `europa.js` |
| `lod.js` | 68 | Detail per afstand (gedeelde indexbuffers) |
| `lario.js`, `larioStops.js` | 280, 120 | Ongebruikt sinds 15.3 (de rit Domaso is eruit); kan weg |
| `rider.js` | 108 | Renner op de fiets: trappen, sturen, voeten op de pedalen |
| `renner.js` | 326 | Het lichaam met skelet, kleding inkleuren (`palet`), jaargetijden (`KLEDING`) |
| `riderExport.js`, `atelier.js`, `atelier.html` | | Fietsviewer en GLB-export van renner plus fiets |
| `audio.js` | 172 | Geluid zonder bestanden (Web Audio): wind, banden per wegdek, freewheel, vogels |
| `vendor/` | | Meegeleverde bibliotheken: three.js r187, postprocessing, N8AO, maplibre. Niet aanpassen; vervangen door een nieuwere versie mag. |
| `packs/` | | Modellen en texturen per pakket, elk met `catalog.json` en licentie. `europa/` en `lario/` hebben Python-scripts om de modellen opnieuw te maken en een viewer (`index.html`). `leven/` bevat de bewegende figuren (`maak.py`). |

## Overige mappen

| Map | Doet |
|---|---|
| `europa/` | Vier fictieve proefritten. `demo.py` en `marktdorp.py` bouwen ze opnieuw zonder netwerk. |
| `tools/` | Hulpscripts: `compress.mjs` (Meshopt), `far_tone.py` (schaduwcorrectie bergbeelden in een bestaande wereld), `woodland.py`, `mensen/` (de renners bouwen uit MakeHuman), `voertuigen/` (auto's en vrachtwagens), `asfalt.py` (platen voor het wegdek), `clouds.py`, `surfaces.py`, `detail.py`, `gebiedsbeelden.py` (beelden van de trainingsgebieden), `stijl.py` (licht en kleur van schermafbeeldingen meten) |
| `tests/` | Tests zonder internet. `run_all.py` draait ze allemaal. `test_*` = kern en bouw, `check_*` = meegeleverde werelden en pakketten, `*.mjs` = JavaScript. |
| `docs/` | Deze documentatie. `archief/` bevat oude uitgavenotities. |

## Waar moet ik zijn voor…

| Ik wil… | Kijk in |
|---|---|
| een instelling toevoegen | `app/config.py` (standaard) + `web3d/index.html` (`data-s`/`data-l`) + `web3d/beheer.js` |
| de trainer anders aansturen | `app/trainer.py`, de lus in `app/server.py` (`_rijden`) |
| de snelheidsberekening veranderen | `app/physics.py` (rit), `web3d/app3d.js` `steadyV` (demo) |
| een winkelsoort toevoegen of veranderen | `app3d/functies.py` (SOORTEN, STOEP), `web3d/puien.js` (SOORT, PICTO, ETALAGE) |
| een los 3D-model toevoegen | `web3d/packs/europa/winkels.py` (bij gebouwen) of `omgeving.py` (landschap, water, spoor) |
| tekst op spandoek of weg, plek van publiek | `SPANDOEK`, `VERF` en `plekken` in `web3d/sfeer.js` |
| een wandelaar, fietser of voertuig toevoegen | `web3d/packs/leven/maak.py`, gedrag in `web3d/leven.js` |
| een OSM-voorwerp een model geven | `app3d/omgeving.py` (VOORWERP) |
| licht, schaduw en kleur van het nieuwe beeld | `web3d/beeld.js`, `setSun()` in `web3d/world3d.js`; doelen in [STIJL.md](STIJL.md), meten met `tools/stijl.py` |
| een land met echte gebouwen toevoegen | `bronnen()` in `app3d/gebouwdata.py`, test nabootsen in `tests/nephuizen.py` |
| huizen anders laten bouwen | `app3d/buildings.py`, `app3d/europa.py`, `web3d/packs/europa/catalog.json` |
| een object of model toevoegen | `web3d/packs/<pakket>/catalog.json` + `models/` (zie [archief/VERSIE-2.md](archief/VERSIE-2.md)) |
| iets aan terrein of berm doen | `app3d/world.py` (bouw) en `heightAt` in `web3d/world3d.js` (speler) |
| licht, lucht of water | `web3d/gpu.js` (WebGPU), `web3d/luci.js` en `world3d.js` (WebGL) |
| de minimap | `app3d/kaart.py` (kaartlaag), `web3d/minimap.js` (tekenen) |
| een nieuwe databron | `app3d/bronnen.py` (lokaal) of `app3d/osm3d.py` (OSM) |
