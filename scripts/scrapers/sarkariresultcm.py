"""SarkariResultCM scraper.

The WordPress REST API exposes titles/links but its post content is empty for
this site (content is rendered by GenerateBlocks from meta), so detail pages are
fetched as HTML and parsed with the shared parser.
"""
from .wordpress import scrape_wp


def scrape() -> list[dict]:
    return scrape_wp(
        source="SarkariResultCM",
        source_id="sarkariresultcm",
        base_url="https://sarkariresult.com.cm",
        # 5 = Latest Job, 7 = Sarkari Job, 176 = Last Date Jobs
        categories=[5, 7, 176],
        per_page=100,
        max_pages=3,
        post_since_days=150,
        use_html_detail=True,
    )
