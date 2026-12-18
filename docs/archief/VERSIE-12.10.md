# Garagefiets 12.10

Gebouwd op 12.9.1. Alles uit 12.9.1 blijft (Domaso, Europa, CUBE Attain, Floris/Fenna, natuur en licht).

## Eén programma
- Start met `start.bat` (of de oude snelkoppeling `start3d.bat`, die doet hetzelfde). Alles draait op poort 8001.
- Bovenin staan de tabbladen **Routes**, **Route maken**, **Ritten** en **Instellingen**.
- Bij **Instellingen** stel je je atleetgegevens in (FTP, gewicht, hartslag, zones), en ook fietsen, trainer, bibliotheekmap, Strava, intervals.icu, luchtfoto's en het bouwen van werelden.
- De Mapillary-videoversie is weg uit het scherm. De oude pagina op poort 8000 verwijst door naar de 3D-app.
- **Werelden op déze computer bouwen** zet je aan op de pc en uit op de laptop.

## Route maken
- Je kunt tekenen op de kaart, een rondje zoeken, een klim kiezen of een Strava-segment ophalen. Mapillary is daarvoor niet meer nodig.
- **GPX importeren** slaat de route meteen op. Daarna klik je op **3D-wereld bouwen**. De melding "Klik eerst minstens twee punten" komt niet meer.
- De naam van de route komt uit het GPX-bestand zelf.
- De kaartbibliotheek staat nu in de app zelf, dus internet is alleen nodig voor de kaarttegels en het berekenen van een route.

## Ronde minimap
- De minimap is rond en licht, zoals een navigatiekaart. Er staan wegen, gebouwen, bos en water op.
- De route is blauw. Wat je al gereden hebt, kleurt oranje. Een pijl geeft je positie aan.
- Toets **K** wisselt tussen dichtbij (rijrichting boven), de hele route (noorden boven) en uit.
- De kaart wordt gemaakt uit de gebouwde wereld zelf (`map2d.json`). Daardoor klopt hij met wat je in 3D ziet.
- Nieuwe werelden krijgen de kaart bij het bouwen. Oudere werelden krijgen hem bij de eerste rit.

## Gras en berm
- Gras en planten gebruiken dezelfde driehoeken als het terrein. Daardoor zweven ze niet meer op hellingen. Dit werkt ook in bestaande werelden, zonder opnieuw te bouwen.
- Een nieuw gebouwde berm loopt bij haarspeldbochten door tot de grens met het andere stuk weg. Er blijven daar geen gaten meer waardoor je het verlaagde raster ziet.
- Langs de eigen weg volgt de berm het echte talud. Hij wordt alleen bij een ander stuk weg begrensd.
- Bladeren en mos in de berm langs het bos werden van boven als zwarte vlekken getekend. Dat is opgelost.
- Om de bermverbeteringen te zien, bouw je een bestaande wereld opnieuw.

## Bekend
- `tests/test_own.py` faalde al in 12.9.1. De test hoort bij de verwijderde videoversie.
