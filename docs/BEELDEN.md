# Beelden

Zo ziet Garagefiets eruit, ter inspiratie en als houvast bij het bouwen. Bij elk beeld staat welke code maakt wat je ziet. De ritten zijn opgenomen met versie 15.13 en 15.15 op een pc met een RTX 5060, in het nieuwe beeld (WebGPU). De foto's komen uit de *Controleronde* ([handleiding](HANDLEIDING.md)).

## Onderweg

### Oever van het Comomeer, laat in de middag
![Weg langs het Comomeer met een bloeiende boom](beelden/comomeer-oever.jpg)

| Je ziet | Gemaakt door |
|---|---|
| Warm licht en roze lucht | `setSun` in `web3d/world3d.js`, `sky` in `web3d/gpu.js`, kleurpalet in `web3d/beeld.js` |
| Bloeiende boom en blad | `web3d/bomen.js`: geen model, elke boom wordt in de browser opgebouwd |
| Bergen aan de overkant | `app3d/far.py` (vorm) en `web3d/verteland.js` (bomen en huizen erop) |
| Vangrail | `app3d/reling.py` |

### Klim boven het Comomeer
![Klim in het avondlicht boven het Comomeer](beelden/comomeer-avond.jpg)

Lichtvlekken op het asfalt komen van `sunFlecks` in `web3d/gpu.js`. De bocht in de weg is vloeiend gemaakt door `app3d/vloeiend.py`, want op de kaart is hij hoekig.

### Graanveld bij Bad Iburg
![Rijpe tarwe langs een landweg bij Bad Iburg](beelden/bad-iburg-graan.jpg)

| Je ziet | Gemaakt door |
|---|---|
| Welk gewas op welk perceel | `Parcels` in `app3d/velden.py` |
| Hoog gras en bloemen in de berm | `web3d/gras.js` en `web3d/berm.js` |
| Bosrand en boerderijen in de verte | `app3d/verteland.py` en `web3d/verteland.js` |

### Lupines langs de weg
![Weg langs graan en lupines, met bos op de heuvel](beelden/bad-iburg-lupines.jpg)

Het vak nieuw asfalt met een teernaad en de scheuren in de weg komen van `surface` in `web3d/gpu.js` (instelling `wegOud`: hoe versleten is de weg).

### Finish op de VAM-berg
![Juichend publiek bij de finish op de VAM-berg](beelden/vam-berg-finish.jpg)

Publiek, hekken en spandoeken: `publiek` in `web3d/sfeer.js`. Ze staan op de zwaarste klimmen en bij de finish.

### Publiek op de Camerig, in de winter
![Kale bomen en publiek op de klim naar de Camerig](beelden/camerig-publiek.jpg)

Het jaargetijde kies je zelf. Bomen verliezen hun blad (`bomen.js`), de renner krijgt lange kleding (`renner.js`). De rode fietsstroken staan zo op de kaart (`app3d/functies.py`).

### Dorp in Zuid-Limburg
![Bakstenen huizen met voortuinen in Zuid-Limburg](beelden/zuid-limburg-dorp.jpg)

| Je ziet | Gemaakt door |
|---|---|
| Vorm en hoogte van de huizen | Echte metingen uit 3DBAG: `app3d/gebouwdata.py` en `app3d/dakvorm.py` |
| Baksteen, ramen, deuren, balkons | Bedacht, passend bij streek en bouwjaar: `app3d/bouwboek.py` en `app3d/gevels.py` |
| Voortuinen met muurtje of hek | `app3d/tuinen.py` |

## De schermen

### Beginscherm
![Beginscherm met de keuze tussen vrij fietsen en training](beelden/scherm-begin.jpg)

`web3d/menu.js` en `web3d/style3d.css`. De kleuren en regels staan in [STIJL.md](STIJL.md).

### Een rit bij je training
![Voorstel voor een ronde van 91 minuten door het Teutoburgerwoud](beelden/scherm-training.jpg)

Je kiest een training, de app stelt drie ritten voor. Scherm: `web3d/trainen.js` en `web3d/ritkaart.js`. De ritten: `ontwerp` in `app/training.py`.

### Waarom rondes lastig waren
![Vergelijking van ritten in versie 15.15 en 15.16](beelden/rondes-voor-en-na.png)

Boven gaat een groot deel van de rit heen en weer, onder zijn het echte rondes. Wat er veranderde staat in [RONDLEIDING.md](RONDLEIDING.md#3-een-training-wordt-een-ronde).

## Zelf een beeld toevoegen

- Alleen beelden uit Garagefiets zelf. Geen schermafbeeldingen van andere apps, ook niet als voorbeeld.
- Geen persoonlijke gegevens in beeld: geen hartslag, naam, eigen ritten of de straat waar je woont.
- JPG van 1280 bij 720, liefst onder 350 kB, met een naam die zegt wat erop staat. Zet er een beschrijving bij voor wie het beeld niet kan zien.

De werelden zijn gemaakt met kaartgegevens van © OpenStreetMap-bijdragers (ODbL) en andere open bronnen, zie [THIRD_PARTY.md](../THIRD_PARTY.md).
