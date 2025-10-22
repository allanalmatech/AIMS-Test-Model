import os
from tkinter import filedialog

def pick_excel_file():
    return filedialog.askopenfilename(
        title="Select Excel file",
        filetypes=[("Excel files", "*.xlsx *.xls")]
    )

def ensure_dir(path: str):
    os.makedirs(path, exist_ok=True)
    return path

def path_in(dirpath: str, filename: str):
    return os.path.join(dirpath, filename)
