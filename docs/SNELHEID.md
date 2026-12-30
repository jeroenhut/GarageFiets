# Snelheid: desktop, laptop en wat nog kan

Sinds 15.10 kent Garagefiets twee soorten computers. Aanleiding: een technische opdracht van ChatGPT (26 dec 2026) en de keuze van de eigenaar daaruit. Uitgangspunt: **op de desktop verandert het beeld niet**, versnellingen in de code gelden voor allebei.

## De standen

Instellingen, Beeld, *Soort computer*. De keuze geldt alleen voor die ene computer (browseropslag `gf3d.profiel`).

| | Desktop | Laptop | Zuinige laptop |
|---|---|---|---|
| Beeld | nieuw | klassiek | klassiek |
| Beelden per seconde | zo snel als het scherm | 60, en als dat niet lukt rustig 30 | 30 |
| Beeldpunten van het 3D-beeld | geen grens | 1,5 miljoen | 0,95 miljoen |
| Gedetailleerd landschap | 1200 m | 580 m | 450 m |
| Bomen en dorpen in de verte | tot 4,3 km | 1500 m | 1200 m |
| Gras | vol | tot 24 m voor je bijna vol, verderop de helft | overal minder, dichtbij het meest |
| Bomen | alle | 80% | 70% |
| Schaduw | vier vakken van 2048 | één kaart van 1024 | één kaart van 1024 |
| Spiegelend water, lichtbundels | aan | uit, tenzij je ze zelf aanzet | uit, tenzij je ze zelf aanzet |

De getallen zijn **startwaarden op gevoel, niet gemeten**. Ze staan bij elkaar in `PROFIELEN` in `web3d/profiel.js`. De verre heuvels blijven altijd staan.

### Het nieuwe beeld op een laptop (15.19)

Kies je op een laptop zelf *Nieuw beeld*, dan gelden dezelfde grenzen voor landschap, verte, gras en bomen. Kleuren, lucht, materialen en belichting zijn die van de desktop. Anders zijn (`metNieuwBeeld` en `SCHADUW` in `profiel.js`, `licht` in `modernPass`):

| | Desktop | Laptop | Zuinige laptop |
|---|---|---|---|
| Beelden per seconde | zo snel als het scherm | 30 | 30 |
| Beeldpunten van het venster | geen grens | 2,1 miljoen (1080p) | 1,5 miljoen |
| Tekenschaal daarbinnen | 67 tot 100% | begint op 85%, 72 tot 100% | idem |
| Schaduwkaarten | 4 x 2048, tot 420 m | 1536 tot 18 m, 1024 tot 150 m | idem |
| Omgevingsschaduw | 8 metingen | 6 | 6 |
| Zonnestralen | 14 metingen | 7 | 7 |
| Zonrand, autolak, lantaarns | aan | aan | aan |
| Spiegelend water, lichtbundels | aan | uit, tenzij je ze zelf aanzet | idem |

Tot en met 15.18 kreeg een laptop hier de vier schaduwkaarten van de desktop; ChatGPT zag dat. Bij minder schaduwvakken tellen de **afstanden**, niet de nummers: `lagen.js` en `nabijebomen.js` kijken op hoeveel meter een vak begint. Anders verliezen auto's en struiken voorbij 18 m hun schaduw en krijgen bomen dichtbij een platte.

Verwacht geen wonderen van de schaduw alleen: verre vakken werden al gespreid bijgewerkt. In een dorp ging het van ongeveer 457 naar 416 tekenopdrachten per beeld, en van 67 naar 13 MB aan schaduwkaarten.

**Als het op een laptop te traag gaat** (`maakRegelaar` in `web3d/world3d.js`), in deze volgorde: iets minder scherp, verte tot 1000 m, landschap tot 460 m, 30 beelden (en dan weer volle scherpte), nog minder scherp, minder gras, minder bomen (die twee pas na 12 seconden achter elkaar te traag), en in het klassieke beeld geen schaduw. Elke stap hooguit één keer per keer dat de app open is. In het logboek staan ze achter *trager gezet*.

## Hoe een computer wordt herkend

`herken()` in `web3d/profiel.js`, met alle bekende gevallen in `tests/profiel.mjs`.

- WebGPU geeft alleen merk en bouwwijze. Dat is voor AMD niet genoeg: een ingebouwde Radeon 780M en een losse RX 7600 heten allebei `amd, rdna-3`. Daarom vragen we ook de naam bij WebGL, met het chipnummer erin.
- AMD: nummers `0x11..` t/m `0x19..` en `0x98..` t/m `0x9F..` zitten in de processor. Intel: `0x4F..`, `0x56..` en `0xE2..` zijn losse Arc-kaarten, al het andere is ingebouwd (ook *Arc 140V* en *Arc B390*). Nagekeken in `gpu_info.json` van Dawn, de WebGPU-code van Chrome.
- Noemt WebGL een ander merk dan WebGPU (twee chips in één computer), dan telt alleen WebGPU.
- Niet zeker? Dan de desktopstand, zoals altijd, met een hint in de instellingen om zelf te kiezen.

## Tempo

`Tempo` slaat hele schermbeelden over, zodat elk beeld even lang staat. 30 op een scherm van 144 Hz wordt daardoor 28,8 en op 75 Hz 37,5. De trainer en de ritopname hebben er niets mee te maken: die lopen op de server.

## Meten met de Controleronde

Sinds 15.19 drie metingen, omdat ze iets anders zeggen:

| In `logboek.json` | Vraag | Hoe |
|---|---|---|
| `beeld` | Wat kan deze computer? | 2 seconden stilstaan, zonder grens van 30 of 60 (`voluit`) |
| `rijden` | Hoe loopt een echte rit? | 8 seconden met 32 km/u, met de gewone grens en de automatische kwaliteit. Telt alleen getekende beelden (`getekend`); `op_tijd` is het deel van de tijd zonder vertraging |
| `kosten` | Waar gaat de tijd heen? | Hetzelfde beeld, steeds zonder één onderdeel, tot de videokaart klaar is (`kosten.js`). Alleen WebGPU |

In `zwaar` staat bij `stap` één beeld met alle schaduwkaarten tegelijk en bij `gewoon` het gemiddelde tijdens het fietsen. Is `processor_ms` groter dan de helft van het geheel, dan helpt minder schaduw of scherpte weinig en gaat het om minder tekenopdrachten.

## Wat in 15.10 sneller is geworden, op allebei

- **Wegindex** (`web3d/wegindex.js`): getallen in plaats van tekst als vaknummer, en de wegbreedte vooraf uitgerekend. In de proef van ChatGPT ging een graswissel in het klassieke beeld van ongeveer 26 naar 11 ms (Linux, zonder videokaart).
- **Gras** wordt alleen opnieuw berekend als er vlakbij een tegel binnenkomt.
- **Tegelplan** (`web3d/tegelplan.js`): acht keer per seconde in plaats van elk beeld, en dezelfde lijst voor het laden en de balk.
- **Water** dat niet in beeld kan zijn krijgt geen spiegelbeeld.

## Later, als een logboek laat zien dat het nodig is

Bewust niet gedaan in 15.10: het is meer werk, met meer kans op nieuwe fouten, en nog niemand heeft de hapering gezien die het oplost. **Eerst meten:** de eigenaar levert een logboek van een gewone rit op de desktop en op de laptop. Kijk naar *traagste*, *haperingen* en *processor* per 15 seconden.

| Wat | Wanneer zinvol | Hoe | Let op |
|---|---|---|---|
| **Gras per strook bewaren** (klassiek beeld) | Klein hikje om de 12 m, processor hoog | Bewaar per strook de plekken en reken alleen de nieuwe strook uit. `gras.js` en `berm.js` doen het al zo | De bloemkleur hangt nu af van `n % 4`; een nieuwe zijweg moet een al gevulde strook ongeldig maken |
| **Laadwerk in vaste hapjes** | Hapering als er een tegel binnenkomt | `adem()` pauzeert nu na 5 ms, maar een losse zware stap (`grow`, `zetBouwdoos`, terrein) kan daar overheen gaan. Meet eerst welke. Dan één wachtrij met een tijdsbudget: 2 ms bij 60, 3 tot 4 ms bij 30 | `tiles.get(t.id) === rec` controleren na elke pauze; `halfAf` moet blijven kloppen |
| **Verre wereld in stappen opbouwen** | Lang wachten of een hik bij het openen van een lange route | `maakVerteland` maakt nu alle groepen in één keer. Vlakbij eerst, de rest daarna | Bij een andere wereld ook half werk opruimen |
| **Kleinere vakken voor verre bomen** | Videokaart is de rem op open land | Vakken van 1000 of 750 m in plaats van 1500. In een telling van ChatGPT 6.987, 4.941 en 4.157 bomen per blik, maar 17, 23 en 35 groepen | Meer groepen is meer tekenopdrachten; alleen op een echte videokaart te beslissen |
| **Nabije bomen eerder eenvoudig** | Videokaart is de rem in het bos | Middelste vorm vanaf 36 in plaats van 72 m, de lichtste vanaf 90 m: ongeveer een kwart minder driehoeken (telling van ChatGPT). Een eik ging in 15.9 van 6.276 naar 11.240 | Dit zie je. Desktop dus alleen in overleg; geef een marge tussen heen en terug tegen omspringen |
| **Details van gebouwen** | `updateDetails` valt op in een profiel | Per vak onthouden of er iets veranderde en alleen dan de index opnieuw sturen | |
| **Geheugen op lange ritten** | Geheugen in het logboek blijft stijgen | Het zijwegmasker blijft tot de wereld wisselt; per tegel bijhouden en vrijgeven | Bij overlap moet de andere tegel zijn deel houden |
| **Sterke laptops** (Radeon 8060S, losse RTX in een laptop) | Logboek toont ruimte over op de laptopstand | Een stand ertussen, of het nieuwe beeld als standaard | Zelf *Desktop* kiezen kan nu al |

## Hoe lang bouwen duurt

Zuid-Limburg (64 km, 252 tegels) op de pc van de eigenaar met 15.10, in seconden uit zijn logboek: gegevens ophalen 145, terrein 48, wegen 295, terreintegels 241, luchtfoto's 353, gebouwen 393, bomen 54, de rest ruim 200. Samen 29 minuten. Wegen, terreintegels en luchtfoto's zijn in 15.11 aangepakt.

Sinds 15.12 staat na elke bouw een overzicht in het logboek (`app3d/klok.py`), ook in `status.json` onder `stats.tijden`.

Verder kan nog:

- **Keuzes per gebouw** staan nog op één kern. Ze hangen van de volgorde af: `europa.Kit.choose()` kijkt naar eerder gekozen buren (`self.used`) en huizen in een rij delen `rij['jaar']` en `rij['keus']`. Het tekenen is sinds 15.21 wel verdeeld (`pandtekenen.py`).
- **Bergen in de verte** (6 tot 15 s) hangen niet van huizen of bomen af en kunnen naast de rest lopen.
- **Eerder kunnen rijden**: de eerste kilometers klaarzetten en verder bouwen terwijl je fietst. Dat scheelt het meeste wachten, maar raakt de hele bouwer. Ontwerp: [VOORSTEL-VERTREKKEN-TIJDENS-BOUWEN.md](VOORSTEL-VERTREKKEN-TIJDENS-BOUWEN.md).

### Meer werelden tegelijk (15.22)

Elke wereld heeft een eigen programma. [`poort.py`](../app3d/poort.py) telt twee stappen apart: hooguit twee werelden halen gegevens op, en één tot drie rekenen. Er is altijd één wereld meer onderweg dan er rekenen; die haalt vast op.

- **Hoeveel rekenen er tegelijk?** Eén per 6 rekendraden en per 11 GB geheugen, met een maximum van drie. Rekent er al een, dan moet bovendien 8 GB vrij zijn, en 8 GB extra voor elke bouw die korter dan drie minuten bezig is. Zelf kiezen kan met `GF_TEGELIJK`.
- **Geheugen**, gemeten met één wereld en twee hulpprocessen: 1,6 GB bij 9 km, 2,3 GB bij 22 km. Zuid-Limburg (64 km, 18.294 panden) is nog niet gemeten; 8 GB is een ruime schatting.
- **OpenStreetMap** krijgt van alle bouwen samen één vraag tegelijk.
- **Winst**: vier dorpen gingen op de testcomputer (twee kernen) van 158 naar 82 seconden. Dat was vooral wachten; op de pc met grote werelden zal het minder schelen.

### Eerste nacht met alle gebieden (30 december 2026, 15.20.2)

28 werelden in 33.792 seconden, ruim 9 uur, één tegelijk. Dit is de vergelijking voor later.

| Stap | Seconden | Deel |
|---|---:|---:|
| Gebouwen ophalen bij EUBUCCO | 14.941 | 44% |
| Luchtfoto's | 4.195 | 12% |
| Gebouwen tekenen | 3.942 | 12% |
| OpenStreetMap | 3.222 | 10% |
| Bergen in de verte | 1.307 | 4% |

EUBUCCO kostte 0,2 tot 4,3 seconden per vakje. Sinds 15.22.2 komt elk stuk van een streekbestand één keer binnen (`straks` en `_groep` in `gebouwdata.py`).

### Opnieuw bouwen (15.21)

Uit het logboek van de eigenaar, met alle gegevens al opgehaald (15.20.2, i5-14600K):

| Stap | Groot-Limburg (18.294 panden) | Vlaamse finale (9.011 panden) | Sinds 15.21 |
|---|---:|---:|---|
| Gebouwen | 150 s | 44 s | tekenen verdeeld over 6 processen |
| Luchtfoto's | 30 s | 47 s | blijven staan |
| Wereld klaarzetten | 28 s | 14 s | alleen gewijzigde tegels |
| De rest | 173 s | 85 s | gelijk |
| **Samen** | **381 s** | **190 s** | |

Op de testcomputer met twee kernen gingen gebouwen van 38,5 naar 28 seconden (Rijk van Nijmegen, 9 km) en van 27,8 naar 17,5 (Bad Iburg, 7 km). Op de pc nog niet gemeten; vergelijk daarvoor de regel *Bouwtijd* in het logboek.

Afspraken die hierbij horen:

- Hergebruik mag de uitkomst nooit veranderen. `test_zelfde_wereld` in `test_hergebruik` bouwt een dorp drie keer en vergelijkt elk bestand.
- Verandert er iets aan de luchtfoto's, verhoog dan `FOTO` in `ortho.py`. De test vraagt daar om.
- Verandert er iets aan de werelden zelf, zet de versie dan in `wijzigingen.py`.

### Gemeten op de pc (29 december 2026, 15.20.2)

De Vlaamse finale, 60 plekken, RTX 5060 en i5-14600K, 2560 x 1369, nieuw beeld op de hoogste stand: mediaan 137 beelden per seconde, laagste 97, geen haperingen tijdens het rijden. Een heel beeld kost gemiddeld 14,2 ms als je op de videokaart wacht. Bomen en struiken schelen het meest (2,9 ms), daarna 30% minder scherp (2,0), de verte (1,9), schaduw (1,6) en gebouwen (1,4).

**Let op de processor.** Die is op drukke plekken zo'n 9 van de 17 ms bezig met ongeveer 1000 tekenopdrachten. Op een laptop kan dat de rem zijn, en dan helpt minder scherpte niet, maar minder losse voorwerpen wel.
