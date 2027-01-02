# Job sources and daily update pipeline

Sarkari Desk is a static site. Its published dataset is `data/jobs.json`, rebuilt from
per-source scraper outputs in `data/scraped/` by `scripts/build_jobs.py`.

Only **active recruitment listings** are published: a raw listing must have a parsable
`lastDate` greater than or equal to today's date in IST (`Asia/Kolkata`). Results, admit
cards, answer keys, syllabi, admission notices and expired forms are excluded.

The machine-readable source registry is [`data/sources.json`](../data/sources.json).
The latest run health is recorded in `data/scrape_status.json`.

## Daily automation

- Workflow: [`.github/workflows/update-jobs.yml`](../.github/workflows/update-jobs.yml)
- Schedule: **daily at 06:00 IST (00:30 UTC)**; also runnable manually from the GitHub
  Actions tab (`workflow_dispatch`).
- Steps: install Python dependencies -> `python scripts/update_jobs.py` -> commit
  `data/jobs.json` and `data/scrape_status.json` if changed. GitHub Pages then serves
  the updated static data.

Run locally from the repository root:

```powershell
pip install -r requirements.txt
python scripts/update_jobs.py                     # all sources
python scripts/update_jobs.py --source freejobalert
python scripts/update_jobs.py --list
python scripts/update_jobs.py --no-build --source sarkariresult
```

## Automated sources (8)

| ID | Site | Main URL / endpoint | Scraping method | Script |
| --- | --- | --- | --- | --- |
| `sarkariresult` | SarkariResult | `https://www.sarkariresult.com/latestjob/` + subject category pages (railway, IBPS, SSC, UPSSSC, UPSC, police, Air Force, Navy, RPSC, DSSSB, HSSC, TET, BPSC) | Static HTML link lists. Cards carry `Last Date : DD/MM/YYYY`; active cards and recent undated latest-job links are fetched and their detail tables parsed. | `scripts/scrapers/sarkariresult.py` |
| `sarkariexam` | SarkariExam | `https://www.sarkariexam.com/wp-json/wp/v2/posts?categories=61,67` | WordPress REST API. Category 61 = Top Online Form, 67 = Defence Jobs. List fields first, then batch-fetch post content for job-like titles. | `scripts/scrapers/sarkariexam.py` |
| `sarkarijobfind` | SarkariJobFind | `https://sarkarijobfind.com/wp-json/wp/v2/posts?categories=1,21` | WordPress REST API. Category 1 = Latest Jobs, 21 = online form/recruitment. Parse post content tables; titles come from API (page H1 is generic). | `scripts/scrapers/sarkarijobfind.py` |
| `sarkariresultcm` | SarkariResultCM | `https://sarkariresult.com.cm/wp-json/wp/v2/posts?categories=5,7,176` + HTML pages | WordPress REST API for titles/links/dates; content field is empty (GenerateBlocks meta), so each shortlisted post's HTML page is fetched and parsed. | `scripts/scrapers/sarkariresultcm.py` |
| `rojgarresult` | RojgarResult | `https://rojgarresult.com/wp-json/wp/v2/posts?categories=38,39,47,69` | WordPress REST API. Categories 38 Recruitment, 39 Top Online Form, 47 Defence Jobs, 69 Offline Form. Parse content tables. | `scripts/scrapers/rojgarresult.py` |
| `freejobalert` | FreeJobAlert | `https://www.freejobalert.com/latest-notifications/` | Parse `table.lattbl` grids grouped by sector and state (Post Date, Board, Exam/Post, Qualification, Advt No, Last Date, article link). Fetch each active article for overview fields (Organisation, Vacancies, Age Limit, Last Date to Apply, official link). | `scripts/scrapers/freejobalert.py` |
| `indgovtjobs` | IndGovtJobs | `https://www.indgovtjobs.in/feeds/posts/default?alt=json&max-results=150&start-index=1` | Blogger JSON feed paginated by `start-index` (up to 1,500 recent posts). Shortlist recruitment titles, parse `.post-body` tables on detail pages. | `scripts/scrapers/indgovtjobs.py` |
| `govtjobguru` | GovtJobGuru | `https://govtjobguru.in/sitemap.xml` -> `jobs-sitemap*.xml` | WordPress REST API is blocked (401). Read the newest jobs sitemap plus up to 120 newest job URLs from the preceding sitemap, then parse each detail page's overview table (Organisation, Vacancies, Qualification, Last Date to Apply). | `scripts/scrapers/govtjobguru.py` |

### Shared parser

`scripts/scrapers/common.py` provides the shared fetching and extraction helpers:

- `parse_date` handles `DD/MM/YYYY`, `DD-MM-YYYY`, `DD Mon YYYY`, `Month DD, YYYY`
  and ISO dates (Indian numeric dates are day-first).
- `extract_last_date` ignores fee-payment, correction-window, exam, admit-card and
  document-upload dates and prefers explicit application/registration deadlines.
- Table fields such as `Organisation`, `Total Posts`, `Qualification`, `Age Limit`,
  `Application Fee`, `Last Date to Apply` are read from two-column rows when present.
- Shared output schema matches `scripts/build_jobs.py`; fields not present on a source
  page are left `None` and the normalizer fills categories/sectors/derived org names.

WordPress sources share `scripts/scrapers/wordpress.py`, which lists recent posts via
`/wp-json/wp/v2/posts` using only small `_fields` payloads, filters titles, then fetches
content only for shortlisted candidates.

## Official verification portals

These are the primary sources used to verify defence and central recruitment cycles.
They are **not scraped automatically** because they are PDF-heavy, Javascript/CAPTCHA
portals, login portals, or intermittently unreachable; aggregator coverage above is
monitored daily and these portals are the manual cross-check. The list is stored in
`data/sources.json` under `officialVerificationPortals`.

| Portal | URL | What it covers / how to verify |
| --- | --- | --- |
| Indian Coast Guard – CGCAT (Officers) | https://joinindiancoastguard.cdac.in/cgcat/ | Assistant Commandant (GD/Technical) batches, CGCAT registration links, Stage I/II dates. Landing page exposes batch links but not machine-readable dates; verify notification PDF/CDAC form. |
| Indian Coast Guard – CGEPT (Enrolled Personnel) | https://cgept.parikshasaarthi.in/ | Navik GD/DB and Yantrik recruitment windows (login portal; notices mirrored by aggregators). |
| Indian Air Force / AFCAT | https://afcat.edcil.co.in/ | AFCAT batches, registration/correction windows and exam dates. `afcat.cdac.in` did not resolve from this environment; the EDCIL portal and aggregator mirrors are checked. |
| Indian Air Force | https://indianairforce.nic.in/ | Agniveervayu, Airmen Group Y/Medical Assistant, Air Force Group C, officer entries (notifications are PDFs on a large dynamic portal). |
| Join Indian Navy | https://www.joinindiannavy.gov.in/ | SSC Officer, 10+2 B.Tech Cadet Entry, Agniveer SSR/MR, INET windows (HTML page shows current application window). |
| Join Indian Army | https://joinindianarmy.nic.in/ | Army SSC Technical, TES, NCC, JAG and Agniveer rallies (Javascript/CAPTCHA-heavy). |
| UPSC | https://upsc.gov.in/recruitment | Civil Services, Engineering Services, CDS, CAPF, combined recruitment notices. |
| SSC | https://ssc.gov.in/ | CGL, CHSL, MTS, GD, CPO, Stenographer notifications. |
| IBPS | https://www.ibps.in/ | PO, Clerk, SO, RRB and specialist officer notifications. |
| RRB | https://www.rrbapply.gov.in/ | NTPC, Group D, ALP, JE and technician notifications. |

### Defence coverage note (ICG / AFCAT)

Defence listings are collected from the aggregators above (SarkariResult,
SarkariExam, SarkariJobFind, SarkariResultCM, FreeJobAlert, RojgarResult,
IndGovtJobs, GovtJobGuru). The parser now takes the **application deadline from the
detail page** rather than trusting card snippets, so exam dates are not mistaken for
closing dates.

As of 2 January 2027:

- **ICG Assistant Commandant (CGCAT 01/2028)** had its application window from
  14 Dec 2026 to **27 Dec 2026** (Stage I exam 16 Jan 2027). Its previous entry in
  `jobs.json` used 16 Jan 2027 (the exam date) as the deadline and is now correctly
  rejected as expired; it will re-enter automatically when the next CGCAT cycle opens.
- **AFCAT 01/2027** registration closed on **18 Dec 2026** (correction window
  24–27 Dec 2026, exam 31 Jan 2027). There is no open AFCAT form on 2 Jan 2027, so it
  is correctly absent from active listings; the next AFCAT cycle is picked up when
  notified and posted by the sources.

Other active defence entries (e.g. IAF Agniveervayu Intake 01/2028, Navy 10+2 B.Tech,
Army SSC Technical 2027) are present. If an entry appears missing, check
`data/scrape_status.json` for source failures and search the source URLs listed above.

## Disabled / blocked sources

| Source | Reason | Revisit plan |
| --- | --- | --- |
| Employment News (`employmentnews.gov.in`) | Previous attempts returned empty/blocked responses; weekly edition is PDF-heavy. | Revisit with PDF download + text extraction pipeline and a weekly cadence. |
| SarkariNaukriDaily (`sarkarinaukridaily.in`) | Previous attempts returned empty/blocked responses; no reliable public list feed. | Revisit only if a stable list endpoint becomes available. |

## Source contract and adding a new source

1. Create `scripts/scrapers/<module>.py` exposing `scrape() -> list[dict]`.
   Emit only active recruitment records with at least `title`, `sourceUrl`, and
   `lastDate` (`YYYY-MM-DD`, IST date). Use `common.parse_detail_html` when the site
   has detail pages so extraction stays consistent.
2. Add an entry to `data/sources.json`:
   ```json
   {
     "id": "example",
     "name": "Example Jobs",
     "kind": "aggregator",
     "automated": true,
     "module": "example",
     "baseUrl": "https://example.com",
     "listUrls": ["https://example.com/jobs"],
     "technique": "Listing page + detail parser",
     "coverage": "Central/state jobs",
     "notes": "Any quirks"
   }
   ```
3. Test: `python scripts/update_jobs.py --source example`.
4. Run the full update: `python scripts/update_jobs.py`; verify `data/jobs.json` and
   `data/scrape_status.json`.
5. If the source needs new parsing logic, add it to `scripts/scrapers/common.py` only
   when it is reusable by other sources.

## Failure and quality safeguards

- Each scraper writes `data/scraped/<id>.json` with shape
  `{source, scrapedAt, count, jobs}`. A scraper that fails leaves its previous scraped
  file untouched; the failure is recorded in `data/scrape_status.json`.
- If no source succeeds, `scripts/update_jobs.py` exits non-zero and does not overwrite
  `data/jobs.json`.
- `scripts/build_jobs.py` re-checks the IST cutoff, rejects non-recruitment titles,
  drops invalid dates/URLs, normalizes organisation/state/category/sector/qualification,
  and deduplicates across sources before writing `data/jobs.json`.
