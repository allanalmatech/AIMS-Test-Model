import numpy as np
import pandas as pd
from sklearn.experimental import enable_iterative_imputer  # noqa
from sklearn.impute import IterativeImputer

def insert_missing_years(df: pd.DataFrame, year_col: str = "year") -> pd.DataFrame:
    """
    Ensure continuous years; add a flag '__observed__' to mark rows that existed
    in the original data. Newly inserted years will have __observed__ = False.
    """
    df = df.copy()
    df["__observed__"] = True

    full_years = range(int(df[year_col].min()), int(df[year_col].max()) + 1)
    base = (
        df.set_index(year_col)
          .reindex(full_years)
          .rename_axis(year_col)
          .reset_index()
    )

    # any row that didn't exist before becomes observed=False
    base["__observed__"] = base["__observed__"].fillna(False)
    return base


def mice_then_time_interp(df: pd.DataFrame,
                          year_col: str = "year",
                          observed_flag: str = "__observed__",
                          random_state: int = 0,
                          max_iter: int = 20,
                          clip_0_100: bool = True) -> pd.DataFrame:
    """
    1) Run MICE only on originally observed rows (keeps gap years as NaN),
    2) Then fill the inserted gap years by time interpolation (PCHIP),
    3) Optionally clip to [0, 100] and round.
    """
    out = df.copy()
    if observed_flag not in out.columns:
        out[observed_flag] = True

    # numeric columns except 'year'
    numeric_cols = out.select_dtypes(include=[np.number]).columns.tolist()
    if year_col in numeric_cols:
        numeric_cols.remove(year_col)

    # --- Step 1: MICE on observed rows only ---
    obs_mask = out[observed_flag].astype(bool)
    df_obs = out.loc[obs_mask, :].copy()

    if numeric_cols and not df_obs[numeric_cols].isna().all().all():
        imp = IterativeImputer(random_state=random_state, max_iter=max_iter)
        imputed_obs = imp.fit_transform(df_obs[numeric_cols])
        df_obs[numeric_cols] = np.round(imputed_obs, 3)

    # put back observed rows; leave gap-year rows NaN (so interpolation can act)
    out.loc[obs_mask, numeric_cols] = df_obs[numeric_cols]

    # --- Step 2: Interpolate gap years along the year axis ---
    # use PCHIP for smooth, shape-preserving monotone-ish curves (requires SciPy)
    out = out.sort_values(year_col).set_index(year_col)
    for col in numeric_cols:
        # only interpolate if there are NaNs
        if out[col].isna().any():
            # pchip handles interior; then fill ends with nearest
            try:
                out[col] = out[col].interpolate(method="pchip")
            except Exception:
                # fallback to linear if pchip not available for some reason
                out[col] = out[col].interpolate(method="linear")
            out[col] = out[col].interpolate(method="nearest", limit_direction="both")

    out = out.reset_index()

    # --- Step 3: optional clip and round ---
    if clip_0_100 and numeric_cols:
        out[numeric_cols] = out[numeric_cols].clip(lower=0, upper=100)
    out[numeric_cols] = out[numeric_cols].round(2)

    # you can drop the helper flag if you don't want it in the saved file
    out = out.drop(columns=[observed_flag], errors="ignore")
    return out
