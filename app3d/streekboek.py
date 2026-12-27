"""Aanvullende ontwerpfamilies voor de 14 zones uit europa.py.
Vorm en gebruik sturen de keuze. De maten zijn referenties voor de selectie en de GLB-export.
De spelwereld behoudt de oorspronkelijke kaartcontour. Perioden zijn ontwerpvoorkeuren.
"""

from typing import NamedTuple


class Profiel(NamedTuple):
    """Hoe er in een streek gebouwd wordt: de gevels, muren, daken en maten per soort plek."""

    dorp: str
    stad: str
    erf: str
    nieuw: str
    pannen: str
    kap: str
    heren: str
    land: str
    plein: str
    toren: str
    klein: str
    detail: str
    travee: float
    raam: float
    diepte: float


# Materiaal dorp, stad, erf, nieuw. Bedekking, huiskap, stadsdak, landgevel, stadsgevel,
# toren, kleine toren, detail, hartafstand vensters, breedtefactor en perceeldiepte.
PROFIEL = {}
for regel in """
laagland handvorm turf delen geel hollepan zadel schild kruisraam trap zadeltoren dakruiter rollaag 2.45 1.04 1.10
noordzee klinker handvorm rabat klinker hollepan wolf zadel luik hijs naald zadeltoren vlecht 2.55 0.96 1.06
brits zandsteen klinker breuksteen turf lei zadel schild erker spek kantelen klokgevel latei 2.35 0.93 1.12
atlantisch graniet kalkwit breuksteen crepi lei zadel mansarde luik kruisraam naald klokgevel dagkant 2.56 0.90 0.95
frans kalk zandsteen kalk pleister lei schild mansarde luik fransbalkon romaans dakruiter sluitsteen 2.69 0.92 1.02
midden kalkwit pleister eiken crepi hollepan wolf schild vakwerk lijst ui dakruiter windveer 2.53 1.00 1.05
alpen lariks pleister lariks kalkwit shingle zadel wolf chalet houtbalkon ui naald schoor 2.84 1.07 0.92
noords rabat pleister delen lariks zink zadel gebroken veranda portaal spitskrans dakruiter boeiboord 2.74 1.06 0.97
baltisch delen pleister rabat klinker zink wolf schild portaal lijst spitskrans uikap snijwerk 2.47 0.94 0.99
oost pleister klinker rabat crepi hollepan wolf gebroken kruisraam boog uikap ui liseen 2.61 0.96 1.03
donau kalkwit pleister handvorm crepi romana schild schild veranda boog ui uikap tandlijst 2.75 0.92 1.13
iberisch kalkwit zandsteen kalk kalkwit romana schild zadel luik arcade klokkenwand klokgevel rooster 2.68 0.89 1.08
mediterraan pleister pleister breuksteen kalkwit romana zadel schild luik balkon campanile klokkenwand luifelpan 2.73 0.95 1.01
adriatisch kalk kalkwit breuksteen kalk romana schild zadel pergola fransbalkon campanile klokgevel console 2.58 0.91 0.94
""".strip().splitlines():
    k, *velden = regel.split()
    PROFIEL[k] = Profiel(*velden[:12], *map(float, velden[12:]))

# Per regel een zelfstandige familie. Naam, tijdvak, buurt, bouwlagen, daken,
# geveltype, referentiemaat en materiaalbron. K en H staan voor de lokale kappen.
FAMILIES = {
    "vrij": """
keuterhuis 1550-1900 BD 1 K land 7x9 dorp
tuinmanshuis 1720-1910 BD 1,2 K,gebroken kruisraam 8x8 dorp
renteniershuis 1790-1935 DWS 2 H,schild lijst 12x10 stad
buitenplaats 1690-1920 BD 2,3 H,mansarde zuil 17x13 stad
spoorwoning 1840-1930 BDW 1,2 zadel,K spek 7x11 dorp
waranda 1880-1940 BDW 2 K,schild veranda 11x12 dorp
tuinvilla 1900-1948 DWS 2,3 wolf,H erker 10x11 stad
dorpsrand 1915-1960 BDW 1,2 K,zadel portaal 8x10 dorp
wederopbouw 1945-1970 DWS 2 K,zadel kruisraam 8x9 nieuw
patiobungalow 1955-1985 BDW 1 plat,schild band 13x11 nieuw
lessenaarhuis 1965-1995 DWS 1,2 asym,lessenaar paneel 9x11 nieuw
erfwoning 1970-2000 BD 1,2 K,gebroken land 10x13 dorp
parkwoning 1980-2008 DWS 2 schild,piramide balkon 10x10 nieuw
zonnehuis 1995-2026 BDW 1,2 lessenaar,asym latten 12x9 hout
compactvilla 2000-2026 DWS 2,3 plat,piramide kader 9x10 nieuw
volumewoning 2008-2026 BDW 1,2 zadel,plat glasband 8x14 hout
""",
    "rij": """
poortstraat 1450-1840 DS 2,3 K,H plein 5.2x13 stad
steegwoning 1550-1890 DS 1,2 K sober 4.1x8 dorp
ambachtshuis 1650-1920 DS 2,3,4 K,gebroken hijs 6x15 stad
pleinhuis 1690-1910 DS 2,3 H,mansarde lijst 7.2x13 stad
boulevard 1810-1930 S 3,4 H,mansarde fransbalkon 8x16 stad
fabrieksstraat 1840-1935 DWS 1,2 zadel,K spek 4.8x9 dorp
tweeslag 1890-1940 DW 2 wolf,K erker 6.8x10 dorp
hovenbouw 1910-1955 DWS 1,2 K,schild portaal 5.3x8.3 dorp
stempelwijk 1946-1968 DW 2 zadel,K kruisraam 5.6x8.6 nieuw
tuinkamer 1958-1980 DW 2 zadel,plat band 6.2x9.3 nieuw
verspringend 1970-1990 DW 2,3 asym,lessenaar paneel 5.4x11 nieuw
dekstraat 1973-1995 WS 2,3 plat,lessenaar galerij 6x12 nieuw
dakopbouw 1984-2002 DW 2,3 gebroken,zadel portiek 5.7x10 nieuw
waterfront 1992-2015 WS 3,4 plat,lessenaar balkon 5.4x13 stad
stadsweefsel 2000-2026 DWS 2,3 K,plat kader 6.1x11 nieuw
houtstrook 2010-2026 DWS 2,3 zadel,asym latten 5.8x12 hout
""",
    "flat": """
bovenhuizen 1680-1900 DS 3,4 H,K plein 10x15 stad
huurpalais 1790-1915 S 4,5,6 mansarde,H lijst 22x15 stad
huurhof 1830-1935 WS 3,4,5 H,zadel spek 17x12 stad
openblok 1900-1946 WS 3,4 schild,K erker 23x12 dorp
betonportiek 1920-1960 WS 3,4 plat,H portiek 14x11 stad
trappenhuis 1945-1975 DWS 3,4,5 zadel,plat band 19x11 nieuw
tuinflat 1955-1975 DW 3,4 schild,plat balkon 15x12 nieuw
langgalerij 1960-1985 WS 5,7,9 plat galerij 38x12 nieuw
punthuis 1962-1990 WS 7,10,14 plat paneel 17x17 nieuw
maisonnettes 1968-1995 WS 4,6,8 plat,lessenaar portiek 25x14 nieuw
terrasflat 1970-2000 WS 4,5,6 asym,plat balkon 24x17 nieuw
woonslot 1982-2008 DWS 3,4,5 schild,H kruisraam 18x16 stad
loftblok 1990-2026 WS 4,5,6 plat,dubbel glasband 24x15 stad
parkappartement 1998-2026 DW 3,4,5 piramide,plat kader 16x15 nieuw
stadstoren 2000-2026 S 10,15,20 plat glasband 21x19 nieuw
houtappartement 2012-2026 DWS 3,5,7 plat,lessenaar houtbalkon 21x14 hout
""",
    "boerderij": """
woonstal 1400-1850 BD 1 K,wolf baander 8x22 erf
boshoeve 1500-1920 B 1,2 K land 10x15 dorp
weidehuis 1550-1900 B 1 K,zadel kruisraam 14x8 dorp
graanhoeve 1600-1910 B 1,2 wolf,K baander 13x26 erf
vierkanthof 1620-1910 BD 1,2 schild,piramide boog 16x16 dorp
poorthoeve 1650-1930 BD 2 H,K boog 18x10 stad
herenboer 1730-1920 B 2 H,mansarde lijst 14x11 stad
kleinbedrijf 1760-1940 BD 1 K,gebroken luik 7x14 dorp
melkerij 1830-1945 BD 1,2 K,schild spek 11x19 dorp
pachterswoning 1870-1940 BD 1,2 zadel,K portaal 8x12 dorp
landbouwvilla 1900-1950 B 2 wolf,H veranda 12x13 stad
ontginning 1920-1960 B 1,2 K,zadel baander 9x20 dorp
ruilverkaveling 1948-1978 B 1,2 zadel,asym band 12x9 nieuw
erfbungalow 1960-1990 B 1 schild,plat paneel 15x10 nieuw
woonboerderij 1978-2015 BD 1,2 gebroken,K land 10x18 dorp
nieuwerf 2000-2026 B 1,2 zadel,lessenaar latten 11x16 hout
""",
    "schuur": """
hooihuis 1550-1900 B 1 K,wolf kruis 7x13 erf
wagenberging 1690-1920 BD 1 K,zadel boog 9x7 dorp
tuinhok 1780-1970 DW 1 K,lessenaar kruis 3x4 hout
kolenberg 1880-1960 DWS 1 lessenaar,plat latten 4x5 dorp
berghout 1930-1980 BDW 1 zadel,K schuif 5x7 erf
werktuighok 1950-1990 B 1 boog,zadel rolpoort 7x12 metaal
fietshok 1970-2026 DWS 1 plat,lessenaar paneel 4x3 nieuw
tuinstudio 1990-2026 DW 1 lessenaar,zadel band 6x4 hout
""",
    "garage": """
koetsenhuis 1700-1925 BDW 1,2 K,H boog 8x8 dorp
autostal 1890-1945 DWS 1 K,gebroken kruis 4x6 stad
remise 1900-1960 DS 1 dubbel,zadel schuif 13x11 dorp
enkelbox 1940-1990 DW 1 plat,K rolpoort 3.4x6 nieuw
boxenrij 1955-1995 WS 1 plat,lessenaar paneel 16x6 nieuw
dubbelbox 1960-2005 BDW 1 schild,zadel rolpoort 6.8x6.5 dorp
werkplaats 1975-2026 DWS 1,2 plat,monitor band 12x15 metaal
houtenbox 1995-2026 BDW 1 lessenaar,zadel latten 5x7 hout
""",
    "stal": """
paardenstal 1600-1900 BD 1 K,H boog 14x9 dorp
dorsvloer 1650-1925 B 1 wolf,K kruis 11x24 erf
veeschuur 1780-1935 B 1 K,gebroken schuif 10x20 erf
schapenstal 1850-1960 B 1 zadel,K kruis 8x16 hout
melkstal 1920-1975 B 1 K,zadel band 14x21 dorp
ligboxen 1955-1990 B 1 zadel,dubbel ventilatie 18x37 metaal
manegestal 1970-2026 BD 1 boog,monitor rolpoort 22x45 hout
luchtstal 1995-2026 B 1 monitor,asym ventilatie 26x54 metaal
""",
    "hal": """
industriehof 1700-1890 DS 1,2 K,H boog 13x22 stad
opslagloods 1820-1935 BD 1 zadel,gebroken schuif 15x26 erf
weverij 1850-1940 DS 1,2 zaag,dubbel band 27x31 dorp
machinehal 1880-1955 DS 1 monitor,zadel boog 19x38 stad
vliegtuigloods 1920-1985 B 1 boog,afgeknot schuif 30x32 metaal
expeditiehal 1950-2000 DWS 1 plat,dubbel rolpoort 24x46 nieuw
bedrijvenhof 1980-2026 DWS 1,2 lessenaar,plat paneel 20x17 nieuw
distributie 1995-2026 BD 1 plat,monitor dock 44x72 metaal
""",
    "winkel": """
kraamhuis 1520-1850 DS 1,2 K land 5x8 dorp
koopman 1660-1910 DS 2,3 H,K plein 7x13 stad
boogwinkel 1780-1920 DS 2,3 H,mansarde arcade 10x12 stad
etalagepand 1870-1940 WS 2,3,4 mansarde,H spek 8x14 stad
buurtzaak 1920-1962 DW 1,2 K,zadel erker 7x10 dorp
winkelstrip 1950-1985 DWS 1,2 plat band 19x11 nieuw
hoekzaak 1970-2005 DWS 2,3 plat,lessenaar luifel 12x12 nieuw
showroom 1995-2026 DWS 1,2 plat,vlinder glasband 17x18 metaal
""",
    "supermarkt": """
markthal 1830-1930 DS 1 K,dubbel boog 16x24 stad
cooperatie 1890-1955 D 1,2 K,H band 12x15 dorp
zelfbediening 1945-1970 DW 1 zadel,plat luifel 14x21 dorp
wijkmarkt 1960-1985 DW 1 plat,monitor band 24x33 nieuw
prijshal 1975-2010 BDW 1 zadel,afgeknot rolpoort 28x44 metaal
stadssuper 1980-2026 S 1,2 plat glasband 19x28 stad
versmarkt 1990-2026 DWS 1 boog,dubbel kader 20x32 hout
duurzamehal 2005-2026 DW 1 lessenaar,zaag latten 25x38 hout
""",
    "horeca": """
pleincafe 1500-1850 DS 2,3 K,H plein 7x10 stad
uitspanning 1620-1915 BD 1,2 K,wolf land 13x9 dorp
logement 1730-1920 DS 2,3 H,mansarde balkon 11x14 stad
buurtkroeg 1830-1940 DWS 1,2 K,zadel lijst 8x10 dorp
theepaviljoen 1880-1960 BDW 1 piramide,schild veranda 9x9 hout
wegrestaurant 1950-1990 B 1 plat,asym luifel 18x12 nieuw
brasserie 1970-2015 DWS 1,2 H,plat pergola 12x11 stad
oeverpaviljoen 1995-2026 BDS 1,2 lessenaar,vlinder glasband 16x10 hout
""",
    "hotel": """
postherberg 1550-1900 BD 2 K,wolf land 13x11 dorp
stadshotel 1750-1925 DS 3,4 H,mansarde plein 15x16 stad
kuurhotel 1830-1930 BD 3,4,5 mansarde,H zuil 32x16 stad
pension 1880-1950 BDW 2,3 K,H veranda 11x14 dorp
strandhotel 1910-1970 DW 3,4 schild,plat fransbalkon 23x14 stad
motel 1950-1995 B 1,2 zadel,plat galerij 29x11 nieuw
vakantiehotel 1970-2026 BD 3,4,5 K,plat balkon 25x15 nieuw
congreshotel 1990-2026 WS 5,7,10 plat,lessenaar glasband 30x19 metaal
""",
    "kantoor": """
kantoorvilla 1750-1910 DW 2,3 H,schild zuil 13x12 stad
handelshuis 1800-1930 DS 3,4 K,H plein 10x15 stad
bankgebouw 1860-1940 S 3,4,5 mansarde,H lijst 18x17 stad
administratie 1910-1965 DWS 2,3,4 schild,plat portiek 23x14 dorp
strokenkantoor 1950-1980 WS 3,5,7 plat band 32x13 nieuw
kantoorschijf 1970-2000 WS 5,8,11 plat paneel 27x16 metaal
bedrijvenpark 1985-2026 DW 2,3,4 plat,lessenaar kader 22x18 nieuw
glasvolume 2000-2026 S 6,10,16 plat glasband 21x22 metaal
""",
    "school": """
dorpsklas 1650-1900 BD 1 K,H land 12x8 dorp
parochieschool 1800-1925 DS 1,2 H,zadel boog 20x11 stad
stedelijklyceum 1850-1940 S 2,3,4 mansarde,H spek 32x15 stad
halsschool 1900-1955 DW 1,2 K,schild portaal 23x12 dorp
gangschool 1945-1975 DW 1,2 zadel,plat band 30x11 nieuw
vakschool 1960-1995 WS 2,3,4 plat,zaag paneel 25x20 nieuw
bredebuurtschool 1980-2026 DWS 1,2 plat,dubbel kader 24x18 nieuw
houtschool 2000-2026 DW 1,2 lessenaar,monitor latten 18x16 hout
""",
    "bestuur": """
schepenhuis 1400-1800 DS 2,3 K,H plein 11x15 stad
stadhuis 1630-1900 S 2,3,4 H,mansarde zuil 24x16 stad
rechthuis 1750-1930 DS 2,3 schild,H boog 17x13 stad
gemeentezaal 1830-1940 D 1,2 K,H lijst 14x11 dorp
volkshuis 1890-1960 DWS 1,2 zadel,K portaal 17x15 dorp
wijkcentrum 1950-1990 DW 1,2 plat,asym band 20x14 nieuw
stadskantoor 1970-2010 WS 3,4,6 plat portiek 29x17 nieuw
publiekshal 1995-2026 DWS 2,3 plat,monitor glasband 22x19 hout
""",
    "zorg": """
gasthuis 1500-1890 DS 1,2 H,K plein 17x13 stad
doktersvilla 1780-1940 DW 2 H,schild erker 13x11 dorp
sanatorium 1850-1955 BD 2,3,4 K,H veranda 27x14 stad
ziekenpaviljoen 1900-1965 WS 3,4 schild,plat lijst 32x15 stad
verpleeghuis 1950-1980 DW 2,3,4 plat,zadel band 26x14 nieuw
ziekenhuisvleugel 1965-2026 WS 5,7,9 plat paneel 38x20 metaal
praktijk 1980-2026 DW 1,2 K,lessenaar kader 14x13 nieuw
woonzorg 1995-2026 DWS 3,4,5 plat,schild balkon 22x16 nieuw
""",
    "sport": """
turnzaal 1850-1935 DS 1 K,H boog 12x22 stad
clubgebouw 1890-1960 BD 1,2 K,schild luifel 14x9 dorp
zwembadhal 1915-1970 WS 1 boog,monitor band 21x37 stad
gymzaal 1945-1980 DW 1 zadel,plat paneel 14x25 nieuw
teamsporthal 1960-2000 DW 1 afgeknot,plat band 26x44 nieuw
tennishal 1970-2026 BDW 1 boog,dubbel ventilatie 34x52 metaal
wijkarena 1990-2026 WS 1,2 plat,monitor kader 31x42 metaal
houtspanten 2000-2026 DW 1 lessenaar,zadel latten 22x38 hout
""",
    "brandweer": """
spuithuis 1680-1900 D 1 K,H boog 4x7 dorp
wagenhuis 1800-1930 DS 1,2 K,zadel kruis 8x10 stad
stadskazerne 1860-1940 S 2,3 H,mansarde boog 17x15 stad
vrijwilligerspost 1910-1960 BD 1 K,schild schuif 9x12 dorp
uitrukpost 1945-1980 DW 1,2 zadel,plat rolpoort 11x15 nieuw
kazernerij 1965-1995 WS 1,2 plat,afgeknot band 21x16 nieuw
regiopost 1985-2026 DW 1,2 lessenaar,plat paneel 16x18 metaal
hoofdkazerne 2000-2026 WS 2,3 plat,monitor kader 27x21 stad
""",
    "station": """
haltehuis 1830-1910 BD 1 K land 8x7 dorp
dorpsstation 1840-1920 BD 1,2 K,H spek 15x9 dorp
hoofdstation 1850-1930 S 2,3,4 mansarde,H boog 36x18 stad
grensstation 1870-1940 DS 2,3 H,schild zuil 24x13 stad
buurtspoor 1900-1960 BDW 1,2 zadel,K luifel 12x8 hout
perronhal 1945-1985 DWS 1,2 vlinder,plat band 20x11 nieuw
voorstadhalte 1970-2010 WS 1 boog,lessenaar kader 17x9 metaal
overstapstation 1990-2026 WS 1,2,3 plat,dubbel glasband 30x16 metaal
""",
    "klooster": """
kloosterpoort 1100-1650 BD 2 K,H boog 12x10 erf
refter 1150-1750 BD 1,2 zadel,K kruisraam 20x10 erf
abdijvleugel 1200-1850 BD 2,3 H,K arcade 32x14 dorp
priorij 1350-1800 BD 2 K,wolf land 14x13 dorp
stadsklooster 1500-1920 DS 2,3,4 H,mansarde lijst 23x15 stad
convent 1680-1950 DW 2,3 schild,H zuil 26x14 stad
internaat 1850-1960 DW 3,4 zadel,H portiek 30x13 dorp
retraitehuis 1945-2026 BD 1,2 K,plat sober 16x11 nieuw
""",
    "kerk": """
zaalkerk 900-1480 BD 1 K,zadel romaans 10x20 erf
parochie 1070-1790 DWS 1 zadel,K toren 14x29 dorp
kruiskerk 1200-1690 DS 1 zadel,H naald 18x36 stad
kloosterkerk 1250-1810 BD 1 K,schild klein 12x32 erf
marktkerk 1490-1950 DS 1 H,zadel toren 16x33 stad
preekkerk 1630-1930 DW 1 schild,piramide lantaarn 15x18 dorp
neostijl 1820-1950 DWS 1 zadel,K spitskrans 15x34 dorp
wijkkerk 1945-2026 DW 1 asym,lessenaar vrijstaand 17x22 nieuw
""",
    "kapel": """
wegkapel 1050-1840 B 1 K,zadel klokgevel 3.4x5 erf
kluiskapel 1150-1780 BD 1 zadel,K romaans 5x8 erf
hofkapel 1250-1880 DS 1 K,H klein 6x12 stad
bedevaartskapel 1400-1930 BD 1 zadel,schild toren 7x13 dorp
landgoedkapel 1650-1925 B 1 schild,piramide lantaarn 5.5x7 dorp
buurtkapel 1800-1950 DW 1 K,zadel dakruiter 6.5x11 dorp
gedenkkapel 1890-1980 BDW 1 H,K klokkenwand 4x6 stad
stilteruimte 1950-2026 DWS 1 lessenaar,plat klein 7x9 nieuw
""",
    "kathedraal": """
bisschopskerk 850-1360 DS 1 K,zadel romaans 19x43 erf
westwerk 1000-1490 S 1 zadel,H dubbelspits 25x54 dorp
domkerk 1130-1630 S 1 zadel,K toren 27x62 stad
hoogkoor 1200-1580 S 1 zadel,H naald 30x77 stad
hallenkerk 1270-1780 DS 1 dubbel,zadel spitskrans 28x52 dorp
basilicadom 1500-1900 S 1 schild,H lantaarn 28x57 stad
neogotiek 1800-1950 S 1 zadel,K dubbelspits 23x60 dorp
nieuwedom 1945-2026 WS 1 asym,afgeknot vrijstaand 26x46 nieuw
""",
}


def uitbreiding(ontwerp):
    """Maakt van elke familie een ontwerp per streek, door de algemene woorden (dorp, stad, kap) in te vullen met het
    profiel van die streek."""
    for gebruik, tekst in FAMILIES.items():
        for regel in tekst.strip().splitlines():
            naam, tijd, plek, lagen, vormen, aanzicht, maat, basis = regel.split()
            vanaf, tot = map(int, tijd.split('-'))
            w, d = map(float, maat.split('x'))
            for zone, p in PROFIEL.items():
                kappen = {'K': p.kap, 'H': p.heren}
                daken = tuple(dict.fromkeys(kappen.get(k, k) for k in vormen.split(',')))
                gevel = getattr(p, aanzicht, aanzicht)
                muur = {'hout': 'delen', 'metaal': 'zink'}.get(basis, getattr(p, basis, None))
                pan = 'zink' if basis == 'metaal' or vanaf >= 1980 and basis == 'hout' else p.pannen
                if zone == 'alpen' and (vanaf >= 1930 or basis == 'stad'):
                    pan = 'hollepan'
                if zone == 'frans' and basis in ('dorp', 'erf'):
                    pan = 'romana'
                # Kleine lokale maatvariatie verandert het aantal traveeën, niet de echte kaart.
                breedte = w * (0.50 + p.travee / 5.2)
                diepte = d * p.diepte
                maten = (
                    (round(breedte, 2), round(diepte, 2)),
                    (round(breedte * (1.12 if gebruik == 'rij' else 1.32), 2), round(diepte * 1.14, 2)),
                )
                yield ontwerp(
                    f'{zone}_{gebruik}_{naam}',
                    zone,
                    gebruik,
                    vanaf,
                    tot,
                    plek,
                    tuple(map(int, lagen.split(','))),
                    daken,
                    gevel,
                    muur,
                    pan,
                    naam,
                    maten,
                )
