import unittest
from datetime import datetime
from unittest.mock import Mock, patch

import requests

from crawler.ticketmaster_discovery import discover_events, parse_event


def event(name):
    return {"name": name, "url": "https://www.ticketmaster.gr/" + name,
            "dates": {"start": {"dateTime": "2026-07-14T21:30:00Z"}}}


class DiscoveryTests(unittest.IsolatedAsyncioTestCase):
    def test_dates(self):
        item = event("show")
        self.assertEqual(parse_event(item)["start_date"], datetime(2026, 7, 15, 0, 30))
        item["dates"]["start"] = {"localDate": "2026-12-20", "localTime": "21:00"}
        self.assertEqual(parse_event(item)["end_date"], datetime(2026, 12, 20, 21))
        self.assertIsNone(parse_event({"name": "undated"}))

    @patch("crawler.ticketmaster_discovery.requests.get")
    async def test_paging(self, get):
        def page(names):
            response = Mock(status_code=200)
            response.json.return_value = {"page": {"totalPages": 2},
                                          "_embedded": {"events": [event(n) for n in names]}}
            return response
        get.side_effect = [page(["a"]), page(["a", "b"])]
        self.assertEqual(len(await discover_events("test")), 2)
        params = get.call_args.kwargs["params"]
        self.assertEqual((params["countryCode"], params["classificationName"], params["page"]),
                         ("GR", "music", 1))

    @patch("crawler.ticketmaster_discovery.requests.get")
    async def test_errors_hide_credentials(self, get):
        get.side_effect = requests.Timeout("apikey=private")
        with self.assertRaises(RuntimeError) as error:
            await discover_events("private")
        self.assertNotIn("private", str(error.exception))
        get.side_effect = None
        get.return_value.status_code = 401
        with self.assertRaisesRegex(RuntimeError, "HTTP 401"):
            await discover_events("private")
