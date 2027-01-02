"""IndGovtJobs scraper.

IndGovtJobs is a Blogger site and exposes its archive through the public
Blogger JSON feed (``/feeds/posts/default?alt=json&max-results=150``).  We scan
recent feed entries, shortlist recruitment posts, fetch their detail pages and
parse the labelled table fields (which include Last Date, Total Vacancies,
Qualification, Age Limit).
"""
from __future__ import annotations

import re
from datetime import timedelta

from .common import (
    clean_text,
    extract_last_date,
    fetch,
    is_active,
    make_session,
    parallel_map,
    parse_detail_html,
    soup_of,
    today_ist,
)

BASE = "https://www.indgovtjobs.in"
SOURCE = "IndGovtJobs"

EXCLUDE_TITLE = re.compile(
    r"admit\s*card|answer\s*key|results?|syllabus|scholarship|admission|exam\s*date|"
    r"exam\s*city|exam\s*schedule|cut.?off|merit\s*list|counselling|general\s*knowledge|"
    r"current\s*affairs|job\s*alert|weekly|monthly|latest\s*govt\s*jobs|employment\s*news|"
    r"calendar|previous\s*year|question\s*paper|mock\s*test|yojana|scheme",
    re.IGNORECASE,
)
JOB_HINT = re.compile(
    r"recruitment|vacanc|apply\s*online|online\s*form|jobs?|apprentice|walk[\s-]*in|"
    r"engagement|notification|posts?|officer|assistant|engineer|teacher|clerk|constable|"
    r"manager|technician|nurse|doctor|professor|lecturer|scientist|trainee|driver|"
    r"stenographer|group\s*[abc]|afcat|coast\s*guard|navy|army|agniveer",
    re.IGNORECASE,
)


def _feed_entries(session, max_pages: int = 10):
    entries = []
    for page in range(max_pages):
        start = 1 + page * 150
        url = f"{BASE}/feeds/posts/default?alt=json&max-results=150&start-index={start}"
        try:
            r = session.get(url, timeout=60)
            if r.status_code != 200:
                break
            feed = r.json().get("feed", {})
            batch = feed.get("entry", []) or []
        except Exception:
            break
        entries.extend(batch)
        if len(batch) < 100:
            break
    return entries


def _entry_link(entry) -> str:
    for link in entry.get("link", []):
        if link.get("rel") == "alternate" and link.get("type") == "text/html":
            return link.get("href", "")
    return ""


def _entry_title(entry) -> str:
    return clean_text((entry.get("title") or {}).get("$t", ""))


def scrape() -> list[dict]:
    session = make_session()
    entries = _feed_entries(session, max_pages=10)
    if not entries:
        raise RuntimeError("IndGovtJobs feed returned no entries")
    print(f"  IndGovtJobs: {len(entries)} feed entries")

    today = today_ist()
    recent_cutoff = (today - timedelta(days=120)).isoformat()
    shortlist = []
    for entry in entries:
        title = _entry_title(entry)
        link = _entry_link(entry)
        if not title or not link:
            continue
        if EXCLUDE_TITLE.search(title) or not JOB_HINT.search(title):
            continue
        published = (entry.get("published") or {}).get("$t", "")[:10]
        feed_html = (entry.get("content") or {}).get("$t", "")
        feed_text = soup_of(feed_html).get_text(" ", strip=True) if feed_html else ""
        preview_date = extract_last_date(f"{title} | {feed_text}") if feed_text else None
        if preview_date and preview_date < today.isoformat():
            continue
        if not preview_date and published and published < recent_cutoff:
            continue
        if published and published > today.isoformat():
            published = today.isoformat()
        shortlist.append({
            "title": title,
            "link": link,
            "published": published,
            "feed_html": feed_html,
            "preview_date": preview_date,
        })
    print(f"  IndGovtJobs: {len(shortlist)} recruitment candidates")

    def parse_entry(item):
        markup = fetch(item["link"], session=make_session(), timeout=35)
        body_html = ""
        if markup:
            soup = soup_of(markup)
            body = soup.select_one(".post-body") or soup.select_one("article") or soup
            body_html = str(body)
        if not body_html and item["feed_html"]:
            body_html = item["feed_html"]
        if not body_html:
            return None
        rec = parse_detail_html(
            f"<html><body><article>{body_html}</article></body></html>",
            item["link"],
            title=item["title"],
            source=SOURCE,
            post_date=item["published"] or None,
        )
        if not rec and item["preview_date"]:
            # Feed gave a deadline even if the detail page fetch/parse failed.
            rec = {
                "title": item["title"], "org": None, "category": None, "sector": None,
                "state": None, "vacancies": None, "qualification": None,
                "qualificationLevels": [], "ageMin": None, "ageMax": None,
                "fee": None, "payLevel": None, "salary": None,
                "postDate": item["published"] or None, "applicationStart": None,
                "lastDate": item["preview_date"], "examDate": None,
                "selectionStages": [], "syllabus": None,
                "officialNotificationPDF": None, "officialApplyLink": None,
                "source": SOURCE, "sourceUrl": item["link"],
                "lastVerified": today.isoformat(), "summary": None,
            }
        if rec and is_active(rec.get("lastDate")):
            rec["lastVerified"] = today.isoformat()
            return rec
        return None

    parsed = parallel_map(parse_entry, shortlist, workers=6)
    jobs = []
    seen = set()
    for rec in parsed:
        if not rec or rec["sourceUrl"] in seen:
            continue
        seen.add(rec["sourceUrl"])
        jobs.append(rec)
    jobs.sort(key=lambda j: (j["lastDate"], j["title"].lower()))
    print(f"  IndGovtJobs: {len(jobs)} active job listings")
    return jobs
