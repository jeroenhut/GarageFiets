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

Alle zeven stappen zijn in 15.0 in een eerste volledige versie gebouwd. *Bouwen* = zichtbaar nadat de wereld opnieuw gebouwd is; de rest werkt meteen in elke bestaande wereld.

### Stap 1. Licht en kleur
- [x] Zon in 'laat in de middag' op 19 graden, warmer; hemellicht blauwpaars (`setSun`). Eerst was 12 tot 16 graden bedoeld, maar dan ligt in een dorp de hele straat in de schaduw.
- [x] Eigen kleurpalet in `beeld.js`: schaduw naar aubergine, licht naar graan, groen naar geelgroen.
- [x] Rustige lucht als verloop met dunne wolken. Horizon en nevel in dezelfde kleur. Ochtend, middag en avond zijn niet veranderd.

### Stap 2. Berm en veld
- [x] Doorlopende bloemenberm in vlekken, per seizoen anders (`berm.js`); hoger gras dat over de rand van de weg groeit (`gras.js`).
- [x] Houten hek of draad langs open land.
- [ ] Geploegd land met echte ruggen. Verderop dan 40 m ligt er nog kaal gras op het veld.

### Stap 3. Bomen
- [x] Blad als brede verfvegen met een gouden en een donkere kant, per plek een eigen tint. Meidoorn en appel in bloei.
- [x] Verre bosrand in drie lagen (`verte.js`).
- [ ] Olijfbomen en ander licht blad worden in de zon iets te geel.

### Stap 4. De weg
- [x] Reparatievakken met teernaad, dichtgesmeerde scheuren, haarscheurtjes, vlekken en versleten strepen (`gebruikt` in `gpu.js`).
- [ ] Trottoirband met een duidelijke schaduw.

### Stap 5. Dorpen (*bouwen*)
- [x] Dikkere kozijnen, vensterbanken, hoekstenen, bloembakken, markiezen. Verwering op dak en muur werkt ook zonder bouwen.
- [x] Voortuinen met muurtje, haag of hekje, pad en planten (`tuinen.py`).
- [ ] Achtertuinen en open plekken in het dorp zijn nog een glad grasveld.

### Stap 6. Leven
- [x] Ballonnen, vogels en een kudde die graast (`sfeer.js`). Rook uit schoorstenen (*bouwen*).
- [x] Publiek met hekken, spandoeken en tekst op de weg op de zwaarste klimmen en bij de finish. Tussen de hekken rijden geen auto's.

### Stap 7. Dashboard
- [x] Klimbord met naam, resterende meters en helling in blokjes (`klim.js`), op elke route. De straatnaam erbij vraagt *bouwen*; anders staat er 'Klim 2 van 5'.

### Gemeten in 15.0

| | Doel | Dorp | Veld | Kom | Dorp, tweede plek | Bergweide |
|---|---|---|---|---|---|---|
| Helderheid midden | 15 tot 38 | 19 | 22 | 25 | 32 | 20 |
| Donkerste deel | 7 tot 25 | 14 | 14 | 15 | *26* | 13 |
| Verzadiging | 0,48 tot 0,62 | 0,49 | 0,51 | 0,49 | 0,53 | 0,60 |
| Kleurtoon blad | 48 tot 64 | 58 | *66* | 60 | 52 | 64 |
| Warmte in het licht | 30 tot 50 | *28* | *25* | 33 | 43 | 37 |
| Warmte in de schaduw | -9 tot 10 | -5 | -8 | -7 | 8 | *-18* |

*Cursief* = net buiten het doel. Dat zijn plekken die bijna helemaal in de schaduw liggen, en een blauwe bestelwagen vlak voor de camera (Bergweide; die is daarna grijs geworden). De kom haalt alle zes waarden.

**Laptop.** Het klassieke beeld krijgt het licht, de weg, het klimbord, een derde van de bloemen en de helft van het publiek. Sinds 15.10 zijn er een laptopstand en een zuinige stand ([SNELHEID.md](SNELHEID.md)). Hoe snel dat op de Iris Xe is, is niet gemeten. Hapert het: zet *Verkeer en mensen* op *Geen*, dan is ook alles uit `sfeer.js` weg.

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
