# Garagefiets 12.7 · CUBE Attain C:62

## Uitrusting

Kies bij de start of tijdens een pauze een helm (Vent of Aero) en een bril (Ice of Amber). De game onthoudt deze keuzes. De link bij de renner opent de viewer met de gekozen combinatie. In de viewer kun je via **Hoofd bekijken** de pasvorm van alle kanten bekijken. De GLB-export gebruikt de combinatie die je daar hebt gekozen. De spiegelende uitstraling van de glazen komt uit een kleurverloop en de belichting.

## Rijden

1. Sluit een nog draaiende Garagefiets-server en pak het volledige pakket uit in een nieuwe map. Bewaar de vorige versie. Zie [START-EUROPA.md](START-EUROPA.md) voor de eerste installatie.
2. Open **start3d.bat** en kies een route. Kies onder **Fietser** de man of de vrouw. Wisselen kan ook in het pauzemenu. De keuze wordt in de gedeelde instellingen opgeslagen. **Profiel** bepaalt de fietsparameters voor de simulatie. De zichtbare fiets blijft de turquoise CUBE.
3. Klik op **Demo (zelf rijdend)**. **Page Down** springt 250 meter vooruit en **Page Up** 250 meter terug. De sprong stopt bij de routegrenzen. Deze toetsen gelden alleen voor demo's. De gewone rit met trainer blijft ongewijzigd.
4. Met **CUBE Attain in 3D** in de bibliotheek kun je de modellen rustig bekijken. Sleep, scrol, pauzeer of kies **Alleen fiets**. De keuze in deze viewer verandert de instellingen van de rit niet.

In de videoversie via **start.bat** staat de keuze bij **Instellingen → Jouw fietser**. Daar heeft een eerder geüpload eigen model voorrang. Zonder zo'n upload gebruikt de videoversie dezelfde ingebouwde renners. De standaardkleuren van de kleding zijn blauwgroen voor de man en koraalrood voor de vrouw. Zelf ingestelde kledingkleuren blijven behouden.

## Modellen en animatie

De modellen staan in `web3d/packs/rider/`. De fiets komt uit het eerdere CUBE-project van de gebruiker. De wielbasis en geometrie volgen dat spelmodel. Het is geen opgemeten fabrieksmodel. Het frame heeft een vaste kleur. Bij het trappen bewegen de benen met de cadans en draaien de wielen op basis van de afgelegde afstand. De ketting heeft geen afzonderlijke schakeltjesanimatie.

- `Cube_Ride.glb` bevat het frame, de wielgroepen, stuurinrichting, crank en pedalen.
- `Floris.glb` en `Fenna.glb` bevatten de bronmodellen. Bij het laden worden de oorspronkelijke romp en ledematen vervangen door nieuwe oppervlakken in `web3d/anatomy.js`. De renners hebben eigen verhoudingen voor bekken, romp, schouders en ledematen. Het hoofd gebruikt een gedeelde basis met aangepaste kaak, wangen en gezichtsdetails. De leeftijd van rond de dertig is een ontwerpdoel.
- `web3d/rider.js` berekent de houding op de fiets. De heupen blijven bij het zadel. De armen en benen buigen afhankelijk van de stuur- en pedaalstand. De kniecontour wordt over de hele beweging opnieuw berekend. De kleding heeft gekleurde panden, manchetten, een rits en achterzakken.
- Voor de complete modellen inclusief fiets kun je de GLB-export gebruiken. Open **CUBE Attain in 3D** en kies **Man** of **Vrouw**. Sleep **Pedaalstand** om één stand te inspecteren. Met **Afspelen** hervat je de beweging. De viewer toont de standaardkleuren van de kleding.
- **Exporteer 3D-model · GLB** maakt een complete combinatie met een doorlopende trapanimatie van 0,8 seconde per omwenteling (75 rpm). De export bevat 16 bemonsterde houdingen per omwenteling, textures en aparte draaipunten voor de wielen en cranks. Dit is een vaste animatie met morph targets. In de game worden de houding, cadans en wielrotatie live berekend.

## Inbouwen

Voor hergebruik in Three.js importeert een module `buildRider`, `updateLegs` en `removeRider`. Gebruik de importmap van `web3d/atelier.html` en behoud de mapstructuur. Gebruik meters met Y naar boven en de rijrichting langs de negatieve Z-as. De oorsprong is het contactpunt van het achterwiel.

```js
const renner = buildRider({rider: 'vrouw'});
await renner.userData.ready;
scene.add(renner);
// Per frame, met de drie hoeken in radialen
updateLegs(renner, crankhoek, wielhoek, stuurhoek);
// Bij het beëindigen van de weergave
removeRider(renner);
```

Draai vanuit de programmamap `python -m tools.athletes` om de twee bronvarianten opnieuw te maken uit het meegeleverde `rider.glb`. Met `python -m tools.standalone_cube` maak je de zelfstandige HTML-viewer voor Chrome of Edge met WebGL 2.

## Herkomst

Basisrig, gezicht, schoenen en handschoenen zijn gebaseerd op de meegeleverde [REZVIVO](https://github.com/thpg/rezvivo)-modellen (GPL-3.0-or-later, hoofd uit MakeHuman, CC0). Zie `web3d/packs/rezvivo/LICENSE.txt` en `web3d/packs/rider/GPL-3.txt`. Aanpassingen in versie 12.7 omvatten de lichaamsvormen, uitrusting, materialen, positionering en aansturing. Three.js staat lokaal in `web3d/vendor/r187` met MIT-licentie.
