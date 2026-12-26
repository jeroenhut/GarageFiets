# Voorstel: vertrekken terwijl de rest nog wordt gebouwd

Status: **ontwerp, nog niets van gebouwd** (26 december 2026, bij versie 15.11). Bedoeld voor een tweede mening van ChatGPT. Achtergrond: [ARCHITECTUUR.md](ARCHITECTUUR.md), [SNELHEID.md](SNELHEID.md), [CODEKAART.md](CODEKAART.md).

## Beoordeling (ChatGPT, 26 december; door Claude naast de code gelegd)

Het idee blijft staan, maar de verbouwing is groter dan hieronder staat. **Eerst meten met 15.12, dan pas beslissen.** De regel *Vertrekken na 5 km zou kunnen na ongeveer ... s* in het logboek zegt of vijf minuten haalbaar is. Met de tijden van 15.10 gaan ophalen en terrein daar al 193 s van af.

Door Claude nagekeken in de code:

- `europa.Kit.choose()` gebruikt eerder gekozen buren (`self.used`), en huizen in een rij delen `rij['jaar']` en `rij['keus']`. Ontwerpkeuzes moeten dus in een vaste volgorde, los van het tekenen.
- `reg` wordt in de pandenlus overschreven en komt daarna als `region` in `world.json`: het laatste huis bepaalt nu de streek.
- `in_huis()` in `functies.py` en `omgeving.py` zoekt maar 45 m rond het midden van een pand. Bij een lange loods kan er iets binnen de muren komen.
- Een tegel is 500 m. De mislukte tegel die niet opnieuw laadde is in 15.12 opgelost, net als het bewaren van de rit.

Overgenomen als advies, nog niet nagekeken:

- De knip hoort in `SideRoads.draw()`: `_runs`, `bruggen.vast`, `_kruispunten` en `_junction` bij de basis, `straatvlak.teken_tegel` en `grond.tegel` per tegel.
- Een late bijdrage aan een tegel is een fout in de proef, niet iets om te laten vervallen en te tellen. Spoor, vangrails en water over de doorlopende lijn berekenen en daarna pas verdelen.
- `state` blijft `building`; een aparte vlag `ready` zegt dat je kunt vertrekken. `voortgang.json` krijgt volledige tegelbeschrijvingen en een volgnummer, zonder cache.
- Bereken per tegel de eerste afstand waarop de speler hem kan opvragen. Een vaste marge van twee kilometer is geen garantie: bij 1200 m zicht werd op km 5 al een tegel bij km 7 gevraagd.
- Eén nummer per bouw voor tegels, luchtfoto's, profiel en rit. Elke poging in een eigen map, met één proces dat mag publiceren.
- De basis bij hervatten opnieuw berekenen, niet bewaren.

## Probleem

De eigenaar wilde fietsen, maar Zuid-Limburg (64 km, 252 tegels van 500 m) bouwen duurde 29 minuten. Hij is toen in een andere app gaan rijden. Doel: **binnen ongeveer 5 minuten vertrekken, ook op een lange route.** De totale bouwtijd is minder belangrijk.

Gemeten op zijn pc met 15.10 (i5-14600K, werelden op een NAS), in seconden:

| Gegevens ophalen | Terrein | Wegen | Terreintegels | Luchtfoto's | Gebouwen | Bomen | Rest |
|---|---|---|---|---|---|---|---|
| 145 | 48 | 295 | 241 | 353 | 393 | 54 | ruim 200 |

15.11 pakt wegen, terreintegels en luchtfoto's aan (hulpprocessen, vooruit ophalen). Hoeveel dat op zijn pc scheelt is **nog niet gemeten**. Met 15.10 ging het bouwen met ruim 2 km per minuut; hij rijdt ongeveer 0,5 km per minuut. De bouwer blijft dus voor, ook als hij tijdens het rijden op halve kracht werkt.

## Hoe het nu werkt

`pipeline.build()` haalt alle gegevens op, roept `build_world()` aan, comprimeert daarna alle tegels in één keer (`tools/compress.mjs`) en zet dan pas `state=done`. `_build_world()` in `app3d/world.py` (ruim 2100 regels, één functie) werkt **per stap voor de hele route**:

1. Routeprofiel, OSM indelen, terreinraster `H`, `dist`, `nidx`, `land`, `mask` (5 m, hele omhullende van de route)
2. Wegen: voorbereiding voor de hele route, daarna `straatvlak.teken_tegel()` per tegel
3. Terrein: `grond.tegel()` per tegel
4. Luchtfoto per tegel
5. Gebouwen: één lus over alle panden
6. Bomen, objecten, vangrails: lussen over het raster, de OSM-punten en de route
7. Alle tegels wegschrijven: `tiles/<i>_<j>.glb` en `.json`
8. Verte: `far.glb`, `verte.pts` (gebruikt de geplaatste bomen en huizen van alle tegels)
9. `world.json`: route, wegprofiel, tegellijst, statistiek

De tegels bestaan tot stap 7 alleen in het geheugen. De speler leest `world.json` één keer en laadt tegels uit `W.tiles` (`streamTiles` en `loadTile` in `web3d/world3d.js`, volgorde in `web3d/tegelplan.js`).

Wat al meezit:

- Straatvlak en terrein zijn sinds 15.11 zuivere functies per tegel, met een marge rond de tegel. Naden in weg en terrein zijn daar al opgelost, omdat elke tegel dezelfde kaart van de hele route gebruikt.
- Panden trekken hun toeval uit hun eigen OSM-nummer (`brng`, `europa.key(...)`), niet uit een gedeelde reeks. Hun **keuzes** hangen wel van eerdere buren af, zie *Beoordeling*.

## Voorstel: één basis, daarna tegels in rijvolgorde

**Niet** de route in losse werelden knippen en die later aan elkaar plakken. Dan moeten nulpunt, wegbreedtes, kruisingen, bruggen en terreinranden op elke naad kloppen. In plaats daarvan:

1. **Basis, hele route in één keer** (stap 1 en de voorbereiding van stap 2). Hier liggen hoogte, wegennet en landgebruik vast. Trainer, afstand en hoogteprofiel kloppen dus vanaf de start.
2. **Sectoren.** Verdeel de tegels in sectoren van ongeveer 5 km route. Een tegel hoort bij de sector waar de route hem **het eerst** nadert. Lussen en heen-en-terug schrijven een tegel dus nooit twee keer.
3. **Per sector** stap 2 tot en met 7, en die tegels comprimeren en publiceren.
4. **Afronding**: `verte.pts`, minimap, statistiek, `state=done`.

Verre heuvels (`far.glb`) hangen alleen van de basis af en kunnen vóór de eerste sector klaar zijn (37 s in de meting) of ernaast lopen.

### Buren

Bomen en objecten moeten weten waar panden staan, ook net over de rand van de sector. Voorstel: werk met ringen.

- Een pand hoort bij de tegel van zijn zwaartepunt. De stap gebouwen loopt één ring tegels (500 m) **voor** op de rest.
- Bomen en objecten van sector k worden pas geplaatst als de panden van k en de ring eromheen vaststaan.
- Een object dat in een tegel van een andere sector valt, gaat naar de wachtlijst van die tegel. Is die al gepubliceerd, dan vervalt het object en tellen we het in `CHECK`.

### Toeval

Bomen, spreiding en rotsen trekken nu uit één gedeelde reeks (`rng = default_rng(7)`), dus de volgorde bepaalt de uitkomst. Dat moet per tegel of per rasterblok een eigen zaad worden. Gevolg: één keer staan alle bomen anders dan in 15.11. Daarna is de uitkomst onafhankelijk van sectorgrootte en volgorde, en juist dat maakt testen mogelijk.

### Publiceren

- `world.json` wordt na de basis geschreven met route, wegprofiel en de volledige lijst tegels. Velden die nu pas na het plaatsen bekend zijn (`glb`, `ortho`, `n`, `spoor`, `let_op`, `placements`, `materials`) moeten dan uit de basis komen, naar de tegel-JSON, of later worden bijgewerkt.
- Nieuw bestand `voortgang.json`: `{ "bouw": "<id>", "klaar_tot_m": 12400, "tegels": ["0_0", ...], "af": false }`. Eerst tegelbestanden schrijven, dan pas dit bestand, atomair (tijdelijk bestand en `replace`), want de map staat op een NAS.
- `klaar_tot_m` is de afstand tot waar **alle** tegels binnen het zicht klaar zijn, niet alleen die onder de weg.
- `bouw` gaat als versie in de tegel-URL. De server geeft tegels nu `max-age=3600`, dus bij opnieuw bouwen kan de browser anders een oude tegel tonen.
- Een wereld die al bestaat blijft bruikbaar tot de nieuwe af is: bouw in een tweede map en wissel aan het eind. Alleen bij een eerste bouw rijd je op een wereld in aanbouw.

### Speler

- Nieuwe status `rijdbaar` naast `queued`, `building`, `done` en `error`. Vertrekken mag vanaf `klaar_tot_m` van minstens 5 km, of de hele route als die korter is.
- Elke 5 tot 10 seconden `voortgang.json` lezen zolang `af` niet waar is. `tegelplan` krijgt alleen gepubliceerde tegels aangeboden. Een tegel die er nog niet is, is geen fout: `loadTile` zet nu `state='error'` en probeert het niet opnieuw zolang de tegel binnen bereik blijft.
- Haalt de renner de bouwer in, dan rijdt hij door. De routeweg komt uit `world.json` en ligt er altijd; de omgeving vult zich later. De training en de weerstand stoppen nooit.
- Trainingsgebieden (`gebied.py`) hebben geen vaste volgorde. Daar moet de volgorde uit de gekozen rit komen, of ze doen in de eerste versie niet mee.

### Rustig bouwen tijdens het rijden

De bouwer is nu een draad in hetzelfde Python-proces als de server die de trainer aanstuurt. Voorstel: de bouw naar **één eigen proces**, met lagere prioriteit en 2 in plaats van 6 hulpprocessen zolang er iemand rijdt. Dat haalt ook de wachttijd op de Python-vergrendeling (GIL) weg bij de trainerlus.

### Afbreken en hervatten

De basis wordt als bestand bewaard met een sleutel over invoer en codeversie. Na een herstart leest de bouwer die terug en gaat verder bij de eerste sector die niet in `voortgang.json` staat. Klopt de sleutel niet, dan begint hij opnieuw.

## Volgorde van werken

| Stap | Inhoud | Klaar als |
|---|---|---|
| 0 | 15.11 meten op de pc van de eigenaar | tijden per stap uit het logboek bekend. Duurt 64 km nog maar 10 minuten, dan is de rest misschien niet nodig |
| 1 | Eigen zaad per tegel; `_build_world` splitsen in `basis()`, `sector()`, `afronden()` | bouwen met 1 sector en met veel sectoren geeft dezelfde tegels |
| 2 | Bouw in een eigen proces, publiceren per sector, hervatten | afbreken op elk punt en hervatten geeft hetzelfde als in één keer |
| 3 | Status `rijdbaar`, `voortgang.json` in de speler, *Klaar tot km 12* | nagebootste trage bouwer: geen fouten, geen gaten achter de renner, training loopt door |

Stap 1 is het meeste werk en verandert voor de gebruiker niets.

## Tests, zonder internet en zonder videokaart

- Sectorgrootte 1, 5 en 100 km op dezelfde proefroute: tegels gelijk.
- Route met een lus en een stuk heen en terug: elke tegel precies één keer geschreven.
- Pand en bomen op een sectorgrens: geen boom in het pand, pand precies één keer.
- Bouwer stoppen na sector 2 en hervatten.
- Speler met een tegellijst die groeit, stilvalt en verdergaat (`tests/profiel.mjs` heeft al een tegelplan-proef).

## Alternatieven

- **Eerst een sobere wereld** (weg, terrein, luchtfoto), daarna huizen en bomen erover. Eenvoudiger te publiceren, maar wegen en terrein kosten zelf veel tijd, en huizen verschijnen dan terwijl je kijkt.
- **Alleen verder versnellen.** De gebouwen zijn nu de langste stap. Zelfs zes keer zo snel zou Zuid-Limburg van 29 naar ongeveer 23,5 minuten gaan: niet genoeg.
- **Losse werelden van 5 km** achter elkaar laden. Weinig werk aan de bouwer, maar wel naden, dubbele tegels bij lussen en een sprong bij het wisselen.

## Vragen aan ChatGPT

1. Is *één basis, daarna sectoren* de juiste snede, of zie je in `_build_world` een eenvoudigere?
2. Welke afhankelijkheden tussen tegels zijn hier over het hoofd gezien? Kijk vooral naar de variabelen die gebouwen, tuinen, bomen, objecten en vangrails delen.
3. Is de ringregel voor buren voldoende, ook voor grote panden, spoor en water?
4. Welke velden van `world.json` kunnen echt niet uit de basis komen?
5. Weegt dit op tegen alleen de gebouwen verdelen over hulpprocessen?
6. Is een eigen bouwproces op Windows met een NAS betrouwbaar zo, en wat gaat er mis bij slaapstand of een weggevallen schijf?

Graag een oordeel met verwijzing naar functies in de code. Nog geen code aanpassen.
