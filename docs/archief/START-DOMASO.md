# Garagefiets 12.7 • Domaso – Livo • Lario 2

In Europa 02 gebruikt de rit het gecorrigeerde hoogteprofiel met 628 hoogtemeters. Zie ook [VERSIE-2.md](VERSIE-2.md) voor de renderer, de gecomprimeerde tegels en de instellingen.

## Eerste rit

1. Pak de hele zip uit in een nieuwe map en sluit een eerder gestarte Garagefiets 3D op poort 8001. De originele installatie mag blijven staan.
2. Open de uitgepakte map garagefiets en dubbelklik op **start3d.bat**. Deze gebruikt dezelfde Python-omgeving, bibliotheek en lokale instellingen als versie 12.4. De pakketcontrole bij het opstarten kan internet nodig hebben. Als de browser eerder opent dan de server, vernieuw dan de pagina op http://127.0.0.1:8001/.
3. Kies **Domaso – Livo → Fietsen**. De kaarttegels, het GPX-profiel, de gebouwen en het landschap zijn al aanwezig. Je hoeft geen route te importeren of wereld te bouwen.
4. Om de omgeving te bekijken kies je onder **Demostart** een locatie en dan **Demo (zelf rijdend)**. PgDn en PgUp springen per 250 meter. H verbergt de gegevens, C verandert de camera, T wisselt het licht, S maakt een foto en F toont de prestaties. De demo bewaart geen rit.
5. Voor een training kies je de trainer of simulator en daarna **Start**. Een gewone rit begint aan het begin van de GPX. De gebruikelijke instellingen voor ritopslag en eventuele automatische uploads blijven actief.

Als de laptop hapert, laat automatische kwaliteit aan. Test eerst op de pc met de RTX 5060. Het laden van de eerste kaarttegels en materialen kost tijd. Beeldsnelheid hangt af van hardware, schermresolutie en de belichting. Kijk voor de algemene installatie en bediening in README.md.

## Probeer eerst de boulevard

Kies bij **Demostart** onder **20 fotopunten** het derde punt, **Avond aan het meer**. Zet **Fotostand** aan en klik op **Demo**. Met **N** spring je naar het volgende fotopunt en met **V** naar het vorige. Ieder punt heeft een eigen combinatie van afstand, licht en camera. De vaste foto-instellingen gelden alleen in de demo. Met H maak je het scherm leeg. Met S download je de huidige weergave. Bij een grote sprong heeft de game even nodig om de nabijgelegen tegels te laden.

Met P zet je op deze rit de fotostand aan of uit. Die zet de renderresolutie op 100%, zet tijdelijk de automatische kwaliteitsregeling stil en gebruikt een schaduwkaart van 2.048 pixels. Dit kan ten koste gaan van de beeldsnelheid. De hoeveelheid begroeiing en de zichtafstand hangen ook af van de grafische kaart. Begin voor een training met automatische kwaliteit. De vaste schaduw onder bebouwing en bomen blijft zichtbaar in de lichte weergave.

## Wat is erbij gekomen

- 27 losse modellen, waaronder de nieuwe balkons, zonneschermen, bloembakken, platanen, cipressen, oleanders en geprofileerde vangrail. De 3D-viewer vind je via **3D-modellen en materialen** naast de knop Fietsen. De viewer bevat ook acht herbruikbare PBR-materiaalsets met elk een kleur-, normaal- en ruwheidstextuur.
- Schaduw van huizen en bomen, ochtend- en avondlicht, variatie op berghellingen, luiken met lamellen, dorpels en natuurstenen keermuren. De schaduwkaart Ombra.png wordt met de rit meegeleverd.
- 3.926 terreinpunten langs waterlopen buiten het Comomeer zijn opnieuw geschat. Raamopeningen en entrees langs de straat zijn op hoogte gebracht of verwijderd wanneer ze grotendeels onder de weg lagen.
- De map bevat tevens rijlijn.json voor je eigen engine. De losse GLB van de volledige scène zit in het aparte exportarchief. De game gebruikt een tegel per gebied en heeft dat archief niet nodig.

## Parcours en beelden

De route is 21,176 km lang. Garagefiets berekent circa 630 m stijging na het gladstrijken van de GPX-hoogtes. De ruwe GPX bereikt 670,3 m. De rit loopt vanuit Domaso via Gravedona, Peglio en Livo terug naar Domaso, met nog een lus richting Gaggio. Er zijn 36 kaarttegels van 500 m, 1.659 gebouwen en 27.829 geplaatste bomen. Het detailgebied loopt ongeveer 300 m aan weerszijden van het parcours en gaat over in een grover berglandschap.

De 3D-wereld is een gestileerde interpretatie. Zie web3d/packs/lario/preview voor gamebeelden in de fotostand. In de game gelden je eigen fietserkleuren. Kleine verschillen tussen de GPX en de kaart, overlappingen bij keerpunten, hoogteverschil tussen voorwerpen en ondergrond, of zichtbaar wisselende details blijven mogelijk. De rit heeft een vaste rijlijn. Je kunt geen willekeurige zijweg inslaan.

## Bestanden en hergebruik

- domaso/route bevat de oorspronkelijke GPX, het profieloverzicht en vooraf berekende gegevens voor beschutting en wegdek. De GPX bevat de oorspronkelijke Strava-link en auteursinformatie. Houd daar rekening mee als je bestanden deelt.
- domaso/world bevat world.json, de tegels, far.glb en Strada.glb. De browser maakt de rijbaan zelf uit world.json. Strada.glb is de afzonderlijke wegmesh voor export.
- web3d/packs/lario bevat de 3D-objecten, materiaalmappen, de HDR-lucht en de catalogus. Zie LEESMIJ.md in die map voor de oriëntatie, eenheden en hergebruik. De losse modellenzip kun je weglaten als je deze volledige map al hebt.
- web3d/lario.js laadt de modellen, hergebruikt ze per tegel en rendert het water. web3d/world3d.js gebruikt de bestaande camera, fietser en belichting. De browserbibliotheken staan lokaal in web3d/vendor.
- De extra rit heeft een eigen identificatie in app/server.py en app3d/server.py. Hij leest rechtstreeks uit de programmamap. Een eventuele eigen Domaso-route met een andere identificatie blijft in je bibliotheek. Wil je de wereld later zelf opnieuw genereren, importeer de GPX als eigen route. De standaard bouwer maakt dan een nieuwe wereld zonder de specifieke Lario-aankleding.
- export_lario.py maakt vanuit deze map met Python, NumPy en OpenCV een statische Domaso-Livo.glb en schrijft ook rijlijn.json. Bij opnieuw exporteren worden beide bestanden overschreven. De export is bedoeld voor import in 3D-software. SCENE.md beschrijft de verschillen. 

## Controles voor ontwikkelaars

Voer vanuit de programmamap met de bestaande Garagefiets-omgeving `python -m tests.check_lario` en `python -m tests.check_lario2` uit. Ze gebruiken tijdelijke opslag en controleren de ingebouwde route, modellen, kaarttegels, materialen, fotopunten, de rijlijn en een korte rit met de simulator. Voor de tweede test is de meegeleverde rijlijn.json nodig. De simulatie controleert geen fysieke Bluetooth-trainer.

Bewaar deze versie apart als je een reguliere Garagefiets-update installeert. De gewone updater kan de aangepaste bronbestanden vervangen. De kaart- en materiaalbronnen staan in BRONNEN-LARIO.md. De oorspronkelijke licenties in web3d/packs blijven gelden.
