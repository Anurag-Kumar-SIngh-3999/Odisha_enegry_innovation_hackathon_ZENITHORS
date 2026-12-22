"""Write a SYNTHETIC demo CSV with injected anomalies, then score the detector on it."""
import sys
from pathlib import Path

import numpy as np
import pandas as pd

root = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(root))

from ai_engine.anomaly_detection.zscore import zscore_anomaly_detection


def main() -> None:
    rng = np.random.default_rng(42)
    times = pd.date_range("2026-11-07", "2026-12-21 23:00", freq="h")
    daily_shape = 0.5 + 0.4 * np.exp(-((times.hour - 8) ** 2) / 8) + 0.8 * np.exp(-((times.hour - 20) ** 2) / 8)
    frames = []
    for index in range(12):
        category, scale = (("Residential", 1), ("Commercial", 4), ("Industrial", 12))[index // 4]
        weekend = np.where(times.day_of_week >= 5, 1.25 if category == "Residential" else 0.7, 1.0)
        energy = scale * daily_shape * weekend * rng.normal(1, 0.08, len(times))
        frames.append(pd.DataFrame({
            "meter_id": f"DEMO-{index + 1:03d}", "timestamp": times, "energy_kwh": energy,
            "consumer_category": category, "feeder_id": f"FD-{index % 3 + 1:02d}",
        }))
    data = pd.concat(frames, ignore_index=True)

    chosen = rng.choice(len(data), size=30, replace=False)
    factors = np.where(np.arange(30) < 20, 4.0, 0.05)
    data.loc[chosen, "energy_kwh"] *= factors
    data["energy_kwh"] = data["energy_kwh"].round(4)

    folder = root / "datasets" / "sample"
    folder.mkdir(parents=True, exist_ok=True)
    data.to_csv(folder / "demo_readings_synthetic.csv", index=False)
    labels = data.loc[chosen, ["meter_id", "timestamp"]].sort_values(["meter_id", "timestamp"])
    labels.to_csv(folder / "demo_anomaly_labels.csv", index=False)

    truth = set(zip(labels.meter_id, pd.to_datetime(labels.timestamp, utc=True)))
    for threshold in (3.0, 3.5, 4.0, 5.0):
        found = zscore_anomaly_detection(data, threshold=threshold)
        flagged = set(zip(found.meter_id, found.timestamp))
        hits = len(truth & flagged)
        print(f"threshold {threshold}: flagged {len(flagged)}, "
              f"recall {hits / len(truth):.2f}, precision {hits / max(len(flagged), 1):.2f}")


if __name__ == "__main__":
    main()
