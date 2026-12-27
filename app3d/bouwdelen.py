"""Aanvullingen op de gevelopbouw. Het straatritme is per rij, de afwerking per huis.
Kies uitsluitend uit de geveldelen van een passend ontwerp. Afmetingen komen van de doelgevel.
"""

from functools import lru_cache

from . import bouwboek, europa

WONEN = ('vrij', 'rij', 'flat', 'boerderij', 'hotel')
BOGEN = ('boog', 'arcade', 'zuil')
KLASSIEK = ('trap', 'lijst', 'hals', 'vakwerk', 'spek', 'kruisraam', 'hijs', 'luik')
MODERN = ('band', 'kader', 'paneel', 'latten', 'glasband', 'galerij')
BEHOUD = (
    'baksteen',
    'erker',
    'boog',
    'arcade',
    'vakwerk',
    'baander',
    'hijs',
    'portiek',
    'chalet',
    'luik',
    'pergola',
    'veranda',
)


@lru_cache(maxsize=2048)
def donors(streek, gebruik, periode):
    """Ontwerpen uit dezelfde streek en tijd waarvan we een deur of raam mogen lenen."""
    # De entree en het venstertype kunnen van naburige ontwerpen komen. Geen willekeurige kerkdeur in een huis.
    return tuple(
        o
        for regio in dict.fromkeys((streek, 'alle'))
        for o in bouwboek.INDEX[regio, gebruik]
        if o.vanaf <= periode + 19 and o.tot >= periode
    )


def kies(p, zone, oid, tags):
    """Kiest deur, raam, roeden en dakdetails voor een woning, zodat gelijke ontwerpen niet precies gelijk zijn. De
    keuze hangt vast aan het nummer op de kaart: bij opnieuw bouwen krijgt een huis dezelfde deur."""
    o = p.ontwerp
    if o.gebruik not in WONEN:
        return {}
    seed = europa.key('afwerking', p.zaad, oid)
    kandidaten = donors(zone, o.gebruik, p.jaar // 20 * 20)
    donor = kandidaten[seed % len(kandidaten)] if kandidaten else o
    deur = donor.gevel
    if (
        o.gevel in BEHOUD
        or o.gevel in BOGEN
        or deur in BOGEN
        or p.vast
        and o.gebruik != 'rij'
        or tags.get('building:architecture')
    ):
        donor = o
        deur = o.gevel
    raam = o.gevel
    if (
        raam not in BEHOUD
        and raam not in BOGEN
        and not p.vast
        and raam not in ('balkon', 'fransbalkon', 'houtbalkon', 'galerij')
    ):
        if (raam in MODERN and deur in MODERN) or (raam in KLASSIEK and deur in ('lijst', 'kruisraam', 'spek')):
            raam = deur
    # De kozijnindeling blijft gelijk in de rij. Een dakkapel vraagt een onbemeten, rechte kap.
    roeden = (
        ('dubbel', 'boven', 'zesruit')
        if p.jaar < 1945
        else ('dubbel', 'boven', 'asymmetrisch')
        if p.jaar < 1980
        else ('dubbel', 'panorama', 'asymmetrisch')
    )
    panelen = (
        ('cassette', 'bovenlicht', 'verticaal') if p.jaar < 1960 else ('strook', 'glaslat', 'verticaal', 'cassette')
    )
    kap = 'basis'
    if not p.gemeten and p.dak in ('zadel', 'schild', 'wolf') and p.jaar >= 1950 and p.stijging > 1.8:
        kap = ('basis', 'dakramen', 'basis', 'panelen')[seed // 181 % 4]
        if tags.get('roof:solar') == 'yes':
            kap = 'panelen'
        if tags.get('roof:solar') == 'no':
            kap = 'dakramen'
    if tags.get('roof:solar') == 'no' and kap == 'basis' and not p.gemeten:
        kap = 'zonder_panelen'
    return dict(
        donor=donor.naam,
        entree=deur,
        raam=raam,
        roeden=roeden[p.zaad // 233 % len(roeden)],
        deurblad=panelen[seed // 5 % len(panelen)],
        kap=kap,
        luik=o.gevel == 'luik' and seed % 3 == 0,
    )
