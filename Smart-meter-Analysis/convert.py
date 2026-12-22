import pandas as pd

df = pd.read_csv("meter_load_survey.csv", encoding="utf-8-sig")
df.columns = df.columns.str.strip()


def read_dates(text):
    text = text.astype(str).str.strip()
    if text.str.match(r"\d{4}-").all():  # year first: no ambiguity
        return pd.to_datetime(text, format="mixed", errors="coerce")
    options = [
        pd.to_datetime(text, format="mixed", dayfirst=flag, errors="coerce")
        for flag in (True, False)
    ]
    # Prefer fewer unreadable dates, then the shorter overall date range
    return min(options, key=lambda d: (d.isna().sum(), d.max() - d.min()))


def number(column):
    if column not in df:
        return pd.Series(float("nan"), index=df.index)
    return pd.to_numeric(df[column], errors="coerce")


def average(main, fallback, phases):
    phase_mean = pd.concat([number(c) for c in phases], axis=1).mean(axis=1)
    return number(main).fillna(number(fallback)).fillna(phase_mean).round(3)


out = pd.DataFrame({
    "meter_id": df["METER_CODE"],
    "timestamp": read_dates(df["INTERVAL_END_TIME"]),
    "energy_kwh": number("Int-kWh-I"),  # I = import (energy consumed)
    "voltage": average("Vavg", "Vavg", ["VR", "VY", "VB"]),
    "current": average("Iavg", "Iph", ["IR", "IY", "IB"]),
})
out = out.dropna(subset=["meter_id", "timestamp", "energy_kwh"])
out = out.drop_duplicates(["meter_id", "timestamp"])
out = out.sort_values(["meter_id", "timestamp"])
out.to_csv("readings_ready.csv", index=False, date_format="%Y-%m-%d %H:%M:%S")

print(out.head(10).to_string(index=False))
print(f"\nRows saved: {len(out)} of {len(df)}")
print(f"Meters: {out['meter_id'].nunique()}")
print(f"Dates: {out['timestamp'].min()} to {out['timestamp'].max()}")
print(f"Total energy: {out['energy_kwh'].sum():.2f} kWh")