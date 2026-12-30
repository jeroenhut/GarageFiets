# Logboek

Alle wijzigingen per versie, de nieuwste bovenaan. Schrijf bij elke nieuwe versie bovenaan een blok met dezelfde indeling:

```
## [x.y] · korte titel · datum
Gemaakt door: wie (mens of AI-model)
### Nieuw / Veranderd / Opgelost / Verwijderd
- wat, en waarom als dat niet vanzelf spreekt
### Opnieuw bouwen nodig?
### Getest
```

De geschiedenis kent twee ontwikkellijnen. Tot en met 12.3 is Garagefiets met Claude gebouwd. Daarna heeft de gebruiker 12.4 tot en met 12.9.1 met ChatGPT ontwikkeld. Vanaf 12.10 gaat het verder met Claude, op basis van 12.9.1. Een korte zijtak van Claude (ook "12.4" en "13" genoemd) is niet voortgezet. De bruikbare ideeën daaruit zitten in 12.10.

---

## [15.22.3] · Het beginscherm doet het weer · 30 december 2026
Gemaakt door: Claude, na een schermafbeelding van de eigenaar.

### Opgelost
- **Het beginscherm bleef leeg** ("Cannot read properties of null"). Sinds 15.21 stuurde de server bij elke route een veld `nieuw` mee, om te zeggen wat er verouderd is. Het beginscherm gebruikte die naam al voor een ronde die nog gemaakt moet worden, en zag dus elke route daarvoor aan. Het veld heet nu `verouderd`.

### Opnieuw bouwen nodig?
Nee.

### Getest
Alle tests, met een nieuwe die bewaakt dat de server deze naam niet weer gebruikt. In de browser: de fout nagemaakt met een ronde door een gebied, en daarna het beginscherm met routes gezien.

## [15.22.2] · Wat de nacht van 30 december liet zien · 30 december 2026
Gemaakt door: Claude, met het logboek van de eerste nacht waarin alle werelden gebouwd zijn (28 bouwen met 15.20.2 op de pc van de eigenaar).

### Opgelost
- **Calpe en Costa Blanca** bouwde niet. Eén stukje stoep had een vreemde vorm, en daar stopte de hele bouw op. Een vreemde tegel houdt nu nooit meer een wereld tegen.
- **De Haussire** werd niet gevonden: de top stond 1,3 km verkeerd in de lijst.
- **Het beginscherm kon leeg blijven** vlak na het starten, als de app net zijn rondes vernieuwde.

### Veranderd
- **Gebouwen in Europa ophalen gaat veel sneller.** Dit was 44% van de nacht. EUBUCCO is per streek één groot bestand in stukken, en de app haalde dezelfde stukken voor elk vakje opnieuw op. Nu elk stuk één keer, en een paar tegelijk.
- Zegt een dienst dat het te snel gaat, dan wacht de app zo lang als gevraagd. In deze nacht gaf hij het bij de Franse gebouwen 14 keer op.
- Voor Belgische rondes vraagt hij geen hoogtes meer aan de Franse dienst.

### Opnieuw bouwen nodig?
Nee. Calpe en de Haussire worden gebouwd als je *Alle gebieden bouwen* nog eens aanzet.

### Getest
Alle tests, met nieuwe voor elk punt. Op een nagemaakte trage server: 412 keer ophalen werd 18 keer, 132 s werd 12 s, met precies dezelfde 7741 gebouwen. Niet getest: de echte server van EUBUCCO, en of de Haussire nu gevonden wordt (dat vraagt de echte kaart).

## [15.22.1] · Testronde: privé, per computer en bestand tegen storing · 30 december 2026
Gemaakt door: Claude. ChatGPT vond en bootste de vijf punten na bij het toetsen van 15.22.

### Opgelost
- **Opmerkingen van je ritten gingen mee in een testzip.** De automatische ronde pakte alle openstaande opmerkingen in, met foto en vermogen, en haalde ze uit je lijst. Dat doet hij nu nooit meer. Je maakt er zelf een zip van met *Opmerkingen*, of bij een gewone Controleronde. Ook je vaste vermogen en gekozen training staan niet meer in het logboek van een Controleronde.
- **Te veel werelden tegelijk bij weinig geheugen.** De grens van 8 GB gold niet als toevallig de eerste rekenplek vrijkwam. Nu telt of er iets rekent. Een bouw die net begonnen is telt extra mee, omdat hij zijn geheugen dan nog niet gebruikt.
- **Pc en laptop kregen elkaars resultaten** als ze allebei een testronde reden op dezelfde bibliotheek. Elke ronde heeft nu een eigen nummer, en elke computer ziet zijn eigen rondes. Een ronde die loopt wordt niet opgeruimd.
- **Twee lange routenamen met hetzelfde begin** kregen hetzelfde bestand.
- **Een storing bij het opslaan** kon een wereld die al gemeten was opnieuw laten rijden. Afronden kan nu zonder gevolgen nog eens, en een half zipbestand telt nooit als klaar.
- De vergelijking met de vorige ronde keek ook naar metingen van een andere computer. Nu alleen bij dezelfde videokaart, hetzelfde profiel en hetzelfde beeld.

### Opnieuw bouwen nodig?
Nee. Een testronde uit 15.22 die nog loopt stopt; verdergaan kan in het venster.

### Getest
Alle tests, met de vijf punten nagemaakt in `test_testronde_fouten` voordat ze opgelost werden. In de browser: twee vensters die in dezelfde seconde elk een eigen testronde begonnen. Niet getest: een pc en een laptop op een echte NAS, en geheugen bij grote werelden op Windows.

## [15.22] · Testronde langs alle werelden, en meer werelden tegelijk bouwen · 30 december 2026
Gemaakt door: Claude, op verzoek van de eigenaar.

### Nieuw
- **Testronde langs alle werelden** (Instellingen, *Testronde*). Rijdt vanzelf de Controleronde door elke wereld, achter elkaar. Je krijgt per wereld een zipbestand, en één klein `overzicht.zip` met de cijfers en een blad met beelden van alle werelden. Kort is 20 plekken per wereld, uitgebreid tot 60. Een wereld die niet opent of vastloopt slaat hij over. Stoppen en later verdergaan kan. Wordt er op die computer nog gebouwd, dan wacht de testronde tot dat klaar is.
- **Meer werelden tegelijk bouwen.** Terwijl de ene wereld rekent, haalt een andere zijn kaart, gebouwen, hoogtes en luchtfoto's op (`app3d/poort.py`). Hoeveel er tegelijk rekenen hangt af van de kernen en het geheugen: op een pc met 20 rekendraden en 32 GB hooguit drie. Fietst er iemand op die computer, dan begint er hooguit één.

### Veranderd
- Hoogtes en luchtfoto's komen nu binnen voordat het rekenen begint. Bestanden die meer bouwen delen, worden in één keer neergezet, zodat niemand een half bestand leest.
- De balk bovenin en het venster *Alle gebieden bouwen* tonen alle werelden die bezig zijn. Wachten op een andere bouw telt niet mee in de bouwtijd.

### Opnieuw bouwen nodig?
Nee.

### Getest
Alle tests, met nieuwe in `test_poort`, `test_testronde` en `testronde.mjs`. De testronde in de browser met drie werelden, waarvan één kapot, met stoppen en verdergaan. Vier dorpen gebouwd via de echte bouwer zonder internet: 158 s na elkaar, 82 s met twee tegelijk. Niet getest: de tijdwinst en het geheugen bij grote werelden op de pc van de eigenaar, en een testronde van een paar uur op Windows.

## [15.21] · Slimmer en sneller opnieuw bouwen · 29 december 2026
Gemaakt door: Claude, op verzoek van de eigenaar, met de bouwtijden uit zijn logboek.

### Nieuw
- **Eerst kijken wat er al staat.** *Alle gebieden bouwen* controleert elke wereld: gebieden, losse rondes en eigen routes. Wat nog goed is, slaat hij over. Het venster zegt hoeveel werelden verouderd zijn en wat er nieuw aan is. Bij een route staat dat ook onder de knop met details. De lijst staat in `app3d/wijzigingen.py`; een versie kan daar ook alleen gelden voor werelden met bijvoorbeeld kasseien of bruggen.
- **Luchtfoto's blijven staan** als een wereld opnieuw gebouwd wordt en de plek en de bron gelijk zijn (`app3d/hergebruik.py`). Dat geldt vanaf de tweede bouw met deze versie: oudere werelden weten niet uit welke bron hun foto kwam.
- **Alleen wat veranderd is gaat naar de bibliotheek.** Gelijk gebleven tegels en foto's worden niet nog eens over het netwerk gestuurd.

### Veranderd
- **Gebouwen tekenen gaat over meer processen** (`app3d/pandtekenen.py`), net als de wegen en het terrein al deden. Gebouwen waren bij opnieuw bouwen de langste stap, ongeveer 40% van de tijd, en gebruikten één kern. Ook tuinpaden en gazons worden verdeeld. Dit helpt bij elke bouw, ook de eerste.
- De dakkleur komt altijd uit de bewaarde foto. Een dak kan daardoor een tikje anders van kleur zijn dan in 15.20.

### Opgelost
- Twee delen van één pand konden dezelfde dakvorm delen. Schoof het huis opzij voor de weg, dan schoof het dak van het tweede deel twee keer.

### Opnieuw bouwen nodig?
Nee. Losse rondes en eigen routes van voor 15.14 komen bij *Alle gebieden bouwen* wel opnieuw aan de beurt; tot nu toe gebeurde dat alleen bij gebieden.

### Getest
Alle tests, met nieuwe in `test_hergebruik`. Twee stukken met echte kaartgegevens (Rijk van Nijmegen en Bad Iburg, samen 5011 panden) gebouwd met 15.20.3 en met deze versie, met één en met twee processen: elke tegel is byte voor byte gelijk. Niet getest: de tijdwinst op de pc van de eigenaar, en verwijzingen naar bestanden op zijn NAS (kan die dat niet, dan wordt er gewoon gekopieerd).

## [15.20.3] · Kasseien rijden weer als kasseien · 29 december 2026
Gemaakt door: Claude, na de Controleronde en het logboek van de pc (De Vlaamse finale).

### Opgelost
- **Wegdek en beschutting ontbraken op gewone routes.** De kaartserver weigerde de vraag (fout 406) omdat de app er zijn naam niet bij zette. Kasseien, grind en klinkers reden daardoor als asfalt, en huizen en bos hielden geen wind tegen. De app gebruikt nu de kaartgegevens die er na het bouwen al liggen; alleen zonder wereld vraagt hij ze op, met naam en reserveservers. Trainingen in een gebied hadden hier geen last van.
- **Het logboek liep vol als de NAS weg was**: 2244 regels in een half uur. Nu één regel als hij wegvalt en één als hij terug is.

### Opnieuw bouwen nodig?
Nee.

### Getest
Alle tests, met nieuwe voor beide punten. Niet getest: het gevoel op de trainer.

## [15.20.2] · Trainer en Rit delen, tweede ronde · 29 december 2026
Gemaakt door: Claude. ChatGPT vond en bootste deze punten na bij het hertoetsen van 15.20.1.

### Opgelost
- **Na een korte Bluetooth-uitval vroeg de app meteen weer het volle vermogen**, zonder te weten of je trapte. Nu laat hij bij uitval direct los en wacht hij op nieuwe metingen.
- **Een oude cadans telde als trappen.** Stuurde de trainer alleen nog vermogen, dan bleef de laatste cadans gelden. Vermogen en cadans onthouden nu elk wanneer ze voor het laatst echt binnenkwamen. Is de cadans ouder dan twee seconden, dan beslist het vermogen (`TrainerData.vers`). Dat geldt ook voor wat je op het scherm ziet en wat er in het FIT-bestand komt.
- **Hervatten gaat altijd geleidelijk**, ook als je in de pauze rustig doortrapte. Hetzelfde geldt voor het begin van een rit en voor ERG aanzetten: opbouwen vanaf wat je dan trapt, in zes seconden, vanaf 55 omwentelingen.
- **Rit delen herkent een opmerking aan het ritnummer** in plaats van aan route en tijd. Twee ritten vlak na elkaar op dezelfde route lopen niet meer door elkaar, ook niet in het logboek. Opmerkingen van voor deze versie hebben geen nummer; die blijven bij *Opmerkingen* staan.

### Opnieuw bouwen nodig?
Nee.

### Getest
Alle tests. De proeven van ChatGPT zitten er nu in: korte uitval zonder metingen, berichten zonder cadans, hervatten op 80 watt, twee ritten 25 seconden na elkaar, een rit zonder eindtijd. De eerste daarvan ging voor de reparatie zichtbaar mis. **Niet getest: een echte KICKR.**

## [15.20.1] · Trainer laat los als je stilvalt, en Rit delen deelt alleen die rit · 29 december 2026
Gemaakt door: Claude. Alle problemen zijn gevonden en nagebootst door ChatGPT bij het beoordelen van 15.20.

### Opgelost
- **De trainer bleef een hoog vermogen vragen als je stilviel.** Bij vast vermogen en bij ERG in een training wordt het dan steeds zwaarder, tot je de pedalen niet meer rond krijgt. Zakt je cadans anderhalve seconde onder 45, of komt er drie seconden niets binnen van de trainer, dan laat hij nu los en voelt de weg vlak. Trap je weer 55 of meer, dan bouwt het vermogen in zes seconden op. Dat geldt ook na een pauze en na het opnieuw verbinden van Bluetooth. Geeft een trainer geen cadans door, dan telt het vermogen (`erg.py`).
- **Vast vermogen dat je net had uitgezet, kon na een vastloper terugkomen.** Elke wijziging wordt nu meteen bewaard.
- **Rit delen nam te veel mee**: logboeken van drie dagen en opmerkingen van andere ritten, soms met wat je daar over vermogen had opgeschreven. Nu alleen deze rit, van vijf minuten ervoor tot een minuut erna. E-mailadressen en gebruikersnamen met een spatie worden weggehaald, ook uit opmerkingen (`ritdelen.py`, `logboek.py`).
- **Twee ritten in dezelfde seconde** konden dezelfde zip krijgen. Elke zip heeft nu een eigen naam en hoort bij één rit.
- **Rit delen werkte niet als de NAS weg was.** De zip staat nu op de computer zelf.
- **De automatische kwaliteit op een laptop liep vast op 58% scherpte** en kwam niet meer bij de volgende stap (fout sinds 15.19).
- **Een druk kruispunt kost geen gras en bomen meer.** Die gaan pas weg als het minstens twaalf seconden achter elkaar te traag is.
- **De tabel *Wat kost het meeste?*** gaf een laptop die warm werd de verkeerde volgorde. De vergelijking schuift nu mee met de tijd en de volgorde draait per plek om.

### Bekend, niet veranderd
De overgang tussen de twee schaduwkaarten op 18 meter kan tijdens het rijden zichtbaar zijn. Dat is alleen op de laptop zelf te zien.

### Opnieuw bouwen nodig?
Nee.

### Getest
Alle tests, met nieuwe voor elk punt hierboven. De echte ritlus met een nagebootste KICKR: wegzakken, stilstaan, wegvallen, pauze, hervatten. Een rit in de browser met de simulator. **Niet getest: een echte KICKR.** De grenzen van 45 en 55 omwentelingen zijn een keuze.

## [15.20] · Rit delen, rondkijken en vast vermogen · 29 december 2026
Gemaakt door: Claude, op verzoek van de eigenaar.

### Nieuw
- **Rit delen met Claude**, op het eindscherm. Eén zip met het logboek, je opmerkingen van onderweg, wat je zelf opschrijft en een samenvatting (`LEESMIJ.md`: soepelheid, traagste plekken, sensoren en fouten tijdens deze rit). Vermogen en hartslag gaan alleen mee als je dat aanvinkt (`ritdelen.py`).
- **Vast vermogen zonder training**: E zet het aan op wat je nu trapt, + en − veranderen het met 5 watt, E zet het uit. In de pauze laat de trainer los. Een training gaat altijd voor.
- **Rondkijken**: houd A (links), D (rechts) of X (achterom) vast. Een korte tik kijkt twee seconden (`kijken.js`).
- **Geluid harder en zachter** met 0 en 9, en een schuif in het fietsmenu. Elke computer onthoudt zijn eigen stand.

### Opnieuw bouwen nodig?
Nee.

### Getest
Alle tests, met nieuwe voor delen, kijken en vast vermogen. Een rit in de browser met de simulator, van start tot gedownloade zip. **Niet getest: een echte KICKR** op vast vermogen, en hoe hard het geluid klinkt.

## [15.19.1] · Sneltoetsen in beeld · 29 december 2026
Gemaakt door: Claude, op verzoek van de eigenaar.

### Nieuw
- **Alle sneltoetsen in het fietsmenu**: knop *Sneltoetsen*, of druk op **?**. De lijst staat opzij en je rijdt gewoon door. Instellingen toont dezelfde lijst (`toetsen.js`).

### Opgelost
- Met **T** kwam je nooit terug bij *Late middag*, de standaard.

### Opnieuw bouwen nodig?
Nee.

### Getest
Nieuwe test `tests/toetsen.mjs`: elke toets in de code staat in de lijst en andersom. Openen, sluiten en doorrijden bekeken in de demo. Niet getest: met een echte trainer.

## [15.19] · Het nieuwe beeld, lichter voor de laptop · 29 december 2026
Gemaakt door: Claude. ChatGPT vond de schaduwinstelling die de laptop voorbijliep en vroeg om twee soorten metingen in de Controleronde.

Een laptop laat standaard nog het klassieke beeld zien. Kies je bij *Beeldkwaliteit* het nieuwe beeld, dan krijgt hij nu een eigen, lichtere uitvoering met dezelfde kleuren, lucht en materialen als de desktop. Op de desktop verandert er niets.

### Veranderd, alleen op een laptop met het nieuwe beeld
- **Schaduw:** twee kaarten in plaats van vier, samen een vijfde van de schaduwpunten. Tot nu toe kreeg een laptop de vier grote van de desktop, wat er ook in zijn profiel stond. De voorste is scherp genoeg voor de wielen in de schaduw van je fiets; voorbij 150 meter staat er geen schaduw meer. Auto's, struiken en bomen houden verderop hun gewone schaduw (`SCHADUW` in `profiel.js`, `lagen.js`, `nabijebomen.js`).
- **30 beelden per seconde** als uitgangspunt, zodat er twee keer zoveel tijd per beeld is. Zelf 60 kiezen kan.
- **Scherper op een tv:** het venster mag nu 1920 x 1080 beeldpunten hebben. Het beeld wordt daarbinnen iets kleiner getekend en over meerdere beelden scherp opgebouwd.
- **Zonrand, autolak en lantaarns staan aan.** Die kosten bijna niets. Spiegelend water en lichtbundels blijven uit. *Extra effecten* heeft daarvoor een derde keuze.
- Omgevingsschaduw en zonnestralen gebruiken minder metingen per beeldpunt.

### Nieuw
- **De Controleronde meet twee dingen apart:** wat de computer kan zonder grens, en hoe gelijkmatig het beeld is tijdens het rijden met jouw instellingen. Bij dat laatste tellen alleen beelden die echt getekend zijn.
- **Wat kost het meeste?** Op vijf plekken tekent de ronde hetzelfde beeld steeds zonder één onderdeel (schaduw, gras, bomen, gebouwen). `LEESMIJ.md` krijgt daar een tabel van. Daarmee is na één ronde te zien waar er op een laptop nog iets te winnen is (`kosten.js`). Alleen met WebGPU.

### Opnieuw bouwen nodig?
Nee.

### Getest
Alle tests, met een nieuwe voor het laptopbeeld (`tests/laptopbeeld.mjs`). Plaatjes voor en na van een dorp, een open weg met lage zon en een bos. De desktop gebruikt dezelfde getallen als voorheen; dat staat nu in een test. Een Controleronde is hier helemaal afgereden, zonder videokaart. **Niet getest: een echte laptop.** Hoeveel sneller het is en of 30 beelden haalbaar is, moet zijn Controleronde laten zien.

## [15.18.2] · Werelden en ritten overleven een storing · 29 december 2026
Gemaakt door: Claude. Beide problemen zijn gevonden en nagebootst door ChatGPT bij het beoordelen van 15.18.1.

### Opgelost
- **Een nieuwe wereld komt er helemaal of helemaal niet.** Viel de NAS weg terwijl een nieuwe wereld de oude verving, dan bleef er een mengsel achter: nieuw wegennet en nieuwe tegels bij een oude beschrijving. Nu staat er een merkteken (`.wissel`) zodra de nieuwe versie compleet klaarligt. Blijft het omwisselen steken, dan maakt de app het af zodra iemand die wereld opent, of de pc bij het starten (`afmaken` in `pipeline.py`). Is een andere computer er net mee bezig, dan zegt de app dat.
- **Een training waarvan de route onderweg is aangepast, gaat na een herstart verder** op die aangepaste route, met dezelfde blokken. Tot nu toe begon er een nieuwe rit; wat je gereden had was wel bewaard. Alleen als het gebied intussen opnieuw gemeten is, kan het niet: dan kloppen de wegnummers niet meer.

### Opnieuw bouwen nodig?
Nee.

### Getest
Alle tests. Nieuw in `test_builder`: de NAS valt weg bij elke stap van het omwisselen, en daarna is de wereld steeds helemaal nieuw. Nieuw in `test_training`: het programma stopt na een aangepaste route en de rit wordt daarna op dezelfde route uitgereden. Niet getest: een echte NAS die wegvalt.

## [15.18.1] · Nagekeken: trainer en energiereserve · 29 december 2026
Gemaakt door: Claude, bij het controleren van 15.18.

### Opgelost
- **Energiereserve ophalen uit intervals.icu** gaf een te lage waarde. De app keek alleen naar je beste losse inspanning; in een rit met blokken vlak achter elkaar ga je vaak dieper. Nu rekent hij ook je drie diepste ritten van de laatste 90 dagen na (`uit_rit` in `reserve.py`), met je FTP van nu.
- **De reserve wordt niet meer vanzelf lager** als een zware rit buiten de 90 dagen valt. Bij een andere FTP hoort wel een andere reserve.
- ***Trainer kwijt* stond in beeld terwijl je voor het eerst verbond.** De melding komt nu alleen als een trainer die verbonden was tijdens de rit wegvalt. Lukt opnieuw verbinden een kwartier lang niet, dan staat er een knop *Probeer opnieuw*.
- **Viel Bluetooth weg terwijl er een opdracht liep**, dan telde die als gelukt en stond er *verbonden*. Viel hij weg tijdens het verbinden zelf, dan bleef de app denken dat hij verbonden was en kwam er niets meer binnen.
- **Weigert een trainer het doelvermogen**, dan vroeg de app het tot tien keer per seconde opnieuw. Nu wacht hij twee seconden.
- Mislukt het verbinden halverwege, dan laat de app de trainer of hartslagmeter weer los. Anders kon de volgende poging hem niet vinden.

### Veranderd
- In de demo van een trainingsrit staat nu ook wat er na het blok over is.

### Opnieuw bouwen nodig?
Nee.

### Getest
Alle tests; elke fout is eerst nagebootst en staat nu in `test_trainer` of `test_reserve`. De rekenwijze is vergeleken met intervals.icu op twee echte ritten: de arbeid boven FTP is gelijk en de diepste stand scheelt minder dan 0,2 kJ. Het scherm tijdens een training is bekeken op vier schermmaten. Niet getest: een echte KICKR die wegvalt, en ophalen met een echt account vanuit de app zelf.

## [15.18] · Energiereserve, hellingmeter en een trainer die terugkomt · 29 december 2026
Gemaakt door: Claude, op verzoek van Jeroen: de energiereserve naar voren gehaald, een hellingmeter rechtsonder en fijnere stappen op het klimbord.

### Rijden
- **Energiereserve in beeld** (W′, `app/reserve.py`): hoeveel arbeid je nog boven je FTP kunt doen. Boven je FTP loopt de balk leeg, eronder vult hij zich weer. Tijdens een blok staat erbij hoeveel er na dat blok over is, met een streepje op de balk; rijd je vrij, dan hoe lang je dit vermogen nog volhoudt. Na de rit zie je hoe diep je ging. Kom je onder nul, dan zegt de app dat je reserve groter is dan je had ingesteld, en hoeveel. Het is een schatting.
- **De waarde instellen** kan bij Instellingen, Atleet. Met *Ophalen uit intervals.icu* rekent de app hem uit je beste inspanningen van de laatste 90 dagen: de meeste arbeid boven je FTP in één keer, tussen 2 en 20 minuten. FTP en maximale hartslag komen mee. Er wordt pas iets bewaard als je op Opslaan drukt.
- **Hellingmeter rechtsonder** (`web3d/hoogtelijnen.js`): het percentage met de weg van 80 m achter je tot 420 m voor je. De schaal ligt vast, dus 10% ziet er altijd even steil uit. Wordt het duidelijk steiler, dan staat erbij hoe steil en over hoeveel meter.
- **Klimbord in stappen van 100 meter**, en 50 meter bij een korte klim (`venster` in `klim.js`). Eerst waren het altijd hooguit tien vakken, dus op een lange klim een kilometer per vak. Past de hele klim niet, dan schuift het bord met je mee en staat de hele klim als smalle balk eronder.

### Trainer
- **Valt Bluetooth weg, dan verbindt de app vanzelf opnieuw**, een kwartier lang, voor de trainer en de hartslagmeter. Zolang staat er *Trainer kwijt* in beeld. Is hij terug, dan krijgt hij meteen weer het doelvermogen of de helling.
- **De app luistert naar het antwoord van de trainer.** Dat werd weggegooid. Heeft een ander programma de besturing overgenomen, dan vraagt de app die terug en stuurt de opdracht nog eens. Weigert de trainer, dan staat dat bij de status. Een opdracht telt pas als hij is aangenomen.
- **Een half bericht geeft geen fout meer**: wat er wel in staat wordt gebruikt.
- Wachten op Bluetooth houdt de rit niet meer op.
- Idee: vergelijking met [Incyclist Devices](https://github.com/incyclist/devices) (MIT). De code is eigen.

### Soepeler
- **Bomen dichtbij** gaan per soort naar de videokaart, alleen als er bij die soort iets verandert. Een tegel die ver weg geladen wordt, laat de bomen om je heen met rust.
- **Gebouwdetails** gaan alleen naar de videokaart als er voor minstens één stuk iets anders gekozen is. Tot nu toe elke tien meter alles.
- **Het hoogteprofiel onderin** wordt één keer getekend in plaats van tien keer per seconde.
- **Trainen op een NAS**: het scherm bekeek bij elke verversing ruim 3300 keer een bestand of map. Nu 330 keer.

### Niet gedaan
- **Terrein in de verte lichter.** Gemeten in een open testgebied, klassiek beeld: de zes geladen tegels hebben samen 146.000 terreindriehoeken, van de miljoen die er per beeld getekend worden. Lichter maken van de verste helft scheelt dan hooguit een paar procent, met kans op grond die door de weg heen steekt.
- **Tempo op 75, 90 en 144 Hz** is nagelopen en blijft zoals het was. **KTX2** wacht op een meting op de laptop.

### Opnieuw bouwen nodig?
Nee.

### Getest
Alle tests, met nieuwe voor de trainer (een nagebootste KICKR die opdrachten weigert, niet antwoordt en halverwege een blok wegvalt), de energiereserve, het klimbord en het bijwerken van bomen en gebouwdetails (`test_trainer`, `test_reserve`, `klim.mjs`, `zuinig.mjs`). In een nagebootste training met vier blokken klopte de voorspelling voor het eind van het blok. Bekeken in een testwereld, in het nieuwe en het klassieke beeld. Niet getest: een echte KICKR die wegvalt, *Ophalen uit intervals.icu* met een echt account (het antwoord is nagebootst), en hoeveel soepeler het op de laptop is.

## [15.17] · Kasseien, eigen kleuren in de verte en betrouwbaarder bouwen · 27 december 2026
Gemaakt door: Claude, na de testrondes Groot-Limburg (15.16) en Vlaamse finale (15.15), en na een beoordeling van 15.16 door ChatGPT.

### Beeld
- **Kasseien, klinkers, beton en grind op de weg van de route**, waar de kaart dat zegt (`app3d/wegdek.py`). Tot nu toe was de route altijd asfalt, ook op de Paterberg en de Taaienberg, en lagen er in sommige streken op willekeurige plekken betonplaten. Je voelde de kasseien al wel. Werkt ook in werelden die er al staan: het wegdek wordt de eerste keer uitgerekend en bewaard in `dek.json`.
- **Beige bomen in de verte zijn weer groen, en elk stuk horizon heeft zijn eigen luchtfoto.** three.js deelt shaders tussen materialen die er van buiten hetzelfde uitzien, en kijkt niet naar de foto die erin zit. Alles kreeg daardoor de foto van wat het eerst getekend werd: in Limburg die van een bloeiende meidoorn, en op de horizon negen keer hetzelfde stuk land. Elk materiaal met iets eigens heeft nu een eigen naam (`eigenShader` in `gpu.js`).

### Bouwen
- **Luchtfoto's omrekenen gaat ruim drie keer zo snel**, met precies hetzelfde beeld. Het raster van een wereldtegel ligt recht op het noorden, dus elk stuk is een rechthoek (`_vakken` in `ortho.py`). Idee en eerste meting: ChatGPT. Alleen deze stap wordt sneller, niet het ophalen van de foto's.
- **Minder geheugen**: luchtfoto's blijven alleen nog bewaard voor tegels met gebouwen, en tot de daken klaar zijn. Een foto is 3 MB en een gebied heeft er honderden.

### Trainen
- **Wereld, wegennet en rit horen bij elkaar.** Elke gebouwde wereld heeft zijn eigen kopie van het wegennet (`net_pad` in `gebied.py`). Wordt een gebied opnieuw gemeten en gebouwd, dan kun je tot het laatst in de oude wereld blijven trainen.
- Een training die je na het opnieuw meten nog eens koos, bleef geweigerd met *Kies de training opnieuw*. Nu komt de nieuwe rit op de plek van de oude.
- **Alle gebieden bouwen** meldde *Alles staat klaar* terwijl een gebied steeds onderbroken was. Nu staat erbij welk gebied dat is. Iets wat alleen onderbroken werd (pc uit) krijgt vier kansen, iets wat mislukt twee.

### Controleronde
- Tijdens de stukjes rijden heeft de fietser nu echt snelheid. Trappen, overhellen en ander verkeer deden daar niet mee.

### Documentatie
- De voorpagina op GitHub is nu Engels ([README.md](README.md)), zodat meer mensen het project vinden. De Nederlandse staat in [README.nl.md](README.nl.md). Pas ze samen aan.

### Opnieuw bouwen nodig?
Nee. Gebieden die met 15.16 gebouwd zijn, blijven goed. Alleen zijwegen met kasseien worden pas grijs (nu bruinig, als klinkers) als een gebied een keer opnieuw gebouwd wordt.

### Getest
Alle tests, met nieuwe voor het wegdek, de luchtfoto's (beeldpunt voor beeldpunt gelijk op vier plekken op aarde), het opnieuw meten met een bewaarde training en een steeds onderbroken bouw (`test_wegdek`, `test_snelbouw`, `test_training`, `test_nacht`). Het wegdek is vergeleken met de echte kaart van de Vlaamse Ardennen: 13,7 km kasseien en klinkers en 34 km beton op 186 km weg, met de Steengat, Taaienberg, Paterberg en Schilderstraat op de goede plek. De verwisselde foto's zijn gemeten voor en na de reparatie. Bekeken in een testwereld, in het nieuwe en het klassieke beeld. Niet getest: op de pc van Jeroen, en hoeveel een heel gebied sneller bouwt.

## [15.16] · Echte rondes · 27 december 2026
Gemaakt door: Claude, na drie testrondes met 15.15 (Domaso, Bad Iburg, VAM-berg) en de opmerking dat duurritten bijna overal heen en weer gaan.

### Trainen
- **Een duurrit is weer een ronde.** Er waren twee oorzaken. De grote ronde door een gebied werd vaak niet gesloten, omdat de kilometers op waren voordat hij rond was. En de app zocht ritten met gokken. Nu legt `app3d/toerlus.py` eerst een gesloten ronde met wegen er dwars doorheen, en zoekt `app/lussen.py` gericht: wegen verdelen het land in vakken, en de rand van een paar vakken naast elkaar is altijd een ronde. Bij drie ritten van 1,5 uur in 15 gebieden was gemiddeld 79% van de weg nieuw, nu 93%. Teutoburgerwoud ging van 64, 59 en 56% naar 100, 99 en 96%. Rond het Comomeer (Domaso) blijft het rond de 70%: daar ligt gewoon te weinig weg.
- **Losse stukken aan één lange weg** krijgen een tweede verbinding, of vervallen als er geen belangrijke klim ligt (`zonder_schakels`). De weg van en naar een klim is niet meer dezelfde als het anders kan. Voor klimmen blijft altijd ruimte over naast de grote ronde.
- **Aantal kilometers weg per gebied** in de lijst. Bij een gebied dat nog niet gemeten is, staat er *ongeveer* bij.
- **Doelvermogen precies halverwege de zone** bij de standaardtrainingen (`standaard.py`): 65, 82,5, 97,5, 112,5 en 135% bij de gewone zones, en mee met je eigen zones bij Atleet. Rust en herstel blijven op 50%, want het midden van zone 1 is 27,5%. Zone 7 heeft geen bovengrens; daar rekenen we tot 1,2 keer de ondergrens (165%). Bij *over en onder* ligt het gemiddelde in het midden. De *sweet spot* lag op de grens van zone 3 en 4 en heet nu gewoon 3 x 12 minuten. Een .zwo-bestand en een training uit intervals.icu blijven zoals ze zijn.
- *Alles in één keer bouwen* heet nu **Alle gebieden bouwen** en legt uit dat het los staat van de gekozen training. Een gebied met een wegennet van een oudere versie komt opnieuw aan de beurt, ook als de wereld zelf met een nieuwe versie gebouwd is.

### Rijden
- **Rustiger remmen voor bochten**: 1,7 m/s² (was 3). In zijn echte ritten remt Jeroen met 1,3 tot 1,6.
- **Kleding, helm, bidons en gereedschap wegen mee**: standaard 3 kg, aan te passen bij Instellingen, Fietsen.

### Beeld
- **Witte heuvels in de verte bij een landsgrens.** De Nederlandse luchtfotobron geeft voorbij de grens geen fout, maar witte plaatjes; bij de Vlaamse finale waren alle 18.438 foto's leeg. Een leeg (stuk) foto wordt nu gevuld door de volgende bron (`_heel` en `leeg` in `ortho.py`). Dat geldt voor elke grens. Bestaande werelden krijgen op de desktop meteen een groene kleur op die plekken.
- **Bomen op een verre berg houden niet meer ineens op**: ze worden vanaf 2,8 km steeds dunner, tot 5,2 km (was een harde grens op 4,3 km).
- Geen stippen meer in de strepen op de weg (een fout uit 15.15).
- Geen houten hek meer waar de grond naast de weg veel hoger of lager ligt.
- Een zijweg vlak naast de route ligt op een helling veel minder scheef (`level_terrain`): op een helling van 30% en 14 meter van de route van 17 naar 8% dwars.

### Documentatie
Later op dezelfde dag toegevoegd; aan de werking van de app verandert dit niets.
- **Uitleg bij bijna 500 functies en klassen** in `app/`, `app3d/` en `web3d/`: wat eruit komt en waarom het er staat. Een script vergeleek de code voor en na: alleen de uitleg verschilt.
- [RONDLEIDING.md](docs/RONDLEIDING.md): de code van begin tot eind, met een woordenlijst. [BEELDEN.md](docs/BEELDEN.md): beelden uit de app, met welke code ze maakt.
- `test_uitleg` bewaakt dat nieuwe code ook uitleg krijgt. De afspraken staan in [CONTRIBUTING.md](CONTRIBUTING.md).

### Opnieuw bouwen nodig?
Ja, voor de nieuwe rondes moet elk gebied opnieuw gemeten en gebouwd worden. *Alle gebieden bouwen* doet dat vanzelf. Bewaarde trainingsritten horen bij het oude wegennet en moet je daarna opnieuw kiezen. Zones, remmen, gewicht, strepen en hekken werken meteen.

### Getest
Alle tests, met nieuwe voor de rondes, het midden van de zones, lege foto's en de nachtbouw (`test_lussen`, `test_snelbouw`, `test_nacht`). De wegennetten zijn opnieuw gekozen met de echte wegenkaarten van 15 gebieden, met benaderde hoogtes; op de pc van Jeroen kunnen de getallen dus iets anders uitvallen. De witte heuvels zijn nagebootst en bekeken. Niet getest: een echt gebied opnieuw bouwen, en de Bing-foto's over de grens.

## [15.15] · Na de eerste echte rit · 27 december 2026
Gemaakt door: Claude, na de eerste rit van Jeroen op de KICKR CORE (2 uur door Bad Iburg, 48,6 km, laptop in de garage).

### Tijdens het rijden
- **Pauze en menu zijn twee knoppen.** Het menu staat rechts in beeld en je rijdt gewoon door. Spatie is pauze, Esc of M is het menu.
- **Vermogen per 2% hoger of lager** met − en + naast de ERG-knop, zolang ERG aan staat. De knop laat het percentage zien. De toetsen + en − gaan nu ook per 2% (was 5%).
- **Minimap in- en uitzoomen** met − en + bij de kaart, met scrollen of met de toetsen komma en punt: van 200 meter tot 6 kilometer breed, daarna de hele route. De stand blijft bewaard. De kaart wordt alleen nog getekend als je bijna aan de rand bent, dus uitzoomen kost geen beelden per seconde.
- **Het stijgingspercentage rechtsonder heeft de kleur van de helling.**
- **Fijner klimprofiel** (`klim.js`): elke 10 meter zijn eigen hoogte en kleur (was 60 stukjes voor de hele klim, met één kleur per vak), hoogtelijnen, cijfers met een decimaal en de steilste 50 meter aangewezen.

### Verkeer en wegen
- **Rechtsom een rotonde op, linksom eroverheen** (`rijrichting` in `gebied.py`, `Net.dicht` in `wegennet.py`). Een gebied nam van een rotonde vaak alleen de korte kant mee, en wist niet welke kant je op mag. Nu hoort de hele rotonde erbij, en ook van een weg met twee rijbanen allebei de kanten. Eenrichtingswegen die voor fietsers open zijn, blijven dat.
- **Voetgangers blijven aan hun eigen kant.** Buiten het dorp moest iedereen links lopen, dus wie rechts liep stak bij het plaatsnaambord ineens over.

### Hoogte buiten Nederland
- **Laserhoogtes voor de rest van Europa** (`Laser` in `dem.py`, tegels van Mapterhorn). De oude kaart heeft een punt per 30 meter en telt boomtoppen mee als grond: aan een bosrand in Bad Iburg reed je daardoor 19,8% op een weg die in het echt ongeveer 8% is. Over de eerste 25,6 km van die rit was het 556 hoogtemeters, met de laserhoogtes 477. Waar geen laserhoogte is, blijft de oude kaart de terugval.

### Beeld
- **Elk land zijn eigen vlag** (`vlaggen.js`); in Duitsland wapperde een Nederlandse. Wapens op een vlag laten we weg.
- **Laptopstand:** boomstammen in de verte waren zo fel oranje dat het losse palen leken; ze zijn nu grijsbruin, ook in herfst en winter (`tools/woodland.py`). De happen in de kantstrepen waren slijtage die veel te grof was: nu kleine schilfers. De witte rafelrand op de horizon bij licht bewolkt weer is weg. De bosgrond is bruin in plaats van donker blauwgroen. Heide bloeit alleen nog in de zomer.

### Opnieuw bouwen nodig?
Voor de hoogtes en de rijrichting wel: breng een gebied opnieuw in kaart en bouw het opnieuw. Buiten Nederland hoort dat bij elk gebied, in Nederland alleen als je de rotondes goed wilt hebben. Bewaarde trainingsritten horen bij het oude wegennet en moet je daarna opnieuw kiezen. *Alles in één keer bouwen* doet dit vanzelf. De rest werkt meteen in bestaande werelden.

### Getest
Alle tests (nieuw: `test_rijrichting`, `vlaggen.mjs`; uitgebreid: `test_elevation`, `test_nacht`, `klim.mjs`). De rijrichting op de echte wegen van Bad Iburg, Nijmegen, Veluwezoom en VAM-berg: geen enkele rotonde verkeerd om. Alle nieuwe knoppen en toetsen in een echte rit met de simulator. De laserhoogtes in de browser vergeleken met de gereden rit, en op 16 plekken in Europa gekeken of ze er zijn (Toscane alleen grover). Niet getest: een gebied meten en bouwen met de laserhoogtes op Windows, de nieuwe knoppen op de laptop zelf, en hoeveel beelden per seconde het scheelt.

## [15.14] · Elk gebied zijn eigen karakter, en alles in één keer bouwen · 27 december 2026
Gemaakt door: Claude, na opmerkingen van Jeroen.

### Karakter per gebied
- **Elk van de 27 gebieden heeft eigen kenmerken** (`web3d/karakter.json`): muren, daken, luiken en vakwerk, planten per hoogte, wegdek, kleur van rots en grond, vee, wild en vogels. Ook een route die je zelf toevoegt krijgt ze, als hij in zo'n gebied ligt. Hoe het werkt staat in [STREKEN.md](docs/STREKEN.md).
- **Sneeuw en boomgrens volgen de hoogte en het jaargetijde.** In de Dolomieten ligt er in de winter sneeuw vanaf ongeveer 1050 meter, in de zomer pas boven 3050. Onder de boomgrens worden bomen lager en krommer, erboven groeit niets hoogs meer en wordt gras puin. De weg is geveegd en nat. Buiten de gebieden volgt dit uit de breedtegraad.
- **Zeven nieuwe bomen**: lariks, steeneik, parasolden, Canarische den, sinaasappelboom, amandelboom en palm.
- **Zes koeienrassen, geiten, heideschapen en haflingers**, en boven de boomgrens marmotten, gemzen en steenbokken (`dieren.js`). In de winter staan de koeien op stal. Boven de Pyreneeën cirkelen gieren, langs de Rivièra vliegen meeuwen, en over Drenthe trekken in lente en herfst kraanvogels.
- Waar niemand met baksteen bouwt, staan ook geen bakstenen flats en garages meer.

### Trainen
- **Een kaart naast de voorgestelde rit** (`ritkaart.js`), met de blokken in dezelfde kleur als in het profiel. Wijs iets aan op de kaart en het profiel loopt mee, en andersom.
- **Alles in één keer bouwen** (`nacht.py`): alle gebieden, losse rondes en eigen routes achter elkaar. Elke nacht van 23.00 tot 7.00 uur, of meteen tot alles klaar is, of alleen de kaarten. De pc valt niet in slaap. Na een herstart gaat het verder. Wat mislukt, krijgt één herkansing.
- **Duurritten mogen weer over heuvels**, maar niet steeds over dezelfde klim (`_rondjes` in `training.py`). Gemeten in vier bestaande gebieden: de meters die je voor de tweede keer klimt, gaan van gemiddeld 190 naar 90 per rit.

### Vrij fietsen
- **Rondes over bekende klimmen rijden door het trainingsgebied** (`rondenet.py`), zodat je niets dubbel bouwt. Dat geldt voor 16 van de 20 rondes. De Kemmelberg, Hoei, Esneux en La Roche liggen te ver weg en houden een eigen wereld. Een ronde die al een eigen wereld had, houdt die tot het gebied klaar is.
- De Vlaamse Ardennen lopen nu van de Kluisberg tot Geraardsbergen, de Ardennen van Remouchamps tot Stavelot. De bekende klimmen zitten altijd in het wegennet van hun gebied.

### Kaart
- **De grote kaart is nu OpenStreetMap** met je route erop (`osmkaart.js`), en ruimer uitgesneden. Zonder internet zie je de kaart uit de wereld zelf, zoals eerst.

### Opnieuw bouwen nodig?
Voor de huizen wel. Planten, dieren, sneeuw, boomgrens, wegdek, kleuren en de kaarten werken meteen in bestaande werelden. Gebieden die met 15.13 in kaart zijn gebracht, missen soms een bekende klim: klik bij zo'n ronde op *bouwen*, dan wordt het gebied opnieuw gemeten.

### Getest
Alle tests (nieuw: `test_karakter`, `test_nacht`, `karakter.mjs`, `osmkaart.mjs`; uitgebreid: `test_rondes`, `test_training`). Eén dorp aangekleed als de Dolomieten in de winter en als Mallorca in de zomer, en bekeken. De kaarten met nagemaakte kaartstukken, want OpenStreetMap is hier niet bereikbaar. Niet getest: een echt gebied met echte kaartgegevens, het wakker houden van Windows, een hele nacht bouwen, en de kleuren van de andere 25 gebieden in beeld.

## [15.13] · Grote gebieden, voortuinen en vlakke duurritten · 27 december 2026
Gemaakt door: Claude, na negen testrondes en opmerkingen van Jeroen.

### Trainen
- **27 grote gebieden in plaats van 37 kleine** (`app3d/gebieden.json`): Zuid-Limburg, Nijmegen, Utrechtse Heuvelrug, VAM-berg, Teutoburgerwoud, Winterberg, Domaso en twintig bekende fietsbestemmingen in Europa. De oude staan in `gebieden_oud.json` en verschijnen alleen nog als er een wereld van gebouwd is. Bewaarde ritten blijven werken.
- **Genoeg weg voor twee tot drie uur**: een groot gebied krijgt eerst een ronde langs de rand en verbindingen door het midden (`_toerlus` in `gebied.py`), daarna komen de klimmen eraan vast. Samen ongeveer 100 tot 120 km weg.
- **Duurritten zoeken vlakke, nieuwe wegen** (`_rondjes` in `app/training.py`). Ook tempoblokken in een duurrit gaan over vlakke weg. Klimmen zoekt de app alleen voor zwaardere blokken.
- De kaart heeft een uitsnede *Dichtbij* en *Heel Europa*, en namen vallen niet meer over elkaar.

### Bouwen
- **Bouwen gebeurt in een eigen programma** met lagere voorrang (`app3d/bouwproces.py`). De server bouwde zelf, en kwam dan nauwelijks toe aan het versturen van een landschap: routes laadden traag of leken vast te zitten.
- **De vorige wereld blijft te rijden** terwijl hij opnieuw gebouwd wordt. Bouwen gebeurt op de eigen schijf; pas aan het eind komt de nieuwe wereld in de bibliotheek (`neerzetten` in `pipeline.py`).
- **Een laptop laat het bouwen aan de pc over**, en bouwt alleen zelf als er geen andere computer is of die het een kwartier laat liggen. Nooit tijdens een rit.
- De laadbalk verdeelt zich eerlijker: de helft is voor het landschap.

### Kaart
- **Geen eilanden meer in het Comomeer** (`zelfde_kleur` in `kaart.py`). Water werd herkend aan zijn kleur, en die varieert bij het bouwen een beetje. Bestaande kaarten worden één keer hersteld: gaten kleiner dan 3 ha verdwijnen.
- **De minimap hapert minder**: grote bossen en wegennetten zijn vooraf in vakken van 200 m geknipt (`indexMap`). Eerst werden ze tien keer per seconde helemaal getekend.

### Beeld
- **Voortuinen van de gevel tot de stoep** (`tuinen.py`): gazon zonder bermgras, een haag, muurtje of hekje langs de stoep en tussen de buren, soms een oprit of een boompje. Bij flats en scholen een gazon.
- **Meer echte namen** (`functies.py`, `puien.js`): een merknaam als de kaart geen naam heeft, meer winkels naast elkaar, en kleine borden voor praktijken, werkplaatsen en huizen met een eigen naam.
- Naast en tussen winkels ligt stoep in plaats van een reepje gras. In het dorp is het gras gemaaid.
- Een gebouw dat in de kaart nog 'in aanbouw' heet, maar in het gebouwregister al een dak heeft, staat er gewoon. Er staat geen boom meer voor de camera bij de start.

### Verwijderd
- `start3d.bat`, de oude naam van `start.bat`. Een oude snelkoppeling daarnaar werkt in de nieuwe map niet meer: draai `install.bat`.

### Opnieuw bouwen nodig?
Voor tuinen, namen en de nieuwe gebieden wel. Eilanden, minimap, laden en duurritten werken meteen.

### Getest
Alle tests (nieuw: `test_dorp`; uitgebreid: `test_builder`, `test_training`). Een stuk Bad Iburg gebouwd uit echte kaartgegevens en bekeken. Het bouwprogramma op Linux een hele wereld laten bouwen en neerzetten. Grote gebieden alleen met een nagebootst wegennet: OpenStreetMap is hier niet bereikbaar. Niet getest: het bouwprogramma op Windows, de bouwtijd van een groot gebied en het verschil in beelden per seconde.

## [15.12.1] · Nieuwe versie start echt · 26 december 2026
Gemaakt door: Claude, na een logboek en een testronde van Jeroen.

### Starten
- **Een nieuwe versie sluit een oude die nog openstaat** (`app/start.py`, aangeroepen door `start.bat`). Tot 15.12 bleef de browser de oude tonen, terwijl de nieuwe het in een onzichtbaar venster steeds opnieuw probeerde: 5336 keer in vier uur. uvicorn stopt bij een bezette poort met code 3, en die betekende in `start.bat` 'opnieuw beginnen'.
- Is er in de oude versie een rit bezig (vanaf 15.12.1 te zien), dan blijft die open. Draait dezelfde of een nieuwere versie al, dan gaat alleen het scherm open.
- Automatisch starten bij het inloggen wijst voortaan naar de nieuwste versie.

### Beeld
- **Gebouwen op meer dan 90 m van de weg hebben ramen** (`ramen_ver` in `app3d/buildings.py`). Eerst waren het blinde muren.
- **Een kasteel is geen fabriekshal meer** (`burcht` in `app3d/bouwboek.py`). Kastelen en kloosters in Duitsland, met hun kerk, krijgen lichte pleister.
- **Zachtere omtrek van loofbomen** tegen de lucht: losse, ijle twijgen buiten de kroon, en een twijg wordt bovenaan niet meer recht afgesneden (`web3d/bomen.js`).

### Opnieuw bouwen nodig?
Voor ramen in de verte en het kasteel wel. De bomen en het starten werken meteen.

### Getest
Alle tests (nieuw: `test_start` en `test_verre_ramen`). Schloss Iburg gebouwd uit echte kaartgegevens en bekeken. Een draaiende 15.11 is op Linux door deze versie vervangen. Niet getest: het sluiten van oude vensters op een echte Windows-pc.

## [15.12] · Je rit raakt niet kwijt · 26 december 2026
Gemaakt door: Claude, na een beoordeling door ChatGPT van het voorstel om te vertrekken tijdens het bouwen.

### Veilig opnemen
- **Elke seconde bewaard op deze computer** (`app/opname.py`). Tot 15.11 stond een rit tot het eind alleen in het geheugen en ging hij daarna rechtstreeks naar de NAS. Nu ontstaat eerst hier een complete rit; daarna gaat hij naar de bibliotheek. Is die er niet, dan probeert Garagefiets het elke minuut opnieuw.
- **Verder rijden waar je was** na een weggevallen verbinding, een herladen pagina of een herstart van Garagefiets, tot een kwartier later. Daarna wordt het gewoon een opgeslagen rit. Dat gebeurt ook als je een andere route kiest. Op het startscherm staat dan *Opslaan en opnieuw beginnen*.
- **Slaapstand**: de tijd dat de computer sliep is pauze. Je schiet niet vooruit.
- Twee ritten in dezelfde minuut overschreven elkaar. Ze krijgen nu elk een eigen naam.

### Landschap
- **Een stuk dat niet laadt, wordt opnieuw geprobeerd**: na 3 seconden, daarna met steeds langere tussenpozen tot een minuut (`wachttijd` in `web3d/tegelplan.js`). Een ontbrekend gegevensbestand telde soms als goed geladen; ook dat is opgelost.

### Bouwtijd meten
- Na elke bouw staat in het logboek hoeveel tijd elke stap kostte, en een schatting van wanneer je had kunnen vertrekken als alleen de eerste vijf kilometer klaar hoefden te zijn (`app3d/klok.py`).

### Opnieuw bouwen nodig?
Nee.

### Getest
Alle tests (nieuw: `test_opname`), en in een echte browser: Garagefiets hard afgesloten tijdens het rijden, de pagina herladen en stukken landschap die eerst niet laadden. Niet getest: Windows, een echte NAS die wegvalt, echte slaapstand en de KICKR.

## [15.11] · Sneller bouwen · 26 december 2026
Gemaakt door: Claude. De eigenaar wilde fietsen, maar het bouwen van Zuid-Limburg (64 km) duurde 29 minuten.

### Sneller bouwen
- **Meer kernen**: wegen en terrein worden per tegel over hooguit zes processen verdeeld (`app3d/ploeg.py`). Lukt dat niet, dan rekent het hoofdprogramma zelf verder.
- **Lange routes**: elke tegel zocht de hele route af, dus twee keer zo lang was vier keer zo traag (`verdeel()` in `app3d/straatvlak.py`).
- **Luchtfoto's** worden met acht tegelijk opgehaald, op de achtergrond, terwijl de wegen worden berekend (`vooruit()` in `app3d/ortho.py`).
- **Volle kracht in Windows**: Windows 11 zet een programma met een geminimaliseerd venster op zuinige kernen. Tijdens het bouwen vraagt Garagefiets dat niet te doen.
- Losse hoogtes (bomen, borden) en blokjes van gebouwen worden sneller berekend.

### Mooier
- **Akkers** beginnen in een rechte lijn langs de weg in plaats van met een kartelrand (`_rand()` in `app3d/velden.py`).
- **Huizen op een helling**: een sokkel hoger dan een halve meter heeft de steen van de muur. Hij was donkerbruin en leek op kale grond (Zuid-Limburg, punt 57).

### Opnieuw bouwen nodig?
Alleen als je de akkers en sokkels wilt zien.

### Getest
Alle tests (nieuw: `test_snelbouw`). Een proefroute van 29 km ging van 168 naar 123 seconden op twee kernen; de versnelling zelf gaf dezelfde tegels. Niet getest: Windows, zes processen, en het ophalen van echte luchtfoto's.

## [15.10.3] · Sneller op lange routes · 26 december 2026
Gemaakt door: Claude, naar aanleiding van de Controleronde door Zuid-Limburg (64 km).

### Sneller
- **Bomen en dorpen in de verte** worden per blok van 1500 m getekend in plaats van per tegel van 250 m (`web3d/verteland.js`). Op open plekken in Zuid-Limburg waren dat 1817 van de 2532 tekenopdrachten, ook voor stukken route op 20 km afstand. Het beeld blijft gelijk: elke boom en elk huis staat er precies één keer.

### Opnieuw bouwen nodig?
Nee.

### Getest
Alle tests (nieuw: `tests/verteland.mjs`). Niet getest: hoeveel het scheelt op een echte videokaart.

## [15.10.2] · Bouwfout in de Veluwezoom · 26 december 2026
Gemaakt door: Claude, naar aanleiding van het eerste logboek van de eigenaar.

### Opgelost
- **Bouwen stopte met `'float' object is not subscriptable`** (gebied Veluwezoom, bij *bomen en groen*). Een huis met een geschat dak zette zijn eigen diepte in de variabele van de wegbreedte (`app3d/world.py`). In werelden die wel afkwamen kon het groen daardoor iets te dicht bij of te ver van de weg staan.
- **Map met routes niet bereikbaar** (NAS uit of schijf Z: niet verbonden): je ziet nu in gewone taal wat er is, in plaats van een leeg menu.

### Opnieuw bouwen nodig?
Alleen Veluwezoom, omdat die mislukt is.

### Getest
Alle tests (nieuw: `test_vangnet`). Niet getest: Veluwezoom met echte kaartgegevens.

## [15.10.1] · Trainerknop in het hoofdmenu · 26 december 2026
Gemaakt door: Claude, na de eerste koppeling met de KICKR CORE en een Controleronde in Bad Iburg.

### Opgelost
- **Trainer verbinden in het hoofdmenu** werkt. De simulator telde als verbonden trainer, waardoor de knop niets deed. Lukt het verbinden niet, dan zie je nu waarom, en bij een verbonden trainer kun je opnieuw verbinden.
- Meldingen in het hoofdmenu, zoals *Laden mislukt* en *Het logboek staat bij je downloads*, waren nooit te zien. Nu wel.
- Graspollen en varens in een donker bos zijn niet meer felgeel, en dennenstammen niet meer donkerrood.

### Opnieuw bouwen nodig?
Nee.

### Getest
Alle tests, en de knop in de browser met nagebootste antwoorden van de trainer. Niet getest: de kleuren op een echte videokaart.

## [15.10] · Sneller, en een laptopstand · 26 december 2026
Gemaakt door: Claude, naar een technische opdracht van ChatGPT. De eigenaar koos hieruit stap 1 en 2. Uitleg: [docs/SNELHEID.md](docs/SNELHEID.md).

### Nieuw
- **Laptopstand** (`web3d/profiel.js`). Instellingen, Beeld, *Soort computer*: automatisch, desktop, laptop of zuinige laptop. Dichtbij blijft het beeld zoals het was, verderop wordt het eenvoudiger. Gaat het te traag, dan gaat eerst de verte omlaag, dan het tempo naar rustig 30, en pas daarna iets van dichtbij.
- **Beelden per seconde** is te kiezen: automatisch, 30 of 60.
- **Herkenning van moderne laptops.** Ingebouwde AMD-chips (zoals Radeon 780M en 890M) werden voor een losse videokaart aangezien, en een losse Intel Arc voor een laptop. In de instellingen staat nu wat er herkend is.
- Het logboek noemt de stand, het tempo, de scherpte en het aantal beelden dat echt getekend is.

### Sneller, op elke computer
- Gras, bloemen, ondergroei en verkeer zoeken de weg bijna drie keer zo snel op, met hetzelfde antwoord (`web3d/wegindex.js`).
- Gras wordt niet meer helemaal opnieuw berekend als er ver weg een stuk landschap binnenkomt.
- De lijst van te laden stukken wordt acht keer per seconde gemaakt in plaats van bij elk beeld (`web3d/tegelplan.js`).
- Water dat niet in beeld kan zijn krijgt geen spiegelbeeld meer.

### Opgelost
- De balk *Landschap laden* kon blijven staan, bijvoorbeeld op 6 van 8: hij telde stukken achter je mee die nooit geladen worden.
- Op heel lange routes konden verre kerken en huizen wegvallen. Nu worden alleen de bomen uitgedund (`app3d/verteland.py`).
- Een mislukt stuk landschap hield de omslagfoto en de Controleronde op.
- De Controleronde noemde in het klassieke beeld een te lage resolutie.
- De laptop begon in de standaardstand (WebGPU) met al het gras en alle bomen.

### Niet veranderd
Het beeld op de desktop: zelfde zicht, bomen, gras, schaduw, effecten en scherpte als in 15.9.

### Opnieuw bouwen nodig?
Nee. Alleen de kerken en huizen op heel lange routes zie je pas na opnieuw bouwen.

### Getest
Alle tests (nieuw: `tests/profiel.mjs`, uitbreiding van `test_verteland`) en een functieproef waarin de app start als desktop en als Intel- en AMD-laptop. Niet getest: een echte laptop en beelden per seconde. De grenzen van de laptopstand zijn startwaarden; een logboek van een gewone rit moet uitwijzen of ze kloppen.

## [15.9] · Verte, ramen en bomen · 25 december 2026
Gemaakt door: Claude, naar aanleiding van schermfoto's van de eigenaar (Camerig) en zijn Controleronde in Domaso.

### Nieuw
- **Het land in de verte is gevuld** (`app3d/verteland.py`, `web3d/verteland.js`): bossen, hagen, losse bomen, dorpen en kerken tot ruim 4 km van de route. Waar bos en bebouwing liggen komt uit ESA WorldCover; de losse bomen en huizen zelf zijn verzonnen. Weiland en akkers hebben er nu percelen met eigen kleur, met de hagen op de grens. Buiten de geladen tegels zie je de echte huizen alvast als eenvoudige vorm.
- **Ramen** (`ruit()` in `web3d/gpu.js`): achter elke ruit zit een kamer die met je blik meedraait, met per raam andere meubels, gordijnen, vitrage of een rolgordijn. Het glas spiegelt de lucht en een verzonnen overkant van de straat, van opzij sterker dan van voren. Als het schemert brandt er in een deel van de kamers licht. De techniek heet 'interior mapping' (Joost van Dongen, 2008).

### Veranderd
- **Kozijnen** zijn slanker en steken uit, met de ruit erin terug. Tot nu toe lag het glas vóór het kozijn.
- **Bomen en struiken**: twijgen zijn kleiner, geknikt en met meer per tros; de kroon wordt als één geheel belicht in plaats van als losse ballen; blad is minder geel en de schaduwkant minder zwart. Tot 72 m (was 65) staat er een boom met losse twijgen.
- **Minder nevel** bij helder weer: heuvels en bergen houden hun vorm en kleur. Mist blijft mist.
- **Minder zon op de weg in het bos**: in dicht bos is de schaduw van een kroon breder dan de kroon zelf en gaan de gaten tussen het blad deels dicht.
- Struiken staan verder van de weg, zodat ze niet over het fietspad hangen.

### Opgelost
- **Ontbrekende muur onder huizen op een helling** (Domaso, punten 10, 25 en 42). De sokkel zat een halve hoogte te laag.

### Opnieuw bouwen nodig?
Ja, voor het verre land, de sokkels, de nieuwe kozijnen en de plek van de struiken. Nevel, bosschaduw, bomen en het glas werken meteen, ook in bestaande werelden.

### Getest
Alle tests (nieuw: `test_verteland`), en foto's van proefwerelden op Linux zonder videokaart. Niet getest: Windows, beelden per seconde op een echte videokaart, en het verre land met echte kaartgegevens (de proef had verzonnen heuvels en bos). Niet onderzocht: de lijn bij de kruising (punt 18) en de kade van Domaso (punt 44).

## [15.8.2] · Logboek en voortgang van bouwen en laden · 25 december 2026
Gemaakt door: Claude, op verzoek van de eigenaar.

### Nieuw
- **Logboek** dat altijd doorloopt, ook tijdens het fietsen (`app/logboek.py`, `web3d/logboek.js`). *Logboek opslaan* staat bij Instellingen, in het pauzemenu en bij een mislukte bouw, en geeft één zipbestand. Erin: fouten van server en scherm, elke stap van een bouw met de duur, verbindingen, en tijdens een rit elke 15 seconden beelden per seconde en haperingen. Niet erin: sleutels, vermogen, hartslag en gewicht. Zeven dagen bewaard, op de computer zelf.
- **Voortgang van het bouwen** bovenin elk scherm (`web3d/bouwbalk.js`, `app3d/voortgang.py`): percentage, stap, hoe lang al, wat er wacht en waarom iets mislukte. Meldt het ook als een bouw langer dan 2 minuten stil is.
- **Voortgang van het laden**: het laadscherm noemt de stap en hoeveel stukken landschap binnen zijn, en blijft staan tot het startscherm klaar is.

### Veranderd
- Het zwarte venster toont geen gelukte opvragingen meer. Fouten vallen daardoor op.

### Opnieuw bouwen nodig?
Nee.

### Getest
Alle tests (nieuw: `test_logboek`), en in een browser op Linux: menu met nagebootste bouw, instellingen, zip opslaan en een wereld laden. Niet getest: Windows, een echte bouw van begin tot eind in beeld, en een lange rit.

## [15.8.1] · Precieze hoogte langs de grens · 25 december 2026
Gemaakt door: Claude, naar aanleiding van een serverlog van de eigenaar (ronde Camerig en Vaalserberg).

### Opgelost
- **Het AHN viel uit bij een route langs de grens.** De app vroeg ook Belgische vakken op. Na drie keer 'nee' dacht hij dat de dienst stuk was en gebruikte hij voor alle nieuwe vakken de grove hoogte, ook in Nederland. Vakken over de grens worden nu overgeslagen.

### Opnieuw bouwen nodig?
Alleen voor routes en gebieden in Nederland vlak bij de grens, zoals Zuid-Limburg. Bij opnieuw bouwen meet de app ook het hoogteprofiel van de route opnieuw.

### Getest
Nagebootste hoogtedienst met vakken aan beide kanten van de grens. Niet met de echte dienst van PDOK.

## [15.8] · Spiegelend water, lichtbundels en brandende lantaarns · 25 december 2026
Gemaakt door: Claude, met de skill `realistic-game-graphics` als leidraad, op verzoek van de eigenaar.

### Nieuw
Alleen in het nieuwe beeld (WebGPU). Alle twaalf effecten en waar ze zitten: [docs/EFFECTEN.md](docs/EFFECTEN.md).
- **Water spiegelt** de oever, bomen en huizen. Tot nu toe was het een egaal blauw vlak met een ruitjespatroon.
- **Lichtbundels**: de nevel ligt in de schaduw waar een boom of huis voor de zon staat, met banen licht ertussen.
- **Zonrand** om de renner en de fiets bij tegenlicht.
- **Lantaarns branden** als het schemert en 's nachts.
- **Autolak** spiegelt de hemel.
- Instelling *Extra effecten*, om te vergelijken of om het lichter te maken.

### Veranderd
- **Donkere hoeken** zijn iets beter te zien: waar een huis op de grond staat, onder auto's en in portieken.
- De gloed van de zon schijnt niet meer door muren heen.

### Opnieuw bouwen nodig?
Nee.

### Getest
Steeds dezelfde foto met één effect erbij: Bad Iburg bij de vijver, Bad Iburg in een straat en bij geparkeerde auto's, en een weg met tegenlicht. Extra effecten aan en uit starten zonder fouten. Alle tests. Autolak, lantaarns en lichtbundels zijn daarna nog sterker gezet; die laatste stand is alleen op een heel klein beeld bekeken. Niet getest: lantaarns midden in de nacht, beelden per seconde op een echte videokaart, Windows, en hoe het water beweegt tijdens het rijden.

## [15.7] · Elke streek zijn eigen berm, bouwjaren en daken · 25 december 2026
Gemaakt door: ChatGPT (de streekgegevens in één JSON) en Claude (omzetten, koppelen, aanpassen en controle), op verzoek van de eigenaar.

### Nieuw
- **Streekgegevens voor 14 streken** (`app3d/streken.json`, `web3d/streken.js`; uitleg en bronnen in [docs/STREKEN.md](docs/STREKEN.md)). Ze vullen alleen aan. Kaartgegevens, gemeten daken en wat de buurt zelf laat zien gaan altijd voor.
- **Bermen, struiken en gras per streek**: eigen soorten, kleuren, hoogte en bloeitijd. Werkt ook in werelden die al gebouwd zijn.
- **Bouwjaar, dakvorm en muur** van een woning zonder gegevens volgen de streek, en binnen 230 m van een kerk is een huis vaker oud.
- **Huizen in een rij horen bij elkaar**: het eerste huis kiest, de rest volgt.
- **Lantaarns** langs verlichte wegen en in de bebouwde kom, als de kaart ze niet zelf heeft.
- **455 verkeersborden** herkend op landcode en nummer. Nog niet elk bord heeft een model.
- Landbouwmachines, silo's en mestplaten bij boerenerven uit de kaart.

### Opgelost
- Zes ontwerpen voor vrijstaande huizen konden in de stad nooit gekozen worden.
- Dezelfde oranje bloem met klaver stond in elke streek.

### Opnieuw bouwen nodig?
Ja, voor huizen, rijen, lantaarns, borden en erven. De begroeiing werkt meteen.

### Getest
Alle tests, plus hetzelfde stratenplan in 14 streken en echte stukken van Bad Iburg en Nijmegen. Platte, lessenaars- en scheve daken op woningen: van 36 tot 44% naar 8 tot 29%. Niet getest: Windows, echte kaartgegevens buiten Nederland en Duitsland, machines op een echt erf (in de proefstukken lag er geen erf dichtbij), en andere seizoenen dan de zomer in beeld.

## [15.6] · Huizen uit de bouwdoos, en de handen weer aan het stuur · 25 december 2026
Gemaakt door: Codex (de bouwdoos, voor 15.4) en Claude (overzetten naar 15.5, keuzes, aanpassingen en controle), op verzoek van de eigenaar.

### Nieuw
- **474 ontwerpen voor gebouwen** (258 plus 216 families voor 14 streken): woningen, rijen, flats, boerderijen, winkels, kerken, scholen, hallen. De keuze volgt functie, streek, bouwjaar, buurt en maat. Omtrek, gemeten daken en hoogtes uit de kaart blijven leidend. Met dakkapellen, erkers, balkons, luiken, dakgoten en staldeuren.
- **Binnenplaatsen blijven open** en vleugels of torens met een eigen hoogte krijgen die ook.
- **Meer langs de weg**: verkeersborden op hun plek uit de kaart, lantaarns per straat, elf soorten hekken en muren, poortjes, schakelkasten, watertappunten, fietspompen, zonneparken, marktkramen, caravans met luifel, landbouwmachines en tuininrichting.
- **Knotwilgen, leilindes en treurwilgen**, gegroeid op dezelfde manier als de andere bomen.
- **Tegemoetkomende renners** met een beter lichaam, negen tenues en verschillende fietsen.
- Route-bruggen krijgen een dek met liggers, en leuningen van staal, hout, steen of beton als de kaart dat zegt.

### Opgelost
- **Losse handen en uitgerekte armen bij de renner** (fout in 15.5). Was het model pas klaar met laden als de fiets al op de weg stond, dan bleven de handen naast de fiets hangen. Het hing dus af van de snelheid van de computer.

### Niet overgenomen uit de bouwdoos
- De auto's en het bijbehorende verkeersplan: die van 15.5 zijn nauwkeuriger en houden zich aan de voorrangsregels.
- De boommodellen, behalve in de klassieke weergave voor de drie soorten die daar anders ontbreken.
- De 5.384 losse voorbeeldmodellen. De app maakt alles zelf; ze zouden alleen de map groter maken.

### Veranderd
- De vorm van een huis komt uit de bouwdoos, de steen of het pleisterwerk per streek, bouwjaar en straatje blijft in Nederland, Duitsland en omgeving zoals in 15.5. Anders werd driekwart van Bad Iburg rode baksteen.
- Losse voorwerpen uit de bouwdoos volgen met hun voet een lichte helling (tot 10%). In het pakket vielen ze daar weg.

### Opnieuw bouwen nodig?
Ja, voor gebouwen, borden, hekken en bruggen. De kaart wordt daarbij één keer opnieuw opgehaald. De reparatie van de renner, de nieuwe renners in het verkeer en de andere hekken en lantaarns werken meteen, ook in oude werelden.

### Getest
Alle tests. Twee echte stukken (Nijmegen 3,5 km, Bad Iburg 4 km) met 15.5 en 15.6 gebouwd en vergeleken: even snel klaar, wereldbestanden 14 en 23% kleiner, en op twee plekken 2 tot 3% minder tekenopdrachten. Een proefwereld met alle nieuwe voorwerpen, het klassieke beeld en een wereld van 15.5 in de nieuwe speler. Niet getest: Windows, een echte videokaart, en borden en bouwdelen met vers opgehaalde kaartgegevens.

## [15.5] · Een echte renner, rondes over bekende klimmen en een route die meedenkt · 25 december 2026
Gemaakt door: Claude, op verzoek van de eigenaar, naar vijf Controlerondes, twintig voorbeeldbeelden en twaalf punten.

### Nieuw
- **Rondes over bekende klimmen** bij Vrij fietsen: 20 rondes in Zuid-Limburg (Camerig, Vaalserberg, Eyserbosweg, Keutenberg, Cauberg en meer), Vlaanderen (Oude Kwaremont, Paterberg, Koppenberg, Muur, Kemmelberg en meer) en de Ardennen (Stockeu, La Redoute, Rosier, Muur van Hoei en meer). De app zoekt de klimmen en wegen op de kaart; de pc bouwt daarna de wereld.
- **De route past zich aan tijdens een training.** Rijd je in de rust harder of zachter dan gepland, dan wordt de weg naar de volgende klim langer of korter, of kiest de app een andere klim die even goed past. Alleen verderop: de weg vlak voor je wiel verandert nooit. Uit te zetten op de startkaart. Ligt een training niet op klimmen maar op glooiende weg, dan beginnen de blokken op de klok.
- **Nieuwe renner.** Eén lichaam met skelet (MakeHuman), met spieren, kledingnaden, een helm met luchtgaten en een bril. Man en vrouw.
- **Nieuwe auto's**: tien modellen, met een lichte versie voor in de verte. Auto's houden afstand, halen alleen in als er plaats is, slaan af, komen uit zijstraten, en geven voorrang aan rechts en bij haaientanden.
- **Eigen vorm voor gebouwen die er nog geen hadden**: garageboxen, bouwplaatsen, stacaravans, carports en overkappingen, tankstations, woonboten, trafohuisjes, silo's en tanks, blokhutten, bunkers, tribunes, parkeergarages, moskeeën, schoorstenen en hooibergen. Begraafplaatsen hebben graven, kruisen, cipressen, een haag en een poort.
- **Bruggen over kanalen en vaarten.** Elke weg die water kruist, krijgt een brug met landhoofden en leuningen, ook als de kaart er geen brug van maakt. Tot nu toe lag er een dam.
- **Opmerkingen.** Druk onderweg op O: de app bewaart het beeld, de plek en de metingen. Na de rit kies je wat eraan mankeert.
- **Controleronde.** Rijdt nu ook echte stukken en telt haperingen, bezoekt vanzelf bruggen, kruisingen, begraafplaatsen en bijzondere gebouwen, vergelijkt met de vorige ronde, en zet verdachte plekken bovenaan. Aan het eind tik je op de beelden die niet goed zijn.

### Veranderd
- **Trainingsritten zijn rondes.** Je eindigt waar je begon en rijdt veel minder heen en weer. Gemeten over vier gebieden en vier trainingen: 76% van de weg rijd je maar één keer (was 55%), en je keert gemiddeld 2 keer om in plaats van 6.
- **Wegdek** met echte steentjes, vlekken, scheuren en gladde wielsporen.
- **Bomen** met blaadjes op ware grootte. Sparren hangen niet meer over de weg. Bermen zijn rustiger.
- Trainingsgebieden krijgen bij het meten minder doodlopende wegen.

### Opgelost
- **Onscherp in de verte.** De app verlaagde de scherpte tot 55% terwijl niet de videokaart maar de processor de rem was. Dat hielp dus niets. Nu gaat de scherpte in dat geval meteen terug, en de processor heeft per beeld veel minder werk aan de renner.
- **Bouwen mislukt met "int64 is not JSON serializable"** (Domaso Livo 2).
- **Hoogspanningskabels zonder mast.**
- Op een trainingsrit klopten de zijstraten niet waar verkeer uit komt.

### Verwijderd
- De oude renners en hun gereedschap, de oude auto's en het oude asfalt.

### Opnieuw bouwen nodig?
Voor verkeer uit zijstraten, bruggen, masten, begraafplaatsen en de nieuwe gebouwen wel. Renner, auto's, wegdek, scherpte, rondes en aangepaste routes werken meteen. Een gebied opnieuw meten geeft betere rondjes.

### Getest
Alle tests; trainingsritten in alle 28 door de eigenaar gemeten gebieden; bijsturen in drie daarvan met een gesimuleerde renner die in de rust 25% zachter of 30% harder trapt (het blok begon gemiddeld 33 in plaats van 57 seconden naast het plan); de Limburgse rondes op echte wegen uit die gebieden; beelden in een browser zonder videokaart. **Niet getest:** Windows, een echte videokaart, de KICKR, en de rondes in Vlaanderen en de Ardennen op echte kaartgegevens (hier geen toegang tot OpenStreetMap).

## [15.4] · Echte straten, je training in beeld en een vlucht over de route · 24 december 2026
Gemaakt door: Claude, op verzoek van de eigenaar, naar vijf Controlerondes en zes schermafbeeldingen.

### Nieuw
- **Training tijdens het rijden.** Links staat een kaart met doel, resterende tijd of afstand en een meter die laat zien of je op je vermogen zit. Boven het hoogteprofiel ligt een balk met alle blokken. In de wereld rijd je onder een poort door aan het begin en eind van elk blok, met gekleurde lijnen langs de weg en afstandsborden. De laatste seconden tellen af. Elk blok wordt vanzelf een ronde, met het gemiddelde erbij. ERG zet je aan en uit met de knop of toets E.
- **Openingsvlucht.** Voor de start vliegt de camera over de wereld en landt achter de fietser. Uit te zetten op de startkaart.
- **Hele route op de kaart.** Via het pauzemenu, een klik op de minimap of toets J. Met klimmen, blokken en het hoogteprofiel.
- **Klimbord als doorlopende lijn** met percentages per stuk en de geschatte resterende tijd.
- **Een beeld en een beschrijving bij elk trainingsgebied.** Een maquette met de echte hoogtes en wegen, en de klimmen in oranje. Negen gebieden die nog nooit gemeten zijn, hebben een schets; na het meten tekent de app het echte beeld. Dat geldt ook voor eigen gebieden.
- **Kleding naar jaargetijde.** Winter: jack, lange broek, overschoenen en col. Herfst en lente: arm- en been- of kniestukken.
- **Gebouwen naar bouwjaar en plek.** Herenhuizen, jaren dertig, wederopbouw, jaren zeventig, nieuwbouw, portiek- en galerijflats, kantoren, hallen, boerderijen en stallen; in Duitsland ook vakwerk. Huizen uit dezelfde straat en tijd lijken op elkaar.

### Opgelost
- **Kaarsrechte wegen door het land.** Bij het samenvoegen van wegen in een gebied konden punten van twee wegen verwisseld raken. Daardoor liepen er in 15.2 en 15.3 kilometers rechte weg waar geen weg ligt. Alle gebieden die toen gemeten zijn, hebben dit.
- **Kruisingen en stoepen.** Alle verharding op een plek is nu één vlak met ronde hoeken, in plaats van losse linten over elkaar. Bochten zijn echt rond.
- **Huizen op een helling** staan op een afgevlakt stuk grond. Huizen aan de rand van de wereld konden op de hoogte van de start komen te hangen (bij de Posbank 80 meter in de lucht); dat is weg.
- **Lichte streep langs paden en wegen.** Het gras lag tien centimeter lager dan de weg, waardoor je er van opzij onderdoor keek.
- **Vangrails** lopen door als één lijn. Water heeft één peil per plas of gracht, met kademuur en deksteen waar huizen aan het water staan.
- **Landschap in de verte** sluit aan op het land dichtbij, zonder gat, en de nevel neemt met de afstand alleen maar toe.
- **Drukte** past bij de weg: meer mensen en auto's in de stad, meer fietsers in Nederland, geen wandelaars op drukke wegen buiten de kom.
- **Stilstaan op een steil stuk.** Met weinig watt op 15 procent of meer (een rustblok op de VAM-berg) kwam je helemaal stil te staan en niet meer weg. Nu kruip je door.
- **Heide** is bruingroen met paarse struiken in plaats van een roze vlakte. Struiken en sparren steken niet meer over het pad. Donkere blokken gras in weilanden zijn weg.

### Opnieuw bouwen nodig?
Ja. Meet de gebieden één keer opnieuw: Training, knop *gebieden opnieuw meten*. De wegenkaarten blijven bewaard, dus dat gaat sneller dan de eerste keer. Bouw losse routes opnieuw voor de nieuwe straten en huizen. Bewaarde trainingsritten in een opnieuw gemeten gebied kies je daarna opnieuw.

### Getest
- Gebouwd met de echte kaartgegevens van VAM-berg, Rijk van Nijmegen, Bad Iburg en Veluwezoom, en een nagebouwde gracht. Bekeken met eigen beelden en in de browser (klassiek beeld, zonder videokaart).
- Een trainingsrit op de VAM-berg in de demo: vlucht, poorten, blokken, klimbord en routekaart, zonder fouten.
- Volledige testreeks in orde, met nieuwe tests voor de rechte wegen, de zwevende huizen en de vlucht.
- Niet getest: ERG en rondes op de KICKR, het nieuwe beeld op een echte videokaart en de beeldsnelheid daar, en het opnieuw meten met de landelijke diensten (in de testomgeving is geen internet).

## [15.3] · Vloeiende bochten, twee duidelijke ingangen en kant-en-klare trainingen · 23 december 2026
Gemaakt door: Claude, op verzoek van de eigenaar.

### Nieuw
- Beginscherm met twee keuzes: **Vrij fietsen** (jij kiest de route) en **Training** (jij kiest een training, de app maakt er een route bij). Trainingsritten staan niet meer tussen de routes, maar bij *Training*, onder *Bewaarde ritten*.
- Negentien standaardtrainingen: VO2max, drempel, tempo, sprint, duur en herstel (`app/standaard.py`).
- Duurtrainingen krijgen ook een route: een rondrit door het gebied, zo vlak mogelijk en met weinig dubbele wegen. Is geen klim lang genoeg voor een blok (2 x 20 minuten bij Nijmegen), dan ligt het blok op glooiende weg.
- Trainingen verwijderen: eigen bestanden, standaardtrainingen (terug te zetten) en bewaarde ritten.

### Opgelost
- Houterige bochten. De rijrichting sprong per 2 meter weg; nu rijdt de fietser over één gladde lijn (`web3d/rijlijn.js`). Hij zet het hellen iets voor de bocht in, kijkt de bocht in, en stuur en camera volgen dezelfde lijn. De afstand loopt ook gelijkmatig door tussen de metingen van de trainer.
- OpenStreetMap ophalen duurde lang door kapotte reserveservers en oplopende pauzes. Nu weinig grote vragen, kapotte servers overslaan, en bij traagheid een tweede server erbij (`app3d/overpass.py`).
- Ritten ontwerpen in een gebied met veel klimmen gaat drie tot vier keer sneller.

### Verwijderd
- De meegeleverde rit Domaso naar Livo (277 MB) en het gebied Emmen. Een eigen GPX van Domaso blijft werken.

### Getest
- Bochten: grootste sprong in richting per beeld van 0,67 naar 0,03 graad op de proefritten; foto's in vier echte bochten van Bad Iburg.
- Overpass: servers nagemeten vanaf de pc van de eigenaar; de nieuwe ophaalcode zelf alleen met nagebootste servers.
- Alle negentien trainingen in Rijk van Nijmegen met echte wegen. Schermen doorgeklikt. Volledige testreeks in orde.
- Niet getest: een rit op de KICKR en het gevoel van de bochten op volle beeldsnelheid.
- Opnieuw bouwen: niet nodig.

---

## [15.2] · Veel meer klimmen · 23 december 2026
Gemaakt door: Claude, na "Voeg bij alle gebieden veel meer klimmen toe. Ik mis bijvoorbeeld Dak van Drenthe".

### Opgelost
- Een klim moest op een kruising eindigen. Liep de weg zonder kruising over de top heen, dan bestond de klim niet voor de app (Dak van Drenthe). Wegen worden nu ook geknipt op een top, een dal en een knik in de helling (`Graaf.knikken` in `gebied.py`).
- Een langere klim die over een kortere heen verder omhoog gaat, valt niet meer weg.
- Een klim over een weg zonder naam krijgt de naam van de bekende klim met dezelfde top, en anders "Klim naar 41 m".

### Nieuw
- Zes gebieden: Arnhem en Doorwerth, Groesbeek, Valkenburg, Slenaken en Noorbeek, Geulle en Elsloo, Landgraaf en Kerkrade. Er zijn er nu 38.
- Catalogus van 76 naar ruim 280 bekende klimmen. De nieuwe zijn per straat gemeten: wegen uit OpenStreetMap, hoogte uit het AHN.
- *Trainen* meldt het als een gebied nog met de oude regels is gemeten, met de knop *Opnieuw meten*.

### Veranderd
- Het wegennet per gebied mag ongeveer 1,6 keer zo lang zijn (hooguit 60 km) en tot 45 klimmen bevatten in plaats van 14. Bouwen duurt daardoor langer en een wereld wordt groter.

### Getest
- Met de echte wegen en hoogtes van de eigenaar: VAM-berg van 3 naar 8 klimmen, met Dak van Drenthe steil (470 m, 45 m) en lang (740 m, 45 m). Rijk van Nijmegen van 15 naar ruim 40; daar ontbraken aan de rand hoogtevakken.
- Bad Iburg helemaal gebouwd met de echte route, kaart en 5.603 Duitse gebouwen: 99 s, geen fout meer. Groot Nijmegen (61 km bouwroute): 234 s, 819 MB, 3 GB geheugen.
- Volledige testreeks in orde. Niet getest: de zes nieuwe gebieden en de buitenlandse gebieden met echte gegevens, en de beeldsnelheid in een groter gebied.
- Opnieuw bouwen: gebieden die je opnieuw meet. Gewone routes niet.

---

## [15.1.1] · Bouwen stopt niet meer op één kapot gebouw · 23 december 2026
Gemaakt door: Claude, na de melding "Bouwen is mislukt: TopologyException" bij Rijk van Nijmegen.

### Opgelost
- Een gemeten huis met een omtrek die zichzelf raakt, liet de hele bouw stoppen. Zo'n omtrek wordt nu gerepareerd, en als dat niet lukt telt alleen dat ene paar gebouwen niet mee (`doorsnede` in `dakvorm.py`).

### Getest
- De fout nagebootst en opgelost met 7.886 echte gebouwen uit 3DBAG en echte AHN-hoogtes rond Berg en Dal. De wegen daarbij waren nagemaakt. Volledige testreeks in orde.
- Opnieuw bouwen: alleen wat mislukt was.

---

## [15.1] · Echte hoogtes, huizen boven de grond en kloppende kruisingen · 23 december 2026
Gemaakt door: Claude, naar drie Controlerondes van de eigenaar (Bad Iburg, Rijk van Nijmegen, VAM-berg).

### Opgelost: drie bronnen die stil mislukten
- **AHN** (hoogte in Nederland): PDOK stuurt GeoTIFF met een compressie die `tifffile` alleen met een los pakket leest. Elke aanvraag mislukte daardoor, en de grove wereldwijde tegels kwamen ervoor in de plaats. Nu leest rasterio (GDAL) ze. Op de VAM-berg stijgen de fietspaden volgens het AHN tot 33 m, met 13 tot 14% over 100 m.
- **3DBAG** (echte daken in Nederland): de dienst telt vanaf 1; `offset=0` geeft een lege lijst zonder foutmelding.
- **basemap.de** (Duitsland): dak en muren hebben elk een eigen nummer. Alleen het dak bleef over, en dat lag op de grond: 98% van de 3.860 gebouwen bij Bad Iburg.

### Verbeterd
- Hoogte van wegen: mediaan van vijf punten en half zo sterk gladgestreken als de bron precies is.
- Huizen op een helling staan op de hoogte van de straat, met een stenen sokkel aan de lage kant.
- **Kruispunten** (`_kruispunten` in `zijwegen.py`): de belangrijkste weg houdt zijn strepen, ook als de route afslaat of oversteekt. De andere wegen krijgen haaientanden (Nederland) of een onderbroken stopstreep. Schuine aansluitingen laten geen driehoek gras meer over.
- **Verte**: heuvels en bergen tot 12 km blijven zichtbaar. In laagland was alles na 4,4 km weg. Het verre landschap reikt na opnieuw bouwen tot 14 km (was 9).
- **Boomschaduw**: lichtvlekjes van 5 tot 30 cm in plaats van ronde gaten van 2 tot 3 m.
- Gras hangt nog hooguit een paar centimeter over de rand van de weg. Putdeksels zijn rond, zonder lichte tegel eromheen.
- **Trainen**: gebieden met een grove hoogte tonen dat, met een knop *Opnieuw meten*. Het blad van een route noemt de hoogtebron.

### Fietsmodel nagerekend (`app/physics.py`)
- De snelheden kwamen overeen met de formules voor zwaartekracht, rol- en luchtweerstand. Drie dingen klopten niet helemaal:
- Er ging 3% kettingverlies af, terwijl een KICKR al achter de ketting meet. Bergop ben je nu ongeveer 3% sneller.
- De luchtdichtheid volgt nu temperatuur (met wind aan) en hoogte. Bij 5 graden is de luchtweerstand 7% hoger dan bij 25 graden.
- De trainer kreeg een vaste luchtweerstand (0,51). Nu die van jouw fiets: luchtdichtheid x CdA, rond 0,39.

### Opnieuw bouwen nodig?
Ja, voor hoogtes, huizen en kruispunten. Schaduw, gras, verte, putdeksels en het fietsmodel werken meteen. Trainingsgebieden in Nederland: eerst *Opnieuw meten*; bewaarde ritten daarin kies je opnieuw.

### Getest
- Volledige testreeks zonder internet, met nieuwe tests voor de vorm die PDOK, 3DBAG en basemap.de echt sturen, en voor kruispunten.
- Met echte gegevens: een stukje AHN van de VAM-berg en een huis uit 3DBAG door de nieuwe code gehaald.
- **Niet getest**: een hele wereld bouwen uit echte kaartdata, beeldsnelheid op een echte videokaart, de KICKR.

---

## [15.0] · De stijl 'late middag' · 23 december 2026
Gemaakt door: Claude. De eigenaar vroeg om de zeven stappen van [STIJL.md](docs/STIJL.md) te bouwen, naar de sfeer van zijn achttien voorbeelden. Techniek en sfeer zijn overgenomen, geen modellen, merken of logo's.

### Nieuw
- **Licht en kleur**: lage zon, goudgeel licht, blauwpaarse schaduw en een rustige lucht bij 'laat in de middag'. De andere lichtstanden zijn niet veranderd.
- **Wilde berm** (`berm.js`): vlekken lupine, klaproos, korenbloem en margriet per seizoen, en een houten hek of draad. Het gras is hoger en groeit over de rand van de weg.
- **Bomen**: brede bladvegen met een gouden en een donkere kant, meidoorn en appel in bloei, en een verre bosrand in drie lagen (`verte.js`).
- **De weg**: reparatievakken, dichtgesmeerde scheuren, vlekken en versleten strepen.
- **Dorpen**: voortuinen met muurtje, haag of hekje en een pad naar de deur (`tuinen.py`), dikkere kozijnen, hoekstenen, markiezen, en verweerde muren en daken.
- **Leven langs de route** (`sfeer.js`): luchtballonnen, vogels, grazende schapen en koeien, rook uit schoorstenen. Op de zwaarste klimmen en bij de finish staat juichend publiek achter hekken met spandoeken, met tekst op de weg.
- **Klimbord** (`klim.js`): op elke route verschijnt bij een klim de naam, de resterende meters en hoogtemeters, en de helling in blokjes. Het hoogteprofiel onderin heeft nu dezelfde kleuren als het hoofdmenu.

### Opgelost
- Planten met eigen kleuren (bloemen, pluimen) waren in het nieuwe beeld bijna wit: ze gaven licht in plaats van hun eigen kleur.
- Blokken bloemen met een rechte zaagrand in het gras. Ze zijn vervangen door de nieuwe berm.
- Putdeksels waren in laag licht zwarte gaten.
- Om de afstand onder het hoogteprofiel stond per ongeluk een kader uit een ander scherm.

### Opnieuw bouwen nodig?
Alleen voor voortuinen, de zwaardere gevels, rook en straatnamen op het klimbord. De rest werkt meteen in elke bestaande wereld, ook in Domaso. De vier voorbeeldwerelden zijn herbouwd.

### Getest
- Volledige testreeks zonder internet: in orde. Nieuw: `tests/klim.mjs` (begin, eind en naam van klimmen, geen valse klimmen op vlakke wegen).
- Beelden in Marktdorp, Bergweide, Sierra en Domaso, in het nieuwe en het klassieke beeld. Metingen staan in STIJL.md; niet elke plek haalt elk doel.
- Kosten op vier vaste plekken tegen 14.0: 12 tot 22% meer tekenopdrachten, 12 tot 34% meer driehoeken.
- **Niet getest**: een echte videokaart, de laptop, Windows, de KICKR, en een nieuw gebouwde wereld uit echte kaartdata.

---

## [14.0] · Trainen: ritten die bij je workout passen · 23 december 2026
Gemaakt door: Claude. De eigenaar vroeg om volgeladen standaardwerelden voor verschillende trainingen (maximaal, omslagpunt, tempo), waarbij de app van een .zwo-bestand zelf een route maakt, met afwisseling in klimmen en in gebieden. Zijn [Klimkaart](https://github.com/jeroenhut/Klimkaart) (76 klimmen in 30 gebieden) is de basis van de catalogus, de kaart en de kleuren.

### Nieuw
- **Tabblad Trainen** (`trainen.js`, `app3d/trainen.py`). Kies een workout (.zwo, .erg, .mrc of intervals.icu). Je ziet welke gebieden erbij passen en waarom, met per klim de tijd en de kJ op jouw FTP en gewicht. Daarna krijg je drie ritten met een hoogteprofiel en een tabel per interval.
- **Ontwerpen van een rit** (`app/training.py`). Elk interval ligt op een klim en eindigt op de top. Is een klim te lang, dan begint het interval halverwege. Is hij te kort, dan begint het iets voor de voet. De wegen ertussen vullen de rust. Dezelfde klim vaker rijden kost punten, zodat er afwisseling in zit. 30/30's en 40/20's worden als één blok op één klim gelegd.
- **32 gebieden** (`gebieden.json`), van de VAM-berg tot de Brocken en het Comomeer, plus eigen gebieden op plaatsnaam. *In kaart brengen* (`gebied.py`) haalt wegen en hoogtes op, zoekt alle klimmen en kiest een compact wegennet. De bouwer maakt daar één wereld van. Elke training krijgt daarna een eigen lijn door die wereld, zonder opnieuw te bouwen.
- **Tijdens de rit** hoort het blok bij de weg en niet bij de klok (`training.Plan`). Je ziet meters tot de top of tot de volgende klim. Het doelvermogen blijft staan tot je boven bent. De naam van de klim staat aan de voet op de weg. De trainer houdt je vermogen vast of volgt de echte helling, dat kies je bij de start. Na afloop zie je tijd, watt, kJ en stijgsnelheid per klim.
- **AHN-hoogtes** (`dem.py`): in Nederland komt de hoogte nu uit het Actueel Hoogtebestand (PDOK) in plaats van een wereldwijd model van tientallen meters grof. Geldt voor alle nieuw gebouwde werelden.

### Opgelost
- **Twee hoogtes op dezelfde weg** (`herhaling.py`): een route die twee keer over dezelfde weg gaat of zichzelf kruist, heeft daar nu één hoogte. Het tweede stuk wordt niet nog eens getekend. Domaso is handwerk en blijft zoals het was.
- Het workoutvenster lag onder de ronde kaart. Het staat er nu naast.
- De startstreep verdween onder het asfalt in het nieuwe beeld.
- Een workoutbestand met een spatie of haakje in de naam kon niet worden geladen.

### Opnieuw bouwen nodig?
Nee, bestaande werelden werken gewoon. Bouw je een Nederlandse route opnieuw, dan krijgt hij de AHN-hoogtes. Trainingsgebieden bouw je één keer, vanuit het tabblad Trainen.

### Getest
- Volledige testreeks zonder internet: in orde. Nieuw: `test_training` doorloopt de hele keten op een nagebootst gebied (`nepgebied.py`) en rijdt een training in versnelde tijd uit. Alle vier de intervallen eindigen op de top, binnen 1 seconde van de voorspelde tijd. De hele rit duurt 2.058 seconden tegen 2.093 voorspeld.
- Proef op ware grootte: 16 bij 16 km met 6.277 wegen in 7 seconden doorzocht, een rit ontwerpen in 0,3 tot 4 seconden.
- Beelden van voet, top en kruispunt in het nieuwe beeld; schermen op 1920x1080, 1366x768 en 420x860.
- **Niet getest:** de echte gebieden. OpenStreetMap en het AHN zijn vanuit de ontwikkelomgeving niet bereikbaar. De middelpunten van de gebieden zijn nagekeken met een plaatsnamenbestand; de klimmen zelf moeten op de pc blijken. Ook niet getest: een echte trainer, Windows en een echte videokaart.

## [13.4] · Geen geknipper meer, vloeiende randen, nieuw hoofdmenu, stijlplan · 22 december 2026
Gemaakt door: Claude. De eigenaar meldde dat schaduw steeds aan en uit ging en dat Duitse gebouwen mislukten, vroeg om betere anti-aliasing en een nieuw hoofdmenu, en stuurde voorbeelden van de stijl die hij mooi vindt.

### Opgelost
- **Schaduw en gras sprongen aan en uit.** De automatische kwaliteit zette ze uit bij minder dan 52 beelden per seconde en weer aan boven 58. Een pc die daar tussenin zat, bleef wisselen. Nu (`regelaar.js`) gaat alleen de tekenschaal op en neer. Gras, zicht en bomen gaan hooguit één keer omlaag en blijven dan zo; schaduw blijft in het nieuwe beeld altijd aan. Een stap omhoog die niet lukt, wordt steeds later opnieuw geprobeerd.
- **Duitse gebouwen: "unable to assign free hole to a shell".** Gemeten daken zitten vol splinters en punten die net niet passen. Eén zo'n dak gooide een heel vakje van 450 m weg, en na vier mislukte vakjes stopte de hele bron. Nu wordt zo'n dak op een raster samengevoegd (`samen` in `gebouwdata.py`), kost een onbruikbaar gebouw alleen zichzelf, en stopt een bron alleen als de dienst zelf niet antwoordt. Ook het aankleden kan een bouw niet meer laten stoppen (`veilig` in `dakvorm.py`).
- **Bloemen in afgezaagde blokken** langs de weg zijn nu losse pollen, dicht in het midden en ijl aan de rand.

### Nieuw
- **Vloeiende randen** (`taa.js`): temporele anti-aliasing. Elk beeld kijkt een fractie van een beeldpunt anders, en de laatste beelden worden over elkaar gelegd. Bladeren, gras, strepen en dakranden flikkeren niet meer. Het 3D-beeld mag daarbij op 55 tot 100% worden getekend terwijl het venster op volle scherpte blijft. Uit te zetten bij Instellingen, Beeld, Randen.
- **Hoofdmenu** (`menu.js`): het hoogteprofiel van de gekozen route is het landschap, de kleur van de weg is de helling. Erachter een foto uit de wereld zelf, die vanzelf wordt gemaakt en die je met S vervangt. Is er nog geen foto, dan staat er een avondlandschap met de heuvels van die route. Tijdens het bouwen loopt het profiel van links naar rechts vol. Seizoen, weer en licht kies je in één zin. Gegevens over de wereld en de bronnen staan onder *Over deze wereld*. Technische keuzes zijn verhuisd naar Instellingen, Beeld.
- **Stijl 'late middag'** ([docs/STIJL.md](docs/STIJL.md)): ontleding van de voorbeelden in meetbare doelen, en zeven stappen om er te komen. `tools/stijl.py` meet een schermafbeelding.

### Opnieuw bouwen nodig?
Voor de Duitse daken wel: klik bij Bad Iburg op *Over deze wereld*, *Opnieuw bouwen*. Vakjes die eerder lukten, blijven bewaard. De rest werkt meteen.

### Getest
- Volledige testreeks zonder internet: in orde. Nieuw: `tests/regelaar.mjs` (nagebootste computers en schermen van 50 tot 144 Hz, twintig minuten lang: er blijft niets knipperen), 260 rommelige daken in `test_gebouwen`, de omslagfoto in `test_pipeline`.
- De Duitse fout is nagebootst met willekeurige daken: eerst 1,5% van de gebouwen met precies deze melding, nu nul op 2.000.
- Randen: veertien beelden achter elkaar met rijdende camera, oud en nieuw naast elkaar, op 100% en 67% schaal. Rijdende lus: schaal loopt terug naar 55%, schaduw en gras blijven aan, venster vergroten gaat goed.
- Menu op 2560x1440, 1920x1080, 1366x768 en 420x860, ook tijdens het bouwen en na een fout.
- **Niet getest:** een echte videokaart (en dus of 60 beelden per seconde gehaald wordt), Windows, en de echte Duitse dienst met deze versie.

## [13.3] · Zuiniger tekenen, geheugenlek gedicht · 22 december 2026
Gemaakt door: Claude. De eigenaar vroeg of het tekenen efficiënter kan, bijvoorbeeld door de kaart achter je uit het geheugen te halen, zoals gewone games doen. Eerst gemeten, daarna aangepakt wat het meeste kostte. Het beeld is gelijk gebleven.

### Opgelost
- **Geheugenlek**: tegels die je achter je liet, verdwenen uit beeld maar bleven in het geheugen (±46 MB per 17 tegels, in Domaso na acht keer heen en weer van 235 naar 560 MB). three.js ruimt in WebGPU pas op als een voorwerp zelf 'dispose' meldt; dat gebeurt nu (`afmelden`). Het geheugen blijft nu vlak.
- **Buffers die elk beeld opnieuw verstuurd werden** (`DynamicDrawUsage`): van 3,1 naar 0,2 MB per beeld.

### Sneller
- **Schaduw** (was 60% van het tekenwerk): het vak vlak voor je elk beeld, de verdere vakken om de 2, 4 en 8 beelden, en meteen als je draait. Fietser, verkeer en klein spul gaan niet meer mee in vakken waar je ze niet ziet (`lagen.js`).
- **Bomen dichtbij** (`nabijebomen.js`): alleen wat in beeld staat, en per schaduwvak alleen wat daar schaduw werpt, met een lichtere boom.
- **Gras** per strook: achter de camera en in de dorpskern kost het niets meer, verderop minder sprieten per pluk.
- **Kaart laden**: eerst wat er langs de route aankomt, ook om de bocht. Wat achter je ligt gaat eerder weg. Een nieuwe tegel wordt in hapjes van 5 ms verwerkt.
- **Verkeer** buiten beeld wordt niet getekend. **Stilstaande voorwerpen** gaan niet meer elk beeld door de plaatsberekening. Het **hoogteraster** (`raster.js`) is compact geheugen in plaats van losse objecten. **Dubbele texturen** zijn samengevoegd (45 MB).

| Gemeten per beeld | Opdrachten | Driehoeken |
|---|---|---|
| Marktdorp, winkelstraat | 2.093 → 1.105 | 4,1 → 2,4 miljoen |
| Marktdorp, bos | 1.609 → 785 | 7,8 → 3,2 miljoen |
| Domaso, boulevard | 4.285 → 1.573 | 13,3 → 5,8 miljoen |
| Domaso, km 9 | 1.157 → 637 | 4,2 → 2,4 miljoen |

Haperingen bij het laden (taken langer dan 50 ms over 2,6 km Domaso): 1.115 → 202 ms.

### Nieuw voor ontwikkelaars
- `meting()` en `beelden(n)` in `world3d.js` tellen per tekenstap wat er getekend wordt en door wie.

### Opnieuw bouwen nodig?
Nee, werkt meteen in alle werelden.

### Getest
- Alle tests, nieuw `tests/raster.mjs`. Beelden van oud en nieuw naast elkaar (dorp, bos, veld, Domaso) in WebGPU, en WebGL 2 los bekeken.
- **Niet getest:** beelden per seconde op een echte videokaart of de laptop. De tellingen hierboven zijn exact, de snelheidswinst moet blijken.

## [13.2] · Echte gebouwen in heel Europa · 22 december 2026
Gemaakt door: Claude. De eigenaar vroeg of de app officiële 3D-gebouwen zelf kan ophalen bij het bouwen, en dan voor heel Europa, met realistische gevels en daken.

### Na opnieuw bouwen van een wereld
- **Echte dakvormen, vanzelf opgehaald** (`app3d/gebouwdata.py`): Nederland (3DBAG), Duitsland (basemap.de, alle deelstaten in één dienst), Zwitserland en Liechtenstein (swisstopo).
- **Frankrijk**: hoogte van goot en nok, verdiepingen, bouwjaar en materiaal per gebouw (BD TOPO).
- **Rest van de EU, Noorwegen en het VK**: hoogte, verdiepingen en bouwjaar (EUBUCCO). Huizen die in OpenStreetMap ontbreken, komen erbij.
- **Eigen bestanden**: CityGML, CityJSON of een zip daarvan in `<bibliotheek>/gebouwen`, bijvoorbeeld van Polen, Estland, Luxemburg, Wenen of Praag.
- **Aankleding** (`app3d/dakvorm.py`). De gegevens zijn kale dozen met een dak. Ze krijgen gevels met ramen en deuren, topgevelramen, overstek, goot en windveer, dakkapellen met raam, schoorsteen, dakramen, zonnepanelen op het zuiden, installaties op grote platte daken en een stijl per bouwjaar. Winkels, scholen en namen blijven uit OpenStreetMap komen.
- Rijtjeshuizen hebben geen ramen of overstek meer in de muur van de buren (bij echte gebouwen).
- Alles komt per vakje van ongeveer 450 m in de cache. Hapert een bron, dan neemt de volgende het over; het bouwen stopt nooit.

### Werkt meteen
- Instelling **Echte gebouwen** en knop **Bronnen testen** (Instellingen, Werelden bouwen). Onder elke wereld staat welke bron is gebruikt, met bronvermelding.
- Proefrit **Marktdorp** heeft huizen met echte dakvormen.

### Opgelost
- In de knik van een L-vormig huis kon een gevel naar binnen wijzen.
- Dakpannen waren soms knaloranje.

### Opnieuw bouwen nodig?
Ja, voor echte gebouwen in je eigen werelden. Oude werelden blijven werken.

### Getest
- Alle tests zonder internet, met nieuw `test_gebouwen` (inlezen van alle bestandsvormen uit nagebootste diensten, samenvoegen, dakvormen, dorp met alleen hoogtes) en `test_pipeline` met een nagebootst 3DBAG.
- Beelden van Marktdorp in WebGPU met software-rendering.
- **Niet getest:** de echte diensten. Ze zijn vanuit de ontwikkelomgeving niet bereikbaar; de bestandsvormen volgen de documentatie. Gebruik *Bronnen testen*. Ook niet getest: Windows, een echte videokaart en hoe lang het ophalen duurt.

## [13.1] · Water, spoor, mensen en verkeer · 22 december 2026
Gemaakt door: Claude. De eigenaar vroeg om de 3D-modellen die het meest ontbraken. Vooral het leven op straat en alles rond water en spoor was leeg.

### Werkt meteen, ook in bestaande werelden
- **Mensen en verkeer** (`web3d/leven.js`): wandelaars, honden, hardlopers, fietsers, bakfiets, racers, bestelbus, vrachtwagen, lijnbus en trekker met kar rond de fietser. 25 bewegende figuren uit `web3d/packs/leven/maak.py`. Instelling **Verkeer en mensen**: Rustig (standaard), Druk of Geen. Een laptop krijgt de helft.
- Geparkeerde auto's staan half op de stoep, zodat ze niet op de rijlijn staan.
- Sportvelden hebben kort gemaaid gras (nieuw beeld).

### Na opnieuw bouwen van een wereld
- **44 nieuwe modellen** (`web3d/packs/europa/omgeving.py`), geplaatst uit OpenStreetMap door `app3d/omgeving.py`:
  - water: brugleuning, sloep, roeiboot, zeilboot, steiger, zwaan, eend, reiger;
  - spoor: rails, bovenleiding, overweg met bomen;
  - dorp: marktkraam, fontein, standbeeld, waterpomp, bushokje, kapelletje, wegkruis, grafstenen;
  - land: hunebed, uitkijktoren, zendmast, hoogzit, wegwijzer, weidehek, bijenkasten, trekker, silo, kas, ooievaarsnest, ree;
  - sport en kamperen: voetbaldoel, tennisnet, basket, tent, caravan, camper;
  - tuin: trampoline, schuur, zwembad, wasmolen, tuinset.
- **Echt wateroppervlak** voor vijvers, kanalen en rivieren: vlak op één peil, met golfjes en luchtspiegeling, in plaats van blauwe verf op het gras.
- **Bruggen** krijgen leuningen en houden het water eronder vrij.
- **Spoorlijnen** worden getekend en er rijdt af en toe een trein.
- Terrassen hebben gasten.
- Proefrit **Marktdorp** heeft nu een kanaal met brug, vijver, spoor met overweg, markt, sportvelden, camping, begraafplaats en hunebed.

### Opgelost
- Bomen, struiken en andere voorwerpen kwamen aan de oever in het water terecht. De bouwer haalt ze weg (`Omgeving.in_water`).

### Opnieuw bouwen nodig?
Voor mensen en verkeer niet. Voor water, bruggen, spoor en de nieuwe voorwerpen wel. Oude werelden blijven gewoon werken.

### Getest
- Alle tests zonder internet, met nieuw `test_omgeving` (spoor sluit aan, waterpeil, geen bomen in het water, modellen bestaan).
- Beelden van Marktdorp in WebGPU en WebGL 2, en van Domaso, allemaal met software-rendering.
- **Niet getest:** beeldsnelheid op een echte videokaart, Windows, laptop, trainer, de uitgebreide vraag aan de echte OpenStreetMap-server en een eigen route.

## [13.0] · Nieuw beeld, herkenbare gebouwen, nieuwe modellen · 22 december 2026
Gemaakt door: Claude. De eigenaar wilde een compleet nieuwe versie: zwaarder beeld in de stijl van een JOIN-plaatje (laag zonlicht, lange schaduwen, volle bermen), en gebouwen die laten zien wat ze zijn.

### Werkt meteen, ook in bestaande werelden (pc met losse videokaart, WebGPU)
- **Nieuw renderpad** (`web3d/beeld.js`): vier schaduwvakken tot 420 m, omgevingsschaduw (GTAO), gloed, zonnige nevel, rustiger kleurpalet en randverzachting (SMAA). Vervangt `ambient.js` in deze stand.
- **Nieuwe bomen** (`web3d/bomen.js`): twaalf soorten, in de speler gegroeid uit takken en bladtrossen, met getekend blad per seizoen en drie detailniveaus. Zonnevlekken onder de kroon. Heggen gebruiken dezelfde struiken.
- **Dicht gras** (`web3d/gras.js`): 27.000 plukken langs de weg, voet in de kleur van de grond, smalle begroeide wegrand.
- **Late middag** is het nieuwe standaardlicht. Wie nog op "Zonnige middag" stond, gaat eenmalig mee.
- Instelling **Beeldkwaliteit**: nieuw op losse videokaart (standaard), nieuw ook op een laptop, of klassiek. Een laptop met ingebouwde chip houdt vanzelf het lichte, klassieke beeld.

### Werkt meteen, overal
- De linker kantstreep was onzichtbaar (lint lag ondersteboven). Nu aan beide kanten.
- Auto's waren bijna zwart; ze hebben hun kleur terug.
- Stoep, berm en streep van een ander stuk van dezelfde route liggen niet meer op het wegdek (start van Domaso).
- Nieuwe voorbeeldrit **Marktdorp** met alle nieuwe gebouwen.

### Na opnieuw bouwen
- **Wat is het voor gebouw?** (`app3d/functies.py`): winkels, horeca, zorg, onderwijs, overheid en meer uit OpenStreetMap, 51 soorten. Punten en terreinen worden aan het juiste gebouw gekoppeld.
- **Puien** (`web3d/puien.js`): etalage, deur, luifel, naam uit OSM en uithangbord met pictogram. Zonder naam een woord in de taal van de streek. Geen logo's of huisstijlen.
- **32 nieuwe modellen** (`web3d/packs/europa/winkels.py`): fruitstal, bloemenstal, terras, speeltoestellen, brandweerauto, ambulance, tankstation, molen, windturbine, watertoren, hoogspanningsmast, koeien, schapen, paard en meer.
- **Fietsstroken** uit OSM, in Nederland rood. **Fietsknooppunten** met nummer. Verharding tussen winkel en stoep.
- Het asfalt loopt door achter het startpunt en na de finish (daar lag een paar meter gras).
- Is Overpass onbereikbaar, dan bouwt hij met de eerder opgehaalde kaart (zonder winkels).

### Opnieuw bouwen nodig?
Voor licht, bomen en gras niet. Voor winkels, scholen, modellen en fietsstroken wel; de kaart wordt dan opnieuw opgehaald.

### Getest
`run_all` geslaagd, nieuwe `test_functies` (koppelen, verdelen over gevels, afspraken tussen bouwer en speler, niets op de weg, asfalt achter de start). Beelden bekeken in WebGPU (software) en WebGL: Marktdorp, Veldzoom, Bergweide, Domaso; vier seizoenen, avond en nevel. Het nieuwe beeld biedt 7 tot 8 keer zoveel driehoeken aan als het klassieke.
**Niet getest:** een echte videokaart (dus ook geen beeldsnelheid), Windows, de laptop met "nieuw", echte OSM-gegevens met de nieuwe vraag, de werelden van de eigenaar.

---

## [12.14] · Zijwegen en keerpunten · 22 december 2026
Gemaakt door: Claude. Naar aanleiding van de controlerondes van Bad Iburg en Domaso.

### Werkt meteen
- Geen gras, bloemen of struiken meer op zijwegen: masker uit de getekende wegen (`web3d/wegmasker.js`).
- Zijwegen hebben de kleur en textuurschaal van de hoofdweg. De correctie uit 12.11 sloeg werelden met Europese bouwregels over en werkte dus niet in eigen werelden.
- De route ligt altijd boven zijwegen (geen donkere wiggen meer). Rond asfalt op keerpunten.
- Controleronde: de peiling meldt nu "geen wegdek"; dat stond er ten onrechte als "vrij".

### Na opnieuw bouwen
- **Keerpunt** (Bad Iburg 7,144 km): de berm wisselde daar van kant en trok een lap gras over het asfalt. Hij draait nu om het punt heen (`_verge_rows` in `world.py`). De doorlopende weg voorbij het keerpunt sluit aan.
- **Zijwegen** in een eigen module (`app3d/zijwegen.py`): ronde knikken en aansluitingen, vlak terrein eronder, grindberm of stoep, belijning, aparte materialen voor asfalt, onverhard en klinkers. Tunnels worden niet meer op het maaiveld getekend.
- De route neemt bij een zijweg niet meer de breedte en belijning van die zijweg over.
- Planten, hekken en vangrails op zijwegen vervallen.

### Getest
`run_all` geslaagd, nieuwe `test_zijwegen`. Beeldvergelijking oud/nieuw in WebGL; WebGPU laadt zonder fouten (software). Niet getest: echte videokaart, de werelden van de eigenaar.

---

## [12.13.2] · Schaduwcorrectie bergen gaat vanzelf · 21 december 2026
Gemaakt door: Claude

- De server past de schaduwcorrectie van 12.13 zelf toe wanneer een wereld met luchtbeeld op de bergen wordt geopend en `far_tone` ontbreekt of verouderd is (eenmalig, enkele seconden). Waarom: het handmatige commando bleek lastig in de opdrachtprompt en PowerShell.
- `tools/far_tone.py` blijft bestaan voor handmatig gebruik; de functie zelf staat nu in `app3d/far.py` (`retone_world`).

Opnieuw bouwen nodig? Nee. Getest: `test_server`, bijwerken en niet-dubbel-bijwerken op een kopie van de domaso-livo-2-luchtbeelden.

---

## [12.13.1] · Peiling in de controleronde · 20 december 2026
Gemaakt door: Claude

### Nieuw
- **Peiling** per plek (`World.probe`): stralen van 1 m boven het wegdek naar beneden, op het midden en 1 en 2,5 m links en rechts. Het logboek toont per zijafstand welke onderdelen geraakt worden (bijv. `tegel -1_-5/terrain`, `weg-route`) en hoe hoog ten opzichte van het wegdek. `LEESMIJ.md` heeft een kolom *Weg (peiling)* met ⚠ als er iets anders dan wegdek op de weg ligt.
- Waarom: bij Bad Iburg 7,144 km rijdt de fietser over gras. De route gaat daar heen en terug over hetzelfde pad naar de top. Zonder de wereldbestanden is niet te zien of het gras terrein, berm of iets anders is; de peiling laat dat zien.
- Onderdelen in de scène hebben nu namen (`weg-route`, `verre-bergen`, `tegel x_z`).

### Opnieuw bouwen nodig?
Nee.

### Getest
In de browser (Chromium, software) op Veldzoom: peiling geeft wegdek, terrein (−0,27 m) en een geparkeerde auto correct terug.

---

## [12.13] · Bergen, stap 1: geen zwarte schaduwkanten meer · 20 december 2026
Gemaakt door: Claude. Naar aanleiding van de controleronde op een eigen Domaso-wereld (punt 23–24, 10,2 km).

### Oorzaak
De luchtbeelden op de bergen hebben ingebakken schaduw (lage zon). Op een helling van de zon af kwam daar de eigen belichting van de speler nog bij: dubbele schaduw, dus bijna zwart.

### Veranderd
- **Speler** (werkt meteen): het luchtbeeld op de bergen licht voor een deel zelf op (`emissiveMap`), zodat schaduwkanten niet meer zwart worden.
- **Bouwer** (na opnieuw bouwen): `far.tone_shadows` haalt schaduwen in het luchtbeeld op (CLAHE + extra licht in het donkerste deel) en maakt ze groener in plaats van grijs. `world.json` krijgt `far_tone`.
- **`tools/far_tone.py`**: dezelfde correctie op een al gebouwde wereld, zonder opnieuw te bouwen. Originelen blijven als `far_X_Y.orig.jpg`.

### Nog niet opgelost
- Rechthoekige vlakken met een andere kleur (herfst/zomer) in het luchtbeeld zelf: zo levert de bron het aan.

### Opnieuw bouwen nodig?
Nee voor het eerste deel. Voor de volledige correctie: opnieuw bouwen, of `tools/far_tone.py` op de wereldmap.

### Getest
`test_world`, `test_pipeline`; correctie op de 9 aangeleverde luchtbeelden van domaso-livo-2 (donkerste 10% pixels: 4–7% → 0%). Niet getest: in de game op een echte videokaart.

---

## [12.12.1] · Controleronde · 19 december 2026
Gemaakt door: Claude

### Nieuw
- **Controleronde** (knop in het startscherm). De demo rijdt vanzelf langs relevante plekken: start, einde, vaste afstand (route/30, 250–1000 m), de 6 scherpste bochten, de 3 steilste stukken, het hoogste punt, bij Domaso de 20 fotopunten en eigen km-posities. Per plek: wachten tot de tegels geladen zijn, 2 s beeldsnelheid meten, screenshot (op uitzichtpunten en eigen plekken ook links en rechts). Waarom: feedback met vaste, vergelijkbare beelden en meetwaarden, zonder handwerk.
- Uitvoer in `<bibliotheek>/controle/<route>-<datum-tijd>/` plus zip: `overzicht.jpg`, screenshots, `logboek.json`, `LEESMIJ.md`. De laatste tien rondes blijven bewaard.
- `World.setLook()` (zijwaarts kijken) en `World.info()` in `world3d.js`.

### Opnieuw bouwen nodig?
Nee.

### Getest
`test_controle`, `test_server`; in de browser (Chromium, software-weergave) een volledige ronde op Veldzoom met twee eigen plekken. Niet getest: Windows (Map openen), echte videokaart.

---

## [12.12] · Schoonmaak en opfrisbeurt · 18 december 2026
Gemaakt door: Claude (Anthropic), in opdracht van de eigenaar

Doel: de code opgeruimd, begrijpelijk en klaar voor publicatie als open source op GitHub. Voor de gebruiker verandert er weinig.

### Verwijderd (niet meer gebruikt sinds 12.10)
- De hele videoversie: Mapillary-download, renderwachtrij, video-encoder, RIFE-tussenbeelden, Real-ESRGAN, diepte-AI en eigen DJI-video (`app/mapillary.py`, `render.py`, `aiframes.py`, `rife40.py`, `ownvideo.py`, `effort.py`, de map `web/`).
- 3D-experimenten met foto's: puntenwolk, Gaussian splats, fotogevels en fotowegdek (`app3d/photos.py`, `pointcloud.py`, `splats.py`, `splatbuild.py`, `roadstrip.py`), en de bijbehorende code in de speler (toets P voor de puntenwolk).
- Restanten van de Unreal-versie en de oude avatar-upload.
- De AI-installatiestap in `install.ps1` (PyTorch, ± 3 GB) en `requirements-ai.txt`. **Let op:** zonder deze correctie zou `install.bat` op een pc met NVIDIA-kaart mislukken.
- De Visual Studio-stap in `start.bat` (was alleen voor de 3D-scan nodig).
- Ongebruikte bibliotheken: ez-tree (3,9 MB), een tweede, oudere three.js (r170). De modelviewers gebruiken nu ook r187.
- Pakket `imageio-ffmpeg`.
- Lege velden `textures` en `strips` in nieuwe `world.json`-bestanden, en de bijbehorende serverroute.
- Instellingen die niets meer doen (Mapillary-token, video, render, mix_own, Google-sleutel).

### Veranderd
- **Structuur**: documentatie in `docs/`, oude uitgavenotities in `docs/archief/`. De minimap staat in een eigen module `web3d/minimap.js` (was 300 regels in `world3d.js`). `audio.js` staat bij de rest in `web3d/`. `export_lario.py` staat in `tools/`, `rijlijn.json` in `domaso/`.
- **Codestijl**: alle Python opgemaakt met ruff, alle JavaScript met prettier (regelbreedte 120). Instellingen in `pyproject.toml` en `.prettierrc.json`. Lint is schoon (ruff F/E9, eslint `no-undef`/`no-unused-vars`).
- Elke module begint met een korte uitleg van wat hij doet. Verouderde commentaren over Mapillary zijn herschreven.
- `generator.py`: de rondjeszoeker scoort alleen nog op lengte en overlap. De Mapillary-dekking is eruit, de functie is korter.
- Systeeminfo leest de videokaart via `nvidia-smi` in plaats van PyTorch.
- Standaard atleet voor nieuwe installaties: 75 kg, FTP 250 (waren persoonlijke waarden).
- Het Cesium ion-token staat nu onder `world3d.ion_token`. Het oude veld `unreal.ion_token` wordt nog gelezen.

### Opgelost
- Instellingen opslaan op een half geladen scherm kon FTP of zones wissen. Lege of ongeldige getallen laten nu de oude waarde staan.
- Windows-scripts houden CRLF-regeleinden (`.gitattributes`).

### Privacy
- De meegeleverde Domaso-GPX bevatte Strava-metadata (auteur en links). Die is verwijderd. Alleen de route en de OSM-vermelding blijven.
- `.gitignore` houdt instellingen, tokens, ritten en de lokale datamap buiten Git.

### Open source
- `LICENSE` (GPL-3.0-or-later), `THIRD_PARTY.md` (licenties van alle meegeleverde onderdelen), `CONTRIBUTING.md`, `AGENTS.md`, `docs/ARCHITECTUUR.md`, `docs/CODEKAART.md`, `docs/ONTWIKKELPAD.md`, `docs/HANDLEIDING.md`.
- Tests: `tests/run_all.py` draait alles zonder internet. Nieuw: `tests/test_core.py` (route, GPX-naam, heen-en-weertjes). Tests voor verwijderde onderdelen zijn weg.

### Opnieuw bouwen nodig?
Nee. Bestaande werelden werken zoals in 12.11.

### Getest
`python -m tests.run_all`: alle 19 onderdelen geslaagd (17 Python, 2 JavaScript), zonder internet. Browser (Chromium, SwiftShader): instellingen, GPX-import, bouwopdracht, ritten, wereld laden, demo met minimap, de drie modelviewers. Niet getest: Windows-installatie, echte trainer, echte videokaart.

---

## [12.11] · Rijlijn, bochten, Google-kaart, huizen en water · 18 december 2026
Gemaakt door: Claude. Naar aanleiding van feedback op een eigen route (Bad Iburg).

### Werkt meteen, ook in bestaande werelden
- **Rijlijn**: de fietser blijft op een vaste lijn rechts van het midden, met de gemiddelde wegbreedte over 80 m. Hij slingerde eerst mee met de breedte per 20 m.
- **Bochten in de demo**: afremmen tot een realistische bochtsnelheid, en geleidelijk optrekken.
- **Debugpaneel in de demo**: versie, wereld en bouwversie, positie, helling, wegbreedte, snelheid, renderer, fps. H verbergt het.
- **Minimap als Google Maps**: groter, plaatsnamen en straatnamen, gele en oranje hoofdwegen, 600 m zicht. Plaatsen tot 4 km rond de route.
- Zijwegen even licht als de hoofdweg (geen donkere wiggen meer).
- Stoep, berm en strepen klappen in scherpe binnenbochten niet meer over de weg.
- Water alleen op vlak terrein (geen blauwe ondergrond op hellingen).

### Na opnieuw bouwen
- GPS-heen-en-weertjes (binnen 40 m terug) worden uit de route gehaald.
- Huizen passen bij de bebouwingsdichtheid (buitengebied en dorp max. 2 lagen). Daken max. 1,1 × de gevel en 7 m.
- Water ligt vlak, één peil per plas. Losse watervlekken op een helling worden weide.
- Bos in de verte krijgt 14 m reliëf.
- `world.json` vermeldt met welke versie de wereld is gebouwd.

---

## [12.10] · Eén programma, ronde minimap, gras op de grond · 18 december 2026
Gemaakt door: Claude, op basis van 12.9.1 (ChatGPT-lijn)

- **Eén programma** (`start.bat`, poort 8001) met tabbladen Routes, Route maken, Ritten en Instellingen. De Mapillary-videoversie is uit het scherm. De oude pagina op poort 8000 verwijst door.
- Alle instellingen (atleet, fietsen, trainer, bibliotheek, Strava, intervals.icu, luchtfoto's, bouwen) in de 3D-app.
- **Route maken** zonder Mapillary. GPX-import slaat meteen op, met de naam uit het bestand. Maplibre zit in de app zelf.
- **Ronde minimap** (K), gemaakt uit de gebouwde wereld (`map2d.json`).
- **Gras zweeft niet meer**: hoogte op precies dezelfde driehoeken als het terrein, in Python en JavaScript.
- Berm loopt bij haarspeldbochten door tot het andere stuk weg. Zwarte bladvlekken in de berm opgelost.
- Fiets: de CUBE Attain uit 12.9.1 is behouden.

---

## ChatGPT-lijn: 12.4 tot en met 12.9.1 (eind 2026)
Gemaakt door: ChatGPT (OpenAI), in opdracht van de eigenaar, op basis van Claude 12.3. Volledige notities in [docs/archief/](docs/archief/).

- **12.4 · Lario 2 en Europa 02**: Domaso – Livo als met de hand verfijnde referentierit (kade, boten, keermuren, 20 fotopunten), gecorrigeerd hoogteprofiel (max. 19,96%, 628 hm, `app3d/profiel.py`). Three.js r187 met **WebGPU** en WebGL 2-terugval. Europese bouwregels per streek met drie gevelvarianten (`app3d/europa.py`, `catalogus.py`). Drie fictieve proefritten. Optionele lokale databronnen (`bronnen.py`). Meshopt-compressie van tegels.
- **12.5–12.7 · CUBE Attain**: de turquoise CUBE Attain C:62 met twee renners (Floris en Fenna, uit REZVIVO), helm- en brilkeuze, fietsviewer met GLB-export, demo met Page Down/Up.
- **12.8–12.9 · Licht en natuur**: zonnestand per plek en seizoen, twaalf boomsoorten met elk vijf vormen, seizoenen, percelen en gewassen, gras en bosbodem dichtbij, waterreflectie, vier weertypen (B).
- **12.9.1 · Correcties**: bergvegetatie op hoogte, detailkaarten voor asfalt, bodem en rots aangesloten.

---

## Claude-lijn tot en met 12.3

### [12.3]
- Videoversie: alleen 360°-beelden, tussenbeelden met RIFE 4.0.

### [12.2]
- Groene vlakken over de weg opgelost (verre bergmesh onder het terrein binnen 300 m). Wegdriehoeken altijd met de voorkant omhoog. Betere rennerhouding. Daken echt terracotta.

### [12.1]
- Weg en terrein waterdicht (fijne berm met echte hoogtes). Kruisingen zoals in OSM, met stopstreep. Kerken met campanile. Plaatsnaamborden. Scherpere bergen in de verte. Fietser kantelt mee met de helling.

### [12] · met onderdelen uit REZVIVO
- De weg ligt in het terrein, met een berm. Gerigde renner (REZVIVO, GPL-3.0) die meetrapt. Stenen keermuren (Streets GL). Putdeksels, zebrapaden, drempels. Geparkeerde auto's.

### [11.2]
- Terrein langs de weg op 5 m. Geen blauwe strepen op hellingen. 3D-graspollen. Verweerde gevels.

### [11.1]
- Geen gras door het asfalt in haarspeldbochten. Natuurstenen keermuurtjes. Italiaanse gevelkleuren.

### [11] · op weg naar Biketerra-niveau
- Ondergrond per soort land. ESA WorldCover vult gaten in OSM. Ambient occlusion (N8AO). Bomen uit de Quaternius MegaKit. **De Unreal-versie is gestopt en verwijderd.**

### [10.1–10.8]
- 10.1: CC0-materialen (ambientCG, Poly Haven), huizen per streek. 10.2: vangrails, reflectorpaaltjes, muurtjes, grindberm. 10.3: vaste plek voor Python-omgeving en instellingen in `%LOCALAPPDATA%`. 10.5: controle op objecten op de weg, CC0-modellen, bouwstijl per streek, minikaart. 10.6: meer modellen, scherpere luchtfoto's. 10.7: snelheid (lichte bomen, MegaKit). 10.8: fotogevels standaard uit.

### [10] · Unreal-versie (experiment)
- Een tweede weergave in Unreal Engine op de pc. Later gestopt omdat het te zwaar en te omslachtig was.

### [9–9.5] · Garagefiets 3D
- 9: eerste 3D-wereld uit OSM, hoogtemodel en Mapillary, 60 fps op een Iris Xe. Betere hoogteprofielen (eigen GeoTIFF, IGN, bruggen). 9.1: fotogevels en fotowegdek. 9.4: puntenwolk uit Mapillary-foto's en luchtfoto's als ondergrond. 9.5: betere fotogevels, demo, camera-afstand.

### [2–8] · Videoversie
- 2: route bouwen, hyperlapse-video uit Mapillary, fietsen op de trainer, FIT-bestand en Strava. Opzet met render-pc, laptop en NAS.
- 3: realisme: echte helling, actuele wind met beschutting.
- 4: eigen DJI-video met Wahoo-FIT, fietser in beeld.
- 5: slim rekenplan (meer beelden bergop).
- 7: rondjes, klimmen en Strava-segmenten zoeken, ERG-workouts en intervals.icu, wegdek en geluid, automatisch uploaden, Zwift-knoppen.
- 8: AI-tussenbeelden en opschaling, fietsen en bochten.
