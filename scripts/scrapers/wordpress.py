"""Generic scraper for WordPress sites that expose the REST API (wp/v2/posts)."""
from __future__ import annotations

import re
import sys
from urllib.parse import quote

from .common import (
    clean_text,
    fetch,
    is_active,
    make_session,
    parse_detail_html,
    parse_date,
    soup_of,
    today_ist,
)

EXCLUDE_TITLE = re.compile(
    r"\b(admit\s*card|answer\s*key|results?|exam\s*city|exam\s*date|exam\s*schedule|"
    r"cut\s*off|merit\s*list|counselling|counseling|syllabus|admission|scholarship|"
    r"previous\s*year|question\s*paper|mock\s*test|exam\s*calendar|annual\s*calendar|"
    r"yojana|scheme|salary|pay\s*scale|allowance|dearness|hall\s*ticket|score\s*card|"
    r"selection\s*list|allocated\s*force|details|sports\s*quota|bill\s*subsidy)\b",
    re.IGNORECASE,
)
INCLUDE_TITLE = re.compile(
    r"\b(recruitment|vacanc(?:y|ies)|online\s*form|offline\s*form|apply\s*online|bharti|"
    r"apprentice|walk[\s-]*in|hiring|posts?|officer|assistant|engineer|teacher|clerk|"
    r"constable|sub[\s-]*inspector|\bsi\b|manager|technician|nurse|doctor|professor|"
    r"lecturer|scientist|fellow|trainee|driver|peon|stenographer|group\s*[abc]|patwari|"
    r"anganwadi|aganwadi|cadet|agniveer|afcat|cgept|cgcat|coast\s*guard|navik|yantrik|"
    r"junior\s*assistant|multipurpose|worker|apprentice)\b",
    re.IGNORECASE,
)


def is_job_title(title: str) -> bool:
    t = clean_text(title)
    if not t or EXCLUDE_TITLE.search(t):
        return False
    if re.search(r"\b(result|admit|answer\s*key|syllabus|admission|scholarship)\b", t, re.IGNORECASE):
        return False
    return bool(INCLUDE_TITLE.search(t))


def _api_get(session, url: str):
    try:
        r = session.get(url, timeout=40)
        if r.status_code != 200:
            return None
        return r.json()
    except Exception as exc:
        print(f"  ! WP API error {url}: {exc!r}", file=sys.stderr)
        return None


def scrape_wp(
    *,
    source: str,
    source_id: str,
    base_url: str,
    categories: list[int],
    per_page: int = 100,
    max_pages: int = 2,
    post_since_days: int = 120,
    use_html_detail: bool = False,
) -> list[dict]:
    """Scrape latest posts in selected WP categories and keep active job listings.

    Strategy:
      1. WP REST API list endpoint -> small JSON (title, link, date, id) per post.
      2. Filter title candidates (job-like, not result/admit/etc.).
      3. Fetch full content for candidates only (WP API `include` or direct HTML).
      4. Use the shared detail parser to extract deadline/fields.
    """
    session = make_session()
    cat_param = ",".join(str(c) for c in categories)
    listings: dict[int, dict] = {}
    for page in range(1, max_pages + 1):
        url = (
            f"{base_url}/wp-json/wp/v2/posts?categories={quote(cat_param)}"
            f"&per_page={per_page}&page={page}&_fields=id,date,link,title,excerpt"
        )
        data = _api_get(session, url)
        if not isinstance(data, list) or not data:
            break
        for post in data:
            pid = post.get("id")
            if pid:
                listings[pid] = {
                    "id": pid,
                    "date": (post.get("date") or "")[:10],
                    "link": post.get("link") or "",
                    "title": clean_text((post.get("title") or {}).get("rendered", "")),
                }
        if len(data) < per_page:
            break

    # Also look at unfiltered recent posts? Some sites use many categories;
    # selected categories already target recruitment feeds.
    cutoff_iso = (today_ist() - __import__("datetime").timedelta(days=post_since_days)).isoformat()
    candidates = [
        p for p in listings.values()
        if p["link"] and is_job_title(p["title"]) and (not p["date"] or p["date"] >= cutoff_iso)
    ]
    print(f"  {source}: {len(listings)} posts in categories, {len(candidates)} job-like candidates")

    jobs_by_url: dict[str, dict] = {}
    if use_html_detail:
        for post in candidates:
            markup = fetch(post["link"], session=session, timeout=35)
            if not markup:
                continue
            rec = parse_detail_html(
                markup, post["link"],
                title=post["title"], source=source, post_date=post["date"],
            )
            if rec and is_active(rec["lastDate"]):
                jobs_by_url[post["link"]] = rec
    else:
        ids = [str(p["id"]) for p in candidates]
        contents: dict[int, dict] = {}
        for start in range(0, len(ids), 50):
            chunk = ids[start:start + 50]
            url = (
                f"{base_url}/wp-json/wp/v2/posts?include={','.join(chunk)}&per_page=50"
                f"&_fields=id,link,date,title,content"
            )
            data = _api_get(session, url)
            if isinstance(data, list):
                for post in data:
                    contents[post.get("id")] = post
        for post in candidates:
            full = contents.get(post["id"])
            if not full:
                continue
            content_html = (full.get("content") or {}).get("rendered", "")
            if not content_html:
                continue
            # Wrap content so parse_detail_html's h1 fallback is not needed (we pass title).
            markup = f"<html><body><article>{content_html}</article></body></html>"
            rec = parse_detail_html(
                markup, post["link"],
                title=post["title"], source=source, post_date=post["date"],
            )
            if rec and is_active(rec["lastDate"]):
                jobs_by_url[post["link"]] = rec

    jobs = list(jobs_by_url.values())
    jobs.sort(key=lambda j: (j["lastDate"], j["title"].lower()))
    print(f"  {source}: {len(jobs)} active job listings")
    return jobs
