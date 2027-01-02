"""SarkariJobFind scraper (WordPress REST API)."""
from .wordpress import scrape_wp


def scrape() -> list[dict]:
    return scrape_wp(
        source="SarkariJobFind",
        source_id="sarkarijobfind",
        base_url="https://sarkarijobfind.com",
        # 1 = Latest Jobs, 21 = Online Form / Recruitment, 31728 = Offline / Outsourcing
        categories=[1, 21],
        per_page=100,
        max_pages=4,
        post_since_days=120,
    )
