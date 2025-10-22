import matplotlib.pyplot as plt

def save_annual_plot(obs_years, actual_ann, fitted_ann, future_years, future_ann, out_path, title):
    plt.figure(figsize=(8,5))
    plt.plot(obs_years, actual_ann, marker='o', label="Actual annual %")
    plt.plot(obs_years, fitted_ann, linestyle='--', label="Fitted annual (model)")
    plt.plot(future_years, future_ann, linestyle='-.', label="Forecast annual (model)")
    plt.xlabel("Year"); plt.ylabel("Annual failure %")
    plt.title(title)
    plt.legend(); plt.grid(True); plt.tight_layout()
    plt.savefig(out_path); plt.close()
