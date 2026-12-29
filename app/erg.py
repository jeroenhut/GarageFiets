"""Wanneer mag de trainer een doelvermogen vasthouden? (15.20.1)

Bij ERG regelt de trainer de weerstand zo dat je het doelvermogen haalt. Trap je langzamer, dan wordt het zwaarder, en dan ga je
nog langzamer: op 280 watt krijg je de pedalen op het laatst niet meer rond. Daarom laat de app los zodra je stilvalt, en
bouwt hij het vermogen pas weer op als je draait. Geldt voor vast vermogen en voor trainingen. ChatGPT vond dat dit ontbrak.
"""

from __future__ import annotations

LAAG, WEER = 45, 55  # rpm: hieronder loslaten, vanaf hier (weer) opbouwen
LAAG_W, WEER_W = 25, 40  # hetzelfde in watt, voor een trainer die geen cadans doorgeeft
GEDULD, DRAAIT = 1.5, 1.5  # s dat het zo moet zijn; een korte dip telt niet
OPBOUW = 6.0  # s van wat je dan trapt naar het doel
BEGIN = 50  # W, laagste begin van de opbouw
OUD = 3.0  # s zonder bericht van de trainer


class Wacht:
    """Houdt bij of je trapt. `tik` geeft het vermogen dat de trainer nu mag vasthouden, of None: loslaten."""

    def __init__(self):
        self.los = False
        self.telt = 0.0  # hoe lang het al te langzaam gaat, of al weer goed
        self.cadans = False  # heeft deze trainer ooit een cadans doorgegeven?
        self.van: float | None = None  # begin van de opbouw, None = vol doel
        self.op = 0.0
        self.actief = False

    def tik(self, doel: float | None, cadans: float | None, watt: float, leeftijd: float, dt: float) -> float | None:
        """Elke ronde van de ritlus. `cadans` is None als er geen verse meting van is; dan zegt het vermogen of je trapt.
        `leeftijd`: seconden sinds het laatste bericht van de trainer."""
        self.cadans = self.cadans or bool(cadans)
        if doel is None:  # geen ERG: de volgende keer opnieuw kijken
            self.actief = self.los = False
            self.van, self.telt = None, 0.0
            return None
        meet, laag, weer = (cadans, LAAG, WEER) if self.cadans and cadans is not None else (watt, LAAG_W, WEER_W)
        if not self.actief:  # begin of hervatten: stil = los, en wie doortrapt bouwt op vanaf wat hij nu trapt
            self.actief, self.los, self.telt = True, meet < weer, 0.0
            self.van, self.op = min(doel, max(BEGIN, watt)), 0.0
        if leeftijd > OUD:  # niets meer gehoord: we weten niet of je trapt
            self.los, self.telt = True, 0.0
        elif self.los:
            self.telt = self.telt + dt if meet >= weer else 0.0
            if self.telt >= DRAAIT:
                self.los, self.telt = False, 0.0
                self.van, self.op = min(doel, max(BEGIN, watt)), 0.0
        else:
            self.telt = self.telt + dt if meet < laag else 0.0
            self.los = self.telt >= GEDULD
            if self.los:
                self.telt = 0.0
        if self.los:
            self.van = None
            return None
        if self.van is not None:
            self.op += dt
            if self.op < OPBOUW and self.van < doel:
                return min(doel, self.van + (doel - self.van) * self.op / OPBOUW)
            self.van = None
        return doel
