"""Meet licht en kleur van schermafbeeldingen en zet ze naast de doelen uit docs/STIJL.md.

    python tools/stijl.py foto1.jpg foto2.png ...

Kijkt alleen naar het stuk onder de horizon en slaat de randen over, waar het dashboard staat.
"""

import sys

import cv2
import numpy as np

DOEL = {  # laagste en hoogste waarde die past bij 'late middag'
    'midden': (15, 38),  # helderheid van het middelste beeldpunt, 0-100
    'donker': (7, 25),  # helderheid op een kwart
    'kleur': (0.48, 0.62),  # verzadiging
    'blad': (48, 64),  # kleurtoon van groen: 60 = geelgroen, 100 = grasgroen
    'licht_warm': (30, 50),  # geel in de lichte delen (b* in CIELAB)
    'schaduw_warm': (-9, 10),  # onder nul = blauwpaarse schaduw
}


def meet(im):
    h, w = im.shape[:2]
    c = im[int(h * 0.1) : int(h * 0.86), int(w * 0.19) : int(w * 0.81)]
    c = cv2.resize(c, (800, 480), interpolation=cv2.INTER_AREA)[200:]
    licht = (c[..., ::-1] / 255.0 @ [0.2126, 0.7152, 0.0722]).ravel()
    hsv = cv2.cvtColor(c, cv2.COLOR_BGR2HSV).reshape(-1, 3)
    toon, vol = hsv[:, 0] * 2.0, hsv[:, 1] / 255.0
    warm = cv2.cvtColor(c, cv2.COLOR_BGR2LAB).reshape(-1, 3)[:, 2].astype(float) - 128
    kwart, midden, driekwart = np.percentile(licht, [25, 50, 75])
    groen = (toon > 45) & (toon < 160) & (vol > 0.2)
    return {
        'midden': 100 * midden,
        'donker': 100 * kwart,
        'kleur': vol.mean(),
        'blad': float(np.median(toon[groen])) if groen.sum() > 500 else float('nan'),
        'licht_warm': warm[licht >= driekwart].mean(),
        'schaduw_warm': warm[licht <= kwart].mean(),
    }


def main(paden):
    print(f'{"":28s}' + ''.join(f'{k:>14s}' for k in DOEL))
    print(f'{"doel":28s}' + ''.join(f'{f"{a:g} tot {b:g}":>14s}' for a, b in DOEL.values()))
    for pad in paden:
        im = cv2.imdecode(np.fromfile(pad, np.uint8), cv2.IMREAD_COLOR)
        if im is None:
            print(f'{pad}: geen afbeelding')
            continue
        m = meet(im)
        uit = [f'{m[k]:.2f}{" " if a <= m[k] <= b else "!"}' for k, (a, b) in DOEL.items()]
        print(f'{pad[-28:]:28s}' + ''.join(f'{x:>14s}' for x in uit))


if __name__ == '__main__':
    main(sys.argv[1:])
