# Bouwdoos voor Europese routes

Gemaakt door Codex voor 15.4, overgezet naar 15.6 door Claude. De wereldbouwer gebruikt de bestaande kaart, foto's, terreinmetingen en materialen. De speler bouwt gedeelde geometrie per model; er zijn geen extra modelbestanden nodig. Voertuigen (`verkeer.js`), bijzondere gebouwen (`bijzonder.py`), begraafplaatsen en bruggen in zijwegen (`bruggen.py`) horen er niet bij en gaan voor.

## Waar vindt de keuze plaats?

| Wat | Code | Regel |
|---|---|---|
| Gebouw | `app3d/bouwboek.py` | Selecteer op gebruik, streek, jaar, dichtheid, maat en aantal lagen. Een expliciete dakvorm en een werkelijk gemeten dak gaan voor. Een onbekende soort kan het vorige pad blijven volgen. |
| Gevel, deur en kap | `bouwdelen.py`, `gevels.py`, `kappen.py` | Bereken op de echte gevellengte. Woningen en hotels kunnen onderdelen lenen uit dezelfde functie en een passend tijdvak. Bescherm karakteristieke gevels, winkelpuien, het ritme van de rij en de eigen vorm van kerken. Bekijk `buildings[].onderdelen` in `keuzes.json`. |
| Erf | `tuinen.py`, `omgeving.py` | Laat het pad naar de voordeur open. Zet tuinmeubilair op vlakke grond, caravans op standplaatsen en grotere machines en aanhangers bij agrarische gebouwen. |
| Straat | `straatdelen.py`, `osm3d.py`, `world.py` | Kies lantaarns per straat en wegsoort. Een onbekend bord levert geen nieuwe verkeersregel. Behoud bestaande snelheidsborden, de laadpaal en glasbak uit `functies.py`. |
| Brug en vangrail | `reling.py` | Volg breedte, bocht en hoogte van de weg. Gebruik gemarkeerde bruggen en bestaande veiligheidszones. Specifieke constructies volgen kaartkenmerken. Het rijvlak komt uit de weg zelf. |
| Boom en akker | `straatdelen.py`, `velden.py`, `web3d/woodland.js` (`BIJ_NAAM`), `bomen.js`, `bouwdoos/land.js` | Boomsoorten en snoeivormen bij naam worden getekend zoals alle andere bomen. `bouwdoos/bomen.js` springt alleen in voor knotwilg, leilinde en treurwilg in de klassieke weergave. Braakgrond krijgt voren, wortelgewassen loof en wijnbouw lage ranken. |
| Tegemoetkomende renners | `rijders` in `bouwdoos/plaatsen.js`, `leven.js` | In Nederland alleen de racefietsers, elders alle fietsers. Najaar en winter krijgen lange kleding. De eigen renner staat in `renner.js`. |

## Waar komen de gebouwen vandaan?

De eerste 258 ontwerpen uit het Bouwboek blijven beschikbaar. `streekboek.py` voegt 216 families toe voor alle 14 zones van `europa.STYLES`. In elke streek zijn er 16 extra families per type voor vrijstaande woningen, rijen, flats en boerderijen. De overige 19 typen krijgen er elk acht. Er zijn 3.024 nieuwe regionale uitwerkingen en 3.282 ontwerpregels in totaal. Het is een procedurele bibliotheek. Bouwperioden en regionale kenmerken zijn aannames waar kaartgegevens ontbreken.

1. `bouwboek.gebruik` leest de functie. Kassen, afwijkende gebedshuizen en uitgesloten bouwvormen blijven bij de bestaande verwerking. De kaart bepaalt het grondvlak en de gemeten dakvlakken.
2. `bouwboek.kies` vergelijkt alleen de plaatselijke en algemene kandidaten van dat type. Oppervlakte, verhouding, buurt, periode, architectuur en aantal bouwlagen tellen mee. Dezelfde rij gebruikt een gedeelde sleutel. Plaats, jaar en pandnummer houden de uitkomst reproduceerbaar.
3. In de streken van `bouwstijl.BEKEND` komen steen, pleister en kleur van `bouwstijl.py` (per land, bouwjaar en straatje), behalve bij vakwerk, kerken en een materiaal uit de kaart. `streekboek.PROFIEL` kiest de plaatselijke kap, de materialen elders, raamverhoudingen, gevelindeling en torens. `gevels.py` voegt dichtbij onder meer raamlijsten, daksteunen, luifels en laadperrons toe. `kappen.py` snijdt het profiel op de omtrek. Details blijven op afstand achterwege.
4. `keuzes.json` bewaart bij elk gekozen model `familie`, `modelstreek`, `referentie`, `model`, `gebruik`, `lagen` en `kap`. Met `referentie` vind je het GLB-voorbeeld in de overdracht. `model` geeft de dichtstbijzijnde variant uit de generator. De precieze kaartmaat of het werkelijk gemeten dak kan afwijken.

## Hoe volgt een pand de kaart?

De aanpassing gebeurt bij het bouwen van de Europa-route. De speler leest de gemaakte tegels. Bouw bestaande routes opnieuw. De sleutel `eu5` in `osm3d.py` vraagt dan ook losse bouwdelen op. Als Overpass onbereikbaar is, kan een oudere kaart zonder die delen worden gebruikt. De specifieke Domaso-wereld met `W.lario` behoudt zijn eigen modellen.

1. `pandvorm.kaart` zet OSM-wegen en de ringen van multipolygonen via hetzelfde lokale assenstelsel als de weg om naar meters. Buitenranden bepalen de plattegrond, binnenringen blijven open. `building:part` kan een lagere zijvleugel of een opgetild volume voorstellen. De bouwer knipt overlappende delen uit het hoofdvolume en laat gestapelde delen met gescheiden hoogtebereiken toe. Een deel moet ten minste 8 m² zijn en voor meer dan 80% in het hoofdpand vallen, of zelfstandig liggen. Kleine, ondergrondse en onbruikbare vormen kunnen vervallen.
2. `pandvorm.verrijk` gebruikt `dakvorm.voeg_samen` voor de bronnen van `gebouwdata.py`. Bij passende 3D-dakvlakken (`gf_vorm`) volgen gevel en dak de gemeten vorm. De uitzonderingen van `HOUD_OSM` voor onder andere kerk en kas blijven gelden. Een aanvullende contour zonder overeenkomst in OSM kan een pand toevoegen. Bij een gewone hoogtemeting op een bestaand pand blijft de OSM-omtrek leidend.
3. Bij een ontbrekende 3D-vorm gaat een geldige totale OSM-hoogte in meters voor. Anders kunnen gegevens over goot en nok of totale hoogte uit het aanvullende bestand, en daarna een lokale hoogte via `bronnen.Buildings`, de maat geven. OSM-lagen blijven voor de raamindeling beschikbaar. De bouwer berekent de ontbrekende hoogte uit bouwlagen, gebruik en kap. Ontbreken ook de lagen, dan kiest hij een passend model op grond van streek, buurt en afmetingen.
4. `pandvorm.maatvoering` leest onder meer `height`, `min_height`, `building:levels`, `building:min_level`, `roof:height` en `roof:levels`. De totale hoogte omvat het dak. Bij een verhoogd bouwdeel wordt de vrije hoogte één keer afgetrokken en bij de plaatsing weer opgeteld. Zonder maat geldt 3 m per overgeslagen laag en 2,55 m per aparte daklaag als benadering. `bouwboek.py` en `kappen.py` verwerken ook dakvorm, helling en richting. Gevelvakken worden op lengte ingedeeld en het dak wordt op de plattegrond gesneden.
5. De bestaande controle op vrije rijruimte mag een conflicterend volume verschuiven of weglaten. Bekijk per gekozen model `keuzes.json` onder `buildings[].kaart`. Daar staan `contourbron`, `hoogtebron`, `soort` (dakvlakken, meters, verdiepingen of schatting), `hoeken`, `hoven`, `oppervlak_m2`, `voet_m`, `goot_m`, `hoogte_m` en `verplaatst_m` (oost, zuid). Hoogten zijn relatief aan het plaatselijke maaiveld. Waar van toepassing verschijnen `deel_van` en `terugval`. Bij een ingewikkelde omtrek zonder gemeten dak blijft een procedurele kap een benadering.

## Onderdeel toevoegen

Registreer het recept in de betreffende module in `web3d/bouwdoos/`. `catalogus.js` levert id, groep, standaardwaarden en gebruiksregel. Gebruik `Bouw.deel(naam)` voor groepen in de export. Eenheden zijn meters, Y wijst omhoog, +Z is voor. Houd een stabiele code voor dezelfde variant. Een regel bij de wereldbouw of in `plaatsen.js` bepaalt of het recept geplaatst wordt. Voorbeelden in een module naast `world3d.js` zijn

```js
import { maak, tenue } from './bouwdoos/catalogus.js';
const schutting = maak('schutting', { hoogte: 1.65, materiaal: 0x865032 }).vast;
const wilg = maak('knotwilg', { takken: 14, zaad: 2, seizoen: 'herfst' }).vast;
const rijder = maak('rijder_dijk_lang', { fiets: 'gravel', kleding: 'kust', bagage: 'rol' });
const kleurkeuze = tenue('dijk', 'winter');
```

`maak(id, opties, licht, los)` levert standaard één geïndexeerd net voor vaste delen. Met `los=true` blijven de namen bewaard. Een fietser gebruikt `delen` met lijf, dij, scheen, crank en wiel. `Soort.zet` bestuurt de assen, ook bij het exporteren van de voorbeeldhouding. De losse GLB bevat een stilstaande pose.

## Samenwerken met het Europa-pakket

`modelgrens` in `web3d/europa.js` gebruikt de al geladen geometrie. `plaatsen.js` controleert de vier randen van de lokale voetafdruk. Een kleine correctie van het anker en tot 10% uniforme verkleining zijn mogelijk. Bij ruimtegebrek, een ontbrekende maat of hellingsgegevens blijft het oorspronkelijke Europa-model staan. Bezette terrassen blijven intact. De speler gebruikt bestaande posities. Grote caravans krijgen hun maatcontrole al bij het maken van de camping in `omgeving.py`.

## Tegels en kosten

- Nieuwe punten zijn `bd_<id>` met `[x,y,z,schaal,hoek]`. Daarna volgen optioneel de twee lokale hellingen: `zet` in `omgeving.py` laat een voorwerp tot 10% met de grond meelopen (zonnepanelen tot 20%) en slaat het op een steiler of hobbelig stuk over. Een hoek is in radialen. Bestaande rijen voor `fence` en `wall` kunnen achteraan een hoogtefactor, het hoogteverschil tussen uiteinden en een materiaalcode uit `GRENZEN` krijgen. Houd de volgorde gelijk aan `grenzen` in de speler.
- `plaats` verwerkt alleen herkende rijen en geeft de rest door aan de bestaande speler. Houd die volgorde aan vóór `scatter` en `addInstances`. Gebruik `europeRange` voor zichtafstand en de gedeelde geometrie zolang de speler actief is. Domaso met `W.lario` houdt zijn eigen pad.
- Bouw opnieuw voor gewijzigde gevels, daken, erven, kaartobjecten, grondstroken en bruggen. In oudere Europa-werelden wisselt de speler al bestaande posities en renners af.
- Beoordeel een drukke winkelstraat en een landelijke route op de doelhardware. Vergelijk bij gelijke instellingen het aantal tekenopdrachten, driehoeken, beeldtijd en laden van tegels. Let op objecten in zijstraten en op water. De geometrieproeven meten geen beeldsnelheid.

## Gerichte controles en optionele export

Gebruik de normale Python-omgeving van het project. De test met Node (22.15 of nieuwer) gebruikt de three.js uit `web3d/vendor`. Alles hieronder tot en met `bouwdoos.mjs` zit ook in `tests.run_all`. Exporteer nooit naar een map met handmatig werk.

```sh
python -m tests.test_bouwboek
python -m tests.test_bouwdoos
python -m tests.test_streekboek
python -m tests.test_pandvorm
python -m tests.test_omgeving
python -m tests.test_zijwegen
python -m tests.test_gebouwen
python -m tests.test_functies
python -m tests.test_world
python -m tests.test_overpass
node tests/bouwdoos.mjs
python -m tools.bouwboek ../voorbeeld-panden --delen --ontwerp dijkhuis wierdekerk
python -m tools.bouwboek ../voorbeeld-regio --voorbeelden --delen --streek noords alpen --gebruik vrij boerderij
python -m tools.kunstwerken ../voorbeeld-bruggen
```

Met `--voorbeelden` krijg je één pand per nieuwe regionale uitwerking. Zonder filters exporteert de bouwer alle 21.118 combinaties van ontwerp, lagen, kap en maat. Dit vraagt meerdere gigabytes met de volledige texturen. Exporteer bij voorkeur alleen de gewenste typen en regio’s. Monteer gevels en kappen via de bouwfuncties op de doelmaat. Een los dak uit een GLB past alleen direct op een overeenkomstige maat, oriëntatie en goothoogte.

Sinds 15.7 vullen de streekgegevens bouwjaar, dak, muur, borden en lantaarns aan waar de kaart niets zegt. Zie [STREKEN.md](STREKEN.md).
