from django.test import SimpleTestCase
from unittest.mock import patch

from apps.complaints.services.dataset_intelligence import (
    _recommend_from_profile,
    get_dataset_recommendation,
)


class DatasetRecommendationTests(SimpleTestCase):
    def setUp(self):
        self.profile = {
            "categories": {
                "power_quality": {
                    "suggested_office": "Meter Management Group",
                    "median_resolution_hours": 40,
                    "resolved_count": 100,
                }
            },
            "subcategories": {
                "No Power Supply-Individual": {
                    "suggested_office": "Section Office",
                    "median_resolution_hours": 21.2,
                    "sample_count": 380939,
                    "resolved_count": 380930,
                }
            },
            "sections": {
                "patia": {
                    "section_name": "PATIA",
                    "segment_rural_urban": "URBAN",
                }
            },
            "response_targets": {
                "No Power Supply-Individual": {
                    "by_segment": {"URBAN": 6, "RURAL": 24},
                    "basis": "Normal fuse-off rule",
                },
                "power_quality": {
                    "hours": None,
                    "conditional": True,
                    "basis": "Voltage rules depend on network conditions",
                },
            },
        }

    def test_exact_section_match_uses_historical_office_time_and_target(self):
        recommendation = _recommend_from_profile(
            self.profile, "outage", "No Power Supply-Individual", "Patia"
        )

        self.assertEqual(recommendation.suggested_office, "Section Office - PATIA")
        self.assertEqual(recommendation.predicted_resolution_hours, 21.2)
        self.assertEqual(recommendation.historical_sample_count, 380930)
        self.assertEqual(recommendation.response_target_hours, 6)

    def test_unmatched_locality_does_not_guess_a_section(self):
        recommendation = _recommend_from_profile(
            self.profile, "outage", "No Power Supply-Individual", "Unknown village"
        )

        self.assertEqual(recommendation.suggested_office, "Section Office")
        self.assertIsNone(recommendation.response_target_hours)

    def test_conditional_rules_are_not_used_as_automatic_deadlines(self):
        recommendation = _recommend_from_profile(
            self.profile, "power_quality", "Low Voltage", "Patia"
        )

        self.assertIsNone(recommendation.response_target_hours)
        self.assertEqual(
            recommendation.response_target_basis,
            "Voltage rules depend on network conditions",
        )

    @patch("apps.complaints.services.dataset_intelligence._load_profile")
    def test_intent_mapping_only_uses_supported_statement_6_categories(self, load_profile):
        load_profile.return_value = self.profile

        recommendation = get_dataset_recommendation("power_quality", "Patia")
        unsupported = get_dataset_recommendation("theft_assessment", "Patia")

        self.assertEqual(recommendation.suggested_office, "Meter Management Group")
        self.assertEqual(recommendation.predicted_resolution_hours, 40)
        self.assertIsNone(unsupported)
