# Garagefiets 12.4 · Europa 02

## Eerste rit op Windows

1. Sluit de vorige Garagefiets-server en pak het volledige spel uit in een nieuwe map. Bewaar de vorige versie. De vaste gebruikersmap met je bibliotheek en instellingen blijft in gebruik.
2. Open de map garagefiets. Gebruik bij een eerste installatie install.bat. Start daarna start3d.bat. Wacht tot de server klaar is en open zo nodig [Garagefiets 3D](http://127.0.0.1:8001). Tijdens de installatie is internet nodig.
3. Laat **Grafische weergave** op **WebGPU · automatisch** staan. Na het laden zie je de actieve renderer. Als de adapter ontbreekt of de initialisatie mislukt, schakelt het programma naar WebGL 2. Kies bij grafische problemen in het startscherm handmatig **WebGL 2 · compatibiliteit**. De browser onthoudt die keuze.
4. Kies **Domaso – Livo**, **Fietsen** en **Demo (zelf rijdend)**. Met **T** verander je het licht. Met **C** verander je de camera. Probeer ook de fictieve proefritten Veldzoom, Bergweide en Sierra. Een trainer is voor de demo niet nodig.
5. Gebruik tijdens het fietsen automatische kwaliteit. Fotostand vraagt extra rekenkracht. **F** toont de prestatiegegevens. Op systemen met een zwakke grafische chip kan de resolutie of de zichtafstand tijdens het rijden afnemen.

Eigen routes verschijnen via de bestaande GPX-import. Kies **Wereld bouwen** of **Opnieuw bouwen** voor de nieuwe modelkeuzes. Eerder gebouwde werelden worden niet automatisch overschreven. Op een gescheiden opstelling gebruik je deze versie op de bouw-pc én de fietscomputer. Bekijk na het bouwen de tabel **Bekijk de keuzes per gebouw en perceel**. De volledige lijst staat in keuzes.json in de wereldmap.

## Wat je ziet

De game tekent een 3D-omgeving in Three.js r187. De WebGPU-versie heeft eigen materiaalcode voor water, berghellingen, gewassen, lucht, avondramen, wegdek en wind. De contactschaduw is bij het bouwen berekend. Daarnaast werpt de zon echte schaduwen wanneer de kwaliteitsinstelling dat toelaat. WebGL 2 gebruikt dezelfde tegelgegevens en camera met eigen belichtingscode. De kleur en schaduwen kunnen verschillen.

Bij de Europese routebouw krijgen OSM-contouren en expliciete kenmerken zoals bouwhoogte, materiaal en dakvorm voorrang. De combinatie van streek, afmetingen, woningtype en foto-observaties stuurt de keuze uit drie uitvoeringen. De basisvorm, de galerij en het atelier variëren in gevel en verhoudingen. Dichtbij geplaatste combinaties krijgen binnen 150 meter minder gewicht. Dit laat herhaling toe bij bijvoorbeeld rijtjeshuizen. De losse modellen zijn voorbeelden van de bouwregels. De generator past de geometrie aan de werkelijke grondvorm aan.

Domaso – Livo blijft een apart ontworpen route. Het volledige profiel van 21,176 km telt na correctie 628 hoogtemeters. Van de 116 segmenten met een absolute helling boven 20% resteren er nul. Het maximum is 19,955%. De nieuwe rijlijn, het asfalt en het 3D-trainerprofiel gebruiken dezelfde hoogtes. De hoogtecorrectie beoordeelt gedeeld asfalt op de heen- en terugweg. Het blijft een schatting. De speciale begrenzing geldt uitsluitend voor deze rit. Het meegeleverde originele GPX-bestand blijft beschikbaar voor het oorspronkelijke gebruik.

## Zelf uitbreiden

| Wijziging | Bestand of map |
| --- | --- |
| Gebiedsprofielen, dakvorm en kleur | app3d/europa.py |
| Ramen, galerijen en andere geveldelen | app3d/buildings.py |
| Plaatsingsregels en gewichten | web3d/packs/europa/catalog.json |
| Modelkeuze, herhaling en fotobewijs | app3d/catalogus.py |
| Extra gegevensbronnen | app3d/bronnen.py |
| Percelen en vegetatie | app3d/velden.py |
| Materialen voor WebGPU | web3d/gpu.js |
| Beeld en belichting voor WebGL 2 | web3d/luci.js en web3d/world3d.js |
| Vereenvoudiging op afstand | web3d/lod.js en web3d/lario.js |
| Lokale aanvullingen langs Domaso | web3d/packs/lario/catalog.json |

### Een bank toevoegen aan nieuwe routes

Maak **models/parkbank.glb** onder web3d/packs/europa. Gebruik één statische mesh met één materiaal direct onder de scène, zonder extra transformaties. Werk in meters met Y omhoog, het voetpunt op de oorsprong en de voorzijde naar positieve Z. Gebruik ingebedde texturen of vertexkleuren. Voeg de volgende regel toe als object in de lijst assets in catalog.json.

```json
{
  "id": "parkbank",
  "placement": "node",
  "osm_match": {"amenity":["bench"]},
  "mapillary_match": {"veg_high":0.2},
  "weight": 1.4,
  "doubleSided": false
}
```

Bouw de route opnieuw. De catalogus wordt tijdens de bouw gelezen. Een node vereist een passende OSM-tag. Groen in een lokaal straatbeeld verhoogt hier de kans op deze bank. De instelling weight is een relatief gewicht. Gebruik garden voor een object aan een geschikte woning. De plaatsing van huizen onder houses verwijst naar de drie geprogrammeerde geveluitvoeringen. Een nieuw type gevel vraagt ook een geometriefunctie. Wie een los object in de bladerbare collectie wil opnemen, voegt tevens een regel met label, m en triangles toe aan models/index.json. Maak voor eigen uitbreidingen een kopie van je catalogus en modellen buiten de programmamap.

Bij Lario kun je een extra model in web3d/packs/lario/models zetten en in de naastgelegen catalogus als alternatief voor bijvoorbeeld Davanzale plaatsen. De waarde van placement is daar de naam van het bestaande onderdeel. Gebruik hetzelfde draaipunt en dezelfde oriëntatie. Een optionele lijst in domaso/world/observations.json kan de keuze beïnvloeden, bijvoorbeeld `[{"d":430,"tags":{"shop":"yes"},"photo":{"coverage":0.8,"built":0.45}}]`. De bouwer kijkt tot 35 m langs de route. De reeds geleverde tegels hebben deze bewerking niet nodig. Voer op een **werkkopie** vanuit de programmamap `python -m web3d.packs.lario.populate` uit om de plaatsingen en contactschaduw opnieuw te maken. Dit overschrijft de betreffende wereldbestanden. Herstart daarna de server en vernieuw zonder browsercache.

## Extra lokale bronnen

De volgende mappen zijn optioneel en staan in je ingestelde Garagefiets-bibliotheek. Gebruik beperkte uitsneden rond de route. De software downloadt deze extra datasets niet zelf. De bestaande netwerkroute voor OSM en, met eigen token, Mapillary blijft beschikbaar. Houd rekening met de gebruiksvoorwaarden en naamsvermelding van je gekozen bronnen.

| Map | Inhoud | Toepassing |
| --- | --- | --- |
| dem | GeoTIFF met terreinhoogtes in meters, bijvoorbeeld een Lombardia DTM-uitsnede | Terrein en hoogteverbetering. Controleer het verticale referentieniveau bij het combineren van bestanden. |
| gebouwen | WGS84 GeoJSON FeatureCollection met Polygon of MultiPolygon, height of height_m in meters en optioneel source | Bijvoorbeeld een voorbewerkte DBGT- of Overture-export. De verhouding tussen doorsnede en vereniging moet groter dan 55% zijn. OSM-hoogte en -verdiepingen gaan voor. |
| boomhoogte | Gegeorefereerde GeoTIFF met hoogte boven maaiveld in meters, bijvoorbeeld een lokale Meta/WRI-uitsnede | Schaal van de boommodellen. Ongeldige waarden buiten 2,5 tot 48 m worden genegeerd. |
| gewassen | Copernicus CTY in GeoTIFF | Gewaskeuze voor ongespecificeerde akkers. |
| kaartobjecten | XYZ-vectortegels in z/x/y.mvt of z/x/y.pbf, eventueel gzip | Punten met object_value, value of class, waaronder object-- en traffic_sign. Gelijksoortige objecten vlak bij elkaar worden ontdubbeld. |
| straatbeelden | Lokale foto's met een JSON-index, bijvoorbeeld een eigen export uit Panoramax of KartaView | Schatting van kleur en begroeiing. Alleen beelden binnen 20 m en met bruikbare kijkrichting tellen mee. |

Een foto-index is een JSON-lijst zoals `[{"file":"straat01.jpg","lat":46.15,"lon":9.33,"yaw":82,"pano":false}]`. Geef de kijkrichting op in graden vanaf het noorden, met de klok mee. De bestandsnaam is relatief ten opzichte van straatbeelden. Lokale beelden worden voor de analyse gebruikt. Voor directe fotogevels en fotowegdek gebruikt de bestaande aparte functie de Mapillary-dataset.

## Bestanden, prestaties en tests

De game streamt tegels van 500 m. Een buffer per groep bevat de transformaties voor herhaalde modellen. Objecten langs de komende weg krijgen voorrang. Vensterbanken, bloemen en wijnranken hebben een lichte variant voor grotere afstand. Geveldetails worden per ruimtelijke groep vereenvoudigd of verborgen. De gebouwen blijven staan. De renderers behouden tweezijdige vlakken waar de oriëntatie of een open model dat nodig maakt. Sommige wegdelen en het terrein gebruiken eenzijdige vlakken. Volledige uitschakeling van tweezijdige materialen kan open gevels en bladeren onzichtbaar maken.

De vier werelden hebben zowel gewone GLB-tegels als gecomprimeerde versies met Meshopt. De tweede set is samen circa 128 MB tegen 219 MB voor de eerste set, vóór ZIP-compressie. Dat maakt het pakket op schijf groter. Tijdens het rijden haalt de browser standaard alleen de compacte bestanden op. De gewone bestanden zijn er voor de editors, het opnieuw exporteren en als reserve. Bij het bouwen van een eigen route wordt de compressiestap uitgevoerd als Node.js beschikbaar is. De game heeft Node.js niet nodig om te rijden. De encoder, decoder en licentie zijn lokaal meegeleverd. Bij deze versie blijven de bestaande JPEG- en PNG-materialen behouden.

Voor de losse scène voer je `python export_lario.py` uit vanuit de programmamap. Daarna maakt `node tools/compress.mjs Domaso-Livo.glb` het compacte bestand. Zie SCENE.md voor de vereiste uitbreidingen. De standaardspeelwereld heeft deze export niet nodig.

Gecontroleerd in Chromium met softwarematige grafische versnelling in WebGPU en WebGL 2. De beelden zijn opnamen uit de game in fotostand. Bij de kade op 430 m daalde het door de renderer getelde aantal driehoeken in de ontwikkeltest van 2.189.302 naar 1.609.900 met schaduwkaart 2048 en zichtafstand 330 m. De aantallen variëren met begroeiing, licht en camera. De meting is geen garantie voor een bepaalde beeldsnelheid. De simulator is getest. Een echte trainer, een Windows-installatie en de prestaties op een fysieke videokaart moeten nog in de praktijk worden beoordeeld.

Voor herhaling in de Python-omgeving van Garagefiets kun je de volgende tests afzonderlijk uitvoeren.

```
python -m tests.check_lario2
python -m tests.check_europa
python -m tests.check_bronnen
python -m tests.test_core
python tests/test_pipeline.py
```

De laatste test gebruikt nagebootste internetdiensten. De lokale bronnentest gebruikt eigen kleine testbestanden. Geen van beide bewijst dat alle externe diensten voor een specifieke route gegevens hebben.
