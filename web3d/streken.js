// Begroeiing per streek. Gemaakt door tools/streekdata.py; niet met de hand wijzigen. Bronnen: docs/STREKEN.md.
// Sleutel: de naam in world.json (europa.styles). Per plant: naam, aandeel %, vorm, groeiplaats, hoogte van en tot (m),
// blad, bloei, bloeimaanden.
export const STREKEN = {
  'Lage Landen': {
    gras: { lente: '86A455', zomer: '759248', herfst: '9C915A', winter: '84815F' },
    berm: [
      ['kropaar', 40, 'pluim', 'grasland', 0.45, 1.1, '81944A', 'C4AC6D', [5, 6, 7]],
      ['fluitenkruid', 27, 'scherm', 'voedselrijk', 0.65, 1.35, '597E3F', 'F8F6E7', [4, 5, 6]],
      ['scherpe boterbloem', 18, 'boterbloem', 'vochtig', 0.3, 0.8, '6E9148', 'F3C433', [4, 5, 6, 7]],
      ['gewone margriet', 15, 'margriet', 'grasland', 0.28, 0.74, '638449', 'FFFBEA', [5, 6, 7, 8]],
    ],
    struik: [
      ['eenstijlige meidoorn', 62, 'meidoorn', 'haag', 1.4, 4.8, '4B733E', 'F9F1DF', [5]],
      ['gewone vlier', 38, 'hazel', 'voedselrijk', 1.5, 4.3, '537644', 'F3EBC8', [5, 6]],
    ],
    boom: [
      ['zomereik', 45, 'oak', 'loofrand', 8.0, 22.0, '54763D', '9FA94E', [4, 5]],
      ['schietwilg', 30, 'poplar', 'waterkant', 8.0, 20.0, '819762', 'C2B769', [3, 4]],
      ['zwarte els', 25, 'birch', 'waterkant', 7.0, 18.0, '496D40', '835842', [2, 3]],
    ],
  },
  Noordzeekust: {
    gras: { lente: '8BA363', zomer: '8D9A5C', herfst: 'AA955D', winter: '898366' },
    berm: [
      ['rood zwenkgras', 47, 'pluim', 'grasland', 0.2, 0.66, '819350', 'BD9D7E', [5, 6, 7]],
      ['duizendblad', 19, 'scherm', 'grasland', 0.2, 0.72, '74864E', 'F3EEDE', [6, 7, 8, 9]],
      ['Engels gras', 12, 'margriet', 'kust', 0.1, 0.35, '638353', 'D58DA7', [5, 6, 7, 8]],
      ['gewone margriet', 22, 'margriet', 'grasland', 0.28, 0.74, '638449', 'FFFBEA', [6, 7, 8]],
    ],
    struik: [
      ['duindoorn', 28, 'hazel', 'kust', 0.8, 3.1, '819684', 'A5936A', [4, 5]],
      ['hondsroos', 42, 'hazel', 'haag', 1.0, 2.7, '557641', 'E7A6B0', [6, 7]],
      ['eenstijlige meidoorn', 30, 'meidoorn', 'haag', 1.4, 4.8, '4B733E', 'F9F1DF', [5, 6]],
    ],
    boom: [
      ['zomereik', 48, 'oak', 'loofrand', 8.0, 22.0, '54763D', '9FA94E', [5]],
      ['ruwe berk', 31, 'birch', 'bosrand', 6.0, 17.0, '789648', 'B8A056', [4, 5]],
      ['grove den', 21, 'pine', 'bosrand', 7.0, 23.0, '476D53', 'DFBD62', [5, 6]],
    ],
  },
  'Britse eilanden': {
    gras: { lente: '80A555', zomer: '73934B', herfst: '8B884D', winter: '78805C' },
    berm: [
      ['kropaar', 40, 'pluim', 'grasland', 0.45, 1.1, '81944A', 'C4AC6D', [5, 6, 7]],
      ['fluitenkruid', 24, 'scherm', 'voedselrijk', 0.65, 1.35, '597E3F', 'F8F6E7', [4, 5, 6]],
      ['vingerhoedskruid', 14, 'aarrood', 'bosrand', 0.65, 1.45, '57713E', 'B85B8E', [6, 7, 8]],
      ['wilde hyacint', 9, 'aarpaars', 'loofrand', 0.16, 0.42, '497447', '6761AB', [4, 5]],
      ['scherpe boterbloem', 13, 'boterbloem', 'vochtig', 0.3, 0.8, '6E9148', 'F3C433', [5, 6, 7]],
    ],
    struik: [
      ['eenstijlige meidoorn', 70, 'meidoorn', 'haag', 1.4, 4.8, '4B733E', 'F9F1DF', [5, 6]],
      ['gaspeldoorn', 30, 'hazel', 'zuur', 0.6, 2.1, '546A37', 'E5B62C', [2, 3, 4, 5, 6]],
    ],
    boom: [
      ['zomereik', 50, 'oak', 'loofrand', 8.0, 22.0, '54763D', '9FA94E', [4, 5]],
      ['gewone es', 28, 'beech', 'loofrand', 9.0, 21.0, '66854D', '693F45', [3, 4]],
      ['beuk', 22, 'beech', 'loofrand', 8.0, 23.0, '597E40', 'AE844B', [4, 5]],
    ],
  },
  'Atlantisch westen': {
    gras: { lente: '8CA95F', zomer: '81994B', herfst: '999457', winter: '798059' },
    berm: [
      ['rood zwenkgras', 40, 'pluim', 'grasland', 0.2, 0.66, '819350', 'BD9D7E', [5, 6, 7]],
      ['rode dopheide', 18, 'aarpaars', 'zuur', 0.15, 0.52, '5A673B', '9C5182', [6, 7, 8, 9]],
      ['vingerhoedskruid', 12, 'aarrood', 'bosrand', 0.65, 1.45, '57713E', 'B85B8E', [5, 6, 7]],
      ['wilde peen', 18, 'scherm', 'droog', 0.3, 0.95, '788C50', 'EFEACB', [6, 7, 8, 9]],
      ['gewone margriet', 12, 'margriet', 'grasland', 0.28, 0.74, '638449', 'FFFBEA', [5, 6, 7, 8]],
    ],
    struik: [
      ['gaspeldoorn', 56, 'hazel', 'zuur', 0.6, 2.1, '546A37', 'E5B62C', [2, 3, 4, 5, 6]],
      ['brem', 44, 'hazel', 'zuur', 0.7, 2.4, '637A42', 'F2C736', [4, 5, 6]],
    ],
    boom: [
      ['zomereik', 43, 'oak', 'loofrand', 8.0, 22.0, '54763D', '9FA94E', [4, 5]],
      ['zeeden', 30, 'pine', 'droog', 7.0, 21.0, '496B49', 'D5A54C', [3, 4, 5]],
      ['tamme kastanje', 27, 'beech', 'loofrand', 7.0, 19.0, '547A3C', 'E7DDA2', [6, 7]],
    ],
  },
  'Binnenland Frankrijk': {
    gras: { lente: '85A353', zomer: 'A49D55', herfst: 'AE8952', winter: '848061' },
    berm: [
      ['kropaar', 42, 'pluim', 'grasland', 0.45, 1.1, '81944A', 'C4AC6D', [5, 6, 7]],
      ['grote klaproos', 20, 'klaproos', 'akkerrand', 0.25, 0.8, '6F8348', 'CC3C30', [5, 6, 7]],
      ['wilde cichorei', 16, 'korenbloem', 'droog', 0.38, 1.0, '71874F', '759AE0', [6, 7, 8, 9]],
      ['wilde peen', 22, 'scherm', 'droog', 0.3, 0.95, '788C50', 'EFEACB', [6, 7, 8, 9]],
    ],
    struik: [
      ['eenstijlige meidoorn', 43, 'meidoorn', 'haag', 1.4, 4.8, '4B733E', 'F9F1DF', [4, 5]],
      ['sleedoorn', 32, 'hazel', 'haag', 1.2, 3.1, '455F3A', 'F4F0E7', [3, 4]],
      ['hazelaar', 25, 'hazel', 'loofrand', 1.4, 4.9, '668341', 'C3AC61', [2, 3]],
    ],
    boom: [
      ['zomereik', 43, 'oak', 'loofrand', 8.0, 22.0, '54763D', '9FA94E', [4, 5]],
      ['gewone plataan', 32, 'plane', 'laan', 7.0, 20.0, '6C864D', 'AC9263', [4, 5]],
      ['beuk', 25, 'beech', 'loofrand', 8.0, 23.0, '597E40', 'AE844B', [4, 5]],
    ],
  },
  'Midden-Europa': {
    gras: { lente: '8BA854', zomer: '809545', herfst: '9A854D', winter: '867F5D' },
    berm: [
      ['kropaar', 41, 'pluim', 'grasland', 0.45, 1.1, '81944A', 'C4AC6D', [5, 6, 7]],
      ['gewone margriet', 23, 'margriet', 'grasland', 0.28, 0.74, '638449', 'FFFBEA', [5, 6, 7, 8]],
      ['veldsalie', 13, 'aarpaars', 'kalkrijk', 0.28, 0.74, '5B824A', '6655A4', [5, 6, 7]],
      ['fluitenkruid', 23, 'scherm', 'voedselrijk', 0.65, 1.35, '597E3F', 'F8F6E7', [5, 6]],
    ],
    struik: [
      ['sleedoorn', 34, 'hazel', 'haag', 1.2, 3.1, '455F3A', 'F4F0E7', [3, 4]],
      ['hazelaar', 40, 'hazel', 'loofrand', 1.4, 4.9, '668341', 'C3AC61', [2, 3]],
      ['gewone vlier', 26, 'hazel', 'voedselrijk', 1.5, 4.3, '537644', 'F3EBC8', [5, 6]],
    ],
    boom: [
      ['beuk', 39, 'beech', 'loofrand', 8.0, 23.0, '597E40', 'AE844B', [4, 5]],
      ['zomereik', 37, 'oak', 'loofrand', 8.0, 22.0, '54763D', '9FA94E', [4, 5]],
      ['winterlinde', 24, 'beech', 'laan', 7.0, 20.0, '6F8F41', 'E0D190', [6, 7]],
    ],
  },
  'Alpen en hoogland': {
    gras: { lente: '95AD63', zomer: '7F9956', herfst: 'A38D53', winter: '969073' },
    berm: [
      ['schapengras', 37, 'pluim', 'schraal', 0.13, 0.43, '828F5B', 'A79B72', [6, 7, 8]],
      ['grasklokje', 22, 'korenbloem', 'grasland', 0.14, 0.48, '6A8645', '756ED4', [6, 7, 8, 9]],
      ['rode klaver', 25, 'margriet', 'grasland', 0.14, 0.51, '507E3C', 'C8719A', [6, 7, 8]],
      ['blaassilene', 16, 'margriet', 'schraal', 0.24, 0.58, '779259', 'EFE6D3', [6, 7, 8]],
    ],
    struik: [
      ['roestbladig alpenroosje', 36, 'hazel', 'zuur_hoog', 0.32, 1.15, '48683F', 'C64577', [6, 7, 8]],
      ['jeneverbes', 31, 'cypress', 'droog', 0.7, 3.1, '526B53', 'BFA266', [4, 5, 6]],
      ['hazelaar', 33, 'hazel', 'loofrand', 1.4, 4.9, '668341', 'C3AC61', [3, 4]],
    ],
    boom: [
      ['fijnspar', 49, 'spruce', 'koel', 7.0, 25.0, '375D46', 'B65B46', [5, 6]],
      ['Europese lariks', 32, 'pine', 'koel', 8.0, 24.0, '648C46', 'BA5862', [4, 5]],
      ['zilverspar', 19, 'fir', 'bergbos', 9.0, 26.0, '416247', 'A48B63', [5, 6]],
    ],
  },
  Scandinavië: {
    gras: { lente: '90A569', zomer: '698649', herfst: '9C7842', winter: '888368' },
    berm: [
      ['rood zwenkgras', 38, 'pluim', 'grasland', 0.2, 0.66, '819350', 'BD9D7E', [6, 7, 8]],
      ['wilgenroosje', 24, 'aarrood', 'bosrand', 0.66, 1.6, '587C49', 'D05A94', [7, 8]],
      ['moerasspirea', 16, 'scherm', 'vochtig', 0.65, 1.3, '5F803E', 'F6EABF', [6, 7, 8]],
      ['grasklokje', 22, 'korenbloem', 'grasland', 0.14, 0.48, '6A8645', '756ED4', [6, 7, 8]],
    ],
    struik: [
      ['blauwe bosbes', 55, 'hazel', 'zuur', 0.2, 0.53, '688849', 'C68187', [5, 6]],
      ['struikhei', 45, 'hazel', 'zuur', 0.2, 0.7, '686D40', 'A05E93', [8, 9]],
    ],
    boom: [
      ['zachte berk', 38, 'birch', 'vochtig', 5.0, 15.0, '819D4F', 'A9975F', [5]],
      ['grove den', 28, 'pine', 'bosrand', 7.0, 23.0, '476D53', 'DFBD62', [5, 6]],
      ['fijnspar', 22, 'spruce', 'koel', 7.0, 25.0, '375D46', 'B65B46', [5, 6]],
      ['wilde lijsterbes', 12, 'apple', 'bosrand', 4.0, 11.0, '657D43', 'EBE4CB', [5, 6]],
    ],
  },
  'Baltische regio': {
    gras: { lente: '8C9E53', zomer: '809449', herfst: 'AD9151', winter: '87805E' },
    berm: [
      ['rood zwenkgras', 39, 'pluim', 'grasland', 0.2, 0.66, '819350', 'BD9D7E', [6, 7]],
      ['boerenwormkruid', 17, 'scherm', 'ruigte', 0.55, 1.05, '788A44', 'D1A62F', [7, 8, 9]],
      ['wilgenroosje', 21, 'aarrood', 'bosrand', 0.66, 1.6, '587C49', 'D05A94', [7, 8]],
      ['gewone margriet', 23, 'margriet', 'grasland', 0.28, 0.74, '638449', 'FFFBEA', [6, 7, 8]],
    ],
    struik: [
      ['hazelaar', 48, 'hazel', 'loofrand', 1.4, 4.9, '668341', 'C3AC61', [3, 4]],
      ['struikhei', 27, 'hazel', 'zuur', 0.2, 0.7, '686D40', 'A05E93', [7, 8, 9]],
      ['hondsroos', 25, 'hazel', 'haag', 1.0, 2.7, '557641', 'E7A6B0', [6, 7]],
    ],
    boom: [
      ['ruwe berk', 43, 'birch', 'bosrand', 6.0, 17.0, '789648', 'B8A056', [4, 5]],
      ['grove den', 35, 'pine', 'bosrand', 7.0, 23.0, '476D53', 'DFBD62', [5, 6]],
      ['ratelpopulier', 22, 'poplar', 'bosrand', 7.0, 19.0, '7D965D', '9D7352', [3, 4]],
    ],
  },
  'Oost-Europa': {
    gras: { lente: '90A65A', zomer: '929646', herfst: 'AB8742', winter: '8F846A' },
    berm: [
      ['kropaar', 40, 'pluim', 'grasland', 0.45, 1.1, '81944A', 'C4AC6D', [5, 6, 7]],
      ['wilde cichorei', 19, 'korenbloem', 'droog', 0.38, 1.0, '71874F', '759AE0', [6, 7, 8, 9]],
      ['beemdkroon', 16, 'korenbloem', 'grasland', 0.3, 0.78, '617E4B', 'AE8ACA', [6, 7, 8]],
      ['boerenwormkruid', 25, 'scherm', 'ruigte', 0.55, 1.05, '788A44', 'D1A62F', [7, 8, 9]],
    ],
    struik: [
      ['hondsroos', 31, 'hazel', 'haag', 1.0, 2.7, '557641', 'E7A6B0', [5, 6, 7]],
      ['gewone vlier', 29, 'hazel', 'voedselrijk', 1.5, 4.3, '537644', 'F3EBC8', [5, 6]],
      ['sleedoorn', 40, 'hazel', 'haag', 1.2, 3.1, '455F3A', 'F4F0E7', [4, 5]],
    ],
    boom: [
      ['ruwe berk', 35, 'birch', 'bosrand', 6.0, 17.0, '789648', 'B8A056', [4, 5]],
      ['winterlinde', 27, 'beech', 'laan', 7.0, 20.0, '6F8F41', 'E0D190', [6, 7]],
      ['grove den', 38, 'pine', 'bosrand', 7.0, 23.0, '476D53', 'DFBD62', [5, 6]],
    ],
  },
  'Donau en Balkan': {
    gras: { lente: '93A450', zomer: 'AC9A4D', herfst: 'A78244', winter: '8E8564' },
    berm: [
      ['gevinde kortsteel', 36, 'pluim', 'kalkrijk', 0.32, 0.86, '899950', 'B8AB64', [5, 6, 7]],
      ['veldsalie', 20, 'aarpaars', 'kalkrijk', 0.28, 0.74, '5B824A', '6655A4', [5, 6, 7]],
      ['grote klaproos', 18, 'klaproos', 'akkerrand', 0.25, 0.8, '6F8348', 'CC3C30', [5, 6]],
      ['wilde cichorei', 26, 'korenbloem', 'droog', 0.38, 1.0, '71874F', '759AE0', [6, 7, 8, 9]],
    ],
    struik: [
      ['sleedoorn', 43, 'hazel', 'haag', 1.2, 3.1, '455F3A', 'F4F0E7', [3, 4]],
      ['rode kornoelje', 35, 'hazel', 'haag', 1.1, 3.5, '507A44', 'ECE8D8', [5, 6]],
      ['gewone vlier', 22, 'hazel', 'voedselrijk', 1.5, 4.3, '537644', 'F3EBC8', [5, 6]],
    ],
    boom: [
      ['zomereik', 44, 'oak', 'loofrand', 8.0, 22.0, '54763D', '9FA94E', [4, 5]],
      ['winterlinde', 30, 'beech', 'laan', 7.0, 20.0, '6F8F41', 'E0D190', [6, 7]],
      ['schietwilg', 26, 'poplar', 'waterkant', 8.0, 20.0, '819762', 'C2B769', [3, 4]],
    ],
  },
  'Iberisch schiereiland': {
    gras: { lente: '98A14F', zomer: 'C6A568', herfst: 'AC955A', winter: '8A984F' },
    berm: [
      ['baardhaver', 40, 'pluim', 'droog', 0.28, 0.83, '929652', 'D8B775', [3, 4, 5, 6]],
      ['grote klaproos', 21, 'klaproos', 'akkerrand', 0.25, 0.8, '6F8348', 'CC3C30', [3, 4, 5, 6]],
      ['kuiflavendel', 15, 'aarpaars', 'zuur_droog', 0.3, 0.82, '74856B', '79549A', [3, 4, 5, 6]],
      ['slangenkruid', 24, 'aarpaars', 'droog', 0.26, 0.87, '6D8056', '586ACA', [4, 5, 6, 7]],
    ],
    struik: [
      ['Spaanse brem', 53, 'hazel', 'droog', 1.0, 2.9, '627438', 'EAC535', [4, 5, 6, 7]],
      ['rozemarijn', 47, 'hazel', 'droog', 0.5, 1.4, '6A7959', '969AD4', [1, 2, 3, 4, 5, 10, 11, 12]],
    ],
    boom: [
      ['steeneik', 39, 'oak', 'droog', 5.0, 15.0, '4B6343', 'A49B54', [4, 5]],
      ['kurkeik', 21, 'oak', 'zuur_droog', 5.0, 14.0, '677751', 'AF995B', [4, 5]],
      ['olijfboom', 24, 'olive', 'cultuurgrond', 3.0, 8.0, '879067', 'E8E1B9', [4, 5, 6]],
      ['parasolden', 16, 'pine', 'droog', 7.0, 18.0, '52673E', 'BDA653', [3, 4, 5]],
    ],
  },
  'Middellandse Zee': {
    gras: { lente: '93A85E', zomer: 'B79E60', herfst: 'A89151', winter: '81944F' },
    berm: [
      ['baardhaver', 34, 'pluim', 'droog', 0.28, 0.83, '929652', 'D8B775', [3, 4, 5, 6]],
      ['grote klaproos', 20, 'klaproos', 'akkerrand', 0.25, 0.8, '6F8348', 'CC3C30', [4, 5, 6]],
      ['venkel', 17, 'scherm', 'droog', 0.75, 1.8, '819154', 'C8AD30', [6, 7, 8, 9]],
      ['slangenkruid', 14, 'aarpaars', 'droog', 0.26, 0.87, '6D8056', '586ACA', [4, 5, 6, 7]],
      ['wilde peen', 15, 'scherm', 'droog', 0.3, 0.95, '788C50', 'EFEACB', [5, 6, 7, 8]],
    ],
    struik: [
      ['Spaanse brem', 54, 'hazel', 'droog', 1.0, 2.9, '627438', 'EAC535', [5, 6, 7]],
      ['rozemarijn', 46, 'hazel', 'droog', 0.5, 1.4, '6A7959', '969AD4', [2, 3, 4, 5, 10, 11]],
    ],
    boom: [
      ['olijfboom', 40, 'olive', 'cultuurgrond', 3.0, 8.0, '879067', 'E8E1B9', [4, 5, 6]],
      ['parasolden', 34, 'pine', 'droog', 7.0, 18.0, '52673E', 'BDA653', [3, 4, 5]],
      ['Italiaanse cipres', 26, 'cypress', 'laan', 6.0, 19.0, '3E5940', 'BAA464', [2, 3, 4]],
    ],
  },
  'Adriatische en Egeïsche kust': {
    gras: { lente: '91A057', zomer: 'B59F62', herfst: 'A89259', winter: '849557' },
    berm: [
      ['mediterrane kortsteel', 39, 'pluim', 'droog', 0.14, 0.48, '919555', 'C9B073', [4, 5, 6]],
      ['echte salie', 21, 'aarpaars', 'rots', 0.23, 0.63, '899376', '9478B2', [4, 5, 6]],
      ['kerrieplant', 19, 'scherm', 'rots', 0.2, 0.6, '969D7F', 'D8B440', [6, 7, 8]],
      ['venkel', 21, 'scherm', 'droog', 0.75, 1.8, '819154', 'C8AD30', [6, 7, 8, 9]],
    ],
    struik: [
      ['Kretenzische rotsroos', 46, 'hazel', 'rots', 0.42, 1.15, '78815B', 'D887A9', [4, 5, 6]],
      ['mastiekboom', 54, 'hazel', 'droog', 0.8, 3.3, '4E6638', '984939', [3, 4, 5]],
    ],
    boom: [
      ['aleppoden', 39, 'pine', 'droog', 5.0, 14.0, '5F764E', 'D9AB50', [3, 4, 5]],
      ['steeneik', 26, 'oak', 'droog', 5.0, 15.0, '4B6343', 'A49B54', [4, 5, 6]],
      ['olijfboom', 22, 'olive', 'cultuurgrond', 3.0, 8.0, '879067', 'E8E1B9', [4, 5, 6]],
      ['Italiaanse cipres', 13, 'cypress', 'laan', 6.0, 19.0, '3E5940', 'BAA464', [2, 3, 4]],
    ],
  },
};
