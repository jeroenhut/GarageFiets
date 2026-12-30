# Handleiding Garagefiets

Deze handleiding beschrijft versie 12.12. Oudere uitgavenotities staan in [archief/](archief/). Ze beschrijven de toestand van toen. Waar ze afwijken van dit document, geldt dit document en de code.

## 1. Opstelling

Garagefiets is één programma. Het draait op poort 8001 en je bedient het in de browser. Je kunt het op één computer gebruiken, of verdelen over meerdere computers:

```
 Laptop (garage)  ──┐                          ┌── Pc met snelle videokaart
 fietsen + trainer   │   NAS: \\SERVER\garagefiets │   werelden bouwen (wachtrij)
 hartslag            ├──►  routes/  worlds/  rides/ ◄┤   'Werelden op deze computer bouwen' aan
                     │     settings.json            │
                     └──────────────────────────────┘
```

- **Bibliotheek**: één map met routes, gebouwde werelden, ritten en de gedeelde instellingen. Die map mag op een NAS staan. Elke computer stelt bij *Instellingen → Deze computer* dezelfde bibliotheekmap in.
- **Bouwen**: zet *Werelden op deze computer bouwen* alleen aan op de computer die het werk moet doen. Klik je op de laptop op *3D-wereld bouwen*, dan pakt de pc de opdracht binnen ongeveer een halve minuut op. Een afgebroken bouw gaat na een herstart verder.
- **Automatisch starten** (render-pc): *Instellingen → Onderhoud*. Garagefiets start dan na het inloggen zonder venster.
- **Bijwerken**: zet een nieuwe Garagefiets-zip in de map `updates` van de bibliotheek. Bij *Instellingen → Onderhoud* verschijnt dan op elke computer **Bijwerken**. Instellingen, routes en ritten blijven staan.
- **Nieuwe versie handmatig**: pak hem in een nieuwe map uit. Python-pakketten staan vast in `%LOCALAPPDATA%\Garagefiets\venv` en lokale instellingen in `%LOCALAPPDATA%\Garagefiets\data`, dus de nieuwe versie vindt alles terug.

Op een NAS: open de share eerst één keer in Verkenner en laat Windows je wachtwoord onthouden.

## 2. Instellingen

| Onderdeel | Wat je instelt |
|---|---|
| Atleet | Gewicht, FTP, energiereserve W′ (met *Ophalen uit intervals.icu*), maximale hartslag, vermogens- en hartslagzones (standaard Coggan) |
| Fietsen | Je fietsen met gewicht, CdA en banden (race of gravel). In het startscherm kies je welke je rijdt. Daaronder: wat kleding, helm, bidons en gereedschap samen wegen (standaard 3 kg). |
| Rijden | Wind aan/uit, afremmen voor bochten, automatische rondes, screenshots per km, geluid |
| Soort computer (Instellingen, Beeld) | *Automatisch herkennen* is standaard; eronder staat wat er herkend is. Op een laptop blijft het beeld dichtbij de fietser zoals het was en wordt het verderop eenvoudiger. Loopt het niet soepel of wordt de laptop warm: *Zuinige laptop*. Heeft je laptop een snelle losse videokaart: *Desktop*. Geldt alleen voor deze computer. |
| Beelden per seconde | *Automatisch* tekent op een laptop 60 beelden en gaat naar rustig 30 als dat niet lukt; met het nieuwe beeld gaat hij meteen voor 30. Op een desktop is er geen grens. |
| Beeldkwaliteit | Nieuw beeld op een desktop, het lichtere klassieke beeld op een laptop. Met *Nieuw beeld, ook op een laptop* krijgt een laptop dezelfde kleuren, lucht en bomen als de desktop, met eenvoudiger schaduw en 30 beelden per seconde. Of jouw laptop dat bijhoudt, zie je met een Controleronde. |
| Extra effecten (nieuw beeld) | Op een desktop staat alles aan. Op een laptop alleen wat weinig kost: zonrand, autolak en lantaarns. |
| Verkeer en mensen (startscherm) | *Rustig* is standaard. *Druk* geeft ongeveer twee keer zoveel wandelaars, fietsers en auto's, *Geen* laat de weg leeg, zonder publiek, ballonnen en dieren. Hapert het beeld, zet dit dan eerst lager. |
| Deze computer | Bibliotheekmap, trainer en hartslagmeter, werelden bouwen op deze computer |
| Luchtfoto's | Optioneel. Een Cesium ion-token geeft wereldwijd scherpere luchtfoto's. |
| Strava | Client ID en Secret van je eigen Strava-app, automatisch uploaden |
| intervals.icu | Athlete ID en API-key, automatisch uploaden, geplande workouts |

Tokens en sleutels staan alleen in `settings.json` in je bibliotheek. Deel die map dus niet.

**Strava koppelen**: maak op strava.com/settings/api een eigen app met *Authorization Callback Domain* `127.0.0.1`. Vul Client ID en Secret in en klik *Koppel Strava*. De Strava-API kan geen foto's uploaden, dus de screenshots voeg je zelf toe.

## 3. Route maken

Tabblad **Route maken**:

- **Tekenen**: klik punten op de kaart. BRouter maakt er een fietsroute van.
- **Rondje zoeken**: klik een startpunt en kies het aantal km. Je krijgt de drie beste rondjes, met de juiste lengte en zo weinig mogelijk heen-en-weer.
- **Klimmen**: bekende klimmen in Nederland, België, de Alpen en de Pyreneeën, altijd bergop gerouteerd.
- **Strava-segment**: plak de link van een segment.
- **GPX importeren**: de route wordt meteen opgeslagen onder de naam uit het GPX-bestand. Kleine GPS-heen-en-weertjes (binnen 40 m terug op dezelfde plek) haalt de bouw eruit. Haarspeldbochten blijven staan.

Klik daarna op **3D-wereld bouwen**. Een route van 40 km duurt enkele minuten. Werelden die met een oudere versie zijn gebouwd, krijgen nieuwe bouwregels pas na **Opnieuw bouwen**.

### Echte gebouwen

Bij het bouwen haalt Garagefiets zelf de gebouwen langs je route op. Hoe goed ze kloppen, verschilt per land:

| Gebied | Wat je krijgt | Bron |
|---|---|---|
| Nederland | echte dakvorm, hoogte, bouwjaar | 3DBAG |
| Duitsland | echte dakvorm en hoogte | basemap.de |
| Zwitserland, Liechtenstein | echte dakvorm en hoogte | swisstopo |
| Frankrijk | hoogte van goot en nok, materiaal, bouwjaar; dakvorm van Garagefiets | IGN BD TOPO |
| Overige EU, Noorwegen, VK | hoogte, verdiepingen en soms bouwjaar; dakvorm van Garagefiets | EUBUCCO |
| Buiten die landen (o.a. Servië, Turkije, IJsland) | wat er in OpenStreetMap staat | OpenStreetMap |

Bedenk dat deze gegevens geen ramen, kleuren of kozijnen bevatten. Die maakt Garagefiets erbij, passend bij de streek, het bouwjaar en de luchtfoto. Een gevel lijkt dus op de buurt, maar is geen kopie van het echte huis. Een heel nieuw huis kan ontbreken.

**Bronnen testen** (Instellingen, Werelden bouwen) laat zien welke bronnen vanaf jouw computer antwoorden. Lukt er een niet, dan gebruikt de bouwer de volgende. De eerste keer duurt het ophalen langer; daarna staat alles in de cache.

**Zelf bestanden toevoegen.** Sommige landen en steden geven hun gebouwen alleen als los bestand. Zet een CityGML- of CityJSON-bestand (of de zip) in de map `gebouwen` van je bibliotheek en bouw de wereld opnieuw. Je vindt ze onder meer hier: Polen (geoportal.gov.pl, *Modele 3D budynków*), Estland (geoportaal.maaamet.ee), Luxemburg (data.public.lu), Wenen, Linz, Praag, Brussel, Helsinki en Riga. Een overzicht staat op github.com/OloOcki/awesome-citygml.

### Herkenbare gebouwen

Winkels, scholen, apotheken, brandweer en dergelijke komen uit OpenStreetMap. Klopt er een niet of ontbreekt hij, dan is hij daar niet of anders ingetekend. Verbeteren op openstreetmap.org helpt iedereen; bouw de wereld daarna opnieuw. Hetzelfde geldt voor water, bruggen, spoorlijnen, overwegen, sportvelden, campings en monumenten.

### Extra lokale bronnen (optioneel)

Zet je deze mappen in de bibliotheek, dan gebruikt de bouw ze. Garagefiets downloadt ze niet zelf.

| Map | Inhoud |
|---|---|
| `dem` | GeoTIFF-hoogtebestanden (elke projectie). Gaan voor alle andere hoogtebronnen. |
| `gebouwen` | CityGML, CityJSON of zip met echte dakvormen, of GeoJSON met gebouwcontouren en `height` |
| `boomhoogte` | GeoTIFF met boomhoogte boven maaiveld |
| `gewassen` | Copernicus CTY-gewaskaart |
| `kaartobjecten` | Vectortegels met objecten (lantaarnpalen, borden, bankjes) |
| `straatbeelden` | Eigen foto's met een JSON-index, voor kleur en begroeiing langs de weg |

Details en voorbeelden: [archief/VERSIE-2.md](archief/VERSIE-2.md).

## 4. Fietsen

Het beginscherm geeft twee keuzes. Bij **Vrij fietsen** kies jij de route. Bij **Training** kies je een training en maakt de app er een route bij in een van de gebieden.

1. Kies bij **Vrij fietsen** rechts een route (of met ↑ en ↓) en klik **Fietsen**. Beweeg over het hoogteprofiel om hoogte en helling te zien. De foto op de achtergrond komt uit je eigen wereld: hij wordt bij de eerste keer vanzelf gemaakt, en elke foto met **S** vervangt hem.
2. Verbind de trainer (hier of met de knop rechtsboven in het hoofdmenu) en de hartslagmeter (elke Bluetooth-borstband of een horloge met *hartslag uitzenden*). Sluit eerst de Wahoo-app, ROUVY en Zwift, want een sensor koppelt vaak met maar één app tegelijk.
3. Kies fiets, renner, camera-afstand en eventueel een workout. Klik **Start**.

Zonder trainer kun je **Demo (zelf rijdend)** kiezen. Dan wordt er niets opgeslagen.

| Toets | Functie |
|---|---|
| Spatie | Pauze, en weer verder (of de knop **PAUZE** rechtsboven) |
| Esc / M | Menu open of dicht. Je rijdt gewoon door |
| ? | Alle sneltoetsen in beeld, ook tijdens het rijden (of **Sneltoetsen** in het menu) |
| L | Nieuwe ronde |
| + / − | Vermogen van de hele training 2% hoger of lager (ook met de knoppen naast **ERG**) |
| E | ERG aan of uit tijdens een training. Zonder training: vast vermogen aan of uit, + en − per 5 W |
| N | Workoutstap overslaan (alleen bij een losse workout) |
| S | Screenshot, wordt ook de achtergrond in het hoofdmenu |
| O | Opmerking: bewaart beeld, plek en metingen. Toelichten kan na de rit |
| G, 9 en 0 | Geluid aan/uit, zachter, harder (ook met de schuif in het menu) |
| A, D, X | Naar links, naar rechts of achterom kijken: vasthouden, of kort tikken voor twee seconden |
| H | Alles verbergen (voor foto's) |
| J | Grote kaart van de hele route |
| K | Minimap: dichtbij / hele route / uit |
| , / . | Kaart uitzoomen / inzoomen (ook met − en + bij de kaart, of scrollen) |
| C, [ en ] | Camerastand, camera dichterbij/verder |
| T / B | Licht (late middag, middag, ochtend, avond, actuele zon) / weer |
| F | Prestatiegegevens |
| ↑ / ↓, ← / → | Vermogen / cadans (alleen simulator en demo) |
| Page Down / Page Up | 250 m vooruit / terug (alleen demo) |

**Wat er wordt gesimuleerd**

- **Helling**: de echte helling gaat onverzacht naar de trainer. De hoogte komt uit de gebouwde wereld, zodat weg, trainer en hoogteprofiel overeenkomen.
- **Vermogen**: de KICKR meet achter de ketting, dus er gaat geen kettingverlies meer af.
- **Lucht**: koude lucht remt meer, dunne lucht in de bergen minder. Met wind aan telt de echte temperatuur.
- **Wind**: actuele wind en windstoten van Open-Meteo, per 20 m afgezwakt door hoogte, bebouwing, bos en heggen aan de windkant.
- **Wegdek**: uit OpenStreetMap. Kasseien en grind geven meer rolweerstand en een ander bandengeluid. Gravelbanden rollen beter op grind en slechter op asfalt.
- **Bochten**: per 10 m wordt de bochtstraal berekend. Je remt af tot een realistische bochtsnelheid (zijwaarts 3,5 m/s², remmen 1,7 m/s²).
- **Snelheid**: uit vermogen, gewicht, helling, rolweerstand en luchtweerstand, zoals in Zwift en ROUVY.

**Klimbord**: vanaf 150 m voor een klim verschijnt midden boven in beeld de naam, hoe ver het nog is tot de top en het profiel. De kleur verandert elke 10 m mee met de helling, het cijfer is het gemiddelde van dat vak en *max* wijst de steilste 50 m aan. Een vak is 100 m, en 50 m bij een klim tot ongeveer een kilometer. Past een lange klim niet, dan schuift het bord met je mee; de balk eronder is de hele klim, met een kader om het stuk dat je ziet. Een klim telt mee vanaf 12 hoogtemeters en gemiddeld 2,8%. De straatnaam staat erbij in werelden die met 15.0 of nieuwer gebouwd zijn.

**Hellingmeter** (rechtsonder): hoe steil het nu is, en de weg van 80 m achter je tot 420 m voor je. De lijntjes staan om de 100 m. Staat er *9% over 150 m*, dan wordt het daar steiler.

**Energiereserve** (onder je vermogen): wat je nog boven je FTP kunt trappen. Boven je FTP loopt de balk leeg, eronder vult hij zich weer, het snelst als je rustig rijdt. In een blok staat er hoeveel er na dat blok over is; het witte streepje geeft dat aan. Buiten een blok staat er hoe lang je dit vermogen nog volhoudt. Het is een schatting: slaap, hitte en een lange rit rekenen niet mee.

Hoe vind je jouw waarde (W′, in kJ)? Druk bij **Instellingen**, *Atleet* op **Ophalen uit intervals.icu**. Dat geeft de reserve die je de laatste 90 dagen hebt laten zien, in één inspanning of in een hele rit. Ging je in die tijd niet voluit, dan is hij te laag. Staat er al een hogere waarde en is je FTP hetzelfde, dan blijft die staan. Beter wordt hij met twee tests op frisse dagen: een keer 3 minuten en een keer 8 tot 12 minuten voluit. Klopt je FTP niet, dan klopt de reserve ook niet. Kom je tijdens een rit onder nul, dan zegt de app na afloop op welke waarde je hem kunt zetten.

**Trainer kwijt**: valt Bluetooth weg, dan verbindt de app vanzelf opnieuw. Trap door, dan blijft de trainer wakker. De rit loopt verder, zonder vermogen tot hij terug is. Lukt het een kwartier lang niet, druk dan op **Probeer opnieuw**.

**Workouts**: kies in het startscherm een geplande workout uit intervals.icu of een eigen .zwo-, .erg- of .mrc-bestand. De trainer houdt het doelvermogen vast. Elke stap wordt een ronde in het FIT-bestand.

Een workout uit het startscherm loopt op de klok: je sprint kan dus in een afdaling vallen. Wil je dat elk blok op een klim ligt, gebruik dan **Training**.

**Vast vermogen**: druk zonder training op E en de trainer houdt vast wat je op dat moment trapt, ook bergop. Snelheid en landschap volgen gewoon de route. Val je stil of zakt je cadans onder 45, dan laat de trainer los. Trap je weer minstens 55, dan bouwt het vermogen in een paar seconden op. Zo gaat het ook na een pauze, na Bluetooth-uitval en in een training. Uit met E; daarna voel je de helling weer.

**Rit delen met Claude**: staat op het eindscherm na *Stoppen en opslaan*. Schrijf op wat je opviel, kies of vermogen en hartslag mee mogen, en klik **Maak zipbestand**. Hij staat bij je downloads. Er zit alleen in wat bij deze rit hoort. Ging je al terug naar het menu? Gebruik dan *Opmerkingen* en *Logboek opslaan*.

**Zwift-knoppen**: de gratis app BikeControl zet Zwift Click/Play/Ride-knoppen om in toetsen.

### Rondes over bekende klimmen

Bij **Vrij fietsen** staan onder je eigen routes rondes in Zuid-Limburg, Vlaanderen en de Ardennen. De meeste liggen in een trainingsgebied. Bouwt de pc dat gebied één keer, dan zijn alle rondes daar meteen klaar. Vier rondes liggen erbuiten en krijgen een eigen wereld: de Kemmelberg, Hoei, Esneux en La Roche. Staat er *Niet gevonden op de kaart*, dan is die klim overgeslagen.

### Trainen: een rit die bij je workout past

1. Open **Training** en kies een van de standaardtrainingen, of voeg een .zwo-bestand toe. Wat je niet gebruikt, haal je weg met **Training verwijderen**. Controleer eerst je FTP en gewicht bij **Instellingen**, want daar hangt alles van af. Bij de standaardtrainingen ligt het doelvermogen precies halverwege de zone; pas je je zones aan, dan schuift het mee.
2. Je ziet welke gebieden passen, de beste bovenaan. De kleur zegt waar een gebied voor bedoeld is: oranje tot 2 minuten, groen 2 tot 5, blauw 5 tot 15, paars langer.
3. Kies een gebied en klik **In kaart brengen**. Dat haalt wegen en hoogtes op en zoekt alle klimmen. Het duurt een paar minuten en kan op elke computer. Wil je alles tegelijk klaar hebben, gebruik dan **Alle gebieden bouwen** (zie hieronder).
4. Je krijgt drie ritten. In de tabel staat per interval de klim, wat je gepland had, wat het wordt, en hoeveel kJ het kost. **Andere ritten** zoekt verder.
5. Klik **Bewaar rit en bouw gebied**. De pc bouwt het gebied één keer. Daarna staat elke volgende rit in dat gebied meteen klaar, met **Fiets deze rit**.

Tijdens de rit telt het venster af in meters: tot de top of tot de volgende klim. Het doelvermogen blijft staan tot je boven bent, ook als dat 4:40 of 5:20 is in plaats van 5:00. Bij de start kies je of de trainer je vermogen vasthoudt of de echte helling volgt.

**De route past zich aan.** Rijd je in de rust harder of zachter dan gepland, dan wordt de weg naar de volgende klim langer of korter, zodat je blok op tijd begint. Soms wordt het een andere klim die even goed past. Je krijgt er een melding van en ziet het op de kaart. Wil je dat niet, zet *Route* op de startkaart dan op **Blijft zoals gepland**.

**Alle gebieden bouwen.** Links onderaan bij Training. Dit staat los van de training die je gekozen hebt: elk gebied wordt helemaal gebouwd. Kies *elke nacht van 23.00 tot 7.00 uur*, *nu, tot alles klaar is* of *alleen de kaarten*. Laat de pc en Garagefiets aan staan; de pc valt dan niet in slaap. Je kunt het ook op de laptop aanzetten: de pc doet het werk. Hij kijkt eerst wat er al staat: werelden die nog goed zijn slaat hij over, en het venster zegt welke verouderd zijn en waarom. Kan de pc het aan, dan bouwt hij een paar werelden tegelijk. Onder de knop zie je hoe ver het is. Wat om 7 uur nog bezig is, wordt afgemaakt.

**Testronde langs alle werelden.** Onder *Instellingen*, *Testronde*. De app rijdt vanzelf door al je werelden, maakt beelden en meet of het vloeiend is. Je hoeft er niet bij te blijven. Laat het venster wel in beeld staan: achter een ander venster tekent de browser niet, en dan wacht de testronde. Is de pc nog aan het bouwen, dan begint hij als dat klaar is. Na afloop staan alle zipbestanden bij elkaar in `controle` in je bibliotheek. Wil je de uitslag delen, begin dan met `overzicht.zip`. De laatste drie testrondes blijven bewaard.

Met **Eigen gebied toevoegen** zoek je zelf een plaats of berg op. Bewaarde trainingen staan in het hoofdmenu onder *Trainingen*.

### Controleronde (ter beoordeling)

Klik in het startscherm op **Controleronde**. De demo rijdt dan vanzelf langs relevante plekken: start en einde, elke paar honderd meter, de scherpste bochten, de steilste stukken, het hoogste punt, en bruggen, kruisingen, begraafplaatsen en bijzondere gebouwen. Op vijf plekken rijdt hij een stukje met jouw gewone instellingen om haperingen te tellen, en meet hij wat elk onderdeel kost; het beeld verspringt dan even. Op elke plek wacht hij tot alles geladen is, meet de beeldsnelheid en maakt een screenshot. Op het hoogste punt en op je eigen plekken kijkt hij ook naar links en rechts.

- **Eigen plekken**: vul in het veld ernaast km-posities in, bijvoorbeeld `5,651; 6,505`. Gebruik de afstand uit de zwarte debugbalk.
- **Stoppen**: Esc. Wat al gemaakt is, wordt bewaard.
- **Resultaat**: een map en een zip in `controle` in je bibliotheek, met `overzicht.jpg` (alle plekken in één beeld), de screenshots, `logboek.json` (alle meetwaarden) en `LEESMIJ.md` (samenvatting). Met **Map openen** zie je de zip in Verkenner.
- **Beoordelen**: aan het eind zie je alle beelden. Tik op een beeld dat niet goed is en kies wat eraan mankeert; typen mag, maar hoeft niet. Tik ook aan wat juist mooi is. Klik dan **Maak zipbestand**.
- **Onderweg iets gezien?** Druk op O. Na de rit staat alles bij **Opmerkingen** in het menu. Het gaat ook mee met de eerstvolgende controleronde.
- Stuur de zip om het te laten verbeteren. Er staan geen persoonlijke gegevens in. De laatste tien rondes blijven bewaard.

## 5. Na de rit

- Je ziet tijd per zone en een rondetabel.
- De rit staat in de map `rides` van de bibliotheek als FIT-bestand, met screenshots. Strava ziet hem als *Virtual Ride*.
- Ook als de browser wegvalt, wordt de rit bewaard (na minstens 1 minuut rijden).
- Uploaden kan automatisch (instellingen) of met de hand bij **Ritten**.

## 6. Meegeleverde routes

- **Marktdorp**: een verzonnen Nederlands dorp met winkelstraat, school, brandweer, molen en vee. Hier zie je alle soorten gebouwen bij elkaar.
- **Veldzoom, Bergweide, Sierra**: korte, fictieve proefritten in drie Europese streken.

## 7. Problemen

- **Trainer of hartslag niet gevonden**: sluit andere fiets-apps, trap even om de trainer wakker te maken, maak de borstband nat.
- **Bibliotheekmap niet bereikbaar**: open de share eerst in Verkenner.
- **Wind niet beschikbaar**: geen internet. De rit gaat door zonder wind.
- **Oude bestanden in beeld na een update**: herlaad met Ctrl+F5.
- **Grafische problemen**: kies in het startscherm **WebGL 2 · compatibiliteit** in plaats van WebGPU.
- **Klim in een trainingsgebied klopt niet**: kijk onder de klimtabel met welke hoogtebron is gemeten. In Nederland hoort daar *AHN* te staan, elders *Laserhoogtes (Mapterhorn)*. Staat er *Terrarium/SRTM*, dan was de laserhoogte niet bereikbaar en zijn hellingen langs bosranden vaak te steil: breng het gebied dan later opnieuw in kaart.
- **Haperend beeld**: laat automatische kwaliteit aan en de fotostand uit.
