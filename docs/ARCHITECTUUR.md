# Architectuur van Garagefiets

Dit document legt uit hoe Garagefiets in elkaar zit, welke technieken en modellen het gebruikt en **waarom** die keuzes zijn gemaakt. Lees het voordat je grote wijzigingen voorstelt. Wil je een keuze veranderen, lees dan ook [ONTWIKKELPAD.md](ONTWIKKELPAD.md#een-ander-pad-voorstellen).

Per bestand staat in [CODEKAART.md](CODEKAART.md) wat het doet.

## 1. In één oogopslag

```
                    ┌──────────────────────── Browser (Edge/Chrome, één venster) ────────────────────────┐
                    │  web3d/index.html                                                                  │
                    │   ├─ menu.js      hoofdmenu · beheer.js  Route maken · Ritten · Instellingen        │
                    │   ├─ app3d.js     startscherm, HUD, toetsen, demo, websocket naar de rit            │
                    │   └─ world3d.js   three.js-scène: tegels laden, terrein, weg, fietser, licht, kaart │
                    └───────────────▲───────────────────────────────▲───────────────────────────────────┘
                         HTTP/JSON  │                     WebSocket │ 10× per seconde: positie, vermogen…
┌───────────────────────────────────┴───────────────────────────────┴───────────────────────────────────┐
│  Python-server (FastAPI + uvicorn) op 127.0.0.1:8001, gestart door start.bat                           │
│                                                                                                        │
│  app3d/server.py  ── hoofdprogramma: serveert web3d/ als /static3d, werelden als /worlds, /api3d       │
│     └─ mount  app/server.py als /gf  ── kern: instellingen, routes, rit (trainer, fysica, wind),        │
│                                          FIT, Strava, intervals.icu                                     │
│  app3d/builder.py ── achtergronddraad: pakt bouwopdrachten uit de wachtrij (als deze pc mag bouwen)   │
│     └─ app3d/pipeline.py → osm3d → elevation → world.py (+ buildings, europa, velden, far, kaart…)    │
└───────────────────────────────────────────────▲────────────────────────────────────────────────────────┘
                                                │ bestanden
                      ┌─────────────────────────┴──────────────────────────┐
                      │  Bibliotheek (lokaal of op een NAS)                 │
                      │   settings.json   gedeelde instellingen + tokens    │
                      │   routes/<slug>/  route.gpx, meta.json, shelter.json│
                      │   worlds/<slug>/  world.json, tiles/, far.glb, …    │
                      │   rides/<id>/     ride.fit, summary.json, shots     │
                      │   assets/         gedownloade CC0-materialen        │
                      └────────────────────────────────────────────────────┘
```

Er zijn twee hoofdtaken:

1. **Bouwen** (zwaar, eenmalig per route, liefst op een pc met een snelle processor): van een GPX naar een 3D-wereld in bestanden.
2. **Rijden** (licht, realtime, ook op een laptop): de bestanden tonen en de trainer aansturen.

Die scheiding is de belangrijkste ontwerpkeuze. Alles wat duur is, gebeurt bij het bouwen. De browser doet zo weinig mogelijk rekenwerk per beeld.

## 2. Ontwerpkeuzes en waarom

| Keuze | Waarom | Wat het kost |
|---|---|---|
| **Lokaal programma, geen cloud** | Geen accounts, geen kosten, werkt in de garage zonder snel internet. Je gegevens blijven thuis. | Iedereen moet zelf installeren. Werelden bouwen vraagt internet (OSM, hoogtedata). |
| **Python-server + browser als scherm** | Python heeft de beste bibliotheken voor geodata (numpy, scipy, shapely, rasterio, OpenCV) en Bluetooth (bleak). De browser heeft WebGPU/WebGL en is overal aanwezig. Geen game-engine nodig. | Twee talen. De browser mag geen Bluetooth zelf doen, dus de trainer loopt via de server. |
| **Eén programma op één poort** (sinds 12.10) | Eerder waren er twee apps (video en 3D) met dubbele code. Eén ingang is eenvoudiger voor gebruikers en ontwikkelaars. | `app/server.py` is als sub-app onder `/gf` gemount. Daardoor bestaan er twee API-voorvoegsels (`/gf/api` en `/api3d`). |
| **Werelden als statische bestanden in tegels van 500 × 500 m** | De speler hoeft niets te berekenen, alleen te laden. Tegels laden terwijl je rijdt, dus het geheugen blijft klein. Bestanden staan op de NAS en zijn door elke computer bruikbaar. | Nieuwe bouwregels werken pas na *opnieuw bouwen*. Werelden zijn tientallen MB groot. |
| **glTF/GLB als formaat**, met Meshopt-compressie | Open standaard, three.js leest het direct, en Blender kan het openen voor controle. Meshopt halveert de grootte. | Er staan per tegel twee versies (gewoon en `.meshopt.glb`). De gewone is reserve en voor editors. |
| **Instancing** voor bomen, gras, objecten | Eén model duizenden keren tekenen in één draw-call. Nodig voor 60 fps op een Iris Xe. | Variatie moet via kleur, schaal en draaiing per instantie. |
| **Hoogte per driehoek, in Python én JavaScript gelijk** | Gras, bomen en de fietser moeten exact op het zichtbare terrein staan. Bilineaire interpolatie wijkt af van de getekende driehoeken, met zwevend gras als gevolg. | De diagonaal van het raster (r+1,c)–(r,c+1) moet in `world.py` (`h_at`) en `world3d.js` (`heightAt`) gelijk blijven. |
| **Fysica en trainer op de server** | De trainer zit via Bluetooth aan de server. De rit (en het FIT-bestand) moet doorlopen als de browser hapert of herlaadt. | De browser krijgt 10 standen per seconde en interpoleert daartussen. |
| **Demo zonder trainer in de browser** | Testen en tonen zonder hardware. | Een eenvoudige kopie van het fietsmodel in `app3d.js` (`steadyV`, `cornerCap`). |
| **Open data, geen sleutels nodig** | OSM (Overpass), AHN- en Mapterhorn-hoogtes, ESA WorldCover, Open-Meteo en BRouter werken zonder account. Wie meer wil, kan optioneel sleutels of eigen data toevoegen. | Dekking en kwaliteit verschillen per land. |
| **WebGPU met WebGL 2-terugval** | WebGPU geeft betere schaduw en materialen op moderne kaarten. WebGL 2 werkt overal. | Er zijn twee shadingpaden (`gpu.js` in TSL en `luci.js`/`world3d.js` voor WebGL). Kleuren kunnen iets verschillen. |
| **Geen bouwstap voor de browsercode** | Gewone ES-modules met een importmap. Wie de code downloadt, kan meteen lezen en aanpassen. | Geen TypeScript-controle, geen bundling. Bibliotheken staan als kopie in `web3d/vendor/`. |
| **Procedurele huizen en natuur in plaats van fotogrammetrie** | Werkt overal, licht genoeg voor een laptop, en geeft een consistente stijl. Experimenten met Mapillary-foto's, puntenwolken, Gaussian splats en Unreal (v9–v12) waren te traag, te onbetrouwbaar of te zwaar. Ze zijn in 12.10–12.12 verwijderd. | Huizen lijken op de streek. Sinds 13.2 kloppen vorm en hoogte waar open gegevens bestaan; de gevel blijft bedacht. |

## 3. Bouwen: van route naar wereld

`app3d/pipeline.build(slug)` draait in een eigen programma (`app3d/bouwproces.py`), gestart door een achtergronddraad van de server (`app3d/builder.py`). Bouwen gebeurt in `data/bouwen` op deze computer; aan het eind wisselt `neerzetten` de oude wereld in de bibliotheek om voor de nieuwe. Er kunnen meer bouwen naast elkaar lopen: `poort.py` telt apart hoeveel er gegevens ophalen (stap 1 tot en met 5, `_ophalen`) en hoeveel er rekenen (de rest, `_rekenen`). De stappen:

1. **Route inlezen** (`app/route.py`). De GPX wordt herbemonsterd op vaste afstanden. `remove_backtracks` haalt GPS-heen-en-weertjes eruit: komt de route binnen 40 m (gemeten langs de route) terug binnen 2,5 m van een eerder punt, dan valt de lus weg. Dat is een dubbele weg die anders twee keer getekend wordt.
2. **OpenStreetMap ophalen** (`osm3d.fetch_corridor`). Overpass levert alles in een corridor van ±300 m rond de route: wegen, gebouwen, landgebruik, water, bomen, heggen, objecten. Het wordt in stukken gevraagd, met wisselende servers bij fouten, en gecachet in de wereldmap. Plaatsnamen in ±4 km komen er apart bij (`fetch_places`).
   Daarna **echte gebouwen** (`gebouwdata.verzamel`): per vakje van ±450 m, de beste bron eerst (echte dakvorm, dan alleen hoogte). In `build_world` koppelt `dakvorm.voeg_samen` ze aan OSM: de vorm komt uit de meting, de functie en de naam uit OSM. Fouten in een bron houden de bouw niet tegen.
3. **Hoogte** (`dem.py`, `elevation.py`). Volgorde: eigen GeoTIFF's in `dem/` > IGN (Frankrijk, 1 m) > AHN (Nederland) > laserhoogtes van Mapterhorn (rest van Europa) > Terrarium/SRTM (±30 m, telt boomtoppen mee als grond). Bruggen en tunnels uit OSM worden rechtgetrokken, uitschieters verwijderd en het profiel glad gemaakt. Het verbeterde profiel wordt in de route teruggeschreven (`route.orig.gpx` blijft bewaard).
4. **Landgebruik aanvullen** (`landcover.py`). Waar OSM niets weet, vult ESA WorldCover (10 m, wereldwijd) bos, weide, akker, rots, sneeuw en water aan.
5. **Materialen en modellen** (`assets.py`, `models.py`). Eenmalig CC0-texturen (ambientCG) en een luchtkoepel (Poly Haven) naar `library/assets`.
6. **Wereld bouwen** (`world.py`, `build_world`). Zie hieronder. Staat er al een versie van deze wereld, dan blijven luchtfoto's die nog kloppen staan en gaan alleen gewijzigde tegels naar de bibliotheek (`hergebruik.py`).
7. **Verre omgeving** (`far.py`). Bergen tot ±14 km als één lichte mesh, met satellietkleur. Bos op het satellietbeeld krijgt 14 m reliëf (boomkruinen).
8. **Kaartlaag** (`kaart.py`). `map2d.json` voor de minimap, afgeleid uit de gebouwde geometrie zelf, zodat kaart en 3D altijd overeenkomen.
9. **Comprimeren** (`tools/compress.mjs`, alleen als Node.js aanwezig is). Meshopt-versies van de tegels.

De voortgang staat in `worlds/<slug>/status.json`. Een claim met hartslag voorkomt dat twee computers dezelfde wereld bouwen. Een bouw zonder hartslag (pc uit, crash) wordt hervat.

### Binnen `build_world`

Het hart van de bouw (ongeveer 1500 regels). De lagen, in volgorde:

- **Terrein**: een raster van 5 m (`CELL`). Langs de route ligt een **berm** van rijen op vaste afstanden van de wegrand (`VERGE_OFFS`). Die volgt het echte talud en sluit naadloos aan op het asfalt. Onder de berm zakt het grove raster weg (`HSFIX`, alleen waar de berm dekt), zodat het nooit door de weg steekt. Bij haarspeldbochten loopt de berm door tot de grens met het andere stuk weg.
- **Weg**: de route als lint met breedte, kleur, markering en wegdek per 20 m uit de dichtstbijzijnde OSM-weg. Zijwegen en kruisingen als aparte vlakken.
- **Gebouwen**: OSM-contouren, geëxtrudeerd. Hoogte uit OSM, anders uit de bebouwingsdichtheid binnen 100 m (buitengebied en dorp max. 2 lagen, stad meer). Gevels, ramen, daken en kleuren per streek (`buildings.py`, `europa.py`, `catalogus.py`).
- **Water**: één waterpeil per plas. 'Water' op een helling wordt weide. Rivieren volgen het dal.
- **Begroeiing**: bomen per soort en hoogte (`woodland.py`, `velden.py`), percelen met gewassen, heggen.
- **Objecten**: lantaarnpalen, bankjes, vangrails, reflectorpaaltjes, muurtjes, plaatsnaamborden. Een **controle** schuift alles wat op de weg staat opzij of laat het weg.
- **Uitvoer**: `world.json` (route, wegprofiel, statistiek, bouwversie) en per tegel `tiles/<x>_<z>.glb` plus `.json` (instances).

## 4. Rijden

### In de browser

- `app3d.js` beheert de toestand: startscherm, HUD, pauzemenu, toetsen, demo en de websocket naar `/gf/ws/ride/<slug>`.
- `world3d.js` beheert de scène. `loadWorld` leest `world.json` en laadt tegels rond de fietser. Per beeld (`tick`) plaatst het de camera en de fietser op de route (`posAt`), laadt of verwijdert tegels, past de kwaliteit aan (resolutie, zichtafstand, gras, schaduw) en tekent de minimap.
- **Automatische kwaliteit** (`regelaar.js`): alleen de tekenschaal gaat op en neer; in het nieuwe beeld blijft het venster daarbij op volle scherpte (`taa.js`). Gras, zicht en bomen gaan hooguit één keer omlaag en blijven dan zo. Schaduw blijft in het nieuwe beeld altijd aan. Doel: 60 fps op een Iris Xe.
- **Detail dichtbij** (`undergrowth.js`): gras, bloemen en bosbodem worden live rond de fietser geplaatst, met vaste zaden per strook, zodat ze niet verspringen.
- **Fietser** (`rider.js`, `renner.js`): één lichaam met skelet op de CUBE Attain, gebouwd met `tools/mensen`. Inverse kinematica: heupen bij het zadel, voeten op de pedalen, handen op het stuur. De kleding wordt in de app ingekleurd uit een plaat die per beeldpunt de soort stof geeft. De cadans stuurt het trappen, de afstand de wielen.
- **Rijlijn**: de fietser rijdt een vaste afstand rechts van het midden. Die is gebaseerd op de gemiddelde wegbreedte over ±40 m en wordt langzaam bijgestuurd.

### Op de server (`app/server.py`, websocket `ride`)

Tien keer per seconde:

1. Vermogen en cadans van de trainer lezen (`trainer.py`, Bluetooth FTMS via `bleak`; of `SimTrainer`).
2. Snelheid berekenen (`physics.py`): zwaartekracht, rolweerstand (wegdek × banden), luchtweerstand met tegen- en zijwind (`weather.py`, `terrain.py`), traagheid, en een maximum in bochten.
3. De helling op de nieuwe positie naar de trainer sturen. In ERG-modus (workout) gaat het doelvermogen naar de trainer. Bij een trainingsrit bepaalt de plek op de weg welk blok geldt (`training.Plan`), anders de klok.
4. Opnemen (`Recorder` in `opname.py`): elke seconde een punt, meteen ook op de schijf van deze computer, plus rondes en zones.
5. De toestand als JSON naar de browser sturen.

De rit hoort bij een `Sessie`, niet bij de verbinding met de browser. Valt die weg, dan pauzeert hij en wacht hij een kwartier (`opname.WACHT`). Na een herstart van het programma komt de stand uit het klad.

Bij stoppen of finish schrijft `fitfile.py` een FIT-bestand, eerst op deze computer en dan in de bibliotheek. Daarna volgt eventueel een upload (`strava.py`, intervals.icu via `workout.py`).

## 5. Gegevens en bestanden

| Bestand | Waar | Inhoud |
|---|---|---|
| `local.json` | `%LOCALAPPDATA%\Garagefiets\data` (of `GF_DATA`) | Instellingen van deze computer: bibliotheekmap, trainer, bouwen hier |
| `ritten/<id>/` | naast `local.json` | Ritten die nog niet in de bibliotheek staan: `klad.jsonl` (een regel per seconde) of een complete rit die wacht op de NAS. **Privé.** |
| `settings.json` | bibliotheek | Gedeelde instellingen: atleet, fietsen, wind, tokens. **Privé.** |
| `routes/<slug>/route.gpx`, `meta.json` | bibliotheek | De route en metadata |
| `routes/<slug>/shelter.json` | bibliotheek | Beschutting per 20 m (wind) |
| `routes/gebied-<id>/` | bibliotheek | Trainingsgebied: `gebied.json` (omschrijving), `net.json` (wegennet, klimmen, bouwroute) |
| `routes/<training>/rit.json` | bibliotheek | Trainingsrit: stukken weg, workout en geplande tijden. Gebruikt de wereld van zijn gebied. |
| `gebieden.json` | bibliotheek | Eigen gebieden |
| `worlds/<slug>/world.json` | bibliotheek | Route in lokale meters, wegprofiel, hoogteprofiel (`profileV2`), tegellijst, statistiek, `built.app` (bouwversie) |
| `worlds/<slug>/tiles/*.glb`, `*.json` | bibliotheek | Geometrie per tegel, instances per tegel |
| `worlds/<slug>/far.glb`, `map2d.json`, `keuzes.json` | bibliotheek | Verre omgeving, minimapkaart, verantwoording van bouwkeuzes |
| `rides/<id>/` | bibliotheek | `ride.fit`, samenvatting, screenshots. **Privé.** |

**Coördinaten**: lokale meters met de oorsprong bij de start van de route. X wijst naar het oosten, Y omhoog, Z naar het zuiden (dus noord is −Z, zoals in three.js gebruikelijk). Lengte- en breedtegraad worden met `app/route.to_local_xy` omgerekend.

Configuratie heeft altijd standaardwaarden (`LOCAL_DEFAULT`, `SHARED_DEFAULT` in `app/config.py`). Ontbrekende sleutels in oude bestanden worden aangevuld, onbekende blijven staan.

## 6. Meegeleverde werelden en pakketten

- `europa/`: drie fictieve proefritten (Veldzoom, Bergweide, Sierra) met de Europese bouwregels.
- `web3d/packs/`: modellen en texturen (renner en fiets, auto's, Europese huizen, Lario-modellen, natuur). Elk pakket heeft zijn eigen licentie, zie [THIRD_PARTY.md](../THIRD_PARTY.md).

Algemene regels (voor elke GPX) gaan voor handwerk op één plek.

## 7. Testen

`tests/run_all.py` draait alle tests zonder internet. Externe diensten worden nagebootst. Zie [CONTRIBUTING.md](../CONTRIBUTING.md#tests). De tests bewijzen dat de code werkt, niet dat het er mooi uitziet. Beoordeel visuele wijzigingen altijd met schermafbeeldingen van vaste standpunten (demo, Page Down, de fotopunten van Domaso), vóór en na.
