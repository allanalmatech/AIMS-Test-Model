import os
import pandas as pd
from docx import Document
from docx.shared import Inches

def build_docx(summary_df: pd.DataFrame, combined_plot_file: str,
               per_module_images: dict, report_path: str, input_file: str):
    doc = Document()
    doc.add_heading("AIMS Reliability Analysis Report", 0)
    doc.add_paragraph(f"Input file: {input_file}")
    doc.add_paragraph("Models evaluated: Weibull NHPP and Crow–AMSAA (power-law). "
                      "Selection used AIC (primary) and R² (tie-break).")

    doc.add_heading("Summary", 1)
    table = doc.add_table(rows=1, cols=6)
    hdr = table.rows[0].cells
    hdr[0].text = "Module"; hdr[1].text = "Model"
    hdr[2].text = "R²"; hdr[3].text = "RMSE"
    hdr[4].text = "AIC"; hdr[5].text = "Note"

    for _, r in summary_df.iterrows():
        row = table.add_row().cells
        row[0].text = str(r['Module'])
        row[1].text = str(r['Selected_Model'])
        row[2].text = str(r['R2'])
        row[3].text = str(r['RMSE'])
        row[4].text = str(r['AIC'])
        row[5].text = ""

    doc.add_heading("Per-Module Plots", 1)
    for mod, paths in per_module_images.items():
        doc.add_heading(mod, 2)
        for caption, p in paths:
            if os.path.exists(p):
                doc.add_paragraph(caption)
                doc.add_picture(p, width=Inches(5.5))

    if combined_plot_file and os.path.exists(combined_plot_file):
        doc.add_heading("Combined Forecast", 1)
        doc.add_picture(combined_plot_file, width=Inches(6))

    doc.save(report_path)
