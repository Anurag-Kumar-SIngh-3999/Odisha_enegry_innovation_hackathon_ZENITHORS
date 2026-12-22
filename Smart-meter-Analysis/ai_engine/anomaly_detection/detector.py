from ai_engine.anomaly_detection.zscore import zscore_anomaly_detection


def detect_anomalies(frame, threshold=3.5):
    return zscore_anomaly_detection(frame, threshold=threshold)
