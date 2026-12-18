# Garagefiets 12.9 · Natuur en licht

Deze uitgave combineert de lichtupdate van 12.8 en de natuurupdate van 12.9 in één installatie op basis van 12.7. De bestaande bibliotheek, trainerinstellingen en CUBE Attain zijn bruikbaar.

## Eerste rit op Windows

1. Sluit de oude Garagefiets-server. Pak de hele zip in een nieuwe map uit. Bewaar de map van 12.7 voorlopig.
2. Open de uitgepakte map `garagefiets`. Bij een eerste installatie voer je `install.bat` uit. Start de 3D-game met `start3d.bat`. De Windows-versie gebruikt de bestaande gegevensmap onder %LOCALAPPDATA% en je ingestelde bibliotheek.
3. Kies **Seizoen** boven de routes. De browser onthoudt de keuze. Keer naar het overzicht terug om een ander jaargetijde te kiezen en open de rit opnieuw.
4. Probeer **Veldzoom → Fietsen → Demostart → Bos** op 1,02 km. Start de demo en wissel met **T** tussen de lichtstanden. **Page Down** springt 250 meter vooruit en **Page Up** 250 meter terug, begrensd door start en finish.
5. Kies in Domaso de fotopunten met **N** en **V**. Met **P** schakel je daar de fotokwaliteit in. Op tragere computers kan dit de beeldsnelheid merkbaar verlagen.

Bij de eerste rit probeert de browser WebGPU. Je kunt bovenaan ook **WebGL 2** kiezen. Gebruik bij een oude versie in beeld Ctrl+F5. De vier meegeleverde werelden zijn direct bruikbaar. De drie Europese proefritten zijn ontworpen voorbeelden. Domaso–Livo is een benadering van de werkelijke route.

## Wat je ziet

- **Licht**. Het startpunt, de breedtegraad en een datum per seizoen bepalen de zonnestand voor ochtend, middag en avond. De stand **Zon op routelocatie** gebruikt in plaats daarvan de actuele UTC-datum en -tijd en de geografische lengte. De zon wordt iedere minuut bijgewerkt. In het donker blijft er schemerlicht om de rit zichtbaar te houden. Het gekozen seizoen blijft bepalend voor de planten. Er is geen koppeling aan actuele weersverwachtingen.
- **Lucht en water**. Een kleine HDR-kopie van de lucht belicht glanzende oppervlakken. De zichtbare lucht behoudt de oorspronkelijke resolutie. De golven van het Comomeer vervormen de weerspiegeling van het panorama. Deze benadering weerspiegelt geen afzonderlijke gebouwen of boten. Luchtkleur en nevel veranderen met de zon.
- **Materialen**. Op de standaardweg geven nieuwe normal- en ruwheidstexturen het asfalt een fijnere korrel. Op de rotsblokken uit de standaardset wordt de geometrie licht vervormd. Het terrein gebruikt de bosbodemtextuur, microreliëf in de kleur en seizoentinten. De rijlijn en weerstand blijven gelijk. Contactschaduw gebruikt de bestaande lokale schaduwkaarten. Schermruimte-AO blijft een optionele WebGL-functie.
- **Natuur**. Twaalf soorten met elk vijf verschillende 3D-vormen. Bloeiende bermen, verkleuring, gewashoogte en bladverlies hangen van het seizoen af. De winter is een vegetatievariant zonder algemene sneeuwlaag. Sommige bestaande decorstukken en verre achtergronden behouden hun oorspronkelijke kleuren. Graanvelden, boomgaarden en weiden gebruiken de bestaande perceelindeling.
- **Afstand**. De dichtstbijzijnde bomen gebruiken 3D-takken. Op afstand gebruikt elke soort twee kruisende vlakken met een uit het model afgeleide afbeelding. De modellen delen geometrie en materialen per soort, met instancing per tegel en een gedeelde groep voor dichtbij. De wissel kan op open terrein zichtbaar zijn.

## Gegevens en hergebruik

Een bestaande wereld gebruikt de nieuwe weergave meteen. Bij het opnieuw bouwen van een eigen GPX-route kan de software ook nieuwe tags meenemen. De bouwer herkent onder meer Pinus, Picea, Abies, Platanus, Cupressus, Corylus, Quercus en Betula. Een herkende soort weegt zwaarder dan algemeen bladtype. Een expliciete boomhoogte stuurt de schaal aan. Een beschikbaar lokaal kruinhoogteraster kan die schaal daarna bijstellen. Zonder soortinformatie gebruikt de viewer een regionale mix.

De beeldanalyse voor Mapillary en lokale foto's levert aanwijzingen voor hoog en laag groen. Alleen bij voldoende dekking worden aanvullingen overwogen. De bouwer controleert afstand tot bestaand groen en overlappende fotowaarnemingen. Soorten worden niet uit de foto's gediagnosticeerd. De aantallen staan bij nieuwe builds in `keuzes.json` onder `sources` als `osmSpecies`, `osmTreeHeights`, `photoGreen` en `canopy`. Voor een nieuw resultaat zijn brondata nodig. Er worden geen nieuwe API-sleutels meegeleverd.

In `web3d/packs/woodland` staat één GLB per soort. Importeer het bestand in bijvoorbeeld Blender en kies een van de vijf losse objecten. Zet de horizontale verplaatsing van dat object op nul. De oorsprong ligt bij de stamvoet. De eenheid is een meter, Y wijst omhoog. Elk bestand bevat de eigen kleur- en transparantietextuur. De aparte winterkaarten hebben dezelfde UV-indeling en kunnen op de plaats van de zomerkaart worden gebruikt. Gebruik voor bladeren dubbelzijdige weergave met alfa-afkapping.

De map bevat ook drie sets van elk een normal-, hoogte- en ruwheidskaart. Gebruik deze als lineaire gegevens. Een deel van de kaarten is bedoeld voor hergebruik buiten de standaardweergave. De generatoren zijn `python -m tools.woodland` en `python -m tools.surfaces`. Ze vereisen daarnaast Pillow. Voer ze met gesloten game uit. Genereren is voor het spelen niet nodig.

## Controle

De tabel vergelijkt vaste camera's met hetzelfde lichtmenu, WebGL 2, 1088 × 612, 330 m zichtinstelling en 2048-pixelschaduwkaarten. De teller van Three.js omvat ook schaduwpasses. Bij de vergelijking is de afstand vastgezet en is alleen het meetbeeld gerenderd na het laden van de tegels. Kleine verschillen door de bestaande variatie van decorstukken blijven mogelijk.

| Route en afstand | Driehoeken 12.7 | Driehoeken 12.9 | Tekenopdrachten 12.7 → 12.9 |
| --- | ---: | ---: | ---: |
| Domaso 310 m | 1.498.476 | 924.018 | 464 → 310 |
| Domaso 650 m | 1.269.276 | 1.260.247 | 413 → 437 |
| Veldzoom 590 m | 615.095 | 322.139 | 327 → 205 |
| Veldzoom 1.020 m | 1.497.560 | 536.052 | 385 → 315 |
| Bergweide 680 m | 1.095.862 | 375.278 | 352 → 219 |
| Sierra 350 m | 930.994 | 425.337 | 367 → 219 |

Deze meting zegt niets over gegarandeerde fps. Op 650 m in Domaso zijn er extra tekenopdrachten ondanks een iets lager aantal driehoeken. De belichting kost ook rekentijd. WebGPU en WebGL 2 zijn gerenderd in Chromium met SwiftShader. Een fysieke Windows-videokaart en echte fietstrainer zijn niet beproefd. De lokale Three.js-versie laat de standaardkanaalvolgorde van GPU-texturen aan de browser over om een compatibiliteitsprobleem te voorkomen.

Voor ontwikkelaars zijn de nieuwe controles `python -m tests.check_nature` en `node tests/daylight.mjs` (getest met Node 24). Zie [START-EUROPA.md](START-EUROPA.md) en [BRONNEN-LARIO.md](BRONNEN-LARIO.md) voor de overige functies en bronnen.
