from app.models.entities import Feeder, Meter
from conftest import csrf_headers


def test_dashboard_summary_empty_database(admin_client) -> None:
    response = admin_client.get("/api/v1/dashboard/summary")
    assert response.status_code == 200
    body = response.json()
    assert body["total_smart_meters"] == 0
    assert body["data_source"] == "database"


def test_create_and_get_meter(admin_client) -> None:
    payload = {
        "meter_id": "GW-TEST-001",
        "feeder_code": "FD-T1",
        "consumer_category": "Residential",
        "location": "Test location",
        "status": "active",
    }
    create_response = admin_client.post("/api/v1/meters", json=payload, headers=csrf_headers(admin_client))
    assert create_response.status_code == 201
    assert create_response.json()["meter_id"] == "GW-TEST-001"

    get_response = admin_client.get("/api/v1/meters/GW-TEST-001")
    assert get_response.status_code == 200
    assert get_response.json()["feeder_code"] == "FD-T1"

    update_response = admin_client.patch(
        "/api/v1/meters/GW-TEST-001",
        json={"status": "maintenance", "location": "Updated test location"},
        headers=csrf_headers(admin_client),
    )
    assert update_response.status_code == 200
    assert update_response.json()["status"] == "maintenance"
    assert update_response.json()["location"] == "Updated test location"


def test_duplicate_meter_returns_conflict(admin_client) -> None:
    payload = {"meter_id": "GW-TEST-DUP", "status": "active"}
    assert admin_client.post("/api/v1/meters", json=payload, headers=csrf_headers(admin_client)).status_code == 201
    assert admin_client.post("/api/v1/meters", json=payload, headers=csrf_headers(admin_client)).status_code == 409


def test_meter_not_found(admin_client) -> None:
    response = admin_client.get("/api/v1/meters/GW-NOT-FOUND")
    assert response.status_code == 404


def test_analytics_returns_explicit_empty_data_states(admin_client) -> None:
    assert admin_client.get("/api/v1/consumption").status_code == 200
    peak = admin_client.get("/api/v1/peak-demand")
    assert peak.status_code == 200
    assert peak.json()["hourly_consumption"] == []
    assert admin_client.get("/api/v1/recommendations").json() == []
    assert admin_client.get("/api/v1/anomalies").json() == []
    assert admin_client.get("/api/v1/segmentation").status_code == 409
    assert admin_client.get("/api/v1/forecast").status_code == 409


def test_csv_preview_and_import_persist_readings(admin_client) -> None:
    content = (
        "meter_id,timestamp,energy_kwh,consumer_category,feeder_id\n"
        "GW-CSV-01,2027-01-01T00:00:00Z,1.2,Residential,FD-CSV\n"
        "GW-CSV-01,2027-01-01T00:00:00Z,1.2,Residential,FD-CSV\n"
        "GW-CSV-02,invalid,-2,Commercial,FD-CSV\n"
        "GW-CSV-02,2027-01-01T01:00:00Z,2.4,Commercial,FD-CSV\n"
    )
    preview = admin_client.post(
        "/api/v1/uploads/preview",
        files={"file": ("sample.csv", content, "text/csv")},
        headers=csrf_headers(admin_client),
    )
    assert preview.status_code == 200
    assert preview.json()["row_count"] == 4
    assert preview.json()["valid_count"] == 2
    assert preview.json()["duplicate_count"] == 1
    assert preview.json()["invalid_count"] == 2

    imported = admin_client.post(
        "/api/v1/uploads",
        files={"file": ("sample.csv", content, "text/csv")},
        data={"is_synthetic_demo": "true"},
        headers=csrf_headers(admin_client),
    )
    assert imported.status_code == 201
    assert imported.json()["imported_count"] == 2
    assert imported.json()["is_synthetic_demo"] is True
    assert admin_client.get("/api/v1/consumption").json()["total_consumption_kwh"] == 3.6
    assert admin_client.get("/api/v1/uploads/history").json()[0]["filename"] == "sample.csv"


def test_imported_readings_drive_analytics_and_ai_endpoints(admin_client) -> None:
    rows = ["meter_id,timestamp,energy_kwh,consumer_category,feeder_id"]
    for day in range(10):
        for meter_id, scale in (("GW-E2E-01", 1), ("GW-E2E-02", 2), ("GW-E2E-03", 4)):
            rows.append(
                f"{meter_id},2025-01-{day + 1:02d}T00:00:00Z,"
                f"{scale * (day + 1) + (day % 3) * scale * 0.1},Residential,FD-E2E"
            )
    content = "\n".join(rows)
    imported = admin_client.post(
        "/api/v1/uploads",
        files={"file": ("integration.csv", content, "text/csv")},
        headers=csrf_headers(admin_client),
    )
    assert imported.status_code == 201
    assert imported.json()["imported_count"] == 30

    dashboard = admin_client.get("/api/v1/dashboard/summary")
    consumption = admin_client.get("/api/v1/consumption")
    peak = admin_client.get("/api/v1/peak-demand")
    assert admin_client.get("/api/v1/anomalies").json() == []
    assert admin_client.get("/api/v1/segmentation").status_code == 409
    assert admin_client.get("/api/v1/forecast").status_code == 409
    csrf = csrf_headers(admin_client)
    anomalies_run = admin_client.post(
        "/api/v1/anomalies/run", json={"threshold": 3}, headers=csrf
    )
    segments_run = admin_client.post(
        "/api/v1/segmentation/run", json={"cluster_count": 3}, headers=csrf
    )
    forecast_run = admin_client.post(
        "/api/v1/forecast/run", json={"horizon": 7}, headers=csrf
    )
    assert anomalies_run.status_code == 200
    assert segments_run.status_code == 200
    assert forecast_run.status_code == 200
    anomalies = admin_client.get("/api/v1/anomalies")
    segments = admin_client.get("/api/v1/segmentation")
    forecast = admin_client.get("/api/v1/forecast")
    assert dashboard.status_code == 200
    assert dashboard.json()["total_smart_meters"] == 3
    assert consumption.status_code == 200
    assert consumption.json()["total_consumption_kwh"] > 0
    assert peak.status_code == 200
    assert peak.json()["peak_interval_consumption_kwh"] > 0
    assert anomalies.status_code == 200
    assert segments.status_code == 200
    assert len(segments.json()) == 3
    assert forecast.status_code == 200
    assert len(forecast.json()["points"]) > 0

    duplicate = admin_client.post(
        "/api/v1/uploads",
        files={"file": ("integration-again.csv", content, "text/csv")},
        headers=csrf_headers(admin_client),
    )
    assert duplicate.status_code == 409


def test_upload_rejects_unsupported_file_and_missing_columns(admin_client) -> None:
    unsupported = admin_client.post(
        "/api/v1/uploads/preview",
        files={"file": ("sample.txt", "not a csv", "text/plain")},
        headers=csrf_headers(admin_client),
    )
    assert unsupported.status_code == 415

    invalid = admin_client.post(
        "/api/v1/uploads/preview",
        files={"file": ("sample.csv", "meter_id,energy_kwh\nGW-1,2\n", "text/csv")},
        headers=csrf_headers(admin_client),
    )
    assert invalid.status_code == 422
