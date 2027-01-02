"""Shared helpers for Sarkari Desk source scrapers.

Every scraper returns a list of raw job dicts compatible with
``scripts/build_jobs.py`` (the normalizer/deduplicator).  Only active listings
(deadline >= today in IST) are emitted by the scrapers; ``build_jobs.py``
re-checks the cutoff when the merged dataset is built.
"""
from __future__ import annotations

import html
import json
import os
import re
import sys
import time
from concurrent.futures import ThreadPoolExecutor, as_completed
from datetime import date, datetime, timedelta, timezone
from urllib.parse import urljoin, urlparse

import requests
from bs4 import BeautifulSoup

ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
SCRAPED_DIR = os.path.join(ROOT, "data", "scraped")
IST = timezone(timedelta(hours=5, minutes=30))

UA = (
    "Mozilla/5.0 (Windows NT 10.0; Win64; x64) "
    "AppleWebKit/537.36 (KHTML, like Gecko) Chrome/131.0 Safari/537.36"
)
DEFAULT_HEADERS = {
    "User-Agent": UA,
    "Accept": "text/html,application/xhtml+xml,application/xml;q=0.9,*/*;q=0.8",
    "Accept-Language": "en-IN,en;q=0.9",
}


def today_ist() -> date:
    return datetime.now(IST).date()


def now_iso() -> str:
    return datetime.now(IST).isoformat(timespec="seconds")


def make_session() -> requests.Session:
    s = requests.Session()
    s.headers.update(DEFAULT_HEADERS)
    return s


def fetch(url: str, session: requests.Session | None = None, timeout: int = 35, retries: int = 2, verify: bool = True) -> str | None:
    """Fetch a URL and return decoded text, or None on failure."""
    sess = session or make_session()
    last_err = None
    for attempt in range(retries + 1):
        try:
            r = sess.get(url, timeout=timeout, verify=verify)
            if r.status_code == 200:
                # requests often guesses ISO-8859-1 when charset is absent.
                if not r.encoding or r.encoding.lower() in ("iso-8859-1", "latin-1"):
                    r.encoding = r.apparent_encoding or "utf-8"
                return r.text
            last_err = f"HTTP {r.status_code}"
        except Exception as exc:  # network errors, TLS errors, timeouts
            last_err = repr(exc)
        if attempt < retries:
            time.sleep(1.2 * (attempt + 1))
    print(f"  ! fetch failed: {url} ({last_err})", file=sys.stderr)
    return None


def soup_of(markup: str) -> BeautifulSoup:
    soup = BeautifulSoup(markup or "", "html.parser")
    for tag in soup(["script", "style", "noscript", "template"]):
        tag.decompose()
    return soup


def clean_text(value) -> str:
    if value is None:
        return ""
    s = html.unescape(str(value))
    s = s.replace("\u00a0", " ").replace("\u200b", "")
    s = re.sub(r"\s+", " ", s)
    return s.strip(" \t\r\n|;,")


def flatten_soup(soup: BeautifulSoup, sep: str = " | ") -> str:
    """Flatten visible text while keeping separators between table cells."""
    text = soup.get_text(sep, strip=True)
    text = html.unescape(text).replace("\u00a0", " ")
    text = re.sub(r"[ \t]+", " ", text)
    text = re.sub(r"\s*\|\s*(?:\|\s*)+", " | ", text)
    text = re.sub(r"\s*\n\s*", " | ", text)
    return text.strip()


MONTHS = {
    "jan": 1, "january": 1, "feb": 2, "february": 2, "mar": 3, "march": 3,
    "apr": 4, "april": 4, "may": 5, "jun": 6, "june": 6, "jul": 7, "july": 7,
    "aug": 8, "august": 8, "sep": 9, "sept": 9, "september": 9, "oct": 10,
    "october": 10, "nov": 11, "november": 11, "dec": 12, "december": 12,
}

DATE_RE = re.compile(
    r"(?:\b20\d{2}-\d{1,2}-\d{1,2}\b"
    r"|(?<!\d)\d{1,2}[./-]\d{1,2}[./-]20\d{2}(?!\d)"
    r"|(?<!\d)\d{1,2}(?:st|nd|rd|th)?\s+[A-Za-z]{3,9}[,.]?\s+20\d{2}"
    r"|[A-Za-z]{3,9}\s+\d{1,2}(?:st|nd|rd|th)?[,.]?\s+20\d{2})",
    re.IGNORECASE,
)


def parse_date(value) -> str | None:
    """Parse a date written in any common Indian portal format to ISO YYYY-MM-DD."""
    if isinstance(value, datetime):
        return value.date().isoformat()
    if isinstance(value, date):
        return value.isoformat()
    s = clean_text(value)
    if not s:
        return None
    candidates = []

    for m in re.finditer(r"\b(20\d{2})-(\d{1,2})-(\d{1,2})\b", s):
        y, mo, d = map(int, m.groups())
        candidates.append((y, mo, d))
    for m in re.finditer(r"(?<!\d)(\d{1,2})[./-](\d{1,2})[./-](20\d{2})(?!\d)", s):
        a, b, y = map(int, m.groups())
        if a > 12 >= b:
            d, mo = a, b
        elif b > 12 >= a:
            d, mo = b, a
        else:
            # Indian portals use DD/MM/YYYY; prefer the day-first reading.
            d, mo = a, b
        candidates.append((y, mo, d))
    for m in re.finditer(r"(?<!\d)(\d{1,2})(?:st|nd|rd|th)?\s+([A-Za-z]{3,9})[,.]?\s+(20\d{2})", s):
        d = int(m.group(1))
        mo = MONTHS.get(m.group(2).lower())
        y = int(m.group(3))
        if mo:
            candidates.append((y, mo, d))
    for m in re.finditer(r"([A-Za-z]{3,9})\s+(\d{1,2})(?:st|nd|rd|th)?[,.]?\s+(20\d{2})", s):
        mo = MONTHS.get(m.group(1).lower())
        d = int(m.group(2))
        y = int(m.group(3))
        if mo:
            candidates.append((y, mo, d))

    for y, mo, d in candidates:
        try:
            dt = date(y, mo, d)
        except ValueError:
            continue
        if 2000 <= dt.year <= 2100:
            return dt.isoformat()
    return None


def _first_date(window: str) -> str | None:
    for m in DATE_RE.finditer(window or ""):
        iso = parse_date(m.group(0))
        if iso:
            return iso
    return None


def _window_after(text: str, start: int, size: int = 90) -> str:
    return text[start:start + size]


def extract_last_date(text: str) -> str | None:
    """Find the application closing date, ignoring fee/correction/exam dates."""
    if not text:
        return None
    best = None  # (score, iso)
    label_re = re.compile(r"(?:last|closing)\s*date|application\s+deadline|\bdeadline\b", re.IGNORECASE)
    for m in label_re.finditer(text):
        before = text[max(0, m.start() - 45):m.start()]
        after = _window_after(text, m.end(), 110)
        if not _first_date(after):
            continue
        label_ctx = (before[-40:] + " " + m.group(0) + " " + after[:30]).lower()
        # Skip dates that are clearly not the application deadline.
        if re.search(r"fee|payment|correction|edit\s*form|admit|exam\s*date|result|document|upload|merit|cut.?off", label_ctx):
            # "Last Date for Apply Online ... Extended" is fine; only skip when the
            # non-application keyword is adjacent to this specific label.
            if not re.search(r"(?:apply|registration|submission|application|complete).{0,25}(?:last|closing)\s*date|(?:last|closing)\s*date.{0,20}(?:apply|registration|submission|application|complete)", label_ctx):
                continue
        score = 1
        if re.search(r"apply|registration|submission|online\s+application|application\s+last|complete\s*(?:the\s*)?form|to\s+apply", label_ctx):
            score = 3
        elif not re.search(r"fee|payment|correction|exam|result|admit", label_ctx):
            score = 2
        iso = _first_date(after)
        if iso and (best is None or score > best[0]):
            best = (score, iso)
    if best:
        return best[1]

    # Fallback: phrases like "candidates can apply till 03 February 2027".
    for m in re.finditer(r"(?:apply|application|register|registration)[^.|]{0,60}?(?:till|until|to|upto|up to|by)\s+", text, re.IGNORECASE):
        iso = _first_date(_window_after(text, m.end(), 45))
        if iso and iso >= "2024-01-01":
            return iso
    return None


def extract_start_date(text: str) -> str | None:
    labels = [
        r"application\s+start\s+date", r"application\s+begin", r"application\s+start",
        r"apply\s+online\s+start(?:\s+date)?", r"online\s+application\s+start(?:\s+date)?",
        r"online\s+form\s+start", r"starting\s+date", r"application\s+from",
        r"apply\s+online\s+from", r"registration\s+start(?:s|\s+date)?",
    ]
    for label in labels:
        for m in re.finditer(label, text, re.IGNORECASE):
            iso = _first_date(_window_after(text, m.end(), 80))
            if iso:
                return iso
    return None


def extract_exam_date(text: str) -> str | None:
    labels = [r"exam(?:ination)?\s+date", r"date\s+of\s+exam", r"written\s+exam\s+date"]
    for label in labels:
        for m in re.finditer(label, text, re.IGNORECASE):
            after = _window_after(text, m.end(), 90)
            before = text[max(0, m.start() - 25):m.start()].lower()
            if re.search(r"admit|city|result|answer", before):
                continue
            iso = _first_date(after)
            if iso:
                return iso
            short = re.split(r"\||\n", after.strip())[0].strip(" :|-")
            if 3 <= len(short) <= 30 and re.search(r"tentative|notify|schedule|soon|later", short, re.IGNORECASE):
                if re.search(r"schedule", short, re.IGNORECASE):
                    return "As per schedule"
    return None


def extract_vacancies(text: str, title: str = "") -> int | None:
    for source in (text, title):
        if not source:
            continue
        for pat in (
            r"total\s*(?:number\s+of\s*)?(?:posts?|vacanc(?:y|ies))\s*[:\-|]?\s*(\d[\d,]*)",
            r"(?:number\s+of\s+)?(?:posts?|vacanc(?:y|ies))\s*[:\-|]\s*(\d[\d,]*)",
            r"total\s*[:\-|]?\s*(\d[\d,]*)\s*(?:posts?|vacanc(?:y|ies))",
        ):
            m = re.search(pat, source, re.IGNORECASE)
            if m:
                n = int(m.group(1).replace(",", ""))
                if 0 < n <= 500000:
                    return n
        m = re.search(r"(?<![\d,])(\d[\d,]*)\s*\+?\s*(?:posts?|vacanc(?:y|ies))\b", source, re.IGNORECASE)
        if m:
            n = int(m.group(1).replace(",", ""))
            if 2024 <= n <= 2030:
                # avoid treating "Recruitment 2027 posts" year as vacancy count
                if not re.search(rf"(?:recruitment|online\s+form|exam)\s+{n}\b", source, re.IGNORECASE):
                    continue
            if 0 < n <= 500000:
                return n
    return None


def extract_age(text: str) -> tuple[int | None, int | None]:
    amin = amax = None
    m = re.search(r"minimum\s+age\s*[:\-|]?\s*(\d{2})", text, re.IGNORECASE)
    if m:
        amin = int(m.group(1))
    m = re.search(r"maximum\s+age\s*[:\-|]?\s*(\d{2})", text, re.IGNORECASE)
    if m:
        amax = int(m.group(1))
    if amin is None:
        m = re.search(r"minimum\s*[:\-|]?\s*(\d{2})\s*(?:years|yrs)", text, re.IGNORECASE)
        if m:
            amin = int(m.group(1))
    if amax is None:
        m = re.search(r"maximum\s*[:\-|]?\s*(\d{2})\s*(?:years|yrs)", text, re.IGNORECASE)
        if m:
            amax = int(m.group(1))
    if amin is None and amax is None:
        m = re.search(r"age\s+limit[^0-9]{0,35}(\d{2})\s*(?:to|-|–|—)\s*(\d{2})\s*years", text, re.IGNORECASE)
        if m:
            amin, amax = int(m.group(1)), int(m.group(2))
    if amin is None and amax is None:
        m = re.search(r"age\s+(?:between|should\s+be)\s*(\d{2})\s*(?:to|-|–)\s*(\d{2})\s*years", text, re.IGNORECASE)
        if m:
            amin, amax = int(m.group(1)), int(m.group(2))
    if amin is None and amax is None:
        m = re.search(r"(?<!\d)(\d{2})\s*(?:to|-|–|—)\s*(\d{2})\s*years", text, re.IGNORECASE)
        if m and 16 <= int(m.group(1)) <= 45 and 16 <= int(m.group(2)) <= 70:
            amin, amax = int(m.group(1)), int(m.group(2))
    def plausible(n):
        return n is not None and 14 <= n <= 70
    amin = amin if plausible(amin) else None
    amax = amax if plausible(amax) else None
    if amin and amax and amin > amax:
        amin = amax = None
    return amin, amax


def extract_fee(text: str) -> str | None:
    m = re.search(r"application\s+fee(?:\s*\([^)]*\))?\s*[:\-|]?\s*", text, re.IGNORECASE)
    if not m:
        return None
    segment = text[m.end():m.end() + 260]
    # stop at next major table row label
    segment = re.split(r"\|\s*(?:Age|Selection|Important|How to|Pay|Exam\s+Date|Admit|Notification|Total|Qualification|Apply)\b", segment, maxsplit=1, flags=re.IGNORECASE)[0]
    segment = clean_text(segment).strip(" :|-")
    if 3 <= len(segment) <= 240 and re.search(r"rs\.?|\d|free|nil|no\s+fee", segment, re.IGNORECASE):
        return segment
    return None


def extract_qualification(text: str) -> str | None:
    m = re.search(r"(?:essential\s+qualification|educational\s+qualification|qualification(?:\s+required)?|eligibility(?:\s+criteria)?)\s*[:\-|]\s*", text, re.IGNORECASE)
    if not m:
        return None
    segment = text[m.end():m.end() + 320]
    segment = re.split(
        r"(?:\||\.\s+)(?:Age\s*(?:Limit|Relaxation)?|Selection|Important\s+Dates|How\s+to|Application\s+(?:Fee|Mode|Process)|Total\s+Post|Pay\s*(?:Scale|and)?|Salary|Last\s+Date|Post\s+Name|Job\s+Location|Official|Vacanc|Tenure|Place)\b",
        segment, maxsplit=1, flags=re.IGNORECASE,
    )[0]
    segment = clean_text(segment).strip(" :|-")
    # Reject table-header rows and site navigation blocks that happen to contain
    # the word "Qualification"/"Eligibility".
    if re.search(
        r"^(?:Upper\s+)?Age\s*(?:Limit|Relaxation)?\b|^Salary\b|^FAQs?\b|^Post\s+Name|"
        r"^Vacanc|^Pay\b|^Application\s+Fee|^Selection|^How\s+to|^Important\s+Dates|"
        r"^Last\s+Date|^Job\s+Location|^Anganwadi\s+Jobs|^Govt\s+Jobs|^Sarkari\s+Naukri|"
        r"^Exam\s+Info|^Place\s+of\s+Posting|^Age\b|^Category\b|^State\b|^Total\b",
        segment, re.IGNORECASE,
    ):
        return None
    # Keep the first couple of sentences if the section is long.
    if len(segment) > 240:
        sentences = re.split(r"(?<=[.!?])\s+", segment)
        short = ""
        for sentence in sentences:
            if len(short) + len(sentence) > 240 and short:
                break
            short = (short + " " + sentence).strip()
        segment = short or segment[:240]
    if 8 <= len(segment) <= 260 and not re.search(r"click here|apply online|read the|given below|can submit|before applying", segment, re.IGNORECASE):
        return segment
    return None


def table_fields(soup: BeautifulSoup) -> dict[str, str]:
    """Extract 2-column table rows such as Organisation / Total Posts / Last Date."""
    fields: dict[str, str] = {}
    for tr in soup.select("tr"):
        cells = tr.select("th, td")
        if len(cells) < 2:
            continue
        label = clean_text(cells[0].get_text(" ", strip=True))
        value = clean_text(" ".join(c.get_text(" ", strip=True) for c in cells[1:]))
        if not label or not value or len(label) > 60:
            continue
        key = re.sub(r"[^a-z0-9]+", " ", label.lower()).strip()
        fields.setdefault(key, value)
    return fields


def lookup_field(fields: dict[str, str], *needles: str) -> str | None:
    for key, value in fields.items():
        if any(n in key for n in needles):
            return value
    return None


def extract_links(soup: BeautifulSoup, base_url: str) -> tuple[str | None, str | None]:
    """Return (official apply link, notification/PDF link)."""
    apply_link = None
    pdf_link = None
    fallback_pdf = None
    host = urlparse(base_url).netloc
    for a in soup.select("a[href]"):
        href = (a.get("href") or "").strip()
        if not href or href.startswith(("#", "javascript:", "mailto:", "tel:")):
            continue
        full = urljoin(base_url, href)
        label = clean_text(a.get_text(" ", strip=True)).lower()
        if re.search(r"\.pdf(?:$|[?#])", full, re.IGNORECASE):
            if pdf_link is None and re.search(r"notification|advertisement|short\s+notice|download", label):
                pdf_link = full
            if fallback_pdf is None:
                fallback_pdf = full
        if apply_link is None and re.search(r"apply\s*online|apply\s*now|online\s+application|registration|apply\s+here", label):
            if urlparse(full).netloc != host:
                apply_link = full
        if apply_link is None and re.search(r"official\s+website|official\s+site", label):
            if urlparse(full).netloc != host:
                apply_link = full
    return apply_link, pdf_link or fallback_pdf


def extract_summary(text: str) -> str | None:
    m = re.search(r"(?:short\s+information|short\s+description|about\s+(?:the\s+)?post)\s*[:\-|]?\s*", text, re.IGNORECASE)
    if not m:
        return None
    segment = text[m.end():m.end() + 420]
    segment = re.split(r"\|\s*(?:Important Dates|Application Fee|Age Limit|Vacancy Details|Educational Qualification)\b", segment, maxsplit=1, flags=re.IGNORECASE)[0]
    segment = clean_text(segment).strip(" :|-")
    if len(segment) < 40:
        return None
    return segment[:380]


def extract_org(fields: dict[str, str], text: str) -> str | None:
    for key in ("organisation", "organization", "recruiting body", "recruitment board", "department", "company name", "name of organization"):
        if key in fields and 2 <= len(fields[key]) <= 95:
            return fields[key]
    for key, value in fields.items():
        if ("organi" in key or "recruit" in key and "board" in key) and 2 <= len(value) <= 95:
            return value
    return None


def parse_detail_html(
    markup: str,
    url: str,
    *,
    title: str | None = None,
    source: str | None = None,
    post_date: str | None = None,
) -> dict | None:
    """Parse a recruitment detail page into a raw job record (without sourceUrl checks)."""
    soup = soup_of(markup)
    page_title = title
    if not page_title:
        h1 = soup.select_one("h1")
        page_title = clean_text(h1.get_text(" ", strip=True)) if h1 else ""
        if not page_title and soup.title:
            page_title = clean_text(re.sub(r"\s*[|\-–]\s*(?:Sarkari|FreeJobAlert|Rojgar|GovtJob).*$", "", soup.title.get_text(" ", strip=True), flags=re.IGNORECASE))
    if not page_title:
        return None

    # Scope parsing to the article/post body when available so site navigation,
    # sidebars and footer link tables don't leak into fields.
    scope = (
        soup.select_one("article")
        or soup.select_one("[itemprop='articleBody']")
        or soup.select_one(".entry-content")
        or soup.select_one(".post-content")
        or soup.select_one(".post-body")
        or soup.select_one("main")
    )
    if scope is None or len(scope.get_text(" ", strip=True)) < 120:
        scope = soup
    fields = table_fields(scope)
    text = flatten_soup(scope)

    # deadline: prefer explicit table fields, then regex over full text
    last_date = None
    for key in ("last date for apply online", "last date for registration", "last date to apply", "last date apply online", "last date", "closing date", "application deadline"):
        if key in fields:
            last_date = parse_date(fields[key])
            if last_date:
                break
    if not last_date:
        # Scan only table rows whose label looks like a deadline (avoids prose noise).
        for key, value in fields.items():
            if re.search(r"last date|closing date|deadline", key) and not re.search(r"fee|correction|exam|admit|result|document|upload", key):
                iso = parse_date(value)
                if iso:
                    last_date = iso
                    break
    if not last_date:
        last_date = extract_last_date(text)
    if not last_date:
        return None

    org = extract_org(fields, text)
    if not org:
        m = re.search(
            r"([A-Z][\w&(),. -]{3,80}?(?:Limited|Corporation|Commission|Board|Department|University|Institute|Authority|Organisation|Organization|Police|Bank|Force|Council|Committee|Ministry))\s+(?:has|is|will|invites|released|published)",
            text,
        )
        if m:
            org = clean_text(m.group(1))

    vacancies = None
    for key in ("total number of vacancies", "total vacancies", "total posts", "number of posts", "vacancies", "posts"):
        if key in fields:
            m = re.search(r"\d[\d,]*", fields[key])
            if m:
                n = int(m.group(0).replace(",", ""))
                if 0 < n <= 500000 and not (2024 <= n <= 2030):
                    vacancies = n
                    break
    if vacancies is None:
        vacancies = extract_vacancies(text)

    qualification = None
    for key in ("educational qualification", "essential qualification", "qualification", "eligibility"):
        if key in fields:
            value = fields[key]
            if (
                8 <= len(value) <= 280
                and not re.search(r"click here|apply online|given below", value, re.IGNORECASE)
                and not re.search(r"^(?:Upper\s+)?Age\s*(?:Limit|Relaxation)?\b|^Salary\b|^FAQs?\b|^Post\s+Name|^Vacanc|^How\s+to", value, re.IGNORECASE)
            ):
                qualification = value
                break
    if not qualification:
        qualification = extract_qualification(text)

    age_min, age_max = extract_age(text)
    if "age limit" in fields and age_min is None and age_max is None:
        age_min, age_max = extract_age(fields["age limit"])
        if age_min is None and age_max is None:
            a = re.search(r"(\d{2})\s*(?:to|-|–)\s*(\d{2})\s*years", fields["age limit"], re.IGNORECASE)
            if a:
                age_min, age_max = int(a.group(1)), int(a.group(2))

    fee = None
    for key in ("application fee", "exam fee", "fee"):
        if key in fields and 2 <= len(fields[key]) <= 220 and not re.search(r"^(?:details?|link)$", fields[key], re.IGNORECASE):
            fee = fields[key]
            break
    if not fee:
        fee = extract_fee(text)

    app_start = None
    for key in ("application start date", "application begin", "application start", "online application start date", "apply online start date", "starting date"):
        if key in fields:
            app_start = parse_date(fields[key])
            if app_start:
                break
    if not app_start:
        app_start = extract_start_date(text)
    if not post_date:
        for key in ("post date / update", "post date", "updated on", "last updated"):
            if key in fields:
                post_date = parse_date(fields[key])
                if post_date:
                    break
    else:
        post_date = parse_date(post_date)

    exam_date = None
    for key in ("exam date", "examination date", "date of exam", "written exam date"):
        if key in fields:
            exam_date = parse_date(fields[key]) or clean_text(fields[key])[:40] or None
            break
    if not exam_date:
        exam_date = extract_exam_date(text)

    state = None
    for key in ("job location", "location", "place of posting", "state"):
        if key in fields and 2 <= len(fields[key]) <= 80:
            state = fields[key]
            break

    apply_link, pdf_link = extract_links(scope, url)
    pay = None
    for key in ("salary", "pay scale", "pay level", "pay matrix", "remuneration", "pay"):
        if key in fields and 2 <= len(fields[key]) <= 160:
            pay = fields[key]
            break

    return {
        "title": clean_text(page_title),
        "org": org,
        "category": None,
        "sector": None,
        "state": state,
        "vacancies": vacancies,
        "qualification": qualification,
        "qualificationLevels": [],
        "ageMin": age_min,
        "ageMax": age_max,
        "fee": fee,
        "payLevel": pay,
        "salary": pay,
        "postDate": post_date,
        "applicationStart": app_start,
        "lastDate": last_date,
        "examDate": exam_date,
        "selectionStages": [],
        "syllabus": None,
        "officialNotificationPDF": pdf_link,
        "officialApplyLink": apply_link,
        "source": source,
        "sourceUrl": url,
        "lastVerified": today_ist().isoformat(),
        "summary": extract_summary(text),
    }


def is_active(last_date: str | None) -> bool:
    if not last_date:
        return False
    return last_date >= today_ist().isoformat()


def write_source_output(source_id: str, source_name: str, jobs: list[dict]) -> str:
    """Write data/scraped/<source_id>.json in the shape build_jobs.py expects."""
    os.makedirs(SCRAPED_DIR, exist_ok=True)
    path = os.path.join(SCRAPED_DIR, f"{source_id}.json")
    payload = {
        "source": source_name,
        "scrapedAt": now_iso(),
        "count": len(jobs),
        "jobs": jobs,
    }
    with open(path, "w", encoding="utf-8", newline="\n") as f:
        json.dump(payload, f, ensure_ascii=False, indent=2)
        f.write("\n")
    return path


def parallel_map(func, items, workers: int = 6):
    """Run func over items concurrently, preserving order and swallowing per-item errors."""
    results = [None] * len(items)
    with ThreadPoolExecutor(max_workers=workers) as ex:
        futures = {ex.submit(func, item): idx for idx, item in enumerate(items)}
        for fut in as_completed(futures):
            idx = futures[fut]
            try:
                results[idx] = fut.result()
            except Exception as exc:
                print(f"  ! worker error: {exc!r}", file=sys.stderr)
    return results
