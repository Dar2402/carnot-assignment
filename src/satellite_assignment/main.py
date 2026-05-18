from pathlib import Path

import numpy as np
import pandas as pd


PROJECT_ROOT = Path(__file__).resolve().parents[2]

RAW_DATA_DIR = PROJECT_ROOT / "data" / "raw"
PROCESSED_DATA_DIR = PROJECT_ROOT / "data" / "processed"
OUTPUTS_DIR = PROJECT_ROOT / "outputs"

READINGS_PATH = RAW_DATA_DIR / "parcel_readings.csv"
METADATA_PATH = RAW_DATA_DIR / "parcel_metadata.csv"

CLEANED_OUTPUT_PATH = PROCESSED_DATA_DIR / "cleaned_parcel_timeseries.csv"
ANALYSIS_OUTPUT_PATH = OUTPUTS_DIR / "crop_ndvi_summary.csv"

VALID_SENSOR_STATUSES = {"ok", "error"}


def load_inputs() -> tuple[pd.DataFrame, pd.DataFrame]:
    readings_df = pd.read_csv(READINGS_PATH)
    metadata_df = pd.read_csv(METADATA_PATH)
    return readings_df, metadata_df


def clean_readings(readings_df: pd.DataFrame) -> pd.DataFrame:
    df = readings_df.copy()

    df["parcel_id"] = df["parcel_id"].astype("string").str.strip()

    df["date"] = pd.to_datetime(
        df["date"],
        format="mixed",
        dayfirst=True,
        errors="coerce",
    )

    df["sensor_status_raw"] = df["sensor_status"]

    df["sensor_status"] = (
        df["sensor_status"]
        .astype("string")
        .str.strip()
        .str.lower()
    )

    df["sensor_status"] = df["sensor_status"].where(
        df["sensor_status"].isin(VALID_SENSOR_STATUSES),
        "unknown",
    )

    df["is_sensor_bad"] = df["sensor_status"].ne("ok")

    df["ndvi_value"] = pd.to_numeric(df["ndvi_value"], errors="coerce")
    df["temperature_c"] = pd.to_numeric(df["temperature_c"], errors="coerce")
    df["rainfall_mm"] = pd.to_numeric(df["rainfall_mm"], errors="coerce")

    df["is_ndvi_invalid"] = df["ndvi_value"].lt(-1) | df["ndvi_value"].gt(1)
    df.loc[df["is_ndvi_invalid"], "ndvi_value"] = np.nan

    df["is_rainfall_invalid"] = df["rainfall_mm"].lt(0)
    df.loc[df["is_rainfall_invalid"], "rainfall_mm"] = np.nan

    df = df.dropna(subset=["parcel_id", "date"])

    df = (
        df.sort_values(["parcel_id", "date", "sensor_status"])
        .drop_duplicates(subset=["parcel_id", "date"], keep="first")
        .reset_index(drop=True)
    )

    return df


def clean_metadata(metadata_df: pd.DataFrame) -> pd.DataFrame:
    df = metadata_df.copy()

    df["parcel_id"] = df["parcel_id"].astype("string").str.strip()
    df["mill_id"] = df["mill_id"].astype("string").str.strip()
    df["crop_type"] = df["crop_type"].astype("string").str.strip().str.lower()

    df["sowing_date"] = pd.to_datetime(
        df["sowing_date"],
        errors="coerce",
    )

    df["area_hectares"] = pd.to_numeric(df["area_hectares"], errors="coerce")
    df["is_area_invalid"] = df["area_hectares"].le(0)

    df.loc[df["is_area_invalid"], "area_hectares"] = np.nan

    df = df.dropna(subset=["parcel_id", "sowing_date"])
    df = df.drop_duplicates(subset=["parcel_id"], keep="first").reset_index(drop=True)

    return df


def build_clean_timeseries(
    readings_df: pd.DataFrame,
    metadata_df: pd.DataFrame,
) -> pd.DataFrame:
    cleaned_df = readings_df.merge(
        metadata_df,
        on="parcel_id",
        how="inner",
        validate="many_to_one",
    )

    cleaned_df = cleaned_df.sort_values(["parcel_id", "date"]).reset_index(drop=True)

    return cleaned_df


def run_analysis(cleaned_df: pd.DataFrame) -> pd.DataFrame:
    valid_df = cleaned_df[
        (cleaned_df["sensor_status"] == "ok")
        & cleaned_df["ndvi_value"].notna()
        & cleaned_df["sowing_date"].notna()
    ].copy()

    valid_df["days_from_sowing"] = (
        valid_df["date"] - valid_df["sowing_date"]
    ).dt.days

    before_df = valid_df[
        (valid_df["days_from_sowing"] >= -30)
        & (valid_df["days_from_sowing"] < 0)
    ]

    after_df = valid_df[
        (valid_df["days_from_sowing"] > 0)
        & (valid_df["days_from_sowing"] <= 30)
    ]

    before_summary = (
        before_df.groupby("crop_type", as_index=False)
        .agg(mean_ndvi_before=("ndvi_value", "mean"))
    )

    after_summary = (
        after_df.groupby("crop_type", as_index=False)
        .agg(mean_ndvi_after=("ndvi_value", "mean"))
    )

    n_parcels = (
        valid_df.groupby("crop_type", as_index=False)
        .agg(n_parcels=("parcel_id", "nunique"))
    )

    summary_df = (
        n_parcels.merge(before_summary, on="crop_type", how="left")
        .merge(after_summary, on="crop_type", how="left")
    )

    summary_df = summary_df[
        ["crop_type", "mean_ndvi_before", "mean_ndvi_after", "n_parcels"]
    ]

    summary_df["mean_ndvi_before"] = summary_df["mean_ndvi_before"].round(4)
    summary_df["mean_ndvi_after"] = summary_df["mean_ndvi_after"].round(4)

    return summary_df.sort_values("crop_type").reset_index(drop=True)


def main() -> None:
    PROCESSED_DATA_DIR.mkdir(parents=True, exist_ok=True)
    OUTPUTS_DIR.mkdir(parents=True, exist_ok=True)

    raw_readings_df, raw_metadata_df = load_inputs()

    readings_clean_df = clean_readings(raw_readings_df)
    metadata_clean_df = clean_metadata(raw_metadata_df)

    cleaned_timeseries_df = build_clean_timeseries(
        readings_clean_df,
        metadata_clean_df,
    )

    summary_df = run_analysis(cleaned_timeseries_df)

    cleaned_timeseries_df.to_csv(CLEANED_OUTPUT_PATH, index=False)
    summary_df.to_csv(ANALYSIS_OUTPUT_PATH, index=False)

    print(f"Cleaned time-series written to: {CLEANED_OUTPUT_PATH}")
    print(f"Crop NDVI summary written to: {ANALYSIS_OUTPUT_PATH}")
    print()
    print(summary_df.to_string(index=False))


if __name__ == "__main__":
    main()