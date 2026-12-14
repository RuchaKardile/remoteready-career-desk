#!/usr/bin/env python3
"""Refresh the RemoteReady public job-feed dataset."""
import json
import re
import urllib.request
from datetime import datetime, timezone, timedelta
from pathlib import Path
from html import unescape

ROOT = Path(__file__).resolve().parents[1]
OUT = ROOT / "jobs.json"
NOW = datetime.now(timezone.utc)
CUTOFF = NOW - timedelta(days=45)
ROLE_RE = re.compile(
    r"business analyst|business systems analyst|business intelligence analyst|"
    r"bi analyst|data analyst|operations analyst|product analyst|"
    r"strategy.{0,12}operations|revenue operations|reporting analyst|process analyst",
    re.I,
)
DEV_RE = re.compile(
    r"software engineer|frontend|back.?end|full.?stack|python developer|"
    r"machine learning engineer|devops engineer",
    re.I,
)
TARGET_COUNTRIES = (
    "united kingdom", "uk", "netherlands", "ireland",
    "united arab emirates", "uae", "australia", "new zealand",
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
    if re.search(r"business intelligence|bi analyst|data analyst|reporting analyst", title):
        return "bi"
    if re.search(r"operations analyst|product analyst|strategy", title):
        return "ops"
    return "other"

def location_track(location):
    loc = (location or "").lower()
    if any(x in loc for x in ("worldwide", "global remote", "anywhere in the world", "work from anywhere")):
        return "india", "Worldwide location wording; verify contract country list"
    if "india" in loc:
        return "india", "India named in candidate location"
    if any(x in loc for x in ("apac", "asia pacific", "asia")):
        return "verify", "Regional wording; India not explicitly confirmed"
    return "verify", "Remote listing, but India eligibility not established"

def score(title, description):
    text = (title + " " + description).lower()
    kind = role_type(title)
    points = 30
    if kind == "ba":
        points += 28
    elif kind == "bi":
        points += 20
    elif kind == "ops":
        points += 14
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
    if not published or published < CUTOFF or published > NOW + timedelta(days=1):
        return
    points, kind = score(title, description)
    if kind == "other":
        return
    job.update({
        "title": title,
        "description": description[:10000],
        "type": kind,
        "score": points,
        "date": published.date().isoformat(),
    })
    jobs.append(job)

# Remotive: remote listing feed. A "remote" label alone does not confirm India eligibility.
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
            "source": "Remotive",
            "description": item.get("description", ""),
            "tags": item.get("category", ""),
            "track": track,
            "eligibility": eligibility,
            "sponsor": False,
            "date": item.get("publication_date"),
        })
    source_status["Remotive"] = "ok"
except Exception as exc:
    source_status["Remotive"] = "error: " + str(exc)[:160]

# Remote OK: accept only India/worldwide wording as India-eligible.
try:
    data = fetch("https://remoteok.com/api")
    for item in data:
        if not isinstance(item, dict) or not item.get("id") or not item.get("position"):
            continue
        location = item.get("location") or "Remote location not specified"
        track, eligibility = location_track(location)
        salary_values = [str(v) for v in (item.get("salary_min"), item.get("salary_max")) if v]
        salary = (" - ".join(salary_values) + " " + (item.get("salary_currency") or "USD")) if salary_values else "Not disclosed"
        add({
            "id": "remoteok-" + str(item.get("id")),
            "company": item.get("company", ""),
            "title": item.get("position", ""),
            "location": location,
            "salary": salary,
            "url": item.get("url") or item.get("apply_url", ""),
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

# Arbeitnow's sponsorship flag is a lead only. Match only named destination countries.
try:
    data = fetch("https://www.arbeitnow.com/api/job-board-api?visa_sponsorship=true")
    for item in data.get("data", []):
        location = item.get("location") or ""
        loc = location.lower()
        if not any(country in loc for country in TARGET_COUNTRIES):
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
            "source": "Arbeitnow",
            "description": item.get("description", ""),
            "tags": ", ".join(item.get("tags", [])),
            "track": "visa",
            "eligibility": "Visa sponsorship flagged by source; confirm role and destination details",
            "sponsor": True,
            "date": published.isoformat(),
        })
    source_status["Arbeitnow"] = "ok"
except Exception as exc:
    source_status["Arbeitnow"] = "error: " + str(exc)[:160]

# Deduplicate by employer and title; keep the strongest matching record.
unique = {}
for job in jobs:
    key = (job.get("company", "").strip().lower(), job.get("title", "").strip().lower())
    if key not in unique or job["score"] > unique[key]["score"]:
        unique[key] = job
jobs = sorted(unique.values(), key=lambda item: (item["score"], item["date"]), reverse=True)
payload = {
    "updated_at": NOW.isoformat(),
    "lookback_days": 45,
    "jobs": jobs,
    "sources": source_status,
    "note": "Remote does not prove India eligibility. Verify employer terms. Listings older than 45 days are excluded.",
}
OUT.write_text(json.dumps(payload, ensure_ascii=False, indent=2), encoding="utf-8")
print(f"Wrote {len(jobs)} recent relevant jobs to {OUT}")
print(json.dumps(source_status, indent=2))
