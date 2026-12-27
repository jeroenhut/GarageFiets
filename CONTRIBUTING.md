# Bijdragen aan Garagefiets

Leuk dat je wilt helpen. Dit document beschrijft hoe je werkt aan de code, zodat het project begrijpelijk blijft voor de volgende persoon (of het volgende AI-model). Engelstalige bijdragen zijn ook welkom.

## Voordat je begint

1. Lees [docs/RONDLEIDING.md](docs/RONDLEIDING.md) (de code van begin tot eind), [docs/ARCHITECTUUR.md](docs/ARCHITECTUUR.md) (waarom het zo gebouwd is) en [docs/ONTWIKKELPAD.md](docs/ONTWIKKELPAD.md) (waar het naartoe gaat).
2. Voor een groter idee of een andere richting: open eerst een issue met een voorstel. **Leg uit waarom**, zoals beschreven in [ONTWIKKELPAD §5](docs/ONTWIKKELPAD.md#5-een-ander-pad-voorstellen).
3. Voor een kleine fout of verbetering kun je meteen een pull request maken.

## Ontwikkelomgeving

Windows is het hoofdplatform. Ontwikkelen kan ook op Linux of macOS (alleen Bluetooth en de .bat-scripts zijn Windows-specifiek).

```
python -m venv .venv
.venv/bin/pip install -r requirements.txt        # Windows: .venv\Scripts\pip
.venv/bin/python -m uvicorn app3d.server:app --port 8001
```

Open daarna http://127.0.0.1:8001. Zonder trainer kun je de simulator en de demo gebruiken.

Voor de werktuigen:

```
pip install ruff playwright && playwright install chromium   # Python-lint en browsertests
npm install -g prettier eslint                               # JavaScript-opmaak en lint (optioneel)
```

## Codestijl

- **Taal**: commentaar, documentatie en teksten in de app zijn in het Nederlands. Namen van functies en variabelen mogen Engels of Nederlands zijn. Volg de stijl van het bestand waarin je werkt.
- **Python**: `ruff format` en `ruff check` (instellingen in `pyproject.toml`, regelbreedte 120).
- **JavaScript**: prettier (`.prettierrc.json`, regelbreedte 120), gewone ES-modules, geen bouwstap. Nieuwe bibliotheken als kopie in `web3d/vendor/` met hun licentie.
- **Elke module begint met een korte uitleg** van wat hij doet en, als dat niet vanzelf spreekt, waarom.
- **Uitleg bij functies en klassen.** In Python als docstring, in JavaScript als `/** ... */` erboven, zodat een editor hem laat zien. Zeg in één tot drie zinnen wat eruit komt en waarom de functie bestaat, en noem wat je niet aan de naam ziet: eenheden, wat `None` betekent, wat gelijk moet blijven aan een andere plek. Herhaal niet wat de naam al zegt. Bij een functie vanaf 25 regels in `app/` en `app3d/` is het verplicht (`tests/test_uitleg.py`).
- **Klopt de uitleg niet meer?** Pas hem aan in dezelfde wijziging. Verkeerde uitleg is erger dan geen uitleg.
- **Commentaar legt het waarom uit**, niet het wat. Bijvoorbeeld `# op de NAS kan het bestand even op slot zitten` en niet `# probeer opnieuw`.
- **Liever eenvoudig.** Geen abstractie voor één gebruik. Haal code weg die niet meer gebruikt wordt, ook al was het veel werk.
- **Getallen met een betekenis** krijgen een naam of een commentaar met eenheid: `STEP = 20  # m tussen wegprofielpunten`.
- **Eenheden**: meters, seconden, watt, kilogram, graden voor kijkrichting. Coördinaten: X oost, Y omhoog, Z zuid.

## Belangrijke regels

1. **Training gaat voor beeld.** Raak je de route, het hoogteprofiel, de fysica of de opname, test dan ook een rit met de simulator (`tests/test_server.py`) en een FIT-bestand.
2. **Hoogte op het terrein** moet in `app3d/world.py` (`h_at`) en `web3d/world3d.js` (`heightAt`) precies dezelfde driehoeken gebruiken.
3. **Algemene regels gaan voor handwerk.** Test een verbetering ook op een zelfgebouwde wereld.
4. **Bestaande werelden blijven werken.** Nieuwe velden in `world.json` zijn optioneel. De speler moet oudere werelden kunnen laden.
5. **Geen persoonlijke gegevens** in de repository: geen tokens, geen `settings.json`, geen ritten, geen eigen GPX met Strava-gegevens of je thuisadres.
6. **Licenties**: voeg alleen onderdelen toe die vrij te verspreiden zijn, en zet ze in [THIRD_PARTY.md](THIRD_PARTY.md).

## Tests

```
python -m tests.run_all          # alles, zonder internet (een paar minuten)
python -m tests.run_all --snel   # zonder de trage bouw- en browsertests
python -m tests.test_core        # één onderdeel
```

- Elke fout die je oplost, krijgt bij voorkeur een test die zonder de oplossing faalt.
- Tests gebruiken geen internet. Externe diensten worden nagebootst (zie `tests/test_pipeline.py`).
- `tests/check_pose.py` heeft Playwright met Chromium nodig.
- **Visuele wijzigingen**: maak schermafbeeldingen vóór en na op vaste punten (demo, Page Down per 250 m) en zet ze in de pull request. Is een beeld bruikbaar als voorbeeld, voeg het dan toe aan [docs/BEELDEN.md](docs/BEELDEN.md); daar staan ook de afspraken.

## Pull requests

- Eén onderwerp per pull request.
- Beschrijf **wat** je hebt veranderd, **waarom**, en **hoe je het hebt getest**.
- Moet een wereld opnieuw gebouwd worden om de wijziging te zien? Zeg dat erbij.
- Werk [CHANGELOG.md](CHANGELOG.md) bij (bovenaan, onder een nieuwe of de lopende versie).
- Pas [docs/CODEKAART.md](docs/CODEKAART.md) aan als je bestanden toevoegt, verplaatst of verwijdert.

## Versienummers

`VERSION` bevat het versienummer, bijvoorbeeld `12.12`. Het eerste getal verandert bij grote omslagen (zoals video naar 3D), het tweede bij elke uitgave. Een derde getal (`12.9.1`) is voor een kleine correctie.

## Grote bestanden

De meegeleverde werelden en modellen zijn samen ongeveer 590 MB. Het grootste bestand is ongeveer 32 MB, dus onder de GitHub-grens van 100 MB, maar de repository wordt er traag van. Advies voor de publicatie:

- Zet de code en de kleine pakketten in Git.
- Zet de gebouwde werelden (`europa/*/world/tiles`) en grote modelbestanden in **Git LFS** (`git lfs track "*.glb" "*.hdr"`), of lever ze als zip bij een **GitHub Release**.
- De ongecomprimeerde tegels (`*.glb` naast `*.meshopt.glb`) zijn alleen nodig voor de editors en voor opnieuw exporteren. Ze kunnen in een aparte download.

## Gedrag

Wees vriendelijk en ga ervan uit dat de ander het goed bedoelt. Kritiek gaat over de code, niet over de persoon.
