"""CareerOneStop data adapter. Missing upstream data is not invented."""
from functools import lru_cache
import logging
import os
import time
from urllib.parse import quote, urlparse

import requests
from dotenv import load_dotenv

load_dotenv()
LOGGER = logging.getLogger(__name__)
BASE = "https://api.careeronestop.org/v1/occupation"
REFERENCE_LOCATION = "95747"  # Configured California reference location from original app.

def _get(url, params=None):
    token = os.getenv("CAREER_API_TOKEN")
    if not token or not os.getenv("CAREER_USER_ID"):
        return None
    try:
        response = requests.get(url, headers={"Authorization":"Bearer "+token, "Accept":"application/json"},
            params=params, timeout=(2,3))
        response.raise_for_status()
        return response.json()
    except (requests.RequestException, ValueError):
        LOGGER.warning("CareerOneStop request unavailable")
        return None

def _safe_url(value):
    if isinstance(value,str) and urlparse(value).scheme == "https" and urlparse(value).netloc:
        return value
    return None

def _as_list(value):
    return value if isinstance(value,list) else []

def _median(record):
    value = record.get("Median")
    if value is None or str(value).strip().lower() in {"", "n/a", "data not available", "none"}:
        return None
    text = str(value).strip()
    return text if text.startswith("$") else "$"+text

@lru_cache(maxsize=128)
def _career_data(career_name, hour):
    user_id = os.getenv("CAREER_USER_ID")
    if not user_id or not os.getenv("CAREER_API_TOKEN"):
        return None
    user_id = quote(user_id,safe="")
    result = _get(f"{BASE}/{user_id}/{quote(career_name,safe='')}/N/0/10")
    if not isinstance(result,dict):
        return None
    matches = _as_list(result.get("OccupationList"))
    if not matches:
        return None
    match = next((item for item in matches if str(item.get("OnetTitle","")).casefold()==career_name.casefold()),matches[0])
    code = match.get("OnetCode")
    if not code:
        return None
    detail = _get(f"{BASE}/{user_id}/{quote(str(code),safe='')}/{REFERENCE_LOCATION}",
        params={"training":True,"dwas":True,"wages":True,"projectedEmployment":True,
                "relatedOnetTitles":True,"trainingPrograms":True,"enableMetaData":True,"videos":True})
    if not isinstance(detail,dict) or not _as_list(detail.get("OccupationDetail")):
        return None
    item = detail["OccupationDetail"][0]
    if not isinstance(item,dict):
        return None
    wages = _as_list((item.get("Wages") or {}).get("StateWagesList"))
    wage_parts = []
    for w in wages[:2]:
        if not isinstance(w,dict):
            continue
        median = _median(w)
        if median:
            period = str(w.get("RateType") or w.get("WageType") or ("Annual" if not wage_parts else "Hourly"))
            wage_parts.append(f"{period}: {median}")
    projections = []
    for p in _as_list((item.get("Projections") or {}).get("Projections"))[:2]:
        if not isinstance(p,dict):
            continue
        value, location = p.get("PerCentChange"),p.get("StateName")
        if value is not None and location:
            projections.append(f"{location}: {value}% projected employment change")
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
        "title":item.get("OnetTitle") or match.get("OnetTitle"),
        "description":item.get("OnetDescription") or match.get("OccupationDescription"),
        "salary_range":"; ".join(wage_parts) or None,
        "education_required":(item.get("EducationTraining") or {}).get("EducationTitle"),
        "daily_tasks":[p.get("DwaTitle") for p in _as_list(item.get("Dwas"))[:10] if isinstance(p,dict) and p.get("DwaTitle")],
        "growth_projections":"; ".join(projections) or None,
        "training_programs":training,
        "video_url":video,
    }

def get_career_data(career_name):
    try:
        # Hour-bucketed cache avoids stale data and repeated external requests in warm functions.
        return _career_data(career_name,int(time.time()//3600))
    except (AttributeError, KeyError, TypeError, ValueError):
        LOGGER.warning("CareerOneStop response could not be parsed")
        return None
