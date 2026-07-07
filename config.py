# config.py
DEBUG_PORT  = 9222
BASE_URL    = "https://www.jobstreet.co.id"
CARD_SEL    = "div[data-search-sol-meta]"
TIPE_VALID  = {"Full time","Part time","Contract","Casual","Internship"}

# ── Model AI (Groq) ────────────────────────────────────────────
# PENTING: pakai model yang benar-benar aktif di Groq.
# Cek daftar terbaru: https://console.groq.com/docs/models
# "openai/gpt-oss-120b" BUKAN model Groq → semua AI call gagal.
MODEL_AI = "llama-3.3-70b-versatile"

# ── Deteksi "halaman habis" saat scraping ──────────────────────
# Kalau 1 halaman isinya >= persentase ini duplikat dari yang sudah
# terkumpul di sesi ini (atau sudah ada di DB), anggap sudah lewat
# halaman terakhir yang tersedia dan berhenti otomatis.
STOP_JIKA_DUPLIKAT_PERSEN  = 0.9

# Berapa halaman berturut-turut harus ≥ STOP_JIKA_DUPLIKAT_PERSEN
# sebelum scraping berhenti otomatis (anti false-positive 1 halaman).
# BUG FIX: konstanta ini WAJIB ada — main.py mengimpornya tapi
# sebelumnya tidak didefinisikan di sini → ImportError crash saat startup.
STOP_KONFIRMASI_HALAMAN    = 2
WARNA = {
    "header"    : "1F4E79",
    "judul"     : "D6E4F0",
    "perusahaan": "D5F5E3",
    "lokasi"    : "FEF9E7",
    "gaji"      : "FDEDEC",
    "alt_row"   : "F5F5F5",
}