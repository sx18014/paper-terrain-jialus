#!/usr/bin/env python3
"""Rebuild Waltham's USGS assets using Python stdlib, curl, and ffmpeg.

Usage: python3 skills/paper-terrain/scripts/prepare_waltham.py --cache /tmp/waltham-source
Downloads are cached; story.json is editorial content and is never overwritten.
"""
import argparse
import json
import math
from pathlib import Path
import struct
import subprocess
import urllib.parse
import zlib

ROOT = Path(__file__).resolve().parents[3]
LAT, LON, HALF_KM = 42.375, -71.235, 5.0
R = 6378137
COS = math.cos(math.radians(LAT))
CX = R * math.radians(LON)
CY = R * math.log(math.tan(math.pi / 4 + math.radians(LAT) / 2))
HIST = 'https://historical1.arcgis.com/arcgis/rest/services/USGS_Historical_Topographic_Maps/ImageServer'
DEM = 'https://elevation.nationalmap.gov/arcgis/rest/services/3DEPElevation/ImageServer'
MODERN = 'https://basemap.nationalmap.gov/arcgis/rest/services/USGSTopo/MapServer'
EDITIONS = {'1893-1894': [6234, 6347], '1943-1946': [5784, 5882, 5653, 5862], '1956-1958': [4505, 4630, 4366, 4606]}
PLACE_ID = 'waltham-ma'
PLACE_NAME = 'Waltham, MA'


def bounds(half_m):
    h = half_m / COS
    return [CX - h, CY - h, CX + h, CY + h]


def url(service, operation, params):
    return service + '/' + operation + '?' + urllib.parse.urlencode(params)


def fetch(address, dest):
    if not dest.exists():
        partial = dest.with_suffix(dest.suffix + '.part')
        subprocess.run(['curl', '-fL', '--retry', '3', '--max-time', '120', '-sS', address, '-o', str(partial)], check=True)
        partial.replace(dest)


def read_float_tiff(filename):
    """Read the service's uncompressed, tiled Float32 TIFF; reject other layouts."""
    b = filename.read_bytes()
    if b[:4] != b'II*\x00':
        raise ValueError('Expected little-endian TIFF, possibly received a service error')
    ifd = struct.unpack_from('<I', b, 4)[0]
    n = struct.unpack_from('<H', b, ifd)[0]
    tags = {}
    for i in range(n):
        pos = ifd + 2 + i * 12
        tag, typ, count, offset = struct.unpack_from('<HHII', b, pos)
        if typ not in (3, 4, 12):
            continue
        size, fmt = {3: (2, 'H'), 4: (4, 'I'), 12: (8, 'd')}[typ]
        tags[tag] = struct.unpack_from('<' + fmt * count, b, pos + 8 if size * count <= 4 else offset)
    for tag, expected in {256: 768, 257: 768, 258: 32, 259: 1, 277: 1, 339: 3}.items():
        if tags.get(tag) != (expected,):
            raise ValueError(f'Unexpected TIFF tag {tag}: {tags.get(tag)}')
    expected_bounds = bounds(5750)
    if abs(tags[33922][3] - expected_bounds[0]) > .01 or abs(tags[33922][4] - expected_bounds[3]) > .01:
        raise ValueError('Elevation georeferencing does not match requested bounds')
    tw, th = tags[322][0], tags[323][0]
    data = [0.0] * (768 * 768)
    for k, offset in enumerate(tags[324]):
        tile = struct.unpack_from('<' + 'f' * (tw * th), b, offset)
        ox, oy = (k % (768 // tw)) * tw, (k // (768 // tw)) * th
        for row in range(th):
            data[(oy + row) * 768 + ox:(oy + row) * 768 + ox + tw] = tile[row * tw:(row + 1) * tw]
    if any(not math.isfinite(h) or not -100 < h < 1000 for h in data):
        raise ValueError('Missing or implausible elevation samples; refusing to create terrain')
    return data


def png_rgb(width, height, rgb):
    def chunk(kind, data):
        return struct.pack('>I', len(data)) + kind + data + struct.pack('>I', zlib.crc32(kind + data))
    raw = b''.join(b'\0' + rgb[y * width * 3:(y + 1) * width * 3] for y in range(height))
    return b'\x89PNG\r\n\x1a\n' + chunk(b'IHDR', struct.pack('>IIBBBBB', width, height, 8, 2, 0, 0, 0)) + chunk(b'IDAT', zlib.compress(raw)) + chunk(b'IEND', b'')


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--cache', type=Path, required=True)
    args = parser.parse_args()
    args.cache.mkdir(parents=True, exist_ok=True)
    place = ROOT / 'docs/places' / PLACE_ID
    assets = place / 'assets'
    maps = assets / 'layers/historical'
    maps.mkdir(parents=True, exist_ok=True)
    common = {'f': 'image', 'bbox': ','.join(map(str, bounds(5000))), 'bboxSR': 3857, 'imageSR': 3857, 'size': '2048,2048', 'format': 'png32', 'interpolation': 'RSP_BilinearInterpolation'}
    dem_url = url(DEM, 'exportImage', common | {'bbox': ','.join(map(str, bounds(5750))), 'size': '768,768', 'format': 'tiff', 'pixelType': 'F32', 'noData': -9999, 'renderingRule': json.dumps({'rasterFunction': 'None'})})
    fetch(dem_url, args.cache / 'dem.tiff')
    data = read_float_tiff(args.cache / 'dem.tiff')
    for dy in range(3):
        for dx in range(3):
            rgb = bytearray()
            for y in range(256):
                for x in range(256):
                    h = data[(dy * 256 + y) * 768 + dx * 256 + x]
                    encoded = round((h + 32768) * 256)
                    rgb.extend((encoded >> 16, (encoded >> 8) & 255, encoded & 255))
            (assets / f'terrarium_{dx}_{dy}.png').write_bytes(png_rgb(256, 256, rgb))
    # Pixel centers: requested center lies halfway between indices 383 and 384.
    meta = {'lat': LAT, 'lon': LON, 'halfKm': HALF_KM, 'zoom': 12, 'tx': 0, 'ty': 0, 'pinPx': 383.5, 'pinPy': 383.5, 'mPerPx': 11500 / 768, 'bbox3857': bounds(5000)}
    (assets / 'meta.json').write_text(json.dumps(meta, indent=2) + '\n')
    sources = {'credit': 'U.S. Geological Survey', 'retrieved': '2026-12-05', 'elevation': {'service': DEM, 'request': dem_url, 'minMeters': min(data), 'maxMeters': max(data), 'note': '3DEP service DEM, resampled to about 15 m; not raw lidar point clouds.'}, 'maps': []}
    for year in [*EDITIONS, 'modern_topo']:
        ids = EDITIONS.get(year)
        address = url(HIST, 'exportImage', common | {'mosaicRule': json.dumps({'mosaicMethod': 'esriMosaicLockRaster', 'lockRasterIds': ids, 'mosaicOperation': 'MT_FIRST'})}) if ids else url(MODERN, 'export', common | {'format': 'png', 'transparent': 'false'})
        src = args.cache / f'map-{year}.png'
        fetch(address, src)
        if src.read_bytes()[:8] != b'\x89PNG\r\n\x1a\n':
            raise ValueError(f'{src} is not a PNG; check the service response')
        raw = subprocess.check_output(['ffmpeg', '-v', 'error', '-i', str(src), '-f', 'rawvideo', '-pix_fmt', 'rgba', 'pipe:1'])
        if len(raw) != 2048 * 2048 * 4 or any(a != 255 for a in raw[3::4]):
            raise ValueError(f'{src} has wrong dimensions or missing map coverage')
        dest = maps / f'usgs_{year}.webp'
        subprocess.run(['ffmpeg', '-v', 'error', '-y', '-i', str(src), '-c:v', 'libwebp', '-quality', '92', str(dest)], check=True)
        sources['maps'].append({'file': f'layers/historical/{dest.name}', 'mapYear': year if ids else None, 'serviceSnapshotYear': None if ids else 2026, 'rasterIds': ids, 'request': address})
    (place / 'sources.json').write_text(json.dumps(sources, indent=2) + '\n')
    print(f'Built {PLACE_NAME}: 9 DEM tiles, {len(sources["maps"])} map layers. Elevation {min(data):.2f}–{max(data):.2f} m.')


if __name__ == '__main__':
    main()
