# Satellite Intelligence Data Engineering Assignment

## Overview

This repository contains my solution for the Satellite Intelligence data engineering assignment.

The goal of this assignment is to work with messy parcel-level sensor and satellite-derived readings, clean the data, join it with parcel metadata, and produce a small NDVI analysis around crop sowing dates.

The pipeline:

1. Reads raw parcel readings and parcel metadata.
2. Audits and cleans common data quality issues.
3. Produces a cleaned parcel-level time-series dataset.
4. Computes mean NDVI before and after sowing date by crop type.


## Repository Structure

```text
.
├── data/
│   ├── raw/
│   │   ├── parcel_readings.csv
│   │   └── parcel_metadata.csv
│   └── processed/
│       └── cleaned_parcel_timeseries.csv
├── outputs/
│   └── crop_ndvi_summary.csv
├── src/
│   └── satellite_assignment/
│       ├── __init__.py
│       └── main.py
├── README.md
├── pyproject.toml
└── uv.lock
```


## Setup and Run Instructions

This project uses `uv` for dependency management.

Install dependencies:

```bash
uv sync
```

Run the pipeline:

```bash
uv run run-pipeline
```

The pipeline writes the cleaned dataset and analysis output to:

```text
data/processed/cleaned_parcel_timeseries.csv
outputs/crop_ndvi_summary.csv
```


## Input Data

The assignment provides two CSV files: `parcel_readings.csv` and `parcel_metadata.csv`.

### `parcel_readings.csv`

This file contains daily readings per farm parcel.

| Column | Description |
|---|---|
| `parcel_id` | Parcel identifier |
| `date` | Daily reading date |
| `ndvi_value` | Vegetation index value. The valid range is `[-1, 1]`. |
| `temperature_c` | Daily mean temperature in Celsius |
| `rainfall_mm` | Daily rainfall in millimetres |
| `sensor_status` | Sensor health flag |

### `parcel_metadata.csv`

This file contains parcel-level metadata.

| Column | Description |
|---|---|
| `parcel_id` | Parcel identifier |
| `mill_id` | Sugar mill this parcel feeds |
| `crop_type` | Crop type |
| `sowing_date` | Date the crop was sown |
| `area_hectares` | Parcel area in hectares |







## Data Quality Audit

### Summary

The raw data contains several realistic quality issues: inconsistent date formats, inconsistent sensor status values, missing sensor statuses, invalid NDVI values, duplicate parcel-date readings, and readings that do not have matching parcel metadata.

### `parcel_readings.csv`

| Issue | Prevalence | Decision | Justification |
|---|---:|---|---|
| Mixed date formats | ISO and day-first formats observed | Repair | Dates appear valid but are represented inconsistently, so parsing them into a standard datetime format preserves useful data. |
| Inconsistent `sensor_status` values such as `OK`, `ok`, ` OK`, `OK `, `Error`, `ERROR`, and `error` | Many rows | Repair | These values represent the same small set of statuses and can be safely normalized using trim and lowercase logic. |
| Missing `sensor_status` | 137 rows | Flag | Missing sensor status should not automatically invalidate the full row, but it should not be treated as a healthy sensor reading. |
| Invalid `ndvi_value` outside the valid range `[-1, 1]` | 104 rows | Flag and nullify | NDVI outside the valid physical range is unreliable and should not be used in analysis. |
| Duplicate rows for the same `parcel_id × date` | 8 rows | Deduplicate | The target cleaned time-series should have one row per parcel per date. |
| Readings for parcels not present in metadata, including `PARCEL_098` and `PARCEL_099` | 2 parcel IDs | Exclude from final joined dataset | These readings cannot be enriched with crop, mill, sowing date, or area metadata. |
| Negative rainfall values | 0 rows found | Keep | Rainfall values are non-negative and appear valid. |
| Temperature values | No obvious invalid values found | Keep | Temperature values are within a plausible range for the dataset context. |

### `parcel_metadata.csv`

| Issue | Prevalence | Decision | Justification |
|---|---:|---|---|
| Duplicate `parcel_id` values | 0 rows | No action | Metadata is already unique at parcel level. |
| Missing required metadata values | 0 rows | No action | Required metadata fields are present. |
| Invalid `sowing_date` values | 0 rows | No action | Sowing dates are parseable. |
| Invalid `area_hectares <= 0` | 0 rows | No action | Area values are positive. |
| Metadata parcels with no readings | 3 parcel IDs | Keep metadata, naturally excluded from joined time-series | These parcels do not contribute to the time-series output because no readings exist for them. |


## Cleaning Approach

The cleaning pipeline applies practical transformations to preserve useful data while preventing unreliable values from affecting the final analysis.

### Readings cleaning

For `parcel_readings.csv`, the pipeline:

1. Normalizes `parcel_id` by converting it to string and trimming whitespace.
2. Parses `date` into a standard datetime format, including mixed date formats.
3. Preserves the original sensor status in `sensor_status_raw`.
4. Normalizes `sensor_status` by trimming whitespace and converting values to lowercase.
5. Converts missing or unexpected sensor statuses to `unknown`.
6. Adds `is_sensor_bad` to flag rows where the normalized sensor status is not `ok`.
7. Converts `ndvi_value`, `temperature_c`, and `rainfall_mm` to numeric values.
8. Flags NDVI values outside the valid range `[-1, 1]` using `is_ndvi_invalid`.
9. Sets invalid NDVI values to null so they are excluded from NDVI calculations.
10. Flags negative rainfall values using `is_rainfall_invalid`.
11. Drops rows with missing required keys such as `parcel_id` or `date`.
12. Deduplicates readings so the cleaned dataset has one row per `parcel_id × date`.

### Metadata cleaning

For `parcel_metadata.csv`, the pipeline:

1. Normalizes `parcel_id`, `mill_id`, and `crop_type` by trimming whitespace.
2. Converts `crop_type` to lowercase for consistent grouping.
3. Parses `sowing_date` into a datetime value.
4. Converts `area_hectares` to a numeric value.
5. Flags non-positive area values using `is_area_invalid`.
6. Drops rows with missing required fields such as `parcel_id` or `sowing_date`.
7. Deduplicates metadata so there is one row per `parcel_id`.

### Join strategy

The cleaned readings are joined to the cleaned metadata using an inner join on `parcel_id`.

I used an inner join because the final output is intended to be an enriched parcel time-series dataset. Readings without matching metadata cannot support the crop-level analysis because they do not have fields such as `crop_type`, `sowing_date`, `mill_id`, or `area_hectares`.


## Output Dataset

The cleaned time-series dataset is written to:

```text
data/processed/cleaned_parcel_timeseries.csv
```

## Analysis

The analysis computes mean NDVI for each crop type in two windows:

1. 30 days before `sowing_date`
2. 30 days after `sowing_date`

Rows where `sensor_status` is not `ok` are excluded from the analysis.

The analysis output is written to:

```text
outputs/crop_ndvi_summary.csv
```

### Analysis Output

| crop_type | mean_ndvi_before | mean_ndvi_after | n_parcels |
| --------- | ---------------: | --------------: | --------: |
| soybean   |           0.2105 |          0.3117 |         4 |
| sugarcane |           0.2237 |          0.3542 |        19 |
| wheat     |           0.2070 |          0.3224 |         2 |

### Interpretation

All three crop types show a higher mean NDVI in the 30 days after sowing compared with the 30 days before sowing. This is directionally reasonable because vegetation activity would generally be expected to increase after crop establishment.

Sugarcane has the largest parcel count in this dataset, so its average is more stable than soybean or wheat. Wheat has only 2 parcels, so its result should be interpreted cautiously and treated as a small-sample directional signal rather than a strong conclusion.



## Production Readiness Reflection

For the assignment-sized dataset, a simple Pandas pipeline is appropriate because it is easy to read, quick to run, and avoids unnecessary infrastructure.

If this pipeline ran daily and the dataset was 100× larger, I would move it toward a cloud-native batch data pipeline with stronger storage, orchestration, validation, and monitoring. At 100× larger, Pandas may still work depending on the actual file size, but Spark/Databricks would become more useful if the pipeline expanded to multiple years of readings, more parcels, satellite bands, weather feeds, and stricter production SLAs.

### 1. Move storage to a data lake with columnar table formats

I would store raw and cleaned data in a cloud data lake instead of local CSV files. For example, on Azure I would use Azure Data Lake Storage Gen2 with Parquet or Delta Lake tables.

I would organize the data into layers:

- Bronze: raw ingested readings and metadata
- Silver: cleaned and validated parcel time-series
- Gold: crop-level NDVI summary outputs

Using Parquet or Delta Lake would improve query performance, reduce storage size, support schema evolution, and make daily incremental processing easier.

### 2. Use Spark/Databricks for scalable transformations when needed

If the data no longer fit comfortably in memory or the pipeline expanded to larger historical backfills, I would move the transformation layer from Pandas to Spark, likely using Databricks.

The same business logic would remain:

- Normalize parcel IDs and sensor statuses.
- Parse dates consistently.
- Validate NDVI ranges.
- Deduplicate by `parcel_id × date`.
- Join readings with parcel metadata.
- Produce crop-level aggregates.

The main change would be the execution engine and storage format, not the core cleaning logic.

### 3. Add orchestration, validation, and monitoring

For daily production runs, I would orchestrate the pipeline using Azure Data Factory, Databricks Workflows, or Airflow.

Azure Data Factory would be useful for ingestion and orchestration, while Databricks/Spark would handle heavier transformations, joins, and aggregations.

The pipeline should include automated data quality checks for:

- Schema changes.
- Date parsing failures.
- Invalid NDVI values.
- Unexpected sensor status values.
- Duplicate parcel-date records.
- Join success rate between readings and metadata.
- Missing or delayed daily files.

If a check crosses a threshold, the job should alert the team instead of silently producing bad outputs.

### What I would monitor

In production, I would monitor:

- Daily row counts.
- Number and percentage of invalid NDVI values.
- Number and percentage of bad or unknown sensor statuses.
- Join success rate between readings and metadata.
- Duplicate `parcel_id × date` counts.
- Null rates for important fields.
- Freshness of readings by parcel and mill.
- Distribution shifts in NDVI, rainfall, and temperature.
- Pipeline runtime and failure rate.

### Most likely silent break

The most likely silent break would be an upstream format or value change that does not crash the pipeline but changes the meaning of the data.

Examples:

- A new `sensor_status` value appears.
- Date formats change.
- Parcel IDs start arriving with prefixes, suffixes, or inconsistent casing.
- Metadata is delayed, causing a sudden drop in join success rate.
- NDVI values are scaled differently, for example `0–100` instead of `-1–1`.


These issues may not immediately fail the job, but they could silently reduce data quality or distort the analysis.


## AI Usage

I used AI assistance to help structure the repository, think through practical data quality checks, and README. I reviewed the generated suggestions, ran the pipeline locally, and adjusted the final cleaning decisions based on the actual dataset.


