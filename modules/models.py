import numpy as np
import pandas as pd
from scipy.optimize import curve_fit
from sklearn.metrics import r2_score, mean_squared_error
import math

def weibull_nhpp(t, a, b, c):
    return a * (1 - np.exp(-(b * t) ** c))

def crow_amsaa(t, a, b):
    return a * (t ** b)

def _rmse(y_true, y_pred):
    return math.sqrt(mean_squared_error(y_true, y_pred))

def _aic(n, rss, k):
    return 2 * k + n * np.log(rss / n) if rss > 0 else np.inf

def _fit(func, t, y, p0, bounds, maxfev=20000):
    try:
        popt, _ = curve_fit(func, t, y, p0=p0, bounds=bounds, maxfev=maxfev)
        pred = func(t, *popt)
        rss = np.sum((y - pred) ** 2)
        n = len(y); k = len(popt)
        return dict(success=True, popt=popt, pred=pred,
                    r2=r2_score(y, pred), rmse=_rmse(y, pred), aic=_aic(n, rss, k), rss=rss)
    except Exception as e:
        return dict(success=False, error=str(e))

def fit_and_predict_module(df_mod: pd.DataFrame, year_col: str, module_col: str,
                           norm_target=100.0, forecast_years=10,
                           select_primary="AIC", tie_break="R2"):
    """
    Fit Weibull & Crow–AMSAA on cumulative-normalized series and forecast annual increments.
    Returns: dict(model, params, r2, rmse, aic, years, fitted_ann, future_ann, t_idx)
    """
    y_ann = df_mod[module_col].astype(float).values
    t_years = df_mod[year_col].values

    # annual -> cumulative
    increments = np.maximum(y_ann, 0.0)
    y_cum = np.cumsum(increments)
    max_cum = y_cum.max()
    if max_cum <= 0:
        raise ValueError("Non-positive cumulative; cannot fit.")
    y_cum_norm = (y_cum / max_cum) * norm_target

    # time index 1..n
    t = np.arange(1, len(y_cum_norm) + 1)

    # fits
    weib = _fit(weibull_nhpp, t, y_cum_norm, p0=[norm_target, 0.05, 1.0],
                bounds=([0.1, 1e-6, 0.1], [1e6, 10.0, 5.0]))
    crow = _fit(crow_amsaa, t, y_cum_norm, p0=[1.0, 1.0],
                bounds=([1e-8, -5.0], [1e6, 5.0]))

    candidates = []
    if weib["success"]: candidates.append(("Weibull NHPP", weib))
    if crow["success"]: candidates.append(("Crow–AMSAA", crow))
    if not candidates:
        raise RuntimeError("No model fit succeeded.")

    # select best: primary AIC, tie-break R2
    def key_fn(item):
        name, res = item
        primary = res["aic"] if select_primary.upper() == "AIC" else -res["r2"]
        tie = -res["r2"] if tie_break.upper() == "R2" else res["aic"]
        return (primary, tie)

    candidates.sort(key=key_fn)
    best_name, best = candidates[0]

    # forecast cumulative (normalized)
    n = len(t)
    t_future = np.arange(n + 1, n + 1 + forecast_years)
    if best_name.startswith("Weibull"):
        full_pred_norm = weibull_nhpp(np.concatenate([t, t_future]), *best["popt"])
    else:
        full_pred_norm = crow_amsaa(np.concatenate([t, t_future]), *best["popt"])

    y_fit_norm = full_pred_norm[:n]
    y_fore_norm = full_pred_norm[n:]
    y_fit_cum = (y_fit_norm / norm_target) * max_cum
    y_fore_cum = (y_fore_norm / norm_target) * max_cum

    fitted_ann = np.r_[y_fit_cum[0], np.diff(y_fit_cum)]
    future_ann = np.r_[y_fore_cum[0] - y_fit_cum[-1], np.diff(y_fore_cum)]
    fitted_ann = np.maximum(fitted_ann, 0.0)
    future_ann = np.maximum(future_ann, 0.0)

    return dict(
        model=best_name,
        params=best["popt"],
        r2=round(best["r2"], 4),
        rmse=round(best["rmse"], 4),
        aic=round(best["aic"], 2),
        t_idx=t,
        years=t_years,
        fitted_ann=fitted_ann,
        future_ann=future_ann
    )
