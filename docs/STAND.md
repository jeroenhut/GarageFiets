# Waar zijn we gebleven?

Korte overdracht tussen sessies en AI-modellen. **Overschrijf** dit bestand bij elke wissel of onafgemaakte taak (geen logboek: dat is `CHANGELOG.md`, en de commits). Houd het onder de 15 regels.

**Bijgewerkt:** 19 dec 2026 · door Claude · code 12.12.1 (controleronde erbij) · Domaso-wereld gebouwd vóór 12.10

**Huidige taak:** bergproef Domaso op 6,505 km (46.15942, 9.28536): steile wand links met uitgerekte strepen. Wordt versie 12.13.

**Al bekend:**
- `domaso/world/world.json` heeft `far: true`, `far_ortho: false`, en `far.glb` bevat geen afbeeldingen. Er wordt dus géén luchtbeeld op de bergen geladen; de kleur komt uit `mountains()` in `web3d/gpu.js` (WebGPU) of het WebGL-pad in `world3d.js`.
- Verre terrein: ±9 km, raster ≥ 60 m (`app3d/far.py`). Ortho-bronnen in `app3d/ortho.py` (Italië valt nu op Sentinel-2 cloudless: CC BY-NC-SA).

**Wacht op:** controleronde-zip van Domaso met eigen plekken `5,651; 6,505; 7,339; 0,120; 0,287; 2,218`.

**Volgende vraag:** komen de strepen van de kleurtoewijzing op steile vlakken (projectie van bovenaf) of van het grove reliëf? Proef: A = huidig, B = zelfde reliëf met uitgelijnd zomerbeeld, zelfde camera en nevel.

**Daarna (voorlopig):** 12.14 water Comomeer · 12.15 dak op 2,218 km. Referentiepunten: zie het overzicht van de eigenaar (5,651 / 6,505 / 7,339 / 0,120 / 0,287 / 2,218 km).

**Open beslissing:** licentie. REZVIVO-renner mag eruit volgens de eigenaar, maar Floris en Fenna zijn erop gebouwd. Tot de repo openbaar wordt: laten zoals het is.
