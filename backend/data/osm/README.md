# Lahore map data

UniNest places listings on a map by their area, and shows the nearest university, station, park, hospital and shops. All of that comes from OpenStreetMap.

## Files

- `lahore_places.json`: Lahore suburbs, neighbourhoods, quarters and universities, as returned by the Overpass query in `backend/scripts/build_areas.py` (`PLACES_QUERY`), downloaded in December 2026. UMT was added on 23 December.
- `lahore_pois.json`: named parks, schools, hospitals, shopping places and metro or train stations in Lahore. This is OpenStreetMap data taken from the GharMap project's pipeline output (`pipeline/out/lahore/osm_pois.json`), https://github.com/iAmAbdullah01/gharmap, by Abdullah Ibn Talha, MIT licence.
- `backend/app/data/lahore_areas.json`: what the app reads, built from the two files above by running `python -m scripts.build_areas` in `backend`.

Universities come from the same OpenStreetMap download, but only the main campuses listed in `CAMPUSES` in `build_areas.py` are used, because OpenStreetMap's list also holds car parks, offices and single departments. UMT is mapped there but not marked as a university, so `UNTAGGED_CAMPUSES` names it. Superior University's main campus isn't on OpenStreetMap yet (checked 23 December 2026); add it there first, then refresh the download and add it to `CAMPUSES`.

To refresh the areas, send `PLACES_QUERY` to https://overpass-api.de/api/interpreter, save the result as `lahore_places.json`, and run the build again.

## Licence and credit

Map data © OpenStreetMap contributors, available under the Open Database License (ODbL) 1.0: https://www.openstreetmap.org/copyright. Any page that shows this data must credit OpenStreetMap; UniNest does this on the map and under "What's nearby". If you publish `lahore_areas.json` or a database built from it, it must also be offered under the ODbL.

Map tiles come from OpenFreeMap (https://openfreemap.org), which needs no key and credits OpenMapTiles and OpenStreetMap on the map itself.

GharMap's rent figures and its area locations taken from property sites are not used here.
