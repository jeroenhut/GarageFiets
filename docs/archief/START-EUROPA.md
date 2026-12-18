# Garagefiets 3D · Europa 02

Uitbreiding op Garagefiets 12.4 met Lario 2. De 3D-weergave draait in Three.js met WebGPU of WebGL 2. Zie ook [VERSIE-2.md](VERSIE-2.md) voor de nieuwe instellingen, databronnen en uitbreidingen. Domaso – Livo blijft beschikbaar met de bestaande fotopunten. De nieuwe wereldbouwer draait zonder Unreal en start geen automatische Unreal-scan.

## Begin met een proefrit

1. Pak de hele zip uit in een eigen map. Sluit de vorige versie, inclusief een eventueel op de achtergrond draaiende Garagefiets-server. Bewaar je oude programmamap totdat alles werkt.
2. Open de map `garagefiets`. Bij een eerste installatie op Windows draai je `install.bat`. Start daarna `start3d.bat` uit deze map. Als je Garagefiets al gebruikt, kun je meteen die tweede stap proberen. De eerste keer is internet nodig voor de Python-pakketten, waaronder Shapely. Bij een vroege opening van Edge kun je na het installeren herladen of zelf http://127.0.0.1:8001 openen.
3. Kies onder **Europa** een rit, klik **Fietsen** en daarna **Demo (zelf rijdend)**. De drie werelden zitten in deze download en werken na installatie zonder trainer of Mapillary-token. De demo slaat geen trainingsrit op.
4. Met **Demostart** spring je meteen naar een interessant deel, bijvoorbeeld **Buiten het dorp** op 390 m of **Bos** op 1,02 km. Zet eventueel voor vertrek **Fotostand** aan. Die vraagt meer van je videokaart. Gebruik **H** voor een leeg scherm, **S** voor een foto, **T** voor ander licht en **C** voor de camera. Laat bij haperingen Fotostand uit en automatische kwaliteit aan.

| Fictieve proefrit | Afstand | Stijging | Onderweg |
| --- | ---: | ---: | --- |
| Veldzoom | 1,83 km | 6 m | Baksteen, maïs, tarwe, bosrand |
| Bergweide | 2,03 km | 59 m | Chalets, houten balkons, naaldbos en bloemenweiden |
| Sierra | 1,98 km | 33 m | Kalkwitte huizen, wijngaarden, olijfbomen en zonnebloemen |

Deze drie ritten gebruiken ontworpen plattegronden, hoogteprofielen en gesimuleerde observaties. De coördinaten dienen voor de streekkeuze. Gebruik de voorbeeld-GPX-bestanden alleen voor virtueel fietsen.

## Je eigen route

- Klik **+ GPX importeren**, selecteer je bestand en kies **Wereld bouwen** bij de nieuwe route. Kaarten, hoogtes en eventuele beelden worden tijdens het bouwen opgehaald. Voor bestaande routes kies je **Opnieuw bouwen**. Daarmee vervang je de eerder gebouwde wereld van die route. Maak een kopie van de betreffende map in `worlds` als je die wilt bewaren. De meegeleverde Domaso-rit heeft een eigen vaste wereld.
- De Windows-startbestanden gebruiken de bestaande instellingen in `%LOCALAPPDATA%\Garagefiets\data`. De ingestelde bibliotheek, bijvoorbeeld op je NAS, wordt opnieuw gebruikt. Zet deze uitgave ook op de render-pc en start de server uit de nieuwe map. Controleer oude snelkoppelingen en automatisch starten. Een oude server kan anders een taak uit de gedeelde wachtrij oppakken.
- Blijft er **wacht op de pc** staan? Open op de bouwcomputer `start.bat`. Controleer onder **Instellingen → Deze computer** de bibliotheekmap en zet **Wachtrij automatisch afwerken** of **Video's op déze computer renderen** aan. Eén draaiende bouwcomputer is voldoende.
- Voeg voor straatbeelden desgewenst je eigen Mapillary-token toe in de instellingen van de gewone Garagefiets-app. De beeldanalyse staat los van de optie om hele foto's op gevels te plakken. Laat de experimentele fotogevels, het fotowegdek en de puntenwolk voor de eerste vergelijking uit. Ontbreken bruikbare beelden, dan blijft de wereldbouwer werken met kaartgegevens en de streek.
- Open na de bouw **Bekijk de keuzes per gebouw en perceel**. Je ziet een overzicht per gewas en bron, plus de eerste 100 gebouwen met hun plek langs de route, model, afwerking en gebruikte aanwijzingen. Klik op een modelnaam om het voorbeeld te draaien. **Alle keuzes als JSON** opent de volledige lijst, ook voor langere routes. Deze staat in `worlds/<route>/keuzes.json`.

## Hoe de wereld tot stand komt

**Bebouwing.** De bouwer kijkt langs de route naar ligging, hoogte en landgrenzen. Er zijn 14 streekprofielen en 12 gebouwtypen per profiel. Hij past de geometrie aan de plattegrond aan. Bekende OSM-kenmerken voor onder meer functie, hoogte, materiaal, kleur en dakvorm sturen de keuzes. Gebouwen binnen 150 m verlagen de kans op dezelfde combinatie van type en detail. De bouwer varieert ook vensters, luiken, dakhelling en tint. Een rijtjeswijk kan een herkenbare eenheid blijven. De schatting is geen reconstructie van individuele woningen.

**Beelden.** Voor gevels worden linker- en rechterzijde van de route apart beoordeeld, binnen 45 m langs de route. Kijkrichting, kwaliteit, zichtbare bebouwing en afstand bepalen hoe zwaar het beeld meetelt. Een foto die tweemaal voorkomt telt maar één keer per schatting. Voor het dak gebruikt de bouwer de binnenkant van de gebouwcontour op de luchtfoto. Hij filtert groene boomkruinen en donkere schaduwen uit die meting. Een opgegeven dakkleur heeft voorrang. Bij velden kan een droge vegetatietint binnen 58 m een aanwijzing geven. Een lokale fotomatch betekent dat een beeld bij de keuze is betrokken. Het bewijst niet dat juist die gevel is herkend.

**Landschap.** De vorm van het perceel stuurt de rijrichting van de aanplant. Een bekend gewas uit OSM krijgt voorrang. Voor akkers zonder invulling kan de bouwer een lokale Copernicus-gewaslaag raadplegen. Waar ook die ontbreekt, gebruikt hij de beschikbare terreinklasse, vegetatietinten en streekeigen gewassen. In bosgebieden sturen onder andere bladtype en regio de menging. De begroeiing vlak langs de rijbaan heeft meer detail. Op afstand worden velden lichter getekend. Hellingen, lage begroeiing en contactschaduw geven de omgeving diepte.

**Optionele gewaskaart.** Plaats een gegeorefereerde, enkelbands Crop Types-kaart (CTY, 10 m) als `.tif` in de map `gewassen` direct onder de ingestelde Garagefiets-bibliotheek. Kies de dekking en het jaar van je route. Bouw de wereld daarna opnieuw. De software leest lokale delen van het raster en gebruikt de herkende gewascodes per perceel. Vergelijkbare gewassen delen een visueel model. Kaarten zijn niet meegeleverd en worden niet automatisch gedownload. Zie het [Copernicus-productoverzicht](https://land.copernicus.eu/en/products/high-resolution-layer-croplands) en de [producthandleiding](https://land.copernicus.eu/en/technical-library/product-user-manual-croplands-2017-present).

## Modellen en materialen hergebruiken

Klik naast **Europa** op **Modellen en materialen** om de bibliotheek te doorzoeken. Onder `web3d/packs/europa/` staan 504 losse GLB-gebouwvarianten, 37 GLB-modellen voor landschap, tuin en straat en 24 materiaalsets met kleur, normalen en ruwheid. Een deel van de vegetatie gebruikt gekruiste vlakken met een transparantiemasker. Voor afmetingen, oriëntatie en materiaalinstellingen zie [LEESMIJ.md](web3d/packs/europa/LEESMIJ.md).

De streekkeuze en de modelregels staan in `app3d/europa.py`, de veldkeuze en beplanting in `app3d/velden.py`, de koppeling met de wereld in `app3d/world.py` en het laden en groeperen van planten in `web3d/europa.js`. De scripts `materialen.py`, `groen.py` en `huizen.py` staan bij de collectie. Gebruik ze alleen op een werkkopie, want ze schrijven de bestanden opnieuw. Test vanuit de programmamap met `python -m tests.check_europa` en `python -m tests.check_lario2` in de Garagefiets-Pythonomgeving. Voer voor de uitgebreide bouwtest in een apart proces `python tests/test_pipeline.py` uit. De test simuleert de GPU en de externe diensten.

## Bronnen en tests

- De grenslaag in `app3d/europe.json` is een Europese uitsnede van [Natural Earth, Admin 0 Countries, 1:10 miljoen](https://www.naturalearthdata.com/downloads/10m-cultural-vectors/), publiek domein. De [brongeometrie](https://raw.githubusercontent.com/nvkelso/natural-earth-vector/master/geojson/ne_10m_admin_0_countries.geojson) is vereenvoudigd en afgerond. Rond grenzen en overgangen kan de stijlkeuze afwijken.
- Kaarten voor eigen routes gebruiken onder andere [© OpenStreetMap-bijdragers, ODbL](https://www.openstreetmap.org/copyright), [Mapzen-hoogtes](https://registry.opendata.aws/terrain-tiles/) en waar beschikbaar [ESA WorldCover project 2021](https://esa-worldcover.org/en/data-access) / Contains modified Copernicus Sentinel data (2021). Voor optionele beelden gelden de bronvermeldingen van de gekozen leverancier, waaronder [Mapillary](https://www.mapillary.com/). Vermeld bij gebruik van een eigen CTY-kaart ook het product en het gekozen jaar.
- Zie ook [BRONNEN-LARIO.md](BRONNEN-LARIO.md) voor de meegeleverde route, bestaande materialen en software. De [handleiding van Domaso](START-DOMASO.md) en de [algemene uitleg](README.md) blijven beschikbaar. Oudere versienummers in die handleidingen horen bij de oorspronkelijke functionaliteit.
- De drie proefritten zijn in de browser gerenderd. Het laden van modellen, de GPX-import, de inspectietabel en de trainersimulator zijn gecontroleerd. De volledige bouwtest gebruikte nagebootste internetdiensten en een kleine testkaart voor de aparte gewastest. De snelheid op een specifieke Windows-pc en de koppeling met een fysieke trainer of live Mapillary-account zijn niet gemeten.
