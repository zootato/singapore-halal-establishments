"""Offline tests: python -m unittest discover tests"""

import json
import os
import sys
import tempfile
import unittest
from unittest import mock

import requests

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
import scrape_halal
from scrape_halal import RESULT_LIMIT, HalalScraper, ScrapeError, check_plausible, compare


def raw(number, postal, name='Stall'):
    return {'id': 'same-id', 'name': name, 'number': number, 'address': f'1 ROAD {postal}', 'postal': postal,
            'subSchemeText': 'Hawker', 'schemeText': 'Eating Establishment'}


def fake_search(directory):
    """Answers like MUIS: matches the name and the address, and silently stops at the limit"""
    def search(self, term):
        term = term.lower()
        return [e for e in directory if term in e['name'].lower() or term in e['address'].lower()][:RESULT_LIMIT]
    return search


class ScrapeTest(unittest.TestCase):
    def test_finds_everything_behind_the_result_limit(self):
        directory = [raw(f'A{i}', f'5200{i % 50:02d}') for i in range(650)] + [raw('B1', '018956'), raw('B2', '908888')]
        with mock.patch.object(HalalScraper, 'search_establishments', fake_search(directory)):
            found = HalalScraper().scrape_all()
        self.assertEqual({e['number'] for e in found}, {e['number'] for e in directory})

    def test_failed_search_is_retried_then_raises(self):
        scraper = HalalScraper()
        scraper.csrf_token = 'token'
        answer = mock.Mock(json=lambda: {'data': [raw('A1', '520001')]})
        with mock.patch.object(scrape_halal.time, 'sleep'), mock.patch.object(scraper, 'get_csrf_token'):
            with mock.patch.object(scraper.session, 'post', side_effect=[requests.ConnectionError(), answer]):
                self.assertEqual(len(scraper.search_establishments('520')), 1)
            with mock.patch.object(scraper.session, 'post', side_effect=requests.ConnectionError()):
                with self.assertRaises(ScrapeError):
                    scraper.search_establishments('520')


class SaveTest(unittest.TestCase):
    def setUp(self):
        self.addCleanup(os.chdir, os.getcwd())
        folder = tempfile.TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        self.addCleanup(os.chdir, os.path.dirname(folder.name))
        os.chdir(folder.name)

    def run_main(self, directory, *args):
        with mock.patch.object(HalalScraper, 'scrape_all', lambda self: directory), \
                mock.patch.object(sys, 'argv', ['scrape_halal.py', *args]):
            scrape_halal.main()

    def read(self, filename):
        with open(filename, encoding='utf-8') as f:
            return json.load(f)

    def test_implausible_result_leaves_saved_files_alone(self):
        full = [raw(f'A{i}', '520001') for i in range(100)]
        self.run_main(full)
        before = {name: open(name, 'rb').read() for name in os.listdir()}
        for bad in ([], full[:90]):
            with self.assertRaises(ScrapeError):
                self.run_main(bad)
            self.assertEqual({name: open(name, 'rb').read() for name in os.listdir()}, before)
        self.run_main(full[:90], '--allow-drop', '--note', 'Checked by hand')
        self.assertEqual(len(self.read('halal_establishments.json')), 90)
        self.assertEqual(self.read('changelog.json')[0]['note'], 'Checked by hand')
        self.assertTrue(self.read('metadata.json')['last_updated'].endswith('+08:00'))

    def test_drop_hidden_by_new_entries_is_refused(self):
        clean = HalalScraper().clean_data
        previous = clean([raw(f'A{i}', '520001') for i in range(100)])
        current = previous[10:] + clean([raw(f'N{i}', '520001') for i in range(50)])
        with self.assertRaises(ScrapeError):
            check_plausible(current, previous)

    def test_compare(self):
        clean = HalalScraper().clean_data
        new, removed, updated = compare(
            clean([raw('A1', '520001', 'Renamed'), raw('A3', '520003')]), clean([raw('A1', '520001'), raw('A2', '520002')]))
        self.assertEqual([e['number'] for e in new], ['A3'])
        self.assertEqual([e['number'] for e in removed], ['A2'])
        self.assertEqual([u['current']['name'] for u in updated], ['Renamed'])


if __name__ == '__main__':
    unittest.main()
