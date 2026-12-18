# Domaso–Livo · bergen en meer

## Bergen activeren

Pak de versie uit. Gebruik op een nieuwe pc eerst `install.bat`. Start daarna eenmalig **Bergen-Domaso.bat** met internetverbinding en wacht op 'Berglaag gereed'. Start de app via `start.bat` en kies Domaso in de demo. Bij een al draaiende app de server opnieuw starten en de pagina verversen.

De demo toont de actieve achtergrond in de zwarte balk. **Sentinel-2 + reliëf** betekent dat beide lagen zijn geladen. **Terrein** is de oorspronkelijke ondergrond, ook als het pakket ontbreekt. Bij een afgebroken download kun je hetzelfde bestand opnieuw starten. Geldige tegels worden hergebruikt. Tijdens het fietsen is voor deze lagen geen internet nodig.

De bestanden staan op de pc die de app serveert, standaard onder `%LOCALAPPDATA%\Garagefiets\data\lario-horizon-v1`. Alleen die submap verwijderen schakelt de uitbreiding uit. Eigen routes gebruiken hun bestaande beelden. Rijlijn, helling, trainer en routebestanden blijven gelijk.

## Vergelijken

Kies dezelfde tijd, hetzelfde weer en dezelfde camera. Gebruik de routepositie in de zwarte balk. Kijk op **6,505 km** naar de linkerwand, op **5,651 km** naar de overgang van bos naar berg en op **7,339 km** naar de verre oever.

- Voeg `?bergen=oud` toe aan het basisadres voor de oorspronkelijke bergen.
- Met `?bergen=foto` blijft de oude nevel gelijk en verandert alleen de bekleding van het bestaande reliëf.
- Zonder parameter zie je ook de buitenste bergkammen en minder nevel. Controleer bij bewegen op gaten en naden. Gebruik bij bestaande URL-parameters `&` als scheiding.

## Techniek en bronnen

`python -m tools.lario_horizon --download` maakt een gedeelde kaart van 1792 × 1664 pixels uit 56 tegels. De kaart is naar de lokale assen omgerekend, verscherpt en in kleur gecorrigeerd. De negen bestaande terreindelen krijgen in `web3d/horizon.js` dezelfde projectie. De steilste rotsen blijven beperkt door de resolutie van het oorspronkelijke terrein en de opname van bovenaf. De buitenring gebruikt 20 hoogtetegels, met een rasterstap van 180 m tot 21,6 km aan weerszijden van het startpunt. De kleuren daar zijn een schatting. Met `python -m tests.test_horizon` test je de omzetting zonder internet.

- EOxCloudless https://cloudless.eox.at by EOX IT Services GmbH (Contains modified Copernicus Sentinel data 2020). Oorspronkelijk beeld en de bewerkte lokale kaart vallen onder [CC BY-NC-SA 4.0](https://creativecommons.org/licenses/by-nc-sa/4.0/). Gebruik deze optie voor niet-commercieel gebruik. Houd bij delen de bronvermelding, licentie en vermelding van bewerkingen bij het beeld.
- [Mapzen Terrain Tiles op AWS](https://registry.opendata.aws/terrain-tiles/) in Terrarium-formaat. Zie ook de [bronvermeldingen per hoogtemodel](https://github.com/tilezen/joerd/blob/master/docs/attribution.md).

De online bronbestanden en de lokale afgeleide bestanden zitten buiten de Git-versie.

## Water vanaf 12.14

Het nieuwe oppervlak is automatisch actief bij Domaso, ook zonder het bergenpakket. De vorm van de oever en de hoogte van het meer zijn ongewijzigd.

- Vergelijk op 0,120 en 0,287 km de rimpels aan de kade, stilstaand en rijdend. Controleer op terugkerende banen en flikkering bij een lage kijkhoek.
- Kijk op 7,339 km naar het meer onder de bocht. Fijn detail wordt op afstand uitgefilterd. De spiegeling van de overkant blijft zichtbaar als het meer in beeld is. Bij softwarematige rendering blijft de extra spiegelpass buiten de fotostand normaal uit.
- Controleer dezelfde posities met WebGPU en WebGL 2 bij gelijk licht en noteer fps. Let op haperingen wanneer het meer opnieuw in beeld komt.

`web3d/ripples.js` maakt één herbruikbare textuur. De shaders in `gpu.js` en `lario.js` mengen drie schalen en een langzaam verschuivend windpatroon. `reflection.js` gebruikt de camera en de omhullende doos van het meer om overbodige spiegelbeelden over te slaan. Test zonder internet met `node tests/water.mjs`.
