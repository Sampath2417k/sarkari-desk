"""SarkariResult scraper.

SarkariResult is a hand-built HTML site.  Its ``/latestjob/`` page and subject
category pages list recruitment links, most with a trailing
``| Last Date : DD/MM/YYYY``.  We collect active cards, fetch their detail
pages, and parse the detail tables with the shared parser (with the list card
as fallback).  Links without a card date are checked only for the newest slice
of ``/latestjob/``.
"""
from __future__ import annotations

import re
from urllib.parse import urljoin, urlparse

from .common import (
    clean_text,
    extract_last_date,
    fetch,
    is_active,
    make_session,
    parallel_map,
    parse_date,
    parse_detail_html,
    today_ist,
)

BASE = "https://www.sarkariresult.com"
SOURCE = "SarkariResult"
CATEGORY_PATHS = [
    "latestjob/", "railwayall/", "ibpsall/", "sscall/", "upsssc/", "upscall/",
    "policeall/", "indian-air-force/", "indian-navy/", "rpsc/", "delhi-dsssb/",
    "haryana-hssc/", "tetall/", "bpsc/",
]
MAX_UNDATED_LATEST = 100

EXCLUDE_TITLE = re.compile(
    r"admit\s*card|answer\s*key|results?|syllabus|admission|scholarship|correction|"
    r"edit\s*form|document|upload|vacancy\s+increase|exam\s+city|exam\s+date|revised|"
    r"notice|merit\s*list|counselling|cut\s*off|calendar|yojana|scheme|salary|"
    r"pay\s*scale|allocation|answer",
    re.IGNORECASE,
)
JOB_HINT = re.compile(
    r"form|recruit|vacanc|apprentice|online|offline|post|engineer|assistant|constable|"
    r"officer|lecturer|professor|teacher|technician|group|service|clerk|manager|"
    r"nurse|driver|stenographer|si\b|cadet|agniveer|afcat|coast\s*guard|navik|yantrik",
    re.IGNORECASE,
)
DATE_IN_CARD = re.compile(r"Last\s*Date\s*:?\s*(\d{1,2}[/-]\d{1,2}[/-]\d{4})", re.IGNORECASE)


def clean_card_title(text: str) -> str:
    t = clean_text(text)
    t = re.sub(r"\s*\|\s*Last\s*Date\s*:?.*$", "", t, flags=re.IGNORECASE)
    t = re.sub(r"\s*[--]\s*Last\s*Date\s*:?.*$", "", t, flags=re.IGNORECASE)
    t = re.sub(r"\s*(?:Online|Offline)\s+Form.*$", "", t, flags=re.IGNORECASE).strip(" -|:;,")
    return t[:170]


def _fallback_record(title: str, url: str, last_date: str, card_text: str) -> dict:
    return {
        "title": title,
        "org": None,
        "category": None,
        "sector": None,
        "state": None,
        "vacancies": None,
        "qualification": None,
        "qualificationLevels": [],
        "ageMin": None,
        "ageMax": None,
        "fee": None,
        "payLevel": None,
        "salary": None,
        "postDate": None,
        "applicationStart": None,
        "lastDate": last_date,
        "examDate": None,
        "selectionStages": [],
        "syllabus": None,
        "officialNotificationPDF": None,
        "officialApplyLink": None,
        "source": SOURCE,
        "sourceUrl": url,
        "lastVerified": today_ist().isoformat(),
        "summary": clean_text(card_text)[:300] or None,
    }


def scrape() -> list[dict]:
    session = make_session()
    list_urls = [BASE + "/" + p for p in CATEGORY_PATHS]
    pages = parallel_map(lambda u: fetch(u, session=make_session(), timeout=30), list_urls, workers=5)

    all_links: list[tuple[str, str, str]] = []  # (text, absolute_url, list_url)
    for list_url, markup in zip(list_urls, pages):
        if not markup:
            continue
        from .common import soup_of
        soup = soup_of(markup)
        for a in soup.select("a[href]"):
            href = a.get("href", "").strip()
            if not href or href.startswith("#"):
                continue
            full = urljoin(list_url, href).split("#")[0]
            if not full.startswith(BASE + "/"):
                continue
            if re.search(r"/(?:latestjob|railwayall|ibpsall|sscall|upsssc|upscall|policeall|indian-air-force|indian-navy|rpsc|delhi-dsssb|haryana-hssc|tetall|bpsc)/$", full):
                continue
            text = clean_text(a.get_text(" ", strip=True))
            if text:
                all_links.append((text, full, list_url))

    today = today_ist().isoformat()
    dated_candidates: dict[str, tuple[str, str]] = {}  # url -> (card_title, iso_date)
    undated_latest: dict[str, str] = {}
    for text, url, list_url in all_links:
        m = DATE_IN_CARD.search(text)
        if m:
            iso = parse_date(m.group(1))
            if not iso or iso < today:
                continue
            title = clean_card_title(text)
            if not title or EXCLUDE_TITLE.search(title):
                continue
            if not JOB_HINT.search(title):
                continue
            dated_candidates.setdefault(url, (title, iso))
        elif list_url == BASE + "/latestjob/":
            if url in undated_latest or len(undated_latest) >= MAX_UNDATED_LATEST:
                continue
            if EXCLUDE_TITLE.search(text) or not JOB_HINT.search(text):
                continue
            undated_latest[url] = clean_card_title(text)

    # Also scan detail pages of undated latest-job links (some cards omit the date).
    print(f"  SarkariResult: {len(dated_candidates)} dated active cards, {len(undated_latest)} undated latest links")

    def parse_detail(item):
        url, title, fallback_date, card_text = item
        markup = fetch(url, session=make_session(), timeout=30)
        if not markup:
            return _fallback_record(title, url, fallback_date, card_text) if fallback_date else None
        rec = parse_detail_html(markup, url, title=title, source=SOURCE)
        if rec:
            # Guard against detail-page ambiguity on correction/result notices.
            if EXCLUDE_TITLE.search(rec["title"] + " " + title) and not re.search(r"recruitment|online\s+form|apply\s+online", rec["title"], re.IGNORECASE):
                return None
            if not is_active(rec.get("lastDate")):
                return None
            return rec
        if fallback_date and is_active(fallback_date):
            return _fallback_record(title, url, fallback_date, card_text)
        return None

    work = [(url, title, iso, "") for url, (title, iso) in dated_candidates.items()]
    undated_work = [(url, title, None, "") for url, title in undated_latest.items()]
    parsed = parallel_map(parse_detail, work, workers=6)
    parsed_undated = parallel_map(parse_detail, undated_work, workers=6)

    jobs = []
    seen = set()
    for rec in list(parsed) + list(parsed_undated):
        if not rec or rec["sourceUrl"] in seen:
            continue
        if not is_active(rec.get("lastDate")):
            continue
        seen.add(rec["sourceUrl"])
        jobs.append(rec)
    jobs.sort(key=lambda j: (j["lastDate"], j["title"].lower()))
    print(f"  SarkariResult: {len(jobs)} active job listings")
    return jobs
