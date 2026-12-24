#!/usr/bin/env python3
"""
Look up where the postal codes in halal_establishments.json are, for the "Near me" search.

The coordinates come from OpenStreetMap (© OpenStreetMap contributors, ODbL). It does not know
every postal code, so some establishments have no location.
"""

import json
import logging
import os
import re
from statistics import median
from typing import Dict, List, Set

import requests

logging.basicConfig(level=logging.INFO, format='%(asctime)s - %(levelname)s - %(message)s')
logger = logging.getLogger(__name__)

OVERPASS_URL = "https://overpass-api.de/api/interpreter"
# Everything with a postal code in the box around Singapore: code, latitude, longitude
QUERY = ('[out:csv("addr:postcode",::lat,::lon;false)][timeout:90];'
         'nwr["addr:postcode"](1.15,103.55,1.50,104.15);out center;')
OUTPUT = 'postal_locations.json'
MIN_POSTAL_CODES = 10000  # OpenStreetMap has far more for Singapore, so fewer means a broken answer


def parse(text: str) -> Dict[str, List[float]]:
    """Map each postal code to the median of its points, so that a few misplaced ones do no harm"""
    points: Dict[str, List[List[float]]] = {}
    for line in text.splitlines():
        match = re.fullmatch(r'(?:S(?:ingapore)?\s*)?(\d{6})\t([\d.]+)\t([\d.]+)', line.strip())
        if match:
            points.setdefault(match[1], []).append([float(match[2]), float(match[3])])
    return {code: [round(median(axis), 5) for axis in zip(*found)] for code, found in points.items()}


def merge(needed: Set[str], known: Dict[str, List[float]], found: Dict[str, List[float]]) -> Dict[str, List[float]]:
    """Locations of the needed codes. Keeps a known one that OpenStreetMap no longer has."""
    locations = {**known, **found}
    return {code: locations[code] for code in sorted(needed) if code in locations}


def main():
    response = requests.post(OVERPASS_URL, data={'data': QUERY}, timeout=120,
                             headers={'User-Agent': 'singapore-halal-establishments'})
    response.raise_for_status()
    found = parse(response.text)
    if len(found) < MIN_POSTAL_CODES:
        raise SystemExit(f"Only {len(found)} postal codes in the answer. {OUTPUT} was not changed.")

    with open('halal_establishments.json', encoding='utf-8') as f:
        needed = {item['postal'] for item in json.load(f)}
    known = {}
    if os.path.exists(OUTPUT):
        with open(OUTPUT, encoding='utf-8') as f:
            known = json.load(f)
    locations = merge(needed, known, found)
    with open(OUTPUT, 'w', encoding='utf-8', newline='\n') as f:
        f.write('{\n' + ',\n'.join(f'"{code}": {json.dumps(point)}' for code, point in locations.items()) + '\n}\n')
    logger.info(f"Saved the locations of {len(locations)} of {len(needed)} postal codes")


if __name__ == "__main__":
    main()
