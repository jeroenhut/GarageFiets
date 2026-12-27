"""Optional local data sources. Coordinates of GeoJSON and photos are WGS84.
Use bounded regional extracts. No provider keys or network are needed here.
"""

import math
import json
import gzip

import cv2
import numpy as np

from . import analyze


def _read(path):
    try:
        return json.loads(path.read_bytes())
    except (OSError, ValueError) as exc:
        print(f'{path.name} overgeslagen', exc)
        return {}


class Buildings:
    """Match measured heights to a footprint, never to the closest centroid alone."""

    def __init__(self, folder, frame):
        self.items = []
        self.index = None
        if not folder.exists():
            return
        from shapely import STRtree, Polygon

        for path in sorted(folder.glob('*.geojson')):
            data = _read(path)
            if not isinstance(data, dict):
                continue
            for f in data.get('features') or []:
                try:
                    p = f['properties']
                    height = float(p.get('height') or p.get('height_m'))
                    if not 2.45 <= height <= 350:
                        continue
                    geom = f['geometry']
                    if geom['type'] not in ('Polygon', 'MultiPolygon'):
                        continue
                    groups = geom['coordinates']
                    for rings in [groups] if geom['type'] == 'Polygon' else groups:

                        def points(ring):
                            ll = np.asarray(ring, float)
                            return np.column_stack(frame.xz(ll[:, 1], ll[:, 0]))

                        poly = Polygon(points(rings[0]), [points(r) for r in rings[1:]])
                        if poly.is_valid and poly.area > 4:
                            self.items.append((poly, height, str(p.get('source') or path.stem)[:60]))
                except (KeyError, AttributeError, IndexError, TypeError, ValueError):
                    continue
        if self.items:
            self.index = STRtree([p[0] for p in self.items])

    def enrich(self, footprint, tags):
        """Vult een gebouw zonder hoogte aan uit eigen gegevens, als de omtrekken genoeg overlappen. Anders komen de
        tags ongewijzigd terug."""
        if self.index is None or tags.get('height') or tags.get('building:levels'):
            return tags
        from shapely import Polygon

        shape = Polygon(footprint)
        if not shape.is_valid or shape.area < 4:
            return tags
        best = 0.55
        result = tags
        for i in self.index.query(shape):
            poly, h, source = self.items[i]
            overlap = shape.intersection(poly).area
            ratio = overlap / (shape.area + poly.area - overlap)
            if ratio > best:
                best = ratio
                result = {**tags, 'height': str(h), 'gf_source': source}
        return result


def canopy(folder, frame, tiles):
    """Past de grootte van bomen aan op gemeten boomhoogtes uit eigen GeoTIFF's. -> aantal aangepaste bomen"""
    if not folder.exists():
        return 0
    from .elevation import LocalDTM

    layer = LocalDTM(folder)
    from .woodland import TREES

    heights = {'tree': 11.0, 'conifer': 13.0}
    heights.update({'eu_' + k: m['height'] for k, m in TREES.items() if k != 'hazel'})
    matches = 0
    try:
        for tile in tiles.values():
            for kind, rows in tile['inst'].items():
                if kind not in heights or not rows:
                    continue
                xyz = np.asarray([r[:3] for r in rows])
                measured = layer.sample(*frame.latlon(xyz[:, 0], xyz[:, 2]))
                for row, h in zip(rows, measured):
                    if 2.5 <= h <= 48:
                        # Keep a little natural variation and cap scale near roads.
                        row[3] = round(float(np.clip(0.87 * h / heights[kind] + 0.13 * row[3], 0.48, 2.1)), 3)
                        matches += 1
    finally:
        for f in layer.files:
            if 'ds' in f:
                f['ds'].close()
    return matches


def photos(folder, frame, tree, rt):
    """Import local Panoramax/KartaView or personal images using a small index."""
    result = []
    for path in sorted(folder.glob('*.json')):
        data = _read(path)
        if not isinstance(data, list):
            continue
        for row in data:
            try:
                d, i = tree.query(frame.xz(float(row['lat']), float(row['lon'])))
                if d >= 20:
                    continue
                yaw = ((rt.heading[i] - float(row['yaw']) + 180) % 360) - 180
                pano = row.get('pano') is True
                weight = (1 if pano else max(0, 1 - abs(yaw) / 58)) * (1 - d / 20)
                if weight < 0.12:
                    continue
                img = (folder / row['file']).resolve()
                if not img.is_relative_to(folder.resolve()) or img.suffix.lower() not in (
                    '.jpg',
                    '.jpeg',
                    '.png',
                    '.webp',
                ):
                    continue
                bgr = cv2.imread(str(img))
                if bgr is None:
                    continue
                sample = analyze.analyze_image(bgr, pano, yaw)
                sample.update(
                    d=float(rt.dist[i]),
                    image='local/' + str(img.relative_to(folder.resolve())),
                    alignment=float(weight),
                    local=True,
                )
                result.append(sample)
            except (TypeError, KeyError, ValueError, IndexError, OSError, cv2.error) as exc:
                print('Straatbeeld overgeslagen', path.name, exc)
    return result


def vector_tiles(folder, frame, tree):
    """XYZ z/x/y.mvt, traffic signs and points, including compressed PBF."""
    if not folder.exists():
        return []
    import mapbox_vector_tile

    objects = {}
    for path in sorted(folder.glob('*/*/*')):
        if path.suffix.lower() not in ('.mvt', '.pbf'):
            continue
        try:
            z, x, y = map(int, [path.parent.parent.name, path.parent.name, path.stem])
            if not (0 <= z <= 24 and 0 <= x < 2**z and 0 <= y < 2**z):
                continue
            raw = path.read_bytes()
            if raw[:2] == b'\x1f\x8b':
                raw = gzip.decompress(raw)
            layers = mapbox_vector_tile.decode(raw, default_options={'y_coord_down': True})
            for name, layer in layers.items():
                extent = layer.get('extent', 4096)
                for f in layer.get('features', []):
                    geom = f['geometry']
                    if geom['type'] != 'Point':
                        continue
                    props = f['properties']
                    value = str(props.get('object_value') or props.get('value') or props.get('class') or '')
                    k = analyze.feature_kind(value)
                    if not k and 'traffic_sign' in name:
                        k = 'sign_info'
                    if not k:
                        continue
                    u, v = geom['coordinates'][:2]
                    lon = 360 * (x + u / extent) / (2**z) - 180
                    lat = math.degrees(math.atan(math.sinh(math.pi * (1 - 2 * (y + v / extent) / (2**z)))))
                    a, b = frame.xz(lat, lon)
                    if tree.query([a, b])[0] > 60:
                        continue
                    objects[(k, round(float(a)), round(float(b)))] = dict(kind=k, value=value, lat=lat, lon=lon)
        except Exception as exc:
            print('Vectortegel overgeslagen', path.name, exc)
    return list(objects.values())
