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

Gerangschikt op wat de gebruiker het meest merkt. De nummers zijn een volgorde, geen belofte.

### Roadmap na 15.16 (27 december 2026)

Eerst zorgen dat alles goed werkt tijdens echte ritten, daarna pas nieuwe dingen bouwen. De laatste versies kwamen snel achter elkaar en een deel heeft nog nooit op de pc van de eigenaar gedraaid. De versienummers zijn een plan, geen belofte.

**1. Controleren wat er staat (15.17)**
- [ ] Een of twee gebieden bouwen met 15.16 en er een training rijden. Letten op de rondes van 1,5 uur, de laserhoogtes, de verre heuvels en het bouwen in de nacht.
- [ ] Bekende foutjes: de startboog midden op een kruising, een beek die omhoog loopt, asfalt van zijwegen dat nog scheef ligt.

**2. Soepeler in het bos (15.18)**
- [ ] Bossen lichter maken voor de processor. Domaso was met 15.15 op 19 punten trager dan met 15.12.1; Bielefeld en de Veluwezoom waren het traagst van de eerdere testrondes. Eerst meten, zie [SNELHEID.md](SNELHEID.md).

**3. Trainingen die beter passen (15.19)**
- [ ] Na de rit per blok: doel gehaald of niet, met vermogen en hartslag.
- [ ] De training van vandaag uit intervals.icu klaarzetten in een gebied dat al gebouwd is.

**4. Mooier onderweg (16)**
- [ ] Wandelaars net zo goed als de renner (`tools/mensen`).
- [ ] Tuinen en open plekken in dorpen, nu nog een glad grasveld.
- [ ] Geploegde akkers met echte ruggen, en stoepranden met schaduw.

**Voorlopig niet**
- Vertrekken terwijl de rest nog wordt gebouwd ([voorstel](VOORSTEL-VERTREKKEN-TIJDENS-BOUWEN.md)). Dat is een grote verbouwing, en als alle gebieden klaarstaan is het nauwelijks nodig. Voor nieuwe eigen routes kan het later alsnog zinvol zijn.
- Meer trainingsgebieden. Eerst moeten de huidige 27 goed zijn.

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
- [ ] Windows-installatie van 12.12 op een schone pc (install.bat, start.bat, bijwerken via de bibliotheek).
- [ ] Echte trainer (KICKR CORE) en hartslagmeter: verbinden, helling, ERG, FIT-bestand in Strava.
- [ ] Frametijden meten op de laptop (Iris Xe) en de pc (RTX), WebGPU tegen WebGL 2, op vaste punten: Veldzoom-bos, een eigen route.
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
