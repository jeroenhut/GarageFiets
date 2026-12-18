# Lario 2 • 27 modellen en 8 materialen

**Bekijken.** Open in Garagefiets de link **3D-modellen en materialen** op de ritkaart Domaso – Livo. Gebruik je het losse modellenpakket, dubbelklik dan op **Lario-viewer.html** in de uitgepakte map. De losse viewer kan zonder server of internet werken. Kies een model of materiaal, sleep om het te draaien en scroll om in te zoomen. Met de knop Draadmodel zie je de driehoeken. Via de knoppen onder de voorvertoning kun je het getoonde bestand of de textuurlagen opslaan.

**Importeren.** De GLB-bestanden staan in models. Importeer ze als glTF 2.0 in bijvoorbeeld Blender of je eigen engine. Eén wereldunit is één meter, Y staat omhoog en de voorkant van de gevels wijst naar +Z. De voet van een object of de waterlijn ligt rond Y = 0. De fundering loopt bij sommige objecten wat door. De modellen hebben UV-coördinaten en vertexkleuren. Gebruik een materiaal dat COLOR_0 leest. Voor de drie modellen met een bladmasker staan de kleur en het alfakanaal in de GLB. De overige materiaalsets kun je naar eigen smaak op meshes toepassen.

| Inhoud | Modelnamen | Plaatsing |
| --- | --- | --- |
| Gebouwen | CasaOcra, CasaRosa, Campanile | Voet bij de grond. Beide huizen hebben bogen en luiken. |
| Gevels | Portale, TendaRossa, TendaVerde | Portale op de drempel. Zonneschermen met de oorsprong boven de opening. |
| Gevelgroen | Balcone, Davanzale, Glicine | Bevestiging bij de vloer of de onderkant van een raam. +Z steekt uit de muur. |
| Aan de kade | Lanterna, Ringhiera, Panchina, Gerani, Fioriera, Pergola, Terrazza | Gebruik bij herhaling gedeelde geometrie. |
| Beplanting | Platano, CipressoLario, Oleandro, Cipresso, Vigna | De eerste drie gebruiken Foglie.png met alfa-afkapping op 0,385. Cipresso is een eenvoudiger alternatief. |
| Langs de weg | Barriera, Segnalimite | Vangrail in de lokale X-richting, lengte 4,16 m. De steun steekt door het maaiveld. |
| Boten | Barca, VelaBlu, VelaRossa, Battello | De oorsprong ligt bij de waterlijn. |

Lago.glb is een extra plaatsgebonden oppervlak voor het Comomeer in de coördinaten van de wereld. Het is geen onderdeel van de 27 losse objecten in de viewer. Voor bewegend water gebruikt Garagefiets de shader in web3d/lario.js. In models/catalog.json staan de afmetingen (x, y, z) en aantallen driehoeken.

## Materialen

De map textures bevat acht sets van 1024 × 1024 pixels. Gebruik color.jpg in sRGB en normal.jpg (OpenGL, +Y) en rough.jpg in lineaire kleurmodus. Bij DirectX-normalen spiegel je het groene kanaal. Herhaal de UV's volgens de schaal in meters in textures/assets.json. Daar staan de originele namen en bronlinks per set. De materiaalweergave toont één herhaling op een testvlak. Cielo.hdr is een afzonderlijke panoramalucht.

## Broncode

In de volledige game kan je vanuit de projectmap met de Garagefiets-Python-omgeving de opdracht `python -m web3d.packs.lario.modellen` uitvoeren. Hiermee bouw je de 27 GLB-modellen, de catalogus en Foglie.png opnieuw op. Dit overschrijft lokale aanpassingen aan die bestanden. De plaatsing van de nieuwe onderdelen wordt berekend door `python -m web3d.packs.lario.populate`. De wereld wordt gebruiksklaar meegeleverd. De eenmalige correctie van raamhoogtes uit soglie.py is al uitgevoerd.

## Herkomst

De 27 objectmodellen zijn in dit project gemaakt. De acht materiaalsets en de panoramalucht komen van Poly Haven, CC0, https://polyhaven.com/license. De meercontour is afgeleid uit © ESA WorldCover project 2021 / Contains modified Copernicus Sentinel data (2021) processed by ESA WorldCover consortium. CC BY 4.0, https://esa-worldcover.org/en/data-access. De viewer bevat Three.js onder de MIT-licentie. Het losse pakket heeft een kopie in THREE-LICENSE.txt. In de game staat de licentie in web3d/vendor/r187/LICENSE. De bestaande Garagefiets-onderdelen behouden hun eigen licenties.
