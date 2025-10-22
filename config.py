import os

FORECAST_YEARS = 10
OUTPUT_DIR = os.path.abspath("outputs")
LOG_DIR = os.path.abspath("logs")

# Normalize cumulative target scale (helps numeric stability)
CUM_NORMALIZE_TO = 100.0

# Model selection criteria: "AIC" primary, tie-breaker "R2"
SELECT_PRIMARY = "AIC"
TIE_BREAK = "R2"
