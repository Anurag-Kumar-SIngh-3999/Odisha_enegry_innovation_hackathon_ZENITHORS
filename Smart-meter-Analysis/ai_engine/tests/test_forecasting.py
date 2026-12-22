import pandas as pd

from ai_engine.evaluation.metrics import mae, mape, rmse
from ai_engine.forecasting.baseline import moving_average_forecast
from ai_engine.forecasting.forecast import chronological_forecast


def test_chronological_forecast_and_metrics_handle_zeros() -> None:
    timestamps = pd.date_range("2027-01-01", periods=30, freq="1D")
    frame = pd.DataFrame({
        "meter_id": "GW-001",
        "timestamp": timestamps,
        "energy_kwh": [10 + index * 0.2 for index in range(30)],
    })
    result = chronological_forecast(frame, horizon=3, test_size=3)
    assert len(result["future_predictions"]) == 3
    assert len(result["actual"]) == 3
    assert mape([0, 10], [0, 12]) is not None
    assert rmse([10, 12], [11, 13]) >= 0
    assert mae([10, 12], [11, 13]) == 1


def test_moving_average_reproducible() -> None:
    forecast = moving_average_forecast(pd.Series([1, 2, 3, 4, 5]), window=3, horizon=2)
    assert forecast == [4.0, 4.0]
