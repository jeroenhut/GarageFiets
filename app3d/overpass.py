"""Vragen stellen aan OpenStreetMap (Overpass), zo snel als het gaat.

Gemeten op 23 december 2026: de hoofdserver geeft een vak van 6 x 7 km in een halve seconde, maar laat je na een paar vragen
vlak achter elkaar even wachten (429) en is soms zelf traag. Van de drie reserveservers waren er twee stuk. Tot en met 15.2
liep de app die langs met steeds langere pauzes; dat kostte de tijd. Daarom nu:
- weinig en grote vragen (zie osm3d.fetch_corridor);
- een server die iets anders dan gegevens teruggeeft, meteen overslaan en tien minuten met rust laten;
- duurt een antwoord lang, dan vast een tweede server vragen; het eerste goede antwoord telt."""

from __future__ import annotations

import contextlib
import queue
import threading
import time

import httpx

UA = {"User-Agent": "Garagefiets3D/1.0 (persoonlijke fietsapp)"}
SERVERS = [
    "https://overpass-api.de/api/interpreter",
    "https://overpass.private.coffee/api/interpreter",
    "https://overpass.kumi.systems/api/interpreter",
    "https://maps.mail.ru/osm/tools/overpass/api/interpreter",
]
GEDULD = 12.0  # s wachten op een server voordat de volgende er vast bij komt
RONDES = 9
_stuk: dict[str, float] = {}  # server -> tot wanneer overslaan


# Bouwen er meer werelden tegelijk, dan stellen ze om de beurt een vraag (bouwproces.py): twee tegelijk mag vaak niet
beurt = contextlib.nullcontext


class Druk(Exception):
    """De server doet het, maar heeft nu geen tijd."""


def _een(url: str, q: str, client: httpx.Client | None, timeout: float) -> list:
    """Eén vraag aan één Overpass-server. Druk betekent: straks of ergens anders opnieuw proberen."""
    r = (client or httpx).post(url, data={"data": q}, headers=UA, timeout=timeout)
    if r.status_code in (429, 502, 503, 504):
        raise Druk(f"{r.status_code}")
    r.raise_for_status()
    j = r.json()
    if "elements" not in j:
        raise ValueError("geen gegevens")
    if "error" in str(j.get("remark", "")):  # halverwege gestopt: het antwoord is niet compleet
        raise Druk(str(j["remark"])[:80])
    return j["elements"]


def vraag(
    q: str, client: httpx.Client | None = None, sleep=None, melding=None, timeout: float = 120, rondes: int = 0
) -> list:
    """Antwoord op een Overpass-vraag. melding(tekst) vertelt wat er gebeurt als het niet in één keer lukt."""
    with beurt():
        return _vraag(q, client, sleep, melding, timeout, rondes)


def _vraag(q, client, sleep, melding, timeout, rondes) -> list:
    """Het werk van `vraag`, als we aan de beurt zijn: een paar rondes langs de servers tot er een goed antwoord is."""
    sleep = sleep or time.sleep
    fout: Exception | None = None
    rondes = rondes or RONDES
    for ronde in range(rondes):
        nu = time.monotonic()
        rij = [s for s in SERVERS if _stuk.get(s, 0) < nu] or SERVERS[:1]
        uit: queue.Queue = queue.Queue()

        def werk(url):
            try:
                uit.put((url, _een(url, q, client, timeout), None))
            except Exception as e:
                uit.put((url, None, e))

        lopend = 0
        while rij or lopend:
            if rij:
                threading.Thread(target=werk, args=(rij.pop(0),), daemon=True).start()
                lopend += 1
            try:
                url, els, e = uit.get(timeout=GEDULD if rij else timeout + 10)
            except queue.Empty:
                if not rij:
                    break
                continue  # duurt lang: de volgende server erbij
            lopend -= 1
            if e is None:
                return els
            if fout is None or not isinstance(fout, Druk):
                fout = e
            if not isinstance(e, (Druk, httpx.TimeoutException)):
                _stuk[url] = time.monotonic() + 600
        if ronde + 1 < rondes:
            pauze = min(30, 3 + 3 * ronde)
            if melding:
                melding(f"OpenStreetMap is druk, over {pauze} s opnieuw")
            sleep(pauze)
    raise RuntimeError(f"OpenStreetMap (Overpass) is nu overbelast, probeer het later opnieuw: {fout}")
