# ============================================================
# bersihkan_duplikat.py — Bersihkan duplikat di jobstreet.db LAMA
# jalankan sekali: python bersihkan_duplikat.py
# ============================================================
#
# Kenapa perlu ini?
# Versi lama scraper.py memakai hash(link) sebagai ID lowongan.
# Kalau JobStreet merender link yang sama dengan query string/tracking
# param berbeda (atau linknya "N/A"), 1 lowongan yang SAMA PERSIS bisa
# tersimpan berkali-kali dengan job_id berbeda. Script ini mengelompokkan
# ulang semua baris berdasarkan fingerprint konten (judul+perusahaan+
# lokasi, dinormalisasi), lalu untuk tiap grup duplikat:
#   - Menyimpan HANYA 1 baris "terbaik" per grup:
#       1) yang sudah dianalisis AI (is_analyzed=1) diprioritaskan
#       2) kalau beberapa sudah dianalisis, pilih yang skor_ai tertinggi
#       3) kalau masih seri, pilih yang deskripsinya paling lengkap
#       4) kalau masih seri, pilih yang paling baru di-scrape
#   - Baris lain di grup yang sama dihapus.
# Database di-backup otomatis dulu sebelum diubah apa pun.
# ============================================================

import sqlite3, os, re, shutil
from datetime import datetime

DB_PATH = os.path.join(os.path.dirname(__file__), "jobstreet.db")


def _normalisasi(teks: str) -> str:
    if not teks:
        return ""
    teks = teks.lower()
    teks = re.sub(r'[^a-z0-9]+', ' ', teks)
    return re.sub(r'\s+', ' ', teks).strip()


def _fingerprint(judul, perusahaan, lokasi) -> str:
    return _normalisasi(judul) + "|" + _normalisasi(perusahaan) + "|" + _normalisasi(lokasi)


def _skor_float(skor_ai):
    try:
        return float(skor_ai)
    except (TypeError, ValueError):
        return -1.0


def _pilih_terbaik(grup: list) -> dict:
    """
    grup: list of dict (baris dari lowongan). Return baris yang dipertahankan.
    """
    def kunci(r):
        return (
            1 if r["is_analyzed"] else 0,                 # sudah dianalisis dulu
            _skor_float(r["skor_ai"]),                     # skor tertinggi
            len(r["deskripsi"] or "") + len(r["persyaratan"] or ""),  # paling lengkap
            r["scrape_at"] or "",                          # paling baru
        )
    return max(grup, key=kunci)


def bersihkan(db_path: str = DB_PATH, dry_run: bool = False) -> dict:
    if not os.path.exists(db_path):
        raise FileNotFoundError(f"Database tidak ditemukan: {db_path}")

    # ── Backup dulu, jangan sampai data hilang kalau ada yang salah ──
    ts = datetime.now().strftime("%Y%m%d_%H%M%S")
    backup_path = db_path.replace(".db", f"_backup_{ts}.db")
    shutil.copy2(db_path, backup_path)

    conn = sqlite3.connect(db_path)
    conn.row_factory = sqlite3.Row
    rows = [dict(r) for r in conn.execute("SELECT * FROM lowongan").fetchall()]

    grup_map = {}
    for r in rows:
        fp = _fingerprint(r["judul"], r["perusahaan"], r["lokasi"])
        grup_map.setdefault(fp, []).append(r)

    total_sebelum   = len(rows)
    job_id_dihapus  = []
    job_id_dipakai  = []

    for fp, grup in grup_map.items():
        if not fp.strip("|"):
            # Judul/perusahaan/lokasi kosong semua — tidak bisa dinilai,
            # biarkan apa adanya, jangan dihapus sembarangan.
            job_id_dipakai.extend(r["job_id"] for r in grup)
            continue
        if len(grup) == 1:
            job_id_dipakai.append(grup[0]["job_id"])
            continue

        terbaik = _pilih_terbaik(grup)
        job_id_dipakai.append(terbaik["job_id"])
        for r in grup:
            if r["job_id"] != terbaik["job_id"]:
                job_id_dihapus.append(r["job_id"])

    if not dry_run and job_id_dihapus:
        placeholders = ",".join("?" * len(job_id_dihapus))
        conn.execute(f"DELETE FROM lowongan WHERE job_id IN ({placeholders})", job_id_dihapus)
        conn.commit()

    total_sesudah = total_sebelum - len(job_id_dihapus)
    conn.close()

    return {
        "backup_path"    : backup_path,
        "total_sebelum"  : total_sebelum,
        "total_sesudah"  : total_sesudah,
        "jumlah_dihapus" : len(job_id_dihapus),
        "grup_duplikat"  : sum(1 for g in grup_map.values() if len(g) > 1),
        "dry_run"        : dry_run,
    }


def export_excel_bersih(db_path: str = DB_PATH):
    """Export Excel mentah & matang langsung dari database yang sudah bersih."""
    import pandas as pd
    from database import ambil_data
    from exporter import simpan_mentah, simpan_matang

    data = ambil_data()
    df = pd.DataFrame(data)
    ts = datetime.now().strftime("%Y%m%d_%H%M")

    hasil = {}
    path_mentah = simpan_mentah(df, f"jobstreet_bersih_mentah_{ts}.xlsx")
    hasil["mentah"] = path_mentah

    df_matang_only = df[df.get("is_analyzed", 0) == 1] if "is_analyzed" in df.columns else pd.DataFrame()
    if not df_matang_only.empty:
        path_matang = simpan_matang(df_matang_only, f"jobstreet_bersih_matang_{ts}.xlsx")
        hasil["matang"] = path_matang

    return hasil


if __name__ == "__main__":
    print("=" * 60)
    print("🧹 Membersihkan duplikat di jobstreet.db ...")
    print("=" * 60)

    hasil = bersihkan()

    print(f"📦 Backup disimpan di : {hasil['backup_path']}")
    print(f"📊 Total sebelum      : {hasil['total_sebelum']} baris")
    print(f"🔁 Grup duplikat      : {hasil['grup_duplikat']}")
    print(f"🗑️  Baris dihapus      : {hasil['jumlah_dihapus']}")
    print(f"✅ Total sesudah      : {hasil['total_sesudah']} baris")
    print()

    if hasil["jumlah_dihapus"] == 0:
        print("✨ Tidak ada duplikat konten yang ditemukan — database sudah bersih.")
    else:
        print("✨ Duplikat berhasil dibersihkan!")

    print()
    print("📥 Mengekspor Excel dari database yang sudah bersih ...")
    file_excel = export_excel_bersih()
    for jenis, path in file_excel.items():
        print(f"   - {jenis}: {path}")