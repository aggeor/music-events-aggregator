from datetime import datetime
from urllib.parse import urljoin
from zoneinfo import ZoneInfo

from bs4 import BeautifulSoup
from playwright.async_api import async_playwright

BASE_URL = "https://aptaliko.gr/search?contentType=EVENTS&groupPage=1&eventPage="


async def crawl_aptaliko():
    events = {}
    async with async_playwright() as pw:
        browser = await pw.chromium.launch()
        page = await browser.new_page(locale="en-US", timezone_id="Europe/Athens")
        number = 1
        while True:
            await page.goto(f"{BASE_URL}{number}", wait_until="domcontentloaded")
            await page.wait_for_selector("a.mbz-card h2")
            soup = BeautifulSoup(await page.content(), "html.parser")
            previous = len(events)
            for card in soup.select("a.mbz-card[href]:has(h2)"):
                times = card.select("time[datetime]")
                if not times:
                    continue
                dates = [datetime.fromisoformat(t["datetime"].replace("Z", "+00:00"))
                         .astimezone(ZoneInfo("Europe/Athens")).replace(tzinfo=None) for t in times]
                link = urljoin(BASE_URL, card["href"])
                image = card.select_one("img[src]")
                venue = card.select_one("span.font-semibold")
                events[link] = dict(
                    title=card.h2.get_text(strip=True), start_date=min(dates), end_date=max(dates),
                    location=venue.get_text(strip=True) if venue else None,
                    imageUrl=urljoin(BASE_URL, image["src"]) if image else None,
                    detailsUrl=link, sourceName="aptaliko.gr", sourceUrl=BASE_URL,
                )
            if len(events) == previous:
                raise RuntimeError(f"No new Aptaliko events on page {number}")
            button = soup.select_one('button[aria-label="Next page"]')
            if not button or button.has_attr("disabled") or button.get("aria-disabled") == "true":
                break
            number += 1
        await browser.close()
    return list(events.values())
