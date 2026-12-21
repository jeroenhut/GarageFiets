# Waar zijn we gebleven?

Korte overdracht tussen sessies en AI-modellen. **Overschrijf** dit bestand bij elke wissel of onafgemaakte taak (geen logboek: dat is `CHANGELOG.md`, en de commits). Houd het onder de 15 regels.

**Bijgewerkt:** 20 dec 2026 · door Claude · code 12.13.2

**Huidige taak:** bergen (12.13). Stap 1 klaar: zwarte schaduwkanten door dubbele schaduw (luchtbeeld + belichting) → speler licht luchtbeeld deels op, bouwer haalt schaduwen op (`far.tone_shadows`, `tools/far_tone.py`).

**Wacht op:** twee controlerondes (12.13.1, met peiling): domaso-livo-2 (schaduwcorrectie gaat nu vanzelf bij openen), eigen plekken `10,3; 6,505`; Bad Iburg met eigen plekken `7,144; 10,45; 21,85`. Kijk bij Bad Iburg eerst naar `peiling` in `logboek.json`: welk onderdeel ligt op de weg?

**Bekend, nog open:**
- Luchtbeeld bevat rechthoekige vlakken in herfst-/zomerkleur (bron-mosaïek), zichtbaar in far_0_0 en far_0_2.
- Bad Iburg 7,144 km (punt 12): route gaat heen en terug over hetzelfde smalle pad (3,5 m) naar de top, asfalt alleen in stukken, fietser op gras. Ook 10,45 en 21,85 km (2,5 m). Zoeken in weglint/terrein bij smalle wegen in `app3d/world.py`.
- Prestaties pc: 165–170 fps, geen consolefouten.

**Open beslissing:** licentie (REZVIVO-renner). Tot de repo openbaar wordt: laten zoals het is.
