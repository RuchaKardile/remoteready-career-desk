#!/usr/bin/env python3
"""Refresh RemoteReady's curated public remote and relocation job feed."""
import json
import re
import time
import urllib.request
from datetime import datetime, timezone, timedelta
from pathlib import Path
from urllib.parse import urlencode
from html import unescape

ROOT = Path(__file__).resolve().parents[1]
OUT = ROOT / "jobs.json"
NOW = datetime.now(timezone.utc)
CUTOFF = NOW - timedelta(days=45)

ROLE_RE = re.compile(
    r"business analyst|business systems analyst|business intelligence analyst|"
    r"bi analyst|data analyst|operations analyst|business operations analyst|"
    r"product analyst|strategy.{0,12}operations|revenue operations|"
    r"reporting analyst|process analyst|procurement analyst|supply chain analyst|"
    r"retail analyst|merchandising analyst|category analyst|commercial analyst|"
    r"customer insights analyst|business performance analyst",
    re.I,
)
DEV_RE = re.compile(
    r"software engineer|frontend|back.?end|full.?stack|python developer|"
    r"machine learning engineer|devops engineer|site reliability engineer",
    re.I,
)
TARGET_COUNTRIES = (
    "united kingdom", "uk", "netherlands", "ireland",
    "united arab emirates", "uae", "australia", "new zealand",
    "denmark", "united states", "usa",
)
SPONSOR_YES = re.compile(
    r"visa sponsorship|sponsorship available|sponsor(?:s|ed|ing)? work visa|"
    r"work permit sponsorship|immigration sponsorship|relocation assistance|"
    r"relocation package|we can sponsor|will sponsor",
    re.I,
)
SPONSOR_NO = re.compile(
    r"no visa sponsorship|cannot sponsor|can't sponsor|not able to sponsor|"
    r"unable to sponsor|without sponsorship|must already have (?:the )?right to work",
    re.I,
)

def fetch(url):
    req = urllib.request.Request(
        url,
        headers={"User-Agent": "RemoteReadyPersonalJobSearch/1.0", "Accept": "application/json"},
    )
    with urllib.request.urlopen(req, timeout=35) as response:
        return json.loads(response.read().decode("utf-8"))

def plain(value):
    value = re.sub(r"<[^>]+>", " ", value or "")
    return re.sub(r"\s+", " ", unescape(value)).strip()

def parse_date(value):
    if not value:
        return None
    try:
        if isinstance(value, (int, float)):
            return datetime.fromtimestamp(value, timezone.utc)
        return datetime.fromisoformat(str(value).replace("Z", "+00:00")).astimezone(timezone.utc)
    except (ValueError, TypeError, OverflowError):
        return None

def role_type(title):
    title = (title or "").lower()
    if re.search(r"business analyst|business systems|requirements analyst|process analyst", title):
        return "ba"
    if re.search(r"business intelligence|\bbi analyst\b|data analyst|reporting analyst|insights analyst", title):
        return "bi"
    if re.search(r"operations analyst|product analyst|strategy|procurement analyst|supply chain analyst|retail analyst|merchandising analyst|category analyst|commercial analyst", title):
        return "ops"
    return "other"

def sponsorship_signal(text):
    if SPONSOR_NO.search(text or ""):
        return False
    return bool(SPONSOR_YES.search(text or ""))

def location_track(location):
    loc = (location or "").lower().strip()
    if not loc or loc in ("remote", "remote (global)", "location not specified"):
        return "verify", "Remote listing, but candidate-country eligibility is not stated"
    if any(x in loc for x in ("worldwide", "global remote", "anywhere in the world", "work from anywhere", "anywhere")):
        return "india", "Worldwide wording from source; confirm employer contract country list"
    if "india" in loc:
        return "india", "India named in candidate location"
    if re.search(r"\b(us|usa|united states) only\b", loc):
        return "not_india", "Explicitly restricted to the United States; not remote-from-India eligible"
    target_pattern = re.compile(
        r"\b(?:united kingdom|uk|netherlands|ireland|united arab emirates|uae|"
        r"australia|new zealand|denmark|united states|usa)\b",
        re.I,
    )
    if target_pattern.search(loc):
        return "relocation", "Target-country location; not India-remote eligible unless the employer confirms it. Visa sponsorship/relocation support is not yet verified"
    if any(x in loc for x in ("apac", "asia pacific", "asia")):
        return "verify", "Regional wording; India not explicitly confirmed"
    return "not_india", "Location is restricted outside India; sponsorship or relocation is not confirmed"

def score(title, description):
    text = (title + " " + description).lower()
    kind = role_type(title)
    points = 30
    if kind == "ba":
        points += 28
    elif kind == "bi":
        points += 20
    elif kind == "ops":
        points += 16
    if any(x in text for x in ("requirements", "stakeholder", "user stories", "uat", "process analysis")):
        points += 12
    if any(x in text for x in ("sql", "power bi", "tableau", "excel", "kpi", "reporting")):
        points += 10
    if DEV_RE.search(title):
        points -= 35
    if re.search(r"principal|director|head of|8\+ years|10\+ years|15 years", text):
        points -= 20
    elif re.search(r"\bsenior\b|\blead\b", title, re.I):
        points -= 8
    return max(0, min(98, points)), kind

jobs = []
source_status = {}

def add(job):
    title = plain(job.get("title", ""))
    description = plain(job.get("description", ""))
    if not title or not ROLE_RE.search(title) or DEV_RE.search(title):
        return
    published = parse_date(job.get("date"))
    valid_until = parse_date(job.get("valid_until"))
    still_listed = bool(valid_until and valid_until >= NOW)
    if not published or published > NOW + timedelta(days=1):
        return
    if published < CUTOFF and not still_listed:
        return
    points, kind = score(title, description)
    if kind == "other":
        return

    sponsor = bool(job.get("sponsor")) or sponsorship_signal(description)
    track = job.get("track") or "verify"
    eligibility = job.get("eligibility") or ""
    if sponsor and track not in ("india",):
        track = "visa"
        eligibility = (eligibility + "; " if eligibility else "") + "Listing text contains a sponsorship/relocation signal; verify role-specific eligibility and visa terms"
    job.update({
        "title": title,
        "description": description[:10000],
        "type": kind,
        "score": points,
        "date": published.date().isoformat(),
        "sponsor": sponsor,
        "track": track,
        "eligibility": eligibility,
    })
    jobs.append(job)

# Himalayas: country=IN returns roles available in India plus worldwide roles.
# Check both country restrictions and IST timezone (+5.5 UTC hours).
try:
    queries = (
        "business analyst",
        "IT business analyst",
        "business systems analyst",
        "business analyst customer platform",
        "business intelligence analyst",
        "data analyst",
        "operations analyst",
    )
    seen_himalayas = set()
    for query in queries:
        params = urlencode({"q": query, "country": "IN", "sort": "recent", "page": 1})
        data = fetch("https://himalayas.app/jobs/api/search?" + params)
        for item in data.get("jobs", []):
            guid = str(item.get("guid") or "")
            if not guid or guid in seen_himalayas:
                continue
            seen_himalayas.add(guid)
            restrictions = item.get("locationRestrictions")
            timezones = item.get("timezoneRestrictions") or []
            tz_values = []
            for value in timezones:
                try:
                    tz_values.append(float(value))
                except (ValueError, TypeError):
                    pass
            if restrictions is None:
                location = "Candidate-country restrictions not provided"
                track = "verify"
                eligibility = "Source did not provide candidate-country restrictions; verify India eligibility"
            elif len(restrictions) == 0:
                location = "Worldwide (no country restriction listed)"
                track = "india"
                eligibility = "No candidate-country restriction listed by Himalayas"
            elif any("india" in str(country).lower() for country in restrictions):
                location = ", ".join(str(x) for x in restrictions)
                track = "india"
                eligibility = "India is included in the listed candidate countries"
            else:
                location = ", ".join(str(x) for x in restrictions)
                target_pattern = re.compile(
                    r"\b(?:united kingdom|uk|netherlands|ireland|united arab emirates|uae|"
                    r"australia|new zealand|denmark|united states|usa)\b",
                    re.I,
                )
                track = "relocation" if target_pattern.search(location) else "not_india"
                eligibility = "Candidate-country restrictions do not include India; consider only as a relocation lead if role-specific sponsorship or work authorisation is confirmed"
            if tz_values and 5.5 not in tz_values:
                track = "not_india"
                eligibility += "; timezone restrictions exclude India Standard Time (UTC+5:30)"
            expiry = parse_date(item.get("expiryDate"))
            if expiry and expiry < NOW:
                continue
            min_salary, max_salary = item.get("minSalary"), item.get("maxSalary")
            currency = item.get("currency") or ""
            period = item.get("salaryPeriod") or "annual"
            salary = f"{min_salary if min_salary is not None else '—'}–{max_salary if max_salary is not None else '—'} {currency} / {period}" if min_salary is not None or max_salary is not None else "Not disclosed"
            add({
                "id": "himalayas-" + guid,
                "company": item.get("companyName", ""),
                "title": item.get("title", ""),
                "location": location,
                "salary": salary,
                "url": item.get("applicationLink", ""),
                "source_url": "https://himalayas.app/jobs",
                "source": "Himalayas",
                "description": item.get("description") or item.get("excerpt", ""),
                "tags": ", ".join(item.get("categories") or item.get("parentCategories") or []),
                "track": track,
                "eligibility": eligibility,
                "sponsor": False,
                "date": item.get("pubDate"),
                "valid_until": item.get("expiryDate"),
            })
    source_status["Himalayas"] = "ok"
except Exception as exc:
    source_status["Himalayas"] = "error: " + str(exc)[:160]

# Jobicy: public API lists jobs from the last 7 days; attribution and listing URLs are retained.
try:
    data = fetch("https://jobicy.com/api/jobs?count=100&tag=analyst")
    for item in data.get("jobs", []):
        location = item.get("jobGeo") or "Location not specified"
        track, eligibility = location_track(location)
        if str(location).strip().lower() in ("anywhere", "anywhere in the world"):
            track = "india"
            eligibility = "Jobicy lists this role as Anywhere; confirm employer contract country list"
        salary_values = [str(v) for v in (item.get("salaryMin"), item.get("salaryMax")) if v is not None]
        salary = ("–".join(salary_values) + " " + (item.get("salaryCurrency") or "") + " / " + (item.get("salaryPeriod") or "period not stated")) if salary_values else "Not disclosed"
        add({
            "id": "jobicy-" + str(item.get("id")),
            "external_id": str(item.get("id")),
            "company": item.get("companyName", ""),
            "title": item.get("jobTitle", ""),
            "location": location,
            "salary": salary,
            "url": item.get("url", ""),
            "source_url": item.get("url", ""),
            "source": "Jobicy",
            "description": item.get("jobDescription") or item.get("jobExcerpt", ""),
            "tags": ", ".join(item.get("jobIndustry") or []),
            "track": track,
            "eligibility": eligibility,
            "sponsor": False,
            "date": item.get("pubDate"),
        })

    # Batch-check status. The public endpoint allows one request per second per IP.
    jobicy_ids = [j["external_id"] for j in jobs if j.get("source") == "Jobicy" and j.get("external_id")]
    if jobicy_ids:
        time.sleep(1.1)
        status_data = fetch("https://jobicy.com/api/jobs/status?ids=" + ",".join(jobicy_ids[:100]))
        statuses = {str(x.get("id")): x.get("status") for x in status_data.get("jobs", [])}
        jobs[:] = [j for j in jobs if j.get("source") != "Jobicy" or statuses.get(j.get("external_id")) == "active"]
        source_status["Jobicy"] = "ok; listing status checked"
    else:
        source_status["Jobicy"] = "ok; no matching roles in latest 7-day feed"
except Exception as exc:
    source_status["Jobicy"] = "error: " + str(exc)[:160]

# Remotive: public feed is delayed by 24 hours; link to and credit the Remotive listing.
try:
    data = fetch("https://remotive.com/api/remote-jobs?limit=500")
    for item in data.get("jobs", []):
        location = item.get("candidate_required_location") or "Location not specified"
        track, eligibility = location_track(location)
        add({
            "id": "remotive-" + str(item.get("id")),
            "company": item.get("company_name", ""),
            "title": item.get("title", ""),
            "location": location,
            "salary": item.get("salary") or "Not disclosed",
            "url": item.get("url", ""),
            "source_url": item.get("url", ""),
            "source": "Remotive",
            "description": item.get("description", ""),
            "tags": item.get("category", ""),
            "track": track,
            "eligibility": eligibility,
            "sponsor": False,
            "date": item.get("publication_date"),
        })
    source_status["Remotive"] = "ok; public feed may be delayed by 24 hours"
except Exception as exc:
    source_status["Remotive"] = "error: " + str(exc)[:160]

# Remote OK: public JSON feed; keep its original source URL on each card.
try:
    data = fetch("https://remoteok.com/api")
    for item in data:
        if not isinstance(item, dict) or not item.get("id") or not item.get("position"):
            continue
        location = item.get("location") or "Remote location not specified"
        track, eligibility = location_track(location)
        salary_values = [str(v) for v in (item.get("salary_min"), item.get("salary_max")) if v]
        salary = (" - ".join(salary_values) + " " + (item.get("salary_currency") or "USD")) if salary_values else "Not disclosed"
        job_url = item.get("url") or item.get("apply_url", "")
        add({
            "id": "remoteok-" + str(item.get("id")),
            "company": item.get("company", ""),
            "title": item.get("position", ""),
            "location": location,
            "salary": salary,
            "url": job_url,
            "source_url": job_url,
            "source": "Remote OK",
            "description": item.get("description", ""),
            "tags": ", ".join(item.get("tags", [])),
            "track": track,
            "eligibility": eligibility,
            "sponsor": False,
            "date": item.get("date"),
        })
    source_status["Remote OK"] = "ok"
except Exception as exc:
    source_status["Remote OK"] = "error: " + str(exc)[:160]

# Arbeitnow sponsorship filter is a useful lead, not a guarantee of sponsorship.
try:
    data = fetch("https://www.arbeitnow.com/api/job-board-api?visa_sponsorship=true")
    for item in data.get("data", []):
        location = item.get("location") or ""
        if not any(country in location.lower() for country in TARGET_COUNTRIES):
            continue
        published = parse_date(item.get("created_at"))
        if not published or published < CUTOFF:
            continue
        add({
            "id": "arbeitnow-" + str(item.get("slug")),
            "company": item.get("company_name", ""),
            "title": item.get("title", ""),
            "location": location,
            "salary": "Not disclosed",
            "url": item.get("url", ""),
            "source_url": item.get("url", ""),
            "source": "Arbeitnow",
            "description": item.get("description", ""),
            "tags": ", ".join(item.get("tags", [])),
            "track": "visa",
            "eligibility": "Visa sponsorship flagged by source; confirm role and destination details with the employer",
            "sponsor": True,
            "date": published.isoformat(),
        })
    source_status["Arbeitnow"] = "ok"
except Exception as exc:
    source_status["Arbeitnow"] = "error: " + str(exc)[:160]

# Curated employer listing: Asymmetri Business Analyst.
# The employer page describes this as remote / work-from-anywhere, but does not
# explicitly name India as an eligible hiring country. Keep it in verification.
add({
    "id": "asymmetri-business-analyst-2026",
    "company": "Asymmetri",
    "title": "Business Analyst",
    "location": "Remote (country eligibility to confirm)",
    "salary": "INR 15–18 lakh per year",
    "url": "https://www.asymmetri.ai/careers/positions/business-analyst",
    "source_url": "https://www.asymmetri.ai/careers/positions/business-analyst",
    "source": "Asymmetri Careers",
    "description": (
        "Official careers page lists a full-time remote Business Analyst role for 2–3 years of experience. "
        "Work includes client discovery, process mapping, pain-point analysis, requirements, user stories, "
        "acceptance criteria, data analysis and post-launch outcomes. Requirements include SQL and spreadsheets, "
        "with Power BI or Looker, Jira, Notion and Figma in the toolkit. The employer describes a remote team "
        "across time zones and says team members can work from anywhere. India-specific employment/contract "
        "eligibility is not explicitly stated; confirm this with hey@asymmetri.ai before applying."
    ),
    "tags": "SQL, Excel, Requirements Gathering, User Stories, Stakeholder Management, Power BI, Jira",
    "track": "verify",
    "eligibility": "Employer describes the role as remote/work-from-anywhere, but does not explicitly confirm India hiring. Ask hey@asymmetri.ai to confirm India eligibility before investing in an application.",
    "sponsor": False,
    "date": "2026-11-09T00:00:00Z",
})

# Deduplicate by employer and title; prefer the record with strongest eligibility evidence.
unique = {}
priority = {"india": 5, "visa": 4, "relocation": 3, "verify": 2, "not_india": 1}
for job in jobs:
    key = (job.get("company", "").strip().lower(), job.get("title", "").strip().lower())
    old = unique.get(key)
    if old is None or (priority.get(job.get("track"), 0), job["score"]) > (priority.get(old.get("track"), 0), old["score"]):
        unique[key] = job
jobs = sorted(unique.values(), key=lambda item: (
    priority.get(item.get("track"), 0), item.get("score", 0), item.get("date", "")
), reverse=True)

payload = {
    "updated_at": NOW.isoformat(),
    "lookback_days": 45,
    "jobs": jobs,
    "sources": source_status,
    "note": "Remote does not prove India eligibility. India/worldwide wording and timezone eligibility are checked where the source provides fields. Target-country listings are potential relocation leads, not proof of sponsorship. Sponsorship flags are leads, not guarantees. Live listing status and employer terms must be verified before applying.",
}
OUT.write_text(json.dumps(payload, ensure_ascii=False, indent=2), encoding="utf-8")
print(f"Wrote {len(jobs)} recent relevant jobs to {OUT}")
print(json.dumps(source_status, indent=2))
