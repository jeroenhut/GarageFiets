"""Energiereserve (W′): hoeveel arbeid boven je FTP je nog kunt doen voordat het licht uitgaat.

Boven je FTP loopt de reserve leeg met precies wat je extra trapt: 50 W erboven is 50 joule per seconde. Eronder vult hij
zich weer, snel als hij leeg is en als je rustig rijdt, langzaam als hij bijna vol is. Dat is de rekenwijze van Froncioni,
Clarke en Skiba, die intervals.icu en GoldenCheetah ook gebruiken. Het blijft een schatting: slaap, hitte en een lange rit
rekenen niet mee.
"""

import math

STANDAARD = 20.0  # kJ, voor wie zijn eigen waarde nog niet weet
GRENS = (5.0, 60.0)  # kJ; daarbuiten is het een typfout
KORT, LANG = 120, 1200  # s: uit inspanningen van 2 tot 20 minuten is de reserve af te lezen


class Reserve:
    """Houdt de reserve bij tijdens een rit, in joule. Hij mag onder nul komen: dan is de ingestelde waarde te laag."""

    def __init__(self, ftp: float, w_kj=None):
        try:
            w = float(w_kj)
        except (TypeError, ValueError):
            w = STANDAARD
        self.ftp = max(50.0, float(ftp or 0))
        self.vol = min(max(w, GRENS[0]), GRENS[1]) * 1000
        self.nu = self.laagste = self.vol
        self.boven = 0.0  # joule boven FTP in deze rit
        self.watt = 0.0  # gedempt over ongeveer 5 seconden, voor "nog zo lang op dit vermogen"

    def tik(self, power: float, dt: float):
        """`dt` seconden op dit vermogen. Klopt ook voor een pauze van een uur."""
        self.watt += (power - self.watt) * min(1.0, dt / 5)
        extra = power - self.ftp
        if extra >= 0:
            self.nu -= extra * dt
            self.boven += extra * dt
            self.laagste = min(self.laagste, self.nu)
        else:
            self.nu = self.vol - (self.vol - self.nu) * math.exp(extra * dt / self.vol)

    def stand(self, doel: float | None = None, rest: float | None = None) -> dict:
        """Voor het scherm: procent over, en of je het volhoudt. `doel` en `rest`: vermogen en seconden van het blok."""
        uit = {"pct": self._pct(self.nu), "kj": round(max(0.0, self.nu) / 1000, 1)}
        if doel and rest and doel > self.ftp + 2:
            uit["na"] = self._pct(self.nu - (doel - self.ftp) * rest)
        elif self.watt > self.ftp + 5:
            s = max(0.0, self.nu) / (self.watt - self.ftp)
            if s <= LANG:
                uit["nog"] = round(s)
        return uit

    def _pct(self, j: float) -> int:
        return round(100 * min(1.0, max(0.0, j / self.vol)))

    def bewaar(self) -> dict:
        """Genoeg om na een herstart van het programma verder te rekenen."""
        return {"nu": self.nu, "laagste": self.laagste, "boven": self.boven}

    def herstel(self, oud: dict | None):
        """Terugzetten wat `bewaar` heeft weggeschreven."""
        for k, v in (oud or {}).items():
            if k in ("nu", "laagste", "boven") and isinstance(v, (int, float)):
                setattr(self, k, float(v))

    def uitslag(self) -> dict:
        """Voor de samenvatting van de rit. `voorstel`: je kwam onder nul, dus je reserve is groter dan ingesteld."""
        uit = {
            "w_kj": round(self.vol / 1000, 1),
            "laagste": self._pct(self.laagste),
            "boven_ftp_kj": round(self.boven / 1000, 1),
        }
        if self.laagste < -0.03 * self.vol:
            uit["voorstel"] = math.ceil((self.vol - self.laagste) / 500) / 2
        return uit


def uit_curve(secs: list, watts: list, ftp: float) -> dict | None:
    """De reserve die iemand al heeft laten zien: de meeste arbeid boven FTP in één inspanning van 2 tot 20 minuten.
    Geeft {kj, seconden, watt}. Het is een ondergrens: wie nooit voluit ging, krijgt een te lage waarde."""
    beste = None
    for t, p in zip(secs, watts):
        if p and KORT <= t <= LANG:
            kj = (p - ftp) * t / 1000
            if beste is None or kj > beste["kj"]:
                beste = {"kj": kj, "seconden": round(t), "watt": round(p)}
    if not beste or beste["kj"] < GRENS[0]:
        return None
    return {**beste, "kj": min(GRENS[1], round(beste["kj"] * 2) / 2)}
