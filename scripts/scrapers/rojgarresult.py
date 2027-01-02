"""RojgarResult scraper (WordPress REST API)."""
from .wordpress import scrape_wp


def scrape() -> list[dict]:
    return scrape_wp(
        source="RojgarResult",
        source_id="rojgarresult",
        base_url="https://rojgarresult.com",
        # 38 = Recruitment, 39 = Top Online Form, 47 = Defence Jobs, 69 = Offline Form
        categories=[38, 39, 47, 69],
        per_page=100,
        max_pages=4,
        post_since_days=120,
    )
