"""SarkariExam scraper (WordPress REST API)."""
from .wordpress import scrape_wp


def scrape() -> list[dict]:
    return scrape_wp(
        source="SarkariExam",
        source_id="sarkariexam",
        base_url="https://www.sarkariexam.com",
        # 61 = Top Online Form, 67 = Defence Jobs, 17 = Recruitment, 60 = Hot Job
        categories=[61, 67],
        per_page=100,
        max_pages=4,
        post_since_days=120,
    )
