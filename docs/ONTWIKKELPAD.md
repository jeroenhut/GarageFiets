# Ontwikkelpad (roadmap)

Waar Garagefiets naartoe gaat, wat de volgende stappen zijn, en hoe je een ander pad voorstelt.

**Dit pad is een voorstel, geen wet.** Vind jij (mens of AI-model) dat iets anders moet, zeg het. Leg dan wel uit **waarom**, op de manier die onderaan staat.

## 1. Doel

> Een gratis, lokale fiets-app waarmee je elke route ter wereld op je trainer kunt fietsen, in een wereld die er goed genoeg uitziet om je onderweg te laten kijken, en die vloeiend draait op een gewone laptop.

Het beeld dat we nastreven: een gestileerde maar geloofwaardige wereld uit kaartdata, in warm middaglicht ([STIJL.md](STIJL.md); eerder was **Biketerra** het voorbeeld), met de trainingsfuncties van **ROUVY** en **Zwift** (echte helling, workouts, FIT, uploads).

## 2. Uitgangspunten

Deze principes wegen zwaar. Wie er een wil veranderen, moet dat extra goed onderbouwen.

1. **Werkt lokaal en zonder account.** Internet is alleen nodig voor het bouwen van een wereld en voor optionele uploads.
2. **Vloeiend op een laptop.** Doel op een Intel Iris Xe: gelijkmatig 30 beelden in het nieuwe beeld of 60 in het klassieke. Gelijkmatig gaat voor hoog. Zwaar rekenwerk hoort bij het bouwen, niet bij het rijden.
3. **Training gaat voor beeld.** Helling, weerstand, ritopname en FIT mogen nooit kapotgaan door een visuele verbetering.
4. **Algemene regels gaan voor handwerk.** Een verbetering moet werken voor elke GPX, niet alleen voor de meegeleverde routes. Handwerk is een referentie, geen sjabloon.
5. **Echte data waar die er is, herkenbare schatting waar die ontbreekt.** Een OSM-tag gaat voor een aanname. Een aanname is in `keuzes.json` terug te vinden.
6. **Eenvoud.** Liever minder code die iedereen snapt dan een slimme constructie. Geen bouwstap voor de browsercode, geen zware frameworks.
7. **Open data en open licenties.** Alles wat meegeleverd wordt, moet vrij te verspreiden zijn (zie [THIRD_PARTY.md](../THIRD_PARTY.md)).

## 3. Volgende stappen

Vernieuwd op 29 december 2026, na een beoordeling door ChatGPT. Wat klaar is staat in de [CHANGELOG](../CHANGELOG.md), niet hier. De volgorde is een voorstel; de eigenaar beslist.

| Kopje | Betekenis |
|---|---|
| **Nu** | Hooguit drie dingen |
| **Wacht op praktijkproef** | Gebouwd en automatisch getest, nog niet gezien op echte apparatuur |
| **Hierna** | De volgende stappen, op volgorde |
| **Later** | Goede richting, nog geen plek |
| **Onderzoek** | Pas doen als een meting of proef laat zien dat het helpt |

**Mijlpaal 16.0: Garagefiets als gewone indoorfietsapp voor elke dag.** Af als een rit van twee uur op de laptop goed verloopt, ook als hij warm is; de trainer doet wat je verwacht; training en vrij fietsen allebei werken; ritten altijd bewaard en geüpload worden; en alle 27 trainingsgebieden gebouwd en één keer nagelopen zijn. Nieuwe dingen die daar niet aan bijdragen, wachten.

**Bij elke stap hoort onderhoud**: haal het stuk code waar je aan werkt uit de grote bestanden (zie C), en leg elke gevonden fout vast in een test. Geen aparte grote verbouwing.

### Nu

1. **Meten op de laptop in de garage**: één Controleronde in het nieuwe beeld, met de lader en de tv eraan. `LEESMIJ.md` laat zien of 30 beelden lukt en wat het meeste kost.
2. **Het beeld op de laptop bijstellen** op die meting, en kiezen of het nieuwe beeld daar de standaard wordt. Eerst wat je van dichtbij ziet: weg, berm, huizen en bomen binnen 60 meter. Het klassieke beeld blijft als terugval.
3. **Eerste ritten met de KICKR** op 15.20.2 of nieuwer, en oplossen wat daar uitkomt.

### Wacht op praktijkproef

- [ ] **Trainer**: loslaten onder 45 en opbouwen vanaf 55 omwentelingen (`erg.py`), vast vermogen, vanzelf opnieuw verbinden, ERG in een hele training.
- [ ] **Energiereserve** met een echt intervals.icu-account.
- [ ] **Schaduw op de laptop**: is de grens tussen de twee schaduwkaarten op 18 meter te zien tijdens het rijden?
- [ ] **Een gebied opnieuw bouwen** met de huidige versie: sluit de ronde bij een training van 90 minuten, kloppen laserhoogtes en verre heuvels, loopt de nachtbouw goed af?
- [ ] **Wegvallende NAS** tijdens een rit en tijdens een bouw.
- [ ] **Installeren en bijwerken** op een schone Windows-pc (install.bat, start.bat, bijwerken via de bibliotheek).

### Hierna

#### Gevonden in de testronde van 30 december (pc, 38 werelden, 760 plekken; laptop volgt)

Zonder opnieuw bouwen:

- [ ] **Verte ontbreekt** in Loire, Tourmalet, Sierra Nevada en Grossglockner: `Huizen.huis` in `verteland.js` rekent op drie muurkleuren, `karakter.json` geeft er daar twee.
- [ ] **Dranghekken op de weg** bij de finish: dwars over de weg op Mallorca, een los paneel op de rijbaan in de Vlaamse Ardennen en op de Utrechtse Heuvelrug.
- [ ] **Bloesem in de zomer**: de meidoorn bloeit in elke wereld de hele zomer wit (`bomen.js`), ook aan de Middellandse Zee. Hoge roze lupines staan bijna overal.
- [ ] **Wandelaar op de rijbaan** waar de stoep bij een zijweg ophoudt (Zuid-Limburg, km 91,2). Wandelaars zijn van dichtbij hoekig.
- [ ] **Geheugen**: gemiddeld 0,8 GB aan texturen in beeld. Negen foto's van de bergen (`far_*.jpg`) zijn samen 200 MB, de hoekschaduw 64 MB, twee vellen van de renner 45 MB.
- [ ] **De processor is op de pc de rem** (samenhang met de tijd per beeld 0,9), door het aantal tekenopdrachten: verre aankleding gemiddeld 242, losse tegelonderdelen 133.

Gezien op foto's van de laptop (nieuw beeld, laptopstand, schermvullend op de tv; na te lopen met `overzicht.zip` van de laptop):

- [ ] **Bleek gras op de laptop, eerst doen.** De pollen zijn bijna wit en blijven licht in de schaduw van bomen en onder een dak (VAM-berg, Ardennen, Alpe d'Huez). Op de pc is hetzelfde gras goed. Zoek in wat de laptopstand anders doet (lichte pluk vanaf `VER` in `gras.js`, schaduwkaarten tot 18 en 150 m).
- [ ] **Bladeren in hagen veel te groot** (Ardennen km 0,15 en verder), en **lange groene strepen in boomkronen**: takken met blad die je precies van opzij ziet.
- [ ] **Bloemen zijn platte schijfjes** die boven het gras zweven (madelief, oranje bloemen in Calpe). Hoge bloemen zijn te groot en allemaal gelijk.
- [ ] **Gesnoeide heggen met bolletjes** lijken speelgoed, en lopen op een helling in losse blokken als een trap naar beneden.
- [ ] **Geheugen op de laptop**: 6,8 tot 7,1 van 7,7 GB bezet, videokaart 2,1 tot 2,3 GB, laagste vrije ruimte 0,6 GB. Liep in tweeënhalf uur niet verder op. Volgorde: eerst de grootste texturen halveren op de laptop (bergfoto's, renner, slijtage van de weg), daarna pas KTX2.
- [ ] **Snelheid op de laptop**: 45 tot 56 beelden per seconde vlak na de start van een wereld; de videokaart is de rem (93 tot 100%), de processor niet (14 tot 54%). Er lijkt ruimte boven de 30.
- [ ] **Grootte van het venster** in `overzicht.zip` zetten; nu staat er alleen de grootte van het scherm in.

Met opnieuw bouwen:

- [ ] **Onmogelijke hellingen in gebieden, eerst doen.** In 12 van de 27 gebieden is een stuk van 50 m steiler dan 22%: Nijmegen 52%, Stelvio 37%, Domaso 36%, Dolomieten 33%, Gardameer en Alpe d'Huez 32%. Losse routes gaan door `elevation.refine` (pieken eruit, hooguit `MAX_GRADE`), `Graaf.hoogtes` in `gebied.py` niet. De trainer krijgt hiervan hooguit 20%, maar klimmen, trainingskeuze en beeld kloppen niet.
- [ ] **Stromend water**: een rivier die niet vlak ligt, krijgt geen wateroppervlak maar alleen een kleur op de grond (`Omgeving.water`: "een bergrivier houdt de oude weergave"). Daardoor staat de Livo in Domaso droog (witte bedding, 30 december, op verzoek van de eigenaar), kruipt de rivier als blauwe zigzag de helling op bij Roche-aux-Faucons en Haussire, en ligt er blauwe verf in het gras bij Nice (km 2,7 en 3,4). Maak een echt wateroppervlak langs de hartlijn dat alleen daalt, in een bedding lager dan de oevers, met kademuren van steen in plaats van baksteen in Italië. Zie ook *Water loopt nooit omhoog* bij stap 1.
- [ ] **De oever van een dorp aan een meer: kade in plaats van berm** (Domaso, 30 december, met foto's van de eigenaar; eerder ook op 25 december gemeld). `Omgeving.water` kiest pas voor een kade als een flink deel van de **hele** oever bebouwd is. Bij het Comomeer is dat nooit zo, dus krijgt ook het dorp een grasberm en een groene bult waar de haven hoort. Beoordeel de oever per stuk van ongeveer 25 m: ligt de weg of een gevel dichtbij, dan een lage kademuur van natuursteen, daarop een stoep van rode of bruine steen met een hekje, bankjes en lantaarns, zonder gras. Haven: kademuur in het water met bootjes (`leisure=marina`, `man_made=pier`).
- [ ] **De weg langs de haven van Domaso klimt 6 meter (7,8%, km 0,6) en is in het echt vlak.** De hoogtemeting pakt daar vermoedelijk de gevels of de kade. Een weg vlak langs stilstaand water hoort bijna waterpas te blijven. Hierdoor staan de huizen ook op een hoge blinde muur met kelderraampjes.
- [ ] **Italiaans dorp aan het water**: smalle gevels tegen elkaar in wit, crème, oker en zachtroze (nu veel dezelfde okergele muren), houten luiken, balkons met een dun ijzeren hek, bogen op de begane grond, en grote parasoldennen langs de boulevard in plaats van één loofboom.
- [ ] **Meer in twee kleuren**: het Comomeer is dichtbij lichtgroen en verderop blauw, met een gekartelde grens ertussen; de haven is weer donker. Eén kleur en een zachte overgang.
- [ ] **Zuiden te groen**: de berm heeft in alle 38 werelden bijna dezelfde kleur (tint 65 tot 76 graden), ook op Tenerife en bij Calpe.
- [ ] **Stenen in muren te groot of uitgerekt**: het gebouw bij de start in de Ardennen lijkt een schaalmodel, de keermuur in Alpe d'Huez heeft stenen die veel hoger dan breed zijn.
- [ ] **Huizen passen niet bij de streek of de helling**: houten planken in de Vlaamse Ardennen, een lange bakstenen muur met kaal dak in Alpe d'Huez, een kerk met twee torens van verschillende steen waar de heuvel voor de gevel langs loopt, een schuurtje als een torentje vlak op de weg, en een raam op straathoogte omdat het huis te diep in de helling staat (Zarlardinge).
- [ ] **Parkeergarage** is een kale, donkere stellage, in minstens tien werelden.
- [ ] **Zijweg op een helling** wordt een bult asfalt (Nice km 10,9, Rosier km 16,6).
- [ ] **Wegdek verspringt in blokken** van klinkers, beton en asfalt, en rode stroken houden recht op bij een kruising (Zuid-Limburg km 12,8 en 16,3).
- [ ] **Keermuur hangt halverwege de helling** of zakt in de grond (Nice km 7,0 en 112,4).
- [ ] **Kantlijn maakt een haak** waar de breedte verandert (Zuid-Limburg km 20,4 en 91,2).

#### Korte termijn · Meer uit de kaart halen

Direct na het bijstellen van de laptop. Wat er al is, wat ontbreekt en hoe vaak iets op de kaart staat: [OSM.md](OSM.md). Vuistregel: **kaart waar het erop staat, anders een schatting per streek**. Stap 2 tot en met 4 in één versie, dan hoeven de werelden maar één keer opnieuw gebouwd te worden. Op volgorde:

1. [ ] **Tellen in alle werelden** wat er op de kaart staat, wat we ophalen en wat er in de wereld terechtkomt. Kan uit de bewaarde `osm3d.json`, zonder internet. Vier gebieden zijn al geteld; de Alpen, Italië, Spanje en Vlaanderen nog niet. Wat bijna nergens staat, valt af.
2. [ ] **De weg zelf, als één dwarsprofiel per wegstuk**: rijbaan, stroken, fietsstrook, stoeprand en stoep, links en rechts apart. Eerst zebrapaden alleen waar ze horen, dan strepen (`lane_markings`, `lanes`), stoep per kant (`sidewalk`) en een streep bij `stop` en `give_way`.
3. [ ] **De eerste vijf meter ernaast**: taluds, holle wegen en dijken uit de **hoogtemetingen** (`embankment` en `cutting` zijn in vier gebieden nergens ingevuld), en rots, kliffen en puinhellingen uit de kaart. Proefplekken: een holle weg in Zuid-Limburg en de weg Domaso-Livo.
4. [ ] **Slecht wegdek zie je ook**: `smoothness` telt al mee in de weerstand, maar niet in het beeld. Herstelde stukken en scheuren waar de trainer ook zwaarder loopt.
5. [ ] **Herkenningspunten in de verte**: kerktoren, molen, mast, kasteel en skilift als licht model langer zichtbaar dan gewone huizen. Eerst op de laptop meten.
6. [ ] **Plekken die nog ontbreken**: kasteel met een eigen vorm, vuurtoren, stadspoort en stadsmuur, fort, stadion, waterval, steengroeve, bergpas met naam en hoogte, parkeerterrein, jachthaven.
7. [ ] **Verkeer rijdt naar de maximumsnelheid** (`maxspeed`, in Nederland bijna overal bekend).

- [ ] Los hiervan, zonder opnieuw bouwen: **Minimap laat een deel leeg** (Arco in het Gardameer, 30 december). Uitgezoomd is alles buiten de strook langs de route grijs en houden hoofdwegen ineens op, want `map2d.json` (`kaart.py`) komt uit de kaartgegevens van die strook. Haal voor de verte een lichte laag op: hoofdwegen, water, bos en plaatsen, zonder gebouwen en kleine straten. Let op de grootte van het bestand bij grote gebieden.

#### Stap 1 · Geloofwaardige wegen en overgangen

Naar voren gehaald. Hiervoor moeten gebieden opnieuw gebouwd worden; dan is het zonde om eerst alle 27 te bouwen. Zet de versie in [`wijzigingen.py`](../app3d/wijzigingen.py); dan bouwt de app alleen wat nodig is. Op volgorde:

- [ ] **Populaire wegen eerst in een gebied**. Niet uit de heatmap van Strava: die mag alleen gebruikt worden om OpenStreetMap te verbeteren, en automatisch ophalen is verboden (nagezocht 30 december). Wel: een GPX per gebied met wegen die er **in elk geval** in moeten (zelf getekend in de routemaker van Strava of een andere; niet in de repo), fietsroutes uit OpenStreetMap (`route=bicycle`) en eigen ritten als extra gewicht in `kies_net` (`gebied.py`), en de bekende klimmen die er al zijn.
- [ ] **De Harz terug als gebied** (wens van de eigenaar, 30 december). De vier kleine gebieden (Lautenthal, Altenau, Brocken, Bad Sachsa) vielen weg in 15.13 en kregen geen opvolger. Hij leverde een lijn: midden ongeveer 51.796, 10.594, 48 km van west naar oost en 26 km van noord naar zuid, ongeveer 235 km verschillende weg, van Goslar, Hahnenklee en Altenau tot de Brocken en Wernigerode. Alles daarvan **in elk geval** erin, zelfde manier als het Comomeer. Dat is twee keer zoveel weg als het grootste gebied: eerst bouwtijd, geheugen en bestandsgrootte meten, en anders splitsen in west en oost. Kort en steil ontbreekt bijna (1 km boven 9%). De lijn staat niet in de repo.
- [ ] **Veluwezoom en de Eifel terug als gebied** (wens van de eigenaar, 30 december). Veluwezoom samen met Arnhem en Doorwerth: midden ongeveer 52.005, 5.90, straal ongeveer 13 km (Posbank, Zijpenberg, Emmapiramide, Italiaanseweg). Eifel rond de Rursee: midden 50.63, 6.40, straal ongeveer 12 km (Heimbach, Nideggen, Schmidt, Einruhr). De klimmen staan nog in `gebieden_oud.json`.
- [ ] **Losse werelden van rondes opruimen** (30 december). Camerig en Vaalserberg, De grote ronde van Zuid-Limburg en De Vlaamse finale lopen al door hun gebied, maar hun oude losse wereld staat er nog naast. Bied aan om zo'n losse wereld weg te halen (route en wereld, met bevestiging) en sla hem over bij de testronde en bij *Alle gebieden bouwen*.
- [ ] **Groter Comomeer** (wens van de eigenaar, 30 december; nog niet beginnen). Het gebied `domaso` wordt zo groot als de lijn die hij aanleverde: midden ongeveer 46.226, 9.408, straal 17 km, ongeveer 140 km verschillende weg (nu 9,5 km en 80 km). Loopt van Domaso naar het noorden tot 46.333 (Valchiavenna), naar het oosten tot 9.575 (Valtellina) en de bergwegen ten westen van het meer. Die wegen horen er **in elk geval** in; daarvoor moet een gebied verplichte wegen kunnen hebben. De app vult aan met wegen voor een **goede mix van trainingen**: vlak voor duur en tempo, korte en middellange klimmen naast de lange, en lussen in plaats van heen en terug. Reken voor het bouwen na of elk soort training uit `training.py` er past. De losse wereld `domaso-livo-2` gaat hierin op: de route blijft als ronde door het gebied, de losse wereld verdwijnt pas als de nieuwe bekeken en goed is. De lijn zelf staat niet in de repo, want er zit een verwijzing naar zijn Strava-account in.
- [ ] **Kruispunten en zijwegen**: vorm, stoepranden, markering en hoogte. Herstel de startboog op de kruising bij Groesbeek (punt 1) en scheve zijwegen op hellingen bij Domaso (35) en Groesbeek (4). Koppel op een helling de linker- en rechterrand aan het midden. Bekijk hoe [osm2streets](https://github.com/a-b-street/osm2streets) (Apache-2.0) de wegranden laat snijden (`geometry/general_case.rs`).
- [ ] **Gevonden in de Vlaamse finale** (pc, 29 december, 15.20.3 en ouder): stoep die aan het eind boven de grond zweeft (km 28,0), kaal plein in plaats van een zijweg bij de overweg (km 9,65), lichtgrijze grond die in gras overloopt (km 32,6), bleek gras zonder sprieten naast de weg (km 0,96).
- [ ] **Berm, stoep, oprit, tuin en gevel** op elkaar laten aansluiten. Houd de toegang vrij, onderbreek heggen bij opritten en vul gladde grasvelden met onderdelen uit de [bouwdoos](BOUWDOOS.md).
- [ ] **Water loopt nooit omhoog**: laat een beek of rivier stroomafwaarts alleen dalen of gelijk blijven, zoals [OSM2World](https://github.com/tordanik/OSM2World) (MIT) voorschrijft. Nu volgt stromend water in [`world.py`](../app3d/world.py) gewoon het terrein. Testplek: de beek bij Rosier (10).
- [ ] **Daarna een proef met de [BGT](https://api.pdok.nl/lv/bgt/ogc/v1)** (PDOK, CC0) in Groesbeek: de echte vorm van rijbaan, stoep, berm, inrit en sloot. Eerst de algemene regels voor heel Europa, anders wordt het verschil met Nederland te groot. Tweede plek: een gebied dat de eigenaar goed kent, Haren of de VAM-berg.

#### Stap 2 · Trainingen die vanzelf passen

- [ ] **De training van vandaag** uit intervals.icu klaarzetten in een gebied dat al gebouwd is, met een voorstel welk gebied het beste past.
- [ ] **Na de rit gepland tegen gereden**, per blok en per klim, met vermogen en hartslag. Stel de voorspelde klimtijd daarop bij.
- [ ] **Niet steeds dezelfde wegen**: geef bij gelijkwaardige rondes voorrang aan wegen en rijrichtingen die de fietser minder kort geleden reed. Houd duur, blokken en toegestane rijrichting leidend. Werkt ook zonder ritgeschiedenis.
- [ ] **Haal je de top?** Vergelijk op een klim de energiereserve met de tijd tot de top, en zeg het als hij eerder leeg is. Erbij zetten dat het een schatting is.
- [ ] **Hartslagdrift** na rustige ritten vanaf 40 minuten, zoals intervals.icu dat doet. Bij intervallen niet tonen. Verdere statistiek laten we aan intervals.icu.

#### Stap 3 · Vrij fietsen

Op verzoek van de eigenaar uitgesteld (29 december) tot de laptop goed is. Er ligt een concept op de tak `vrij-fietsen-concept` in de werkmap van Claude, niet op GitHub. Het werkte in een eerste proefrit en is niet af. In deze volgorde, zodat het ook zonder de Click bruikbaar is:

- [ ] Kies bij een kruising in een trainingsgebied zelf waar je heen gaat, met toetsen of een knop in beeld. Toon wat er komt: een klim, een vlakke weg of een plaats. [`bijsturen.py`](../app/bijsturen.py) en `anderePlannen` in [`world3d.js`](../web3d/world3d.js) kunnen de route tijdens de rit al veranderen.
- [ ] Neem de afslagregels van [Incyclist Services](https://github.com/incyclist/services) (MIT) als voorbeeld: links, flauw rechts, scherp links, rotonde. Kiest de fietser niets, dan blijft hij op dezelfde weg of straatnaam. Reken de volgende kruising steeds vooruit uit.
- [ ] Stel een terugweg voor die past bij de tijd die je nog hebt.
- [ ] Bewaar elke gekozen afslag met `bewaar_route` in [`opname.py`](../app/opname.py), zodat ook een vrije rit na een herstart verdergaat.
- [ ] **De Zwift Click v2** op het stuur; die heeft de eigenaar. Het zijn twee apparaatjes. De linkerhelft zit bij Zwift op slot en stopt na ongeveer een minuut, tenzij de Zwift-app hem korter dan een dag geleden heeft vrijgegeven. Dat slot laten we met rust. De rechterhelft werkt volgens [andere makers](https://github.com/mighelone/smart-trainer/issues/91) altijd: Z is links, A is rechts, Y is rechtdoor en B is terug. Hij valt na een minuut zonder knopdruk in slaap. Houd de toetsen als terugval.

### Later

- [ ] **Testronde met wisselende omstandigheden** (idee van de eigenaar, uitgewerkt door ChatGPT). Eerst één proef: dezelfde plek in de zon en in de late middag, in de volgorde A, B, B, A, op twee plekken in één wereld. Pas uitbreiden met weer, snelheid, seizoen en profielen als dezelfde meting twee keer hetzelfde geeft. Wacht op een eerste ronde op de pc en op de laptop.
- [ ] **Bestaande fietsroutes en knooppunten rijden** (`route=bicycle`, `rcn_ref`; idee van ChatGPT): een knooppuntenroute volgen of een bekende route kiezen als rit. Past bij vrij fietsen.
- [ ] **Testronde kiest zelf zware plekken** uit de kaart (dichte stad, bos, groot kruispunt, langs het water, tunnel), naast een paar vaste plekken om versies te vergelijken.
- [ ] **Overzicht van de testronde sorteren op wat je merkt**: eerst mislukt, dan haperingen, dan tijd op tempo, dan pas beelden per seconde.
- [ ] **Mensen en landschap**: wandelaars op het niveau van de renner (`tools/mensen`), gevarieerder publiek en verkeer, ruggen op geploegde akkers, stoepranden met schaduw.
- [ ] **Wat vanaf de fiets opvalt**: groene rechthoeken op gras, bergen in droge streken (Sierra) te vaag, gewassen tot tegen schuren, variatie in onderhoud van dorpen, kerken met hun echte vorm, alle wegen binnen een straal en niet alleen langs de route.
- [ ] De open punten in [STIJL.md](STIJL.md) hoofdstuk 3, na beelden van de eigenaar.
- [ ] **Rijden tegen jezelf**: een eerdere rit als tegenstander, en je eigen geschiedenis per klim.
- [ ] Klimmen vergelijken met de Klimkaart en de regels voor het wegennet daarop bijstellen.
- [ ] Een stabiele uitgave naast een ontwikkelversie, vanaf 16.0.
- [ ] Een Engelse vertaling van de interface. Linux en macOS als iemand erom vraagt.
- [ ] Samen fietsen op het lokale netwerk, en werelden delen met de juiste OSM-vermelding. Geen online multiplayer: dat vraagt servers en accounts, en raakt uitgangspunt 1.
- [ ] Klein: elke bouw in een eigen versiemap, zodat je tijdens een rit in de oude versie blijft als de pc net een nieuwe neerzet. En de hoekschaduw in het WebGL-beeld (N8AO), die sinds three.js r187 niet meer laadt; alleen oudere computers zonder WebGPU merken het.

### Onderzoek

| Idee | Pas doen als |
|---|---|
| Bomen in de verte als plaatje ([three-impostor](https://github.com/richardmonette/three-impostor)) of eerder eenvoudig | bos op de laptop duidelijk trager is |
| Materialen op de computer zelf bewaren in plaats van op de NAS | de eerste keer laden op de laptop lang duurt. Op de pc duurt dat na het starten 12 tot 23 seconden, daarna 1 tot 3. Het meeste zit in *Wegdek, muren en modellen* |
| KTX2-texturen | videogeheugen de rem blijkt; op 30 december stond er op de pc gemiddeld 0,8 GB aan texturen in beeld, dus de winst is groter dan eerst gedacht. Proef van 28 december met alleen de vaste texturen: van 216 naar ongeveer 54 MB op de videokaart, maar bestanden in goede kwaliteit van 14 naar ongeveer 52 MB |
| Tegels in kleinere stappen verwerken, verre wereld in stappen laden | het logboek haperingen bij het laden laat zien ([SNELHEID.md](SNELHEID.md)) |
| Terrein in de verte lichter | de videokaart op driehoeken vastloopt. In een open testgebied was het 15%, dus de winst is klein |
| De pc tekent, de laptop toont het (Sunshine en Moonlight) | de laptop het zelf niet haalt. De wifi in de garage haalt pieken van ruim 100 Mbps. Een GTX 1060 van de eigenaar kan alleen in een desktop in de garage. De trainer blijft aan de laptop; daar is een koppeling voor nodig |
| Minder taken tegelijk klaarzetten in [`Ploeg.verdeel`](../app3d/ploeg.py) | bouwen te veel geheugen gebruikt |
| Vertrekken terwijl de rest nog wordt gebouwd ([voorstel](VOORSTEL-VERTREKKEN-TIJDENS-BOUWEN.md)) | wachten bij nieuwe eigen routes echt hindert. Het is een grote verbouwing |

**Voorlopig niet**: meer trainingsgebieden (eerst de huidige 27 goed), duizenden nieuwe gebouwmodellen (eerst de bestaande beter plaatsen), een andere engine.

### Andere open projecten

Code bekeken op 28 december 2026 (lijst van ChatGPT, nagelopen door Claude). We schrijven regels na in onze eigen code en vermelden de bron in [THIRD_PARTY.md](../THIRD_PARTY.md) zodra er iets van in zit.

| Project | Besluit | Waarom |
|---|---|---|
| Incyclist | **Gebruikt** in 15.18, verder bij stap 3 | Trainer, afslagen en stuurknoppen zijn goed uitgewerkt |
| OSM2World | **Gebruiken** bij stap 1 | Regel voor stromend water. Later ook kaartobjecten die wij niet lezen: vlaggenmasten, reclamezuilen, stadsmuren, trams, bergkruisen |
| osm2streets | Leren bij stap 1 | Kort en leesbaar, maar in Rust en met een koppeling die nog kan veranderen |
| meshoptimizer | Gebruiken we al | De compressie. Vereenvoudigen van terrein levert te weinig op (gemeten bij 15.18) |
| GoldenCheetah | Rekenwijze gebruikt, 15.18 | Alleen de energiereserve; andere analyse staat in intervals.icu |
| KTX2 / Basis Universal | Eerst meten | Zie Onderzoek |
| Straight Skeleton | Later | Klein genoeg voor L- en U-vormige daken zonder gemeten vorm |
| PyOsmium | Alleen als Overpass vaak uitvalt | Leest in een proef 11 MB per seconde; een groot landbestand kost dan minuten per keer en er zijn bestanden van meerdere landen nodig. Een gebied wordt nu maar een keer opgehaald |
| PMTiles | Niet nu | De techniek is klein en past bij MapLibre, maar iemand moet de kaarttegels per gebied maken. Zonder internet tekent de app al een eigen kaart |
| 3dfier | Niet inbouwen | Een eigen hoogteregel per soort vlak hebben we al voor vlak water en wegen |
| EZ-Tree | Niet nu | Eigen bomen bestaan al en meer varianten kosten meer tekenopdrachten |
| PyCycling | Niet nodig | Incyclist doet hetzelfde uitgebreider |

### C. Code en onderhoud

Niet als los project, maar steeds het deel waar een stap toch aan werkt.

- [ ] **`app3d/world.py` opsplitsen** (2050 regels). Het tekenen van gebouwen staat sinds 15.21 los (`pandtekenen.py`). Verder bij stap 1 met de wegen. Eerst tests per deel, dan splitsen.
- [ ] **`web3d/world3d.js` opsplitsen** (4692 regels en groeiend). Begin met kwaliteit en meten (`maakRegelaar`, `meting`, `kosten`) bij het bijstellen op de laptop; daarna terrein, weg en camera.
- [ ] **De trainerbesturing los van de ritlus** in [`server.py`](../app/server.py), bij stap 2. `erg.py` is het begin.
- [ ] **Visuele regressietest**: vaste standpunten automatisch fotograferen en vergelijken met referentiebeelden.
- [ ] **Eén API-voorvoegsel**: `/gf/api` en `/api3d` samenvoegen tot `/api`.
- [ ] **Type-aanduidingen**: JSDoc-types in de JavaScript en `mypy` op `app/`.
- [ ] **Twee shadingpaden** (WebGPU en WebGL) zo veel mogelijk dezelfde parameters laten delen.
- [ ] **Repository klein houden**: gebouwde werelden horen niet in de Git-historie. Zie [CONTRIBUTING.md](../CONTRIBUTING.md#grote-bestanden).

## 4. Wat bewust níet (meer) wordt gedaan

Dit is geprobeerd en weer weggehaald. Komt iemand met een nieuw idee in deze richting, dan graag uitleggen wat er nu anders is.

| Wat | Waarom gestopt |
|---|---|
| Video uit Mapillary-straatbeelden (v2–v12.3) | Wisselende dekking, beeldsprongen, zware AI op de pc nodig, en geen vrijheid van camera of weer |
| Fotogevels en fotowegdek uit Mapillary (v9.1–v10.8) | Vaak wazig of van een ander gebouw |
| Puntenwolk en Gaussian splats (v9.4–v12) | Zwaar om te bouwen, onrustig beeld, te traag op de laptop |
| Unreal Engine-versie (v10) | Te zwaar en te omslachtig om te bouwen en te installeren. De browser haalt met WebGPU genoeg kwaliteit. |
| Gescande boommodellen met honderdduizenden driehoeken (v10.6) | Onbruikbaar traag |

## 5. Een ander pad voorstellen

Iedereen mag voorstellen om het anders te doen: een andere techniek, een andere volgorde of een ander doel. Dat geldt voor mensen en voor AI-modellen. Het enige wat we vragen: **leg uit waarom.**

Een voorstel (in een GitHub-issue of in de beschrijving van een pull request) bevat:

1. **Wat** je anders wilt doen, in één of twee zinnen.
2. **Waarom**: welk probleem lost het op? Liefst met bewijs, zoals een schermafbeelding, een meting (fps, bouwtijd, MB) of een foutmelding.
3. **Welk uitgangspunt of welke eerdere keuze** het raakt (§2, §4 of [ARCHITECTUUR.md](ARCHITECTUUR.md) §2), en waarom dat hier opweegt.
4. **Alternatieven** die je hebt overwogen, en waarom die minder goed zijn.
5. **Wat het kost**: hoeveel code, nieuwe afhankelijkheden, grotere bestanden, risico voor bestaande werelden of ritten.
6. **Hoe we kunnen zien dat het beter is**: welke test of welk vergelijkingsbeeld.

Een voorstel zonder "waarom" wordt niet afgewezen, maar wel teruggestuurd met de vraag om het aan te vullen.

Wordt een voorstel aangenomen, zet het dan in het besluitenlog hieronder en pas dit document aan.

## 6. Besluitenlog

| Versie | Besluit | Waarom |
|---|---|---|
| v2 | Lokaal programma, Python-server + browser | Geen accounts en kosten. Python voor geodata en Bluetooth, de browser voor beeld. |
| v9 | 3D-wereld uit kaartdata naast de video | Video had te veel beperkingen (zie §4) |
| v11 | Unreal gestopt | Zie §4 |
| 12.4 | three.js r187 met WebGPU, WebGL 2 als terugval | Betere materialen en schaduw, en het werkt nog overal |
| 12.10 | Eén programma, videoversie uit het scherm | Eén ingang, minder dubbele code |
| 12.10 | Hoogte per driehoek, in Python en JS gelijk | Zwevend gras kwam door verschillende interpolatie |
| 12.12 | Videocode en foto-experimenten verwijderd | Niet meer gebruikt. Maakt de code kleiner en begrijpelijker. |
| 12.12 | GPL-3.0-or-later als licentie | Het meegeleverde rennermodel (REZVIVO) valt onder GPL-3.0 |
| 13.0 | three.js blijft, het renderpad is nieuw | Een andere engine betekent trainer, bouwer en besturing opnieuw maken (zo strandde Unreal). De winst zat in licht, schaduw, bomen en gras. |
| 13.0 | Nieuw beeld alleen op losse kaart, klassiek blijft bestaan | De laptop moet vloeiend blijven. `bomen.js` en `gras.js` zijn alleen voor WebGPU; WebGL houdt `packs/woodland`. |
| 13.0 | Puien in de speler, plek en soort in de bouwer | Vormgeving kan veranderen zonder werelden opnieuw te bouwen. Geen logo's van bestaande winkels. |
| 13.4 | Stijl 'late middag' als koers voor het beeld | De eigenaar koos dit na achttien voorbeelden. Gemeten doelen maken dat we zien of het lukt. Zie STIJL.md. |
| 13.4 | Automatische kwaliteit past alleen nog de tekenschaal op en neer aan | Schaduw en gras aan en uit zetten bleef knipperen op een computer die net op het randje zat. |
| 13.4 | Eigen temporele anti-aliasing in plaats van die van three.js | Geen extra tekengang voor beweging, geen spook achter de fietser, en meteen opschaling. |
| 14.0 | Eén wereld per trainingsgebied, met losse ritten erdoorheen | Een wereld bouwen duurt lang, een rit ontwerpen een paar seconden. Zo krijgt elke workout een eigen rit zonder opnieuw te bouwen. |
| 14.0 | Het interval hoort bij de weg, niet bij de klok | Een blok dat halverwege een klim stopt of in een afdaling begint, rijdt niet. Een paar tellen verschil met het schema is niet erg. |
| Na 15.16 | Eerst betrouwbare ritten en nachtbouw, daarna de bestaande wereld efficiënter verwerken | Twee fouten zijn nagebootst. Proeven met luchtfoto’s en bomen laten zien waar werk kan vervallen met behoud van dezelfde pixels en boomposities. |
| Na 15.20.2 | Roadmap op status in plaats van versienummer, met 16.0 als mijlpaal en wegen voor trainingen | Beoordeling van ChatGPT: klaar, gepland en nog te proberen stonden door elkaar. Aan wegen werken vraagt opnieuw bouwen, dus dat gaat voor het bouwen van alle gebieden. |
