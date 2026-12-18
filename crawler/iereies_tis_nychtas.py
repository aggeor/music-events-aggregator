import re
from datetime import datetime
from urllib.parse import urljoin
from zoneinfo import ZoneInfo

from bs4 import BeautifulSoup
from playwright.async_api import async_playwright

BASE_URL = "https://iereiestisnychtas.com/music"


async def crawl_iereies():
    async with async_playwright() as pw:
        browser = await pw.chromium.launch()
        page = await browser.new_page()
        await page.goto(BASE_URL, wait_until="domcontentloaded")
        await page.wait_for_selector('a[href^="/events/"] h2')
        soup = BeautifulSoup(await page.content(), "html.parser")
        await browser.close()

    events = []
    today = datetime.now(ZoneInfo("Europe/Athens")).date()
    for card in soup.select('a[href^="/events/"]:has(h2)'):
        info = " ".join(span.get_text(strip=True) for span in card.select("span.font-semibold"))
        match = re.search(r"(\d{1,2}/\d{1,2})\s+(\d{1,2}:\d{2})", info)
        if not match:
            continue
        day, time = match.groups()
        # The listing contains upcoming dates without a year, including January.
        year = today.year + int(int(day.split("/")[1]) < today.month)
        date = datetime.strptime(f"{day}/{year} {time}", "%d/%m/%Y %H:%M")
        location = card.select_one("span.truncate")
        image = card.select_one("img[src]")
        events.append(dict(
            title=card.h2.get_text(strip=True), start_date=date, end_date=date,
            location=location.get_text(strip=True) if location else None,
            imageUrl=urljoin(BASE_URL, image["src"]) if image else None,
            # A single page can list several performances. Preserve each occurrence.
            detailsUrl=urljoin(BASE_URL, card["href"]) + "#show-" + date.strftime("%Y%m%dT%H%M"),
            sourceName="iereiestisnychtas.com", sourceUrl=BASE_URL,
        ))
    return events
