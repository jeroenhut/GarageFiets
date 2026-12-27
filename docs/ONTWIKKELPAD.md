# Ontwikkelpad (roadmap)

Waar Garagefiets naartoe gaat, wat de volgende stappen zijn, en hoe je een ander pad voorstelt.

**Dit pad is een voorstel, geen wet.** Vind jij (mens of AI-model) dat iets anders moet, zeg het. Leg dan wel uit **waarom**, op de manier die onderaan staat.

## 1. Doel

> Een gratis, lokale fiets-app waarmee je elke route ter wereld op je trainer kunt fietsen, in een wereld die er goed genoeg uitziet om je onderweg te laten kijken, en die vloeiend draait op een gewone laptop.

Het beeld dat we nastreven: een gestileerde maar geloofwaardige wereld uit kaartdata, in warm middaglicht ([STIJL.md](STIJL.md); eerder was **Biketerra** het voorbeeld), met de trainingsfuncties van **ROUVY** en **Zwift** (echte helling, workouts, FIT, uploads).

## 2. Uitgangspunten

Deze principes wegen zwaar. Wie er een wil veranderen, moet dat extra goed onderbouwen.

1. **Werkt lokaal en zonder account.** Internet is alleen nodig voor het bouwen van een wereld en voor optionele uploads.
2. **Vloeiend op een laptop.** Doel: 60 fps op een Intel Iris Xe met automatische kwaliteit. Zwaar rekenwerk hoort bij het bouwen, niet bij het rijden.
3. **Training gaat voor beeld.** Helling, weerstand, ritopname en FIT mogen nooit kapotgaan door een visuele verbetering.
4. **Algemene regels gaan voor handwerk.** Een verbetering moet werken voor elke GPX, niet alleen voor de meegeleverde routes. Handwerk is een referentie, geen sjabloon.
5. **Echte data waar die er is, herkenbare schatting waar die ontbreekt.** Een OSM-tag gaat voor een aanname. Een aanname is in `keuzes.json` terug te vinden.
6. **Eenvoud.** Liever minder code die iedereen snapt dan een slimme constructie. Geen bouwstap voor de browsercode, geen zware frameworks.
7. **Open data en open licenties.** Alles wat meegeleverd wordt, moet vrij te verspreiden zijn (zie [THIRD_PARTY.md](../THIRD_PARTY.md)).

## 3. Volgende stappen

De volgorde en versienummers zijn een voorstel. Kies per stap de eenvoudigste aanpak die het probleem oplost. Behoud de beeldkwaliteit op de desktop en de herkenbare details dicht bij de fietser op de laptop.

### Roadmap na 15.16 (27 december 2026)

#### 15.17 · Betrouwbaar starten en hervatten

De eerste twee fouten zijn in 15.16 nagebootst. Leg beide vast in een regressietest.

- [x] **Dezelfde training opnieuw kiezen na een nieuwe meting.** [`rit_bewaren`](../app3d/gebied.py) kan de oude rit teruggeven, waarna `rit_data` vraagt opnieuw te kiezen. Controleer bij voorstellen én bewaarde ritten bij welk wegennet ze horen. Na opnieuw meten moet dezelfde route in één keer starten. *Klaar: `past` en `rit_bewaren`, met `test_training`.*
- [x] **Nachtbouw eerlijk afronden.** In [`volgende`](../app3d/nacht.py) kan een gebied na twee pogingen met de status `open` uit de wachtrij vallen. De proef eindigde met ‘Alles staat klaar’ bij 0 van 1. Meld welke gebieden ontbreken en maak hervatten mogelijk. *Klaar, met `test_nacht`. Wat alleen onderbroken werd, krijgt nu vier kansen.*
- [x] **Wereld en wegennet bij elkaar houden.** Test wat er gebeurt als [opnieuw meten](../app3d/nacht.py) lukt en [het bouwen](../app3d/pipeline.py) daarna stopt. Houd de vorige combinatie van wereld, bouwroute en `net.json` bruikbaar tot de nieuwe compleet is. Laat ook bestaande werelden laden. *Klaar: elke wereld heeft een eigen `net.json` (`net_pad`), ook een wereld van voor 15.17 zodra die opnieuw gemeten wordt.*
- [x] **Controleronde laten rijden.** [`rijden`](../web3d/controle.js) verplaatst de fietser met 32 km/u terwijl [`demoTick`](../web3d/app3d.js) bij `D.hold` de snelheid op nul zet. Laat afstand, snelheid en cadans tijdens de rijproef overeenkomen, ook voor verkeer en bochten. *Klaar.*
- [ ] Maak bij de rapportage van de Controleronde onderscheid tussen onbeperkt tekenen en rijden met het normale beeldprofiel.
- [x] **Kasseien, beton en grind volgens de kaart** (`wegdek.py`), en de juiste foto op verre bomen en heuvels (`eigenShader`). Gevonden in de testrondes Vlaamse finale en Groot-Limburg.
- [ ] Bouw één of twee gebieden opnieuw. Controleer bij een training van 90 minuten of de ronde sluit, de laserhoogtes en verre heuvels kloppen en de nachtelijke bouw goed afloopt.

#### 15.18 · Sneller bouwen en soepeler fietsen

**Bouwen en laden**

- [x] **Luchtfoto’s eerst.** Probeer in [`Ortho.render`](../app3d/ortho.py) bij gewone wereldtegels de bronvakken per rij en kolom te bepalen en rechthoeken te verwerken. Controleer gelijke pixels en bronkeuze, ook bij witte stukken langs landsgrenzen. Behoud de algemene methode voor afwijkende rasters. *Klaar in 15.17 (`_vakken`), met een test op gelijke beeldpunten op vier plekken.*
- [ ] **Geheugen vrijgeven.** Elke foto van 1024 × 1024 kost ongecomprimeerd 3 MiB. Bewaar in [`_build_world`](../app3d/world.py) alleen beelden die nog nodig zijn voor dakkleuren. *(Klaar in 15.17.)* Onderzoek bij grote geheugenpieken ook hoeveel taken [`Ploeg.verdeel`](../app3d/ploeg.py) tegelijk klaarzet.
- [ ] **Minder schijfcontroles op de NAS.** Deel de status per gebied tussen [Trainen](../app3d/trainen.py) en [nachtbouw](../app3d/nacht.py). Haal voor het overzicht zo mogelijk alleen de samenvatting op. Controleer dat een gebied dat op de andere pc klaar is vanzelf verschijnt.

**Tijdens de rit**

- [ ] **Begin bij het bos.** Werk in [`Groep.vul`](../web3d/nabijebomen.js) alleen gewijzigde boomvarianten bij. Controleer ook schaduw en bomen die terug in beeld komen. Laat [`updateNearTrees`](../web3d/world3d.js) bij laden én lossen alleen opnieuw kiezen als de tegel de nabije bomen kan beïnvloeden.
- [ ] **Gebouwdetails.** Houd in [`updateDetails`](../web3d/lod.js) per groep bij of die volledig, vereenvoudigd of verborgen is. Werk de indexbuffer alleen bij als de selectie verandert.
- [ ] **Laptop.** Controleer in [`Tempo.mag`](../web3d/profiel.js) de afweging tussen gelijkmatige beelden en stroomverbruik op 75, 90 en 144 Hz. Streef naar stabiele 30 beelden/s en waar haalbaar 60. Gebruik het [logboek](../web3d/logboek.js) om haperingen tussen werkelijk getekende beelden te herkennen. Overweeg lichtere schaduwen voor het nieuwe beeld als daar aanleiding voor is.

**Waarom deze volgorde?** In [15.16](https://github.com/jeroenhut/GarageFiets/commit/936383e9e2eee7da804b68037ef86783ecc32245) kostte het omrekenen van een nagebootste luchtfoto in een CPU-proef mediaan 555 ms. De proef met rechthoeken kostte 168 ms met dezelfde pixels. Over 90 m daalde het aantal matrixschrijfacties voor zichtbare bomen met 62% in Bergweide, 73% in Marktdorp en 9% in Veldzoom. Deze deelproeven zeggen nog niets over de totale bouwtijd of de beeldsnelheid. Gebruik voor de praktijk de bestaande [bouwtijden en ritlogboeken](SNELHEID.md), met bijzondere aandacht voor Bielefeld, Veluwezoom en Domaso.

#### 15.19 · Vrij fietsen

- [ ] Kies bij een kruising in een trainingsgebied zelf waar je heen gaat, met toetsen of een knop in beeld. Toon wat er komt: een klim, een vlakke weg of een plaats. Alle wegen liggen er al, en [`bijsturen.py`](../app/bijsturen.py) en `anderePlannen` in [`world3d.js`](../web3d/world3d.js) kunnen de route tijdens de rit al veranderen.
- [ ] Stel een terugweg voor die past bij de tijd die je nog hebt.

#### 15.20 · Trainingen die beter passen

- [ ] Geef bij gelijkwaardige rondes voorrang aan wegen en rijrichtingen die de fietser lokaal minder recent reed. Houd duur, trainingsblokken en toegestane rijrichting leidend. Zorg dat het ook zonder ritgeschiedenis werkt.
- [ ] Laat na de rit per blok zien of het doel gehaald is, met vermogen en hartslag.
- [ ] Zet de training van vandaag uit intervals.icu klaar in een gebied dat al gebouwd is.

#### 15.21 · Geloofwaardige overgangen langs de weg

- [ ] Herstel de startboog op de kruising bij Groesbeek (punt 1), de oplopende beek bij Rosier (10) en scheve zijwegen op hellingen bij Domaso (35) en Groesbeek (4). Gebruik de [bekende testplekken](STAND.md) om de algemene regels te controleren.
- [ ] Laat berm, stoep, oprit, tuin en gevel op elkaar aansluiten. Houd de toegang vrij, onderbreek heggen bij opritten en vul gladde grasvelden met passende onderdelen uit de [bouwdoos](BOUWDOOS.md).
- [ ] Proef in Groesbeek met de [BGT](https://api.pdok.nl/lv/bgt/ogc/v1) (PDOK, CC0): de echte vorm van rijbaan, stoep, berm, inrit en sloot. Vergelijk met het beeld uit OpenStreetMap voordat andere Nederlandse gebieden volgen. Buiten Nederland verandert er niets.

#### 16 · Mensen en landschap

- [ ] Werk wandelaars uit op het niveau van de renner (`tools/mensen`). Varieer de houding van publiek en de beweging van tegemoetkomende fietsers.
- [ ] Geef geploegde akkers ruggen en stoepranden schaduw.

**Voorlopig niet**
- Vertrekken terwijl de rest nog wordt gebouwd ([voorstel](VOORSTEL-VERTREKKEN-TIJDENS-BOUWEN.md)). Dat is een grote verbouwing, en als alle gebieden klaarstaan is het nauwelijks nodig. Voor nieuwe eigen routes kan het later alsnog zinvol zijn.
- Meer trainingsgebieden. Eerst moeten de huidige 27 goed zijn.

**Andere open projecten: bekeken op 27 december 2026** (voorstel van ChatGPT, beoordeeld door Claude)

| Project | Besluit |
|---|---|
| KTX2 / Basis Universal | Alleen na een meting op de laptop. De 72 Europese texturen vragen onverpakt hooguit 216 MB; in de zware testrondes was de processor de rem |
| osm2streets | Leren van de kruispunten, niet inbouwen: de koppeling kan nog veranderen |
| 3dfier | Niet inbouwen: werkt met puntenwolken. Het terrein uitsnijden langs wegen doet `grond.py` al |
| PyOsmium, PMTiles | Niet nu: veel opslag, terwijl elk gebied maar een keer wordt opgehaald |
| GoldenCheetah | Niet inbouwen: uitgebreide analyse kan in intervals.icu |
| EZ-Tree, meshoptimizer (vereenvoudigen) | Niet nu: eigen bomen bestaan al, en meer varianten kosten meer tekenopdrachten |
| PyCycling, Incyclist | Naslag als iemand met een andere trainer komt |
| Straight Skeleton, OSM2World | Later: daken zonder gemeten vorm, en een lijst van kaartobjecten die we nog missen |

Hieronder staat de langere lijst per onderwerp.

### T. Trainen
- [x] Workout naar rit, advies per gebied, 32 gebieden, interval gekoppeld aan de klim (14.0).
- [ ] Klimmen vergelijken met de Klimkaart en de regels voor het wegennet bijstellen op echte gebieden.
- [x] Betere hoogte buiten Nederland: laserhoogtes van Mapterhorn (15.15, `Laser` in `dem.py`).
- [ ] Na de rit: gepland tegen gereden per klim, en de voorspelling daarop bijstellen.

### S. De stijl 'late middag'
Uitgewerkt in [STIJL.md](STIJL.md), met meetbare doelen per stap (`tools/stijl.py`).
- [x] Vloeiende randen en vaste kwaliteit zonder geknipper (13.4). Hoofdmenu in dezelfde stijl (13.4).
- [x] Licht en kleur, berm, bomen, weg, dorpen, leven langs de route en klimbord: eerste volledige versie (15.0).
- [ ] De open punten in STIJL.md hoofdstuk 3, na beelden van de eigenaar.

### A. Eerst: controleren op echte hardware
- [ ] Windows-installatie van de actuele versie op een schone pc (install.bat, start.bat, bijwerken via de bibliotheek).
- [ ] Echte trainer (KICKR CORE) en hartslagmeter: verbinden, helling, ERG, FIT-bestand in Strava.
- [ ] Gebruik de automatische logboeken van gewone ritten op laptop en desktop. Vergelijk bij terugkerende haperingen hetzelfde traject met WebGPU en WebGL 2.
- [ ] De Bad Iburg-route opnieuw bouwen en vergelijken met de feedback (rijlijn, huizen, water, minimap).
- [x] **Twee hoogtes op dezelfde weg** (14.0, `herhaling.py`).

### B. Wat vanaf de fiets opvalt
- [x] **Echte gebouwen in heel Europa** (13.2). Nog doen: de echte diensten controleren op de pc van de eigenaar, en kerken hun echte vorm geven.
- [ ] **Kruisingen**: de aansluiting van zijwegen op de hoofdweg (vorm, stoepranden, markering).
- [ ] **Groene rechthoeken op gras**: oorzaak opsporen (waarschijnlijk perceel- of veldmodules).
- [ ] **Horizon** in droge streken (Sierra): bergen in de verte te vaag of te licht.
- [ ] **Graan tegen schuren**: gewassen tot tegen gebouwen.
- [ ] **Alle wegen binnen een straal** tekenen, niet alleen in de corridor rond de route.
- [ ] Dorpen: overgang weg–stoep–gevel, raamdiepte, variatie in onderhoud.

### C. Code en onderhoud
- [ ] **`app3d/world.py` opsplitsen.** `build_world` is ongeveer 1500 regels. Splits in stappen (terrein, weg, gebouwen, water, begroeiing, objecten, tegels) met een gedeelde context. Eerst tests per stap, dan splitsen.
- [ ] **`web3d/world3d.js` opsplitsen** (3650 regels): terrein, weg, instances, camera en kwaliteit als eigen modules, zoals de minimap in 12.12.
- [ ] **Eén API-voorvoegsel**: `/gf/api` en `/api3d` samenvoegen tot `/api`. Kan pas als de browsercode helemaal over is.
- [ ] **Visuele regressietest**: vaste standpunten automatisch fotograferen en vergelijken met referentiebeelden.
- [ ] **Type-aanduidingen**: JSDoc-types in de JavaScript en `mypy` op `app/` zouden fouten eerder vangen.
- [ ] **Twee shadingpaden** (WebGPU en WebGL) zo veel mogelijk dezelfde parameters laten delen.
- [ ] **Repository klein houden**: de gebouwde werelden (± 450 MB) en de ongecomprimeerde tegels horen niet in de Git-historie, maar in een GitHub Release of via Git LFS. Zie [CONTRIBUTING.md](../CONTRIBUTING.md#grote-bestanden).

### D. Later
- [ ] Linux en macOS (de Python-code is platformonafhankelijk; installatie- en startscripts en Bluetooth moeten getest worden).
- [ ] Meerdere fietsers tegelijk (lokaal netwerk).
- [ ] Een eenvoudige Engelse vertaling van de interface.
- [ ] Werelden delen tussen gebruikers, met de juiste OSM-vermelding.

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
