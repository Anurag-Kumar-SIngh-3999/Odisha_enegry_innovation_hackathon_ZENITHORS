from __future__ import annotations

import numpy as np
import pandas as pd
from sklearn.cluster import KMeans
from sklearn.metrics import silhouette_score
from sklearn.preprocessing import StandardScaler


FEATURE_COLUMNS = [
    "average_daily_consumption",
    "peak_consumption",
    "night_consumption",
    "consumption_variability",
    "peak_to_average_ratio",
]


def segment_consumers(features: pd.DataFrame, cluster_count: int = 3, random_state: int = 42):
    available = [column for column in FEATURE_COLUMNS if column in features]
    if len(features) < cluster_count:
        raise ValueError("Not enough meter profiles for requested cluster count")
    numeric = features[available].apply(pd.to_numeric, errors="coerce").replace([np.inf, -np.inf], np.nan).fillna(0)
    scaler = StandardScaler()
    scaled = scaler.fit_transform(numeric)

    model = KMeans(n_clusters=cluster_count, random_state=random_state, n_init=20)
    assignments = model.fit_predict(scaled)

    result = features.copy()
    result["cluster_id"] = assignments
    cluster_profiles = result.groupby("cluster_id")[available].mean()
    primary_metric = "average_daily_consumption"
    ranked = cluster_profiles[primary_metric].rank(method="first").astype(int)
    labels = {
        cluster_id: "Low Consumption" if rank == 1 else "High Consumption" if rank == cluster_count else "Moderate Consumption"
        for cluster_id, rank in ranked.items()
    }
    result["segment_label"] = result["cluster_id"].map(labels)

    summaries = []
    for cluster_id, profile in cluster_profiles.iterrows():
        summaries.append({
            "cluster_id": int(cluster_id),
            "segment_label": labels[cluster_id],
            "meter_count": int((result["cluster_id"] == cluster_id).sum()),
            "average_daily_consumption": float(profile.get("average_daily_consumption", 0)),
            "peak_consumption": float(profile.get("peak_consumption", 0)),
            "night_consumption": float(profile.get("night_consumption", 0)),
            "consumption_variability": float(profile.get("consumption_variability", 0)),
        })

    silhouette = float(silhouette_score(scaled, assignments)) if cluster_count < len(features) and len(set(assignments)) > 1 else None
    return result, {"cluster_count": cluster_count, "silhouette_score": silhouette, "clusters": summaries}
