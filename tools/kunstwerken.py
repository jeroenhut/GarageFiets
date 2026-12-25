"""Gebruik python -m tools.kunstwerken UITVOERMAP voor de losse voorbeelden van de lijnbouwer."""

import json
from pathlib import Path
import sys
import numpy as np
from app3d import glb, reling


def voorbeeld(groep, soort):
    ls = []

    def deel(naam, teken):
        tegel = {"b": {}}
        teken(reling.Tekenaar(lambda x, z: tegel))
        for mat, (pos, _, kleur) in tegel['b'].items():
            f = np.concatenate(pos).reshape(-1, 3, 3).astype('f4')
            ok = np.linalg.norm(np.cross(f[:, 1] - f[:, 0], f[:, 2] - f[:, 0]), axis=1) > 1e-7
            p = f[ok].reshape(-1, 3)
            c = np.concatenate(kleur).reshape(-1, 3, 3)[ok].reshape(-1, 3)
            n = glb.flat_normals(p)
            n /= np.maximum(np.linalg.norm(n, axis=1, keepdims=True), 1e-12)
            ls.append(dict(name=naam + "_" + mat, pos=p, nrm=n, col=c))

    z = np.linspace(-12, 12, 25)
    L = np.stack([z * 0, z * 0, z], 1)
    n = np.tile([1, 0], (len(z), 1))
    if groep == "vangrail":
        deel("geleiding", lambda t: t.vangrail(L, n, soort))
    else:
        L[:, 1] = 0.82
        deel("dek", lambda t: t.brugdek(L, n, 2.77))
        # De route levert het wegoppervlak in de speler.
        deel(
            "voorbeeldweg",
            lambda t: t.trek(
                "asfalt",
                L,
                n,
                [(-2.77, -0.07), (-2.77, 0), (2.77, 0), (2.77, -0.07)],
                np.array([0.165, 0.162, 0.157]),
                True,
            ),
        )
        for s in (-1, 1):
            rand = L + [s * 2.77, 0, 0]
            deel("links" if s < 0 else "rechts", lambda t: t.brug(rand, n * s, np.array([0.206, 0.358, 0.272]), soort))
            deel(
                "kantstreep" + str(s),
                lambda t: t.trek("markering", L, n * s, [(2.33, 0.007), (2.435, 0.007)], np.full(3, 0.84)),
            )
    return glb.optimize_meshes(ls)


def export(doel):
    catalogus = []
    for groep, typen in (
        ("brug", ("staal", "beton", "steen", "hout", "boog", "vakwerk")),
        ("vangrail", ("staal", "dubbel", "motor", "hout")),
    ):
        (doel / groep).mkdir(parents=True, exist_ok=True)
        for soort in typen:
            delen = voorbeeld(groep, soort)
            code = groep + "_" + soort
            bestand = groep + "/" + code + ".glb"
            glb.write_glb(doel / bestand, delen)
            catalogus.append(
                dict(
                    id=code,
                    groep=groep,
                    bestand=bestand,
                    delen=[m["name"] for m in delen],
                    standaard=dict(soort=soort, lengte=24),
                    gebruik="Brug op de route, kies via reling.brugtype en gebruik de werkelijke wegbreedte."
                    if groep == "brug"
                    else "Afgeschermde wegrand, kies via reling.railtype en onderbreek bij zijwegen.",
                    omvang=np.round(np.ptp(np.concatenate([m['pos'] for m in delen]), axis=0), 3)
                    .astype(float)
                    .round(3)
                    .tolist(),
                    driehoeken=sum(len(m["idx"]) // 3 for m in delen),
                )
            )
    (doel / "catalogus.json").write_text(json.dumps(catalogus, indent=1), encoding='utf-8')


if __name__ == "__main__":
    export(Path(sys.argv[1]))
