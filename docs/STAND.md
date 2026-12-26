# Waar zijn we gebleven?

Korte overdracht. **Overschrijf** dit bestand bij elke wissel of onafgemaakte taak. Houd het onder de 15 regels.

**Bijgewerkt:** 26 dec 2026 · door Claude · code 15.12

**Klaar:** 15.12: een rit wordt elke seconde op de computer zelf bewaard en gaat verder na een onderbreking (`app/opname.py`, `Sessie` in `app/server.py`); nog niet met de KICKR en een wegvallende NAS getest. 15.11: bouwen over meer processen; of het op de pc van de eigenaar echt sneller is blijkt uit de tijden per stap in zijn logboek (Zuid-Limburg was 29 min). 15.10: laptopstand, tempo 30 of 60, snellere wegindex ([SNELHEID.md](SNELHEID.md)); grenzen nog niet op een echte laptop gemeten. KICKR CORE koppelt (26 dec). Desktop in Bad Iburg: mediaan 131 beelden/s, laagste 87. 15.9: gevuld land tot 4 km, ramen met kamers en spiegeling, slankere kozijnen, natuurlijker bomen, sokkels op hellingen; vraagt opnieuw bouwen en is nog niet met echte gegevens gezien. 15.8.2: logboek (zip via Instellingen) en voortgang van bouwen en laden. 15.8: spiegelend water, lichtbundels, zonrand, lantaarns en betere hoekschaduw ([EFFECTEN.md](EFFECTEN.md)); beelden per seconde op de pc nog meten. 15.7: streekgegevens voor berm, bouwjaar, dak, muur, rijen, lantaarns en borden ([STREKEN.md](STREKEN.md)). 15.6: de bouwdoos van Codex overgezet (gebouwen, borden, hekken, voorwerpen; [BOUWDOOS.md](BOUWDOOS.md)) en losse handen van de renner gerepareerd. 15.5: nieuwe renner, auto's en verkeersregels, rondes over bekende klimmen, route die zich aanpast tijdens een training, bijzondere gebouwen, bruggen, opmerkingen met toets O ([CHANGELOG](../CHANGELOG.md)).
**Wacht op:** een logboek van een bouw met 15.12: de regel *Vertrekken na 5 km zou kunnen na ongeveer ... s* beslist over [het voorstel](VOORSTEL-VERTREKKEN-TIJDENS-BOUWEN.md). Ook een logboek van een gewone rit op de desktop en op de laptop; daarna pas kiezen uit *Later* in [SNELHEID.md](SNELHEID.md). De eigenaar bouwt een ronde in Vlaanderen of de Ardennen (nog nooit met echte kaartgegevens gedaan), bouwt een gebied opnieuw (ook nodig voor 15.7) en rijdt een training met de KICKR. Daarna een Controleronde.
**Voorstel hierna:** wandelaars net zo mooi als de renner (zelfde gereedschap, `tools/mensen`), daarna de open punten in [STIJL.md](STIJL.md) hoofdstuk 3.

**Bekend, nog open:**
- Domaso, Controleronde 25 dec: haak in de kantlijn bij een kruising (punt 18) en de kade in de verte klopt niet (punt 44).
- Buiten Nederland is de hoogte grof (± 30 m); korte Vlaamse hellingen zijn daardoor minder steil dan in het echt.
- Plekken van enkele klimmen in `app3d/rondes.json` zijn geschat (`"zeker": false`); de app zoekt ze op wegnaam. Niet gevonden staat in `meta.json`, veld `ronde`.
- De code voor Domaso (`lario.js`, `W.lario`) is ongebruikt en kan nog weg. In WebGL 2 laadt de hoekschaduw niet (`vendor/N8AO.js` vraagt iets wat three.js r187 niet meer heeft); het beeld werkt gewoon zonder.
