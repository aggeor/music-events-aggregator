import json
import unittest
from datetime import datetime
from unittest.mock import Mock, patch

from crawler.ticketmaster import crawl_ticketmaster


class TicketmasterTests(unittest.IsolatedAsyncioTestCase):
    @patch("crawler.ticketmaster.AsyncWebCrawler")
    async def test_blocked_listing_returns_no_updates(self, browser):
        crawler = browser.return_value.__aenter__.return_value
        for status in (403, 429):
            crawler.arun.return_value = Mock(status_code=status, html="Blocked")
            with self.assertLogs(level="WARNING") as logs:
                self.assertEqual(await crawl_ticketmaster(), [])
            self.assertIn(str(status), logs.output[0])

    @patch("crawler.ticketmaster.AsyncWebCrawler")
    async def test_listing_maps_dates_and_links(self, browser):
        crawler = browser.return_value.__aenter__.return_value
        crawler.arun.return_value = Mock(
            status_code=200, html="<html></html>", success=True,
            extracted_content=json.dumps([{
                "title": "Show", "detailsUrl": "/show",
                "start_date": "2027-01-02 20:00:00.0",
            }]),
        )
        event, = await crawl_ticketmaster()
        self.assertEqual(event["start_date"], datetime(2027, 1, 2, 20))
        self.assertEqual(event["detailsUrl"], "https://www.ticketmaster.gr/show")
        self.assertEqual(event["sourceName"], "ticketmaster.gr")
