# Wat we uit OpenStreetMap halen, en wat nog niet

Nagelopen op 30 december 2026 in de code van 15.22.3, samen met een lijst van ChatGPT. De volgorde om eraan te werken staat in [ONTWIKKELPAD.md](ONTWIKKELPAD.md#3-volgende-stappen).

## Eerst tellen, dan bouwen

Een tag die niemand invult, levert niets op. Geteld in de kaartgegevens van vier gebieden, over de wegen waar auto's rijden, naar lengte:

| Gegeven | VAM-berg | Nijmegen | Veluwezoom | Bad Iburg | Oordeel |
|---|---:|---:|---:|---:|---|
| `maxspeed` | 100% | 100% | 99% | 32% | Goed bruikbaar |
| `surface` | 42% | 96% | 76% | 70% | Goed bruikbaar, gebruiken we |
| `sidewalk` | 27% | 31% | 19% | 34% | Bruikbaar, met een schatting ernaast |
| `lit` | 0% | 22% | 33% | 18% | Gebruiken we |
| `lane_markings` | 17% | 21% | 9% | 18% | Bruikbaar, met een schatting ernaast |
| `lanes` | 17% | 13% | 12% | 16% | Bruikbaar, met een schatting ernaast |
| Fietsstrook | 7% | 15% | 10% | 2% | Gebruiken we |
| `smoothness` | 23% | 0% | 9% | 1% | Soms |
| `width` | 0% | 5% | 1% | 0% | Zeldzaam, gebruiken we |
| `parking:*`, `shoulder` | 0% | 3% | 4% | 0% | Zeldzaam |
| `turn:lanes`, `overtaking`, `cyclestreet` | 0% | 2% | 0% | 1% | Bijna nooit |
| `embankment`, `cutting`, `surface:colour`, `cycleway:width` | 0% | 0% | 0% | 0% | Niet gevonden |

Verder:

- **Oversteekplaatsen**: 212 in totaal. 179 worden nu een zebrapad, 124 zijn volgens de kaart gemarkeerd. Er staan 30 oversteken met verkeerslichten bij.
- **Bomen**: 638 losse bomen, 4 met soort of geslacht, 2 met hoogte, geen met kroonbreedte.
- **Gebouwen**: ongeveer 25.000. Bijna de helft heet alleen `building=yes`. Materiaal en kleur staan er vrijwel nooit bij, lagen bij minder dan 1%. Het bouwjaar in Nederland komt uit het gebouwregister.
- **Akkers**: 185, geen enkele met `crop`.

Dit zijn vier gebieden in Nederland en Duitsland. Voor de Alpen, Italië, Spanje en Vlaanderen is het nog niet geteld.

**Handig om te weten:** van alle wegen (`way["highway"]`) worden alle kenmerken al bewaard, in `osm3d.json` bij de route. Nieuwe kenmerken van wegen vragen dus wel opnieuw bouwen, maar niet opnieuw ophalen. Een nieuwe soort object (rots, skilift) moet eerst in de vraag van `osm3d.py` en wordt dan wel opnieuw opgehaald.

## Wat er al is

Wegbreedte, wegdek, fietsstroken, zijwegen, bruggen, vangrails, keermuren, drempels, borden, straatlantaarns, bushaltes, bankjes, prullenbakken, brievenbussen, fietsenrekken, picknicktafels, drinkwater, fietspompen, laadpalen, glasbakken, paaltjes, hekken, heggen, wegwijzers, kunstwerken, fonteinen, speeltuinen, campings, begraafplaatsen, sportvelden, spoor, hoogspanningslijnen, windmolens, watertorens, zonnevelden, boomgaarden, wijngaarden en **knooppuntborden met het echte nummer** (`rcn_ref`). Een school krijgt een hek, fietsenrekken en een vlaggenmast. Meer dan 40 soorten winkels en horeca krijgen een eigen pui. `smoothness` telt mee in de weerstand van de trainer (`app/terrain.py`), nog niet in het beeld.

## Wat nog niet

| Groep | Ontbreekt |
|---|---|
| Weg | `lane_markings`, `lanes`, `sidewalk`, soort oversteekplaats, streep bij `stop` en `give_way`, `maxspeed` voor het verkeer, slecht wegdek in beeld, `overtaking`, `turn:lanes`, `kerb`, `parking:*` |
| Naast de weg | `natural=cliff`, `bare_rock`, `scree`, `ford`, wildrooster |
| Verte | `natural=peak`, `mountain_pass`, `aerialway`, kasteel als eigen vorm, vuurtoren, grote torens die langer zichtbaar blijven |
| Plekken | stadspoort en stadsmuur, fort, stadion, waterval, steengroeve, uitzichtpunt, jachthaven, parkeerterrein, tram, zwembad, atletiekbaan |
| Klein | fietssluis, verkeersspiegel, brandkraan, informatiebord, reclamezuil, voordeur op de echte plek (`entrance`), terras als eigen vlak |
| Fietsen | bewegwijzerde routes en netwerken (`route=bicycle`), bergpassen met naam |

## Waar we van de lijst van ChatGPT afwijken

- **Taluds en holle wegen**: hij wil ze uit `embankment` en `cutting` halen. Die staan er in geen van de vier gebieden bij. Het idee blijft goed, maar de vorm moet uit de hoogtemetingen komen.
- **Pijlen en rode fietsstroken uit de kaart**: bijna nooit of nooit ingevuld. Rood blijft een regel per land.
- **Boomsoort en gewas**: te zeldzaam. De keuze per streek en de satellietkaart van gewassen (`velden.py`) blijven leidend.
- **Knooppuntborden, spullen bij scholen en winkels**: die zijn er al.
- **Verkeer op echte busroutes en afslagverboden**: veel werk voor iets wat je zelden ziet. Niet doen.
