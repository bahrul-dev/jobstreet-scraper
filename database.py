# ============================================================
# database.py — SQLite storage, schema lengkap
# ============================================================

import sqlite3, os, re, hashlib
from datetime import datetime

DB_PATH = os.path.join(os.path.dirname(__file__), "jobstreet.db")

def _koneksi():
    return sqlite3.connect(DB_PATH)

def init_db():
    with _koneksi() as conn:
        conn.execute("""
            CREATE TABLE IF NOT EXISTS lowongan (
                job_id        TEXT PRIMARY KEY,
                judul         TEXT,
                perusahaan    TEXT,
                lokasi        TEXT,
                gaji          TEXT,
                tipe_kerja    TEXT,
                model_kerja   TEXT,
                tanggal_post  TEXT,
                deskripsi     TEXT,
                persyaratan   TEXT,
                link          TEXT,
                keyword       TEXT,
                lokasi_filter TEXT,
                scrape_at     TEXT,
                is_new        INTEGER DEFAULT 1,
                is_analyzed   INTEGER DEFAULT 0,
                skor_ai       TEXT DEFAULT '',
                alasan_ai     TEXT DEFAULT '',
                rekomendasi   TEXT DEFAULT '',
                analyzed_at   TEXT DEFAULT ''
            )
        """)
        conn.execute("""
            CREATE TABLE IF NOT EXISTS sesi_scraping (
                id         INTEGER PRIMARY KEY AUTOINCREMENT,
                tanggal    TEXT,
                keyword    TEXT,
                lokasi     TEXT,
                total_baru INTEGER,
                total_skip INTEGER
            )
        """)
        # Index untuk mempercepat query filter & sort yang sering dipakai.
        # CREATE INDEX IF NOT EXISTS → aman dijalankan berulang kali.
        conn.execute("CREATE INDEX IF NOT EXISTS idx_is_analyzed ON lowongan(is_analyzed)")
        conn.execute("CREATE INDEX IF NOT EXISTS idx_is_new      ON lowongan(is_new)")
        conn.execute("CREATE INDEX IF NOT EXISTS idx_scrape_at   ON lowongan(scrape_at)")
        conn.execute("CREATE INDEX IF NOT EXISTS idx_keyword     ON lowongan(keyword)")
        conn.execute("CREATE INDEX IF NOT EXISTS idx_lokasi_filter ON lowongan(lokasi_filter)")
        conn.commit()

    # Auto-hapus: gunakan flag _db_initialized agar hanya berjalan SEKALI
    # per proses Python, bukan setiap kali init_db() dipanggil (main.py
    # memanggil init_db() 2x — saat startup dan saat tombol Scraping diklik).
    if not getattr(init_db, "_sudah_bersih", False):
        terhapus = hapus_data_kadaluarsa(90)
        if terhapus > 0:
            print(f"[DB] Auto-hapus {terhapus} data kadaluarsa (>90 hari)")
        init_db._sudah_bersih = True

def _normalisasi(teks: str) -> str:
    """Lowercase, buang spasi ganda & karakter non-alfanumerik untuk fingerprint."""
    if not teks: return ""
    teks = teks.lower()
    teks = re.sub(r'[^a-z0-9]+', ' ', teks)
    return re.sub(r'\s+', ' ', teks).strip()

def buat_fingerprint(item: dict) -> str:
    """
    ID stabil berbasis konten (judul+perusahaan+lokasi) — dipakai saat
    link tidak mengandung job id asli (N/A) atau berbeda karena query
    string/tracking param, padahal lowongannya sama persis.
    """
    kunci = _normalisasi(item.get("Judul","")) + "|" + \
            _normalisasi(item.get("Perusahaan","")) + "|" + \
            _normalisasi(item.get("Lokasi",""))
    if kunci.strip("|") == "":
        return ""
    # BUG FIX: hash() Python bersifat non-deterministik (PYTHONHASHSEED acak
    # per proses). Dua fingerprint dari string yang sama bisa berbeda antar
    # restart → lowongan yang sudah ada dianggap baru → duplikat masuk DB.
    # Solusi: hashlib.md5 → nilai stabil, deterministik, lintas proses/restart.
    return "fp_" + hashlib.md5(kunci.encode("utf-8")).hexdigest()[:16]

def ekstrak_job_id(link: str, item: dict = None) -> str:
    """
    Prioritas:
    1. Job id asli dari URL JobStreet (/job/12345678) — paling akurat.
    2. Fingerprint konten (judul+perusahaan+lokasi) — stabil walau link
       beda karena tracking param, atau link hilang (N/A).
    Tidak lagi memakai hash(link) mentah karena 1 lowongan yang sama bisa
    punya banyak variasi link (query string berbeda tiap render), yang
    menyebabkan duplikat dianggap sebagai baru.
    """
    if link and link != "N/A":
        m = re.search(r'/job/(\d+)', link)
        if m:
            return m.group(1)
    if item is not None:
        return buat_fingerprint(item)
    return ""

def sudah_ada(job_id: str) -> bool:
    if not job_id: return False
    with _koneksi() as conn:
        return conn.execute("SELECT 1 FROM lowongan WHERE job_id=?", (job_id,)).fetchone() is not None

def filter_baru(data: list) -> tuple:
    """
    Dedup 2 lapis:
    1. Terhadap database (lowongan yang sudah pernah discrape sebelumnya).
    2. Terhadap dirinya sendiri (dalam 1 batch hasil scrape yang sama) —
       ini yang menangani kasus 1 PT muncul berkali-kali dalam 1 sesi
       scraping karena pagination/scroll overlap.
    """
    baru, skip = [], 0
    terlihat_sesi_ini = set()
    for item in data:
        jid = ekstrak_job_id(item.get("Link",""), item)
        item["_job_id"] = jid

        if not jid:
            skip += 1
            continue

        if jid in terlihat_sesi_ini:
            skip += 1
            continue
        terlihat_sesi_ini.add(jid)

        if sudah_ada(jid):
            skip += 1
        else:
            baru.append(item)
    return baru, skip

def simpan_batch(data: list):
    if not data: return
    with _koneksi() as conn:
        for item in data:
            jid = item.get("_job_id") or ekstrak_job_id(item.get("Link",""), item)
            if not jid: continue
            try:
                conn.execute("""
                    INSERT OR REPLACE INTO lowongan
                    (job_id,judul,perusahaan,lokasi,gaji,tipe_kerja,model_kerja,
                     tanggal_post,deskripsi,persyaratan,link,keyword,lokasi_filter,
                     scrape_at,is_new,is_analyzed,skor_ai,alasan_ai,rekomendasi,analyzed_at)
                    VALUES (?,?,?,?,?,?,?,?,?,?,?,?,?,?,1,
                        COALESCE((SELECT is_analyzed FROM lowongan WHERE job_id=?),0),
                        COALESCE((SELECT skor_ai FROM lowongan WHERE job_id=?),''),
                        COALESCE((SELECT alasan_ai FROM lowongan WHERE job_id=?),''),
                        COALESCE((SELECT rekomendasi FROM lowongan WHERE job_id=?),''),
                        COALESCE((SELECT analyzed_at FROM lowongan WHERE job_id=?),'')
                    )
                """, (
                    jid,
                    item.get("Judul",""), item.get("Perusahaan",""),
                    item.get("Lokasi",""), item.get("Gaji",""),
                    item.get("Tipe Kerja",""), item.get("Model Kerja",""),
                    item.get("Tanggal Post",""), item.get("Deskripsi",""),
                    item.get("Persyaratan",""), item.get("Link",""),
                    item.get("Keyword",""), item.get("Lokasi Filter",""),
                    item.get("Scrape At", datetime.now().strftime("%Y-%m-%d %H:%M")),
                    jid, jid, jid, jid, jid
                ))
            except Exception as e:
                print(f"[DB] simpan error: {e}")
        conn.commit()

def update_ai(job_id: str, skor, alasan, rekomendasi):
    with _koneksi() as conn:
        conn.execute("""
            UPDATE lowongan
            SET skor_ai=?, alasan_ai=?, rekomendasi=?,
                analyzed_at=?, is_analyzed=1
            WHERE job_id=?
        """, (str(skor), alasan, rekomendasi,
              datetime.now().strftime("%Y-%m-%d %H:%M"), job_id))
        conn.commit()

def catat_sesi(keyword, lokasi, baru, skip):
    with _koneksi() as conn:
        conn.execute(
            "INSERT INTO sesi_scraping (tanggal,keyword,lokasi,total_baru,total_skip) VALUES (?,?,?,?,?)",
            (datetime.now().strftime("%Y-%m-%d %H:%M"), keyword, lokasi, baru, skip)
        )
        conn.commit()

def reset_flag_baru():
    with _koneksi() as conn:
        conn.execute("UPDATE lowongan SET is_new=0")
        conn.commit()

KOLOM_MENTAH  = ["job_id","Judul","Perusahaan","Lokasi","Gaji","Tipe Kerja",
                  "Model Kerja","Tanggal Post","Deskripsi","Persyaratan",
                  "Link","Keyword","Lokasi Filter","Scrape At","is_new","is_analyzed"]
KOLOM_MATANG  = KOLOM_MENTAH + ["Skor AI","Alasan AI","Rekomendasi","Analyzed At"]
KOLOM_DB_RAW  = ["job_id","judul","perusahaan","lokasi","gaji","tipe_kerja",
                  "model_kerja","tanggal_post","deskripsi","persyaratan",
                  "link","keyword","lokasi_filter","scrape_at","is_new","is_analyzed",
                  "skor_ai","alasan_ai","rekomendasi","analyzed_at"]

def _rows_to_dict(rows, hanya_matang=False) -> list:
    hasil = []
    for row in rows:
        d = dict(zip(KOLOM_DB_RAW, row))
        out = {
            "job_id"       : d["job_id"],
            "Judul"        : d["judul"],
            "Perusahaan"   : d["perusahaan"],
            "Lokasi"       : d["lokasi"],
            "Gaji"         : d["gaji"],
            "Tipe Kerja"   : d["tipe_kerja"],
            "Model Kerja"  : d["model_kerja"],
            "Tanggal Post" : d["tanggal_post"],
            "Deskripsi"    : d["deskripsi"],
            "Persyaratan"  : d["persyaratan"],
            "Link"         : d["link"],
            "Keyword"      : d["keyword"],
            "Lokasi Filter": d["lokasi_filter"],
            "Scrape At"    : d["scrape_at"],
            "is_new"       : d["is_new"],
            "is_analyzed"  : d["is_analyzed"],
        }
        if hanya_matang or d["is_analyzed"]:
            out["Skor AI"]     = d["skor_ai"]
            out["Alasan AI"]   = d["alasan_ai"]
            out["Rekomendasi"] = d["rekomendasi"]
            out["Analyzed At"] = d["analyzed_at"]
        hasil.append(out)
    return hasil

def ambil_data(keyword=None, lokasi=None, hanya_baru=False,
               hanya_matang=False, tipe=None, ada_gaji=False,
               skor_min=None, cari=None) -> list:
    q = "SELECT * FROM lowongan WHERE 1=1"
    p = []
    if keyword:   q += " AND keyword LIKE ?";       p.append(f"%{keyword}%")
    if lokasi:    q += " AND lokasi_filter LIKE ?"; p.append(f"%{lokasi}%")
    if hanya_baru: q += " AND is_new=1"
    if hanya_matang: q += " AND is_analyzed=1"
    if tipe:      q += " AND tipe_kerja=?";         p.append(tipe)
    if ada_gaji:  q += " AND gaji != 'Tidak dicantumkan' AND gaji != 'N/A' AND gaji != ''"
    if skor_min:  q += " AND CAST(skor_ai AS REAL) >= ?"; p.append(float(skor_min))
    if cari:
        q += " AND (judul LIKE ? OR perusahaan LIKE ? OR lokasi LIKE ?)"
        p += [f"%{cari}%", f"%{cari}%", f"%{cari}%"]
    q += " ORDER BY scrape_at DESC"
    with _koneksi() as conn:
        rows = conn.execute(q, p).fetchall()
    return _rows_to_dict(rows, hanya_matang)

def ambil_belum_dianalisis() -> list:
    with _koneksi() as conn:
        rows = conn.execute(
            "SELECT * FROM lowongan WHERE is_analyzed=0 ORDER BY scrape_at DESC"
        ).fetchall()
    return _rows_to_dict(rows)

def statistik() -> dict:
    with _koneksi() as conn:
        total    = conn.execute("SELECT COUNT(*) FROM lowongan").fetchone()[0]
        baru     = conn.execute("SELECT COUNT(*) FROM lowongan WHERE is_new=1").fetchone()[0]
        matang   = conn.execute("SELECT COUNT(*) FROM lowongan WHERE is_analyzed=1").fetchone()[0]
        mentah   = total - matang
        sesi     = conn.execute("SELECT COUNT(*) FROM sesi_scraping").fetchone()[0]
        terakhir = conn.execute(
            "SELECT tanggal FROM sesi_scraping ORDER BY id DESC LIMIT 1"
        ).fetchone()
    return {
        "total": total, "baru_sesi_ini": baru,
        "matang": matang, "mentah": mentah,
        "total_sesi": sesi,
        "scrape_terakhir": terakhir[0] if terakhir else "Belum pernah",
    }

def info_umur_data() -> dict:
    with _koneksi() as conn:
        hasil = {}
        for label, cond in [
            ("< 7 hari",   "DATE(scrape_at) >= DATE('now','-7 days')"),
            ("7–30 hari",  "DATE(scrape_at) BETWEEN DATE('now','-30 days') AND DATE('now','-7 days')"),
            ("30–90 hari", "DATE(scrape_at) BETWEEN DATE('now','-90 days') AND DATE('now','-30 days')"),
            ("> 90 hari",  "DATE(scrape_at) < DATE('now','-90 days')"),
        ]:
            hasil[label] = conn.execute(f"SELECT COUNT(*) FROM lowongan WHERE {cond}").fetchone()[0]
    return hasil

def hapus_data_kadaluarsa(hari=90) -> int:
    with _koneksi() as conn:
        cur = conn.execute(
            "DELETE FROM lowongan WHERE DATE(scrape_at) <= DATE('now', ? || ' days')",
            (f"-{hari}",)
        )
        conn.commit()
        return cur.rowcount

def hapus_manual(mode: str, nilai=None) -> int:
    with _koneksi() as conn:
        if   mode == "semua":
            cur = conn.execute("DELETE FROM lowongan")
            conn.execute("DELETE FROM sesi_scraping")
        elif mode == "keyword" and nilai:
            cur = conn.execute("DELETE FROM lowongan WHERE keyword LIKE ?", (f"%{nilai}%",))
        elif mode == "lokasi"  and nilai:
            cur = conn.execute("DELETE FROM lowongan WHERE lokasi_filter LIKE ?", (f"%{nilai}%",))
        elif mode == "bulan"   and nilai:
            cur = conn.execute(
                "DELETE FROM lowongan WHERE DATE(scrape_at) <= DATE('now', ? || ' days')",
                (f"-{int(nilai)*30}",)
            )
        elif mode == "skor"    and nilai:
            cur = conn.execute(
                "DELETE FROM lowongan WHERE is_analyzed=1 AND CAST(skor_ai AS REAL) < ?",
                (float(nilai),)
            )
        elif mode == "mentah":
            cur = conn.execute("DELETE FROM lowongan WHERE is_analyzed=0")
        else:
            return 0
        conn.commit()
        return cur.rowcount

def daftar_tipe_kerja() -> list:
    with _koneksi() as conn:
        rows = conn.execute(
            "SELECT DISTINCT tipe_kerja FROM lowongan WHERE tipe_kerja != '' AND tipe_kerja != 'N/A'"
        ).fetchall()
    return [r[0] for r in rows]