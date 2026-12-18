# Instructies voor AI-modellen

Dit bestand is voor AI-assistenten (Claude, ChatGPT, Copilot, Gemini en andere) die aan Garagefiets werken. Mensen mogen het ook lezen: het is een samenvatting van [CONTRIBUTING.md](CONTRIBUTING.md) met de valkuilen erbij.

## Eerst lezen

1. [docs/ARCHITECTUUR.md](docs/ARCHITECTUUR.md): opbouw en ontwerpkeuzes.
2. [docs/CODEKAART.md](docs/CODEKAART.md): waar alles staat.
3. [docs/ONTWIKKELPAD.md](docs/ONTWIKKELPAD.md): de richting, wat bewust niet meer gebeurt, en hoe je een ander pad voorstelt.
4. Bovenaan [CHANGELOG.md](CHANGELOG.md): wat er laatst is veranderd en wat nog niet getest is.

## Hoe je werkt

- **Antwoord de eigenaar in het Nederlands**, kort en duidelijk. Leg keuzes uit in gewone woorden: de eigenaar is geen professionele programmeur.
- **Begin met het zichtbare probleem.** Zoek uit welk onderdeel het veroorzaakt (bronkeuze, geometrie, materiaal, licht) voordat je grote delen vervangt.
- **Ben je het oneens met de koers of een eerdere keuze?** Zeg dat, en leg uit waarom: welk probleem, welk bewijs, welke alternatieven, wat het kost en hoe je het test ([ONTWIKKELPAD §5](docs/ONTWIKKELPAD.md#5-een-ander-pad-voorstellen)). Voer zo'n koerswijziging niet stilzwijgend door.
- **Houd het logboek bij.** Elke versie krijgt een blok bovenaan `CHANGELOG.md`, met *Gemaakt door* (welk model), wat er is veranderd, of opnieuw bouwen nodig is en wat wel en niet getest is. Verhoog `VERSION`.
- **Werk de documentatie mee bij**: `docs/CODEKAART.md` bij nieuwe of verplaatste bestanden, `docs/ARCHITECTUUR.md` bij een andere opbouw.
- **Wees eerlijk over testen.** Schrijf op wat je in een sandbox hebt getest (bijvoorbeeld Chromium met SwiftShader) en wat niet (Windows, echte trainer, echte videokaart).

## Valkuilen

- **Twee hoogtefuncties.** `h_at` in `app3d/world.py` en `heightAt` in `web3d/world3d.js` moeten dezelfde driehoeken gebruiken (diagonaal (r+1,c)–(r,c+1)). Wijkt er één af, dan zweeft het gras.
- **Twee shadingpaden.** Licht en materialen bestaan voor WebGPU (`gpu.js`, TSL) en WebGL 2 (`luci.js`, `world3d.js`). Pas beide aan, of leg uit waarom niet.
- **Twee fietsmodellen.** De echte rit rekent op de server (`app/physics.py`), de demo in de browser (`steadyV`, `cornerCap` in `app3d.js`).
- **Domaso is handwerk.** `app3d/profiel.repair_lario`, `web3d/lario.js` en `web3d/packs/lario/` gelden alleen voor die rit. Maak er geen algemene regel van.
- **Bestaande werelden.** Een wijziging in `world.py` ziet de gebruiker pas na *opnieuw bouwen*. Zeg dat erbij. De speler moet oudere `world.json`-bestanden blijven laden.
- **`larioStops.js`** wordt door `tests/check_lario2.py` als JSON gelezen. Laat het opmaakprogramma dat bestand met rust (staat in `.prettierignore`).
- **Windows-scripts** (`.bat`, `.ps1`) hebben CRLF-regeleinden. `install.ps1` heeft een BOM. Bewaar dat.
- **Bibliotheek op een NAS.** Bestanden kunnen even op slot zitten. Gebruik `config.write_json` en vang fouten bij het lezen van status op.
- **Geen persoonlijke gegevens.** Nooit tokens, `settings.json`, ritten of GPX-bestanden met Strava-metadata in de code of de tests zetten.
- **Sandbox-netwerk.** Tests mogen geen internet nodig hebben. Werkt een dienst in jouw omgeving niet, boots hem dan na zoals in `tests/test_pipeline.py`.

## Controleren voordat je oplevert

```
ruff check . && ruff format --check app app3d tests tools
python -m tests.run_all
```

Bij JavaScript-wijzigingen ook `node --check web3d/<bestand>.js`, en als je kunt een browsertest: de app openen, Veldzoom → Fietsen → Demo, en kijken of er geen fouten in de console staan.

Lever een zip zonder `data/`, `__pycache__/` en `.ruff_cache/`.
