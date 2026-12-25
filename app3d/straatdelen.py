"""Aanvullingen op de kaart. bd_<id> is een model uit web3d/bouwdoos.
Met name bij borden heeft 'onbekend' de voorkeur boven een verzonnen verkeersregel.
"""

from .europa import key

DIENST = {
    'drinking_water': 'dorpstap',
    'bicycle_repair_station': 'sleutel',
    'compressed_air': 'pomp',
    'parking_ticket_machine': 'parkermeter',
}
BORD = {
    'NL:B1': 'voorrang',
    'NL:B6': 'geef_voor',
    'NL:B7': 'stop',
    'NL:C1': 'verbod',
    'NL:C2': 'inrit',
    'NL:E1': None,
    'NL:E4': 'parkeren',
    'NL:G11': 'fiets',
    'NL:J37': 'letop',
    'NL:L8': 'doodlopend',
    'DE:205': 'geef_voor',
    'DE:206': 'stop',
    'DE:237': 'fiets',
    'DE:250': 'verbod',
    'DE:267': 'inrit',
    'DE:306': 'voorrang',
    'DE:314': 'parkeren',
    'DE:357': 'doodlopend',
    'DE:101': 'letop',
    'BE:B1': 'geef_voor',
    'BE:B5': 'stop',
    'BE:C1': 'inrit',
    'BE:B9': 'voorrang',
    'BE:D7': 'fiets',
    'FR:AB4': 'stop',
    'FR:B1': 'inrit',
    'FR:B22A': 'fiets',
    'FR:AB3A': 'geef_voor',
    'stop': 'stop',
    'give_way': 'geef_voor',
}
# Alleen een eenduidige herkenning. Behoud gewone bordjes met getal en het oorspronkelijke pad bij twijfel.
HERKEND = {
    'regulatory--stop': 'stop',
    'regulatory--yield': 'geef_voor',
    'regulatory--no-entry': 'inrit',
    'regulatory--bicycles-only': 'fiets',
    'warning--crossroads': 'kruising',
    'warning--curve-right': 'bocht',
    'warning--other-danger': 'letop',
    'information--dead-end': 'doodlopend',
    'information--parking': 'parkeren',
}


def bord(t):
    code = str(t.get('traffic_sign', '')).strip()
    if not code and t.get('highway') in ('stop', 'give_way'):
        code = t['highway']
    return BORD.get(code.upper() if ':' in code else code)


def herken(waarde):
    k, _, nummer = str(waarde).rpartition('--')
    return HERKEND.get(k if nummer.startswith('g') and nummer[1:].isdigit() else str(waarde))


def voorziening(t):
    if t.get('access') in ('private', 'no') or t.get('indoor') == 'yes':
        return
    if t.get('amenity') == 'vending_machine' and t.get('vending') == 'parking_tickets':
        return 'parkermeter'
    if t.get('man_made') == 'pumping_station' and 'building' not in t:
        return 'gemaal'
    if t.get('man_made') == 'street_cabinet':
        return 'stroom' if t.get('street_cabinet') == 'power' else 'wegkast'
    if (
        t.get('amenity') == 'bicycle_repair_station'
        and t.get('service:bicycle:tools') == 'no'
        and t.get('service:bicycle:pump') == 'yes'
    ):
        return 'pomp'
    return DIENST.get(t.get('amenity'))


# Ook de speler kent deze volgorde. Zonder code (0) blijft een materiaalkeuze per buurt mogelijk.
GRENZEN = (
    '',
    'schutting',
    'lamel',
    'rabat',
    'zweeds',
    'spijl',
    'weide',
    'latten',
    'draad',
    'metsel',
    'stapel',
    'korf',
    'pleister',
)


def grens(tags, oid):
    if tags.get('barrier') == 'fence':
        soort = tags.get('fence_type')
        if soort in ('wood', 'wooden', 'privacy', 'solid'):
            return ('schutting', 'lamel', 'rabat', 'zweeds')[key('hout', oid) % 4]
        if soort in ('railing', 'metal', 'bars', 'metal_bars'):
            return 'spijl'
        if soort in ('split_rail', 'rail', 'rural'):
            return 'weide'
        if soort == 'picket':
            return 'latten'
        if soort in ('wire', 'chain_link', 'barbed_wire', 'electric'):
            return 'draad'
    if tags.get('barrier') == 'wall':
        return {
            'brick': 'metsel',
            'stone': 'stapel',
            'gabion': 'korf',
            'dry_stone': 'stapel',
            'concrete': 'pleister',
        }.get(tags.get('wall', tags.get('material')))


def armatuur(zone, weg, kom, straat, positie):
    opties = ('dijklicht', 'havenlicht') if not kom else ('wijklicht', 'kegel', 'tuindorp')
    if weg in ('primary', 'secondary', 'trunk'):
        opties = ('dubbellamp', 'wijklicht')
    elif weg in ('footway', 'pedestrian', 'cycleway', 'path'):
        opties = ('parklicht', 'kegel', 'gracht')
    elif kom and zone in ('frans', 'mediterraan', 'atlantisch', 'iberisch'):
        opties = ('parklicht', 'gracht', 'wijklicht')
    return opties[key('licht', zone, straat or positie // 500) % len(opties)]


def boom(t):
    """Snoeivormen en soorten waarvoor het bospakket geen model heeft."""
    naam = " ".join(
        str(t.get(k, "")).lower()
        for k in ("genus", "species", "species:nl", "species:en", "taxon", "denotation", "pruning")
    )
    woorden = set(naam.split())
    knot = (
        bool(woorden & {"pollard", "pollarded", "knotboom", "knotwilg", "knotpopulier"}) or t.get("pollarded") == "yes"
    )
    if knot and woorden & {"populus", "poplar", "populier", "knotpopulier"}:
        return "knotpopulier"
    if knot and woorden & {"wilg", "willow", "salix", "knotwilg"}:
        return "knotwilg"
    if 'leilinde' in woorden or ("tilia" in woorden and woorden & {"pleached", "espalier"}):
        return "leilinde"
    for soort, woordenlijst in (
        ('treurwilg', ('treurwilg', 'salix babylonica', 'salix sepulcralis', 'weeping willow')),
        ('kastanje', ('aesculus', 'castanea', 'kastanje', 'paardenkastanje')),
        ('els', ('els', 'alnus', 'alder')),
        ('walnoot', ('juglans', 'walnoot', 'walnut')),
        ('sierkers', ('prunus serrulata', 'sierkers')),
        ('peer', ('pyrus', 'perenboom', 'peer')),
        ('pruim', ('prunus domestica', 'pruim', 'pruimenboom')),
    ):
        if any(' ' + k + ' ' in ' ' + naam + ' ' for k in woordenlijst):
            return soort
