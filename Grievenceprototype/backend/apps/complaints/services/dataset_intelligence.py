import json
import logging
import re
from dataclasses import dataclass
from functools import lru_cache
from pathlib import Path

from django.conf import settings


logger = logging.getLogger(__name__)


@dataclass(frozen=True)
class DatasetRecommendation:
    suggested_office: str
    predicted_resolution_hours: float | None
    historical_sample_count: int
    response_target_hours: float | None
    response_target_basis: str


INTENT_PROFILE_CATEGORIES = {
    "supply_outage": "outage",
    "power_quality": "power_quality",
    "metering_issue": "meter",
    "billing_dispute": "billing",
}


def _normalize_location(value: str) -> str:
    return re.sub(r"[^a-z0-9]+", "", value.casefold())


@lru_cache(maxsize=2)
def _load_profile(profile_path: str) -> dict | None:
    path = Path(profile_path)
    try:
        with path.open(encoding="utf-8") as profile_file:
            profile = json.load(profile_file)
    except FileNotFoundError:
        logger.warning(
            "Dataset intelligence profile is missing at %s; office/time suggestions are disabled.",
            path,
        )
        return None
    if profile.get("profile_version") != "statement-6-train-val-v1":
        raise ValueError(f"Unsupported dataset intelligence profile at {path}.")
    return profile


def _recommend_from_profile(
    profile: dict,
    category: str,
    subcategory: str,
    locality: str,
) -> DatasetRecommendation | None:
    issue_profile = profile.get("subcategories", {}).get(subcategory)
    if issue_profile is None:
        issue_profile = profile.get("categories", {}).get(category)
    if issue_profile is None:
        return None

    office = issue_profile.get("suggested_office", "")
    if office == "Section Office" and locality:
        area = profile.get("sections", {}).get(_normalize_location(locality))
        if area:
            office = f"Section Office - {area['section_name']}"

    response_rule = profile.get("response_targets", {}).get(
        subcategory
    ) or profile.get("response_targets", {}).get(category, {})
    response_target_hours = (
        None if response_rule.get("conditional") else response_rule.get("hours")
    )
    if response_target_hours is None:
        segment = ""
        if locality:
            area = profile.get("sections", {}).get(_normalize_location(locality), {})
            segment = area.get("segment_rural_urban", "")
        response_target_hours = response_rule.get("by_segment", {}).get(segment)

    return DatasetRecommendation(
        suggested_office=office,
        predicted_resolution_hours=issue_profile.get("median_resolution_hours"),
        historical_sample_count=issue_profile.get("resolved_count", 0),
        response_target_hours=response_target_hours,
        response_target_basis=response_rule.get("basis", ""),
    )


def get_dataset_recommendation(
    predicted_intent: str,
    locality: str,
    metadata: dict | None = None,
) -> DatasetRecommendation | None:
    category = INTENT_PROFILE_CATEGORIES.get(predicted_intent)
    if category is None:
        return None

    profile = _load_profile(str(settings.DATASET_INTELLIGENCE_PROFILE))
    if profile is None:
        return None

    subcategory = ""
    if predicted_intent == "supply_outage":
        scope = (metadata or {}).get("outage_scope")
        if scope == "area":
            subcategory = "No Power Supply-Area"
        elif scope == "individual":
            subcategory = "No Power Supply-Individual"
    return _recommend_from_profile(profile, category, subcategory, locality)
