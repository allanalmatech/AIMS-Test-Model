# AIMS Reliability GUI

## Setup
1. `python -m venv .venv && .venv\Scripts\activate` (Windows)
2. `pip install -r requirements.txt`

## Run
`python app.py`

## What it does
- Select Excel with `year` column + numeric module columns.
- Cleans: inserts missing years, runs MICE to impute NaNs.
- Fits Weibull NHPP & Crow–AMSAA on cumulative-normalized series, picks best by AIC (R² tie break).
- Predicts next 10 years (annual %), saves per-module predictions, plots, and a DOCX report.
- Logs to `logs/app.log` and the GUI console.

## Outputs
- `outputs/AIMS_failures_cleaned.xlsx`
- `outputs/model_summary.xlsx`
- `outputs/{Module}_predictions.xlsx`
- `outputs/{Module}_annual.png`
- `outputs/combined_average.png`
- `outputs/AIMS_Reliability_Report.docx`
