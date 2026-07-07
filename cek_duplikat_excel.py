# ============================================================
# cek_duplikat_excel.py — Cek rasio duplikat di file Excel hasil scrape
# tanpa perlu upload ke Claude tiap kali.
#
# Pakai:
#   python cek_duplikat_excel.py nama_file.xlsx
#   python cek_duplikat_excel.py nama_file.xlsx --bersihkan
#
# --bersihkan  : selain laporan, juga simpan versi Excel yang sudah
#                di-dedup (1 baris per lowongan unik) ke file baru
#                "<nama_file>_bersih.xlsx"
#
# Kalau dijalankan di folder yang sama dengan jobstreet.db, script ini
# juga akan melaporkan berapa dari lowongan unik itu yang SUDAH ada di
# database vs yang BENAR-BENAR baru (belum pernah tersimpan).
# ============================================================

import sys, os, re
import pandas as pd


def normalisasi(teks) -> str:
    teks = str(teks or "").lower()
    teks = re.sub(r'[^a-z0-9]+', ' ', teks)
    return re.sub(r'\s+', ' ', teks).strip()


def fingerprint(row) -> str:
    return (normalisasi(row.get("Judul", "")) + "|" +
            normalisasi(row.get("Perusahaan", "")) + "|" +
            normalisasi(row.get("Lokasi", "")))


def cek_duplikat_db(fingerprints: set) -> int:
    """Cocokkan fingerprint terhadap jobstreet.db (kalau ada di folder yang sama).
    Return jumlah yang SUDAH ada di database."""
    db_path = os.path.join(os.path.dirname(os.path.abspath(__file__)), "jobstreet.db")
    if not os.path.exists(db_path):
        return None
    import sqlite3
    conn = sqlite3.connect(db_path)
    rows = conn.execute("SELECT judul, perusahaan, lokasi FROM lowongan").fetchall()
    conn.close()
    fp_db = {normalisasi(j) + "|" + normalisasi(p) + "|" + normalisasi(l) for j, p, l in rows}
    return len(fingerprints & fp_db)


def analisis(path_excel: str, bersihkan: bool = False):
    if not os.path.exists(path_excel):
        print(f"❌ File tidak ditemukan: {path_excel}")
        return

    df = pd.read_excel(path_excel)
    kolom_wajib = {"Judul", "Perusahaan", "Lokasi"}
    if not kolom_wajib.issubset(df.columns):
        print(f"❌ File ini bukan hasil export scraper (kolom {kolom_wajib} tidak lengkap).")
        return

    df["_fp"] = df.apply(fingerprint, axis=1)
    total = len(df)
    counts = df["_fp"].value_counts()
    unik = len(counts)
    dobel = total - unik

    print("=" * 60)
    print(f"📄 File           : {os.path.basename(path_excel)}")
    print(f"📊 Total baris    : {total}")
    print(f"✨ Lowongan unik  : {unik}")
    print(f"🔁 Baris duplikat : {dobel}  ({dobel/total*100:.1f}% dari total)" if total else "")
    print("=" * 60)

    if dobel > 0:
        print("\nDistribusi jumlah kemunculan per lowongan unik:")
        dist = counts.value_counts().sort_index()
        for kemunculan, jumlah_lowongan in dist.items():
            print(f"   muncul {kemunculan}x  →  {jumlah_lowongan} lowongan")

        print("\nTop 10 lowongan paling banyak diulang:")
        for fp, c in counts.head(10).items():
            contoh = df[df["_fp"] == fp].iloc[0]
            print(f"   {c:>3}x | {str(contoh['Judul'])[:40]:40} | {str(contoh['Perusahaan'])[:30]}")

    # ── Cross-check ke jobstreet.db kalau ada ──────────────────
    sudah_di_db = cek_duplikat_db(set(df["_fp"]))
    if sudah_di_db is not None:
        baru_asli = unik - sudah_di_db
        print(f"\n🗄️  Dari {unik} lowongan unik di file ini:")
        print(f"   - {sudah_di_db} sudah ada di jobstreet.db (bukan lowongan baru)")
        print(f"   - {baru_asli} BENAR-BENAR BARU (belum pernah tersimpan)")

    # ── Simpan versi bersih kalau diminta ───────────────────────
    if bersihkan:
        df_bersih = df.drop_duplicates(subset="_fp", keep="first").drop(columns=["_fp"])
        nama_out = path_excel.rsplit(".", 1)[0] + "_bersih.xlsx"
        df_bersih.to_excel(nama_out, index=False)
        print(f"\n✅ Versi bersih ({len(df_bersih)} baris) disimpan ke: {nama_out}")


if __name__ == "__main__":
    if len(sys.argv) < 2:
        print("Pakai: python cek_duplikat_excel.py nama_file.xlsx [--bersihkan]")
        sys.exit(1)

    path = sys.argv[1]
    mode_bersih = "--bersihkan" in sys.argv
    analisis(path, bersihkan=mode_bersih)