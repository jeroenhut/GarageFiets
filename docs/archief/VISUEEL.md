# Garagefiets 12.9.1 · Landschap, weer en reflecties

## Starten op Windows

1. Sluit de vorige Garagefiets-server en pak het volledige pakket uit in een nieuwe map. Bewaar je oude installatie. De programma's gebruiken je bestaande bibliotheek en instellingen onder `%LOCALAPPDATA%\Garagefiets\data`.
2. Open `garagefiets`. Voer bij een eerste installatie `install.bat` uit. Start daarna `start3d.bat`. Voor installatie en eventuele ontbrekende pakketten is internet nodig. Herlaad met Ctrl+F5 als Edge oude bestanden toont.
3. Laat **Grafische weergave** op **WebGPU · automatisch** staan. Bij problemen kun je **WebGL 2** kiezen. Kies seizoen en weer bovenaan de routelijst.
4. Probeer **Veldzoom → Fietsen → Demo**. Bekijk het graan bij 590 m en de bosrand bij 1.020 m. Kies daarna **Domaso–Livo** en kijk in de eerste 450 meter naar het water links. Wissel daar tussen middag en avond.

| Toets | Tijdens de rit |
| --- | --- |
| B | Lichtbewolkt, helder, bewolkt of nevel. De browser onthoudt de keuze. |
| T | Middag, ochtend, avond of actuele zonnestand. |
| Page Down / Page Up | In de demo 250 m vooruit of terug, tot aan de finish of start. |
| P | In Domaso de hogere fotokwaliteit aan of uit. |
| N / V | In de Domaso-demo naar het volgende of vorige fotopunt. |
| H | Informatie op het scherm verbergen of terughalen. |

## Wat er is veranderd

- De boomkeuze gebruikt de hoogte van het startpunt plus het plaatselijke hoogteverschil. Vanaf 1.100 m krijgt bergvegetatie voorrang op een zuidelijke regio. Een expliciete boomsoort uit de kaart blijft leidend. De wereldbouwer laat onbekende soorten voortaan open voor die keuze. Als een oude eigen GPX-wereld al een onjuiste soort bevat, maak dan een reservekopie en bouw alleen die wereld opnieuw. De meegeleverde ritten kun je direct gebruiken.
- Asfalt, bodem en rots gebruiken elk drie kaarten voor oppervlaktedetail, ruwheid en hoogte. De hoogte beïnvloedt het beeld. Rijlijn, helling en trainerweerstand blijven gelijk. Eigen fototexturen kunnen de standaardmaterialen vervangen.
- Dicht bij de fiets verschijnen gras, bloemen, graanhalmen met bewegende aren en op bosgrond mos, blad en takjes. De verdeling volgt het terrein, het seizoen en de aanwezige percelen. De game maakt de details tijdens de rit en hergebruikt de geometrie. Ze zitten dus niet als losse modellen in de oude GLB-tegels.
- Het Comomeer gebruikt een tweede camera die de omgeving gespiegeld tekent. De golven vervormen dat beeld. De spiegeling heeft een beperkte resolutie en wordt minder vaak vernieuwd dan het hoofdbeeld. Hoger op de klim vervaagt het effect. Bij softwarematige weergave buiten de fotostand kan alleen de lucht zichtbaar zijn.
- Twee bewegende wolkenlagen, zonlicht en nevel volgen het gekozen weertype. De vier weertypen zijn visuele instellingen. Ze gebruiken geen live weergegevens en wijzigen de fietsfysica niet.
- De schaduwkaart beweegt in vaste stappen om trillen te beperken. WebGPU gebruikt de diepte van het beeld voor extra schaduw waar oppervlakken elkaar raken. Dit effect neemt af tot 48 m. De automatische kwaliteitsregeling kan het uitschakelen. De WebGPU-fotostand schakelt het in. Op tragere apparaten kunnen fotokwaliteit en reflecties de beeldsnelheid verlagen.

## Controles bij deze uitgave

De controles voor natuur, databronnen, Europa, Lario, CUBE en zithouding slaagden, evenals de tests voor regio, hoogte, zonnestand en de twee verzamelde Python-tests. In de Veldzoom-demo gaven Page Down en Page Up exact +250 en −250 m. Vier keer B doorliep alle weertypen.

De zes nieuwe WebGL 2-opnamen komen overeen met de kijkpunten uit 12.9. Zes aanvullende WebGPU-opnamen tonen de vier weertypen. De beelden zijn in Chromium met SwiftShader op vaste posities gemaakt. De reflectiecamera is in Domaso aangeroepen en de WebGPU-opnamen zijn met contactschaduw gerenderd. Dit is geen snelheidsmeting. Windows, een fysieke videokaart en de trainer zijn hier niet getest.

Zie [NATUUR.md](NATUUR.md) voor de voorgeschiedenis van 12.9, [START-EUROPA.md](START-EUROPA.md) voor eigen routes en [FIETS.md](FIETS.md) voor de twee renners en de CUBE Attain.
