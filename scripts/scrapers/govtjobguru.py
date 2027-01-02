"""GovtJobGuru scraper.

GovtJobGuru blocks the WordPress REST API (401) but publishes Yoast
``jobs-sitemap*.xml`` sitemaps.  The newest sitemap contains the latest batch
of job pages; adding the newest slice of the preceding sitemap keeps older
still-open recruitments in the index.  Each detail page has an overview table
(Organisation, Total Number of Vacancies, Qualification, Last Date to Apply)
that the shared detail parser reads.
"""
from __future__ import annotations

import re
from urllib.parse import urlparse

from .common import (
    clean_text,
    fetch,
    is_active,
    make_session,
    parallel_map,
    parse_detail_html,
)

SITEMAP_INDEX = "https://govtjobguru.in/sitemap.xml"
SOURCE = "GovtJobGuru"
EXTRA_FROM_PREVIOUS = 120


def _sitemap_entries(markup: str) -> list[tuple[str, str]]:
    rows = re.findall(
        r"<url>\s*<loc>(.*?)</loc>\s*<lastmod>(.*?)</lastmod>",
        markup or "",
        flags=re.IGNORECASE | re.DOTALL,
    )
    return [(loc.strip(), lastmod.strip()) for loc, lastmod in rows]


def scrape() -> list[dict]:
    session = make_session()
    index_xml = fetch(SITEMAP_INDEX, session=session)
    if not index_xml:
        raise RuntimeError("GovtJobGuru sitemap index could not be fetched")
    sitemaps = re.findall(r"<loc>(.*?)</loc>", index_xml, flags=re.IGNORECASE)
    job_sitemaps = [u for u in sitemaps if "jobs-sitemap" in u]

    def sitemap_num(url: str) -> int:
        m = re.search(r"jobs-sitemap(\d*)\.xml", url)
        return int(m.group(1)) if m and m.group(1) else 1

    job_sitemaps.sort(key=sitemap_num)
    chosen = job_sitemaps[-2:] if len(job_sitemaps) >= 2 else job_sitemaps
    print(f"  GovtJobGuru: sitemaps {[u.rsplit('/', 1)[-1] for u in chosen]}")

    urls: dict[str, str] = {}
    previous_rows: list[tuple[str, str]] = []
    for idx, sm in enumerate(chosen):
        xml = fetch(sm, session=session)
        rows = _sitemap_entries(xml or "")
        if idx < len(chosen) - 1:
            previous_rows = rows
            continue
        for loc, lastmod in rows:
            if "/jobs/" in loc:
                urls[loc] = lastmod

    # Add the newest slice of the previous sitemap, skipping obvious non-job pages.
    skip_slug = re.compile(r"result|admit|answer|syllabus|admission|cut.?off|merit|counselling|calendar|yojana|scheme|salary|pay-scale", re.IGNORECASE)
    job_slug = re.compile(r"recruitment|bharti|vacancy|online-form|apply-online|posts?|job|apprentice|walk.?in", re.IGNORECASE)
    added = 0
    for loc, lastmod in sorted(previous_rows, key=lambda x: x[1], reverse=True):
        if added >= EXTRA_FROM_PREVIOUS:
            break
        if "/jobs/" not in loc or loc in urls:
            continue
        slug = urlparse(loc).path.strip("/").rsplit("/", 1)[-1]
        if skip_slug.search(slug) or not job_slug.search(slug):
            continue
        urls[loc] = lastmod
        added += 1

    # The final sitemap (sitemap9 currently) may include odd duplicate slugs; cap absurd sizes.
    candidates = list(urls.keys())
    print(f"  GovtJobGuru: {len(candidates)} job URLs to inspect")

    def parse_one(url: str):
        markup = fetch(url, session=make_session(), timeout=30)
        if not markup:
            return None
        rec = parse_detail_html(markup, url, source=SOURCE)
        if rec and is_active(rec.get("lastDate")):
            return rec
        return None

    parsed = parallel_map(parse_one, candidates, workers=8)
    jobs = []
    seen = set()
    for rec in parsed:
        if not rec:
            continue
        key = rec["sourceUrl"]
        if key in seen:
            continue
        seen.add(key)
        jobs.append(rec)
    jobs.sort(key=lambda j: (j["lastDate"], j["title"].lower()))
    print(f"  GovtJobGuru: {len(jobs)} active job listings")
    return jobs
