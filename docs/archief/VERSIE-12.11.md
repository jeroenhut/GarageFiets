# Garagefiets 12.11

Gebouwd op 12.10. Dit zijn de verbeteringen naar aanleiding van je feedback op de Bad Iburg-route.
Je screenshots waren nog van 12.9.1, dus de ronde kaart uit 12.10 had je nog niet gezien.

## Werkt meteen, ook in werelden die je al gebouwd hebt
- **Rijlijn.** De fietser blijft op een vaste lijn rechts van het midden. Eerst sprong hij mee met de wegbreedte, die per 20 m kan verschillen (zijweg, kruising). Nu gebruikt hij de gemiddelde breedte over 80 m en stuurt hij rustig bij.
- **Bochten in de demo.** Ook in de demo remt de fietser voor scherpe bochten af tot een realistische bochtsnelheid. Hij trekt ook niet meer in één klap op tot volle snelheid. De instelling *Afremmen voor bochten* geldt hier ook.
- **Debugpaneel in de demo.** Bovenin staan het versienummer, de wereld en met welke versie die gebouwd is, de afstand, de GPS-positie, de helling en de wegbreedte. Ook de snelheid en de bochtlimiet staan erbij, plus WebGPU of WebGL, fps, kijkafstand, tegels en driehoeken. Met **H** verberg je het.
- **Minimap als Google Maps.**
  - De kaart is groter.
  - Plaatsnamen staan er groot op, straatnamen klein langs de weg.
  - Hoofdwegen zijn geel of oranje.
  - Dichtbij zie je 600 m.
  - Plaatsen tot 4 km rond de route worden één keer opgehaald en bewaard. Bestaande werelden krijgen de namen bij de eerste rit (op de pc met internet).
- **Zijwegen en kruisingsvlakken** zijn nu even licht als de hoofdweg. Eerst lagen er donkere wiggen bij elke aansluiting.
- **Scherpe bochten en afslagen.** Stoep, stoeprand, berm en strepen klappen in de binnenbocht niet meer dwars over de weg.
- **Blauwe ondergrond.** Water tekent alleen nog op vlak terrein, met een scherpe oever. 'Water' op een helling wordt gras.

## Na opnieuw bouwen van een wereld
- **Heen-en-weertjes in de route.** Komt de GPX binnen 40 m rijden terug op dezelfde plek, dan wordt dat stukje eruit gehaald. Dat geldt voor een omkeer of een klein rondje door een GPS-fout. Haarspeldbochten blijven staan. Het debugpaneel laat bij een nieuw gebouwde wereld zien met welke versie hij gebouwd is.
- **Huizen passen bij hun omgeving.** Zonder hoogte in OSM telt de bouw het aantal gebouwen binnen 100 m. In het buitengebied en in een dorp krijgen huizen hooguit 2 lagen, en kleine huizen 1 laag. In een kleine stad mogen het er 3 zijn, in een stad 4. Daken worden niet hoger dan ongeveer 1,1 keer de gevel en hooguit 7 m. Brede gebouwen kregen eerst een piramidedak.
- **Water ligt vlak.** Een plas of meer krijgt één waterpeil. Een losse 'water'-vlek op een helling wordt weide. Rivieren blijven het dal volgen.
- **Bos in de verte heeft reliëf.** Waar het satellietbeeld bos laat zien, ligt het verre landschap ongeveer 14 m hoger, als boomkruinen. Beboste heuvels krijgen zo een rand en een schaduwkant.

Bouw de Bad Iburg-wereld dus opnieuw om alles te zien.
