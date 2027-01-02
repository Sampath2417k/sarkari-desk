"""FreeJobAlert scraper.

The ``/latest-notifications/`` page renders recruitment notifications in
``table.lattbl`` grids with columns: Post Date, Recruitment Board, Exam / Post
Name, Qualification, Advt No, Last Date, More Information.  We parse those
rows, keep entries whose last date is today/future, then fetch each detail page
for the official title and links (list columns remain the fallback).
"""
from __future__ import annotations

import re
from urllib.parse import urljoin

from .common import (
    clean_text,
    extract_vacancies,
    fetch,
    flatten_soup,
    is_active,
    make_session,
    parallel_map,
    parse_date,
    parse_detail_html,
    soup_of,
)

LIST_URL = "https://www.freejobalert.com/latest-notifications/"
SOURCE = "FreeJobAlert"


def _rows_from_page(markup: str) -> list[dict]:
    soup = soup_of(markup)
    rows: list[dict] = []
    for table in soup.select("table.lattbl, table"):
        trs = table.select("tr")
        if not trs:
            continue
        header = [clean_text(c.get_text(" ", strip=True)).lower() for c in trs[0].select("th,td")]
        if not any("last date" in h for h in header):
            # Some tables have a header row without th; detect known first row
            if not re.search(r"last\s*date", trs[0].get_text(" ", strip=True), re.IGNORECASE):
                continue
            header = ["post date", "recruitment board", "exam / post name", "qualification", "advt no", "last date", "more information"]
        def idx(*needles, default=None):
            for i, h in enumerate(header):
                if any(n in h for n in needles):
                    return i
            return default
        i_date = idx("post date", default=0)
        i_board = idx("recruitment board", "board", "organization", default=1)
        i_post = idx("exam / post", "post name", "exam", default=2)
        i_qual = idx("qualification", default=3)
        i_advt = idx("advt", default=4)
        i_last = idx("last date", default=5)
        for tr in trs[1:]:
            cells = tr.select("th,td")
            if len(cells) < 6:
                continue
            def cell(i):
                return clean_text(cells[i].get_text(" ", strip=True)) if i is not None and i < len(cells) else ""
            last = parse_date(cell(i_last))
            if not last:
                continue
            link = None
            for a in tr.select("a[href]"):
                href = a.get("href") or ""
                if "freejobalert.com/articles/" in href:
                    link = href
                    break
            if not link:
                a = tr.select_one("a[href]")
                if a and a.get("href"):
                    link = urljoin(LIST_URL, a["href"])
            if not link:
                continue
            rows.append({
                "postDate": parse_date(cell(i_date)),
                "board": cell(i_board),
                "post": cell(i_post),
                "qualification": cell(i_qual) or None,
                "advt": cell(i_advt),
                "lastDate": last,
                "url": link,
            })
    return rows


def scrape() -> list[dict]:
    session = make_session()
    markup = fetch(LIST_URL, session=session)
    if not markup:
        raise RuntimeError("FreeJobAlert list page could not be fetched")
    rows = _rows_from_page(markup)
    active = []
    seen = set()
    for row in rows:
        if not row["url"] or row["url"] in seen or not is_active(row["lastDate"]):
            continue
        seen.add(row["url"])
        active.append(row)
    print(f"  FreeJobAlert: {len(rows)} dated rows, {len(active)} active candidate rows")

    def parse_row(row):
        detail = fetch(row["url"], session=make_session(), timeout=30)
        rec = None
        if detail:
            rec = parse_detail_html(
                detail, row["url"], source=SOURCE, post_date=row["postDate"],
            )
        if not rec:
            title = clean_text(f"{row['board']} {row['post']}")
            rec = {
                "title": title,
                "org": row["board"] or None,
                "category": None, "sector": None, "state": None,
                "vacancies": extract_vacancies(row["post"]),
                "qualification": row["qualification"],
                "qualificationLevels": [],
                "ageMin": None, "ageMax": None,
                "fee": None, "payLevel": None, "salary": None,
                "postDate": row["postDate"], "applicationStart": None,
                "lastDate": row["lastDate"], "examDate": None,
                "selectionStages": [], "syllabus": None,
                "officialNotificationPDF": None, "officialApplyLink": None,
                "source": SOURCE, "sourceUrl": row["url"],
                "lastVerified": None, "summary": None,
            }
        # List metadata is a useful fallback if detail page lacked a field.
        if not rec.get("qualification") and row["qualification"]:
            rec["qualification"] = row["qualification"]
        if not rec.get("org") and row["board"]:
            rec["org"] = row["board"]
        if not rec.get("vacancies"):
            rec["vacancies"] = extract_vacancies(row["post"])
        if not rec.get("postDate"):
            rec["postDate"] = row["postDate"]
        # Detail page is authoritative for dates, but fall back to the list date.
        if not rec.get("lastDate") or not is_active(rec["lastDate"]):
            rec["lastDate"] = row["lastDate"]
        from .common import today_ist
        rec["lastVerified"] = today_ist().isoformat()
        # A detail page title might be missing/generic; construct from list columns.
        if not rec.get("title") or len(rec["title"]) < 10:
            rec["title"] = clean_text(f"{row['board']} {row['post']}")
        return rec

    parsed = parallel_map(parse_row, active, workers=6)
    jobs = []
    seen_urls = set()
    for rec in parsed:
        if not rec or not rec.get("sourceUrl") or rec["sourceUrl"] in seen_urls:
            continue
        if not is_active(rec.get("lastDate")):
            continue
        seen_urls.add(rec["sourceUrl"])
        jobs.append(rec)
    jobs.sort(key=lambda j: (j["lastDate"], j["title"].lower()))
    print(f"  FreeJobAlert: {len(jobs)} active job listings")
    return jobs
