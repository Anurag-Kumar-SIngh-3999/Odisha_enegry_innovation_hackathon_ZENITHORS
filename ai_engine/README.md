# Smart-meter Analysis AI engine

The engine is a Python package used both independently and by FastAPI services. Data enters the API through validated CSV imports and is read from the database for analytics; the service does not silently generate synthetic meter readings.

## Modules

- `preprocessing/`: CSV validation, normalization, cleaning and meter feature engineering.
- `anomaly_detection/`: configurable robust (median/MAD) Z-Score anomaly observations per meter and hour.
- `segmentation/`: standardized, reproducible K-Means consumer profiles.
- `forecasting/`: complete-day totals, Ridge (trend, weekday, 7-day lag) or seasonal-naive chosen on a validation week, then refit on all data.
- `evaluation/`: MAE, RMSE and safe MAPE functions.

No Random Forest model is used. API analytics require imported readings; synthetic test readings are constructed in tests only.

The FastAPI application imports this package from the project root. When starting the backend directly from its folder, set `PYTHONPATH` to the project root as shown in the [root setup guide](../README.md). The `saved_models/` directory is reserved for future artifacts; the current analytics fit models from database readings and do not load persisted model files.

Run engine tests from the project root:

```powershell
backend\.venv\Scripts\python.exe -m pytest ai_engine\tests -q
```
