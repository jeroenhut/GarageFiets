"""Voorkom gaten in de matrix van regio's en gebruik en meet de daadwerkelijke keuze."""

from collections import Counter
import math
from app3d import bouwboek as b, europa, streekboek as s
from tools.bouwboek import voorbeelden, varianten
from tests.test_bouwboek import keuze

TAGS = dict(
    vrij="detached",
    rij="terrace",
    flat="apartments",
    boerderij="farmhouse",
    schuur="shed",
    garage="garage",
    stal="stable",
    hal="industrial",
    winkel="retail",
    supermarkt="supermarket",
    horeca="yes",
    hotel="hotel",
    kantoor="office",
    school="school",
    bestuur="civic",
    zorg="hospital",
    sport="sports_hall",
    brandweer="fire_station",
    station="train_station",
    klooster="monastery",
    kerk="church",
    kapel="chapel",
    kathedraal="cathedral",
)


def test_dekking():
    assert set(s.PROFIEL) == set(europa.STYLES) == set(b.STREKEN)
    assert set(TAGS) == set(s.FAMILIES) == set(b.MATEN)
    nieuw = list(voorbeelden())
    assert len({p.code for p in nieuw}) == len(nieuw)
    assert {p.code for p in nieuw} <= {p.code for p in varianten()}
    voorbeelden_set = {p.code for p in nieuw}
    assert all(p.referentie in voorbeelden_set for p in varianten() if p.ontwerp.familie)
    assert len({o.naam for o in b.BOEK}) == len(b.BOEK)
    for regio in s.PROFIEL:
        for soort in TAGS:
            groep = [o for o in b.INDEX[regio, soort] if o.familie]
            assert len(groep) >= (16 if soort in ('vrij', 'rij', 'flat', 'boerderij') else 8)
            # Kleur en naam tellen niet mee bij het onderscheiden van ontwerpen.
            assert len({(o.lagen, o.daken, o.gevel, o.referentie) for o in groep}) == len(groep)
            assert all(all(math.isfinite(x) and x > 0 for m in o.referentie for x in m) for o in groep)


def test_toepassing():
    lokaal = Counter()
    for i, p in enumerate(voorbeelden()):
        o = p.ontwerp
        t = {'building': TAGS[o.gebruik], 'building:levels': str(p.lagen)}
        if o.gebruik == 'horeca':
            t['amenity'] = 'cafe'
        w, d = o.maten(p.breed)
        q = b.kies(
            t,
            o.streek,
            (w, d),
            i,
            'woning',
            None,
            p.jaar,
            True,
            dict(B=5, D=26, W=55, S=110)[o.plek[0]],
            p.vast,
            w * d,
            min(w, d),
        )
        assert q and q.ontwerp.gebruik == o.gebruik
        assert q.ontwerp.streek in (o.streek, 'alle')
        assert q.lagen == p.lagen
        if q.ontwerp.streek == o.streek and q.ontwerp.familie:
            lokaal[o.streek, o.gebruik] += 1
    assert len(lokaal) == len(s.PROFIEL) * len(TAGS)
    print(sum(lokaal.values()), 'nieuwe keuzes in', len(lokaal), 'combinaties')


def test_voorrang():
    assert keuze('church', opp=72).ontwerp.gebruik == 'kerk'
    assert keuze('monastery', amenity='place_of_worship', religion='christian').ontwerp.gebruik == 'klooster'
    for regio in s.PROFIEL:
        p = keuze(
            'apartments',
            zone=regio,
            jaar=1964,
            opp=265,
            height='17.4',
            **{'building:levels': '5', 'roof:shape': 'flat'},
        )
        assert (p.lagen, p.dak, p.goot) == (5, 'plat', 17.4)
        assert keuze('greenhouse', zone=regio) is None
        p = keuze('house', zone=regio, jaar=2010, opp=79, **{'roof:shape': 'hipped', 'roof:height': '1.56'})
        assert p.dak == 'schild' and p.stijging == 1.56
        a = keuze('house', zone=regio, jaar=1958, nr=41, vast=True)
        assert a == keuze('house', zone=regio, jaar=1958, nr=42, vast=True)


if __name__ == '__main__':
    for test in (test_dekking, test_toepassing, test_voorrang):
        test()
        print('OK', test.__name__)
