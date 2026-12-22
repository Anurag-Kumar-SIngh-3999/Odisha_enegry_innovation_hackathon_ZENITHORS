from pydantic import BaseModel


class CategoryDistribution(BaseModel):
    name: str
    value: int
    fill: str


class DailyConsumption(BaseModel):
    date: str
    kwh: float


class HourlyDemand(BaseModel):
    hour: str
    kwh: float


class DashboardSummary(BaseModel):
    total_smart_meters: int
    total_energy_kwh: float
    average_daily_consumption_kwh: float
    peak_interval_consumption_kwh: float
    active_anomalies: int
    consumer_segments: int
    daily_consumption: list[DailyConsumption]
    hourly_demand: list[HourlyDemand]
    category_distribution: list[CategoryDistribution]
    data_source: str
