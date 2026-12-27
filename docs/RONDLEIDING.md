# Rondleiding door de code

Voor wie de code voor het eerst opent, mens of AI. Je volgt hier drie dingen van begin tot eind: een wereld bouwen, een rit rijden en een training die een ronde wordt. Daarna ken je de belangrijkste bestanden en weet je waarom ze er zijn.

| Je zoekt | Kijk in |
|---|---|
| Wat doet dit bestand? | [CODEKAART.md](CODEKAART.md) |
| Waarom is het zo gebouwd? | [ARCHITECTUUR.md](ARCHITECTUUR.md) |
| Waar moet ik zijn om iets te veranderen? | De zoektabel in [AGENTS.md](../AGENTS.md) |
| Wat doet deze functie? | De uitleg direct bij de functie zelf |
| Hoe ziet het eruit? | [BEELDEN.md](BEELDEN.md) |

## In één plaatje

```mermaid
flowchart LR
  GPX[Route of trainingsgebied] --> Bouwer
  Kaart[Open kaartgegevens] --> Bouwer
  Bouwer["Bouwer (Python, app3d/)"] --> Wereld[(Wereld in bestanden)]
  Wereld --> Browser["Speler (JavaScript, web3d/)"]
  Trainer[Fietstrainer] <--> Server["Rit (Python, app/)"]
  Server <--> Browser
  Server --> FIT[FIT-bestand]
```

Drie mappen, drie taken:

- **`app/`** weet alles van fietsen: route, natuurkunde, trainer, training, opname. Weet niets van beeld.
- **`app3d/`** bouwt werelden en is het programma dat je start. Dit mag lang duren.
- **`web3d/`** laat de wereld zien. Moet elk beeld binnen een paar milliseconden klaar zijn.

De belangrijkste regel volgt daaruit: **wat veel rekenwerk kost, hoort bij het bouwen en niet bij het rijden.**

## 1. Een wereld bouwen

1. Je klikt op *Bouwen*. `build` in `app3d/server.py` zet alleen een bestandje `status.json` neer: deze wereld wacht. Het bouwen gebeurt niet daar, want dan zou het scherm vastlopen. En zo kan een andere computer het werk oppakken.
2. `app3d/builder.py` kijkt elke tien seconden of er iets wacht en start een eigen programma (`app3d/bouwproces.py`). Loopt een bouw vast, dan blijft de server gewoon werken.
3. `build` in `app3d/pipeline.py` doet de stappen op volgorde: kaart ophalen, hoogte, landgebruik, wereld, verre bergen, minimap.
4. `build_world` in `app3d/world.py` is het hart: terrein, weg, huizen, water, bomen, voorwerpen. Hij roept voor elk onderdeel een eigen bestand aan, zoals `zijwegen.py`, `gevels.py` of `velden.py`.
5. De wereld wordt in **tegels** van 500 bij 500 meter geschreven. De browser laadt alleen de tegels om je heen, dus een lange route kost niet meer geheugen dan een korte.
6. Pas als alles klaar is, wisselt de nieuwe wereld de oude om. Een afgebroken bouw maakt dus nooit een werkende wereld stuk.

**Waarom steeds dezelfde keuzes?** Kleuren, deuren en bomen worden willekeurig gekozen, maar met een vast begingetal uit het kaartnummer (`key` in `app3d/europa.py`). Zo ziet je straat er na opnieuw bouwen hetzelfde uit.

## 2. Een rit rijden

1. De browser opent een verbinding met `ride` in `app/server.py`. De rit loopt daar, niet in de browser. Vernieuw je de pagina, dan rijdt je rit door.
2. Tien keer per seconde leest de server het vermogen van de trainer (`app/trainer.py`), rekent de snelheid uit (`app/physics.py`) en stuurt de helling terug naar de trainer.
3. Elke seconde bewaart `Recorder` in `app/opname.py` een punt op de schijf van deze computer. Valt de stroom of de NAS weg, dan ben je hooguit een seconde kwijt.
4. De browser krijgt de stand binnen in `onState` (`web3d/app3d.js`): plek, snelheid, vermogen, training.
5. `eenBeeld` in `web3d/world3d.js` maakt daar vloeiende beelden van. Tien berichten per seconde is te weinig voor een vloeiend beeld, dus de browser schat waar je ertussenin bent.
6. Aan het eind schrijft `app/fitfile.py` het FIT-bestand, en gaat de rit eventueel naar Strava of intervals.icu.

**Twee dingen moeten gelijk blijven.** De hoogte van de grond wordt in Python (`h_at` in `world.py`) en in JavaScript (`heightAt` in `world3d.js`) uitgerekend. Verander je er één, dan zweeft het gras. En de demo heeft een kleine kopie van de natuurkunde (`steadyV`, `cornerCap` in `app3d.js`).

## 3. Een training wordt een ronde

Je kiest bijvoorbeeld *Duurtraining 1,5 uur*. Dan gebeurt dit:

1. **Eén keer per gebied:** `in_kaart` in `app3d/gebied.py` haalt alle wegen op, meet de hoogte en zoekt klimmen. Een heel gebied is te groot om te bouwen, dus `kies_net` kiest ongeveer 100 kilometer weg.
    - `app3d/toerlus.py` legt eerst een gesloten ronde met wegen er dwars doorheen. Zo zitten er rondes van verschillende lengte in.
    - Daarna komen de beste klimmen erbij. Hangt een stuk met één weg aan de rest, dan zoekt `zonder_schakels` een tweede weg.
2. **Per training:** `blokken` in `app/training.py` verdeelt de training in blokken, zoals inrijden, interval en rust. `ontwerp` zoekt ritten.
    - Met intervallen: elk interval op een klim die ongeveer zo lang duurt, met wegen ertussen die precies de rust vullen.
    - Zonder intervallen: `app/lussen.py` zoekt rondes. Wegen verdelen het land in **vakken**; de rand van een paar vakken naast elkaar is altijd een ronde waarop je nergens twee keer komt.
3. **Kiezen:** elke rit krijgt strafpunten voor een verkeerde duur, dubbele weg, keren en te veel klimmen. De drie beste die echt verschillen, krijg je te zien.
4. **Tijdens de rit:** `Plan` koppelt het blok aan de weg in plaats van aan de klok. `app/bijsturen.py` kiest een kortere of langere weg als je te laat of te vroeg bij de klim komt.

## Woorden die je vaak tegenkomt

De code is grotendeels in het Nederlands. Dit zijn de woorden met een vaste betekenis:

| Woord | Betekenis |
|---|---|
| **rand** | Een stuk weg tussen twee kruispunten in een wegennet |
| **boog** | Een rand in één richting. `boog // 2` is de rand, `boog ^ 1` dezelfde weg terug |
| **net** | Het gekozen wegennet van een trainingsgebied (`net.json`) |
| **vak** | Een stuk land met wegen eromheen (`lussen.py`), of een stukje van een gevel (`gevels.py`) |
| **blok** | Een deel van een training: inrijden, interval, rust, uitrijden |
| **gebied, rit, ronde** | Een wereld om in te trainen; een route daardoorheen; een bekende route over klimmen |
| **tegel** | Een stuk wereld van 500 bij 500 meter |
| **pui** | Winkelgevel op de begane grond |
| **berm, stoep, kom** | Strook naast de weg; trottoir; bebouwde kom |
| **zaad** | Begingetal voor willekeurige keuzes. Hetzelfde zaad geeft hetzelfde resultaat |
| **peil** | Hoogte van het wateroppervlak |
| **klad** | De ruwe opname van een rit die nog loopt |
| **nieuw beeld, klassiek beeld** | WebGPU voor een losse videokaart; de lichtere weergave voor een laptop |

Afkortingen uit de fietswereld: **FTP** (vermogen dat je een uur volhoudt), **ERG** (de trainer houdt je op een vast vermogen), **SIM** (de trainer volgt de helling), **CdA** en **Crr** (luchtweerstand en rolweerstand).

## Eenheden

Meters, seconden, watt en kilogram. Helling als fractie in Python (0,05) en als procent op het scherm (5%). Assen: X naar het oosten, Y omhoog, Z naar het zuiden.

## Je eerste verandering

Klein beginnen? Drie plekken waar één regel al resultaat geeft:

- **Een training toevoegen:** een regel in `LIJST` in `app/standaard.py`.
- **Een trainingsgebied toevoegen:** een regel in `app3d/gebieden.json`.
- **Een gebouwontwerp toevoegen:** een regel in de tabellen van `app3d/bouwboek.py`.

Draai daarna `python -m tests.run_all --snel` en lees [CONTRIBUTING.md](../CONTRIBUTING.md) voor de afspraken.
