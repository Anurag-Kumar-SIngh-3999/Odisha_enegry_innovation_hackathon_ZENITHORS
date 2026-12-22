from datetime import datetime
from pydantic import BaseModel, ConfigDict, Field


class RunAnalyticsRequest(BaseModel):
    threshold: float = Field(default=3.5, ge=0.5, le=10.0)
    cluster_count: int = Field(default=3, ge=2, le=8)
    horizon: int = Field(default=7, ge=1, le=30)


class AnomalyResponse(BaseModel):
    meter_id: str
    timestamp: datetime
    recorded_consumption: float | None
    expected_consumption: float | None
    z_score: float | None
    anomaly_category: str
    severity: str
    detection_explanation: str


class SegmentResponse(BaseModel):
    meter_id: str
    cluster_id: int
    segment_label: str
    average_daily_consumption: float | None
    peak_consumption: float | None
    night_consumption: float | None
    consumption_variability: float | None
    peak_to_average_ratio: float | None


class ForecastPoint(BaseModel):
    date: datetime
    actual: float | None = None
    predicted: float


class ForecastResponse(BaseModel):
    horizon: int
    points: list[ForecastPoint]
    mae: float | None
    rmse: float | None
    mape: float | None
    baseline_mae: float | None


class ConsumerConsumption(BaseModel):
    meter_id: str
    category: str | None
    feeder: str | None
    consumption_kwh: float


class ConsumptionResponse(BaseModel):
    total_consumption_kwh: float
    average_daily_consumption_kwh: float
    peak_interval_consumption_kwh: float
    daily_trend: list[dict]
    hourly_distribution: list[dict]
    meters: list[ConsumerConsumption]
    total_meters: int
    page: int
    page_size: int


class PeakDemandResponse(BaseModel):
    peak_interval_consumption_kwh: float
    peak_timestamp: datetime | None
    hourly_consumption: list[dict]
    feeder_consumption: list[dict]
    data_note: str


class RecommendationResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    title: str
    reason: str
    related_meter_or_feeder: str | None
    priority: str
    supporting_evidence: str | None
    suggested_next_action: str
    status: str
    created_at: datetime


class UploadPreviewResponse(BaseModel):
    filename: str
    row_count: int
    valid_count: int
    invalid_count: int
    duplicate_count: int
    missing_values: dict[str, int]
    issues: list[dict]
    issues_truncated: bool
    preview: list[dict]


class UploadImportResponse(UploadPreviewResponse):
    import_id: int
    imported_count: int
    status: str
    is_synthetic_demo: bool


class DatasetImportResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    filename: str
    record_count: int
    valid_count: int
    invalid_count: int
    status: str
    created_at: datetime
