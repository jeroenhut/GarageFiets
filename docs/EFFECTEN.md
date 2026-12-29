# De twaalf effecten van het nieuwe beeld

Op verzoek van de eigenaar (25 dec 2026) is het beeld nagelopen met de skill `realistic-game-graphics`: twaalf effecten met een naam, steeds beoordeeld met dezelfde foto. De meegeleverde code van die skill werkt alleen met WebGL. Garagefiets tekent op de pc met WebGPU, dus alles hieronder is eigen code.

| | Effect | In Garagefiets | Waar |
|---|---|---|---|
| 1 | Ruis tegen egale kleuren | Was er al: weg, muur, dak, grond | `surface()` in `web3d/gpu.js` |
| 2 | Reliëf (normal map) | Was er al: weg, muur, dak, stoep, renner | `pbr()` in `web3d/world3d.js` |
| 3 | Wisselende glans | Was er al voor de weg. **15.8:** de hemel spiegelt in autolak | `lak()` in `web3d/gpu.js` |
| 4 | Donkere hoeken | **15.8:** was bijna onzichtbaar, nu sterker en ruimer | `gtao` in `web3d/beeld.js` |
| 5 | Zachte schaduw van een lage zon | Was er al: vier vakken tot 420 m, op een laptop twee tot 150 m (15.19) | `longShadows()` in `web3d/beeld.js` |
| 6 | Licht door blad | Was er al: bomen, struiken, gras | `leaves()`, `grassBlades()` in `web3d/gpu.js` |
| 7 | Spiegelend water | **15.8:** oever, bomen en huizen in elke vijver of kanaal binnen 170 m | `pond()` in `web3d/gpu.js`, `web3d/reflection.js` |
| 8 | Lichtnet op de bodem | Weggelaten: het water is hier troebel en heeft geen bodem in beeld | |
| 9 | Zonrand om de renner | **15.8:** alleen bij tegenlicht, en niet in de schaduw | `zonrand()` in `web3d/effecten.js` |
| 10 | Nevel met zonnestralen | **15.8:** de lucht zelf ligt nu in de schaduw van bomen en huizen | `bundels()` in `web3d/effecten.js` |
| 11 | Gloed van lampen | Gloed was er al. **15.8:** lantaarns branden als het schemert | `lamp()` in `web3d/gpu.js`, `gloei` in `web3d/bouwdoos/plaatsen.js` |
| 12 | ACES | Was er al, na de gloed | `renderOutput` in `web3d/beeld.js` |

## Bijstellen

- Elk effect heeft een schuif van 0 tot 1 in `fx` (`web3d/effecten.js`). Vergelijken in de console van de browser: `W = await import('/static3d/world3d.js'); W.effecten().bundels.value = 0`.
- `W.effecten().toon.value = 1` laat alleen de hoekschaduw zien, `2` alleen de lichtbundels, `0` is gewoon beeld.
- Zie je een effect niet, zet het dan sterker. Valt het als eerste op, dan is het te sterk.
- **Uitzetten:** Instellingen, Beeld, *Extra effecten* op *Uit*. Dan worden de lichtbundels en de spiegel ook niet berekend.

## Wat kost het?

De lichtbundels nemen per beeldpunt elf metingen in de schaduwkaarten, op halve resolutie. Hangt er water binnen 170 m, dan tekent de app de wereld hooguit twaalf keer per seconde nog een keer, klein (960 bij 540) en zonder gras, auto's en mensen. De rest kost bijna niets. Hoeveel beelden per seconde dat scheelt op een echte videokaart is nog **niet gemeten**. Laptops met het klassieke beeld merken er niets van.
