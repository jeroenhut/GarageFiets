"""Modellen voor Europese gebouwen. De bouwer kiest een ontwerp en past het aan de echte omtrek aan.

Per regel: naam, gebruik, bouwjaren, voorkeursomgeving, lagen, kappen, gevel, wand, dakbedekking.
B = buiten, D = dorp, W = woonwijk, S = stad. De jaren zijn ontwerpkeuzes, geen historische datering.
Eén bron voor zowel de spelwereld als de losse GLB's. Geen bestanden per model laden tijdens een rit.
"""

from __future__ import annotations

import math
from collections import defaultdict
from dataclasses import dataclass

import numpy as np

from . import europa, streekboek, streken, pandvorm

# De korte streekaanduiding volgt de zones van europa.region, ook langs een grens.
STREKEN = tuple(streekboek.PROFIEL)
BASIS = {
    'laagland': """
dijkhuis vrij 1600-1920 BD 1,2 zadel,wolf luik handvorm hollepan
veenarbeider vrij 1830-1940 BD 1 zadel,gebroken sober turf hollepan
notariswoning vrij 1780-1925 DW 2,3 schild,mansarde lijst handvorm lei
tuindorp vrij 1910-1945 DW 1,2 wolf,gebroken erker klinker hollepan
rietvilla vrij 1915-1970 BDW 1,2 wolf,schild veranda handvorm shingle
polderhuis vrij 1946-1979 BDW 1,2 zadel,asym band geel hollepan
splitniveau vrij 1965-1995 DW 1,2 asym,lessenaar paneel klinker lei
schuurwoning vrij 2000-2099 BDW 1,2 zadel,asym latten delen zink
trapgevel rij 1550-1800 DS 2,3,4 zadel trap handvorm hollepan
halsgevel rij 1640-1870 DS 2,3,4 zadel hals turf hollepan
pakhuis rij 1650-1920 DS 2,3,4 zadel,gebroken hijs klinker hollepan
grachtenpand rij 1710-1900 DS 2,3,4 schild,mansarde lijst turf lei
hofjeswoning rij 1600-1900 DWS 1,2 zadel,wolf luik handvorm hollepan
stadssingel rij 1870-1921 WS 2,3 mansarde,plat spek geel lei
jaren30_hoek rij 1920-1946 DW 2,3 zadel,schild erker klinker hollepan
tuinpad rij 1910-1955 DW 1,2 zadel,gebroken sober turf hollepan
doorzon rij 1950-1975 DWS 2 zadel,plat band geel hollepan
bloemkoolwijk rij 1968-1990 DW 2,3 asym,lessenaar paneel turf hollepan
vinex rij 1992-2015 DW 2,3 zadel,lessenaar kader geel lei
kadeblok flat 1890-1946 WS 3,4,5 schild,mansarde spek klinker lei
portieketage flat 1946-1973 DWS 3,4,5 zadel,plat portiek geel hollepan
galerijschijf flat 1962-1990 WS 4,6,8,10 plat galerij crepi zink
kop_hals boerderij 1650-1935 B 1,2 wolf,schild luik handvorm hollepan
drentse_deel boerderij 1550-1940 BD 1 wolf,zadel baander klinker shingle
stolp boerderij 1610-1940 B 1 piramide baander turf shingle
langgevel boerderij 1730-1950 BD 1,2 wolf,zadel baander handvorm hollepan
westerkwartier schuur 1660-1960 BD 1 zadel,wolf kruis delen hollepan
dorpswinkel winkel 1800-1945 DS 1,2,3 zadel,gebroken luifel handvorm hollepan
raadhuis bestuur 1570-1920 DS 2,3 schild,zadel trap klinker lei
wierdekerk kerk 1000-1580 BD 1 zadel zadeltoren handvorm lei
hervormd kerk 1500-1920 DWS 1 zadel,schild naald klinker lei
waterstaat kerk 1800-1910 DS 1 schild,zadel lantaarn geel lei
veldkapel kapel 1250-1970 BD 1 zadel,gebroken klokgevel handvorm hollepan
""",
    'noordzee': """
geesthuis vrij 1520-1900 BD 1,2 wolf,zadel luik klinker hollepan
friesenhaus vrij 1730-1940 BD 1,2 wolf,schild portaal kalkwit shingle
kapiteinshuis vrij 1810-1930 DW 2 schild,gebroken lijst turf lei
kustvilla vrij 1890-1950 DW 2,3 wolf,schild veranda kalkwit hollepan
giebelsiedlung vrij 1930-1970 BDW 1,2 zadel,wolf sober klinker hollepan
noordduits vrij 1965-2000 DW 1,2 wolf,asym paneel klinker hollepan
kustkubus vrij 1995-2099 BDW 1,2 zadel,plat kader geel zink
hanzegevel rij 1380-1820 DS 2,3,4 zadel trap turf hollepan
havenfront rij 1700-1920 DS 2,3,4 zadel,gebroken hijs klinker hollepan
bremer_rij rij 1860-1935 WS 2,3 mansarde,zadel spek kalkwit lei
fischerviertel rij 1750-1945 DW 1,2 zadel,wolf luik handvorm hollepan
gartenstadt rij 1910-1960 DW 1,2 zadel,schild portaal klinker hollepan
werfwijk rij 1950-1980 DW 2 zadel,plat band geel hollepan
baksteengalerij flat 1920-1980 WS 3,4,5 schild,plat portiek klinker hollepan
hallenhaus boerderij 1450-1940 B 1,2 wolf,zadel vakwerk handvorm shingle
gulfhof boerderij 1680-1950 BD 1,2 wolf,schild baander klinker hollepan
haubarg boerderij 1650-1940 B 1,2 piramide baander kalkwit shingle
kustloods stal 1740-1970 BD 1 zadel,wolf kruis rabat hollepan
kontor kantoor 1820-1940 S 3,4,5 schild,mansarde spek turf lei
friesenkerk kerk 1100-1670 BD 1 zadel zadeltoren klinker hollepan
hanzekerk kerk 1200-1930 DS 1 zadel naald turf lei
havenkapel kapel 1620-1950 BD 1 zadel,wolf dakruiter kalkwit hollepan
""",
    'midden': """
fachwerkhuis vrij 1300-1900 BD 1,2,3 zadel,wolf vakwerk kalkwit hollepan
eifelhuis vrij 1650-1930 BD 1,2 wolf,zadel luik breuksteen lei
weingut vrij 1750-1930 BD 2,3 schild,gebroken boog pleister hollepan
landhaus vrij 1890-1955 BDW 1,2 wolf,schild veranda kalkwit hollepan
siedlung vrij 1920-1965 DW 1,2 zadel,wolf portaal kalkwit hollepan
balkonhaus vrij 1960-1995 BDW 1,2,3 zadel,asym houtbalkon crepi hollepan
bauhaus vrij 1920-1940 W 1,2 plat band kalkwit zink
stadthaus vrij 1996-2099 DW 2,3 piramide,plat kader kalkwit lei
altstadt rij 1300-1860 DS 2,3,4 zadel,wolf vakwerk kalkwit hollepan
marktgevel rij 1590-1910 DS 2,3 zadel,gebroken luik pleister lei
grunderzeit rij 1850-1925 WS 3,4,5 mansarde,schild spek zandsteen lei
bergarbeiter rij 1860-1950 DW 1,2 zadel,wolf sober klinker hollepan
reihenhaus rij 1945-1980 DW 2 zadel,asym portaal crepi hollepan
wohnblock flat 1890-1945 WS 3,4,5 mansarde,schild lijst kalkwit hollepan
zeilenbau flat 1946-1980 WS 3,4,5,6 zadel,plat portiek crepi lei
schwarzwald boerderij 1450-1920 B 1,2 wolf,schild houtbalkon lariks shingle
westfalen boerderij 1550-1930 BD 1,2 wolf,zadel vakwerk kalkwit hollepan
weinscheune schuur 1500-1960 BD 1,2 zadel,gebroken kruis eiken hollepan
gasthof hotel 1640-1945 BDW 2,3,4 zadel,wolf vakwerk pleister hollepan
fachwerkladen winkel 1460-1900 DS 2,3,4 zadel,wolf vakwerk kalkwit lei
rathaus bestuur 1480-1900 DS 2,3,4 schild,wolf vakwerk kalkwit lei
dorfkirche kerk 1040-1900 BD 1 zadel,wolf naald zandsteen lei
barockkirche kerk 1580-1890 DWS 1 zadel,schild ui pleister zink
wegekapelle kapel 1150-1920 BD 1 zadel,schild dakruiter kalkwit hollepan
""",
    'brits': """
croft vrij 1550-1925 B 1 zadel,wolf sober kalkwit lei
cotswold vrij 1550-1910 BD 1,2 zadel,wolf kruisraam kalk lei
tudor vrij 1450-1700 BD 2,3 zadel,gebroken vakwerk kalkwit hollepan
georgian_villa vrij 1710-1850 DW 2,3 schild,zadel zuil handvorm lei
victorian_villa vrij 1835-1915 DW 2,3 schild,zadel erker klinker lei
arts_crafts vrij 1890-1940 DW 1,2 wolf,zadel vakwerk pleister hollepan
suburban_semi vrij 1920-1960 W 2 schild,zadel erker handvorm hollepan
estate_house vrij 1960-1998 DW 1,2 zadel,asym paneel geel hollepan
georgian_square rij 1710-1850 S 3,4,5 schild,plat zuil turf lei
mill_terrace rij 1790-1915 DWS 2,3 zadel,asym sober klinker lei
bay_terrace rij 1840-1936 WS 2,3 zadel,schild erker handvorm lei
tenement flat 1800-1930 S 3,4,5 zadel,schild spek zandsteen lei
mews rij 1750-1940 DS 1,2 zadel,lessenaar hijs geel lei
council_estate rij 1920-1975 DW 2 zadel,schild portaal klinker hollepan
docklands flat 1980-2099 S 4,5,6,8 plat,dubbel balkon turf zink
longhouse boerderij 1500-1920 B 1,2 zadel,wolf baander breuksteen lei
manor boerderij 1640-1940 BD 2,3 schild,zadel kruisraam zandsteen lei
tythe_barn stal 1420-1930 BD 1 zadel,gebroken kruis delen shingle
public_house horeca 1640-1955 DS 2,3 zadel,schild luifel kalkwit lei
high_street winkel 1780-1940 DWS 2,3,4 zadel,plat lijst klinker lei
parish kerk 1030-1930 BD 1 zadel kantelen graniet lei
minster kerk 1150-1880 DS 1 zadel naald zandsteen lei
village_chapel kapel 1580-1930 BD 1 zadel,wolf klokgevel breuksteen lei
""",
    'frans': """
ardennais vrij 1500-1935 BD 1,2 zadel,wolf luik breuksteen lei
maison_maitre vrij 1690-1920 BDW 2,3 schild,mansarde lijst kalk lei
champenoise vrij 1530-1850 BD 1,2 zadel,wolf vakwerk kalkwit hollepan
bourgogne vrij 1750-1940 BD 1,2 schild,zadel luik kalk hollepan
pavillon vrij 1920-1965 DW 1,2 wolf,schild spek handvorm hollepan
lotissement vrij 1965-2000 DW 1,2 zadel,schild luik crepi hollepan
centre_bourg rij 1550-1900 DS 2,3,4 zadel,mansarde luik kalk lei
faubourg rij 1780-1930 DS 2,3,4 zadel,schild lijst kalkwit hollepan
coron rij 1840-1945 DW 1,2 zadel,gebroken sober turf hollepan
haussmann flat 1830-1930 S 4,5,6 mansarde,schild fransbalkon kalk zink
reconstruction flat 1945-1970 WS 3,4,5 schild,plat band kalkwit lei
ferme_lorraine boerderij 1590-1940 BD 1,2 zadel,wolf baander breuksteen hollepan
ferme_carre boerderij 1680-1940 B 2,3 schild,mansarde luik kalk lei
grange stal 1580-1960 BD 1 zadel,wolf boog breuksteen hollepan
boulangerie winkel 1700-1940 DS 2,3,4 zadel,mansarde luifel kalk lei
mairie bestuur 1660-1940 DS 2,3 schild,mansarde zuil kalk lei
eglise_romane kerk 950-1550 BD 1 zadel,schild romaans kalk hollepan
eglise_gothique kerk 1150-1920 DWS 1 zadel naald zandsteen lei
chapelle kapel 1100-1920 BD 1 zadel,schild klokgevel breuksteen lei
""",
    'atlantisch': """
longere vrij 1450-1920 BD 1,2 zadel,wolf luik graniet lei
colombages vrij 1400-1880 BD 1,2 zadel,wolf vakwerk kalkwit shingle
malouiniere vrij 1690-1850 BD 2,3 schild,mansarde spek graniet lei
belle_epoque vrij 1870-1930 DW 2,3 wolf,schild veranda kalkwit lei
neo_breton vrij 1940-2000 DW 1,2 zadel,wolf luik kalkwit lei
maison_pecheur rij 1640-1920 DS 1,2 zadel,mansarde luik kalkwit lei
quai rij 1750-1930 DS 2,3,4 zadel,schild spek graniet lei
port_reconstruit flat 1946-1985 WS 3,4,5 zadel,plat band crepi lei
bocage boerderij 1620-1940 B 1,2 zadel,wolf baander graniet lei
cidrerie schuur 1600-1950 BD 1,2 zadel,wolf kruis delen lei
pension_mer hotel 1850-1930 DS 2,3,4 mansarde,schild fransbalkon kalkwit lei
clocher kerk 1150-1900 D 1 zadel naald graniet lei
enclos kerk 1450-1930 DS 1 zadel kantelen graniet lei
pardon kapel 1200-1950 BD 1 zadel klokgevel graniet lei
""",
    'alpen': """
walser vrij 1350-1900 BD 1,2 zadel,asym houtbalkon lariks lei
oberland vrij 1610-1940 BD 2,3 zadel,wolf chalet kalkwit shingle
engadin vrij 1610-1910 BD 2,3 zadel,schild boog pleister lei
chalet vrij 1860-1980 BDW 2,3 zadel,asym chalet kalkwit hollepan
berghuis vrij 1970-2099 BDW 1,2,3 zadel,lessenaar latten lariks zink
marktgasse rij 1400-1930 DS 2,3,4 zadel,wolf luik pleister lei
laubengasse rij 1500-1900 DS 2,3,4 zadel,schild arcade kalkwit hollepan
kuuroord flat 1940-2000 DW 3,4,5 zadel,asym houtbalkon kalkwit lei
berghotel hotel 1800-1960 BD 3,4,5 zadel,wolf chalet kalkwit shingle
skilodge hotel 1960-2099 DW 3,4,5 zadel,plat balkon lariks zink
alm boerderij 1460-1950 B 1,2 zadel,wolf chalet breuksteen shingle
tirolerhof boerderij 1620-1960 BD 2,3 zadel,wolf houtbalkon kalkwit hollepan
stadl stal 1440-1990 B 1 zadel,asym kruis lariks shingle
speicher schuur 1500-1950 BD 1,2 zadel,asym kruis eiken lei
bergkerk kerk 1140-1870 BD 1 zadel naald kalkwit shingle
zwiebelkerk kerk 1520-1930 DS 1 zadel,schild ui kalkwit zink
bergkapel kapel 1240-1980 B 1 zadel,wolf dakruiter kalkwit lei
""",
    'mediterraan': """
casa_lago vrij 1600-1940 BD 2,3,4 schild,zadel luik pleister romana
casa_pietra vrij 1420-1900 BD 1,2,3 zadel,asym sober breuksteen lei
villa_lariana vrij 1730-1930 DW 2,3 schild,piramide zuil kalkwit romana
villa_liberty vrij 1890-1940 DW 2,3 schild,gebroken fransbalkon pleister romana
villetta vrij 1950-1995 DW 1,2 schild,zadel balkon crepi romana
villa_bianca vrij 1990-2099 BDW 1,2 plat,lessenaar pergola kalkwit zink
borgo rij 1280-1900 DS 2,3,4 zadel,asym luik breuksteen romana
portico rij 1450-1920 DS 2,3,4 schild,zadel arcade pleister romana
lungolago rij 1640-1945 DS 2,3,4 zadel,schild fransbalkon pleister romana
palazzo flat 1490-1930 S 3,4,5 schild,zadel lijst kalk romana
condominio flat 1946-1995 DWS 3,4,5,6 schild,plat balkon pleister romana
cascina boerderij 1530-1940 BD 1,2,3 zadel,schild arcade handvorm romana
rustico boerderij 1380-1940 B 1,2 zadel,asym houtbalkon breuksteen lei
fienile stal 1580-1960 B 1,2 zadel,asym kruis breuksteen romana
trattoria horeca 1560-1960 DS 1,2,3 zadel,schild luifel pleister romana
albergo hotel 1750-1970 DS 3,4,5 schild,zadel fransbalkon kalkwit romana
pieve kerk 900-1560 BD 1 zadel romaans breuksteen romana
chiesa kerk 1420-1950 DS 1 zadel,schild campanile pleister romana
cappella kapel 1160-1980 BD 1 zadel,schild klokgevel kalkwit romana
""",
    'iberisch': """
finca vrij 1540-1950 B 1,2 zadel,schild luik zandsteen romana
quinta vrij 1650-1960 BD 2,3 schild,piramide boog kalkwit romana
casa_blanca vrij 1750-1960 BD 1,2 plat,zadel luik kalkwit romana
chalet_sur vrij 1960-2099 DW 1,2 schild,plat pergola kalkwit romana
pueblo rij 1500-1940 DS 1,2,3 zadel,plat fransbalkon kalkwit romana
plaza rij 1570-1920 DS 2,3,4 zadel,schild arcade zandsteen romana
mirador rij 1760-1950 DS 2,3,4 schild,zadel erker pleister romana
ensanche flat 1860-1940 S 3,4,5,6 plat,schild fransbalkon kalk romana
bloque flat 1950-2000 WS 3,4,6,8 plat,zadel balkon handvorm romana
masia boerderij 1400-1930 B 2,3 zadel,asym boog breuksteen romana
cortijo boerderij 1580-1950 BD 1,2 zadel,schild arcade kalkwit romana
bodega stal 1690-1965 B 1 zadel,dubbel boog handvorm romana
meson horeca 1750-1960 DS 1,2,3 zadel,schild luifel kalkwit romana
iglesia kerk 1060-1770 BD 1 zadel romaans zandsteen romana
parroquia kerk 1580-1950 DS 1 zadel,schild campanile kalkwit romana
ermita kapel 1100-1950 BD 1 zadel klokgevel kalkwit romana
""",
}

# Deze typen komen ook buiten één karakteristieke streek voor.
GEMEEN = """
tuinbungalow vrij 1948-1985 BDW 1 schild,plat veranda geel hollepan
patio vrij 1965-1995 DW 1,2 plat,lessenaar kader crepi zink
serrewoning vrij 1978-2005 BDW 1,2 zadel,schild erker klinker hollepan
kubusvilla vrij 1996-2099 DW 1,2,3 plat,lessenaar kader kalkwit zink
bosvilla vrij 2004-2099 BD 1,2 asym,zadel latten lariks zink
passiefhuis vrij 2010-2099 BDW 1,2 zadel,lessenaar paneel kalkwit lei
arbeidersrij rij 1870-1949 DWS 1,2 zadel,gebroken sober handvorm hollepan
wederopbouw rij 1946-1969 DWS 2,3 zadel,schild portaal klinker hollepan
woonerven rij 1970-1994 DW 2,3 zadel,asym paneel geel hollepan
stadswoning rij 1986-2010 WS 2,3,4 plat,zadel band turf lei
loftwoning rij 2000-2099 DWS 2,3,4 plat,lessenaar kader handvorm zink
houtbouw rij 2010-2099 DW 2,3 zadel,asym latten lariks zink
bovenwoning flat 1800-1945 DWS 2,3,4 zadel,mansarde lijst handvorm lei
woonhof flat 1946-1975 DWS 3,4,5 zadel,plat portiek klinker hollepan
flattoren flat 1960-1995 WS 5,7,9,12,16 plat galerij crepi zink
woonpark flat 1980-2010 DWS 3,4,5,6 plat,schild balkon geel hollepan
stadsblok flat 1995-2099 WS 3,4,5,7 plat,lessenaar kader turf zink
woontoren flat 2000-2099 S 6,8,10,14,18,24 plat balkon kalkwit zink
boerenwoning boerderij 1940-1985 BD 1,2 zadel,wolf portaal klinker hollepan
erfwoning boerderij 1980-2099 B 1,2 zadel,asym latten handvorm zink
veldschuur schuur 1600-1975 BD 1 zadel,wolf kruis delen hollepan
tuinhuis schuur 1910-2099 DW 1 zadel,lessenaar kruis rabat shingle
berging schuur 1940-2099 WS 1 plat,lessenaar rolpoort klinker zink
garagebox garage 1920-1985 DW 1 zadel,plat rolpoort handvorm hollepan
garagehof garage 1960-2099 DWS 1 plat,lessenaar rolpoort crepi zink
koetshuis garage 1600-1930 DS 1,2 zadel,gebroken boog turf lei
dorsschuur stal 1550-1960 BD 1 zadel,gebroken kruis rabat hollepan
melkstal stal 1950-1995 B 1 zadel,dubbel ventilatie klinker lei
ligboxenstal stal 1985-2099 B 1 zadel,asym ventilatie delen zink
werktuigenloods stal 1975-2099 B 1 zadel,boog rolpoort zink zink
weverij hal 1790-1945 DWS 1,2,3 zaag,dubbel boog handvorm lei
fabriekshal hal 1880-1965 DWS 1,2 boog,zaag band klinker zink
distributie hal 1950-2099 BDW 1,2 plat,dubbel rolpoort zink zink
werkplaats hal 1930-2099 DW 1,2 zadel,lessenaar rolpoort crepi zink
hangar hal 1910-2099 B 1 boog,zadel rolpoort zink zink
winkelpand winkel 1640-1940 DS 1,2,3,4 zadel,mansarde luifel handvorm lei
winkelstrip winkel 1946-1990 DWS 1,2,3 plat,zadel band geel hollepan
winkelcentrum winkel 1985-2099 DWS 1,2,3 plat,lessenaar kader crepi zink
buurtmarkt supermarkt 1950-2000 DW 1,2 zadel,plat band handvorm hollepan
markthal supermarkt 1990-2099 DWS 1,2 plat,boog kader zink zink
herberg horeca 1550-1935 BD 1,2,3 zadel,schild luifel kalkwit hollepan
brasserie horeca 1830-1970 DS 1,2,3,4 zadel,mansarde fransbalkon kalk lei
paviljoen horeca 1950-2099 BDWS 1,2 plat,lessenaar pergola lariks zink
stadshotel hotel 1760-1945 DS 3,4,5 mansarde,schild fransbalkon kalk lei
parkhotel hotel 1940-2000 DW 2,3,4,5 schild,plat balkon crepi hollepan
zakenhotel hotel 1980-2099 WS 3,5,7,10 plat,lessenaar kader kalkwit zink
herenhuis kantoor 1710-1930 DS 2,3,4 mansarde,schild lijst handvorm lei
kantoortuin kantoor 1930-1985 WS 2,3,4,6 plat,zaag band crepi zink
zakenpark kantoor 1980-2099 DWS 2,3,4,5,7 plat,lessenaar glasband turf zink
kantoortoren kantoor 1960-2099 S 8,12,16,20,25 plat glasband zink zink
dorpsschool school 1620-1940 BD 1,2 zadel,schild spek handvorm hollepan
lyceum school 1820-1955 WS 2,3,4 schild,mansarde lijst klinker lei
schoolvleugel school 1945-1990 DWS 1,2,3 plat,lessenaar band geel zink
campus school 1986-2099 DWS 1,2,3,4 plat,dubbel kader kalkwit zink
oud_postkantoor bestuur 1650-1940 DS 2,3,4 mansarde,schild lijst kalk lei
stadskantoor bestuur 1940-2099 DWS 1,2,3,4,5 plat,lessenaar glasband kalkwit zink
kliniek zorg 1710-1940 DW 2,3,4 schild,zadel spek handvorm lei
ziekenhuis zorg 1940-2099 DWS 2,3,4,6,9 plat,lessenaar band crepi zink
sportzaal sport 1920-1975 DW 1,2 boog,zadel ventilatie handvorm zink
sporthal sport 1960-2099 DWS 1,2 plat,boog paneel zink zink
kazerne brandweer 1850-1960 DS 1,2 zadel,schild boog klinker hollepan
remise brandweer 1960-2099 DWS 1,2 plat,lessenaar rolpoort handvorm zink
stationsgebouw station 1820-1945 DS 1,2,3 zadel,schild spek klinker lei
stationhal station 1940-2099 DWS 1,2,3 boog,plat glasband crepi zink
abdij klooster 950-1950 BD 2,3,4 zadel,schild arcade kalk lei
parochiekerk kerk 1880-1960 DWS 1 zadel,schild naald klinker lei
wijkkerk kerk 1946-2099 DWS 1 asym,lessenaar,plat vrijstaand handvorm zink
basiliek kathedraal 900-1560 DS 1 zadel,schild romaans kalk romana
dom kathedraal 1150-1940 S 1 zadel dubbelspits zandsteen lei
kathedraal kathedraal 1850-2099 S 1 zadel,asym naald kalk lei
stiltekapel kapel 1930-2099 BDWS 1 zadel,lessenaar,asym dakruiter kalkwit zink
"""

# breedte en diepte van twee gangbare plattegronden (m). In de wereld komt de maat van de kaart.
MATEN = {
    'vrij': ((8, 10), (14, 10)),
    'rij': ((5.8, 11), (8.2, 14)),
    'flat': ((16, 14), (30, 14)),
    'boerderij': ((11, 22), (24, 14)),
    'schuur': ((4, 6), (9, 14)),
    'garage': ((4, 6), (15, 6)),
    'stal': ((12, 22), (21, 36)),
    'hal': ((20, 29), (42, 28)),
    'winkel': ((7, 12), (15, 14)),
    'supermarkt': ((22, 28), (40, 32)),
    'horeca': ((9, 13), (16, 11)),
    'hotel': ((16, 13), (26, 16)),
    'kantoor': ((15, 14), (28, 19)),
    'school': ((17, 12), (32, 16)),
    'bestuur': ((13, 14), (24, 16)),
    'zorg': ((19, 13), (32, 18)),
    'sport': ((18, 27), (34, 22)),
    'brandweer': ((13, 16), (24, 16)),
    'station': ((16, 10), (27, 13)),
    'klooster': ((22, 12), (35, 15)),
    'kerk': ((11, 22), (16, 32)),
    'kapel': ((5, 8), (8, 13)),
    'kathedraal': ((22, 48), (31, 62)),
}
# Kenmerkende verhoudingen, ook gebruikt om de brede of smalle uitvoering te kiezen.
GRONDVORM = {
    'stolp': ((13, 13), (18, 18)),
    'haubarg': ((16, 16), (22, 22)),
    'drentse_deel': ((10, 23), (14, 32)),
    'langgevel': ((19, 8), (31, 10)),
    'longhouse': ((16, 7), (25, 8)),
    'gulfhof': ((14, 28), (22, 42)),
    'bocage': ((15, 8), (23, 11)),
    'cortijo': ((16, 16), (28, 19)),
    'croft': ((10, 6), (15, 7)),
    'bosvilla': ((10, 9), (16, 12)),
    'havenfront': ((7, 15), (10.5, 17)),
    'fischerviertel': ((6.4, 8), (8, 9)),
    'doorzon': ((5.4, 9), (6.4, 10)),
    'woonhof': ((19, 11), (34, 15)),
    'westerkwartier': ((6, 9), (12, 17)),
    'weinscheune': ((7, 11), (10, 18)),
    'dorfkirche': ((12, 25), (17, 34)),
    'minster': ((15, 36), (21, 44)),
    'clocher': ((9, 18), (14, 30)),
    'parroquia': ((10, 23), (18, 30)),
    'havenkapel': ((4.8, 7.2), (6.4, 11)),
    'longere': ((14, 7), (21, 9)),
    'maison_maitre': ((13, 10), (19, 13)),
    'kustkubus': ((8, 8), (12, 12)),
    'stadthaus': ((9, 10), (12.5, 12)),
    'zeilenbau': ((22, 10), (42, 12)),
    'kustloods': ((9, 17), (14, 26)),
    'tythe_barn': ((12, 28), (16, 41)),
    'fienile': ((9, 14), (12, 19)),
    'champenoise': ((10, 8), (16, 9)),
    'colombages': ((7, 9), (15, 8)),
    'coron': ((5, 8), (6.5, 10)),
    'docklands': ((13, 18), (24, 17)),
    'bloque': ((18, 11), (38, 13)),
    'bodega': ((17, 26), (31, 45)),
    'boulangerie': ((6, 10), (11, 12)),
    'laubengasse': ((9, 15), (12, 18)),
    'chalet_sur': ((9, 12), (15, 11)),
    'woontoren': ((18, 18), (25, 25)),
    'kantoortoren': ((17, 19), (23, 27)),
    'berging': ((3, 4), (8, 5)),
    'garagehof': ((10, 6), (22, 6)),
    'buurtmarkt': ((12, 17), (23, 20)),
    'kop_hals': ((9, 17), (13, 27)),
    'arbeidersrij': ((5, 9), (6, 11)),
    'galerijschijf': ((26, 12), (51, 14)),
    'trapgevel': ((5.2, 12), (7.7, 18)),
    'pakhuis': ((6.4, 16), (9, 20)),
}
GEBED = ('kerk', 'kapel', 'kathedraal')
BEDRIJF = ('hal', 'stal', 'garage', 'schuur', 'brandweer', 'sport', 'supermarkt')
PLAATS = dict(B="buitengebied", D="dorp", W="woonwijk", S="stad")


@dataclass(frozen=True)
class Ontwerp:
    """Eén gebouwontwerp uit het bouwboek: voor welke streek, welk gebruik, welke jaren en welke plek het past, en hoe
    gevel, muur en dak eruitzien."""

    naam: str
    streek: str
    gebruik: str
    vanaf: int
    tot: int
    plek: str
    lagen: tuple[int, ...]
    daken: tuple[str, ...]
    gevel: str
    muur: str
    pan: str
    familie: str = ""
    referentie: tuple = ()

    def maten(self, breed):
        if self.referentie:
            return self.referentie[breed]
        return GRONDVORM.get(self.naam, MATEN[self.gebruik])[breed]

    def voorbeeld(self):
        return self.lagen[len(self.lagen) // 2], self.daken[0], europa.key(self.familie, 'kavel') % 3 == 0

    def code(self, lagen, dak, breed):
        return f"{self.naam}-{lagen}-{dak}-{'breed' if breed else 'smal'}"


def ontwerpen():
    """Leest alle ontwerpen uit de tabellen hierboven, plus de families uit streekboek.py."""
    for streek, bron in [*BASIS.items(), ('alle', GEMEEN)]:
        for s in bron.strip().splitlines():
            naam, gebruik, jaren, plek, lagen, daken, gevel, muur, pan = s.split()
            lo, hi = map(int, jaren.split('-'))
            yield Ontwerp(
                naam,
                streek,
                gebruik,
                lo,
                hi,
                plek,
                tuple(map(int, lagen.split(','))),
                tuple(daken.split(',')),
                gevel,
                muur,
                pan,
            )

    yield from streekboek.uitbreiding(Ontwerp)


BOEK = tuple(ontwerpen())
INDEX = defaultdict(list)
AFMETING = {}
for ontwerp in BOEK:
    INDEX[ontwerp.streek, ontwerp.gebruik].append(ontwerp)
    maten = (ontwerp.maten(0), ontwerp.maten(1))
    AFMETING[ontwerp] = (
        math.sqrt(math.prod(maten[0]) * math.prod(maten[1])),
        tuple(min(b, d) / max(b, d) for b, d in maten),
    )

FUNCTIE = {
    'horeca': 'horeca',
    'winkel': 'winkel',
    'school': 'school',
    'kinderopvang': 'school',
    'zorg': 'zorg',
    'ziekenhuis': 'zorg',
    'gemeentehuis': 'bestuur',
    'bibliotheek': 'bestuur',
    'museum': 'bestuur',
    'theater': 'bestuur',
    'politie': 'bestuur',
    'dorpshuis': 'bestuur',
    'brandweer': 'brandweer',
    'station': 'station',
    'kantoor': 'kantoor',
    'garage': 'garage',
    'sporthal': 'sport',
    'supermarkt': 'supermarkt',
    'bouwmarkt': 'supermarkt',
    'hotel': 'hotel',
}
GEBOUW = {
    'school': 'school',
    'kindergarten': 'school',
    'university': 'school',
    'college': 'school',
    'hospital': 'zorg',
    'civic': 'bestuur',
    'townhall': 'bestuur',
    'government': 'bestuur',
    'public': 'bestuur',
    'fire_station': 'brandweer',
    'train_station': 'station',
    'office': 'kantoor',
    'commercial': 'kantoor',
    'hotel': 'hotel',
    'monastery': 'klooster',
    'supermarket': 'supermarkt',
    'retail': 'winkel',
    'kiosk': 'winkel',
    'sports_hall': 'sport',
    'sports_centre': 'sport',
    'apartments': 'flat',
    'dormitory': 'flat',
    'terrace': 'rij',
    'terraced_house': 'rij',
    'semidetached_house': 'rij',
    'semi': 'rij',
    'farm': 'boerderij',
    'farmhouse': 'boerderij',
    'barn': 'stal',
    'stable': 'stal',
    'cowshed': 'stal',
    'sty': 'stal',
    'shed': 'schuur',
    'hut': 'schuur',
    'garages': 'garage',
    'garage': 'garage',
    'warehouse': 'hal',
    'industrial': 'hal',
    'factory': 'hal',
    'hangar': 'hal',
    'manufacture': 'hal',
    'works': 'hal',
}
KAP = {
    'gabled': 'zadel',
    'gable': 'zadel',
    'hip': 'schild',
    'hipped': 'schild',
    'pyramidal': 'piramide',
    'half-hipped': 'wolf',
    'half_hipped': 'wolf',
    'mansard': 'mansarde',
    'gambrel': 'gebroken',
    'skillion': 'lessenaar',
    'shed': 'lessenaar',
    'flat': 'plat',
    'round': 'boog',
    'barrel': 'boog',
    'sawtooth': 'zaag',
    'saltbox': 'asym',
    'butterfly': 'vlinder',
    'double_gabled': 'dubbel',
    'monitor': 'monitor',
    'truncated_gable': 'afgeknot',
}


def maat(x):
    return pandvorm.meters(x) or None


def burcht(t):
    """Kasteel, slot, paleis of landhuis. Tot 15.12 werd een kasteel op zijn oppervlak een fabriekshal."""
    if t.get('building') in ('church', 'cathedral', 'chapel', 'ruins', 'tower') or t.get('ruins') == 'yes':
        return False
    return (
        t.get('building') in ('castle', 'palace', 'manor')
        or t.get('historic') in ('castle', 'palace', 'manor', 'monastery')
        or bool(t.get('castle_type'))
    )


def gebruik(t, heel, wat, vast, opp, lagen):
    """Waarvoor wordt dit gebouw gebruikt? Bepaalt uit welke groep ontwerpen we kiezen. Eerst wat de kaart zegt, daarna
    oppervlak, lagen en of het aan de buren vastzit (`vast`). None: geen ontwerp, dan maakt bijzonder.py de vorm."""
    b = t.get('building', 'yes')
    if burcht(t) and opp > 30:
        return 'klooster'
    if b in ('cathedral', 'basilica'):
        return 'kathedraal'
    if b in ('chapel', 'church', 'monastery'):
        return {'chapel': 'kapel', 'church': 'kerk', 'monastery': 'klooster'}[b]
    if b in ('mosque', 'synagogue', 'temple'):
        return None
    if t.get('amenity') == 'place_of_worship' and t.get('religion') == 'christian':
        return 'kapel' if opp < 85 else 'kerk'
    if (
        b
        in (
            'greenhouse',
            'roof',
            'carport',
            'construction',
            'ruins',
            'tower',
            'bridge',
            'bunker',
            'silo',
            'tank',
            'tent',
        )
        or t.get('amenity') == 'place_of_worship'
    ):
        return None
    if heel in FUNCTIE:
        return FUNCTIE[heel]
    if t.get('amenity') in ('cafe', 'bar', 'pub', 'restaurant', 'fast_food', 'biergarten', 'ice_cream'):
        return 'horeca'
    if t.get('shop') and t['shop'] not in ('no', 'vacant'):
        return 'supermarkt' if t['shop'] in ('supermarket', 'doityourself') else 'winkel'
    if t.get('railway') == 'station':
        return 'station'
    if t.get('tourism') in ('hotel', 'hostel', 'motel', 'guest_house'):
        return 'hotel'
    if t.get('amenity') in GEBOUW:
        return GEBOUW[t['amenity']]
    if b in GEBOUW:
        return GEBOUW[b]
    if b in ('detached', 'bungalow', 'cabin', 'villa', 'chalet'):
        return 'vrij'
    if b in ('residential', 'yes') and (lagen or 0) >= 4 and opp > 120:
        return 'flat'
    if b in ('house', 'residential') and not vast and wat == 'schuur':
        return 'vrij'
    if b in ('house', 'residential') and vast:
        return 'rij'
    if wat in MATEN:
        return wat
    if b in ('yes', 'house', 'residential'):
        return 'rij' if vast else 'vrij'


@dataclass(frozen=True)
class Plan:
    """Het gekozen ontwerp voor één gebouw, met de maten van die plek. Gevels, dak en model lezen allemaal dit plan,
    zodat ze bij elkaar passen."""

    ontwerp: Ontwerp
    lagen: int
    dak: str
    breed: bool
    goot: float
    stijging: float
    jaar: int
    zaad: int
    vast: bool
    gemeten: bool
    hoogte: float | None

    @property
    def referentie(self):
        """ID van een meegeleverd GLB-voorbeeld. De kaart kan een andere kap of maat vragen."""
        o = self.ontwerp
        return o.code(*o.voorbeeld()) if o.familie else self.code

    @property
    def code(self):
        # Dichtstbijzijnde reproduceerbare variant, ook bij afwijkende kaartmaten.
        o = self.ontwerp
        lagen = min(o.lagen, key=lambda i: abs(i - self.lagen))
        dak = self.dak if self.dak in o.daken else o.daken[0]
        return o.code(lagen, dak, self.breed)


def maak(o, lagen, dak, breed, jaar, zaad, span, t, vast=False, gemeten=False):
    """Goot en dak afzonderlijk. Een bekende totale hoogte is inclusief de kap."""
    kerk = o.gebruik in GEBED
    hoog = maat(t.get('height'))
    if kerk:
        goot = {'kapel': 3.9, 'kerk': 8.1, 'kathedraal': 15.5}[o.gebruik] * (1.17 if breed else 1)
    elif o.gebruik in BEDRIJF and o.gebruik not in ('garage', 'schuur'):
        goot = (4.25 if o.gebruik == 'stal' else 6.0) + (lagen - 1) * 3.1
    else:
        goot = lagen * (2.65 if o.gebruik in BEDRIJF else 3.28 if jaar < 1920 else 2.98)
    hoek = {'alpen': 27, 'mediterraan': 24, 'iberisch': 22, 'brits': 37, 'atlantisch': 45}.get(o.streek, 41)
    if o.familie:
        hoek = europa.STYLES[o.streek][5]
    if o.gebruik in BEDRIJF:
        hoek = 29 if jaar < 1950 else 18
    hoek = {
        'lessenaar': 14,
        'asym': 32,
        'boog': 24,
        'afgeknot': 17,
        'monitor': 19,
        'vlinder': 12,
        'mansarde': 39,
        'gebroken': 46,
        'zaag': 20,
    }.get(dak, hoek)
    hoek = min(75, maat(t.get('roof:angle')) or hoek + (zaad % 7 - 3))
    breedte = span / (4 if dak in ('dubbel', 'zaag') else 1 if dak == 'lessenaar' else 2)
    stijging = min(9 if kerk else 7, goot * 1.12, breedte * math.tan(math.radians(hoek)))
    if o.naam in ('stolp', 'haubarg') and dak == 'piramide' and not t.get('roof:angle'):
        stijging = min(10, span * 0.41)
    if hoog and kerk:
        goot = min(goot, hoog * 0.49)
    kapmaat = maat(t.get('roof:height')) or ((pandvorm.aantal(t.get('roof:levels')) or 0) * 2.55)
    stijging = kapmaat or stijging
    if dak == 'plat':
        stijging = 0.0
    if hoog:
        # Bij een gemeten kap is de goot het verschil, ook bij een steil dak.
        if kerk:
            stijging = min(stijging, max(0.0, hoog - goot - 1.6))
        else:
            grens = max(0.0, hoog - 1.9)
            if kapmaat and kapmaat < hoog - 0.35 and dak != 'plat':
                stijging = kapmaat
            else:
                if t.get('building:levels') and hoog >= 2.2 * lagen:
                    grens = min(grens, hoog - 2.2 * lagen)
                stijging = min(stijging, grens, hoog * 0.52)
            goot = hoog - stijging
    return Plan(o, lagen, dak, breed, goot, stijging, jaar, zaad, vast, gemeten, hoog)


VOORKEUR = {
    'bungalow': ('patiobungalow', 'tuinbungalow', 'erfbungalow'),
    'villa': ('tuinvilla', 'compactvilla', 'buitenplaats', 'parkwoning'),
    'cabin': ('keuterhuis', 'boshoeve'),
    'garages': ('boxenrij', 'garagehof', 'remise'),
    'stable': ('paardenstal', 'manegestal'),
    'cowshed': ('ligboxen', 'melkstal', 'luchtstal'),
    'hangar': ('vliegtuigloods',),
    'warehouse': ('distributie', 'expeditiehal', 'opslagloods'),
    'hospital': ('ziekenhuisvleugel', 'ziekenpaviljoen'),
    'kindergarten': ('dorpsklas', 'houtschool', 'bredebuurtschool'),
    'university': ('stedelijklyceum', 'vakschool'),
    'townhall': ('stadhuis', 'schepenhuis', 'gemeentezaal', 'stadskantoor'),
    'motel': ('motel',),
    'guest_house': ('pension', 'postherberg'),
}


def kies(t, zone, cen, oid, wat, heel, jaar, bekend, n100, vast, opp, span, gemeten=None, rij=None):
    """Gebruik en streek begrenzen de keuze. Bouwjaar, type buurt, hoogte en dak geven de doorslag.
    rij: gedeelde gegevens van een aaneengebouwde rij (rijen.py). Het eerste huis kiest, de rest volgt."""
    if zone not in STREKEN or span < 1.6 or opp < 8:
        return None
    lv = maat(t.get('building:levels'))
    hoog = maat(t.get('height'))
    lagen = min(100, max(1, round(lv))) if lv else None
    if t.get('building') == 'bungalow' and not lagen:
        lagen = 1
    soort = gebruik(t, heel, wat, vast, opp, lagen)
    if not soort:
        return None
    plek = 'B' if n100 < 12 else 'D' if n100 < 45 else 'W' if n100 < 90 else 'S'
    vast = vast or soort == 'rij'
    # Dezelfde rij houdt hetzelfde gevelritme en dezelfde kap. Vrijstaand varieert per pand.
    eerste = rij and rij['keus'].get(soort)
    if eerste and abs(eerste.jaar - jaar) > 20:  # later herbouwd: een eigen gezicht
        eerste, rij = None, None
    if rij:
        sleutel, opp, span = rij['naam'], rij['opp'], rij['span']
    else:
        sleutel = tuple(np.floor(np.asarray(cen) / 110).astype(int)) if vast else (oid or tuple(np.round(cen, 1)))
    zaad = eerste.zaad if eerste else europa.key('bouwboek', zone, soort, jaar, sleutel)
    dak = KAP.get(europa.tag(t, 'roof:shape'))
    if pandvorm.meters(t.get('roof:height')) == 0 or pandvorm.aantal(t.get('roof:angle')) == 0:
        dak = 'plat'
    if not dak and (maat(t.get('roof:height')) or maat(t.get('roof:angle')) or pandvorm.aantal(t.get('roof:levels'))):
        dak = 'zadel'
    if (
        not dak
        and t.get('gf_source')
        and hoog
        and not t.get('gf_streekdak')
        and (opp > 400 or soort in ('flat', 'kantoor', 'hal'))
    ):
        dak = 'plat'
    hints = europa.tag(t, 'building:architecture', 'architecture', 'building:material')
    vak = hints in ('half-timbered', 'timber_framing', 'fachwerk', 'half_timbered')
    if not bekend and hints in ('modern', 'modernism', 'contemporary'):
        jaar = 2010
    if not bekend and soort in GEBED:
        jaar = {
            'romanesque': 1180,
            'gothic': 1380,
            'neo-gothic': 1880,
            'baroque': 1700,
            'modern': 1975,
            'modernism': 1975,
            'contemporary': 2008,
        }.get(hints, 1700)
    aftrek = (
        0.0
        if dak == 'plat'
        else (maat(t.get('roof:height')) or (pandvorm.aantal(t.get('roof:levels')) or 0) * 2.55 or 2.0)
    )
    richt = lagen or (max(1, min(100, round((hoog - aftrek) / 3))) if hoog else None)
    if soort in GEBED:
        richt = lagen = 1
    elif gemeten is not None and not lagen:
        # Goothoogte schatten uit de lage dakranden, niet uit de nok.
        laagtes = [min(a * x + b * z + c for x, z in vlak.exterior.coords) for vlak, a, b, c in gemeten.v]
        if laagtes:
            richt = lagen = max(1, min(100, round(float(np.median(laagtes)) / 3)))

    # Geen klein landhuis op de footprint van een graanhoeve. Verhoudingen blijven
    # richtinggevend, de echte omtrek en alle gemeten hoogtes gaan naar de bouwer.
    # Niets bekend over het dak: de verdeling van de streek weegt mee in de keuze van het ontwerp.
    gok = np.random.default_rng(zaad)
    wensdak = streken.dak(zone, soort, jaar, gok) if not dak and gemeten is None else None
    verhouding = opp / max(0.1, span**2)
    wens = next((VOORKEUR[t[k]] for k in ('amenity', 'tourism', 'building') if t.get(k) in VOORKEUR), ())

    def score(o):
        tijd = max(0, o.vanaf - jaar, jaar - o.tot)
        verschil = min(abs(l - richt) for l in o.lagen) if richt else 0
        straf = min(12, tijd / (7 if bekend else 25)) + (2 if tijd and bekend else 0)
        straf += (plek not in o.plek) * 1.8 + min(7, verschil * 2.7) + (o.streek == 'alle') * 2.6
        straf += 2.5 if dak and dak not in o.daken else 0
        straf += 2.2 if wensdak and wensdak not in o.daken else 0
        # Een lang huis en een vierkant huis met gelijk vloeroppervlak zijn geen gelijkwaardige kandidaten.
        oppervlak, vorm = AFMETING[o]
        straf += min(5.5, 2.45 * abs(math.log(opp / oppervlak)))
        if wens and (o.familie or o.naam) in wens:
            straf -= 3.2
        straf += min(2.0, min(abs(math.log(verhouding * f)) for f in vorm) * 1.7)
        if o.naam in ('stolp', 'haubarg') and span * span < 0.72 * opp:
            straf += 9
        if vak:
            straf += 18 * (o.gevel != 'vakwerk')
        if hints in ('gothic', 'neo-gothic', 'romanesque', 'baroque') and soort in GEBED:
            straf += 6 * (
                o.gevel
                not in {
                    'gothic': ('naald', 'dubbelspits', 'spitskrans'),
                    'neo-gothic': ('naald', 'dubbelspits', 'spitskrans'),
                    'romanesque': ('romaans', 'zadeltoren'),
                    'baroque': ('ui', 'lantaarn', 'uikap'),
                }[hints]
            )
        return straf + (europa.key(zaad, o.naam) % 1000) * 0.0025

    o = eerste.ontwerp if eerste else min(INDEX[zone, soort] + INDEX['alle', soort], key=score)
    if not lagen and richt and soort not in BEDRIJF:
        lagen = richt
    if not lagen:
        maxlaag = (
            (2 if n100 < 12 else 3 if n100 < 45 else 5)
            if soort not in ('vrij', 'rij')
            else (2 if n100 < 45 else 3 if n100 < 90 else 4)
        )
        if opp < 55:
            maxlaag = min(maxlaag, 2)
        if soort in ('vrij', 'rij') and opp < 55:
            maxlaag = 1
        opties = [i for i in o.lagen if i <= maxlaag]
        lagen = opties[(zaad // 17) % len(opties)] if opties else maxlaag
    if not dak and eerste:
        dak = eerste.dak
    if not dak and wensdak:
        dak = wensdak if wensdak in o.daken else streken.dak(zone, soort, jaar, gok, o.daken)
    dak = dak or o.daken[(zaad // 59) % len(o.daken)]
    breed = opp > sum(math.prod(o.maten(i)) for i in (0, 1)) / 2
    plan = maak(o, lagen, dak, bool(breed), jaar, zaad, span, t, vast, gemeten is not None)
    if rij and not eerste:
        rij['keus'][soort] = plan
    return plan


STEEN = {'eu_' + k for k in ('klinker', 'handvorm', 'turf', 'geel', 'kalkwit', 'pleister', 'crepi')}


def stijl(st, plan, t, foto=None, straatbeeld=None, streek=None, straat=None):
    """Materiaal en kleur uit de bron hebben voorrang boven het ontwerp.

    streek: de keuze van bouwstijl.py voor dit pand. Die weet welke steen of pleister bij land en bouwjaar hoort (in
    Nedersaksen vooral pleister) en geeft een straatje dezelfde kleur; het ontwerp zelf kent per streek maar één steen.
    straat: sleutel van het straatje, voor de streken zonder zulke regels (streken.muur)."""
    o, zaad = plan.ontwerp, plan.zaad
    gevel = o.gevel
    kleur = lambda reeks: europa.rgb(reeks.split()[zaad % len(reeks.split())]) ** 2.2
    if not europa.tag(
        t,
        'building:material',
        'building:facade:material',
        'facade:material',
        'building:colour',
        'building:color',
        'colour',
        'color',
    ):
        st['wall'] = 'eu_' + o.muur
        st['tint'] = np.ones(3) * (0.86 + (zaad % 15) * 0.01)
        if o.muur in ('kalkwit', 'pleister', 'crepi'):
            warm = st['zone'] in ('iberisch', 'mediterraan', 'adriatisch')
            st['tint'] = kleur('f6e5cb f2dcae f9f2da eec2a2 e1b59d' if warm else 'f5f0e2 fcf6e9 f6e9da e5ebe5 e8debf')
        if o.muur in ('delen', 'rabat'):
            st['tint'] = kleur('685046 48584c 685941 614a3b 444346') * 1.5
        if o.familie and o.streek in ('noords', 'baltisch') and o.muur in ('delen', 'rabat'):
            st['tint'] = kleur(europa.STYLES[o.streek][3]) * 1.55
        if o.muur == 'zink':
            st['tint'] = kleur('a5b1b2 778986 b8b7b2 869aa7') * 1.4
        if streek and gevel != 'vakwerk' and o.gebruik not in GEBED and {st['wall'], streek['wall']} <= STEEN:
            st.update(wall=streek['wall'], tint=streek['tint'])
        elif straat is not None and not streek and gevel != 'vakwerk' and o.gebruik in streken.WONING:
            verf = streken.muur(st['zone'], plan.jaar, europa.key('straatje', straat), zaad)
            if verf:
                st['wall'] = 'eu_' + verf[0]
                rgb = europa.rgb(verf[1]) ** 2.2
                if verf[0] in ('kalkwit', 'pleister', 'crepi'):
                    st['tint'] = rgb * 1.12
                elif verf[0] in ('delen', 'rabat'):
                    st['tint'] = rgb * 1.5
                else:  # steen en onbewerkt hout hebben hun eigen kleur al
                    st['tint'] = 0.95 * (rgb / rgb.mean()) ** 0.4
    if (
        st['wall'] == 'eu_delen'
        and o.gevel == 'latten'
        and not europa.tag(t, 'building:colour', 'building:color', 'colour', 'color')
    ):
        st['tint'] = np.array([0.64, 0.52, 0.39])
    if straatbeeld and not europa.tag(t, 'building:colour', 'building:color', 'colour', 'color'):
        gewicht = straatbeeld.get('trust', 0)
        if (
            straatbeeld.get('brick', 0) > 0.49
            and gewicht > 0.42
            and st['zone'] in ('laagland', 'noordzee', 'midden', 'brits')
            and not europa.tag(t, 'building:material', 'building:facade:material', 'facade:material')
        ):
            st['wall'] = 'eu_klinker'
            st['tint'] = np.ones(3) * 0.95
        if straatbeeld.get('color') is not None:
            gewicht *= 0.52 if st['wall'] in ('eu_kalkwit', 'eu_pleister', 'eu_crepi') else 0.23
            st['tint'] = (1 - gewicht) * st['tint'] + gewicht * np.clip(
                np.asarray(straatbeeld['color']) * 1.23, 0.26, 1.1
            ) ** 2.2
    if not t.get('roof:material'):
        st['roof'] = 'eu_' + ('zink' if plan.dak == 'plat' and not plan.gemeten else o.pan)
    if not europa.tag(t, 'roof:colour', 'roof:color'):
        pal = {
            'eu_hollepan': '96422c a64b32 954635 794132 554b47',
            'eu_romana': 'bc6745 ad5a3e b67149',
            'eu_shingle': '948060 857558 826e55',
            'eu_zink': '667071 707779 657279',
        }
        st['roofcol'] = np.sqrt(kleur(pal.get(st['roof'], '4e5156 535158 555860 4b4d50')))
        if foto is not None:
            st['roofcol'] = 0.35 * st['roofcol'] + 0.65 * np.asarray(foto)
    accent = kleur('304e42 415567 7c3930 425845 354957 664135')
    if o.gebruik == 'brandweer':
        accent = europa.rgb('ad342e') ** 2.2
    modern = plan.jaar >= 1998 and gevel in ('kader', 'latten', 'paneel', 'glasband', 'pergola')
    spacing = (2.32 if plan.jaar < 1940 else 2.76) + (europa.key(o.naam) % 9) * 0.049
    if o.familie:
        profiel = streekboek.PROFIEL[o.streek]
        spacing = profiel.travee * (1.12 if plan.jaar >= 1950 else 1.0)
        if o.gebruik in ('school', 'kantoor', 'zorg'):
            spacing *= 1.14
        st['streekdetail'] = profiel.detail
        st['raamfactor'] = profiel.raam
        if o.streek in ('adriatisch', 'mediterraan', 'atlantisch'):
            accent = kleur('315558 405458 41566c 446c72 264e40 486857') if o.gebruik != 'brandweer' else accent
    st.update(
        plan=plan,
        model=plan.code,
        accent=gevel,
        plain=o.gebruik in BEDRIJF + GEBED,
        shop=o.gebruik == 'winkel',
        shutters=gevel == 'luik',
        wood_top=gevel == 'chalet',
        shutter_col=accent,
        spacing=spacing,
        trim=kleur('343c40 3b3e40 45433f') if modern else kleur('f2eadc e9e4d7 e1dccb f3ecde'),
        door_side=1 if gevel in ('zuil', 'portiek', 'lijst', 'boog') else 2 * (zaad % 2),
    )
    return st
