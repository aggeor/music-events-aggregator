import asyncio
import sys
import os

from crawler.athinorama import crawl_athinorama
from crawler.iereies_tis_nychtas import crawl_iereies
from crawler.aptaliko import crawl_aptaliko
from crawler.clubber import crawl_clubber
from crawler.more_com import crawl_more_com
from crawler.ticketmaster import crawl_ticketmaster
from crawler.ticketservices import crawl_ticketservices
from database.crud import save_events_to_db
from utils.helper import print_serialized, LOGGER

# Registry of all crawlers
CRAWLERS = [
    crawl_iereies,
    crawl_aptaliko,
    crawl_athinorama,
    crawl_clubber,
    crawl_more_com,
    crawl_ticketmaster,
    crawl_ticketservices
]

async def run_crawler(crawler_func):
    """Run a single crawler, print and save results."""
    try:
        if "--once" in sys.argv:
            events = await asyncio.wait_for(crawler_func(), timeout=300)
        else:
            events = await crawler_func()
        if not events:
            LOGGER.warning(f"No events returned from {crawler_func.__name__}")
            return False
        if "--once" not in sys.argv:
            print_serialized(events)
        await save_events_to_db(events)
        LOGGER.info(f"Saved {len(events)} events from {crawler_func.__name__}")
        return True
    except asyncio.TimeoutError:
        LOGGER.error("Timed out crawling %s", crawler_func.__name__)
    except Exception as e:
        LOGGER.error(f"❌ Error running {crawler_func.__name__}: {e}")

async def main():
    failed = []
    empty = []
    sources = [crawl_ticketmaster] if os.getenv("TICKETMASTER_ONLY") == "true" else CRAWLERS
    for crawler in sources:
        result = await run_crawler(crawler)
        if result is False:
            empty.append(crawler.__name__)
        elif result is None:
            failed.append(crawler.__name__)
    if "--once" in sys.argv:
        for name in empty:
            print(f"::warning::{name} returned no events. Existing rows retained.")
        if failed or len(empty) == len(sources):
            raise RuntimeError(f"Failed sources: {failed}, empty sources: {empty}")

async def run_with_timeout(timeout_minutes: int = 30):
    """Run main with a timeout; restart script if timeout is reached."""
    while True:
        try:
            await asyncio.wait_for(main(), timeout=timeout_minutes * 60)
            break  # finished successfully
        except asyncio.TimeoutError:
            LOGGER.warning(f"⚠️ Crawlers took more than {timeout_minutes} minutes. Restarting...")
            # Option 1: restart program in-place
            python = sys.executable
            LOGGER.info("Restarting script from scratch...")
            # Note: This replaces the current process with a new one
            os.execv(python, [python] + sys.argv)

if __name__ == "__main__":
    asyncio.run(main() if "--once" in sys.argv else run_with_timeout())
