import json
import re
from pathlib import Path

import pandas as pd
from django.conf import settings
from django.core.management.base import BaseCommand, CommandError


CATEGORY_SUBTYPES = {
    "outage": ["No Power Supply-Individual", "No Power Supply-Area"],
    "power_quality": ["Low Voltage", "Voltage Fluctuation", "High Voltage"],
    "billing": ["Bill Revision", "Arrears wrong"],
    "meter": ["Meter Faulty", "Meter Burnt", "Wrong Reading"],
    "safety": ["Fire/Accident/Hospital Electricity Issue"],
}
DATA_COLUMNS = [
    "complaint_status",
    "complaint_date",
    "complaint_time",
    "complaint_type",
    "complaint_sub_type",
    "completion_by_date",
    "completion_time",
    "circle_name",
    "division_name",
    "sub_division_name",
    "section_name",
    "segment_rural_urban",
    "office_that_resolved_it",
]
MAX_RESOLUTION_HOURS = 24 * 365
COMPLETED_STATUSES = {"Notification Closed", "Notification Process Complete"}


def _normalize_location(value: str) -> str:
    return re.sub(r"[^a-z0-9]+", "", value.casefold())


def _duration_hours(frame: pd.DataFrame) -> pd.Series:
    opened = pd.to_datetime(
        frame["complaint_date"].astype(str).str[:10]
        + " "
        + frame["complaint_time"].astype(str),
        errors="coerce",
    )
    completed = pd.to_datetime(
        frame["completion_by_date"].astype(str).str[:10]
        + " "
        + frame["completion_time"].astype(str),
        errors="coerce",
    )
    hours = (completed - opened).dt.total_seconds() / 3600
    return hours.where((hours >= 0) & (hours <= MAX_RESOLUTION_HOURS))


def _mode(values: pd.Series) -> str:
    counts = values.dropna().astype(str).value_counts()
    return str(counts.index[0]) if not counts.empty else ""


def _summarize(frame: pd.DataFrame) -> dict:
    offices = frame["office_that_resolved_it"].dropna().astype(str).value_counts()
    durations = frame["duration_hours"].dropna()
    return {
        "sample_count": int(len(frame)),
        "resolved_count": int(len(durations)),
        "suggested_office": str(offices.index[0]) if not offices.empty else "",
        "office_sample_count": int(offices.iloc[0]) if not offices.empty else 0,
        "median_resolution_hours": (
            round(float(durations.median()), 2) if not durations.empty else None
        ),
    }


def _build_sections(frame: pd.DataFrame) -> dict:
    section_rows = []
    for section_name, rows in frame.dropna(subset=["section_name"]).groupby(
        "section_name"
    ):
        section_rows.append(
            {
                "section_name": str(section_name).strip(),
                "circle_name": _mode(rows["circle_name"]),
                "division_name": _mode(rows["division_name"]),
                "sub_division_name": _mode(rows["sub_division_name"]),
                "segment_rural_urban": _mode(rows["segment_rural_urban"]).upper(),
                "support_count": int(len(rows)),
            }
        )

    grouped = {}
    ambiguous = set()
    for section in section_rows:
        key = _normalize_location(section["section_name"])
        if key in grouped and grouped[key]["section_name"] != section["section_name"]:
            ambiguous.add(key)
        else:
            grouped[key] = section
    for key in ambiguous:
        grouped.pop(key, None)
    return grouped


def _validation_metrics(train: pd.DataFrame, validation: pd.DataFrame) -> dict:
    train_medians = train.groupby("complaint_sub_type")["duration_hours"].median()
    validation = validation.copy()
    validation["historical_estimate"] = validation["complaint_sub_type"].map(
        train_medians
    )
    timed = validation.dropna(subset=["duration_hours", "historical_estimate"])
    office_by_subtype = train.groupby("complaint_sub_type")[
        "office_that_resolved_it"
    ].agg(_mode)
    validation["suggested_office"] = validation["complaint_sub_type"].map(
        office_by_subtype
    )
    routed = validation.dropna(subset=["suggested_office"])
    return {
        "timed_validation_rows": int(len(timed)),
        "median_estimate_mae_hours": (
            round(float((timed["duration_hours"] - timed["historical_estimate"]).abs().mean()), 2)
            if not timed.empty
            else None
        ),
        "median_estimate_median_absolute_error_hours": (
            round(
                float(
                    (timed["duration_hours"] - timed["historical_estimate"])
                    .abs()
                    .median()
                ),
                2,
            )
            if not timed.empty
            else None
        ),
        "routed_validation_rows": int(len(routed)),
        "historical_office_match_rate": (
            round(
                float(
                    (
                        routed["suggested_office"]
                        == routed["office_that_resolved_it"]
                    ).mean()
                ),
                4,
            )
            if not routed.empty
            else None
        ),
    }


def _response_targets(rules: pd.DataFrame) -> dict:
    targets = {}
    section = ""
    section_label = ""
    section_keys = {
        "normal fuse-off in": "individual_outage",
        "line break down": "area_outage",
        "major break": "major_outage",
        "distribution transformer failure": "transformer",
    }

    def parsed_hours(period: str):
        match = re.search(r"(\d+)\s*(hours?|hrs?|days?)", period, re.IGNORECASE)
        if not match or "working" in period.casefold():
            return None
        value = int(match.group(1))
        return value * 24 if match.group(2).casefold().startswith("day") else value

    for description, period in rules.itertuples(index=False, name=None):
        description = str(description).strip()
        if pd.isna(period):
            matching_rule = next(
                (
                    (needle, key)
                    for needle, key in section_keys.items()
                    if needle in description.casefold()
                ),
                None,
            )
            section = matching_rule[1] if matching_rule else ""
            section_label = description if matching_rule else ""
            continue
        period = str(period).strip()
        if "improve the voltage variation" in description.casefold():
            targets["power_quality"] = {
                "hours": parsed_hours(period),
                "conditional": True,
                "basis": f"{description} ({period}; conditional)",
            }
        elif "electricity bills" in description.casefold():
            targets["billing"] = {
                "hours": parsed_hours(period),
                "basis": f"{description} ({period})",
            }
        elif "burnt meters" in description.casefold():
            targets["Meter Burnt"] = {
                "hours": None,
                "basis": f"{description} ({period}; conditions and start date vary)",
            }
        elif section and ("town" in description.casefold() or "rural" in description.casefold()):
            segment = (
                "RURAL" if "rural" in description.casefold() else "URBAN"
            )
            rule = targets.setdefault(
                section, {"by_segment": {}, "basis": section_label}
            )
            rule["by_segment"][segment] = parsed_hours(period)

    voltage_rules = [
        (str(description).strip(), str(period).strip())
        for description, period in rules.itertuples(index=False, name=None)
        if not pd.isna(period)
        and any(
            marker in str(description).casefold()
            for marker in ("improve the voltage variation", "upto 11 kv", "upto 33 kv")
        )
    ]
    voltage_conditions = []
    for description, period in voltage_rules:
        description_lower = description.casefold()
        if "improve the voltage variation" in description_lower:
            voltage_conditions.append(f"{period} if no network expansion/enhancement")
        elif "upto 11 kv" in description_lower:
            voltage_conditions.append(f"{period} for cases up to 11 kV")
        elif "upto 33 kv" in description_lower:
            voltage_conditions.append(f"{period} for cases up to 33 kV")
    if voltage_conditions:
        targets["power_quality"] = {
            "hours": None,
            "conditional": True,
            "basis": "Conditional voltage rules: " + "; ".join(voltage_conditions),
        }

    meter_rules = [
        str(description).casefold()
        for description, period in rules.itertuples(index=False, name=None)
        if not pd.isna(period) and "burnt meters" in str(description).casefold()
    ]
    if meter_rules:
        meter_conditions = []
        if any("not attributable to consumer" in description for description in meter_rules):
            meter_conditions.append("30 working days after removal if not consumer-attributable")
        if any("all other cases" in description for description in meter_rules):
            meter_conditions.append("15 days after payment in other cases")
        targets["Meter Burnt"] = {
            "hours": None,
            "conditional": True,
            "basis": "Conditional meter-replacement rules: " + "; ".join(meter_conditions),
        }
    for rule in targets.values():
        by_segment = rule.get("by_segment", {})
        if by_segment:
            segment_targets = "; ".join(
                f"{segment.lower()} {hours}h"
                for segment, hours in by_segment.items()
            )
            rule["basis"] = f"{rule.get('basis', 'Response rule')}: {segment_targets}"
    return targets


class Command(BaseCommand):
    help = "Build a private office and historical-resolution profile from Statement 6."

    def add_arguments(self, parser):
        parser.add_argument(
            "--data-dir",
            default=str(settings.BASE_DIR.parent / "statement_6" / "statement_6"),
            help="Extracted Statement 6 directory containing train/, val/, and reference/.",
        )
        parser.add_argument(
            "--output",
            default=str(
                settings.BASE_DIR
                / "apps"
                / "complaints"
                / "data"
                / "statement_6_profile.json"
            ),
            help="Path for the private aggregate profile consumed by the app.",
        )

    def handle(self, *args, **options):
        data_dir = Path(options["data_dir"])
        train_path = data_dir / "train" / "complaints.parquet"
        validation_path = data_dir / "val" / "complaints.parquet"
        rules_path = data_dir / "reference" / "response_time_rules.parquet"
        for path in (train_path, validation_path, rules_path):
            if not path.is_file():
                raise CommandError(f"Required dataset file not found: {path}")

        train = pd.read_parquet(train_path, columns=DATA_COLUMNS)
        validation = pd.read_parquet(validation_path, columns=DATA_COLUMNS)
        train = train[train["complaint_status"].isin(COMPLETED_STATUSES)].copy()
        validation = validation[
            validation["complaint_status"].isin(COMPLETED_STATUSES)
        ].copy()
        train["duration_hours"] = _duration_hours(train)
        validation["duration_hours"] = _duration_hours(validation)
        profile_rows = pd.concat([train, validation], ignore_index=True)

        subtype_profiles = {
            str(subtype): _summarize(rows)
            for subtype, rows in profile_rows.groupby("complaint_sub_type")
        }
        category_profiles = {}
        for category, subtypes in CATEGORY_SUBTYPES.items():
            rows = profile_rows[profile_rows["complaint_sub_type"].isin(subtypes)]
            category_profiles[category] = _summarize(rows)

        rules = pd.read_parquet(rules_path)
        metrics = _validation_metrics(train, validation)
        response_targets = _response_targets(rules)
        response_targets["No Power Supply-Individual"] = response_targets.get(
            "individual_outage", {}
        )
        area_outage = response_targets.get("area_outage", {})
        major_outage = response_targets.get("major_outage", {})
        major_targets = major_outage.get("by_segment", {})
        major_summary = "; ".join(
            f"{segment.lower()} {hours}h"
            for segment, hours in major_targets.items()
        )
        response_targets["No Power Supply-Area"] = {
            **area_outage,
            "basis": (
                f"{area_outage.get('basis', 'Line-breakdown rule')}; "
                f"major-breakdown target ({major_summary}) not selected "
                "without confirmed cause/scale"
            ),
        }
        response_targets["Transformer Fault"] = response_targets.get(
            "transformer", {}
        )
        response_targets["Power Line Fault"] = response_targets.get(
            "area_outage", {}
        )

        profile = {
            "profile_version": "statement-6-train-val-v1",
            "training_rows": int(len(profile_rows)),
            "source_splits": ["train", "val"],
            "subcategories": subtype_profiles,
            "categories": category_profiles,
            "sections": _build_sections(profile_rows),
            "response_targets": response_targets,
            "validation_metrics": metrics,
        }

        output_path = Path(options["output"])
        output_path.parent.mkdir(parents=True, exist_ok=True)
        output_path.write_text(
            json.dumps(profile, ensure_ascii=False, separators=(",", ":")),
            encoding="utf-8",
        )
        self.stdout.write(self.style.SUCCESS(f"Private profile written to {output_path}"))
        self.stdout.write(
            f"Profile rows: {len(profile_rows):,} (train {len(train):,} + "
            f"validation {len(validation):,})"
        )
        self.stdout.write(
            f"Validation historical-time MAE: {metrics['median_estimate_mae_hours']} hours"
        )
        self.stdout.write(
            f"Validation historical-time median absolute error: "
            f"{metrics['median_estimate_median_absolute_error_hours']} hours"
        )
        self.stdout.write(
            f"Validation office match rate: {metrics['historical_office_match_rate']}"
        )
