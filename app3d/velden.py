"""Perceelkeuze op basis van tags, optionele Copernicus CTY-rasters en streek."""

from collections import Counter
import math
from pathlib import Path
import cv2, numpy as np
from .europa import STYLES, key, tag, rgb

COLORS = {
    'wheat': 'd5b057',
    'barley': 'ccbd72',
    'maize': '7c9835',
    'roots': '708640',
    'sunflower': 'b5a232',
    'rape': 'd4c733',
    'meadow': '789d47',
    'vine': '928549',
    'apple': '83974a',
    'olive': 'a29758',
    'forest': '385224',
    'heather': '896579',
    'reeds': '72804d',
    'fallow': 'a88457',
}
CODES = {
    1110: 'wheat',
    1120: 'barley',
    1130: 'maize',
    1150: 'barley',
    1210: 'roots',
    1220: 'roots',
    1310: 'roots',
    1320: 'roots',
    1410: 'sunflower',
    1420: 'roots',
    1430: 'rape',
}
TAGS = {
    k: v
    for v, words in {
        'wheat': 'wheat winter_wheat grain cereal cereals spelt grain_crops',
        'barley': 'barley oats oat rye',
        'maize': 'corn maize sweetcorn silage_maize',
        'roots': 'potatoes potato carrot sugar_beet beet vegetables cabbage peas soybean soybeans',
        'meadow': 'grass hay pasture grassland grazing clover alfalfa',
        'rape': 'rape rapeseed oilseed_rape canola',
        'sunflower': 'sunflower sunflowers',
        'olive': 'olives olive_trees olive',
        'apple': 'fruit apples apple_trees apple pear_trees pears cherry_trees',
        'vine': 'grapes vines grape',
        'fallow': 'fallow bare_soil',
    }.items()
    for k in words.split()
}


def explicit(t):
    """Het gewas dat de kaart zelf noemt, of None."""
    if t.get('landuse') == 'vineyard':
        return 'vine'
    for k in ('crop', 'produce', 'trees', 'orchard', 'species'):
        c = tag(t, k).replace(' ', '_')
        if c in TAGS:
            return TAGS[c]
        if 'olive' in c or 'olea_europaea' in c:
            return 'olive'
    if t.get('landuse') in ('orchard', 'plant_nursery'):
        return 'apple'
    if t.get('landuse') == 'meadow':
        return 'meadow'


def copernicus(folder, lat, lon):
    """Eén lokale band, CTY 10 m. Alleen geselecteerde pixels, zonder HTTP."""
    out = np.zeros(len(lat), np.int32)
    if folder is None or not len(out):
        return out
    files = sorted(Path(folder).glob('*.tif'), reverse=True)
    if not files:
        return out
    import rasterio
    from rasterio.warp import transform, transform_bounds

    for f in files:
        try:
            with rasterio.open(f) as ds:
                a, b, c, d = transform_bounds(ds.crs, 'EPSG:4326', *ds.bounds)
                sel = np.flatnonzero((lon >= a) & (lon < c) & (lat > b) & (lat <= d) & (out == 0))
                if not len(sel):
                    continue
                xx, yy = transform('EPSG:4326', ds.crs, lon[sel], lat[sel])
                rr, cc = rasterio.transform.rowcol(ds.transform, xx, yy)
                rr = np.asarray(rr)
                cc = np.asarray(cc)
                keep = (rr >= 0) & (cc >= 0) & (rr < ds.height) & (cc < ds.width)
                sel, rr, cc = sel[keep], rr[keep], cc[keep]
                groups = (rr // 512) * (ds.width // 512 + 1) + cc // 512
                order = np.argsort(groups)
                for inds in np.split(order, np.flatnonzero(np.diff(groups[order])) + 1):
                    if not inds.size:
                        continue
                    y0 = int(rr[inds[0]] // 512) * 512
                    x0 = int(cc[inds[0]] // 512) * 512
                    val = ds.read(1, window=((y0, y0 + 512), (x0, x0 + 512)))[rr[inds] - y0, cc[inds] - x0]
                    use = np.isin(val, list(CODES))
                    out[sel[inds[use]]] = val[use]
        except Exception as ex:
            print('Gewaskaart overgeslagen', f.name, ex)
    return out


GEWAS = ('wheat', 'barley', 'maize', 'rape', 'sunflower')
RIJEN = (6.4, 10.9)  # m van de wegrand tot het midden van een rij akkervakken van 5 m


class Parcels:
    """Percelen en gewassen. Elk stuk land krijgt één gewas en één rijrichting, zodat een akker er als één akker
    uitziet."""

    def __init__(self, kit):
        self.items = [('', 0, 0.0, 0.0, 'achtergrond', 0, 1.0)]
        self.kit = kit
        self.counts = Counter()

    def register(self, t, oid, pts, cls, ir, d, side):
        """Voegt een stuk land uit de kaart toe en kiest het gewas: eerst de tags, anders wat in de streek gewoon is. ->
        perceelnummer, 0 als er niets op groeit"""
        if cls not in ('farmland', 'forest', 'meadow', 'heath', 'wetland'):
            return 0
        z = self.kit.zone(ir)
        seed = key('land', oid if oid else tuple(np.round(pts[0], 1)), z)
        rng = np.random.default_rng(seed)
        source = 'OSM'
        crop = explicit(t)
        if cls == 'forest':
            crop = 'forest'
        if cls == 'heath':
            crop = 'heather'
        if cls == 'wetland':
            crop = 'reeds'
        if cls == 'meadow':
            crop = 'meadow'
        words = ' '.join(tag(t, k) for k in ('leaf_type', 'wood', 'trees', 'genus', 'species'))
        rate = 0.68 if z in ('alpen', 'noords', 'baltisch') else 0.24
        if any(s in words for s in ('needle', 'conifer', 'spruce', 'pinus', 'picea')):
            rate = 0.98
        elif any(s in words for s in ('broad', 'deciduous', 'oak', 'fagus', 'quercus')):
            rate = 0.015
        elif 'mixed' in words:
            rate = 0.46
        if not crop:
            source = 'stijl'
            obs = self.kit.observe(ir * 2, side, 58) if d < 125 else {}
            crop = str(rng.choice(STYLES[z][-1].split()))
            if obs.get('dry', 0) > 0.28 and obs.get('coverage', 0) > 0.35 and obs.get('veg_high', 0) < 0.24:
                crop = str(rng.choice(['wheat', 'barley']))
                source = 'fototint'
        vec = np.diff(pts, axis=0)
        edge = vec[np.argmax(np.linalg.norm(vec, axis=1))]
        angle = math.atan2(-edge[1], edge[0]) % math.pi
        try:
            angle = math.radians(90 - float(t['direction'])) % math.pi
        except (ValueError, TypeError, KeyError):
            pass
        self.items.append((crop, oid, angle, rate, source, seed, rng.uniform(0.91, 1.08)))
        return len(self.items) - 1

    def paint(self, C, land, names, ix, mask, dist, nidx, F, GX, GZ, folder):
        """Kleurt de percelen op het terrein. Landbouwgrond die de kaart niet als perceel kent, wordt in vakken
        verdeeld."""

        def match(c):
            return land == names.index(c) + 1

        field = match('farmland') & mask
        valid = (field | match('forest') | match('meadow') | match('heath') | match('wetland')) & mask
        ix[~valid] = 0
        yy, xx = np.nonzero(field & (ix == 0))
        if len(yy):
            ids = (yy // 34) * (ix.shape[1] // 28 + 1) + xx // 28
            blocks, first, where = np.unique(ids, return_index=True, return_inverse=True)
            nums = []
            for ident, p in zip(blocks, first):
                zj = self.kit.zone(nidx[yy[p], xx[p]])
                r = np.random.default_rng(key('wc', int(ident)))
                nums.append(len(self.items))
                self.items.append(
                    (
                        str(r.choice(STYLES[zj][-1].split())),
                        0,
                        float(r.choice([0, 0.28, -0.38, 1.57])),
                        0.0,
                        'WorldCover',
                        0,
                        1.0,
                    )
                )
            ix[yy, xx] = np.array(nums)[where.ravel()]
        pending = np.array([p[4] in ('stijl', 'fototint', 'WorldCover') for p in self.items])
        if folder and Path(folder).exists():
            i, j = np.nonzero(pending[ix] & field)
            la, lo = F.latlon(GX[i, j], GZ[i, j])
            codes = copernicus(folder, la, lo)
            votes = Counter(zip(ix[i, j][codes > 0], codes[codes > 0]))
            total = Counter(ix[i, j])
            seen = set()
            for (p, code), n in votes.most_common():
                if p in seen or n < max(2, 0.27 * total[p]):
                    continue
                a = list(self.items[p])
                a[0] = CODES[code]
                a[4] = 'CTY'
                self.items[p] = tuple(a)
                seen.add(p)
        self.ix = ix
        self.rate = np.array([a[3] for a in self.items])
        self.angles = np.array([a[2] for a in self.items])
        self.cats = [''] + list(COLORS)
        self.idx = np.array([self.cats.index(p[0]) for p in self.items], np.uint8)[ix]
        for landname, plant in [('forest', 'forest'), ('meadow', 'meadow'), ('wetland', 'reeds'), ('heath', 'heather')]:
            self.idx[match(landname) & (ix == 0)] = self.cats.index(plant)
        palette = np.array([[0, 0, 0]] + [rgb(COLORS[k]) for k in self.cats[1:]], np.float32)
        factors = np.array([p[6] for p in self.items], np.float32)
        i, j = np.nonzero(valid)
        a = self.angles[ix[i, j]]
        across = GX[i, j] * np.sin(a) + GZ[i, j] * np.cos(a)
        bands = 1 + 0.032 * np.sin(across * 0.48) + 0.018 * np.sin(across * 0.17)
        C[i, j] = palette[self.idx[i, j]] * (factors[ix[i, j]] * bands)[:, None]
        # heide: bruingroen met paarse vlekken. Eén kleur werd in het felle licht een roze vlakte.
        hei = self.idx[i, j] == self.cats.index('heather')
        if hei.any():
            i, j = i[hei], j[hei]
            m = self.heivlek(GX[i, j], GZ[i, j])[:, None]
            C[i, j] = np.array(rgb('66613c')) * (1 - m) + np.array(rgb('6e4f62')) * m
        for i in np.unique(ix[field]):
            if i:
                self.counts[self.items[i][0]] += 1

    @staticmethod
    def heivlek(x, z):
        """0 = gras en kale grond, 1 = dichte struikheide."""
        q = (
            np.sin(x * 0.071 + 1.7 * np.sin(z * 0.043))
            + np.sin(z * 0.087 - 1.3 * np.sin(x * 0.051))
            + 0.6 * np.sin(x * 0.21 + z * 0.17)
        )
        return np.clip(0.55 + 0.42 * q, 0, 1)

    def uv(self, pos, x0, z0, cell):
        cols = np.clip(np.rint((pos[:, 0] - x0) / cell).astype(int), 0, self.ix.shape[1] - 1)
        rows = np.clip(np.rint((pos[:, 2] - z0) / cell).astype(int), 0, self.ix.shape[0] - 1)
        ix = self.ix[rows, cols]
        k = self.idx[rows, cols]
        soil = np.select([np.isin(k, [1, 2]), np.isin(k, [3, 4, 5, 6, 8, 9, 10, 14]), k == 7], [1.0, 2.0, 3.0], 0.0)
        return np.column_stack((soil, self.angles[ix]))

    def _rand(self, ok, dist, half, xs, zs, normal, h_at, put, route):
        """De rand van een akker: rijen gewas evenwijdig aan de weg. Op het raster van 5 m werd die rand een zaagtand (tot 15.10)."""
        rx, rz, rh, dubbel = route
        hx, hz = np.gradient(rx), np.gradient(rz)
        L = np.maximum(1e-6, np.hypot(hx, hz))
        hx, hz = hx / L, hz / L
        s = np.r_[0, np.cumsum(np.hypot(np.diff(rx), np.diff(rz)))]
        i = np.unique(np.searchsorted(s, np.arange(0, s[-1], 4.8)).clip(0, len(rx) - 1))
        i = i[~np.asarray(dubbel, bool)[i]]
        x0, z0, cel = xs[0], zs[0], xs[1] - xs[0]
        for kant in (-1, 1):
            for af in RIJEN:
                uit = rh[i] + af
                x, z = rx[i] - kant * hz[i] * uit, rz[i] + kant * hx[i] * uit
                c, r = np.rint((x - x0) / cel).astype(int), np.rint((z - z0) / cel).astype(int)
                goed = (c > 0) & (r > 0) & (c < len(xs) - 1) & (r < len(zs) - 1)
                c, r = c.clip(0, len(xs) - 1), r.clip(0, len(zs) - 1)
                # niet waar een ander stuk route (bocht, haarspeld) dichterbij ligt
                goed &= ok[r, c] & (dist[r, c] > half[r, c] + af - 3.5) & (normal[r, c, 1] > 0.86)
                goed &= np.isin(self.idx[r, c], [self.cats.index(k) for k in GEWAS])
                g = np.flatnonzero(goed)
                y = h_at(x[g], z[g]) if len(g) else []
                for q, hoogte in zip(g, y):
                    k = self.cats[self.idx[r[q], c[q]]]
                    j = i[q]
                    put(k, x[q], z[q], hoogte, 1.01, math.atan2(-hz[j], hx[j]) % math.pi, normal[r[q], c[q]], True)

    def populate(self, ok, dist, half, xs, zs, normal, h_at, T, route=None):
        """Zet planten en losse dingen (balen, houtstapels, bloemen) op de percelen, dichtbij de weg dichter dan veraf.
        `route` geeft ook de rand langs de weg."""
        rng = np.random.default_rng(907)
        types = Counter()

        def put(name, x, z, y, s, ang, n, tilt=False):
            args = [round(float(t), 3) for t in (x, y, z, s, ang)]
            if tilt:
                args.extend([round(float(n[0]), 3), round(float(n[2]), 3)])
            T(x, z)['inst'].setdefault('eu_' + name, []).append(args)
            types[name] += 1

        if route is not None:
            self._rand(ok, dist, half, xs, zs, normal, h_at, put, route)
        ii, jj = np.nonzero(ok & (self.idx > 0) & (dist < 125) & (normal[:, :, 1] > 0.86) & (dist > half + 3.9))
        yy = h_at(xs[jj], zs[ii])
        for i, j, y in zip(ii, jj, yy):
            x, z = xs[j], zs[i]
            k = self.cats[self.idx[i, j]]
            a = self.angles[self.ix[i, j]]
            d = dist[i, j]
            n = normal[i, j]
            theta = rng.random() * 6.28

            def add(name, s=1, t=None, tilt=False):
                put(name, x, z, y, s, theta if t is None else t, n, tilt)

            if k in ('apple', 'olive'):
                if (i + j) % 2 == 0:
                    add(k, rng.uniform(0.83, 1.08))
            elif k == 'forest':
                if d < 49 and rng.random() < 0.30:
                    add('fern', rng.uniform(0.8, 1.5))
                if 11 < d < 43 and rng.random() < 0.003:
                    add('woodpile', 1, a)
            elif k == 'meadow':
                if d < 42 and rng.random() < 0.54:
                    add('meadow', rng.uniform(0.92, 1.15), a, True)
                if d < 31 and rng.random() < 0.2:
                    add('flowers', rng.uniform(0.76, 1.21))
                if 14 < d < 89 and rng.random() < 0.010:
                    add('bale' if j % 4 else 'silage', 1, a)
                if 29 < d < 90 and rng.random() < 0.0009:
                    add('hayrack', 1, a)
            elif k == 'heather':
                # lage struiken, dicht bij elkaar waar de grond paars is
                m = float(self.heivlek(x, z))
                for _ in range(rng.poisson((4.4 if d < 24 else 2.2 if d < 52 else 0.8) * (0.25 + 0.9 * m))):
                    u, v = rng.uniform(-2.5, 2.5, 2)
                    put(
                        k,
                        x + u,
                        z + v,
                        y - (u * n[0] + v * n[2]) / max(0.5, n[1]),
                        rng.uniform(0.9, 1.7),
                        rng.random() * 6.28,
                        n,
                    )
            elif k == 'reeds':
                if d < 44 and rng.random() < 0.52:
                    add(k, rng.uniform(0.74, 1.4))
            elif k == 'vine':
                if d < 85:
                    for q in (-1.25, 1.25):
                        u, v = q * math.sin(a), q * math.cos(a)
                        height = y - (u * n[0] + v * n[2]) / max(0.5, n[1])
                        if d < 30 and n[1] > 0.99 and d > half[i, j] + 6:
                            # Staanders en blad samen. Vervang hier óók de standaarddraden.
                            c, s = math.cos(a), math.sin(a)
                            for dx in (-1.25, 1.25):
                                du, dv = dx * c, -dx * s
                                hi = height - (du * n[0] + dv * n[2]) / n[1]
                                waarden = (
                                    x + u + du,
                                    hi,
                                    z + v + dv,
                                    0.922,
                                    a,
                                    (-n[0] * c + n[2] * s) / n[1],
                                    (-n[0] * s - n[2] * c) / n[1],
                                )
                                T(x + u + du, z + v + dv)['inst'].setdefault('bd_druiven', []).append(
                                    [round(float(t), 3) for t in waarden]
                                )
                                types['bd_druiven'] += 1
                            continue
                        for name in ('vine', 'trellis'):
                            put(name, x + u, z + v, height, 1, a, n, True)
            elif k in ('fallow', 'roots') and d < 45 and d > half[i, j] + 5 and n[1] > 0.98:
                # Projecteer de twee lokale assen op het perceel. De hoeken blijven binnen een rastercel.
                c, s = math.cos(a), math.sin(a)
                maat = 1 / (abs(c) + abs(s))
                tx, tz = (-n[0] * c + n[2] * s) / n[1], (-n[0] * s - n[2] * c) / n[1]
                model = 'bd_voren' if k == 'fallow' else 'bd_aardappels'
                T(x, z)['inst'].setdefault(model, []).append([round(float(v), 3) for v in (x, y, z, maat, a, tx, tz)])
                types[model] += 1
            elif route is not None and k in GEWAS and d < half[i, j] + RIJEN[-1] + 1.0:
                pass  # hier staan de rijen langs de weg al (_rand)
            elif k != 'fallow' and d < 68:
                add(k, 1.01, a, True)
                if k in ('sunflower', 'maize') and d < 22 and rng.random() < 0.53:
                    add('corn' if k == 'maize' else 'helianthus', rng.uniform(0.81, 1.04))
        self.placements = types


def ambient(path, x0, z0, x1, z1, footprints, tiles):
    """Tekent een zachte schaduwkaart van bovenaf: donker onder huizen, struiken en bomen. -> ligging van de kaart (x,
    z, breedte, hoogte)"""
    step = max(0.72, (x1 - x0) / 4090, (z1 - z0) / 4090)
    w = math.ceil((x1 - x0) / step) + 1
    h = math.ceil((z1 - z0) / step) + 1
    a = np.full((h, w), 255, np.uint8)
    from .woodland import KINDS

    for t in tiles.values():
        for k, ps in t['inst'].items():
            if k not in (*KINDS, 'bush', 'hedge', 'eu_hazel'):
                continue
            for x, y, z, s, b, *_ in ps:
                u, v = round((x - x0) / step), round((z - z0) / step)
                if k == 'hedge':
                    dx, dz = round(s * math.cos(b) * 0.5 / step), round(-s * math.sin(b) * 0.5 / step)
                    cv2.line(a, (u + dx, v + dz), (u - dx, v - dz), 85, max(1, round(1.4 / step)))
                else:
                    radius = {'bush': 0.8, 'eu_apple': 1.39, 'eu_olive': 1.35, 'eu_poplar': 1.61}.get(k, 2.7)
                    cv2.circle(a, (u, v), max(1, round(radius * s / step)), 100, -1)
                    cv2.circle(a, (u, v), 1, 38, -1)
    for p in footprints:
        cv2.fillPoly(a, [np.int32(np.rint((p - [x0, z0]) / step))], 25)
    v = cv2.addWeighted(
        cv2.GaussianBlur(a, (0, 0), max(0.55, 0.89 / step)),
        0.6,
        cv2.GaussianBlur(a, (0, 0), max(1.0, 4.5 / step)),
        0.4,
        0,
    )
    cv2.imwrite(str(path), v)
    return [x0 - 0.5 * step, z0 - 0.5 * step, w * step, h * step]
