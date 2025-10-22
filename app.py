import os, threading, traceback
import pandas as pd
import tkinter as tk
from tkinter import ttk, messagebox
from modules.logger_setup import setup_logger
from modules.io_utils import pick_excel_file, ensure_dir, path_in
from modules.cleaning import insert_missing_years, mice_then_time_interp
from modules.models import fit_and_predict_module
from modules.report import build_docx
from config import OUTPUT_DIR, LOG_DIR, FORECAST_YEARS, CUM_NORMALIZE_TO, SELECT_PRIMARY, TIE_BREAK



class App(tk.Tk):
    def __init__(self):
        super().__init__()
        self.title("AIMS Reliability Analyzer")
        self.geometry("980x620")
        self.resizable(True, True)

        # Top controls
        frm = ttk.Frame(self); frm.pack(fill="x", padx=10, pady=8)
        self.file_lbl = ttk.Label(frm, text="No file selected")
        self.file_lbl.pack(side="left", padx=5)

        ttk.Button(frm, text="Select Excel", command=self.on_pick).pack(side="left", padx=5)
        ttk.Button(frm, text="Clean (Insert years + MICE)", command=self.on_clean).pack(side="left", padx=5)
        ttk.Button(frm, text="Analyze & Predict", command=self.on_analyze).pack(side="left", padx=5)
        ttk.Button(frm, text="Generate Report", command=self.on_report).pack(side="left", padx=5)

        # Log console
        self.log_text = tk.Text(self, height=18, state="disabled")
        self.log_text.pack(fill="both", expand=True, padx=10, pady=8)

        # set up logger
        self.logger = setup_logger(LOG_DIR, gui_text=self.log_text)

        # state
        self.input_file = None
        self.cleaned_df = None
        self.summary_rows = []
        self.future_years = None
        self.per_module_images = {}
        self.combined_plot_file = None

        ensure_dir(OUTPUT_DIR)

    def run_bg(self, func):
        threading.Thread(target=self._safe_run, args=(func,), daemon=True).start()

    def _safe_run(self, func):
        try:
            func()
        except Exception as e:
            self.logger.error("ERROR: " + str(e))
            self.logger.error(traceback.format_exc())
            messagebox.showerror("Error", str(e))

    def on_pick(self):
        f = pick_excel_file()
        if not f: return
        self.input_file = f
        self.file_lbl.config(text=f)
        self.logger.info(f"Selected file: {f}")

    def on_clean(self):
        if not self.input_file:
            messagebox.showwarning("Select file", "Please select an Excel file first.")
            return
        self.run_bg(self._clean_work)

    def _clean_work(self):
        self.logger.info("Loading Excel...")
        df = pd.read_excel(self.input_file)
        if "year" not in df.columns:
            raise ValueError("Excel must have a 'year' column.")

        self.logger.info("Inserting missing years...")
        df2 = insert_missing_years(df, "year")

        self.logger.info("Running MICE on observed years, then time interpolation on gaps...")
        df3 = mice_then_time_interp(df2, year_col="year", random_state=0, max_iter=20)

        out_clean = path_in(OUTPUT_DIR, "AIMS_failures_cleaned.xlsx")
        df3.to_excel(out_clean, index=False)
        self.cleaned_df = df3
        self.logger.info(f"✅ Cleaned data saved: {out_clean}")

    def on_analyze(self):
        if self.cleaned_df is None:
            messagebox.showwarning("No cleaned data", "Run cleaning first.")
            return
        self.run_bg(self._analyze_work)

    def _analyze_work(self):
        df = self.cleaned_df.copy()
        years = df["year"].values
        modules = [c for c in df.columns if c != "year"]
        self.summary_rows = []
        self.per_module_images = {}

        # per-module fits + forecasts
        for mod in modules:
            self.logger.info(f"Fitting models for module: {mod}")
            res = fit_and_predict_module(
                df_mod=df[["year", mod]], year_col="year", module_col=mod,
                norm_target=CUM_NORMALIZE_TO, forecast_years=FORECAST_YEARS,
                select_primary=SELECT_PRIMARY, tie_break=TIE_BREAK
            )
            # save table
            self.summary_rows.append({
                "Module": mod,
                "Selected_Model": res["model"],
                "R2": res["r2"],
                "RMSE": res["rmse"],
                "AIC": res["aic"]
            })

            # export future predictions
            future_years = list(range(int(years[-1]) + 1, int(years[-1]) + 1 + FORECAST_YEARS))
            pred_df = pd.DataFrame({"Year": future_years, f"{mod}_Predicted_Annual": res["future_ann"]})
            pred_path = path_in(OUTPUT_DIR, f"{mod}_predictions.xlsx")
            pred_df.to_excel(pred_path, index=False)
            self.logger.info(f"Saved predictions: {pred_path}")

            # plots (annual)
            from modules.plots import save_annual_plot
            ann_plot = path_in(OUTPUT_DIR, f"{mod}_annual.png")
            save_annual_plot(years, df[mod].values, res["fitted_ann"], future_years, res["future_ann"],
                             ann_plot, title=f"{mod} - Annual Actual vs Model")
            self.per_module_images.setdefault(mod, []).append(("Annual view", ann_plot))

        # summary export
        summary_df = pd.DataFrame(self.summary_rows)
        summary_path = path_in(OUTPUT_DIR, "model_summary.xlsx")
        summary_df.to_excel(summary_path, index=False)
        self.logger.info(f"✅ Summary saved: {summary_path}")

        # combined average plot
        # build combined df from per-module predictions
        futures = []
        for mod in modules:
            p = path_in(OUTPUT_DIR, f"{mod}_predictions.xlsx")
            if os.path.exists(p):
                tmp = pd.read_excel(p)
                tmp = tmp.rename(columns={tmp.columns[1]: mod})
                tmp = tmp.set_index("Year")
                futures.append(tmp[mod])
        if futures:
            combined = pd.concat(futures, axis=1)
            combined["Average"] = combined.mean(axis=1)
            import matplotlib.pyplot as plt
            plt.figure(figsize=(10,6))
            for col in combined.columns[:-1]:
                plt.plot(combined.index, combined[col], linestyle='--', alpha=0.7, label=col)
            plt.plot(combined.index, combined["Average"], linewidth=2, label="Average")
            plt.title("Predicted annual failure % (per module & average)")
            plt.xlabel("Year"); plt.ylabel("Predicted Annual Failure %")
            plt.legend(); plt.grid(True); plt.tight_layout()
            comb_plot = path_in(OUTPUT_DIR, "combined_average.png")
            plt.savefig(comb_plot); plt.close()
            self.combined_plot_file = comb_plot
            self.logger.info(f"Combined plot saved: {comb_plot}")

        self.logger.info("✅ Analysis complete.")

    def on_report(self):
        if not self.summary_rows:
            messagebox.showwarning("No results", "Run Analyze & Predict first.")
            return
        self.run_bg(self._report_work)

    def _report_work(self):
        summary_df = pd.DataFrame(self.summary_rows)
        report_path = path_in(OUTPUT_DIR, "AIMS_Reliability_Report.docx")
        build_docx(summary_df, self.combined_plot_file, self.per_module_images, report_path,
                   input_file=self.input_file or "N/A")
        self.logger.info(f"✅ DOCX report generated: {report_path}")

if __name__ == "__main__":
    App().mainloop()




















