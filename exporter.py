# ============================================================
# exporter.py — Export Excel mentah & matang
# ============================================================

import pandas as pd
from openpyxl.styles import PatternFill, Font, Alignment, Border, Side
from openpyxl.utils import get_column_letter
from datetime import datetime
from config import WARNA
import os

# Semua file Excel ditulis ke sub-folder "outputs/" di samping exporter.py.
# Ini menghindari CWD penuh dengan file *.xlsx yang berserakan.
_BASE_DIR    = os.path.dirname(os.path.abspath(__file__))
OUTPUT_DIR   = os.path.join(_BASE_DIR, "outputs")
os.makedirs(OUTPUT_DIR, exist_ok=True)

def _output_path(filename: str) -> str:
    """Pastikan filename ditulis ke OUTPUT_DIR, bukan CWD."""
    if os.path.dirname(filename):          # sudah ada path absolut/relatif
        return filename
    return os.path.join(OUTPUT_DIR, filename)

LEBAR = {
    "Judul"        : 28, "Perusahaan"   : 26, "Lokasi"       : 22,
    "Gaji"         : 24, "Tipe Kerja"   : 13, "Model Kerja"  : 14,
    "Tanggal Post" : 16, "Deskripsi"    : 55, "Persyaratan"  : 45,
    "Link"         : 38, "Keyword"      : 14, "Lokasi Filter": 14,
    "Scrape At"    : 16, "Skor AI"      : 10, "Alasan AI"    : 38,
    "Rekomendasi"  : 38, "Analyzed At"  : 16,
}

WARNA_KOLOM = {
    "Judul"     : "D6E4F0",
    "Perusahaan": "D5F5E3",
    "Lokasi"    : "FEF9E7",
    "Gaji"      : "FDEDEC",
    "Skor AI"   : "C8F7C5",
    "Alasan AI" : "EAF4FB",
    "Rekomendasi":"FEF9E7",
}

def _style(ws, tinggi=110):
    thin = Border(
        left=Side(style="thin",color="CCCCCC"),
        right=Side(style="thin",color="CCCCCC"),
        top=Side(style="thin",color="CCCCCC"),
        bottom=Side(style="thin",color="CCCCCC"),
    )
    for cell in ws[1]:
        cell.fill      = PatternFill("solid", fgColor=WARNA["header"])
        cell.font      = Font(bold=True, color="FFFFFF", size=11)
        cell.alignment = Alignment(horizontal="center", vertical="center", wrap_text=True)
        cell.border    = thin
    ws.row_dimensions[1].height = 32

    for row in ws.iter_rows(min_row=2, max_row=ws.max_row):
        is_genap = row[0].row % 2 == 0
        ws.row_dimensions[row[0].row].height = tinggi
        for cell in row:
            col = ws.cell(1, cell.column).value
            if col in WARNA_KOLOM:
                cell.fill = PatternFill("solid", fgColor=WARNA_KOLOM[col])
            elif is_genap:
                cell.fill = PatternFill("solid", fgColor=WARNA["alt_row"])

            if col in ("Deskripsi","Persyaratan","Alasan AI","Rekomendasi"):
                cell.alignment = Alignment(horizontal="left", vertical="top", wrap_text=True)
                cell.font = Font(size=10)
            elif col == "Link":
                cell.alignment = Alignment(horizontal="left", vertical="center", wrap_text=True)
                cell.font = Font(size=10, color="0563C1", underline="single")
            elif col == "Skor AI":
                cell.alignment = Alignment(horizontal="center", vertical="center")
                cell.font = Font(size=13, bold=True)
            else:
                cell.alignment = Alignment(horizontal="center", vertical="center", wrap_text=True)
                cell.font = Font(size=11, bold=(col=="Judul"))
            cell.border = thin

    for col in ws.columns:
        col_name = ws.cell(1, col[0].column).value
        ltr = get_column_letter(col[0].column)
        ws.column_dimensions[ltr].width = LEBAR.get(col_name, 16)

    ws.freeze_panes = "A2"

KOLOM_MENTAH = [
    "Judul","Perusahaan","Lokasi","Gaji","Tipe Kerja","Model Kerja",
    "Tanggal Post","Deskripsi","Persyaratan","Link",
    "Keyword","Lokasi Filter","Scrape At"
]
KOLOM_MATANG = KOLOM_MENTAH + ["Skor AI","Alasan AI","Rekomendasi","Analyzed At"]

def _bersih(df: pd.DataFrame, kolom: list) -> pd.DataFrame:
    ada = [k for k in kolom if k in df.columns]
    return df[ada].copy()

def _tulis(df: pd.DataFrame, path: str, sheet: str, tinggi=110):
    with pd.ExcelWriter(path, engine="openpyxl") as w:
        df.to_excel(w, index=False, sheet_name=sheet)
        _style(w.sheets[sheet], tinggi)

def simpan_mentah(df: pd.DataFrame, filename: str) -> str:
    """Export data mentah (tanpa kolom AI)."""
    path = _output_path(filename)
    df_out = _bersih(df, KOLOM_MENTAH)
    try:
        _tulis(df_out, path, "Data Mentah")
        return path
    except PermissionError:
        ts = datetime.now().strftime("%Y%m%d_%H%M%S")
        fb = path.replace(".xlsx", f"_{ts}.xlsx")
        _tulis(df_out, fb, "Data Mentah")
        return fb

def simpan_matang(df: pd.DataFrame, filename: str) -> str:
    """Export data matang (dengan kolom AI) — 2 sheet."""
    path   = _output_path(filename)
    df_all = _bersih(df, KOLOM_MATANG)
    df_rek = df_all[pd.to_numeric(df_all.get("Skor AI",""), errors="coerce") >= 7] \
             if "Skor AI" in df_all.columns else pd.DataFrame()

    def tulis(p):
        with pd.ExcelWriter(p, engine="openpyxl") as w:
            df_all.to_excel(w, index=False, sheet_name="Semua (Matang)")
            _style(w.sheets["Semua (Matang)"])
            if not df_rek.empty:
                df_rek.to_excel(w, index=False, sheet_name="Rekomendasi (≥7)")
                _style(w.sheets["Rekomendasi (≥7)"])
    try:
        tulis(path); return path
    except PermissionError:
        ts = datetime.now().strftime("%Y%m%d_%H%M%S")
        fb = path.replace(".xlsx", f"_{ts}.xlsx")
        tulis(fb); return fb

def buat_nama(keyword, lokasi, max_pages, tipe="mentah"):
    lok = (lokasi  or "semua").lower().replace(" ","_")
    kw  = (keyword or "semua").lower().replace(" ","_")
    ts  = datetime.now().strftime("%Y%m%d_%H%M")
    return f"jobstreet_{lok}_{kw}_hal{max_pages}_{tipe}_{ts}.xlsx"