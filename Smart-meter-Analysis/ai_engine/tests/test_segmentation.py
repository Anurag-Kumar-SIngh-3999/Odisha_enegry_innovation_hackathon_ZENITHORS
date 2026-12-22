import pandas as pd

from ai_engine.preprocessing.feature_engineering import build_meter_features
from ai_engine.segmentation.kmeans import segment_consumers


def test_kmeans_creates_interpretable_segments() -> None:
    records = []
    for meter_index in range(12):
        scale = 1 if meter_index < 4 else 3 if meter_index < 8 else 8
        for day in range(10):
            records.append({
                "meter_id": f"GW-{meter_index:03d}",
                "timestamp": f"2027-01-{day + 1:02d}T12:00:00Z",
                "energy_kwh": scale * (1 + day % 2 * 0.1),
            })
    features = build_meter_features(pd.DataFrame(records))
    assignments, summary = segment_consumers(features, cluster_count=3, random_state=42)
    assert len(assignments) == 12
    assert set(assignments["segment_label"]) == {"Low Consumption", "Moderate Consumption", "High Consumption"}
    assert summary["silhouette_score"] is not None
