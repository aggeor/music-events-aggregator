import asyncio
import re
from datetime import datetime, timedelta
from urllib.parse import urljoin
import requests
from bs4 import BeautifulSoup

from utils.helper import LOGGER

BASE_URL = "https://www.more.com/gr-el/tickets/music/"

CURRENT_YEAR = datetime.now().year

GREEK_MONTHS = {
    "ΙΑΝΟΥΑΡΙΟΥ": 1, "ΦΕΒΡΟΥΑΡΙΟΥ": 2, "ΜΑΡΤΙΟΥ": 3, "ΑΠΡΙΛΙΟΥ": 4,
    "ΜΑΙΟΥ": 5, "ΙΟΥΝΙΟΥ": 6, "ΙΟΥΛΙΟΥ": 7, "ΑΥΓΟΥΣΤΟΥ": 8,
    "ΣΕΠΤΕΜΒΡΙΟΥ": 9, "ΟΚΤΩΒΡΙΟΥ": 10, "ΝΟΕΜΒΡΙΟΥ": 11, "ΔΕΚΕΜΒΡΙΟΥ": 12
}

ENGLISH_MONTHS = {
    "JANUARY": 1, "FEBRUARY": 2, "MARCH": 3, "APRIL": 4,
    "MAY": 5, "JUNE": 6, "JULY": 7, "AUGUST": 8,
    "SEPTEMBER": 9, "OCTOBER": 10, "NOVEMBER": 11, "DECEMBER": 12
}

MAX_RETRIES = 3
# Find substring of month in GREEK_MONTHS
# ex. ΣΕΠ in ΣΕΠΤΕΜΒΡΙΟΥ
def find_greek_month(substring: str):
    """Return month number by matching substring with Greek month names."""
    substring = substring.upper()
    for month_name, month_num in GREEK_MONTHS.items():
        if substring in month_name:
            return month_num
    return None

def parse_greek_date(date_text: str):
    """Parse a Greek/English date string into start and end datetime objects with year rollover."""
    date_text = date_text.replace("\xa0", " ").strip()
    parts = date_text.split()

    now = datetime.now()
    start_dt = end_dt = None

    numeric = re.findall(r"(\d{1,2})/(\d{1,2})", date_text)
    grouped = re.search(r"(\d{1,2})(?:,\d{1,2})+/(\d{1,2})", date_text)
    if grouped:
        numeric.insert(0, grouped.groups())
    if numeric:
        dates = []
        for day, month in numeric:
            year = now.year + int(int(month) < now.month)
            dates.append(datetime(year, int(month), int(day), 21))
        return min(dates), max(dates)

    # Single day Greek format: "18 Σεπτεμβριου"
    if len(parts) == 2 and "/" not in parts[1]:
        day = int(parts[0])
        month = GREEK_MONTHS.get(parts[1].upper())
        if month:
            year = now.year
            if month < now.month:
                year += 1
            start_dt = end_dt = datetime(year, month, day)

    # Range Greek format: "5 - 6 Σεπτεμβριου"
    elif len(parts) == 4 and parts[1] in ["-", "–"]:
        start_day = int(parts[0])
        end_day = int(parts[2])
        month = GREEK_MONTHS.get(parts[3].upper())
        if month:
            year = now.year
            if month < now.month:
                year += 1
            start_dt = datetime(year, month, start_day)
            end_dt = datetime(year, month, end_day)

    # Special English formats: "12 & 13 September"
    elif len(parts) == 4 and parts[1] == "&":
        start_day = int(parts[0])
        end_day = int(parts[2])
        month = ENGLISH_MONTHS.get(parts[3].upper())
        if month:
            year = now.year
            if month < now.month:
                year += 1
            start_dt = datetime(year, month, start_day)
            end_dt = datetime(year, month, end_day)

    # Range across months: "12 Νοε - 3 Δεκ"
    elif len(parts) == 5 and parts[2] in ["-", "–"]:
        start_day = int(parts[0])
        start_month = find_greek_month(parts[1])
        end_day = int(parts[3])
        end_month = find_greek_month(parts[4])
        if start_month and end_month:
            start_year = now.year
            end_year = now.year
            if start_month < now.month:
                start_year += 1
            end_year = start_year
            if end_month < start_month or (end_month == start_month and end_day < start_day):
                end_year += 1
            start_dt = datetime(start_year, start_month, start_day)
            end_dt = datetime(end_year, end_month, end_day)
    start_dt = start_dt.replace(hour=21)
    end_dt = end_dt.replace(hour=21)
    # Fallback
    return start_dt, end_dt

async def crawl_more_com_once():
    # Cards and lazy image URLs are already present in the initial response.
    response = await asyncio.to_thread(requests.get, BASE_URL, timeout=30)
    response.raise_for_status()
    soup = BeautifulSoup(response.content, "html.parser")
    cards = soup.select("a.play-template__main[href]")
    if not cards:
        raise ValueError("No More.com event cards")
    results = []
    for card in cards:
        title = card.select_one("h3.playinfo__title")
        date = card.select_one("time.playinfo__date")
        if not title or not date:
            continue
        try:
            start, end = parse_greek_date(date.get_text(strip=True))
        except (ValueError, AttributeError):
            LOGGER.warning("Unrecognized More.com date: %s", date.get_text(strip=True))
            continue
        venue = card.select_one("div.playinfo__venue")
        image = card.select_one("aside.playimage img")
        src = (image.get("data-original") or image.get("src")) if image else None
        results.append(dict(
            title=title.get_text(strip=True), start_date=start, end_date=end,
            location=venue.get_text(strip=True) if venue else None,
            imageUrl=urljoin(BASE_URL, src) if src else None,
            detailsUrl=urljoin(BASE_URL, card["href"]),
            sourceName="more.com", sourceUrl=BASE_URL,
        ))
    return results


async def crawl_more_com():
    for attempt in range(1, MAX_RETRIES + 1):
        try:
            return await crawl_more_com_once()
        except Exception as e:
            LOGGER.error(f"Attempt {attempt}/{MAX_RETRIES} failed: {e}")
            if attempt == MAX_RETRIES:
                raise
            await asyncio.sleep(3)