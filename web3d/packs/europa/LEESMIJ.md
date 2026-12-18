# Europa 02 • Garagefiets

De collectie bevat 504 gebouwvarianten, 37 modellen voor landschap, tuin en straat en 24 materialen. De ontwerpen en de texturen zijn procedureel gemaakt voor Garagefiets. Je kunt de GLB-bestanden direct in een 3D-editor of game importeren. Eén eenheid is één meter, Y staat omhoog en de voorgevel staat aan de positieve Z-kant. Behoud de vertexkleuren, UV-coördinaten en transparantiemaskers van de planten.

## Gebouwen

In huizen staan twaalf typen per streek, van winkel en woonhuis tot schuur en appartementenblok. De bestandsnaam geeft de streek en het type aan. Naast de basisvorm zijn er per type een galerij en een atelier met een eigen gevel en andere afmetingen. In catalog.json staan de voorkeuren voor plaatsing en herhaling. Elk bestand bevat zijn eigen kleurtexturen van 224 × 224 pixels. In huizen/index.json staan ook de maten, de materialen en de details. In de game bepaalt dezelfde bouwcode de vorm aan de hand van de echte grondcontour. Ramen, aantal verdiepingen en het dak kunnen daardoor afwijken van het losse voorbeeld.

## Planten en erf

In models vind je bomen, bloeiende bermen, gewassen, strobalen en andere erfelementen. De bomen hebben takken en bladvlakken met een transparantiemasker. Voor dichte velden gebruik je de lichte modules met gekruiste vlakken om de vijf meter. Combineer maize met corn en sunflower met helianthus voor enkele volledig gemodelleerde planten dichtbij de camera. Zet trellis op dezelfde plek als vine. Draaiing en schaal mogen per groep iets verschillen. De PNG's zitten ook in de GLB's.

## Materialen

In textures staan herhaalbare sets van 768 × 768 pixels. Gebruik color als sRGB-basiskleur, normal als lineaire tangent-space normal map met OpenGL-groen en rough als lineaire ruwheid. assets.json bevat per set de breedte van één herhaling in meters. De losse huizen gebruiken die schaal al. De game gebruikt de volledige kaarten. De hout-, kalk- en daktexturen zijn ook bedoeld voor gebruik met een kleurtint.

## Voorbeelden bekijken

In de game open je Modellen en materialen bij Europa. Je kunt filteren, draaien, zoomen, het draadmodel bekijken en afzonderlijke bestanden downloaden. De losse collectie werkt ook zonder Garagefiets. Start in de uitgepakte hoofdmap met Python 3 het bestand Bekijk-collectie.bat of voer python -m http.server 8091 --bind 127.0.0.1 uit. Open vervolgens http://127.0.0.1:8091/packs/europa/ in je browser. Sluit de server met Ctrl+C.

De viewer gebruikt Three.js. De meegeleverde licentie staat bij de software in vendor/r187/LICENSE. De generatiescripts staan in het volledige gamepakket.
