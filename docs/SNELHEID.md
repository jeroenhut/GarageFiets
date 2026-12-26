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

De getallen zijn **startwaarden op gevoel, niet gemeten**. Ze staan bij elkaar in `PROFIELEN` in `web3d/profiel.js`. De verre heuvels blijven altijd staan. Kies je op een laptop zelf *Nieuw beeld*, dan gelden daar dezelfde grenzen, behalve voor schaduw: die is dan gelijk aan de desktop.

**Als het op een laptop te traag gaat** (`maakRegelaar` in `web3d/world3d.js`), in deze volgorde: iets minder scherp, verte tot 1000 m, landschap tot 460 m, 30 beelden (en dan weer volle scherpte), nog minder scherp, minder gras, minder bomen, geen schaduw. Elke stap hooguit één keer per keer dat de app open is. In het logboek staan ze achter *trager gezet*.

## Hoe een computer wordt herkend

`herken()` in `web3d/profiel.js`, met alle bekende gevallen in `tests/profiel.mjs`.

- WebGPU geeft alleen merk en bouwwijze. Dat is voor AMD niet genoeg: een ingebouwde Radeon 780M en een losse RX 7600 heten allebei `amd, rdna-3`. Daarom vragen we ook de naam bij WebGL, met het chipnummer erin.
- AMD: nummers `0x11..` t/m `0x19..` en `0x98..` t/m `0x9F..` zitten in de processor. Intel: `0x4F..`, `0x56..` en `0xE2..` zijn losse Arc-kaarten, al het andere is ingebouwd (ook *Arc 140V* en *Arc B390*). Nagekeken in `gpu_info.json` van Dawn, de WebGPU-code van Chrome.
- Noemt WebGL een ander merk dan WebGPU (twee chips in één computer), dan telt alleen WebGPU.
- Niet zeker? Dan de desktopstand, zoals altijd, met een hint in de instellingen om zelf te kiezen.

## Tempo

`Tempo` slaat hele schermbeelden over, zodat elk beeld even lang staat. 30 op een scherm van 144 Hz wordt daardoor 28,8 en op 75 Hz 37,5. De trainer en de ritopname hebben er niets mee te maken: die lopen op de server. De Controleronde tekent zonder grens.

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

- **Gebouwen** rekenen op één kern en zijn nu de langste stap. Het toeval komt per pand uit het OSM-nummer, maar de keuzes hangen wel van de volgorde af: `europa.Kit.choose()` kijkt naar eerder gekozen buren (`self.used`) en huizen in een rij delen `rij['jaar']` en `rij['keus']`. Eerst dus alle keuzes op volgorde, daarna pas het tekenen verdelen. Zes keer zo snel zou Zuid-Limburg van 29 naar ongeveer 23,5 minuten brengen.
- **Eerder kunnen rijden**: de eerste kilometers klaarzetten en verder bouwen terwijl je fietst. Dat scheelt het meeste wachten, maar raakt de hele bouwer. Ontwerp: [VOORSTEL-VERTREKKEN-TIJDENS-BOUWEN.md](VOORSTEL-VERTREKKEN-TIJDENS-BOUWEN.md).
