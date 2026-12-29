"""CareerOneStop data adapter. Missing upstream data is not invented."""
from decimal import Decimal, InvalidOperation
import re
import logging
import os
import time
from urllib.parse import quote, urlparse

import requests
from dotenv import load_dotenv

load_dotenv()
LOGGER = logging.getLogger(__name__)
BASE = "https://api.careeronestop.org/v1/occupation"
_CACHE = {}
REFERENCE_LOCATION = "95747"  # Configured California reference location from original app.

def _get(url, params=None):
    token = os.getenv("CAREER_API_TOKEN", "").strip()
    if not token or not os.getenv("CAREER_USER_ID", "").strip():
        return None
    try:
        response = requests.get(url, headers={"Authorization":"Bearer "+token, "Accept":"application/json"},
            params=params, timeout=(2,3))
        response.raise_for_status()
        return response.json()
    except requests.HTTPError as exc:
        status = exc.response.status_code if exc.response is not None else "unknown"
        LOGGER.warning("CareerOneStop returned HTTP %s", status)
    except requests.RequestException as exc:
        LOGGER.warning("CareerOneStop connection failed: %s", type(exc).__name__)
    except ValueError:
        LOGGER.warning("CareerOneStop returned invalid JSON")
    return None

def _safe_url(value):
    if isinstance(value,str) and urlparse(value).scheme == "https" and urlparse(value).netloc:
        return value
    return None

def _as_list(value):
    return value if isinstance(value,list) else []

def _median(record, period):
    raw = str(record.get("Median", "")).strip().replace("$", "").replace(",", "")
    if not re.fullmatch(r"[0-9]+(?:\.[0-9]+)?", raw):
        return None
    try:
        value = Decimal(raw)
        if value <= 0:
            return None
        return f"${value:,.0f}" if period == "Annual" else f"${value:,.2f}"
    except InvalidOperation:
        return None

def _wage_parts(records):
    parts = {}
    for record in _as_list(records):
        if not isinstance(record, dict):
            continue
        rate = str(record.get("RateType") or record.get("WageType") or "").lower()
        period = "Annual" if rate in {"annual","yearly","a"} else "Hourly" if rate in {"hourly","hour","h"} else None
        if period and (median := _median(record, period)):
            parts[period] = median
    return "; ".join(f"{period}: {parts[period]}" for period in ("Annual","Hourly") if period in parts)

def _career_data(code):
    user_id = os.getenv("CAREER_USER_ID", "").strip()
    if not user_id or not os.getenv("CAREER_API_TOKEN", "").strip():
        LOGGER.warning("CareerOneStop credentials are not configured")
        return None
    user_id = quote(user_id,safe="")
    detail = _get(f"{BASE}/{user_id}/{quote(str(code),safe='')}/{REFERENCE_LOCATION}",
        params={"training":"true","dwas":"true","wages":"true","projectedEmployment":"true",
                "relatedOnetTitles":"true","trainingPrograms":"true","enableMetaData":"true","videos":"true"})
    if not isinstance(detail,dict) or not _as_list(detail.get("OccupationDetail")):
        return None
    # Require an exact ID in the response; never display an unrelated search match.
    item = next((record for record in detail["OccupationDetail"]
                 if isinstance(record,dict) and str(record.get("OnetCode","")) == code), None)
    if not item:
        LOGGER.warning("CareerOneStop occupation code %s not returned", code)
        return None
    wages = item.get("Wages") or {}
    wage_parts = _wage_parts(wages.get("StateWagesList"))
    region = "California"
    if not wage_parts:
        wage_parts = _wage_parts(wages.get("NationalWagesList"))
        region = "United States"
    projection_data = item.get("Projections") or {}
    projections = []
    for p in _as_list(projection_data.get("Projections")):
        if not isinstance(p,dict):
            continue
        value, location = str(p.get("PerCentChange", "")).rstrip("%"), p.get("StateName")
        if location and re.fullmatch(r"-?\d+(?:\.\d+)?", value):
            start = p.get("EstimatedYear") or projection_data.get("EstimatedYear")
            end = p.get("ProjectedYear") or projection_data.get("ProjectedYear")
            period = f" ({start}–{end})" if start and end else ""
            projections.append(f"{location}: {value}% projected employment change{period}")
    training = []
    for program in _as_list(item.get("TrainingPrograms"))[:10]:
        if isinstance(program,str):
            training.append(program)
        elif isinstance(program,dict):
            name = program.get("ProgramName") or program.get("Title") or program.get("CipTitle")
            if name:
                training.append(name)
    video = _safe_url(item.get("COSVideoURL"))
    if not video:
        for part in _as_list(item.get("Multimedia")):
            if isinstance(part,dict):
                video = _safe_url(part.get("URL"))
                if video:
                    break
    return {
        "title":item.get("OnetTitle"),
        "description":item.get("OnetDescription"),
        "salary_range":wage_parts or None,
        "wage_region":region,
        "wage_year":wages.get("WageYear"),
        "wage_basis":(wages.get("SocWageInfo") or {}).get("SocTitle") or item.get("OnetTitle"),
        "projection_basis":projection_data.get("OccupationTitle") or item.get("OnetTitle"),
        "education_required":(item.get("EducationTraining") or {}).get("EducationTitle"),
        "daily_tasks":[p.get("DwaTitle") for p in _as_list(item.get("Dwas"))[:10] if isinstance(p,dict) and p.get("DwaTitle")],
        "growth_projections":"; ".join(projections) or None,
        "training_programs":training,
        "video_url":video,
    }

def get_career_data(code):
    """Cache successful responses only. A transient API failure must not blank an
    occupation for an hour; retain a previous success during brief outages."""
    cached = _CACHE.get(code)
    now = time.monotonic()
    if cached and now - cached[0] < 3600:
        return cached[1]
    try:
        data = _career_data(code)
        if data:
            _CACHE[code] = (now, data)
            return data
    except (AttributeError, KeyError, TypeError, ValueError):
        LOGGER.warning("CareerOneStop response could not be parsed for %s", code)
    if cached:
        return {**cached[1], "cached": True}
    return None
