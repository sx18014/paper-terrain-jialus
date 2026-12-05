# Waltham, MA — sources and build notes

The model covers a 10 × 10 km square centered at 42.375° N, 71.235° W, near downtown Waltham. It includes surrounding parts of Weston, Newton, and Belmont. Prepared December 5, 2026.

## Historical map coverage

The requested western edge is approximately 71.296° W. The Boston sheet stops at 71.25° W, so it cannot cover this footprint alone. Alternate scans and reprints of that sheet have the same geographic limits. The adjoining Framingham sheet supplies the missing western area.

| Display label | East of 71.25° W | West of 71.25° W | Image-service raster IDs |
| --- | --- | --- | --- |
| 1893–1894 | Boston, 1893 | Framingham, 1894 | 6234, 6347 |
| 1943–1946 | Lexington and Newton, 1946 | Concord and Natick, 1943 | 5784, 5882, 5653, 5862 |
| 1956–1958 | Lexington and Newton, 1956 | Concord and Natick, 1958 | 4505, 4630, 4366, 4606 |
| 2026 | Modern USGS Topo service snapshot, downloaded December 5, 2026 | Same | Not applicable |

The labels describe the actual map editions in each mosaic. The modern label is the service snapshot year, not a claim that every feature was surveyed in 2026. The 1956 Boston-area edge sheets are original 1956 imprints; Concord and Natick use 1958 editions printed in 1959 and 1960. Full catalogue records, including scan IDs and imprint years, are in [map-catalog.json](map-catalog.json).

Historical scans retain differences in paper color and cartography across sheet seams. Those are real source differences. No imagery was invented to fill missing coverage. The numeric animation timeline uses the beginning of each edition range; map buttons display the full range.

## Terrain and alignment

Elevation comes from the [USGS 3DEP elevation image service](https://elevation.nationalmap.gov/arcgis/rest/services/3DEPElevation/ImageServer), exported as numeric Float32 elevation with the `None` rendering rule. This is a service DEM resampled to approximately 14.97 ground meters per pixel, not a download of raw lidar point clouds.

The 768 × 768 source raster covers an 11.5 km square for padding. It is encoded into nine 256 × 256 Terrarium PNGs. The renderer crops the central 10 km using `meta.json`. Map textures use that central square's EPSG:3857 bounds. Elevation georeferencing is checked before conversion, and map exports must be fully opaque at 2048 × 2048 before conversion to WebP.

All request URLs, elevation extrema, and map asset names are in [sources.json](sources.json). Credit: U.S. Geological Survey.

## Landmark research

[landmarks.json](landmarks.json) records a history source and coordinate source for every pin. Captions describe a specific dated action at each location; campus and park coordinates identify representative locations within those sites.

- 1854: Watchmaking begins at the Waltham factory — factory history.
- 1857: Mount Feake Cemetery is established — cemetery history.
- 1886: Stonehurst is completed — The Cultural Landscape Foundation.
- 1893: Waltham acquires Prospect Hill parkland — City of Waltham.
- 1893: Beaver Brook Reservation is established — Waltham Land Trust.
- 1935: Preservationists organize to save Gore Place — Gore Place Society and estate history.
- 1948: Brandeis welcomes students — Brandeis University.
- 1952: The Lyman family donates its estate — Historic New England.
- 1968: Bentley's Waltham campus opens — Bentley University.
- 1988: Charles River Museum opens — the museum's institutional history.

The 80-second story selects seven of these for timed captions. Dates before 1843 are excluded under the skill's 50-year horizon rule. Older sites are represented by later preservation events where supported by sources.

## Reproduce the asset build

From the repository root (requires Python 3, curl, Node, and ffmpeg):

```bash
python3 skills/paper-terrain/scripts/prepare_waltham.py --cache /tmp/waltham-source
node skills/paper-terrain/scripts/build_previews.mjs --places-dir docs/places --places-json docs/places.json
node skills/paper-terrain/scripts/studio.mjs --places-dir docs/places --default waltham-ma --port 4173
```

The preparation script rebuilds terrain and map assets from cached downloads or public services. It preserves the editorial `story.json` and landmark references. Use a fresh cache directory to re-download; the modern service can change, and its snapshot date should then be updated in the script and documentation.

Open `http://127.0.0.1:4173/?place=waltham-ma`. Add `&edit=1` for the local Export editor.
