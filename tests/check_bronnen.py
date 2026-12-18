"""Offline regression for optional European data layers."""

from pathlib import Path
import tempfile, math, json
import numpy as np
from unittest.mock import patch
import cv2, mapbox_vector_tile, rasterio
from rasterio.transform import from_origin
from tests.test_world import demo_osm, demo_route, FakeDEM, LAT0, LON0
from app3d.world import build_world
from app3d import landcover
from app import config


def test_local_layers():
    with tempfile.TemporaryDirectory() as d:
        folder = Path(d)
        els = demo_osm()
        ring = [[p['lon'], p['lat']] for p in els[0]['geometry']]
        for k in ['gebouwen', 'straatbeelden', 'boomhoogte', 'dem']:
            (folder / k).mkdir()
        (folder / 'gebouwen/overture.geojson').write_text(
            json.dumps(
                {
                    'type': 'FeatureCollection',
                    'features': [
                        {
                            'type': 'Feature',
                            'geometry': {'type': 'Polygon', 'coordinates': [ring]},
                            'properties': {'height': 11, 'source': 'Testbron'},
                        }
                    ],
                }
            )
        )
        img = np.full((120, 180, 3), [48, 120, 67], np.uint8)
        cv2.imwrite(str(folder / 'straatbeelden/a.jpg'), img)
        (folder / 'straatbeelden/index.json').write_text(
            json.dumps([dict(file='a.jpg', lat=LAT0, lon=LON0, yaw=y) for y in (90, 270)])
        )
        for sub, height in [('dem', 11), ('boomhoogte', 16)]:
            with rasterio.open(
                folder / sub / 'part.tif',
                'w',
                driver='GTiff',
                width=100,
                height=100,
                count=1,
                dtype='uint8',
                transform=from_origin(LON0 - 0.003, LAT0 + 0.014, 0.00024, 0.00024),
                crs='EPSG:4326',
            ) as ds:
                ds.write(np.full((100, 100), height, np.uint8), 1)
        z = 16
        n = 2**z
        x = n * (LON0 + 180) / 360
        y = n * (1 - math.asinh(math.tan(math.radians(LAT0))) / math.pi) / 2
        tiles = folder / 'kaartobjecten' / str(z) / str(int(x))
        tiles.mkdir(parents=True)
        geom = f'POINT({int(x % 1 * 4096)} {int((1 - y % 1) * 4096)})'
        (tiles / (str(int(y)) + '.mvt')).write_bytes(
            mapbox_vector_tile.encode(
                dict(
                    name='traffic_sign',
                    features=[dict(geometry=geom, properties=dict(value='regulatory--maximum-speed-limit--50'))],
                )
            )
        )
        els.append(dict(type='node', lat=LAT0, lon=LON0, id=18183, tags=dict(amenity='bench')))
        with patch.object(config, 'library', return_value=folder), patch.object(landcover, 'sample', return_value=None):
            stats = build_world(demo_route(), folder / 'world', dem=FakeDEM(), elements=els)
        info = stats['europa']['sources']
        assert info['heights'] == info['localObjects'] == info['localPhotos'] == 1, info
        assert info['canopy'] > 0 and info['dtm'] > 0
        assert stats['objects'] >= 2 and stats['street_photos']
        audit = json.loads((folder / 'world/keuzes.json').read_bytes())
        assert audit['buildings'][0]['heightSource'] == 'Testbron'
        print('Local sources OK', info)


if __name__ == '__main__':
    test_local_layers()
