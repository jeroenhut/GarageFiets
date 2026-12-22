# Stijl: late middag

Zo gaat Garagefiets eruitzien, wat daarvoor nodig is, en hoe je meet of het lukt. Aanleiding: de eigenaar stuurde op 22 december 2026 achttien schermafbeeldingen van JOIN Ride ("dit vind ik een mooie stijl"). Ze zijn hieronder ontleed. Wij nemen de **techniek en de sfeer** over, niet hun modellen, merk of logo's. De afbeeldingen zelf staan daarom niet in de repo, de meetwaarden wel.

## 1. Wat maakt dat beeld zo mooi?

Gemeten onder de horizon, zonder dashboard (`python tools/stijl.py <foto's>`):

| | Voorbeelden | Bad Iburg, 13.2 | Marktdorp dorp / bos, 13.4 | Doel |
|---|---|---|---|---|
| Helderheid midden (0-100) | 24 | 59 | 34 / 21 | 15 tot 38 |
| Verzadiging | 0,55 | 0,24 | 0,24 / 0,60 | 0,48 tot 0,62 |
| Kleurtoon blad (60 = geelgroen) | 54 | 74 | 66 / 84 | 48 tot 64 |
| Warmte in het licht (geel, b*) | 35 | 22 | 20 / 26 | 30 tot 50 |
| Warmte in de schaduw (b*) | 0 (tot -9 bij veel schaduw) | 14 | 2 / 6 | -9 tot 10 |

In gewone woorden:

1. **Lage zon.** Schaduwen van bomen en huizen liggen dwars over de weg, die daardoor vaak grotendeels donker is.
2. **Twee kleuren licht.** Alles in de zon is goudgeel, alles in de schaduw blauwpaars. Dat verschil doet het meeste werk.
3. **Donker en verzadigd.** Ons beeld is twee keer zo licht en half zo kleurrijk.
4. **Rustige lucht.** Een glad verloop van grijsblauw naar crème met een paar dunne wolken. Geen drukke wolkenfoto.
5. **Geschilderde bomen.** Grote, brede bladvegen in bollen, een kale stam, per boom een andere tint, af en toe bloesem.
6. **Nergens kale grond.** Een ruige berm vol klaprozen, lupines en margrieten, dan een hek, dan graan of geploegd land.
7. **Een weg met een verhaal.** Vlekken, scheuren, reparaties, rode fietsstroken, een overgroeide rand, straatklinkers.
8. **Stevige huizen.** Diepe kozijnen, hoekstenen, bloembakken, markiezen, verkleurde daken. Alles net iets te dik.
9. **Er gebeurt iets.** Publiek, ballonnen, vogels, schapen, geparkeerde auto's, rook uit een schoorsteen.
10. **Zachte randen.** Geen flikkerende sprieten; dat is temporele anti-aliasing.

## 2. Wat hebben we al?

Schaduw tot 420 m, omgevingsschaduw, gloed, nevel, dicht gras, winkelpuien, verkeer (13.0 tot 13.3). Sinds 13.4 ook vloeiende randen (`taa.js`), en bloemen in losse pollen in plaats van blokken.

## 3. Het plan

Volgorde: grootste zichtbare winst per uur werk eerst. *Bouwen* = werelden moeten opnieuw gebouwd worden.

### Stap 1. Licht en kleur (klein, geen bouwen)
- [ ] Zon in 'laat in de middag' op 12 tot 16 graden hoogte, warmer; hemellicht blauwpaars en zwakker (`setSun`).
- [ ] Eigen kleurpalet in `beeld.js`: schaduw naar aubergine, licht naar graan, groen naar geelgroen, minder helderheid.
- [ ] Rustige lucht als verloop met dunne wolken, in plaats van de foto-hemel. Horizon en nevel krijgen dezelfde kleur.
- **Klaar als** Marktdorp (dorp, veld, bos) en Domaso alle zes waarden van `tools/stijl.py` halen, en het andere licht (ochtend, middag) niet verandert.

### Stap 2. Berm en veld (middel, grotendeels geen bouwen)
- [ ] Bloemenberm die doorloopt: klaproos, margriet, lupine en hoog gras, in vlekken gegroepeerd (`gras.js`).
- [ ] Graan, koolzaad en gras op het veld als dichte strook tot 60 m, daarna een vlak in dezelfde kleur (`velden.py`, `gras.js`).
- [ ] Geploegd land met echte ruggen. Houten hek of draad langs weides (*bouwen*).
- **Klaar als** er op tien vaste punten nergens een kale grondtextuur dichter dan 40 m te zien is, en het bos hooguit 15% meer driehoeken kost.

### Stap 3. Bomen (groot, geen bouwen)
- [ ] Blad als brede verfvegen, met de belichting van een bol, zodat elke boom een lichte en een donkere kant heeft (`bomen.js`).
- [ ] Doorschijnend blad tegen de zon in. Per boom een eigen tint; fruitbomen en meidoorn in bloei in de lente en zomer.
- [ ] Verre bosrand in drie lagen die in de nevel oplossen.
- **Klaar als** een laan, een bos en een losse boom naast elkaar overtuigen, zonder dat de wissel tussen de detailniveaus opvalt.

### Stap 4. De weg (middel, deels *bouwen*)
- [ ] Grote vlekken, scheuren, gevulde naden en putten als tweede laag over het asfalt.
- [ ] Rode fietsstroken en klinkers waar OpenStreetMap ze kent (`cycleway`, `surface`), trottoirband met schaduw, gras dat over de rand groeit.
- **Klaar als** twee kilometer weg nergens zichtbaar herhaalt.

### Stap 5. Dorpen (groot, *bouwen*)
- [ ] Dikkere kozijnen, vensterbanken, hoekstenen, bloembakken, markiezen; verkleuring op dak en muur.
- [ ] Tuinen: muurtje, haag, pad, terras. Nu ligt er tussen huis en stoep vaak alleen gras.

### Stap 6. Leven (middel, geen bouwen)
- [ ] Vogels, ballonnen, rook uit schoorstenen, schapen en koeien die bewegen.
- [ ] Publiek met hekken, spandoeken en tekst op de weg op zware klimmen en bij de finish. Eigen ontwerp, zonder merken.

### Stap 7. Dashboard (klein, geen bouwen)
- [ ] Bij een klim: naam, resterende meters en het hellingprofiel in blokjes. Het hoofdmenu (13.4) gebruikt al dezelfde kleuren en letter.

**Laptop.** Stap 1, 4, 5 en 7 werken ook in het klassieke beeld. Stap 2, 3 en 6 krijgen daar een lichte versie of blijven uit. De beeldsnelheid op de Iris Xe mag niet dalen.

## 4. Kleuren

| Naam | Kleur | Waar |
|---|---|---|
| schaduw | `#1e1628` | schaduw, achtergrond van het menu |
| avond | `#33263f` | vlakken en knoppen |
| licht | `#fbf0da` | tekst, zon op muren |
| graan | `#e3a92f` | belangrijkste knop, akkers |
| fietspad | `#b8432f` | gekozen route, rode stroken |
| blad | `#9dab45` | blad in de zon, vlakke weg in het profiel |

Letter: **Overpass**, afgeleid van de letter op verkeersborden.
