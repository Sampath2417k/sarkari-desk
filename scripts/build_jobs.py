#!/usr/bin/env python3
"""Merge and clean scraped government job listings into data/jobs.json.

Reads every *.json file in data/scraped/ (shape: {source, jobs: [...]}) and writes a
single normalized, de-duplicated, active-only dataset to data/jobs.json.
"""
from __future__ import annotations

import glob
import hashlib
import html
import json
import os
import re
import sys
import unicodedata
from datetime import date, datetime, timezone, timedelta

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
SCRAPED_DIR = os.path.join(ROOT, "data", "scraped")
OUT_PATH = os.path.join(ROOT, "data", "jobs.json")
TODAY = datetime.now(timezone(timedelta(hours=5, minutes=30))).date()  # IST build day; active listings need lastDate >= today
CUTOFF = TODAY.isoformat()

CATEGORIES = [
    "Railway", "Banking", "SSC", "UPSC", "State PSC", "Police & Defence",
    "Teaching", "Medical & Health", "Engineering & PSU", "Judiciary & Law",
    "Research & Scientific", "Agriculture", "Other",
]
SECTORS = ["Central Govt", "State Govt", "PSU", "Banking", "Autonomous", "Defence", "Judiciary"]
LEVELS = ["10th", "12th", "ITI", "Diploma", "Graduate", "Postgraduate", "Professional", "Other"]

STATES = [
    "Andhra Pradesh", "Arunachal Pradesh", "Assam", "Bihar", "Chhattisgarh", "Goa", "Gujarat",
    "Haryana", "Himachal Pradesh", "Jharkhand", "Karnataka", "Kerala", "Madhya Pradesh",
    "Maharashtra", "Manipur", "Meghalaya", "Mizoram", "Nagaland", "Odisha", "Punjab",
    "Rajasthan", "Sikkim", "Tamil Nadu", "Telangana", "Tripura", "Uttar Pradesh",
    "Uttarakhand", "West Bengal", "Andaman and Nicobar Islands", "Chandigarh",
    "Dadra and Nagar Haveli and Daman and Diu", "Delhi", "Jammu and Kashmir", "Ladakh",
    "Lakshadweep", "Puducherry",
]
STATE_ALIASES = {
    "ap": "Andhra Pradesh", "arunachal": "Arunachal Pradesh", "up": "Uttar Pradesh",
    "mp": "Madhya Pradesh", "hp": "Himachal Pradesh", "uk": "Uttarakhand", "uttarakhand": "Uttarakhand",
    "tn": "Tamil Nadu", "wb": "West Bengal", "bengal": "West Bengal", "odisha": "Odisha",
    "orissa": "Odisha", "cg": "Chhattisgarh", "chhatisgarh": "Chhattisgarh", "jk": "Jammu and Kashmir",
    "j&k": "Jammu and Kashmir", "jammu": "Jammu and Kashmir", "kashmir": "Jammu and Kashmir",
    "delhi": "Delhi", "ncr": "Delhi", "nct of delhi": "Delhi", "pondicherry": "Puducherry",
    "puducherry": "Puducherry", "andaman": "Andaman and Nicobar Islands", "nicobar": "Andaman and Nicobar Islands",
    "dadra": "Dadra and Nagar Haveli and Daman and Diu", "daman": "Dadra and Nagar Haveli and Daman and Diu",
    "dnh": "Dadra and Nagar Haveli and Daman and Diu", "jammu and kashmir": "Jammu and Kashmir",
    "ladakh": "Ladakh", "lakshadweep": "Lakshadweep", "chandigarh": "Chandigarh", "goa": "Goa",
    "assam": "Assam", "bihar": "Bihar", "gujarat": "Gujarat", "haryana": "Haryana",
    "jharkhand": "Jharkhand", "karnataka": "Karnataka", "kerala": "Kerala",
    "maharashtra": "Maharashtra", "manipur": "Manipur", "meghalaya": "Meghalaya",
    "mizoram": "Mizoram", "nagaland": "Nagaland", "punjab": "Punjab", "rajasthan": "Rajasthan",
    "sikkim": "Sikkim", "telangana": "Telangana", "tripura": "Tripura",
    "andhra": "Andhra Pradesh", "arunachal pradesh": "Arunachal Pradesh",
    "himachal": "Himachal Pradesh", "chhattisgarh": "Chhattisgarh", "tamilnadu": "Tamil Nadu",
    "tamil nadu": "Tamil Nadu", "west bengal": "West Bengal",
}

SOURCE_PRIORITY = {
    "SarkariResult": 6, "FreeJobAlert": 5, "IndGovtJobs": 5, "SarkariExam": 4,
    "GovtJobGuru": 3, "RojgarResult": 3, "SarkariJobFind": 3, "SarkariResultCM": 2,
    "SarkariNaukriDaily": 2,
}

GENERIC_TITLES = {"sarkari job find", "sarkari job", "sarkari result", "sarkari exam", "freejobalert", "indgovtjobs", "govtjobguru", "rojgarresult", "home", "latest jobs"}

ORG_ALIASES = {
    "ecl": "Eastern Coalfields Limited (ECL)",
    "midhani": "Mishra Dhatu Nigam Limited (MIDHANI)",
    "nlc": "NLC India Limited (NLC)",
    "mppgcl": "Madhya Pradesh Power Generating Company Limited (MPPGCL)",
    "nhpc": "NHPC Limited",
    "uksssc": "Uttarakhand Subordinate Service Selection Commission (UKSSSC)",
    "ukpsc": "Uttarakhand Public Service Commission (UKPSC)",
    "bpsc": "Bihar Public Service Commission (BPSC)",
    "uppsc": "Uttar Pradesh Public Service Commission (UPPSC)",
    "upsssc": "Uttar Pradesh Subordinate Services Selection Commission (UPSSSC)",
    "mppsc": "Madhya Pradesh Public Service Commission (MPPSC)",
    "rpsc": "Rajasthan Public Service Commission (RPSC)",
    "hssc": "Haryana Staff Selection Commission (HSSC)",
    "hpsc": "Haryana Public Service Commission (HPSC)",
    "opsc": "Odisha Public Service Commission (OPSC)",
    "ossc": "Odisha Staff Selection Commission (OSSC)",
    "wbpsc": "West Bengal Public Service Commission (WBPSC)",
    "tnpsc": "Tamil Nadu Public Service Commission (TNPSC)",
    "kpsc": "Karnataka Public Service Commission (KPSC)",
    "mpsc": "Maharashtra Public Service Commission (MPSC)",
    "gpsc": "Goa Public Service Commission (Goa PSC)",
    "cgpsc": "Chhattisgarh Public Service Commission (CGPSC)",
    "jkpsc": "Jammu and Kashmir Public Service Commission (JKPSC)",
    "ppsc": "Punjab Public Service Commission (PPSC)",
    "apsc": "Assam Public Service Commission (APSC)",
    "psc": "Public Service Commission",
    "dvc": "Damodar Valley Corporation (DVC)",
    "ecil": "Electronics Corporation of India Limited (ECIL)",
    "bel": "Bharat Electronics Limited (BEL)",
    "sail": "Steel Authority of India Limited (SAIL)",
    "gail": "GAIL (India) Limited",
    "ongc": "Oil and Natural Gas Corporation (ONGC)",
    "iocl": "Indian Oil Corporation Limited (IOCL)",
    "ntpc": "NTPC Limited",
    "bhel": "Bharat Heavy Electricals Limited (BHEL)",
    "drdo": "Defence Research and Development Organisation (DRDO)",
    "isro": "Indian Space Research Organisation (ISRO)",
    "aiims": "All India Institute of Medical Sciences (AIIMS)",
    "jipmer": "Jawaharlal Institute of Postgraduate Medical Education and Research (JIPMER)",
    "esic": "Employees' State Insurance Corporation (ESIC)",
    "epfo": "Employees' Provident Fund Organisation (EPFO)",
    "rbi": "Reserve Bank of India (RBI)",
    "sbi": "State Bank of India (SBI)",
    "ibps": "Institute of Banking Personnel Selection (IBPS)",
    "lic": "Life Insurance Corporation of India (LIC)",
    "niacl": "New India Assurance Company Limited (NIACL)",
    "nabard": "National Bank for Agriculture and Rural Development (NABARD)",
    "sidbi": "Small Industries Development Bank of India (SIDBI)",
    "sebi": "Securities and Exchange Board of India (SEBI)",
    "ncert": "National Council of Educational Research and Training (NCERT)",
    "ignou": "Indira Gandhi National Open University (IGNOU)",
    "kvs": "Kendriya Vidyalaya Sangathan (KVS)",
    "nvs": "Navodaya Vidyalaya Samiti (NVS)",
    "ssc": "Staff Selection Commission (SSC)",
    "upsc": "Union Public Service Commission (UPSC)",
    "rrb": "Railway Recruitment Board (RRB)",
    "neepco": "North Eastern Electric Power Corporation Limited (NEEPCO)",
    "rcfl": "Rashtriya Chemicals and Fertilizers Limited (RCFL)",
    "rcf": "Rashtriya Chemicals and Fertilizers Limited (RCFL)",
    "hocl": "Hindustan Organic Chemicals Limited (HOCL)",
    "mdl": "Mazagon Dock Shipbuilders Limited (MDL)",
    "mdnl": "Mishra Dhatu Nigam Limited (MIDHANI)",
    "pstcl": "Punjab State Transmission Corporation Limited (PSTCL)",
    "grid": "Grid Controller of India Limited (Grid-India)",
    "nhb": "National Housing Bank (NHB)",
    "uiic": "United India Insurance Company Limited (UIIC)",
    "oicl": "Oriental Insurance Company Limited (OICL)",
    "ukmssb": "Uttarakhand Medical Service Selection Board (UKMSSB)",
    "hprca": "Himachal Pradesh Rajya Chayan Aayog (HPRCA)",
    "lssssb": "Lakhimpur Social Service Selection Board (LSSSSB)",
    "asrb": "Agricultural Scientists Recruitment Board (ASRB)",
    "dpiit": "Department for Promotion of Industry and Internal Trade (DPIIT)",
    "mprdc": "Madhya Pradesh Road Development Corporation (MPRDC)",
    "cci": "Competition Commission of India (CCI)",
    "iiap": "Indian Institute of Astrophysics (IIA)",
    "lhmc": "Lady Hardinge Medical College (LHMC)",
    "dcpu": "District Child Protection Unit (DCPU)",
    "asbb": "Assam State Biodiversity Board",
}

STATE_ORG_HINTS = [
    (r"\b(bpsc|bihar)\b", "Bihar"),
    (r"\b(uksssc|ukpsc|uttarakhand)\b", "Uttarakhand"),
    (r"\b(uppsc|upsssc|upsrtc|up\s*police|uttar\s+pradesh|upesf|uptet|upessc|up\s+basic)\b", "Uttar Pradesh"),
    (r"\b(mppsc|mpesb|mppgcl|madhya\s+pradesh|mp\s+police|mp\s+board|mppeb|mp\s+high\s+court)\b", "Madhya Pradesh"),
    (r"\b(rpsc|rsmssb|rssb|rajasthan|rvunl|rsmssb)\b", "Rajasthan"),
    (r"\b(hssc|hpsc|haryana|hsvp|hssc)\b", "Haryana"),
    (r"\b(hpssc|hpsssc|hppsc|himachal)\b", "Himachal Pradesh"),
    (r"\b(cgpsc|cgvyapam|chhattisgarh)\b", "Chhattisgarh"),
    (r"\b(opsc|ossc|osssc|odisha)\b", "Odisha"),
    (r"\b(wbpsc|wbcs|wbsedcl|west\s+bengal)\b", "West Bengal"),
    (r"\b(tnpsc|tnusrb|tamil\s+nadu|trb\b)\b", "Tamil Nadu"),
    (r"\b(kpsc|kea|karnataka)\b", "Karnataka"),
    (r"\b(kerala\s+psc|kerala)\b", "Kerala"),
    (r"\b(appsc|andhra\s+pradesh)\b", "Andhra Pradesh"),
    (r"\b(tgpsc|tspsc|telangana)\b", "Telangana"),
    (r"\b(jpsc|jssc|jharkhand)\b", "Jharkhand"),
    (r"\b(jkpsc|jkssb|jammu\s+and\s+kashmir|j&k)\b", "Jammu and Kashmir"),
    (r"\b(apsc|adre|assam)\b", "Assam"),
    (r"\b(ppsc|psssb|punjab)\b", "Punjab"),
    (r"\b(dsssb|delhi)\b", "Delhi"),
    (r"\b(goa\s+psc|gpsc|goa)\b", "Goa"),
    (r"\b(mpsc\b.*maharashtra|maharashtra)\b", "Maharashtra"),
    (r"\b(apssb|arunachal)\b", "Arunachal Pradesh"),
    (r"\b(mizoram|mzpsc)\b", "Mizoram"),
    (r"\b(nagaland|npsc)\b", "Nagaland"),
    (r"\b(manipur)\b", "Manipur"),
    (r"\b(meghalaya)\b", "Meghalaya"),
    (r"\b(tripura|tpsc)\b", "Tripura"),
    (r"\b(sikkim|spsc)\b", "Sikkim"),
    (r"\b(mandya)\b", "Karnataka"),
]

QUAL_CUT_RE = re.compile(
    r"\s*(?:\.\s*)?(?:Recruitment|Notification|Vacancy\s+Details|Category\s+Wise|Post\s+Name|Important\s+Dates|Age\s+Limit|Application\s+Fee|Selection\s+Process|How\s+to\s+Apply|Read\s+(?:the\s+)?Notification).*$",
    re.IGNORECASE,
)
FEE_CUT_RE = re.compile(
    r"\s*(?:Fill\s+Form|Pay\s+the\s+Exam|Mode\s+of\s+Payment|Payment\s+Mode|Through\s+UPI|Important\s+Note|Read\s+the\s+Notification).*$",
    re.IGNORECASE,
)
AGGREGATOR_RE = re.compile(
    r"(^latest\b.*\bjobs\b|vacanc(?:y|ies)\s+for\s+freshers|\bupcoming\b.*\bjobs\b|"
    r"^\d+\+?\s*(?:latest\s+)?(?:govt|government|sarkari|bank|railway)\s+jobs\b|"
    r"\bgovt\s+jobs\s+\d{4}\b|\bgovernment\s+jobs\s+\d{4}\b|\bsarkari\s+naukri\s+\d{4}\b)",
    re.IGNORECASE,
)
QUAL_JUNK_RE = re.compile(
    r"\b(apply\s+online|can\s+apply|apply\s+for|apply\s+offline|walk[\s-]*in\s+interview\s+for|"
    r"qualifications?\s+can\s+apply|as\s+prescribed\s+for\s+the\s+respective|"
    r"given\s+on\s+the\s+bank\s+website|more\s+details|for\s+more\s+details)\b",
    re.IGNORECASE,
)
QUAL_START_RE = re.compile(
    r"\b(?:10\+2|10th|12th|matric(?:ulation)?|intermediate|iti\b|diploma|bachelor(?:'?s)?|master(?:'?s)?|"
    r"graduat(?:e|ion)|post\s*graduate|postgraduate|b\.\s*(?:a|sc|com|tech|e|ed|lib|pharm|ca)\b|"
    r"m\.\s*(?:a|sc|com|tech|ed|pharm|ba)\b|btech|mtech|bsc|msc|bcom|mcom|bca|mca|bba|mba|pgdm|"
    r"ll\.?\s*b|mbbs|bds|gnm|b\.?\s*nursing|ph\.?\s*d|degree\b|ca\b|cs\b|chartered\s+accountant)",
    re.IGNORECASE,
)
TITLE_QUAL_RE = re.compile(
    r"\b(10th\s*(?:pass|level)?|12th\s*(?:pass|level)?|matric(?:ulation)?|intermediate|iti|diploma|graduate|post\s*graduate|postgraduate|b\.?\s*tech|b\.?\s*e\b|b\.?\s*sc|b\.?\s*com|b\.?\s*a\b|m\.?\s*sc|m\.?\s*com|m\.?\s*a\b|m\.?\s*tech|mba|bca|b\.?\s*ed|ll\.?\s*b|mbbs|bds|gnm|b\.?\s*sc\s*nursing|nursing|ph\.?\s*d)\b",
    re.IGNORECASE,
)

STOP_TOKENS = {
    "online", "form", "apply", "application", "recruitment", "recruitments", "vacancy", "vacancies",
    "post", "posts", "notification", "notifications", "2024", "2025", "2026", "2027", "2028",
    "various", "the", "of", "and", "for", "in", "to", "govt", "government", "latest", "advt",
    "no", "new", "through", "direct", "under", "board", "commission", "department", "india",
    "indian", "central", "state", "exam", "examination", "bharti", "bharati", "naukri", "result",
    "admit", "card", "answer", "key", "syllabus", "admission", "scholarship",
}

NON_JOB_RE = re.compile(
    r"\b(admit\s*card|hall\s*ticket|call\s*letter|results?\b|answer\s*key|answer\s*sheet|"
    r"cut\s*off|score\s*card|merit\s*list|final\s*result|selection\s*list|waiting\s*list|"
    r"exam\s*city|exam\s*city\s*intimation|response\s*sheet|objection|challenge|"
    r"syllabus|admission|scholarship|document\s*verification|dv\s*notice|counselling|"
    r"correction\s*form|edit\s*form|edit\s*/?\s*correction)\b",
    re.IGNORECASE,
)
JOB_HINT_RE = re.compile(
    r"\b(recruitment|online\s*form|apply\s*online|vacancy|vacancies|post|posts|bharti|"
    r"notification|hiring|walk[\s-]*in|engagement|apprentice|trainee|officer|clerk|"
    r"constable|sub[\s-]*inspector|engineer|assistant|teacher|professor|nurse|stenographer|"
    r"je\b|ae\b|po\b|cgl|chsl|mts|gd\b|alp|tet|net|set|group\s*[abcd]|si\b)\b",
    re.IGNORECASE,
)

ORG_PREFIX_RE = re.compile(
    r"^(?:name\s+of\s+(?:the\s+)?post|post\s+name|name\s+and\s+address\s+of\s+(?:the\s+)?office|"
    r"organisation(?:\s+name)?|organization(?:\s+name)?|recruitment(?:\s+name)?|"
    r"recruiting\s+agency|department(?:\s+name)?|board(?:\s+name)?|name)\s*[:\-|]\s*",
    re.IGNORECASE,
)
ORG_CUT_RE = re.compile(
    r"\s*(?:\||;|\badv(?:t)?\.?\s*(?:no|number)\b|\bAdvertisement\s+No\b|\bF\.?\s*No\b|"
    r"\bNotification\s+No\b|\bPost\s+Name\b|\bTotal\s+(?:Post|Vacanc)|\bName\s+Of\s+Post\b).*$",
    re.IGNORECASE,
)
GARBAGE_FRAGMENT_RE = re.compile(
    r"\b(candidates?\s+(?:are|can|should|must|who)|submit\s+their|those\s+candidates|"
    r"read\s+the|has\s+(?:been\s+)?released|have\s+been\s+released|is\s+inviting|"
    r"are\s+invited|click\s+here|visit\s+the|official\s+website|for\s+more\s+details|"
    r"before\s+applying|given\s+below|mentioned\s+below|as\s+per\s+the|all\s+the\s+details|"
    r"interested\s+and\s+eligible|sentence\s+here|www\.)\b",
    re.IGNORECASE,
)


def clean_text(value) -> str:
    if value is None:
        return ""
    s = str(value)
    s = html.unescape(s)
    s = re.sub(r"<[^>]+>", " ", s)
    s = s.replace("\u00a0", " ")
    s = re.sub(r"\?(?=\s*\d)", "₹", s)
    s = s.replace("&#8377;", "₹").replace("&nbsp;", " ")
    s = re.sub(r"[\u200b-\u200d\ufeff]", "", s)
    s = re.sub(r"\s+", " ", s).strip(" \t\r\n|;,.-–—")
    return s


def strip_brackets(s: str) -> str:
    return re.sub(r"\[[^\]]*\]", "", s).strip()


def clean_title(raw: str) -> str:
    t = clean_text(raw)
    t = re.sub(r"\s*\|\s*Last\s*Date\s*:?\s*\d{1,2}[/-]\d{1,2}[/-]\d{2,4}.*$", "", t, flags=re.I)
    t = re.sub(r"\s*[-–|]\s*Last\s*Date\s*:?\s*\d{1,2}[/-]\d{1,2}[/-]\d{2,4}.*$", "", t, flags=re.I)
    t = re.sub(r"^(?:Sarkari\s*Result\w*|FreeJobAlert|SarkariExam|IndGovtJobs)\s*[:\-|]\s*", "", t, flags=re.I)
    t = re.sub(r"\s+", " ", t).strip(" -–|:;,.")
    return t[:180]


def clean_org(raw: str, title: str) -> str:
    o = clean_text(raw)
    o = ORG_PREFIX_RE.sub("", o)
    o = ORG_CUT_RE.sub("", o)
    o = re.sub(r"\s*\|\s*.*$", "", o)
    o = strip_brackets(o).strip(" -–|:;,.")
    # If starts with "Name Of Post" remnants or looks like nav / sentence, rebuild from known patterns
    if len(o) > 90 or GARBAGE_FRAGMENT_RE.search(o) or not o:
        o = derive_org(title) or o
    if len(o) > 90:
        o = o[:90].rsplit(" ", 1)[0].strip(" -–|:;,.")
    if o and o.lower() in title.lower() and len(o.split()) >= 3:
        derived = derive_org(title)
        if derived:
            o = derived
    key = o.lower().strip(" .")
    if key in ORG_ALIASES:
        o = ORG_ALIASES[key]
    return o or "Government Recruitment"


def title_from_slug(url: str) -> str:
    try:
        raw_path = re.sub(r"^https?://[^/]+/", "", url).split("?")[0]
        segments = [re.sub(r"\.(html?|php|aspx?)$", "", seg) for seg in raw_path.split("/") if seg]
        path = max(segments, key=len) if segments else ""
        path = re.sub(r"[-_]\d{5,}$", "", path)
        words = [w for w in re.split(r"[-_]+", path) if w and not w.isdigit()]
        if not words:
            return ""
        small = {"for", "and", "the", "of", "in", "to", "at", "on", "a", "an"}
        out = []
        for i, w in enumerate(words):
            lw = w.lower()
            if lw in ("up", "ssc", "rrb", "upsc", "bpsc", "ibps", "sbi", "rbi", "iti", "b", "m", "je", "ae", "si", "posts", "post", "vacancy", "vacancies", "recruitment", "online", "form", "apply", "notification"):
                out.append(lw.upper() if lw in ("up", "ssc", "rrb", "upsc", "bpsc", "ibps", "sbi", "rbi", "iti", "si", "je", "ae") else lw)
            elif i > 0 and lw in small:
                out.append(lw)
            else:
                out.append(lw.capitalize())
        return " ".join(out)[:150]
    except Exception:
        return ""


ORG_HINTS = [
    (r"\brrb\b|railway\s+recruitment\s+board|railway", "Railway Recruitment Board (RRB)"),
    (r"\bssc\b|staff\s+selection\s+commission", "Staff Selection Commission (SSC)"),
    (r"\bupsc\b|union\s+public\s+service\s+commission", "Union Public Service Commission (UPSC)"),
    (r"\bibps\b", "Institute of Banking Personnel Selection (IBPS)"),
    (r"\bsbi\b|state\s+bank\s+of\s+india", "State Bank of India (SBI)"),
    (r"\brbi\b|reserve\s+bank", "Reserve Bank of India (RBI)"),
    (r"\bdrdo\b", "Defence Research and Development Organisation (DRDO)"),
    (r"\bisro\b", "Indian Space Research Organisation (ISRO)"),
    (r"\baiims\b", "All India Institute of Medical Sciences (AIIMS)"),
    (r"\bcrpf\b", "Central Reserve Police Force (CRPF)"),
    (r"\bbsf\b", "Border Security Force (BSF)"),
    (r"\bcisf\b", "Central Industrial Security Force (CISF)"),
    (r"\bitbp\b|indu.?tibetan\s+border", "Indo-Tibetan Border Police (ITBP)"),
    (r"\bssb\b|sashastra\s+seema\s+bal", "Sashastra Seema Bal (SSB)"),
    (r"\bncb\b", "Narcotics Control Bureau (NCB)"),
    (r"\bncb\b", "Narcotics Control Bureau (NCB)"),
    (r"\bindian\s+army|\barmy\b", "Indian Army"),
    (r"\bindian\s+navy|\bnavy\b", "Indian Navy"),
    (r"\bindian\s+air\s*force|airforce|air\s+force", "Indian Air Force"),
    (r"\bcoast\s+guard\b", "Indian Coast Guard"),
    (r"\bassam\s+rifles\b", "Assam Rifles"),
    (r"\bdelhi\s+police\b", "Delhi Police"),
    (r"\bup\s*police|uttar\s+pradesh\s+police", "Uttar Pradesh Police"),
    (r"\bdsssb\b", "Delhi Subordinate Services Selection Board (DSSSB)"),
    (r"\buppsc\b|uttar\s+pradesh\s+public\s+service", "Uttar Pradesh Public Service Commission (UPPSC)"),
    (r"\bupsssc\b", "Uttar Pradesh Subordinate Services Selection Commission (UPSSSC)"),
    (r"\bbpsc\b|bihar\s+public\s+service", "Bihar Public Service Commission (BPSC)"),
    (r"\bbsseb\b|bihar\s+school", "Bihar School Examination Board (BSEB)"),
    (r"\bmppsc\b|madhya\s+pradesh\s+public\s+service", "Madhya Pradesh Public Service Commission (MPPSC)"),
    (r"\bmpesb\b|madhya\s+pradesh\s+employee", "Madhya Pradesh Employee Selection Board (MPESB)"),
    (r"\brpsc\b|rajasthan\s+public\s+service", "Rajasthan Public Service Commission (RPSC)"),
    (r"\brsmssb\b|rajasthan\s+subordinate", "Rajasthan Subordinate and Ministerial Services Selection Board (RSMSSB)"),
    (r"\bukpsc\b|uttarakhand\s+public\s+service", "Uttarakhand Public Service Commission (UKPSC)"),
    (r"\buksssc\b|uttarakhand\s+subordinate", "Uttarakhand Subordinate Service Selection Commission (UKSSSC)"),
    (r"\bhpsc\b|haryana\s+public\s+service", "Haryana Public Service Commission (HPSC)"),
    (r"\bhssc\b|haryana\s+staff\s+selection", "Haryana Staff Selection Commission (HSSC)"),
    (r"\bhpssc\b|himachal\s+pradesh\s+staff", "Himachal Pradesh Staff Selection Commission (HPSSSC)"),
    (r"\bjkpsc\b", "Jammu and Kashmir Public Service Commission (JKPSC)"),
    (r"\bjkssb\b", "Jammu and Kashmir Services Selection Board (JKSSB)"),
    (r"\bmp\s*psc\b", "Madhya Pradesh Public Service Commission (MPPSC)"),
    (r"\bcgpsc\b|chhattisgarh\s+public\s+service", "Chhattisgarh Public Service Commission (CGPSC)"),
    (r"\bcgvyapam\b", "Chhattisgarh Professional Examination Board (CG Vyapam)"),
    (r"\bgpsc\b|goa\s+public\s+service", "Goa Public Service Commission (Goa PSC)"),
    (r"\bkpsc\b|karnataka\s+public\s+service", "Karnataka Public Service Commission (KPSC)"),
    (r"\bkea\b|karnataka\s+examination", "Karnataka Examinations Authority (KEA)"),
    (r"\bkerala\s+psc\b|\bkpsc\b", "Kerala Public Service Commission (Kerala PSC)"),
    (r"\bmpsc\b|maharashtra\s+public\s+service", "Maharashtra Public Service Commission (MPSC)"),
    (r"\bmaharashtra\s+police", "Maharashtra Police"),
    (r"\bopsc\b|odisha\s+public\s+service", "Odisha Public Service Commission (OPSC)"),
    (r"\bossc\b|odisha\s+staff\s+selection", "Odisha Staff Selection Commission (OSSC)"),
    (r"\bossb\b", "Odisha Sub-Ordinate Staff Selection Commission (OSSSC)"),
    (r"\bppsc\b|punjab\s+public\s+service", "Punjab Public Service Commission (PPSC)"),
    (r"\bpsssb\b", "Punjab Subordinate Services Selection Board (PSSSB)"),
    (r"\btnpsc\b|tamil\s+nadu\s+public\s+service", "Tamil Nadu Public Service Commission (TNPSC)"),
    (r"\btrb\b|teachers\s+recruitment\s+board", "Teachers Recruitment Board (TRB)"),
    (r"\btgpsc\b|telangana\s+public\s+service", "Telangana Public Service Commission (TGPSC)"),
    (r"\bappsc\b|andhra\s+pradesh\s+public\s+service", "Andhra Pradesh Public Service Commission (APPSC)"),
    (r"\bapssb\b|arunachal", "Arunachal Pradesh Staff Selection Board (APSSB)"),
    (r"\bapsc\b|assam\s+public\s+service", "Assam Public Service Commission (APSC)"),
    (r"\badre\b|assam\s+direct\s+recruitment", "Assam Direct Recruitment Exam (ADRE)"),
    (r"\bmpsc\b", "Manipur Public Service Commission (MPSC)"),
    (r"\bmpsc\b", "Meghalaya Public Service Commission (MPSC)"),
    (r"\bmp\b.*\bsc\b", "Meghalaya Public Service Commission (MPSC)"),
    (r"\bmzpsc\b", "Mizoram Public Service Commission (Mizoram PSC)"),
    (r"\bnpsc\b", "Nagaland Public Service Commission (NPSC)"),
    (r"\bspsc\b", "Sikkim Public Service Commission (SPSC)"),
    (r"\btpsc\b", "Tripura Public Service Commission (TPSC)"),
    (r"\bwbpsc\b|west\s+bengal\s+public\s+service", "West Bengal Public Service Commission (WBPSC)"),
    (r"\bwbcs\b|west\s+bengal\s+civil", "West Bengal Civil Service (WBCS)"),
    (r"\bwbsedcl\b|west\s+bengal\s+state\s+electricity", "West Bengal State Electricity Distribution Company (WBSEDCL)"),
    (r"\bupsrtc\b", "Uttar Pradesh State Road Transport Corporation (UPSRTC)"),
    (r"\bupesf\b|upessc|uptet|up\s+basic\s+education", "Uttar Pradesh Basic Education Board (UPESSC)"),
    (r"\bibps\b", "Institute of Banking Personnel Selection (IBPS)"),
    (r"\bniacl\b|new\s+india\s+assurance", "New India Assurance Company Limited (NIACL)"),
    (r"\blic\s*hfl\b|lic\s+housing\s+finance", "LIC Housing Finance Limited (LIC HFL)"),
    (r"\blic\b|life\s+insurance\s+corporation", "Life Insurance Corporation of India (LIC)"),
    (r"\bsebi\b", "Securities and Exchange Board of India (SEBI)"),
    (r"\bnabard\b", "National Bank for Agriculture and Rural Development (NABARD)"),
    (r"\bsidbi\b", "Small Industries Development Bank of India (SIDBI)"),
    (r"\bnhai\b", "National Highways Authority of India (NHAI)"),
    (r"\bnit\b|national\s+institute\s+of\s+technology", "National Institute of Technology (NIT)"),
    (r"\baiims\b|all\s+india\s+institute", "All India Institute of Medical Sciences (AIIMS)"),
    (r"\bjipmer\b", "Jawaharlal Institute of Postgraduate Medical Education and Research (JIPMER)"),
    (r"\bicmr\b|indian\s+council\s+of\s+medical", "Indian Council of Medical Research (ICMR)"),
    (r"\bcsir\b", "Council of Scientific and Industrial Research (CSIR)"),
    (r"\bicar\b|indian\s+council\s+of\s+agricultural", "Indian Council of Agricultural Research (ICAR)"),
    (r"\bbarc\b|bhabha\s+atomic", "Bhabha Atomic Research Centre (BARC)"),
    (r"\bnpcil\b|nuclear\s+power", "Nuclear Power Corporation of India Limited (NPCIL)"),
    (r"\bongc\b|oil\s+and\s+natural\s+gas", "Oil and Natural Gas Corporation (ONGC)"),
    (r"\biocl\b|indian\s+oil", "Indian Oil Corporation Limited (IOCL)"),
    (r"\bntpc\b", "NTPC Limited"),
    (r"\bbhel\b", "Bharat Heavy Electricals Limited (BHEL)"),
    (r"\bdrdo\b", "Defence Research and Development Organisation (DRDO)"),
    (r"\bisro\b", "Indian Space Research Organisation (ISRO)"),
    (r"\bnta\b|national\s+testing\s+agency", "National Testing Agency (NTA)"),
    (r"\bignou\b", "Indira Gandhi National Open University (IGNOU)"),
    (r"\bdu\b|delhi\s+university", "University of Delhi (DU)"),
    (r"\bjnv\b|navodaya", "Navodaya Vidyalaya Samiti (NVS)"),
    (r"\bkvs\b|kendriya\s+vidyalaya", "Kendriya Vidyalaya Sangathan (KVS)"),
    (r"\bnvs\b", "Navodaya Vidyalaya Samiti (NVS)"),
    (r"\bmadras\s+high\s+court", "Madras High Court"),
    (r"\ballahabad\s+high\s+court", "Allahabad High Court"),
    (r"\bdelhi\s+high\s+court", "Delhi High Court"),
    (r"\bpatna\s+high\s+court", "Patna High Court"),
    (r"\bbombay\s+high\s+court", "Bombay High Court"),
]


def title_case_org(text: str) -> str:
    # Keep acronyms like RRB, SSC, UPSC, IBPS intact where possible.
    words = text.split()
    out = []
    for w in words:
        if len(w) <= 4 and w.isupper():
            out.append(w)
        elif w.isupper() and len(w) > 4:
            out.append(w)
        else:
            out.append(w[:1].upper() + w[1:].lower() if w.islower() else w)
    return " ".join(out)


def derive_org(text: str) -> str:
    for pattern, org in ORG_HINTS:
        if re.search(pattern, text, re.IGNORECASE):
            return org
    # Try leading proper-noun phrase from title before "Recruitment/Online Form"
    t = re.split(r"\b(?:recruitment|online\s+form|apply\s+online|vacancy|notification|bharti)\b", text, maxsplit=1, flags=re.IGNORECASE)[0]
    t = strip_brackets(t).strip(" -–|:;,.")
    if 2 <= len(t) <= 60:
        return title_case_org(t)
    return ""


def infer_category(text: str) -> str:
    t = text.lower()
    if re.search(r"\b(rrb|railway|rail\s+wheel|rail\s+vikas|rvnl|rvunl|dmrc|mmrda|metro|rrc|rail\s+coach|ircon|rites|wcr|ncr|ecr|erc|ser|scr|nfr|nwr|ecor|swr|railway\s+board)\b", t):
        return "Railway"
    if re.search(r"\b(ibps|sbi|rbi|bank\s+of|bank|rrb\s+po|banking|nabard|sidbi|sebi|lic|niacl|ubi|pnb|bob|canara|union\s+bank|indian\s+bank|central\s+bank|idbi|iob|uco\s+bank)\b", t):
        return "Banking"
    if re.search(r"\bupsc\b|union\s+public\s+service", t):
        return "UPSC"
    if re.search(r"\bssc\b|staff\s+selection", t):
        return "SSC"
    if re.search(r"\b(police|constable|sub[\s-]*inspector|\bsi\b|army|navy|air\s*force|airforce|agniveer|agniveervayu|agnipath|bsf|crpf|cisf|itbp|ssb|assam\s+rifles|coast\s+guard|defence|defense|military|ncc|fire\s+service|home\s+guard)\b", t):
        return "Police & Defence"
    if re.search(r"\b(teacher|teaching|professor|lecturer|prt|tgt|pgt|tet|ctet|ustet|stet|educator|education\s+officer|principal|headmaster|library|lab\s+assistant|b\.?ed)\b", t):
        return "Teaching"
    if re.search(r"\b(nurse|nursing|medical|health|aiims|jipmer|pharmacist|doctor|mbbs|bds|paramedical|lab\s+technician|radiographer|anm\b|gnm|dental|ayush|hospital|veterinary|physiotherapist|icu|senior\s+resident|junior\s+resident|resident\s+doctor)\b", t):
        return "Medical & Health"
    if re.search(r"\b(high\s+court|district\s+court|civil\s+judge|judicial|judge|prosecutor|law\s+officer|legal|advocate|public\s+prosecutor|judiciary|court)\b", t):
        return "Judiciary & Law"
    if re.search(r"\b(research|scientist|scientific|isro|drdo|barc|csir|icar|icmr|nari|bric|iiser|iit\b|nit\b|nisar|sac\b)\b", t):
        return "Research & Scientific"
    if re.search(r"\b(agricultur|agri\b|horticultur|animal\s+husbandry|fisheries|forest\s+guard|forest|gardener|krishi)\b", t):
        return "Agriculture"
    if re.search(r"\b(psc\b|public\s+service\s+commission|service\s+commission|selection\s+commission|selection\s+board|subordinate\s+services|staff\s+selection|vyapam|patwari|lekhpal|mandi|gram\s+panchayat|uksssc|upsssc|uksssc|sssb|hssc|ossc|osssc|rgpv|mppeb|mpesb|rsmssb|rssb|jkssb|jkpsc)\b", t):
        return "State PSC"
    if re.search(r"\b(engineer|engineering|technical|technician|psu\b|ntpc|bhel|ongc|iocl|gail|sail|nhai|npcil|rvnl|jr\.?\s*engineer|je\b|ae\b|assistant\s+engineer|junior\s+engineer|diploma\s+trainee|apprentice|midhani|ecl\b|nlc\b|mppgcl|nhpc|ecil|bel\b|coal\s+india|power\s+generating|power\s+corporation|corporation\s+limited|nigam\s+limited)\b", t):
        return "Engineering & PSU"
    if re.search(r"\b(railway|rrb|rail)\b", t):
        return "Railway"
    if re.search(r"\b(limited|ltd\b|nigam|corporation|authority|sansthan)\b", t):
        return "Engineering & PSU"
    return "Other"


def infer_sector(text: str, category: str, state: str, org: str = "") -> str:
    t = f"{text} {org}".lower()
    if category == "Police & Defence":
        return "Defence"
    if category == "Banking":
        return "Banking"
    if category == "Judiciary & Law":
        return "Judiciary"
    if category == "Engineering & PSU":
        return "PSU"
    if re.search(r"\b(psc\b|public\s+service\s+commission|ssc\b|staff\s+selection|selection\s+(?:commission|board)|subordinate\s+services|vyapam|mpesb|mppeb|rsmssb|rssb|ossc|osssc|uksssc|upsssc|jkssb|jkpsc|dsssb)\b", t):
        return "State Govt" if state != "All India" or re.search(r"\b(psc|ssc|sssb|selection|board|commission|vyapam)\b", t) else "Central Govt"
    if re.search(r"\b(ntpc|bhel|ongc|iocl|gail|sail|nhai|npcil|rvnl|ircon|rites|psu|midhani|ecl\b|nlc\b|mppgcl|nhpc|ecil|bel\b|coal\s+india|limited|ltd\b|corporation\s+limited|nigam)\b", t):
        return "PSU"
    if category in ("Engineering & PSU",) and re.search(r"\b(power|mining|coal|steel|oil|gas|railway|rail|electricity|minerals?|heavy|engineering|corporation|nigam|limited|ltd)\b", t):
        return "PSU"
    if re.search(r"\b(rrb|railway|ssc\b|upsc\b|ibps\b|crpf|bsf|cisf|itbp|ssb\b|assam\s+rifles|coast\s+guard|army|navy|air\s*force|aiims|jipmer|drdo|isro|barc|csir|icar|icmr|nta\b|ignou\b|delhi\s+university|kvs|nvs|esic|epfo|lic|rbi|sebi|nabard|sidbi|india\s+post|post\s+office|income\s+tax|customs|cbse|ncb)\b", t):
        if re.search(r"\b(aiims|jipmer|iit|nit|university|college|institute|ignou|icmr|csir|icar|barc|isro|drdo|cbse|nta)\b", t):
            return "Autonomous"
        return "Central Govt"
    if state != "All India" and re.search(r"\b(psc\b|public\s+service\s+commission|state\s+government|govt\.?\s+of|government\s+of|selection\s+board|selection\s+commission|vyapam|police|court|district\s+court|high\s+court)\b", t):
        return "State Govt"
    if re.search(r"\b(limited|ltd\b|corporation|nigam|psu\b|authority|sansthan)\b", t):
        return "PSU"
    return "Central Govt"


def normalize_state(raw, text: str) -> str:
    s = clean_text(raw)
    tl = " " + text.lower() + " "
    # strong state-body hints in org/title override a vague "All India"
    hint_state = None
    for pattern, val in STATE_ORG_HINTS:
        if re.search(pattern, tl, re.IGNORECASE):
            hint_state = val
            break
    if s:
        sl = s.lower().strip()
        if sl not in ("all india", "india", "pan india", "pan-india", "central", "central govt", "anywhere in india"):
            for st in STATES:
                if sl == st.lower() or sl == st.lower().replace(" and ", " & "):
                    return st
            if sl in STATE_ALIASES:
                return STATE_ALIASES[sl]
            matched = None
            for key, val in STATE_ALIASES.items():
                if len(key) > 3 and key in sl:
                    matched = val
                    break
            if matched:
                return matched
            if "," in s or " and " in s.lower():
                return hint_state or "All India"
        elif hint_state:
            return hint_state
        else:
            return "All India"
    if hint_state:
        return hint_state
    for st in STATES:
        if st.lower() in tl:
            return st
    for key, val in STATE_ALIASES.items():
        if len(key) > 2 and re.search(r"\b" + re.escape(key) + r"\b", tl):
            return val
    return "All India"


def parse_int(value):
    if value is None or isinstance(value, bool):
        return None
    if isinstance(value, (int, float)):
        n = int(value)
        return n if n >= 0 else None
    s = clean_text(value)
    if not s:
        return None
    m = re.search(r"\d[\d,]*", s)
    if not m:
        return None
    try:
        return int(m.group(0).replace(",", ""))
    except ValueError:
        return None


def infer_levels(text: str, existing=None) -> list[str]:
    t = text.lower()
    levels = []
    if existing:
        for lv in existing if isinstance(existing, list) else [existing]:
            lv = clean_text(lv)
            if lv in LEVELS and lv not in levels:
                levels.append(lv)
    if re.search(r"\b(10th|10\s*th|matric|matriculation|high\s*school|sslc|class\s*10|10th\s*pass)\b", t):
        if "10th" not in levels: levels.append("10th")
    if re.search(r"\b(12th|12\s*th|intermediate|higher\s+secondary|hsc|\+2|class\s*12|12th\s*pass|senior\s+secondary)\b", t):
        if "12th" not in levels: levels.append("12th")
    if re.search(r"\b(iti\b|industrial\s+training|trade\s+certificate|ncvt|scvt)\b", t):
        if "ITI" not in levels: levels.append("ITI")
    if re.search(r"\b(diploma|polytechnic)\b", t):
        if "Diploma" not in levels: levels.append("Diploma")
    if re.search(r"\b(post\s*graduate|postgraduate|master'?s?|m\.?a\b|m\.?sc|m\.?com|m\.?tech|mba|pgdm|pg\s+degree|ph\.?d|doctorate)\b", t):
        if "Postgraduate" not in levels: levels.append("Postgraduate")
    if re.search(r"\b(graduate|graduation|bachelor|b\.?a\b|b\.?sc|b\.?com|b\.?tech|b\.?e\b|b\.?c\.?a|bca|bba|any\s+degree|degree\s+in)\b", t):
        if "Graduate" not in levels: levels.append("Graduate")
    if re.search(r"\b(mbbs|bds|b\.?ed\b|ll\.?b|b\.?n\.?y?s|gnm|b\.?sc\s*nursing|nursing|pharm\.?d|b\.?pharm|professional|chartered\s+accountant|ca\b|cs\b|icwa)\b", t):
        if "Professional" not in levels: levels.append("Professional")
    if not levels and existing is None:
        return []
    return levels


def clean_qualification(raw) -> str | None:
    s = clean_text(raw)
    if not s:
        return None
    s = QUAL_CUT_RE.sub("", s).strip(" .,;|-")
    s = re.sub(r"\s*\b(?:More\s+Details|More\s+Eligibility|More\s+Info(?:rmation)?|Read\s+Notification)\b.*$", "", s, flags=re.IGNORECASE).strip(" .,;|-…")
    s = re.sub(r"^(\w+)\s+\1\b", r"\1", s, flags=re.IGNORECASE)
    s = re.sub(r"^[)\](.,;:\-]+\s*", "", s)
    if len(s) < 3 or GARBAGE_FRAGMENT_RE.search(s) or QUAL_JUNK_RE.search(s):
        return None
    if re.match(r"^[a-z]\s", s):
        return None
    m = QUAL_START_RE.search(s)
    if m and m.start() > 0:
        prefix = s[:m.start()]
        if re.search(r"\d|\b(?:post|posts|vacanc|officer|assistant|engineer|teacher|manager|clerk|constable|inspector|trainee|apprentice)\b", prefix, re.IGNORECASE):
            s = s[m.start():].strip(" .,;|-")
    if len(s) > 130:
        parts = re.split(r"(?<=[.;])\s+", s)
        s = parts[0].strip(" .,;|-")
        if len(s) > 130:
            s = s[:127].rsplit(" ", 1)[0].strip(" .,;|-")
    if len(s) < 3 or QUAL_JUNK_RE.search(s):
        return None
    if s.count(",") >= 4 and len(s) < 60:
        return None
    # Must mention a qualification-ish word or degree
    if not re.search(r"(pass|10th|12th|matric|intermediate|graduat|degree|diploma|iti|b\.|m\.|bachelor|master|nursing|gnm|mbbs|bds|b\.?ed|ll\.?b|ph\.?d|pharmacy|engineering|ca\b|cs\b|computer|technical|trade|apprentice|8th|5th|7th|literate)", s, re.IGNORECASE):
        return None
    s = s.strip(" ,;|-")
    return s[:140]


def clean_fee(raw) -> str | None:
    s = clean_text(raw)
    if not s or len(s) < 2:
        return None
    s = FEE_CUT_RE.sub("", s).strip(" ;|,-")
    s = re.sub(r"\s*;\s*", "; ", s)
    s = re.sub(r"(?:;\s*){2,}", "; ", s).strip(" ;|,-")
    if len(s) < 2 or len(s) > 200:
        return None
    if GARBAGE_FRAGMENT_RE.search(s) or "www." in s:
        return None
    if not re.search(r"(₹|\d|free|nil|fee)", s, re.IGNORECASE):
        return None
    return s[:190]


def clean_pay(raw) -> str | None:
    s = clean_text(raw)
    if not s or len(s) < 2 or len(s) > 120:
        return None
    if GARBAGE_FRAGMENT_RE.search(s) or len(s.split()) > 18:
        return None
    if re.search(r"\b(level|pay\s*scale|pay\s*matrix|₹|rs\.?\s*\d|matrix|consolidated|honorarium|stipend)", s, re.IGNORECASE):
        return s[:110]
    if re.match(r"^(level\s*\d+|pay\s*level|₹?[\d,]+)", s, re.IGNORECASE):
        return s[:110]
    return None


def clean_selection(raw) -> list[str]:
    if not raw:
        return []
    items = raw if isinstance(raw, list) else re.split(r"[,;/|]+", str(raw))
    out = []
    stage_re = re.compile(r"(written|exam|test|interview|document|verification|dv\b|medical|physical|pet\b|pst\b|skill|typing|trade|computer|cbt|tier|prelims|mains|screening|shortlist|merit|driving|personality|gd\b|group\s+discussion|presentation|walk[\s-]*in|counselling|joining|training|demo|teaching\s+aptitude|research|aptitude|interview|viva)", re.IGNORECASE)
    for it in items:
        s = clean_text(it)
        if not s or len(s) > 45 or len(s) < 3:
            continue
        if GARBAGE_FRAGMENT_RE.search(s) or s.lower().startswith(("before ", "after ", "read ", "click ", "candidates")):
            continue
        if len(s.split()) > 6:
            continue
        if stage_re.search(s):
            s = s.strip(" -–|:;,.")
            if s and s not in out:
                out.append(s)
    return out[:8]


def clean_summary(raw, org, title, last_date, vacancies):
    s = clean_text(raw)
    ok = bool(s) and 30 <= len(s) <= 280 and not re.search(r"\|\s*$|\bname\s+of\s+post\b|\bwww\.", s, re.IGNORECASE)
    if ok:
        # keep first 2 sentences
        parts = re.split(r"(?<=[.!?])\s+", s)
        s = " ".join(parts[:2]).strip()
        return s[:260]
    vac = f" ({vacancies:,} vacancies)" if isinstance(vacancies, int) and vacancies > 0 else ""
    return f"{org} invites applications for {title}{vac}. Application last date: {last_date}."


def parse_date(value) -> str | None:
    if not value:
        return None
    s = clean_text(value)
    m = re.search(r"(?<!\d)(\d{4})-(\d{2})-(\d{2})(?!\d)", s)
    if m:
        y, mo, d = map(int, m.groups())
        try:
            return date(y, mo, d).isoformat()
        except ValueError:
            return None
    m = re.search(r"(?<!\d)(\d{1,2})[/\-.](\d{1,2})[/\-.](\d{4}|\d{2})(?!\d)", s)
    if m:
        d, mo, y = map(int, m.groups())
        if y < 100:
            y += 2000
        try:
            return date(y, mo, d).isoformat()
        except ValueError:
            return None
    m = re.search(r"(\d{1,2})\s+(jan|feb|mar|apr|may|jun|jul|aug|sep|oct|nov|dec)[a-z]*\s+(\d{4})", s, re.IGNORECASE)
    if m:
        months = {mm: i for i, mm in enumerate(["jan","feb","mar","apr","may","jun","jul","aug","sep","oct","nov","dec"], 1)}
        d = int(m.group(1)); mo = months[m.group(2).lower()[:3]]; y = int(m.group(3))
        try:
            return date(y, mo, d).isoformat()
        except ValueError:
            return None
    return None


def valid_url(u) -> str | None:
    s = clean_text(u)
    if re.match(r"^https?://[^\s]+$", s):
        return s
    return None


def is_job_listing(title: str) -> bool:
    if not title:
        return False
    if NON_JOB_RE.search(title) and not re.search(r"\b(recruitment|vacancy|online\s*form|apply\s*online)\b", title, re.IGNORECASE):
        return False
    if NON_JOB_RE.search(title) and re.search(r"\b(result|admit|answer|syllabus|admission|scholarship)\b", title, re.IGNORECASE):
        return False
    return bool(JOB_HINT_RE.search(title))


def normalize_record(raw: dict, source_file: str) -> dict | None:
    if not isinstance(raw, dict):
        return None
    title = clean_title(raw.get("title", ""))
    raw_url = valid_url(raw.get("sourceUrl")) or valid_url(raw.get("officialApplyLink")) or ""
    if title.lower() in GENERIC_TITLES or len(title) < 4:
        title = title_from_slug(raw_url) or title
    if not title:
        return None
    if AGGREGATOR_RE.search(title) and not re.search(r"\b(recruitment|online\s+form|apply\s+online)\b", title, re.IGNORECASE):
        return None
    if len(title.split()) <= 3:
        slug_title = title_from_slug(raw_url)
        if slug_title and len(slug_title.split()) > len(title.split()):
            title = slug_title
    if not is_job_listing(title):
        return None
    last_date = parse_date(raw.get("lastDate"))
    if not last_date:
        return None
    if last_date < CUTOFF:
        return None
    if last_date > "2028-12-31":
        return None

    org = clean_org(raw.get("org", ""), title)
    source = clean_text(raw.get("source")) or clean_text(raw.get("_source_file")) or source_file
    source_url = valid_url(raw.get("sourceUrl"))
    if not source_url:
        source_url = valid_url(raw.get("officialApplyLink")) or valid_url(raw.get("officialNotificationPDF"))
    if not source_url:
        return None

    combined = f"{title} {org} {raw.get('summary','') or ''}"
    state = normalize_state(raw.get("state"), combined)
    category = clean_text(raw.get("category"))
    if category not in CATEGORIES or category == "Other":
        category = infer_category(combined + " " + raw.get("qualification", "") if isinstance(raw.get("qualification"), str) else combined)
    sector = clean_text(raw.get("sector"))
    # recompute sector when clearly inconsistent with org/category/state
    inferred_sector = infer_sector(combined, category, state, org)
    if sector not in SECTORS or (sector in ("Central Govt", "State Govt") and inferred_sector not in ("Central Govt", "State Govt")):
        sector = inferred_sector
    if category == "Railway" and re.search(r"\brrb\b", combined, re.IGNORECASE) and state == "All India":
        sector = "Central Govt"
    vacancies = parse_int(raw.get("vacancies"))
    if vacancies is None:
        m = re.search(r"(\d[\d,]*)\s*(?:\+)?\s*(?:posts?|vacanc(?:y|ies)|पद)", title, re.IGNORECASE)
        if m:
            vacancies = int(m.group(1).replace(",", ""))
    if vacancies is not None and 2024 <= vacancies <= 2030:
        if not re.search(rf"(?<!\d){vacancies}\s*(?:\+\s*)?(?:posts?|vacanc(?:y|ies)|पद)", title, re.IGNORECASE):
            vacancies = None
    if vacancies is not None and not (0 < vacancies <= 500000):
        vacancies = None
    age_min = parse_int(raw.get("ageMin"))
    age_max = parse_int(raw.get("ageMax"))
    def plausible_age(n): return n if n is not None and 14 <= n <= 70 else None
    age_min, age_max = plausible_age(age_min), plausible_age(age_max)
    if age_min is not None and age_max is not None and age_min > age_max:
        age_min = age_max = None

    qualification = clean_qualification(raw.get("qualification"))
    if not qualification:
        mq = TITLE_QUAL_RE.search(title)
        if mq:
            qualification = mq.group(1).strip()
    q_text = f"{qualification or ''} {title} {raw.get('qualificationLevels','')}"
    levels = infer_levels(q_text, raw.get("qualificationLevels"))
    # remove Other if real levels exist
    if len(levels) > 1 and "Other" in levels:
        levels.remove("Other")

    fee = clean_fee(raw.get("fee"))
    pay = clean_pay(raw.get("payLevel"))
    salary = clean_pay(raw.get("salary"))
    if pay and len(pay) > len(salary or ""):
        salary = salary or pay
    selection = clean_selection(raw.get("selectionStages"))

    post_date = parse_date(raw.get("postDate"))
    app_start = parse_date(raw.get("applicationStart"))
    exam_raw = raw.get("examDate")
    exam_date = parse_date(exam_raw)
    if not exam_date and exam_raw:
        s = clean_text(exam_raw)
        if 2 < len(s) <= 40 and not re.search(r"\|", s):
            exam_date = s

    apply_link = valid_url(raw.get("officialApplyLink"))
    pdf_link = valid_url(raw.get("officialNotificationPDF"))
    if apply_link and apply_link.lower().endswith(".pdf") and not pdf_link:
        pdf_link, apply_link = apply_link, None
    if not apply_link:
        apply_link = apply_link or None

    summary = clean_summary(raw.get("summary"), org, title, last_date, vacancies)

    record = {
        "id": "",  # filled after merge
        "title": title,
        "org": org,
        "category": category,
        "sector": sector,
        "state": state,
        "vacancies": vacancies,
        "qualification": qualification,
        "qualificationLevels": levels,
        "ageMin": age_min,
        "ageMax": age_max,
        "fee": fee,
        "payLevel": pay or salary,
        "salary": salary,
        "postDate": post_date,
        "applicationStart": app_start,
        "lastDate": last_date,
        "examDate": exam_date,
        "selectionStages": selection,
        "syllabus": clean_qualification(raw.get("syllabus")) or None,
        "officialNotificationPDF": pdf_link,
        "officialApplyLink": apply_link,
        "source": source,
        "sourceUrl": source_url,
        "lastVerified": TODAY.isoformat(),
        "summary": summary,
    }
    return record


def richness(job: dict) -> int:
    score = 0
    for k, v in job.items():
        if k in ("id", "source", "sourceUrl", "lastVerified", "summary", "sector", "state", "category"):
            continue
        if v not in (None, "", [], {}):
            score += 1
    if job.get("vacancies"): score += 2
    if job.get("qualification"): score += 2
    if job.get("ageMin") or job.get("ageMax"): score += 1
    if job.get("officialApplyLink"): score += 1
    if job.get("officialNotificationPDF"): score += 1
    score += SOURCE_PRIORITY.get(job.get("source", ""), 0) * 0.2
    return score


def sig_tokens(text: str) -> set[str]:
    t = unicodedata.normalize("NFKD", text.lower())
    t = re.sub(r"[^a-z0-9\s]", " ", t)
    toks = [w for w in t.split() if len(w) > 1 and w not in STOP_TOKENS and not w.isdigit()]
    return set(toks)


def jaccard(a: set[str], b: set[str]) -> float:
    if not a or not b:
        return 0.0
    return len(a & b) / len(a | b)


def overlap(a: set[str], b: set[str]) -> float:
    if not a or not b:
        return 0.0
    return len(a & b) / min(len(a), len(b))


def merge_records(base: dict, dup: dict) -> dict:
    # base is richer; fill only empty fields from dup, never overwrite good values
    for k, v in dup.items():
        if k in ("id",):
            continue
        bv = base.get(k)
        if k in ("qualificationLevels", "selectionStages"):
            merged = list(bv or [])
            for item in (v or []):
                if item not in merged:
                    merged.append(item)
            base[k] = merged
        elif bv in (None, "", [], {}):
            if v not in (None, "", [], {}):
                base[k] = v
        elif k == "category" and bv == "Other" and v not in (None, "", "Other"):
            base[k] = v
    # keep the best source priority
    if SOURCE_PRIORITY.get(dup.get("source", ""), 0) > SOURCE_PRIORITY.get(base.get("source", ""), 0):
        base["source"] = dup["source"]
        base["sourceUrl"] = dup.get("sourceUrl") or base.get("sourceUrl")
    return base


def slugify(text: str) -> str:
    t = unicodedata.normalize("NFKD", text).encode("ascii", "ignore").decode()
    t = re.sub(r"[^a-zA-Z0-9]+", "-", t).strip("-").lower()
    return t


def main():
    files = sorted(glob.glob(os.path.join(SCRAPED_DIR, "*.json")))
    if not files:
        print("No scraped files found in", SCRAPED_DIR)
        sys.exit(1)
    normalized = []
    dropped = 0
    per_source = {}
    for path in files:
        name = os.path.basename(path)
        try:
            data = json.load(open(path, encoding="utf-8-sig"))
        except Exception as exc:
            print(f"SKIP {name}: invalid JSON ({exc})")
            continue
        jobs = data.get("jobs") if isinstance(data, dict) else data
        if not isinstance(jobs, list):
            print(f"SKIP {name}: no jobs array")
            continue
        kept = 0
        for raw in jobs:
            rec = normalize_record(raw, name)
            if rec is None:
                dropped += 1
                continue
            rec["_source_file"] = name
            normalized.append(rec)
            kept += 1
        per_source[name] = {"raw": len(jobs), "kept": kept}
        print(f"{name}: raw={len(jobs)} kept={kept}")

    # dedupe
    normalized.sort(key=richness, reverse=True)
    merged = []
    for rec in normalized:
        rt = sig_tokens(rec["title"])
        ro = sig_tokens(rec["org"])
        found = None
        for existing in merged:
            same_date = existing["lastDate"] == rec["lastDate"]
            if existing["sourceUrl"] == rec["sourceUrl"]:
                found = existing
                break
            et = sig_tokens(existing["title"])
            ech = jaccard(rt, et)
            echov = overlap(rt, et)
            eo = sig_tokens(existing["org"])
            ojac = jaccard(ro, eo)
            ev = existing.get("vacancies")
            if ech >= 0.8 and ojac >= 0.45:
                found = existing
                break
            if not same_date:
                continue
            if ech >= 0.5:
                found = existing
                break
            if echov >= 0.62 and ojac >= 0.3:
                found = existing
                break
            if isinstance(ev, int) and isinstance(rec.get("vacancies"), int) and ev >= 1000 and ev == rec["vacancies"]:
                found = existing
                break
            if ech >= 0.3 and ojac >= 0.45:
                found = existing
                break
            if ro and ojac >= 0.8 and ech >= 0.2:
                found = existing
                break
        if found:
            merge_records(found, rec)
        else:
            merged.append(rec)

    for job in merged:
        job.pop("_source_file", None)
        base = f"{slugify(job['org'])[:40]}-{slugify(job['title'])[:60]}-{job['lastDate']}"
        h = hashlib.md5((job["org"] + "|" + job["title"] + "|" + job["lastDate"]).encode()).hexdigest()[:6]
        job["id"] = f"{base}-{h}".strip("-")
        # Drop nulls? no, keep consistent keys
    merged.sort(key=lambda j: (j["lastDate"], -(j["vacancies"] or 0), j["title"].lower()))
    out = {
        "generatedAt": datetime.now(timezone(timedelta(hours=5, minutes=30))).isoformat(timespec="seconds"),
        "cutoffDate": CUTOFF,
        "total": len(merged),
        "sources": per_source,
        "jobs": merged,
    }
    with open(OUT_PATH, "w", encoding="utf-8", newline="\n") as f:
        json.dump(out, f, ensure_ascii=False, indent=2)
        f.write("\n")
    print(f"\nWrote {len(merged)} active jobs to {OUT_PATH} (dropped {dropped} invalid/expired)")
    # quick quality summary
    both = sum(1 for j in merged if j["vacancies"] and j["qualification"] and j["ageMin"])
    print(f"with vacancies+qualification+ageMin: {both}/{len(merged)}")
    print("by category:", {c: sum(1 for j in merged if j["category"] == c) for c in CATEGORIES if any(j["category"] == c for j in merged)})
    print("by state (top):", sorted(((s, sum(1 for j in merged if j["state"] == s)) for s in set(j["state"] for j in merged)), key=lambda x: -x[1])[:10])


if __name__ == "__main__":
    main()
