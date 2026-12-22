import json
from datetime import timedelta
from tempfile import TemporaryDirectory
from unittest.mock import patch

from django.contrib.auth import get_user_model
from django.contrib.auth.models import Group
from django.core.files.uploadedfile import SimpleUploadedFile
from django.test import TestCase, override_settings
from django.utils import timezone

from apps.complaints.auth import create_access_token
from apps.complaints.models import Complaint, ComplaintEvent
from apps.complaints.services.dataset_intelligence import DatasetRecommendation
from apps.complaints.services.nlp import ClassificationResult


class ComplaintApiTests(TestCase):
    def setUp(self):
        user_model = get_user_model()
        consumer_group, _ = Group.objects.get_or_create(name="consumer")
        officer_group, _ = Group.objects.get_or_create(name="officer")
        self.consumer = user_model.objects.create_user(
            username="consumer-one",
            password="SecurePass!234",
            email="consumer@example.com",
        )
        self.consumer.groups.add(consumer_group)
        self.other_consumer = user_model.objects.create_user(
            username="consumer-two",
            password="SecurePass!234",
            email="other@example.com",
        )
        self.other_consumer.groups.add(consumer_group)
        self.officer = user_model.objects.create_user(
            username="service-officer",
            password="SecurePass!234",
            email="officer@example.com",
        )
        self.officer.groups.add(officer_group)

    def headers_for(self, user):
        return {"HTTP_AUTHORIZATION": f"Bearer {create_access_token(user)}"}

    def complaint_payload(self):
        return {
            "title": "Neighbourhood power cut",
            "description": "Power has been unavailable since this morning.",
            "category": "outage",
            "consumer_name": "A Consumer",
            "contact_phone": "+919876543210",
            "district": "Khordha",
            "locality": "Patia",
            "address": "12 Service Road",
            "postal_code": "751024",
        }

    def test_new_consumer_can_register_and_sign_in(self):
        registration = self.client.post(
            "/api/auth/register",
            data=json.dumps(
                {
                    "username": "new-citizen-42",
                    "email": "citizen42@example.com",
                    "password": "River!Cedar-7-Quartz-91",
                    "full_name": "New Citizen",
                }
            ),
            content_type="application/json",
        )

        self.assertEqual(registration.status_code, 201)
        self.assertEqual(registration.json()["role"], "consumer")

        login = self.client.post(
            "/api/auth/token",
            data=json.dumps(
                {
                    "username": "new-citizen-42",
                    "password": "River!Cedar-7-Quartz-91",
                }
            ),
            content_type="application/json",
        )

        self.assertEqual(login.status_code, 200)
        current_user = self.client.get(
            "/api/auth/me",
            HTTP_AUTHORIZATION=f"Bearer {login.json()['access_token']}",
        )
        self.assertEqual(current_user.status_code, 200)
        self.assertEqual(current_user.json()["username"], "new-citizen-42")

    @patch("apps.complaints.api.get_dataset_recommendation")
    def test_low_confidence_prediction_stays_advisory_and_requires_review(
        self, get_recommendation
    ):
        get_recommendation.return_value = DatasetRecommendation(
            suggested_office="Section Office - PATIA",
            predicted_resolution_hours=21.2,
            historical_sample_count=100,
            response_target_hours=6,
            response_target_basis="Normal fuse-off rule",
        )
        response = self.client.post(
            "/api/complaints",
            data=json.dumps(self.complaint_payload()),
            content_type="application/json",
            **self.headers_for(self.consumer),
        )

        self.assertEqual(response.status_code, 201)
        complaint = Complaint.objects.get()
        self.assertEqual(complaint.consumer, self.consumer)
        self.assertTrue(complaint.needs_officer_review)
        self.assertEqual(complaint.predicted_category, "outage")
        self.assertEqual(complaint.predicted_intent, "supply_outage")
        self.assertEqual(complaint.predicted_subcategory, "No Power Supply-Area")
        self.assertEqual(complaint.classification_domain, "electrical_grievance")
        self.assertTrue(complaint.model_version.startswith("tfidf-logistic-nlp-samples-v1"))
        self.assertEqual(complaint.suggested_office, "Section Office - PATIA")
        self.assertEqual(complaint.predicted_resolution_hours, 21.2)
        self.assertEqual(complaint.response_target_hours, 72)
        self.assertIn("dataset rule not applied", complaint.response_target_basis)
        self.assertEqual(response.json()["predicted_intent"], "supply_outage")
        self.assertEqual(response.json()["predicted_subcategory"], "No Power Supply-Area")
        self.assertTrue(response.json()["clarifying_question"])
        get_recommendation.assert_called_once_with(
            "supply_outage", "Patia", {"outage_scope": "area"}
        )
        self.assertEqual(
            set(complaint.events.values_list("event_type", flat=True)),
            {ComplaintEvent.EventType.SUBMITTED, ComplaintEvent.EventType.NLP_DECISION},
        )

    @patch("apps.complaints.api.get_dataset_recommendation")
    @patch("apps.complaints.api.get_nlp_provider")
    def test_confident_intent_is_sent_separately_to_historical_lookup(
        self, get_provider, get_recommendation
    ):
        provider = get_provider.return_value
        provider.classify.return_value = ClassificationResult(
            intent="supply_outage",
            confidence=0.9,
            classification_domain="electrical_grievance",
            model_version="test-model",
        )
        get_recommendation.return_value = DatasetRecommendation(
            suggested_office="Section Office - PATIA",
            predicted_resolution_hours=21.2,
            historical_sample_count=100,
            response_target_hours=6,
            response_target_basis="Normal fuse-off rule",
        )

        response = self.client.post(
            "/api/complaints",
            data=json.dumps(self.complaint_payload()),
            content_type="application/json",
            **self.headers_for(self.consumer),
        )

        self.assertEqual(response.status_code, 201)
        provider.classify.assert_called_once_with(
            "Neighbourhood power cut Power has been unavailable since this morning."
        )
        get_recommendation.assert_called_once_with(
            "supply_outage", "Patia", {"outage_scope": "area"}
        )
        complaint = Complaint.objects.get()
        self.assertEqual(complaint.suggested_office, "Section Office - PATIA")
        self.assertEqual(complaint.predicted_resolution_hours, 21.2)
        self.assertEqual(complaint.response_target_hours, 6)

    def test_officer_office_queue_places_overdue_work_first(self):
        now = timezone.now()
        common_fields = {
            "consumer": self.consumer,
            "title": "Service issue",
            "description": "Historical queue test",
            "consumer_name": "A Consumer",
            "contact_phone": "+919876543210",
            "district": "Khordha",
            "locality": "Patia",
            "address": "12 Service Road",
            "postal_code": "751024",
        }
        overdue = Complaint.objects.create(
            **common_fields,
            assigned_office="Billing Group",
            response_due_at=now - timedelta(hours=1),
        )
        Complaint.objects.create(
            **common_fields,
            assigned_office="Billing Group",
            response_due_at=now + timedelta(hours=10),
        )
        Complaint.objects.create(
            **common_fields,
            assigned_office="Section Office",
            response_due_at=now - timedelta(hours=2),
        )

        response = self.client.get(
            "/api/complaints?office=Billing%20Group&limit=10",
            **self.headers_for(self.officer),
        )
        offices_response = self.client.get(
            "/api/complaints/offices", **self.headers_for(self.officer)
        )

        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.json()["total"], 2)
        self.assertEqual(response.json()["items"][0]["id"], overdue.pk)
        self.assertEqual(response.json()["items"][0]["priority_level"], "overdue")
        self.assertIn("Billing Group", offices_response.json()["offices"])

    def test_consumer_cannot_query_an_office_queue(self):
        response = self.client.get(
            "/api/complaints?office=Billing%20Group",
            **self.headers_for(self.consumer),
        )

        self.assertEqual(response.status_code, 403)

    def test_consumer_cannot_read_another_consumers_complaint(self):
        complaint = Complaint.objects.create(
            consumer=self.consumer,
            title="Private case",
            description="Private details",
            consumer_name="A Consumer",
            contact_phone="+919876543210",
            district="Khordha",
            locality="Patia",
            address="12 Service Road",
            postal_code="751024",
            response_due_at=timezone.now() + timedelta(days=3),
        )

        response = self.client.get(
            f"/api/complaints/{complaint.pk}",
            **self.headers_for(self.other_consumer),
        )

        self.assertEqual(response.status_code, 404)

    def test_officer_assignment_and_status_updates_are_recorded(self):
        response = self.client.post(
            "/api/complaints",
            data=json.dumps(self.complaint_payload()),
            content_type="application/json",
            **self.headers_for(self.consumer),
        )
        complaint_id = response.json()["id"]

        assign_response = self.client.post(
            f"/api/complaints/{complaint_id}/assign",
            data=json.dumps({"office": "Patia Service Centre", "note": "Local team"}),
            content_type="application/json",
            **self.headers_for(self.officer),
        )
        complaint = Complaint.objects.get(pk=complaint_id)

        self.assertEqual(assign_response.status_code, 200)
        self.assertEqual(complaint.assigned_office, "Patia Service Centre")
        self.assertEqual(complaint.status, Complaint.Status.ASSIGNED)
        self.assertEqual(
            complaint.events.filter(event_type=ComplaintEvent.EventType.STATUS_CHANGED).count(),
            1,
        )

        status_response = self.client.post(
            f"/api/complaints/{complaint_id}/status",
            data=json.dumps({"status": "in_progress", "note": "Team dispatched"}),
            content_type="application/json",
            **self.headers_for(self.officer),
        )
        complaint.refresh_from_db()

        self.assertEqual(status_response.status_code, 200)
        self.assertEqual(complaint.status, Complaint.Status.IN_PROGRESS)
        self.assertEqual(
            complaint.events.filter(event_type=ComplaintEvent.EventType.STATUS_CHANGED).count(),
            2,
        )

    def test_public_analytics_reports_persisted_resolved_complaints(self):
        complaint_response = self.client.post(
            "/api/complaints",
            data=json.dumps(self.complaint_payload()),
            content_type="application/json",
            **self.headers_for(self.consumer),
        )
        complaint_id = complaint_response.json()["id"]
        self.client.post(
            f"/api/complaints/{complaint_id}/status",
            data=json.dumps({"status": "resolved", "note": "Restored"}),
            content_type="application/json",
            **self.headers_for(self.officer),
        )

        response = self.client.get("/api/analytics/summary")

        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.json()["total_complaints"], 1)
        self.assertEqual(response.json()["resolved_complaints"], 1)
        self.assertEqual(response.json()["categories"]["outage"], 1)

    def test_nearby_outage_is_flagged_as_a_possible_cluster_not_merged(self):
        first_response = self.client.post(
            "/api/complaints",
            data=json.dumps(self.complaint_payload()),
            content_type="application/json",
            **self.headers_for(self.consumer),
        )
        second_response = self.client.post(
            "/api/complaints",
            data=json.dumps(self.complaint_payload()),
            content_type="application/json",
            **self.headers_for(self.other_consumer),
        )

        first = Complaint.objects.get(pk=first_response.json()["id"])
        second = Complaint.objects.get(pk=second_response.json()["id"])
        self.assertEqual(first_response.status_code, 201)
        self.assertEqual(second.possible_duplicate_of, first)
        self.assertEqual(first.outage_cluster_key, second.outage_cluster_key)
        self.assertTrue(
            second.events.filter(
                event_type=ComplaintEvent.EventType.DUPLICATE_FLAGGED
            ).exists()
        )
        self.assertNotEqual(first.pk, second.pk)

    def test_officer_override_is_logged_for_later_model_evaluation(self):
        create_response = self.client.post(
            "/api/complaints",
            data=json.dumps(self.complaint_payload()),
            content_type="application/json",
            **self.headers_for(self.consumer),
        )
        complaint_id = create_response.json()["id"]

        response = self.client.post(
            f"/api/complaints/{complaint_id}/override",
            data=json.dumps(
                {
                    "category": "safety",
                    "urgency": "critical",
                    "safety_critical": True,
                    "note": "Exposed live wire confirmed by officer.",
                }
            ),
            content_type="application/json",
            **self.headers_for(self.officer),
        )

        complaint = Complaint.objects.get(pk=complaint_id)
        event = complaint.events.get(event_type=ComplaintEvent.EventType.OFFICER_OVERRIDE)
        self.assertEqual(response.status_code, 200)
        self.assertEqual(complaint.category, Complaint.Category.SAFETY)
        self.assertTrue(complaint.safety_critical)
        self.assertFalse(complaint.needs_officer_review)
        self.assertEqual(event.metadata["changes"]["category"]["from"], "outage")
        self.assertEqual(event.metadata["changes"]["category"]["to"], "safety")

    def test_consumer_cannot_change_assessment(self):
        create_response = self.client.post(
            "/api/complaints",
            data=json.dumps(self.complaint_payload()),
            content_type="application/json",
            **self.headers_for(self.consumer),
        )

        response = self.client.post(
            f"/api/complaints/{create_response.json()['id']}/override",
            data=json.dumps({"category": "safety", "note": "Try to override"}),
            content_type="application/json",
            **self.headers_for(self.consumer),
        )

        self.assertEqual(response.status_code, 403)

    def test_consumer_can_add_a_supported_image_and_audit_event(self):
        create_response = self.client.post(
            "/api/complaints",
            data=json.dumps(self.complaint_payload()),
            content_type="application/json",
            **self.headers_for(self.consumer),
        )
        complaint_id = create_response.json()["id"]

        with TemporaryDirectory() as upload_directory:
            with override_settings(MEDIA_ROOT=upload_directory):
                response = self.client.post(
                    f"/api/complaints/{complaint_id}/attachments",
                    data={
                        "file": SimpleUploadedFile(
                            "meter-photo.png",
                            b"\x89PNG\r\n\x1a\nexample",
                            content_type="image/png",
                        )
                    },
                    **self.headers_for(self.consumer),
                )

        self.assertEqual(response.status_code, 200)
        complaint = Complaint.objects.get(pk=complaint_id)
        self.assertEqual(complaint.attachments.get().original_name, "meter-photo.png")
        self.assertTrue(
            complaint.events.filter(
                event_type=ComplaintEvent.EventType.ATTACHMENT_ADDED
            ).exists()
        )
