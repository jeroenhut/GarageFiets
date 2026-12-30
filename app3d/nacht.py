"""Alles in één keer (15.14): alle trainingsgebieden, losse rondes en eigen routes achter elkaar in kaart brengen en bouwen.

De opdracht staat in de bibliotheek (nacht.json), dus je kunt hem op de laptop aanzetten en de pc doet het werk. De bouwer
(builder.py) vraagt `volgende()` zodra hij plek heeft. Er staat dus nooit meer in de rij dan hij tegelijk aankan, en een wereld die je tussendoor zelf laat bouwen, gaat voor. Na een herstart gaat het verder waar het was.

wijze   door   nu beginnen en doorgaan tot alles klaar is
        nacht  alleen tussen 23.00 en 7.00 uur; wat om 7 uur bezig is, wordt nog afgemaakt
        kaart  alleen wegen, hoogtes en klimmen; geen werelden (paar uur)"""

from __future__ import annotations

import shutil
import sys
import time
import traceback
from types import SimpleNamespace

from fastapi import APIRouter, HTTPException

from app import config
from app import server as gf

from . import gebied, pipeline, poort, rondenet, rondes, trainen, wijzigingen
from .dem import GROF

router = APIRouter(prefix="/api3d/nacht")
VAN, TOT = 23, 7  # uur
POGINGEN = 2  # zo vaak proberen we iets; daarna slaan we het over en staat het in de lijst
SCHIJF = 12e9  # bytes die minstens vrij moeten blijven
PER_KM = 28.0  # s bouwtijd per km bouwroute, zolang er nog niets gemeten is (Zuid-Limburg: 63,7 km in 29 min)
VASTE_TIJD = 240.0  # s: kaartgegevens ophalen, los van de lengte
_wakker = False


def _bestand():
    return config.library() / "nacht.json"


def lees() -> dict:
    q = config.read_json_retry(_bestand(), None) or {}
    return dict(aan=False, wijze="door", pogingen={}, melding="", begonnen=None) | q


def _schrijf(**kw) -> dict:
    s = lees() | kw
    config.write_json(_bestand(), s)
    return s


def nacht_nu(t: float | None = None) -> bool:
    u = time.localtime(t).tm_hour
    return u >= VAN or u < TOT


# ------------------------------------------------------------------ wat is er te doen?


def gemeten(slug: str):
    """Het laatst gemeten wegennet, waar de volgende wereld mee gebouwd wordt. Dat kan nieuwer zijn dan het net van de wereld
    die er staat (trainen.net_van)."""
    n = pipeline.eenmaal(("gemeten", slug), lambda: gebied.gemeten_net(slug))
    return SimpleNamespace(data=n) if n else None


def verouderd(n) -> bool:
    """Is dit wegennet gemeten met de grove hoogtekaart, of zonder rijrichting op rotondes? Dan eerst opnieuw meten."""
    return bool(n) and (n.data["bron"] == GROF or oude_regels(n))


def oude_regels(n) -> bool:
    """Is het wegennet gekozen door een oudere versie? Dan komt het gebied opnieuw aan de beurt."""
    return bool(n) and (n.data.get("info") or {}).get("regels", 1) < gebied.REGELS


def werk(wijze: str = "door") -> list[dict]:
    """Alles wat bij de opdracht hoort: [{id, soort, naam, slug, km, stand, oud, nieuw, duur}]. stand: klaar, bezig, fout of
    open. oud: er staat een wereld, maar opnieuw bouwen levert iets op; `nieuw` zegt wat. duur: s van de vorige bouw."""
    uit = []

    def erbij(soort, id_, naam, slug, km):
        s = pipeline.status(slug)
        heel, bezig = pipeline.heel(slug, s), pipeline.bezig(s)
        nieuw = wijzigingen.nodig(slug, s) if heel else []
        if heel and soort == "gebied" and not nieuw and oude_regels(trainen.net_van(slug)):
            nieuw = ["een beter wegennet"]
        oud = bool(nieuw)
        stand = "bezig" if bezig else "fout" if s.get("state") == "error" else "klaar" if heel and not oud else "open"
        duur = ((s.get("stats") or {}).get("tijden") or {}).get("totaal") if oud else None
        uit.append(dict(id=id_, soort=soort, naam=naam, slug=slug, km=km, stand=stand, oud=oud, nieuw=nieuw, duur=duur))

    for g in gebied.GEBIEDEN + trainen.eigen_gebieden():
        slug = gebied.slug_van(g["id"])
        if wijze == "kaart":
            n = gemeten(slug)
            w = trainen.WERK.get(g["id"], {}).get("stand")
            stand = (
                "klaar"
                if n and not oude_regels(n)
                else "bezig"
                if w in ("wacht", "bezig")
                else "fout"
                if w == "fout"
                else "open"
            )
            uit.append(
                dict(
                    id=g["id"], soort="gebied", naam=g["naam"], slug=slug, km=g["km"], stand=stand, oud=False, nieuw=[]
                )
            )
            continue
        n = trainen.net_van(slug)
        erbij("gebied", g["id"], g["naam"], slug, n.data["bouwlengte"] / 1000 if n else 1.6 * g["km"])
    if wijze == "kaart":
        return uit
    for r in rondes.RONDES:  # wat niet in een gebied ligt
        if not rondenet.gebied_voor(r) or r["id"] in rondenet._mislukt:
            erbij("ronde", r["id"], r["naam"], rondes.slug_van(r["id"]), r["km"])
    for r in gf.list_routes():
        if r["slug"] in gf.EUROPA_SLUGS or r.get("rit") or r.get("gebied") or r.get("ronde"):
            continue
        erbij("route", r["slug"], r.get("name") or r["slug"], r["slug"], (r.get("length") or 0) / 1000)
    return uit


def tempo() -> float:
    """Seconden per km, uit de gebieden die hier al gebouwd zijn."""
    t = km = 0.0
    for g in gebied.GEBIEDEN:
        s, n = pipeline.status(gebied.slug_van(g["id"])), trainen.net_van(gebied.slug_van(g["id"]))
        duur = ((s.get("stats") or {}).get("tijden") or {}).get("totaal") or 0  # zonder het wachten op een ander
        if s.get("state") == "done" and n and 120 < duur < 6 * 3600:
            t, km = t + max(60.0, duur - VASTE_TIJD), km + n.data["bouwlengte"] / 1000
    return t / km if km > 40 else PER_KM


def resterend(lijst: list[dict], wijze: str) -> float:
    """Geschatte tijd (s) voor wat nog open staat."""
    per = 150.0 if wijze == "kaart" else None
    s = 0.0
    snel = tempo()
    for q in lijst:
        if q["stand"] in ("open", "bezig"):
            deel = 1.0
            if q["stand"] == "bezig" and not per:
                deel = 1 - (pipeline.status(q["slug"]).get("pct") or 0) / 100
            s += (per or q.get("duur") or VASTE_TIJD + snel * q["km"]) * deel
    # twee tegelijk gaat niet twee keer zo snel: ze delen kernen en internet
    return s if per else s / {1: 1.0, 2: 1.6}.get(poort.rekenen(), 2.0)


def kan(q: dict, pogingen: dict) -> bool:
    """Mag dit nog een keer geprobeerd worden? Wat alleen onderbroken werd (pc uit) krijgt meer kansen dan wat mislukte."""
    grens = POGINGEN if q["stand"] == "fout" else 2 * POGINGEN
    return q["stand"] in ("open", "fout") and pogingen.get(q["soort"] + ":" + q["id"], 0) < grens


def volgorde(lijst: list[dict], pogingen: dict) -> list[dict]:
    """Eerst je eigen routes, dan nieuwe gebieden, dan rondes; wat al te rijden is maar ouder, en wat mislukte, als laatste."""
    rang = {"route": 0, "gebied": 1, "ronde": 2}
    open_ = [q for q in lijst if kan(q, pogingen)]
    return sorted(
        open_,
        key=lambda q: (pogingen.get(q["soort"] + ":" + q["id"], 0), q["oud"], q["stand"] == "fout", rang[q["soort"]]),
    )


# ------------------------------------------------------------------ de bouwer vraagt om werk


def vrij() -> float:
    return min(shutil.disk_usage(p).free for p in (config.library(), config.LOCAL_FILE.parent))


def volgende(rijdt: bool = False, nu: float | None = None, plekken: int = 1) -> str | None:
    """Het volgende op de lijst in de wachtrij zetten -> slug, of None. Alleen aanroepen op de pc die bouwt. plekken: zo veel
    werelden bouwt hij tegelijk."""
    s = lees()
    houd_wakker(s["aan"])
    if not s["aan"] or rijdt or (s["wijze"] == "nacht" and not nacht_nu(nu)):
        return None
    lijst = werk(s["wijze"])
    bezig = sum(q["stand"] == "bezig" for q in lijst)
    if bezig >= (1 if s["wijze"] == "kaart" else plekken):
        return None
    if s["wijze"] != "kaart" and vrij() < SCHIJF:
        _schrijf(aan=False, melding="Gestopt: er is te weinig ruimte op de schijf. Maak ruimte en zet het weer aan.")
        return None
    rij = volgorde(lijst, s["pogingen"])
    if not rij and bezig:  # de laatste zijn nog onderweg
        return None
    if not rij:
        mis = [q["naam"] for q in lijst if q["stand"] == "fout"]
        half = [q["naam"] for q in lijst if q["stand"] == "open"]
        tekst = "Alles staat klaar." if not mis + half else "Gestopt."
        if mis:
            tekst += f" Dit lukte niet: {', '.join(mis)}."
        if half:
            tekst += f" Dit werd steeds onderbroken: {', '.join(half)}. Zet het weer aan om het nog eens te proberen."
        _schrijf(aan=False, melding=tekst)
        houd_wakker(False)
        return None
    q = rij[0]
    sleutel = q["soort"] + ":" + q["id"]
    _schrijf(pogingen=s["pogingen"] | {sleutel: s["pogingen"].get(sleutel, 0) + 1}, melding="")
    print(f"Alles in één keer: nu {q['naam']}, nog {len(rij) - 1} daarna")
    if q["soort"] == "gebied":
        g = trainen.vind(q["id"])
        if s["wijze"] == "kaart":
            trainen.WERK.pop(g["id"], None)
            if oude_regels(gemeten(q["slug"])):
                gebied.vergeet_net(q["slug"])
            trainen.in_rij(g)
            return q["slug"]
        if verouderd(gemeten(q["slug"])):
            gebied.vergeet_net(q["slug"])
        gebied.aanmaken(g)
    elif q["soort"] == "ronde":
        try:
            rondes.klaarzetten(q["id"])
        except Exception as e:
            traceback.print_exc()
            pipeline.set_status(q["slug"], state="error", error=str(e)[:300], host=None)
            return None
    pipeline.inplannen(q["slug"])
    return q["slug"]


def houd_wakker(aan: bool):
    """Windows vragen niet in slaap te vallen. Geldt zolang de draad die dit vraagt blijft bestaan (de bouwer); het scherm mag
    gewoon uit."""
    global _wakker
    if aan == _wakker:
        return
    _wakker = aan
    if sys.platform != "win32":
        return
    try:
        import ctypes

        # ES_CONTINUOUS, met of zonder ES_SYSTEM_REQUIRED
        ctypes.windll.kernel32.SetThreadExecutionState(0x80000000 | (0x00000001 if aan else 0))
        print("De pc blijft wakker" if aan else "De pc mag weer slapen")
    except Exception:
        traceback.print_exc()


# ------------------------------------------------------------------ het scherm


@router.get("")
def stand():
    """Hoe ver is het bouwen van alles, voor het scherm Training."""
    with pipeline.overzicht():
        return _stand()


def _stand() -> dict:
    s = lees()
    lijst = werk(s["wijze"])
    nu = [dict(naam=q["naam"], pct=pipeline.status(q["slug"]).get("pct") or 0) for q in lijst if q["stand"] == "bezig"]
    return dict(
        aan=s["aan"],
        wijze=s["wijze"],
        melding=s["melding"],
        klaar=sum(q["stand"] == "klaar" for q in lijst),
        totaal=len(lijst),
        nu=nu,
        mislukt=[q["naam"] for q in lijst if q["stand"] == "fout"],
        bijwerken=sum(q["oud"] and q["stand"] == "open" for q in lijst),
        waarom=list(dict.fromkeys(t for q in lijst if q["stand"] == "open" for t in q["nieuw"])),
        uren={w: round(resterend(lijst if w == s["wijze"] else werk(w), w) / 3600, 1) for w in ("door", "kaart")}
        if not s["aan"]
        else {s["wijze"]: round(resterend(lijst, s["wijze"]) / 3600, 1)},
        slaapt=s["aan"] and s["wijze"] == "nacht" and not nacht_nu(),
        bouwt_hier=bool(config.local().get("render_here")),
    )


@router.post("")
def zet(body: dict):
    """{aan: true, wijze: door|nacht|kaart} of {aan: false}. Wat nu gebouwd wordt, wordt altijd afgemaakt."""
    wijze = body.get("wijze", lees()["wijze"])
    if wijze not in ("door", "nacht", "kaart"):
        raise HTTPException(400, "Onbekende keuze")
    if body.get("aan"):
        _schrijf(aan=True, wijze=wijze, pogingen={}, melding="", begonnen=time.time())
    else:
        _schrijf(aan=False, melding="Gestopt. Zet het weer aan om verder te gaan.")
    return stand()
