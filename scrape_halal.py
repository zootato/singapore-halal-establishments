#!/usr/bin/env python3
"""
Scraper for the MUIS halal establishments directory.

The MUIS search returns at most 200 results and does not say when it left some out, so the
scraper goes through every postal code prefix and narrows a prefix whenever it hits that limit.
"""

import argparse
import csv
import json
import logging
import os
import re
import string
import time
from datetime import datetime, timedelta, timezone
from typing import Dict, List, Optional, Tuple

import requests
from bs4 import BeautifulSoup

logging.basicConfig(level=logging.INFO, format='%(asctime)s - %(levelname)s - %(message)s')
logger = logging.getLogger(__name__)

SGT = timezone(timedelta(hours=8))

RESULT_LIMIT = 200       # the most results MUIS returns for one search
POSTAL_LENGTH = 6
MAX_ATTEMPTS = 4
REQUEST_DELAY = 0.25     # seconds between requests, to be nice to the server
MAX_DROP = 0.05          # refuse to save when more than this share of the list disappeared


class ScrapeError(Exception):
    """The scrape is incomplete, so its result must not replace the saved data."""


class HalalScraper:
    def __init__(self):
        self.base_url = "https://halal.muis.gov.sg/api/halal/establishments"
        self.main_url = "https://halal.muis.gov.sg/halal/establishments"
        self.session = requests.Session()
        self.session.headers.update({
            'User-Agent': 'Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/140.0.0.0 Safari/537.36',
            'Accept-Language': 'en-US,en;q=0.9',
        })
        self.csrf_token: Optional[str] = None

    def get_csrf_token(self) -> bool:
        """Get CSRF token from the main page"""
        response = self.session.get(self.main_url, timeout=20)
        response.raise_for_status()
        soup = BeautifulSoup(response.text, 'html.parser')

        token_input = soup.find('input', {'name': '__RequestVerificationToken'})
        if token_input and token_input.get('value'):
            self.csrf_token = token_input['value']
            return True

        token_meta = soup.find('meta', {'name': 'csrf-token'})
        if token_meta and token_meta.get('content'):
            self.csrf_token = token_meta['content']
            return True

        for script in soup.find_all('script'):
            match = re.search(r'csrf[_-]?token[\'"]\s*:\s*[\'"](.*?)[\'"]', script.string or '', re.IGNORECASE)
            if match:
                self.csrf_token = match.group(1)
                return True

        logger.warning("Could not find CSRF token")
        return False

    def search_establishments(self, search_term: str) -> List[Dict]:
        """Search MUIS for a term. Raises ScrapeError when MUIS gives no valid answer."""
        error = None
        for attempt in range(MAX_ATTEMPTS):
            if attempt:
                time.sleep(2 ** attempt)
            try:
                if attempt or self.csrf_token is None:
                    self.get_csrf_token()
                headers = {
                    'Accept': 'application/json',
                    'Referer': self.main_url,
                    'X-Requested-With': 'XMLHttpRequest',
                }
                if self.csrf_token:
                    headers['X-CSRF-Token'] = self.csrf_token
                response = self.session.post(
                    self.base_url, headers=headers, json={"text": search_term}, timeout=20)
                response.raise_for_status()
                results = response.json()['data']
                if not isinstance(results, list):
                    raise ValueError("'data' is not a list")
                time.sleep(REQUEST_DELAY)
                return results
            except (requests.RequestException, ValueError, KeyError, TypeError) as e:
                error = e
                logger.warning(f"'{search_term}': attempt {attempt + 1}/{MAX_ATTEMPTS} failed: {e}")
        raise ScrapeError(f"Search for '{search_term}' failed {MAX_ATTEMPTS} times: {error}")

    def search_prefix(self, prefix: str, found: Dict[str, Dict]):
        """Add every establishment whose postal code starts with prefix to found"""
        results = self.search_establishments(prefix)
        for item in results:
            found.setdefault(establishment_key(item), item)
        if len(results) < RESULT_LIMIT:
            return
        if len(prefix) == POSTAL_LENGTH:
            logger.warning(f"Postal code {prefix} has {RESULT_LIMIT} or more results, some may be missing")
            return
        for digit in string.digits:
            self.search_prefix(prefix + digit, found)

    def scrape_all(self) -> List[Dict]:
        """Scrape all establishments, one postal code prefix after another"""
        found: Dict[str, Dict] = {}
        for sector in range(100):  # official sectors end at 82, but MUIS also lists a few higher ones
            for digit in string.digits:
                self.search_prefix(f"{sector:02d}{digit}", found)
            if sector % 10 == 9:
                logger.info(f"Postal sectors 00-{sector:02d} done, {len(found)} establishments so far")

        # Catches entries with a missing or unusual postal code. Normally this adds nothing.
        by_postal = len(found)
        for letter in string.ascii_lowercase:
            for item in self.search_establishments(letter):
                found.setdefault(establishment_key(item), item)
        logger.info(f"Found {len(found)} establishments, {len(found) - by_postal} of them not by postal code")
        return list(found.values())

    def clean_data(self, data: List[Dict]) -> List[Dict]:
        """Clean, format and sort the establishment data"""
        fields = {'name': 'name', 'address': 'address', 'type': 'subSchemeText', 'number': 'number',
                  'scheme': 'schemeText', 'id': 'id', 'postal': 'postal'}
        cleaned = [{key: str(item.get(source) or '').strip() for key, source in fields.items()} for item in data]
        cleaned.sort(key=lambda x: (x['name'].lower(), x['address'].lower(), x['number']))
        return cleaned


def establishment_key(item: Dict) -> str:
    """The certificate number, which is unique, or the id for an entry without one"""
    return (item.get('number') or '').strip() or f"id:{item.get('id')}"


def load_json(filename: str) -> List[Dict]:
    """Read a saved list, empty when the file does not exist yet"""
    if not os.path.exists(filename):
        return []
    with open(filename, encoding='utf-8') as f:
        return json.load(f)


def save_json(data, filename: str):
    with open(filename, 'w', encoding='utf-8', newline='\n') as f:
        json.dump(data, f, indent=2, ensure_ascii=False)


def save_csv(data: List[Dict], filename: str):
    with open(filename, 'w', newline='', encoding='utf-8') as f:
        writer = csv.DictWriter(f, fieldnames=data[0].keys())
        writer.writeheader()
        writer.writerows(data)


def check_plausible(current: List[Dict], previous: List[Dict], allow_drop: bool = False):
    """Raise ScrapeError when the new list cannot be right"""
    if not current:
        raise ScrapeError("No establishments found")
    current_keys = {establishment_key(item) for item in current}
    gone = sum(establishment_key(item) not in current_keys for item in previous)
    if gone > len(previous) * MAX_DROP and not allow_drop:
        raise ScrapeError(
            f"{gone} of {len(previous)} establishments disappeared since the last update. If that is "
            f"right, run again with --allow-drop (the 'allow_drop' box when starting the workflow by hand)")


def compare(current: List[Dict], previous: List[Dict]) -> Tuple[List[Dict], List[Dict], List[Dict]]:
    """Find new, removed and updated establishments"""
    current_by_key = {establishment_key(item): item for item in current}
    previous_by_key = {establishment_key(item): item for item in previous}
    new = [item for key, item in current_by_key.items() if key not in previous_by_key]
    removed = [item for key, item in previous_by_key.items() if key not in current_by_key]
    updated = [
        {'previous': previous_by_key[key], 'current': item}
        for key, item in current_by_key.items()
        if key in previous_by_key
        and any(item[field] != previous_by_key[key][field] for field in ('name', 'address', 'type'))
    ]
    return new, removed, updated


def create_metadata(data: List[Dict], now: datetime) -> Dict:
    metadata = {'last_updated': now.isoformat(), 'total_establishments': len(data), 'types': {}, 'schemes': {}}
    for item in data:
        for field, counts in (('type', metadata['types']), ('scheme', metadata['schemes'])):
            counts[item[field]] = counts.get(item[field], 0) + 1
    return metadata


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--allow-drop', action='store_true', help="save even when many establishments disappeared")
    parser.add_argument('--note', default='', help="text to show with this update in the changelog")
    args = parser.parse_args()

    # Nothing is written until the scrape is complete and plausible: an error leaves the files as they are.
    scraper = HalalScraper()
    current = scraper.clean_data(scraper.scrape_all())
    previous = load_json('halal_establishments.json')
    check_plausible(current, previous, args.allow_drop)

    now = datetime.now(SGT)
    new, removed, updated = compare(current, previous)
    logger.info(f"{len(new)} new, {len(removed)} removed, {len(updated)} updated establishments")
    if new or removed or updated:
        entry = {
            'timestamp': now.isoformat(),
            'date': now.strftime('%Y-%m-%d'),
            'summary': {'new': len(new), 'removed': len(removed), 'updated': len(updated)},
            'changes': {'new': new, 'removed': removed, 'updated': updated},
        }
        if args.note:
            entry['note'] = args.note
        # Keep only the last 50 entries to prevent the file from growing too large
        save_json([entry, *load_json('changelog.json')][:50], 'changelog.json')

    save_json(current, 'halal_establishments.json')
    save_csv(current, 'halal_establishments.csv')
    save_json(create_metadata(current, now), 'metadata.json')
    logger.info(f"Saved {len(current)} establishments")


if __name__ == "__main__":
    try:
        main()
    except (ScrapeError, requests.RequestException) as e:
        logger.error(f"{e}. The saved data was not changed.")
        raise SystemExit(1)
