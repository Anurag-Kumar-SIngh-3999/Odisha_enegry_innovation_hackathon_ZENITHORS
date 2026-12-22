from django.test import SimpleTestCase

from apps.complaints.services.nlp import (
    MINIMUM_CONFIDENCE,
    TfidfLogisticProvider,
)


class TfidfLogisticProviderTests(SimpleTestCase):
    def setUp(self):
        self.provider = TfidfLogisticProvider()

    def test_classifies_each_supplied_core_intent(self):
        examples = {
            "No electricity in our area since morning": "supply_outage",
            "Amara village transformer podi jaichi": "equipment_failure",
            "Voltage bahut kam aa raha hai bulb dim jal raha hai": "power_quality",
            "Meter podi jaichi reading dekha jauni": "metering_issue",
            "Bill bahut besi asichi meter reading thik nahi": "billing_dispute",
            "Nua domestic connection pain apply karithili": "new_connection",
            "Vigilance team galat assessment bill deichanti": "theft_assessment",
            "Khamba mein current aa raha hai sparking ho rahi hai": "safety_hazard",
        }

        for text, expected_intent in examples.items():
            with self.subTest(text=text):
                prediction = self.provider.classify(text)
                self.assertEqual(prediction.intent, expected_intent)
                self.assertEqual(prediction.classification_domain, "electrical_grievance")
                self.assertTrue(prediction.needs_officer_review)
                self.assertGreaterEqual(prediction.confidence, 0)
                self.assertLessEqual(prediction.confidence, 1)

    def test_low_confidence_prediction_requests_clarification(self):
        prediction = self.provider.classify("electricity thing is strange")

        self.assertLess(prediction.confidence, MINIMUM_CONFIDENCE)
        self.assertTrue(prediction.clarifying_question)
        self.assertTrue(prediction.needs_officer_review)

    def test_out_of_domain_text_is_not_classified(self):
        prediction = self.provider.classify("I need help with my garden plants")

        self.assertIsNone(prediction.intent)
        self.assertIsNone(prediction.confidence)
        self.assertEqual(prediction.classification_domain, "out_of_domain")

    def test_empty_text_requests_more_information(self):
        prediction = self.provider.classify("  ")

        self.assertIsNone(prediction.intent)
        self.assertEqual(prediction.classification_domain, "unknown")
        self.assertTrue(prediction.clarifying_question)
