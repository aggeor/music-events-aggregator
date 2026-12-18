"""Greek music events from Ticketmaster's official Discovery API."""
import asyncio
from datetime import datetime
from zoneinfo import ZoneInfo

import requests

from utils.helper import LOGGER

ENDPOINT = "https://app.ticketmaster.com/discovery/v2/events.json"
ATHENS = ZoneInfo("Europe/Athens")
PAGE_SIZE = 200


def local_date(value):
    if value.get("dateTime"):
        stamp = datetime.fromisoformat(value["dateTime"].replace("Z", "+00:00"))
        return stamp.astimezone(ATHENS).replace(tzinfo=None)
    if value.get("localDate"):
        return datetime.fromisoformat(value["localDate"] + "T" + (value.get("localTime") or "00:00:00"))
    return None


def parse_event(item):
    dates = item.get("dates") or {}
    start = local_date(dates.get("start") or {})
    url = item.get("url") or ""
    if not start or not item.get("name") or not url.startswith("https://"):
        return None
    venues = item.get("_embedded", {}).get("venues") or []
    images = [i for i in item.get("images", []) if i.get("url")]
    image = max(images, key=lambda i: i.get("width", 0), default={})
    return dict(
        title=item["name"], start_date=start, end_date=local_date(dates.get("end") or {}) or start,
        location=venues[0].get("name") if venues else None,
        imageUrl=image.get("url"), detailsUrl=url,
        sourceName="ticketmaster.gr", sourceUrl="https://www.ticketmaster.gr/",
    )


async def discover_events(key):
    events = {}
    params = dict(apikey=key, countryCode="GR", classificationName="music",
                  size=PAGE_SIZE, sort="date,asc", locale="*")
    for page in range(1000 // PAGE_SIZE):
        try:
            response = await asyncio.to_thread(
                requests.get, ENDPOINT, params={**params, "page": page},
                timeout=25, allow_redirects=False,
            )
            if response.status_code != 200:
                raise RuntimeError(f"Ticketmaster Discovery HTTP {response.status_code}")
            data = response.json()
        except (requests.RequestException, ValueError):
            # The request URL contains the API key. Never log the exception.
            raise RuntimeError("Ticketmaster Discovery transport or JSON error") from None
        for item in data.get("_embedded", {}).get("events", []):
            event = parse_event(item)
            if event:
                events[event["detailsUrl"]] = event
        if page + 1 >= data["page"]["totalPages"]:
            break
        await asyncio.sleep(0.3)
    else:
        LOGGER.warning("Ticketmaster Discovery reached its 1,000-result paging limit")
    LOGGER.info("Ticketmaster Discovery returned %s Greek music events", len(events))
    return list(events.values())
