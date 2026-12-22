import numpy as np
import pandas as pd
from sklearn.linear_model import Ridge

SEASON = 7


def _daily_totals(data: pd.DataFrame) -> pd.Series:
    """Daily energy totals. Incomplete days are trimmed at the ends and left as NaN inside."""
    grouped = data.set_index("timestamp")["energy_kwh"].resample("1D")
    totals, counts = grouped.sum(), grouped.count()
    complete = counts >= 0.9 * counts[counts > 0].median()
    if not complete.any():
        return totals.iloc[0:0]
    days = complete[complete].index
    return totals.where(complete).loc[days[0]:days[-1]]


def _seasonal_naive(history: np.ndarray, horizon: int) -> np.ndarray:
    """Repeat the last week; use the mean when there is less than one week."""
    if len(history) < SEASON:
        return np.full(horizon, history.mean())
    return np.resize(history[-SEASON:], horizon)


def _features(position: int, weekday: int, lag: float) -> list[float]:
    return [position / SEASON, lag] + [float(weekday == day) for day in range(SEASON)]


def _ridge(history: np.ndarray, start: pd.Timestamp, horizon: int) -> np.ndarray:
    """Trend, day-of-week and same-weekday-last-week lag, forecast recursively."""
    rows = [
        _features(i, (start.dayofweek + i) % SEASON, history[i - SEASON])
        for i in range(SEASON, len(history))
    ]
    model = Ridge(alpha=0.1).fit(rows, history[SEASON:])
    values = list(history)
    for i in range(len(history), len(history) + horizon):
        row = _features(i, (start.dayofweek + i) % SEASON, values[i - SEASON])
        values.append(max(float(model.predict([row])[0]), 0.0))
    return np.array(values[len(history):])


def _predict(name: str, history: np.ndarray, start: pd.Timestamp, horizon: int) -> np.ndarray:
    if name == "ridge":
        return _ridge(history, start, horizon)
    return _seasonal_naive(history, horizon)


def _select_model(train: np.ndarray, start: pd.Timestamp) -> str:
    """Choose on a validation week that comes before the test window."""
    if len(train) < 4 * SEASON:
        return "seasonal_naive"
    history, validation = train[:-SEASON], train[-SEASON:]
    errors = {
        name: np.abs(_predict(name, history, start, SEASON) - validation).mean()
        for name in ("seasonal_naive", "ridge")
    }
    return min(errors, key=errors.get)


def chronological_forecast(frame: pd.DataFrame, horizon: int = 7, test_size: int = 7) -> dict:
    data = frame.copy()
    data["timestamp"] = pd.to_datetime(data["timestamp"], errors="coerce", utc=True)
    data["energy_kwh"] = pd.to_numeric(data["energy_kwh"], errors="coerce").replace([np.inf, -np.inf], np.nan)
    data = data.dropna(subset=["timestamp", "energy_kwh"])
    daily = _daily_totals(data) if len(data) else pd.Series(dtype=float)

    if len(daily) < 3:
        raise ValueError("At least three complete daily observations are required")
    test_size = min(test_size, max(1, len(daily) - 2))
    filled = daily.interpolate().to_numpy(dtype=float)
    train = filled[:-test_size]
    start = daily.index[0]

    model_name = _select_model(train, start)
    predicted = _predict(model_name, train, start, test_size)
    baseline = _seasonal_naive(train, test_size)
    # Refit on every complete day so the newest data informs the future forecast.
    future = _predict(model_name, filled, start, horizon)

    test = daily.iloc[-test_size:]
    observed = test.notna().to_numpy()
    future_dates = pd.date_range(daily.index[-1] + pd.Timedelta(days=1), periods=horizon, freq="1D")

    return {
        "model_name": model_name,
        "actual": [float(v) for v in test.to_numpy()[observed]],
        "predicted": [float(v) for v in predicted[observed]],
        "baseline": [float(v) for v in baseline[observed]],
        "test_dates": [d.isoformat() for d in test.index[observed]],
        "future_dates": [d.isoformat() for d in future_dates],
        "future_predictions": [float(max(v, 0)) for v in future],
    }
