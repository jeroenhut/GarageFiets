"""De fietser (15.5): één lichaam met skelet, kleding, helm en bril, in één tekenopdracht.

    python -m tools.mensen.renner man|vrouw [uitmap]

Nodig: bpy, xatlas, scikit-image, fast-simplification, opencv, en MakeHuman naast de map (zie mens.py).
<soort>-schoen-hand.json.gz: schoenen, handen en handschoenen in de bindstand (uit REZVIVO, GPL-3, zie THIRD_PARTY.md).
Uit: <soort>.glb (vorm, skelet, schaduw in hoeken als puntkleur) en twee platen: -vlak.png (R = soort stof, G = verloop)
en -relief.jpg.
De app kleurt de stof zelf in (web3d/renner.js), zodat eigen kleuren en jaargetijden zonder nieuwe bestanden kunnen.
"""

import gzip
import json
import struct
import sys
from pathlib import Path

import numpy as np

from . import spullen
from .houding import zit
from .mens import Lichaam, glad, mens, normalen, zet
from .snit import Net, stof

SOORT = [
    "huid", "lip", "haar", "trui", "bies", "opdruk", "broek", "paneel", "broekopdruk", "sok", "sokstreep", "handschoen",
    "handopdruk", "schoen", "zool", "helm", "helmbinnen", "helmbies", "lens", "montuur", "riem", "nagel", "arm", "knie",
    "scheen", "nek", "zoom",
]  # fmt: skip
NR = {k: i for i, k in enumerate(SOORT)}
BOT = (
    ["Bekken", "Borst", "Nek", "Hoofd"]
    + [k + s for s in "LR" for k in ("Bovenarm", "Onderarm", "Hand", "Dij", "Scheen", "Voet")]
    + ["Staart"]
)
VAN = {  # welk MakeHuman-bot hoort bij welk bot van de app
    "Bekken": ["root", "pelvis", "spine05", "spine04"],
    "Borst": ["spine03", "spine02", "spine01", "clavicle", "shoulder01", "breast"],
    "Nek": ["neck01", "neck02", "neck03"],
    "Bovenarm": ["upperarm01", "upperarm02"], "Onderarm": ["lowerarm01", "lowerarm02"],
    "Hand": ["wrist", "metacarpal", "finger"], "Dij": ["upperleg01", "upperleg02"],
    "Scheen": ["lowerleg01", "lowerleg02"], "Voet": ["foot", "toe"],
}  # fmt: skip


def gewichten(L, n):
    W = np.zeros((n, len(BOT)))
    for b, (i, w) in L.w.items():
        kern, _, kant = b.partition(".")
        for ons, lijst in VAN.items():
            if any(kern.startswith(q) for q in lijst):
                k = BOT.index(ons if ons in BOT else ons + kant)
                break
        else:
            k = BOT.index("Hoofd")
        ok = i < n
        W[i[ok], k] += w[ok]
    return W / np.maximum(1e-9, W.sum(1, keepdims=True))


def smooth(a, b, x):
    t = np.clip((np.asarray(x, float) - a) / (b - a), 0, 1)
    return t * t * (3 - 2 * t)


def bouw(soort):
    vrouw = soort == "vrouw"
    extra = {"breast/female-young-averagemuscle-averageweight-mincup-maxfirmness": 0.6} if vrouw else {}
    from .mens import DATA

    extra = {k: v for k, v in extra.items() if (DATA / "targets" / (k + ".target")).exists()}
    L = Lichaam(mens(0 if vrouw else 1, "young", 0.62 if vrouw else 0.7, 0.26, extra))
    if vrouw:
        k = L.kop
        f = 0.86 / (
            np.linalg.norm(k["upperleg01.L"] - k["lowerleg01.L"]) + np.linalg.norm(k["lowerleg01.L"] - k["foot.L"])
        )
        L.schaal(f)
    M, g = zit(L, soort)
    n = int(L.lichaam.max()) + 1
    rust = L.P[:n].copy()
    stand = glad(rust, zet(L, M)[:n], L.F)
    W = gewichten(L, n)
    net = Net(L.F, rust=rust, stand=stand, w=W)
    kop, bi = L.kop, BOT.index
    maat = np.linalg.norm(kop["head"] - kop["spine05"]) / 0.66 if vrouw else 1.0

    def as_(a, b):  # plaats langs een bot: 0 bij a, 1 bij b
        d = b - a
        return lambda: ((net.v["rust"] - a) @ d) / (d @ d)

    gew = lambda *k: net.v["w"][:, [bi(q) for q in k]].sum(1)
    lang = {}
    for s in "LR":
        lang["arm" + s] = as_(kop[f"upperarm01.{s}"], kop[f"lowerarm01.{s}"])
        lang["onder" + s] = as_(kop[f"lowerarm01.{s}"], kop[f"wrist.{s}"])
        lang["dij" + s] = as_(kop[f"upperleg01.{s}"], kop[f"lowerleg01.{s}"])
        lang["scheen" + s] = as_(kop[f"lowerleg01.{s}"], kop[f"foot.{s}"])
    MOUW, PIJP, SOK, HAND, ENKEL, KNIEST = 0.60, 0.70, 0.62, 1.0, 0.985, 0.30
    heup = kop["upperleg01.L"][1]
    hals = kop["neck01"]

    def taille():
        r = net.v["rust"]
        return r[:, 1] - (heup + 0.052 + 0.10 * (r[:, 2] - kop["spine05"][2]))

    def kraag():
        r = net.v["rust"]
        return (r[:, 1] - hals[1]) - (r[:, 2] - hals[2]) * 0.6 - (0.014 if vrouw else 0.004)

    for s in "LR":
        net.snij(lang["arm" + s]() - MOUW, gew("Bovenarm" + s) > 0.5)
        net.snij(lang["onder" + s]() - HAND, gew("Onderarm" + s, "Hand" + s) > 0.5)
        net.snij(lang["dij" + s]() - PIJP, gew("Dij" + s) > 0.5)
        net.snij(lang["scheen" + s]() - KNIEST, gew("Scheen" + s) > 0.5)
        net.snij(lang["scheen" + s]() - SOK, gew("Scheen" + s) > 0.5)
        net.snij(lang["scheen" + s]() - ENKEL, gew("Scheen" + s, "Voet" + s) > 0.5)
    romp = gew("Bekken", "Borst", "DijL", "DijR", "Nek") > 0.6
    net.snij(taille(), romp)
    net.snij(kraag(), gew("BovenarmL", "BovenarmR", "OnderarmL", "OnderarmR", "HandL", "HandR") < 0.1)

    # --- soort per vlak, op het midden van het vlak in rust
    c = net.midden("rust")
    w = net.midden("w")
    f = lambda fn: np.array([fn_[list(q)].mean() for q in net.F]) if (fn_ := fn()) is not None else None
    sk = np.full(len(net.F), NR["huid"])
    weg = np.zeros(len(net.F), bool)
    hoofd = np.isin(w.argmax(1), [bi("Hoofd"), bi("Nek")])
    trui = (f(taille) > 0) & (f(kraag) < 0)
    been = np.isin(w.argmax(1), [bi(k + s) for s in "LR" for k in ("Dij", "Scheen", "Voet")])
    arm = np.isin(w.argmax(1), [bi(k + s) for s in "LR" for k in ("Bovenarm", "Onderarm", "Hand")])
    sk[trui & ~been & ~arm] = NR["trui"]
    sk[(f(taille) < 0) & ~hoofd & ~arm] = NR["broek"]
    sk[been & (f(taille) > 0) & (np.abs(c[:, 0]) < 0.2)] = NR["trui"]
    for s, k in (("L", -1), ("R", 1)):
        kant = c[:, 0] * k > 0
        a, o, d, e = f(lang["arm" + s]), f(lang["onder" + s]), f(lang["dij" + s]), f(lang["scheen" + s])
        ar = arm & kant
        sk[ar] = NR["arm"]
        sk[ar & (a < MOUW) & (w[:, bi("Onderarm" + s)] + w[:, bi("Hand" + s)] < 0.5)] = NR["trui"]
        weg |= ar & (o > HAND) & (w[:, bi("Hand" + s)] + w[:, bi("Onderarm" + s)] > 0.5)
        be = been & kant & (sk != NR["trui"])
        sk[be & (d > PIJP)] = NR["knie"]
        sk[be & (d < PIJP) & (w[:, bi("Scheen" + s)] < 0.5)] = NR["broek"]
        lager = be & (w[:, bi("Scheen" + s)] + w[:, bi("Voet" + s)] > 0.5) & (d > PIJP)
        sk[lager & (e > KNIEST)] = NR["scheen"]
        sk[lager & (e > SOK)] = NR["sok"]
        weg |= lager & (e > ENKEL)
    # onder de helm en achter de bril is niets te zien
    hk = kop["head"] - np.array([0, 0.78277, -0.047]) * maat
    c_h = (c - hk) / maat if vrouw else c
    if vrouw:
        c_h = c - (kop["head"] - np.array([0, 0.78277, -0.047]))
    weg |= hoofd & (c_h[:, 1] > spullen._onder(c_h[:, 2]) + 0.018)
    nekhoek = ~arm & ~been & (f(kraag) > 0) & (c_h[:, 1] < 0.752)
    sk[nekhoek] = NR["nek"]
    haarlijn = np.where(c_h[:, 2] > -0.02, 0.762 + 0.0 * c_h[:, 2], 0.80 + 0.35 * np.maximum(0, -0.03 - c_h[:, 2]))
    haar = hoofd & (c_h[:, 1] > haarlijn) & (c_h[:, 2] > -0.052)
    oor = np.abs(c_h[:, 0]) > 0.0735
    sk[haar & ~oor] = NR["haar"]
    net.soort = sk
    net.houd(~weg)

    # --- stof over de huid
    T, S = net.driehoeken()
    r = net.v["rust"]
    achter = normalen(r, T)[:, 2]
    zak = smooth(0.03, 0.045, r[:, 1] - heup) * (1 - smooth(0.185, 0.2, r[:, 1] - heup)) * smooth(0.25, 0.7, achter)
    zak *= 1 - smooth(0.112, 0.128, np.abs(r[:, 0]))
    zak *= 1 - 0.55 * np.exp(-(((np.abs(r[:, 0]) - 0.042) / 0.0045) ** 2))
    stof(net, [NR["trui"]], 0.0055 + 0.009 * zak, 26)
    stof(net, [NR["broek"]], 0.0026, 240)
    stof(net, [NR["sok"]], 0.0022, 3)
    stof(net, [NR["haar"]], 0.0045, 3)

    T, S = net.driehoeken()
    delen = [dict(P=net.v["stand"], R=net.v["rust"], W=net.v["w"], F=T, S=S, N=None)]

    # --- spullen op het hoofd: van de ruststand naar de zitstand
    Rh, a, t = M["head"]
    ver = kop["head"] - np.array([0, 0.78277, -0.047])
    naar = lambda P: (P + ver - a) @ Rh.T + t
    wh = lambda n, b="Hoofd": np.eye(len(BOT))[[bi(b)] * n]
    for deel in (1, 2):  # gewone en aerohelm; de app toont er één
        for H, HF, HN, k in spullen.helm(0.985 if vrouw else 1.0, deel == 2):
            # alleen de buitenkant krijgt een eigen plek in de plaat; binnenkant en onderrand zijn effen
            m, hs = H[HF].mean(1), np.full(len(HF), NR[k])
            naar_buiten = (HN[HF].mean(1) * (m - spullen.HART)).sum(1) > 0.012
            hs[(hs == NR["helm"]) & ~naar_buiten & (m[:, 1] < spullen._onder(m[:, 2]) + 0.012)] = NR["zoom"]
            delen.append(dict(P=naar(H), R=H, W=wh(len(H)), F=HF, S=hs, N=HN @ Rh.T, deel=deel, effen=~naar_buiten))
    for P, F, k in spullen.bril():
        delen.append(dict(P=naar(P), R=P, W=wh(len(P)), F=F, S=np.full(len(F), NR[k]), N=None))
    hv = np.unique(L.F[(rust[:, 1] > kop["neck02"][1])[L.F].all(1)])
    Nr = normalen(rust, L.F)
    for P, F in spullen.riempjes(rust[hv] - ver, Nr[hv]):
        delen.append(dict(P=naar(P), R=P, W=wh(len(P)), F=F, S=np.full(len(F), NR["riem"]), N=None))
    if vrouw:
        P, F = spullen.staart()
        w_ = wh(len(P))
        k = smooth(0.05, 0.10, P[:, 2])[:, None]
        delen.append(
            dict(P=naar(P), R=P, W=w_ * (1 - k) + wh(len(P), "Staart") * k, F=F, S=np.full(len(F), NR["haar"]), N=None)
        )

    # --- schoenen, handen en handschoenen van de vorige renner
    J = json.loads(gzip.decompress((Path(__file__).parent / f"{soort}-schoen-hand.json.gz").read_bytes()))["vorm"]
    NAAM = {
        "Binding": "zool", "Part_Boots": "schoen", "Carbon": "zool", "Zipper": "montuur", "Footwear": "schoen",
        "Part_GlovesPalm": "handschoen", "Part_Gloves": "handschoen", "Skin": "huid", "Natural": "nagel",
    }  # fmt: skip
    for naam, q in J.items():
        if not any(x in naam for x in ("shoes", "gloves", "Hands")):
            continue
        P, F = np.array(q["P"]).reshape(-1, 3), np.array(q["I"]).reshape(-1, 3)
        k = next(v for x, v in NAAM.items() if q["mat"].startswith(x))
        schoen = "shoes" in naam
        for s, kant in (("L", -1), ("R", 1)):
            m = (P[:, 0] * kant > 0)[F].all(1)
            if schoen and s == "L":
                m = (P[:, 0] > 0)[F].all(1)  # links = de rechterschoen gespiegeld: beide voeten staan vooruit
            i = np.unique(F[m])
            nr = np.zeros(len(P), int)
            nr[i] = np.arange(len(i))
            Q, G = P[i].copy(), nr[F[m]]
            if schoen and s == "L":
                Q[:, 0] *= -1
                G = G[:, ::-1]
            delen.append(
                dict(P=Q, R=Q, W=wh(len(Q), ("Voet" if schoen else "Hand") + s), F=G, S=np.full(len(G), NR[k]), N=None)
            )
    return (
        delen,
        g,
        dict(kop=kop, heup=heup, hals=hals, vrouw=vrouw, lang=dict(MOUW=MOUW, PIJP=PIJP, SOK=SOK), hoofd=naar),
    )


def samen(delen):
    """Alle delen als één net; per hoek een eigen punt waar soort of deel verschilt."""
    P, R, W, N, F, S, D, E = [], [], [], [], [], [], [], []  # D: 3 = altijd te zien, 1 en 2 = alleen bij die helm
    n = 0
    for d in delen:
        nrm = d["N"] if d["N"] is not None else normalen(d["P"], d["F"])
        P.append(d["P"])
        R.append(d["R"])
        W.append(d["W"])
        N.append(nrm)
        F.append(d["F"] + n)
        S.append(d["S"])
        E.append(d.get("effen", np.zeros(len(d["F"]), bool)))
        D.append(np.full(len(d["P"]), d.get("deel", 3)))
        n += len(d["P"])
    F, S = np.concatenate(F), np.concatenate(S)
    P = np.concatenate(P)
    # driehoeken zonder oppervlak en dubbele weg
    A = np.linalg.norm(np.cross(P[F[:, 1]] - P[F[:, 0]], P[F[:, 2]] - P[F[:, 0]]), axis=1)
    _, een = np.unique(np.sort(F, 1), axis=0, return_index=True)
    goed = np.zeros(len(F), bool)
    goed[een] = True
    goed &= A > 1e-10
    return (
        P,
        np.concatenate(R),
        np.concatenate(W),
        np.concatenate(N),
        F[goed],
        S[goed],
        np.concatenate(D),
        np.concatenate(E)[goed],
    )


def beschilder(P, R, W, F, S, info, uv, maat=2048):
    """-> vlak (soort, verloop, 0) en reliëf als platen."""
    from . import bak

    T, y, x, t, w = bak.raster(uv, maat)
    boven = y > maat / 32  # daarboven staan de effen vlakjes
    y, x, t, w = y[boven], x[boven], t[boven], w[boven]
    van = lambda A: (A[F[t]] * (w[..., None] if A.ndim == 2 else w)).sum(1)
    r, _p, ww = van(R), van(P), van(W)
    s = S[t].copy()
    kop, heup, hals, vrouw = info["kop"], info["heup"], info["hals"], info["vrouw"]
    is_ = lambda *k: np.isin(s, [NR[q] for q in k])
    g = np.full(len(s), 128.0)  # verloop: 128 = de kleur zelf
    h = np.zeros(len(s))
    b = lambda k: ww[:, BOT.index(k)]
    armw = b("BovenarmL") + b("BovenarmR") + b("OnderarmL") + b("OnderarmR")
    langs = lambda a, c: ((r - kop[a]) @ (kop[c] - kop[a])) / ((kop[c] - kop[a]) @ (kop[c] - kop[a]))
    X, Y = np.abs(r[:, 0]), r[:, 1]
    kant = np.sign(r[:, 0])
    al = np.where(r[:, 0] < 0, langs("upperarm01.L", "lowerarm01.L"), langs("upperarm01.R", "lowerarm01.R"))
    dl = np.where(r[:, 0] < 0, langs("upperleg01.L", "lowerleg01.L"), langs("upperleg01.R", "lowerleg01.R"))
    sl = np.where(r[:, 0] < 0, langs("lowerleg01.L", "foot.L"), langs("lowerleg01.R", "foot.R"))
    top = hals[1]
    rh = (Y - heup) / (top - heup)  # 0 = heup, 1 = hals

    # midden en halve diepte en breedte van de romp per hoogte, in rust
    ro = np.isin(S, [NR["trui"]])
    rp = R[np.unique(F[ro])]
    rp = rp[np.abs(rp[:, 0]) < 0.17]
    hg = np.linspace(rp[:, 1].min(), rp[:, 1].max(), 24)
    band = [rp[np.abs(rp[:, 1] - q) < 0.03] for q in hg]
    zmid = np.interp(Y, hg, [(q[:, 2].min() + q[:, 2].max()) / 2 for q in band])
    zdik = np.interp(Y, hg, [(q[:, 2].max() - q[:, 2].min()) / 2 for q in band])
    xdik = np.interp(Y, hg, [np.abs(q[:, 0]).max() for q in band])
    achter = r[:, 2] > zmid

    # --- trui: romp, mouwen, zakken, rits
    tr = is_("trui")
    mouw = tr & (armw > 0.5)
    romp = tr & ~mouw
    g[romp] = 255 * (1 - bak.smooth(0.05, 0.75, rh[romp] + 0.25 * X[romp] / 0.2))
    g[mouw] = 118 * bak.smooth(0.0, 0.62, al[mouw])
    zij = (
        romp
        & (np.abs(r[:, 2] - zmid - 0.1 * zdik) < zdik * (0.18 + 0.34 * bak.smooth(0.85, 0.2, rh)))
        & (X > 0.62 * xdik)
        & (rh < 0.78)
    )
    s[zij] = NR["paneel"]
    schuin = rh - 0.35 * X / 0.2 * np.where(achter, 1, 0.6)
    for m_, dik_ in ((0.43, 0.012), (0.397, 0.004)) if vrouw else ((0.485, 0.012), (0.452, 0.004)):
        s[romp & ~zij & (np.abs(schuin - m_) < dik_)] = NR["bies"]
    s[mouw & (al > info["lang"]["MOUW"] - 0.085)] = NR["bies"]
    s[mouw & (al > info["lang"]["MOUW"] - 0.066)] = NR["paneel"]
    s[romp & (rh < 0.10) & (Y > 0)] = np.where((rh[romp & (rh < 0.10) & (Y > 0)] < 0.085), NR["paneel"], NR["bies"])
    rug = romp & achter
    b_ = 0.036 if vrouw else 0.040
    m = (
        bak.tekst(
            "GARAGEFIETS",
            r[:, 0],
            Y - (heup + (0.665 if vrouw else 0.73) * (top - heup)),
            b_ * (0.55 if vrouw else 0.62),
            0.02,
        )
        > 0.5
    )
    s[rug & m] = NR["opdruk"]
    m = bak.tekst("GF", r[:, 0], Y - (heup + 0.235 * (top - heup)), 0.036, 0.02) > 0.5
    s[rug & m] = NR["opdruk"]
    m = bak.tekst("GARAGEFIETS", -r[:, 0], Y - (heup + 0.66 * (top - heup)), 0.0185, 0.02) > 0.5
    s[romp & ~achter & m] = NR["opdruk"]
    rits = romp & ~achter & (X < 0.006)
    h[rits] += 0.0009 + 0.0004 * np.sign(np.sin(Y[rits] * 2 * np.pi / 0.004))
    s[romp & ~achter & (X < 0.0022)] = NR["montuur"]
    # zakken op de rug: bovenrand en twee stiksels
    zy = Y - heup
    in_z = rug & (X < 0.128) & (zy > 0.03) & (zy < 0.20)
    h[rug & (np.abs(zy - 0.192) < 0.0045) & (X < 0.128)] += 0.0014
    h[in_z & (np.abs(X - 0.042) < 0.0016)] -= 0.0011
    h[in_z & (np.abs(X - 0.124) < 0.0016)] -= 0.0011
    # naad van de mouw en de zijpanelen
    h -= 0.0010 * np.exp(-(((armw - 0.42) / 0.035) ** 2)) * tr
    # plooien: dwars op de buik en onder de arm, en lange trekplooien over de rug
    buik = romp * (~achter) * bak.smooth(0.62, 0.25, rh)
    h += 0.0016 * buik * bak.ruis(r + [0, 0, 0], (0.16, 0.017, 0.12), 3)
    oksel = tr * np.exp(-(((armw - 0.4) / 0.28) ** 2))
    schuinP = np.stack([r[:, 0] + 0.6 * kant * Y, Y - 0.8 * X, r[:, 2]], 1)
    h += 0.0013 * oksel * bak.ruis(schuinP, (0.09, 0.013, 0.08), 5)
    h += 0.0007 * romp * bak.ruis(schuinP, (0.14, 0.03, 0.12), 9)
    mk = np.stack([al, r[:, 2], Y], 1)
    h += 0.0009 * mouw * bak.ruis(mk, (0.05, 0.05, 0.1), 11)

    # --- broek: zijbaan met opdruk, band onderaan, plooien in de lies
    br = is_("broek")
    br & (dl > 0.12)
    rz = r[:, 2] - np.where(
        r[:, 0] < 0,
        kop["upperleg01.L"][2] + dl * (kop["lowerleg01.L"] - kop["upperleg01.L"])[2],
        kop["upperleg01.R"][2] + dl * (kop["lowerleg01.R"] - kop["upperleg01.R"])[2],
    )
    rx = X - np.abs(
        np.where(
            r[:, 0] < 0,
            kop["upperleg01.L"][0] + dl * (kop["lowerleg01.L"] - kop["upperleg01.L"])[0],
            kop["upperleg01.R"][0] + dl * (kop["lowerleg01.R"] - kop["upperleg01.R"])[0],
        )
    )
    zijb = br & (np.abs(rz) < 0.034) & (rx > 0)
    s[zijb] = NR["broekopdruk"]
    PIJP = info["lang"]["PIJP"]
    s[br & (dl > PIJP - 0.075)] = NR["trui"]
    g[br & (dl > PIJP - 0.075)] = 128
    s[br & (dl > PIJP - 0.080) & (dl < PIJP - 0.068)] = NR["bies"]
    lengte = np.linalg.norm(kop["lowerleg01.L"] - kop["upperleg01.L"])
    m = bak.tekst("GARAGEFIETS", (dl - 0.355) * lengte, -rz * np.where(r[:, 0] < 0, -1, 1) * 1.0, 0.020, 0.03) > 0.5
    s[br & (rx > 0) & m & (dl < PIJP - 0.085)] = NR["opdruk"]
    h -= 0.0008 * (br & (np.abs(np.abs(rz) - 0.035) < 0.0016) & (rx > 0))
    lies = br * np.exp(-(((dl - 0.02) / 0.13) ** 2)) * bak.smooth(0.02, -0.05, r[:, 2] - kop["upperleg01.L"][2])
    h += 0.0016 * lies * bak.ruis(r, (0.12, 0.012, 0.12), 21)
    h += 0.0006 * br * bak.ruis(np.stack([dl, r[:, 0], r[:, 2]], 1), (0.07, 0.08, 0.08), 23)

    # --- sok, handschoen, huid, haar
    so = is_("sok")
    SOK = info["lang"]["SOK"]
    s[so & (sl > SOK + 0.035) & (sl < SOK + 0.062)] = NR["sokstreep"]
    s[so & (sl > SOK + 0.074) & (sl < SOK + 0.084)] = NR["bies"]
    h += 0.0004 * so * np.sin(np.arctan2(rz, rx) * 70) * bak.smooth(SOK + 0.10, SOK + 0.02, sl)
    hu = is_("huid", "nek", "arm", "knie", "scheen", "lip")
    vlek = bak.ruis(r, (0.03,) * 3, 31) + 0.6 * bak.ruis(r, (0.011,) * 3, 32)
    g[hu] = 128 + 9 * vlek[hu]
    q = r - (kop["head"] - np.array([0, 0.78277, -0.047]))  # stelsel van het hoofd
    hf = hu & (q[:, 1] > 0.70) & (X < 0.12)
    if not vrouw:  # stoppels
        st = (
            bak.smooth(0.775, 0.755, q[:, 1] - 0.45 * np.maximum(0, X - 0.03))
            * bak.smooth(0.0, -0.05, q[:, 2])
            * bak.smooth(0.715, 0.735, q[:, 1])
        )
        g[hf] -= 34 * st[hf]
    col = (q[:, 1] < 0.703 + 0.5 * (q[:, 2] + 0.05)) & (q[:, 1] < 0.752)  # tot waar een nekwarmer komt
    s[is_("nek", "huid") & (X < 0.12) & (q[:, 1] > 0.55)] = NR["huid"]
    s[is_("huid") & col & (X < 0.12) & (q[:, 1] > 0.55)] = NR["nek"]
    lip = hf & (((q[:, 1] - 0.7525) / 0.0085) ** 2 + (X / 0.024) ** 2 < 1) & (q[:, 2] < -0.13)
    s[lip] = NR["lip"]
    knieschijf = is_("knie", "scheen") * np.exp(
        -(
            (
                np.linalg.norm(
                    r - np.where(r[:, :1] < 0, kop["lowerleg01.L"], kop["lowerleg01.R"]) - [0, 0.02, -0.05], axis=1
                )
                / 0.045
            )
            ** 2
        )
    )
    g += 14 * knieschijf
    ha = is_("haar")
    lok = bak.ruis(np.stack([r[:, 0] * 1.0, r[:, 1] * 0.25, r[:, 2] * 0.5], 1), (0.0035,) * 3, 41)
    h += 0.0007 * ha * lok
    g[ha] = 128 + 60 * lok[ha]
    hs = is_("handschoen", "schoen")
    h += 0.0003 * hs * bak.ruis(r, (0.006,) * 3, 51)
    he = is_("helm")
    s[he & (r[:, 1] < spullen._onder(r[:, 2]) + 0.015)] = NR["helmbies"]
    # weefsel: heel lichte korrel zodat stof niet op plastic lijkt
    st = is_("trui", "bies", "opdruk", "broek", "paneel", "broekopdruk", "sok", "sokstreep")
    h += 0.00012 * st * bak.ruis(r, (0.0021,) * 3, 61)

    vlak = np.zeros((maat, maat, 3), "u1")
    vlak[y, x, 0] = s
    vlak[y, x, 1] = np.clip(g, 0, 255)
    Hh = np.zeros((maat, maat), "f4")
    Hh[y, x] = h
    N = bak.reliëf(Hh, T, uv, P, F, maat)
    vol = np.zeros((maat, maat), bool)
    vol[y, x] = True
    vlak = bak.dicht(vlak, vol)
    for i in range(len(SOORT)):  # effen vlakjes
        vlak[: maat // 32, i * maat // 32 : (i + 1) * maat // 32] = (i, 128, 0)
    N[~vol] = (128, 128, 255)
    return vlak, bak.dicht(N, vol, 6), T


def schrijf_glb(pad, P, N, UV, W, F, gew, schaduw, deel):
    """Kleine glb: één net, skelet met botten die in de bindstand niet gedraaid zijn."""
    k = np.argsort(-W, 1)[:, :4]
    w = np.take_along_axis(W, k, 1)
    w[w < 0.02] = 0
    w /= w.sum(1, keepdims=True)
    w8 = np.round(w * 255).astype(int)
    w8[:, 0] += 255 - w8.sum(1)
    k[w8 == 0] = 0
    blok, zicht, acc = b"", [], []

    def zet_(a, typ, comp, norm=False, doel=34962, grens=False):
        nonlocal blok
        a = np.ascontiguousarray(a)
        rauw = a.tobytes()
        blok += b"\0" * (-len(blok) % 4)
        zicht.append(
            {"buffer": 0, "byteOffset": len(blok), "byteLength": len(rauw)} | ({"target": doel} if doel else {})
        )
        if doel == 34962 and a.ndim == 2:
            zicht[-1]["byteStride"] = a.shape[1] * a.itemsize
        blok += rauw
        q = {"bufferView": len(zicht) - 1, "componentType": comp, "count": len(a), "type": typ}
        if norm:
            q["normalized"] = True
        if grens:
            q |= {"min": a.min(0).tolist(), "max": a.max(0).tolist()}
        acc.append(q)
        return len(acc) - 1

    attr = {
        "POSITION": zet_(P.astype("<f4"), "VEC3", 5126, grens=True),
        "NORMAL": zet_(np.c_[np.round(N * 32767), np.zeros(len(N))].astype("<i2"), "VEC3", 5122, True),
        "TEXCOORD_0": zet_(np.round(np.clip(UV, 0, 1) * 65535).astype("<u2"), "VEC2", 5123, True),
        "COLOR_0": zet_(
            np.c_[np.round(np.repeat(np.c_[np.clip(schaduw, 0, 1)], 3, 1) * 255), deel * 85].astype("u1"),
            "VEC4",
            5121,
            True,
        ),
        "JOINTS_0": zet_(k.astype("u1"), "VEC4", 5121),
        "WEIGHTS_0": zet_(w8.astype("u1"), "VEC4", 5121, True),
    }
    idx = zet_(
        F.reshape(-1).astype("<u2" if len(P) < 65536 else "<u4"), "SCALAR", 5123 if len(P) < 65536 else 5125, doel=34963
    )
    ibm = np.tile(np.eye(4), (len(BOT), 1, 1))
    for i, b in enumerate(BOT):
        ibm[i, 3, :3] = -np.asarray(gew[b])
    inv = zet_(ibm.reshape(-1, 16).astype("<f4"), "MAT4", 5126, doel=None)
    m = len(BOT)
    j = {
        "asset": {"version": "2.0", "generator": "Garagefiets tools/mensen"},
        "scene": 0,
        "scenes": [{"nodes": [m, *range(m)]}],
        "nodes": [{"name": b, "translation": [float(v) for v in gew[b]]} for b in BOT] + [{"name": "Renner", "mesh": 0, "skin": 0}],
        "skins": [{"inverseBindMatrices": inv, "joints": list(range(m)), "skeleton": 0}],
        "meshes": [{"primitives": [{"attributes": attr, "indices": idx, "material": 0}]}],
        "materials": [{"name": "Renner"}],
        "accessors": acc,
        "bufferViews": zicht,
        "buffers": [{"byteLength": len(blok) + (-len(blok) % 4)}],
    }  # fmt: skip
    del j["skins"][0]["skeleton"]
    blok += b"\0" * (-len(blok) % 4)
    js = json.dumps(j, separators=(",", ":")).encode()
    js += b" " * (-len(js) % 4)
    uit = struct.pack("<III", 0x46546C67, 2, 28 + len(js) + len(blok)) + struct.pack("<II", len(js), 0x4E4F534A) + js
    Path(pad).write_bytes(uit + struct.pack("<II", len(blok), 0x004E4942) + blok)


def maak(soort, uitmap="web3d/packs/rider", maat=2048):
    import cv2

    from . import bak

    delen, g, info = bouw(soort)
    P, R, W, N, F, S, D, E = samen(delen)
    effen = [NR[k] for k in ("riem", "montuur", "zool", "nagel", "lens", "helmbinnen", "schoen", "handschoen", "zoom")]
    hand = (W[F].mean(1)[:, [BOT.index("HandL"), BOT.index("HandR")]].sum(1) > 0.99) & (S == NR["huid"])
    plat = np.isin(S, effen) | hand | (D[F[:, 0]] == 2) | E
    uv, schaduw = bak.uitvouwen(P, F, S, plat, (S == NR["helm"]) & ~plat, D[F[:, 0]] == 2)
    vlak, rel, T = beschilder(P, R, W, F, S, info, uv, maat)
    schoen = np.unique(F[np.isin(S, [NR["schoen"], NR["handschoen"]])])
    schaduw[schoen] = 0.45 + 0.55 * schaduw[schoen]
    # punten splitsen op de naden van het plaatje
    sleutel = np.c_[F.reshape(-1), np.round(uv.reshape(-1, 2) * 65535).astype(int)]
    een, terug = np.unique(sleutel, axis=0, return_inverse=True)
    terug = terug.reshape(-1)
    F2 = terug.reshape(-1, 3)
    UV = een[:, 1:] / 65535
    UV[:, 1] = 1 - UV[:, 1]  # glTF: v = 0 bovenaan
    i = een[:, 0]
    gew = {"Bekken": (0, info["kop"]["root"][1] * 0 + g["been.L"][0][1], g["been.L"][0][2])}
    sch = (np.array(g["arm.L"][0]) + g["arm.R"][0]) / 2
    gew["Borst"] = gew["Bekken"] + 0.52 * (sch - gew["Bekken"])
    gew["Nek"], gew["Hoofd"] = g["nek"], g["hoofd"]
    gew["Staart"] = info["hoofd"](np.array([[0, 0.835, 0.075]]))[0]
    for s in "LR":
        for q, v in zip(("Bovenarm", "Onderarm", "Hand"), g[f"arm.{s}"]):
            gew[q + s] = v
        for q, v in zip(("Dij", "Scheen", "Voet"), g[f"been.{s}"]):
            gew[q + s] = v
    uit = Path(uitmap)
    schrijf_glb(uit / f"{soort}.glb", P[i], N[i], UV, W[i], F2, gew, schaduw[i], D[i])
    cv2.imwrite(str(uit / f"{soort}-vlak.png"), vlak[..., ::-1], [cv2.IMWRITE_PNG_COMPRESSION, 9])
    cv2.imwrite(str(uit / f"{soort}-relief.jpg"), rel[..., ::-1], [cv2.IMWRITE_JPEG_QUALITY, 88])
    print(soort, "driehoeken", len(F2), "punten", len(i), "beeldpunten gevuld", round(float((T >= 0).mean()), 3))
    return dict(P=P[i], F=F2, UV=UV, vlak=vlak, rel=rel, S=S, ao=schaduw[i])


if __name__ == "__main__":
    maak(*sys.argv[1:3])
