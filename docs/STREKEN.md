# Streekgegevens

Wat de kaart niet weet, vult de app aan met schattingen per streek: bouwjaar, dakvorm, muur, begroeiing en bordcodes. ChatGPT stelde de gegevens samen voor 15.6 (25 dec 2026), Claude koppelde ze in 15.7.

**Volgorde.** Een tag op de kaart, een gemeten dak, een foto en de buren gaan altijd voor. De streek is de laatste terugval.

| Wat | Bestand | Gebruikt in | Regel |
|---|---|---|---|
| Bouwjaar | `app3d/streken.json` | `Buurt.jaar` in `bouwstijl.py` → `streken.jaar` | Alleen woningen. Eerst `start_date`, dan de mediaan van de buren binnen 90 m. Een blokje van 160 m komt uit één tijd; 30% van de losse huizen is er later tussen gebouwd. Staat er een kerk binnen 230 m, dan telt het als oude kern. |
| Dak | `app3d/streken.json` | `kies` in `bouwboek.py` → `streken.dak` | Alleen zonder gemeten dak en zonder `roof:shape`. Weegt mee in de keuze van het ontwerp; het ontwerp bepaalt welke daken kunnen. |
| Muur en kleur | `app3d/streken.json` | `stijl` in `bouwboek.py` → `streken.muur` | Woningen buiten `bouwstijl.BEKEND`. Een straatje (110 m) krijgt hooguit vier combinaties. Nederland, Duitsland en omgeving houden de regels van `bouwstijl.py`. |
| Borden | `app3d/borden.json` | `borden` in `straatdelen.py` | Onbekend is geen bord. Codes die nog een controle vragen of alleen op een ander bord lijken, staan er niet in. |
| Begroeiing | `web3d/streken.js` | `biome.js` (`streekOp`, `mixFor`, `bermVlekken`, `grasTint`), `berm.js`, `woodland.js` | Bloei volgt het seizoen. Boven 1100 m gelden de planten van de Alpen. Paars en roze zijn een accent. |

`world.json` bewaart in `europa.traject` waar langs de route welke streek begint. Een oude wereld heeft dat niet: ligt die in één streek, dan werkt de begroeiing toch; anders blijven de grove mengsels van `biome.js` gelden.

## Karakter per gebied (15.14)

`web3d/karakter.json` geeft de 27 trainingsgebieden hun eigen gezicht. Het geldt voor elke route waarvan het midden in zo'n gebied ligt. `ook` noemt andere plekken met hetzelfde karakter, zoals Hoei bij de Ardennen. Deze gegevens gaan vóór de streek; een tag op de kaart en een dakkleur uit de luchtfoto gaan daar weer vóór.

| Veld | Wat | Gebruikt in |
|---|---|---|
| `bouw` | muren en daken met kans, luiken, vakwerk; `kans` = welk deel van de oude huizen meedoet | `app3d/karakter.py` (bij het bouwen) |
| `flora` | beplanting tot een hoogte in meters; de mengsels staan onderin het bestand | `biome.js`, `woodland.js` |
| `boomgrens`, `kaal` | hoogte waarop bomen en waarop gras ophoudt | `groeikracht` in `karakter.js`, `gpu.js` |
| `sneeuw` | hoogte waar de helft wit is, voor lente, zomer, herfst en winter; `null` = nooit | `sneeuwgrens` in `karakter.js`, `gpu.js` |
| `weg` | kleur en leeftijd (0 tot 1); beton en kasseien komen sinds 15.17 van de kaart (`wegdek.py`) | `wegdek` in `gpu.js` |
| `rots`, `aarde` | kleur van steile hellingen en akkers | `gpu.js` |
| `wei`, `hoog`, `vogel` | vee, dieren boven de boomgrens, vogels | `dieren.js`, `sfeer.js` |

De waarden zijn schattingen van Claude, geen metingen. Klopt er iets niet, verander dan het getal; de speler gebruikt het meteen, alleen `bouw` vraagt opnieuw bouwen. Tests: `tests/karakter.mjs`, `tests.test_karakter`.

## Bijwerken

De drie gegevensbestanden zijn gemaakt met `python -m tools.streekdata <bronbestand.json>`. Verander ze niet met de hand. Tests: `tests.test_streken`, `tests/biome.mjs`.

## Hoe zeker is dit?

- **Bouwperiodes:** landelijke woningtelling 2011 (JRC130997, bijlage 1), door ChatGPT herwogen naar streek en buurt en bijgewerkt tot 2026. De verdeling over streken en buurten is een schatting.
- **Daken, muren, kleuren:** schattingen op basis van JRC130897, TABULA/EPISCOPE en de eigen profielen in `streekboek.py`.
- **Planten:** soorten en verspreiding volgens FloraVeg.EU, EEA en de Europese bosatlas. Aandelen, hoogtes en kleuren zijn schattingen.
- **Borden:** wiki van OpenStreetMap en bordenlijsten per land. Alleen Nederlandse tags zijn met echte kaartgegevens getoetst.
