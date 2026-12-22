import pandas as pd


def moving_average_forecast(series: pd.Series, window: int = 7, horizon: int = 7) -> list[float]:
    values = pd.to_numeric(series, errors="coerce").dropna()
    if len(values) == 0:
        return [0.0] * horizon
    baseline = values.tail(window).mean()
    return [float(baseline)] * horizon
