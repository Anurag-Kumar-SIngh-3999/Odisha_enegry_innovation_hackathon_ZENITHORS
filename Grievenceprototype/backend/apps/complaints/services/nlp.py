"""Short-text complaint intent classification."""

import csv
import re
from dataclasses import dataclass
from functools import lru_cache
from pathlib import Path
from typing import Protocol

from django.conf import settings
from django.utils.module_loading import import_string
from sklearn.linear_model import LogisticRegression
from sklearn.feature_extraction.text import TfidfVectorizer
from sklearn.pipeline import FeatureUnion, Pipeline


INTENTS = {
    "supply_outage",
    "equipment_failure",
    "power_quality",
    "metering_issue",
    "billing_dispute",
    "new_connection",
    "theft_assessment",
    "safety_hazard",
}
MINIMUM_CONFIDENCE = 0.60
MODEL_VERSION = "tfidf-logistic-nlp-samples-v1"
TRAINING_DATA_PATH = (
    Path(__file__).resolve().parents[1] / "data" / "nlp_training_samples.csv"
)

_ELECTRICAL_TERMS = (
    "electric",
    "electricity",
    "power",
    "current",
    "bijuli",
    "bijli",
    "light",
    "voltage",
    "meter",
    "bill",
    "transformer",
    "dtr",
    "feeder",
    "fuse",
    "wire",
    "tar",
    "khamba",
    "pole",
    "connection",
    "supply",
    "11kv",
    "kw",
    "vigilance",
    "assessment",
    "section 126",
    "sec 126",
    "section 135",
    "sec 135",
    "load",
    "spark",
)

_CLARIFYING_QUESTIONS = {
    "supply_outage": "Is the power out only at your premises, or across your area?",
    "equipment_failure": "Which equipment is affected: a transformer/DTR, feeder, or something else?",
    "power_quality": "Is the voltage low or high all the time, or does it keep fluctuating?",
    "metering_issue": "Is the meter damaged, not displaying, or showing an incorrect reading?",
    "billing_dispute": "Is the issue with the bill amount, meter reading, or arrears?",
    "new_connection": "Are you requesting a new connection or a change to an existing one?",
    "theft_assessment": "Is this about a Section 126/135 assessment, and have you received a written order?",
    "safety_hazard": "Is a wire exposed or sparking right now? Keep away and contact your DISCOM emergency service.",
}


@dataclass(frozen=True)
class ClassificationResult:
    intent: str | None = None
    confidence: float | None = None
    classification_domain: str = "unknown"
    model_version: str = ""
    needs_officer_review: bool = True
    clarifying_question: str = ""


class NLPProvider(Protocol):
    def classify(self, text: str) -> ClassificationResult:
        """Classify complaint text without receiving consumer or location data."""
        ...


class ManualReviewProvider:
    """Fallback provider when automatic text classification is disabled."""

    def classify(self, text: str) -> ClassificationResult:
        return ClassificationResult(
            classification_domain="unknown",
            clarifying_question="Please describe the electricity issue so an officer can review it.",
        )


def clean_text(text: str) -> str:
    text = text.casefold()
    text = re.sub(r"[^a-z0-9\s]+", " ", text)
    return re.sub(r"\s+", " ", text).strip()


def _is_electrical_grievance(text: str) -> bool:
    return any(
        re.search(rf"(?<!\w){re.escape(term)}(?!\w)", text)
        for term in _ELECTRICAL_TERMS
    )


def _load_training_samples() -> tuple[list[str], list[str]]:
    texts = []
    labels = []
    with TRAINING_DATA_PATH.open(encoding="utf-8-sig", newline="") as sample_file:
        for row in csv.DictReader(sample_file):
            text = clean_text(row.get("text", ""))
            intent = row.get("intent", "").strip()
            if not text or not intent:
                continue
            if intent not in INTENTS:
                raise ValueError(f"Unknown intent label in NLP training data: {intent}")
            texts.append(text)
            labels.append(intent)

    missing_intents = INTENTS.difference(labels)
    if not texts or missing_intents:
        missing = ", ".join(sorted(missing_intents))
        raise ValueError(f"NLP training data is empty or missing intents: {missing}")
    return texts, labels


@lru_cache(maxsize=1)
def _get_classifier() -> Pipeline:
    texts, labels = _load_training_samples()
    classifier = Pipeline(
        [
            (
                "features",
                FeatureUnion(
                    [
                        (
                            "words",
                            TfidfVectorizer(
                                ngram_range=(1, 2),
                                preprocessor=clean_text,
                                sublinear_tf=True,
                            ),
                        ),
                        (
                            "characters",
                            TfidfVectorizer(
                                analyzer="char_wb",
                                ngram_range=(3, 5),
                                preprocessor=clean_text,
                                sublinear_tf=True,
                            ),
                        ),
                    ]
                ),
            ),
            (
                "classifier",
                LogisticRegression(
                    class_weight="balanced",
                    max_iter=1000,
                    random_state=0,
                ),
            ),
        ]
    )
    return classifier.fit(texts, labels)


class TfidfLogisticProvider:
    """Fit a lightweight classifier from the labeled short-text examples."""

    def classify(self, text: str) -> ClassificationResult:
        normalized_text = clean_text(text)
        if not normalized_text:
            return ClassificationResult(
                classification_domain="unknown",
                model_version=MODEL_VERSION,
                clarifying_question="Please describe the electricity issue.",
            )
        if not _is_electrical_grievance(normalized_text):
            return ClassificationResult(
                classification_domain="out_of_domain",
                model_version=MODEL_VERSION,
                clarifying_question="Please describe the electricity-related issue you need help with.",
            )

        model = _get_classifier()
        probabilities = model.predict_proba([normalized_text])[0]
        predicted_index = int(probabilities.argmax())
        intent = str(model.classes_[predicted_index])
        confidence = float(probabilities[predicted_index])
        return ClassificationResult(
            intent=intent,
            confidence=confidence,
            classification_domain="electrical_grievance",
            model_version=MODEL_VERSION,
            needs_officer_review=True,
            clarifying_question=(
                _CLARIFYING_QUESTIONS[intent]
                if confidence < MINIMUM_CONFIDENCE
                else ""
            ),
        )


@lru_cache(maxsize=4)
def _load_provider(provider_path: str) -> NLPProvider:
    if not provider_path:
        return ManualReviewProvider()
    provider_class = import_string(provider_path)
    return provider_class()


def get_nlp_provider() -> NLPProvider:
    return _load_provider(settings.NLP_PROVIDER)
